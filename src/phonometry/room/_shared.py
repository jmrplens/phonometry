#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the ISO 3382 impulse-response modules share before they measure.

Every ISO 3382-1:2009 measure starts from the same three steps: accept
the response and its calibration, find where the direct sound begins
(A.3.4) and split the response into bands (5.1 asks for at least the
octave bands from 125 Hz to 4 kHz). Doing them once here keeps the time
zero and the band axis of a decay time, a clarity index and a sound
strength measured from the same response identical, which is what lets
them be printed as rows of one table.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Any, cast

import numpy as np

from .._internal.resolve import apply_calibration
from .._internal.utils import _typesignal
from .._internal.validation import (
    require_finite_array,
    require_scalar,
)
from ..filters import OctaveFilterBank, nominal_frequencies

if TYPE_CHECKING:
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

#: Onset threshold: the direct sound starts where the squared IR first
#: rises to within 20 dB of its maximum (trigger point per ISO 3382-1:2009,
#: A.3.4, which places it where the signal first rises significantly above
#: the background but is more than 20 dB below the maximum; this detector
#: takes the first sample at/above the -20 dB edge, one sample inside that
#: bound, which errs early - the safe direction, see :func:`onset_index`).
ONSET_DB = 20.0

#: Fraction of the (onset-trimmed) response used to estimate the
#: background-noise level from its tail.
NOISE_TAIL_FRACTION = 0.1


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


def onset_index(p2: NDArray[np.float64]) -> int:
    """Index where the direct sound starts: first sample of the squared
    IR within :data:`ONSET_DB` of its maximum (trigger per ISO 3382-1, A.3.4).

    A.3.4 places the trigger where the signal first rises significantly
    above the background but is "more than 20 dB below the maximum"; this
    detector takes the first sample at or above the -20 dB edge, i.e. one
    sample inside that bound rather than the last sample outside it.
    Taking the *first* sample within the threshold makes the detector err
    early, which is the safe direction: a late onset that clips the direct
    sound is catastrophic for the early-to-late energy ratios (a +1 ms late
    onset can cost several dB on C50/C80 and tens of ms on Ts), whereas an
    early onset is essentially harmless. The clarity/definition/centre-time
    parameters therefore rely on a clean, impulsive direct arrival; a soft
    direct sound or pre-ringing from external processing can still push
    detection late.

    :param p2: The squared impulse response.
    :return: Index of the first sample of the direct sound.
    """
    peak = int(np.argmax(p2))
    threshold = p2[peak] * 10.0 ** (-ONSET_DB / 10.0)
    above = np.nonzero(p2[: peak + 1] >= threshold)[0]
    return int(above[0]) if above.size else peak


