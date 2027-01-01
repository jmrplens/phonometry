#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the ISO 3382 impulse-response modules share before they measure.

Every ISO 3382-1:2009 measure starts from the same steps: accept the
response and its calibration and split it into bands (5.1 asks for at
least the octave bands from 125 Hz to 4 kHz). Doing them once here keeps
the band axis of a decay time, a clarity index and a sound strength
measured from the same response identical, which is what lets them be
printed as rows of one table. Where the direct sound begins (A.3.4) is
found once as well, in :mod:`phonometry.room._decay`.
"""

from __future__ import annotations

import math
import threading
from collections import OrderedDict
from functools import lru_cache
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from .._internal.frozen import read_only
from .._internal.resolve import apply_calibration
from .._internal.utils import _typesignal
from .._internal.validation import (
    require_finite,
    require_finite_array,
    require_scalar,
)
from ..filters import OctaveFilterBank, nominal_frequencies

if TYPE_CHECKING:
    from collections.abc import Callable, Hashable

    from numpy.typing import NDArray

    from .._internal.signal import Signal
    from .._internal.types import NumericArrayLike

#: Zeros put on both sides of every array the multirate bank filters, in
#: reciprocal bandwidths (8/B seconds). The bank decimates its low bands
#: through a linear-phase anti-aliasing filter of 10 M input samples per side
#: (M the decimation factor), and content nearer than that to an edge of the
#: array loses part of it: an impulse in the first M samples reads from
#: -0.77 dB to +0.35 dB in every decimated band at 48 kHz, depending on where
#: it falls and on the length of the array. 8/B exceeds 10 M in every band.
BANK_PAD_BANDWIDTHS = 8.0

#: Fraction of the (onset-trimmed) response used to estimate the
#: background-noise level from its tail.
NOISE_TAIL_FRACTION = 0.1

#: Exact zeros in a row that are digital silence, put there by whoever computed,
#: padded or edited a record, and not samples of its own sound that rounded to zero:
#: one record of 3.5 s in 16 bits, of a hall whose noise stands 66 dB under its peak,
#: ends in a single zero. That many after a record say it was recorded whole.
MIN_SILENCE_SAMPLES = 16


def validate_ir(ir: Signal | NumericArrayLike, fs: float) -> NDArray[np.float64]:
    """Accept a one-dimensional, non-silent impulse response, calibrated.

    :param ir: The impulse response, as an array or a
        :class:`phonometry.io.Signal` whose calibration is applied.
    :param fs: Sample rate in Hz.
    :return: The samples as a plain 1D float array.
    :raises ValueError: If the response is not one-dimensional, is silent,
        or ``fs`` is not positive.
    :raises TypeError: if ``fs`` is not a single number.
    """
    require_scalar(fs, "fs")
    x = _typesignal(ir, name="ir")
    if x.ndim != 1:
        msg = "The impulse response must be one-dimensional."
        raise ValueError(msg)
    if fs <= 0:
        msg = "Sample rate 'fs' must be positive."
        raise ValueError(msg)
    if not np.any(x):
        msg = "Impulse response 'ir' is silent."
        raise ValueError(msg)
    return apply_calibration(ir, x)


def given_onset(
    onset_time_s: float | None, fs: float, live: NDArray[np.float64]
) -> int | None:
    """Sample of the start of the direct sound a caller gave, or None to find it.

    :param onset_time_s: Seconds from the first sample of the record to the
        start of its direct sound, or ``None``.
    :param fs: Sample rate in Hz.
    :param live: The record up to its last sample that is not zero.
    :return: The sample, or ``None`` where the start is to be found.
    :raises TypeError: if ``onset_time_s`` is not a single number.
    :raises ValueError: if it is not finite or falls outside the record.
    """
    if onset_time_s is None:
        return None
    seconds = require_finite(onset_time_s, "onset_time_s")
    # The position is compared before it is rounded: one past every float has
    # no sample to round to. The rate is made a Python float first, whose
    # product goes to infinity in silence where a NumPy scalar warns.
    position = seconds * float(fs)
    if seconds < 0.0 or position >= live.size or round(position) >= live.size:
        msg = (
            "'onset_time_s' must fall inside the record, from 0 s up to "
            f"its last non-zero sample at {(live.size - 1) / fs:g} s; got "
            f"{seconds:g} s."
        )
        raise ValueError(msg)
    return round(position)


def _refuse_empty_limits(
    fs: float,
    limits: tuple[float, float],
    fraction: int | np.integer[Any],
    name: str,
) -> None:
    """Refuse limits that are no pair, are not finite or hold no band at ``fs``."""
    # The length of a fixed-size argument, not a quantity.
    if len(limits) != 2:  # noqa: PLR2004
        msg = f"'{name}' must be a (f_min, f_max) pair or None."
        raise ValueError(msg)
    require_finite_array(limits, name)
    if not holds_a_band(fs, fraction, (float(limits[0]), float(limits[1]))):
        msg = (
            f"'{name}' {tuple(limits)} leaves no band below the Nyquist "
            f"frequency at fs={fs} Hz."
        )
        raise ValueError(msg)


def analysis_bandwidths(
    frequencies: NDArray[np.float64],
    lower_edges: NDArray[np.float64],
    upper_edges: NDArray[np.float64],
    fraction: int | np.integer[Any],
) -> NDArray[np.float64]:
    """The bandwidth ``B`` of each band, as the limits of ISO 3382 read it.

    For the octave and the one-third-octave filters it is the value
    ISO 3382-1:2009, 7.1 prints, 0.71 and 0.23 times the mid-band frequency,
    so that a product ``B T`` computed here is the one
    :func:`phonometry.room.min_reliable_reverberation_time` bounds from
    :func:`phonometry.room.filter_bandwidth`. The clause prints no value for
    another fraction, and there the width of the band the bank builds is
    taken, from its lower edge to its upper one.

    :param frequencies: Exact mid-band frequencies, in Hz.
    :param lower_edges: Lower band-edge frequencies, in Hz.
    :param upper_edges: Upper band-edge frequencies, in Hz.
    :param fraction: Bandwidth fraction of the bank.
    :return: One bandwidth per band, in Hz.
    """
    # Deferred: acoustics imports this module, and the printed pair is its.
    from .acoustics import FILTER_BANDWIDTH_FRACTION

    if fraction not in FILTER_BANDWIDTH_FRACTION:
        return np.asarray(upper_edges - lower_edges, dtype=np.float64)
    printed = FILTER_BANDWIDTH_FRACTION[cast("int", fraction)]
    return np.asarray(printed * frequencies, dtype=np.float64)


#: Half-width, as a fraction of a mid-band frequency, of the limits that pick
#: one band out of the series: far inside the 2.9 % that separates the centres
#: of the narrowest series (1/24 octave).
_ONE_BAND = 1e-3


@lru_cache(maxsize=256, typed=True)
def _one_band_bank(fs: float, fraction: float, centre: float) -> OctaveFilterBank:
    """The bank of one band of a series, designed once for the analyses that ask it.

    Without state from one call to the next. Only the bank of one band is kept: that
    of a set of limits warns of the bands the rate cannot hold when it is designed,
    and has to at every call.

    :param fs: Sample rate in Hz.
    :param fraction: Bandwidth fraction of the series.
    :param centre: Exact mid-band frequency of the band, in Hz.
    """
    # The limits fall inside the one band: the nearest centres of the
    # narrowest series the bank builds are 2.9 % away.
    return OctaveFilterBank(
        fs=fs,
        fraction=fraction,
        order=6,
        limits=[centre * (1.0 - _ONE_BAND), centre * (1.0 + _ONE_BAND)],
    )


class ArrayCache:
    """Read-only arrays computed once and kept, the ones used last, up to a size.

    ``functools.lru_cache`` bounds how many results it keeps and not what they hold,
    and arrays of one kind can differ a thousand times in length. Several threads can
    ask at once: an array two of them miss together is computed twice and kept once.
    """

    def __init__(self, limit_bytes: int) -> None:
        """Keep nothing yet.

        :param limit_bytes: The most the arrays kept hold together.
        """
        self._limit = limit_bytes
        self._held = 0
        self._arrays: OrderedDict[Hashable, NDArray[np.float64]] = OrderedDict()
        self._lock = threading.Lock()

    def get(
        self, key: Hashable, compute: Callable[[], NDArray[np.float64]]
    ) -> NDArray[np.float64]:
        """The array of a key, computed where it is not kept.

        :param key: What the array depends on, all of it.
        :param compute: What computes it.
        :return: The array, read-only.
        """
        with self._lock:
            kept = self._arrays.get(key)
            if kept is not None:
                self._arrays.move_to_end(key)
                return kept
        found = read_only(compute())
        with self._lock:
            if key not in self._arrays and found.nbytes <= self._limit:
                self._arrays[key] = found
                self._held += found.nbytes
            while self._held > self._limit:
                _, dropped = self._arrays.popitem(last=False)
                self._held -= dropped.nbytes
        return found


class BandBank:
    """The fractional-octave bands of an analysis, filtered one band at a time.

    The order-6 IEC 61260 bank every ISO 3382 measure is read through. A
    response of several seconds in 27 one-third-octave bands is a few hundred
    megabytes when every band is held at once, so the bands are filtered and
    handed over singly: each one through a bank of that one band, which
    designs the same filter with the same decimation as the bank of them all
    and returns the same samples.

    Every array is filtered between zeros (:data:`BANK_PAD_BANDWIDTHS`), so
    that what the band holds does not depend on where in the array it falls.
    """

    __slots__ = ("_banks", "bandwidths", "fraction", "frequencies", "fs", "labels")

    def __init__(
        self,
        fs: float,
        limits: tuple[float, float],
        fraction: int | np.integer[Any],
        *,
        name: str = "limits",
    ) -> None:
        """Design the band set of ``limits`` at ``fs``.

        :param fs: Sample rate in Hz.
        :param limits: ``(f_min, f_max)`` band-centre limits in Hz.
        :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
        :param name: Name of the caller's own parameter, for the error messages.
        :raises ValueError: If ``limits`` is not a pair, is not finite, or
            leaves no band below the Nyquist frequency.
        :raises TypeError: if ``limits`` holds a text or a value that is not a
            real number.
        """
        _refuse_empty_limits(fs, limits, fraction, name)
        bank = OctaveFilterBank(
            fs=fs, fraction=fraction, order=6, limits=[limits[0], limits[1]]
        )
        # A file of numpy hands a rate over in an array with no dimension. The filter
        # of a band is kept by its rate, which has to be a number for that.
        self.fs = fs if np.isscalar(fs) else np.asarray(fs)[()]
        self.fraction = bank.fraction
        self.frequencies = np.asarray(bank.frequencies, dtype=np.float64)
        self.labels = bank.labels
        self.bandwidths = analysis_bandwidths(
            self.frequencies,
            np.asarray(bank.lower_edges, dtype=np.float64),
            np.asarray(bank.upper_edges, dtype=np.float64),
            fraction,
        )
        self._banks: list[OctaveFilterBank | None] = [None] * self.frequencies.size

    @property
    def n_bands(self) -> int:
        """How many bands the analysis holds."""
        return int(self.frequencies.size)

    def pad(self, index: int) -> int:
        """Zeros the band asks for on each side of what it filters, in samples."""
        return math.ceil(BANK_PAD_BANDWIDTHS / float(self.bandwidths[index]) * self.fs)

    def _bank(self, index: int) -> OctaveFilterBank:
        bank = self._banks[index]
        if bank is None:
            bank = _one_band_bank(
                self.fs, self.fraction, float(self.frequencies[index])
            )
            self._banks[index] = bank
        return bank

    def filter(
        self,
        index: int,
        x: NDArray[np.float64],
        *,
        lead: int = 0,
        trail: int = 0,
        reverse: bool = False,
    ) -> NDArray[np.float64]:
        """One band of ``x``, filtered between zeros.

        The band filter is fed ``lead`` zeros, ``x`` and ``trail`` zeros, and
        its whole output is returned: ``x[0]`` falls at index ``lead``. Where
        ``lead`` or ``trail`` is shorter than :meth:`pad`, the missing zeros
        are added for the filtering and cut from what is returned.

        :param index: Which band, counted along ``frequencies``.
        :param x: The samples, on the last axis.
        :param lead: Zeros to put in front, in samples.
        :param trail: Zeros to put behind, in samples.
        :param reverse: Feed the filter the padded samples reversed in time,
            and reverse its output back: the time-reversal technique of
            ISO 3382-1:2009, 4.2.2.3, in which the filter rings before a
            sound and not after it.
        :return: The band signal, ``lead + x.shape[-1] + trail`` samples long.
        """
        pad = self.pad(index)
        front, back = max(lead, pad), max(trail, pad)
        widths = [(0, 0)] * (x.ndim - 1) + [(front, back)]
        padded = np.pad(x, widths)
        filtered = self._bank(index).filter(
            padded[..., ::-1] if reverse else padded,
            sigbands=True,
            detrend=False,
            calculate_level=False,
        )
        # np.asarray, not a cast: the bank hands back what it was given.
        y = np.asarray(filtered.require_bands()[0], dtype=np.float64)
        if reverse:
            y = y[..., ::-1]
        return y[..., front - lead : y.shape[-1] - (back - trail)]


def single_band(
    fs: float, centre: float, fraction: int | np.integer[Any]
) -> BandBank | None:
    """The bank of the one band of a series at a mid-band frequency.

    :param fs: Sample rate in Hz.
    :param centre: Exact mid-band frequency of the band, in Hz.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :return: The bank, or ``None`` where the band does not lie below the
        Nyquist frequency at ``fs``.
    """
    limits = (centre * (1.0 - _ONE_BAND), centre * (1.0 + _ONE_BAND))
    if not holds_a_band(fs, fraction, limits):
        return None
    return BandBank(fs, limits, fraction)


def holds_a_band(
    fs: float, fraction: float | np.integer[Any], limits: tuple[float, float]
) -> bool:
    """Whether a bank at ``fs`` keeps a band of ``limits``, asked before it is built.

    The bank's own test: a band stays when its upper edge is at or below
    fs/2. Asked first, so that limits no band survives are refused by name
    rather than after the bank has warned about the bands it dropped. Limits
    the bank would refuse anyway (not positive, not ascending) are left to it.
    """
    if isinstance(fraction, np.integer):
        fraction = int(fraction)
    lower, upper = limits
    if not 0.0 < lower < upper:
        return True
    bands = nominal_frequencies(fraction, [lower, upper])
    return bool(np.any(bands.upper_edges <= fs / 2.0))


#: The decay curve is only trusted down to noise floor + 10 dB. ISO
#: 3382-1:2009, 5.3.2 asks of the source "a decay curve starting at least
#: 35 dB above the background noise in the corresponding frequency band. If
#: T30 is to be measured, it is necessary to create a level at least 45 dB
#: above the background level": the background then lies 10 dB under the
#: lower end of the T20 range (-25 dB) or of the T30 range (-35 dB). The
#: standard states the 35 dB and the 45 dB without deriving them; reading
#: them as the range and 10 dB is this library's, and so is the margin it
#: keeps between the lower end of a range and the level a curve was
#: truncated or compensated at. The same clause adds that with sine sweeps
#: or pseudo-random noise "the dynamic requirements on the source can be
#: considerably lower than those set in the previous paragraph": that lowers
#: what the source has to produce, for the signal-to-noise ratio the
#: processing improves, not how far the decay curve has to run above its
#: background, and the margin stays.
TRUST_MARGIN_DB = 10.0

#: Minimum number of level samples for the degree-1 least-squares line fits.
MIN_LINE_FIT_POINTS = 2

#: Threshold on the fitted decay slope in dB/s: a slope at or shallower than
#: this (implying a T60 of ~6e8 s, physically meaningless) is treated as no
#: decay, protecting the decay constant alpha from underflowing and the tail
#: terms p2_t1/alpha and 1/alpha**2 from overflowing to inf.
NO_DECAY_SLOPE_DB_PER_S = -1e-7