def noise_power(p2: NDArray[np.float64]) -> float:
    """Background-noise power estimated from the tail of the squared IR.

    :param p2: The squared impulse response.
    :return: Mean power of its last :data:`NOISE_TAIL_FRACTION`.
    """
    tail = max(1, round(p2.size * NOISE_TAIL_FRACTION))
    return float(np.mean(p2[-tail:]))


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
        self.fs = fs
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
            # The limits fall inside the one band: the nearest centres of the
            # narrowest series the bank builds are 2.9 % away.
            centre = float(self.frequencies[index])
            bank = OctaveFilterBank(
                fs=self.fs,
                fraction=self.fraction,
                order=6,
                limits=[centre * (1.0 - _ONE_BAND), centre * (1.0 + _ONE_BAND)],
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


def split_bands(
    x: NDArray[np.float64],
    fs: float,
    limits: tuple[float, float] | None,
    fraction: int | np.integer[Any],
    *,
    reverse: bool = False,
    lead: int = 0,
    trail: int = 0,
    name: str = "limits",
) -> tuple[NDArray[np.float64] | None, list[NDArray[np.float64]]]:
    """Split a response into IEC 61260 fractional-octave bands.

    :param x: The response, as a plain 1D array of samples.
    :param fs: Sample rate in Hz.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz, or ``None``
        to leave the response broadband.
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third octave).
    :param reverse: Filter the response reversed in time and reverse each
        band back (ISO 3382-1:2009, 4.2.2.3), so that a filter rings before a
        sound and not after it.
    :param lead: Zeros to put in front of the response before it is filtered,
        in samples; each band comes back with them.
    :param trail: Zeros to put behind the response, in samples, likewise.
    :param name: Name of the caller's own parameter, for the error messages.
    :return: ``(frequency, bands)``, the exact band centre frequencies in Hz
        and one array of ``lead + x.size + trail`` samples per band.
        ``frequency`` is ``None`` and ``bands`` holds the response between
        its zeros when ``limits`` is ``None``.
    :raises ValueError: If ``limits`` is not a pair, is not finite, or leaves
        no band below the Nyquist frequency.
    :raises TypeError: if ``limits`` holds a text or a value that is not a real number.
    """
    padded = np.pad(x, (lead, trail)) if lead or trail else x
    if limits is None:
        return None, [padded]
    _refuse_empty_limits(fs, limits, fraction, name)
    bank = OctaveFilterBank(
        fs=fs, fraction=fraction, order=6, limits=[limits[0], limits[1]]
    )
    filtered = bank.filter(
        padded[::-1] if reverse else padded,
        sigbands=True,
        detrend=False,
        calculate_level=False,
    )
    freqs, bands = filtered.frequencies, filtered.require_bands()
    # np.asarray, not a cast: a bank on the default calibration hands back
    # Signals, and every caller does array arithmetic on what comes out.
    band_signals = [np.asarray(band, dtype=np.float64) for band in bands]
    if reverse:
        band_signals = [band[::-1] for band in band_signals]
    if not band_signals:
        msg = (
            f"'{name}' {tuple(limits)} leaves no band below the Nyquist "
            f"frequency at fs={fs} Hz."
        )
        raise ValueError(msg)
    return np.asarray(freqs, dtype=np.float64), band_signals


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


#: Moving-average window (seconds) used to smooth the squared IR before
#: fitting the sloping line of ISO 3382-1:2009, 5.3.3, Equation (3).
SMOOTH_SECONDS = 0.010

#: The decay curve is only trusted down to noise floor + 10 dB.
TRUST_MARGIN_DB = 10.0

#: Minimum number of level samples for the degree-1 least-squares line fits.
MIN_LINE_FIT_POINTS = 2

#: Threshold on the fitted decay slope in dB/s: a slope at or shallower than
#: this (implying a T60 of ~6e8 s, physically meaningless) is treated as no
#: decay, protecting the decay constant alpha from underflowing and the tail
#: terms p2_t1/alpha and 1/alpha**2 from overflowing to inf.
NO_DECAY_SLOPE_DB_PER_S = -1e-7


def truncation(
    p2: NDArray[np.float64], fs: float, noise: float
) -> tuple[int, float, float]:
    r"""Truncation point and tail compensation (ISO 3382-1, 5.3.3, Eq. (3)).

    Fits a sloping line to the smoothed squared IR (in dB) between 5 dB
    below its peak and 10 dB above the noise level; the integration stops
    at the crossing ``t1`` of that line with the noise level, and the
    missing tail is compensated assuming an exponential decay with the
    fitted rate.

    :param p2: Squared impulse response, onset-trimmed.
    :param fs: Sample rate in Hz.
    :param noise: Background-noise power (same units as ``p2``).
    :return: ``(i1, tail_energy, tail_first_moment)`` where ``i1`` is the
        truncation sample, ``tail_energy`` approximates
        :math:`\int_{t_1}^{\infty} p^2 \, dt` and ``tail_first_moment``
        approximates :math:`\int_{t_1}^{\infty} t \, p^2 \, dt` (both in
        seconds units, i.e. energy = sum(p2)/fs).
    """
    n = p2.size
    no_truncation = (n, 0.0, 0.0)
    if noise <= 0.0:
        return no_truncation
    window = min(max(1, round(SMOOTH_SECONDS * fs)), n)
    cumulative = np.concatenate(([0.0], np.cumsum(p2)))
    smoothed = (cumulative[window:] - cumulative[:-window]) / window
    t_smooth = (np.arange(smoothed.size) + 0.5 * window) / fs
    tiny = np.finfo(np.float64).tiny
    level = 10.0 * np.log10(np.maximum(smoothed, tiny))
    noise_db = 10.0 * np.log10(noise)
    mask = (level <= level.max() - 5.0) & (level >= noise_db + TRUST_MARGIN_DB)
    if int(mask.sum()) < MIN_LINE_FIT_POINTS:
        return no_truncation
    slope, intercept = np.polyfit(t_smooth[mask], level[mask], 1)
    # A non-negative slope means no decay; a barely-negative slope (e.g.
    # -1e-16 dB/s from fitting near-constant noise) would make the decay
    # constant alpha underflow toward 0 and the tail terms p2_t1/alpha and
    # 1/alpha**2 overflow to inf. A slope of -1e-7 dB/s implies a T60 of
    # ~6e8 s, which is physically meaningless, so treat anything shallower
    # as no decay.
    if slope >= NO_DECAY_SLOPE_DB_PER_S:
        return no_truncation
    t1 = (noise_db - intercept) / slope
    i1 = min(max(round(t1 * fs), 2), n)
    # Exponential tail with the fitted rate: p2_fit(t) = 10^((a + b*t)/10),
    # decay constant alpha = -b*ln(10)/10 (1/s).
    alpha = -slope * np.log(10.0) / 10.0
    p2_t1 = 10.0 ** ((intercept + slope * (i1 / fs)) / 10.0)
    tail_energy = p2_t1 / alpha
    tail_moment = p2_t1 * (i1 / fs / alpha + 1.0 / alpha**2)
    return i1, float(tail_energy), float(tail_moment)
