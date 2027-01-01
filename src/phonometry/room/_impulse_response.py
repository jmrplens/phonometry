#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Impulse-response acquisition per BS EN ISO 18233:2006.

This module provides the deterministic-excitation front end for the "new
measurement methods" of ISO 18233: generate an excitation signal, play it
through the system under test, and recover the broadband impulse response
(IR) by deconvolution. Later processing (fractional-octave filtering,
Schroeder backward integration, reverberation time) consumes this IR.

Two excitation families are implemented:

* **Swept-sine (Annex B)**: an exponential sine sweep (ESS). The frequency
  rises exponentially with time, which mimics a pink-noise source
  (ISO 18233:2006, B.3.2) and is the recommended broadband excitation. The
  IR is recovered by linear (zero-padded, non-circular) spectral
  deconvolution (B.5, Figure B.3):
  :math:`H = Y \overline{X} / (|X|^2 + \text{reg})`. A
  Farina inverse-filter variant (``method="farina"``) convolves the
  recording with the time-reversed, amplitude-compensated sweep (B.5,
  Figure B.2). Because a low-to-high sweep places distortion products at
  negative arrival times, harmonic distortion is separated from the linear
  IR and discarded by keeping only the causal part (B.5). To *analyse*
  those discarded products instead (per-order harmonic responses and
  THD(f) from the same recording), see
  :func:`phonometry.electroacoustics.swept_sine_distortion`.

* **Maximum-length sequence (Annex A)**: an order-``N`` binary sequence of
  length :math:`2^N - 1` generated with a linear-feedback shift register
  (LFSR). Its circular autocorrelation is a near-perfect delta (A.1), so the
  IR of a periodically excited linear system is recovered by circular
  cross-correlation of the recorded period with the sequence
  (equivalent to the Hadamard-transform recovery of A.1).

Two further excitations from the transfer-function measurement literature
complete the family:

* **Complementary Golay pair**: two binary sequences of length
  :math:`L = 2^n` whose periodic autocorrelations sum to an *exact* delta of
  height :math:`2L` (Golay 1961; Havelock, Kuwano & Vorlaender (eds.), Handbook
  of Signal Processing in Acoustics, Springer 2008, Part I Ch. 6 by
  N. Xiang, Eq. (2)). Exciting the system with each code in turn and
  summing the two circular cross-correlations recovers the IR with zero
  correlation noise: the deterministic residue of each single-code
  correlation cancels identically, so only uncorrelated background noise
  remains (Xiang Eq. (4)). See :func:`golay_pair` and
  :func:`golay_impulse_response`.

* **Sweep with an arbitrary magnitude spectrum**: a swept sine synthesized
  in the frequency domain by shaping its group delay so the dwell time at
  each frequency is proportional to the desired spectral power
  (Mueller & Massarani, "Transfer-Function Measurement with Sweeps", JAES
  49(6), 2001, Secs. 4.2-4.3). The sweep keeps the near-ideal crest factor
  of a swept sine while following any prescribed emphasis (pink,
  noise-floor-matched, loudspeaker-equalizing, ...). See
  :func:`shaped_sweep_signal`; the recording is deconvolved with the
  ordinary spectral method of :func:`impulse_response`, or post-equalized
  with :func:`phonometry.signals.regularized_inverse_filter`.

The recovered IR is broadband; ISO 18233 6.3.2 requires subsequent
fractional-octave-band weighting (IEC 61260) before computing levels or
decay curves; that step belongs to downstream room-acoustics modules.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Literal, NamedTuple, overload

import numpy as np
from scipy import fft, signal

from .._internal.frozen import OwnsArrays, read_only
from .._internal.resolve import (
    apply_calibration,
    resolve_optional_pair_fs,
)
from .._internal.utils import _apply_fade, _typesignal
from .._internal.validation import (
    arrays_of,
    exactly_nonzero,
    real_array,
    real_number,
    refuse_text_beside_choice,
    require_choice,
    require_count,
    require_equal_shapes,
    require_fraction,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, published_by, warn_caller
from ._offset import constant_at_the_end
from ._shared import NOISE_TAIL_FRACTION

#: How an impulse response was measured: by spectral division or the Farina
#: deconvolution of a swept sine, by a maximum-length sequence, or by a
#: complementary Golay pair.
ExcitationMethod = Literal["spectral", "farina", "mls", "golay"]


@published_by("phonometry.room")
class ImpulseResponseWarning(PhonometryWarning):
    """A suspect recovered impulse response, such as one aliased by an MLS."""


if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.axes import Axes
    from numpy.typing import DTypeLike, NDArray

    from .._i18n import Language
    from .._internal.signal import Signal
    from .._internal.types import NumericArrayLike, TwoPanels

#: Warn from mls_impulse_response when the recovered IR still carries more than
#: this level (dB re its peak) in the last 10 % of the MLS period: an IR longer
#: than one period aliases circularly and this residual tail is the symptom.
_MLS_ALIAS_TAIL_DB = -35.0

#: A genuine (optionally faded) exponential sweep never ends in a run of
#: exact zeros; more trailing zeros than this small tolerance indicate the
#: reference was zero-padded (see the Farina guard in ``impulse_response``).
_FARINA_MAX_TRAILING_ZEROS = 8

#: Exclusive upper bound on the half-Hann ``fade`` fraction applied at each
#: end of a generated sweep (transient suppression, ISO 18233:2006 B.3.3;
#: end-pinning, Mueller & Massarani 2001, Sec. 4.2): at 0.5 the two fades
#: together would cover the whole signal and leave no un-faded sweep.
_MAX_FADE_FRACTION = 0.5

#: Where the silence before and after an excitation may end, as fractions of its
#: peak: 60 dB, 40 dB and 30 dB under it, tried in that order. The later ones are
#: for a reference captured with noise, or an offset, in its silence, and read
#: its sweep with white, pink or brown noise from 45 dB under it down.
_EXCITATION_SILENCES = (1e-3, 1e-2, 3e-2)

#: The stretches of equal length the frequency of an excitation is read in, and
#: those at each end, 15 %, that its law is not fitted on: a fade and the ends
#: of the analytic signal blur the frequency there.
_SWEEP_STRETCHES = 200
_SWEEP_END_STRETCHES = 30

#: The stretches from each end the half of a fade is looked for in, 30 %. The
#: longest fade a sweep takes is just under half of it (``_MAX_FADE_FRACTION``),
#: so its half lies within the first quarter.
_SWEEP_FADE_STRETCHES = 60

#: The stretches to each side of the middle its level is read in, 5 %: no fade
#: reaches the middle.
_SWEEP_MIDDLE_STRETCHES = 10

#: How far the median stretch of an exponential sweep may lie from its law, as a
#: fraction of the logarithm of the frequencies it spans. Sweeps that play 5
#: periods of their first frequency or more lie within 0.0044, those of 10
#: periods within 0.0030 through a band-pass of fourth order too, and those of
#: 200 within 0.0017 with noise 20 dB under. A sweep whose spectrum falls by 2.8
#: or 3.2 dB per octave and not by 3 dB lies at 0.007 and over, a linear one at
#: 0.036.
_SWEEP_LAW_MISFIT = 5e-3

#: How far over half the sampling rate a sweep that ends there may be read to
#: reach, as a fraction of it: the error of the reading.
_SWEEP_TOP_SLACK = 0.01

#: Of the envelope of a sweep: where a fade is half over, and where it has hardly
#: begun. The cycles of the sweep are counted from the first.
_FADE_HALF = 0.5
_FADE_FOOT = 0.1

#: A half-Hann fade, whose envelope goes as the square of a sine, starts this
#: many times the time from its foot to its half before its half.
_FADE_REACH = math.asin(math.sqrt(_FADE_HALF)) / (
    math.asin(math.sqrt(_FADE_HALF)) - math.asin(math.sqrt(_FADE_FOOT))
)

#: The first samples of an analytic signal, whose phase may jump half a turn
#: where the sine was cut and not faded.
_ANALYTIC_JUMP = 4

#: How many cycles a sweep may lack, at the end its first frequency is played
#: at, of those its law gives there. Of 2720 sweeps of 0.2 s to 10 s, faded up
#: to 30 %, those as generated, with an offset of 1 % or with noise 40 dB under
#: lack 0.05 at most, those with noise 20 dB under 0.10. Of 4995 shaped sweeps,
#: most with a step or a slope in their first octaves, 146 lack less, and in 22
#: of those, all of 1 s or less, a one-third octave they mean to play comes back
#: more than 0.1 dB low.
_SWEEP_MISSING_CYCLES = 0.1

#: How many cycles may stray from the law at that end, over all that was kept of
#: it, before the silence is looked for again closer to the peak. Without noise
#: a sweep strays by 0.50 at most, where the sine was cut at full level.
_SWEEP_STRAY_CYCLES = 0.5

#: How far under the frequency its law gives at its start a sweep is taken to
#: start, as a fraction of the logarithm of the frequencies it spans: 1.4 % for
#: 20 Hz to 20 kHz. Without noise the start is read within 0.02 octave of the
#: true one, high or low, and with this margin no bin inside the range moves in
#: sweeps of 0.25 s to 15 s with fades of any length the sweep takes.
_SWEEP_START_MARGIN = 2e-3

#: The order of the high-pass the division amounts to under the first frequency
#: of a sweep. Of 48 readings of T20 and T30 with each of nine noises, whose
#: power rises towards 0 Hz as 1 / f^2, 1 / f^4 or 1 / f^6 and stands from 20 dB
#: under the recording to 10 dB over it, a level floor gives up to 12 as valid
#: that are over 5 % off, and the first order 2, with noise steeper than 1 / f^2
#: and louder than the recording; orders 2, 3, 4 and 6 none. With the fourth what
#: comes back falls towards 0 Hz for any noise up to 1 / f^8, and it rings 2 dB
#: more than the second.
_HIGH_PASS_ORDER = 4

#: Minimum retained sample count for the frequency-domain shaped-sweep
#: synthesis -- the smallest signal its doubled FFT block (n_fft = next
#: power of two of 2*n_keep, Mueller & Massarani 2001, Sec. 4.2) is
#: prepared to synthesize.
_MIN_SHAPED_SWEEP_SAMPLES = 16

# Primitive-polynomial feedback taps (1-indexed register positions, highest
# tap == order) yielding maximum-length sequences. Values from the standard
# LFSR tables (Xilinx XAPP052, "Efficient Shift Registers, LFSR Counters,
# and Long Pseudo-Random Sequence Generators", P. Alfke, 1996; equivalent to
# the primitive-polynomial tables used by Rife & Vanderkooy, JAES 37 (1989),
# ISO 18233 Bibliography [16]).
_MLS_TAPS: dict[int, tuple[int, ...]] = {
    2: (2, 1),
    3: (3, 2),
    4: (4, 3),
    5: (5, 3),
    6: (6, 5),
    7: (7, 6),
    8: (8, 6, 5, 4),
    9: (9, 5),
    10: (10, 7),
    11: (11, 9),
    12: (12, 6, 4, 1),
    13: (13, 4, 3, 1),
    14: (14, 5, 3, 1),
    15: (15, 14),
    16: (16, 15, 13, 4),
    17: (17, 14),
    18: (18, 11),
    19: (19, 6, 2, 1),
    20: (20, 17),
}


@dataclass(frozen=True)
class ImpulseResponseResult(OwnsArrays):
    """Recovered broadband impulse response with its acquisition metadata.

    Returned by :func:`impulse_response` and :func:`mls_impulse_response`.
    The impulse response samples live in ``ir``; ``fs`` is the sample rate in
    Hz (or ``None`` when unknown, e.g. an MLS recovery called without one) and
    ``method`` records how the IR was obtained (``"spectral"``, ``"farina"``
    or ``"mls"``).

    A sweep deconvolved by :func:`impulse_response` also carries its
    ``reference`` and the length of the recording, ``n_recorded_samples``:
    hand the result itself to :func:`phonometry.room.room_parameters`,
    :func:`phonometry.room.decay_curve`, :func:`phonometry.room.decay_time`
    and the measures of ISO 3382-1:2009, Annex A, which read each band of it
    only as far as the recording still holds what the reference played in
    that band. Past the lag ``len(recorded) - len(reference) + 1`` a linear
    deconvolution (ISO 18233:2006, B.5) returns the response to a part of
    the sweep only, which fades, band after band, into a tail that reads as
    a long decay. ``np.asarray(result)``, ``result.ir``, a slice of it or a
    file written from it carry the samples alone, and are read as any
    measured response: on into that tail, except in a filtered band whose
    noise stands after the decay and falls at once. To read a file as the
    result, build one of its samples with the ``reference`` that was played and,
    as ``n_recorded_samples``, how many samples were recorded.

    The object implements :meth:`__array__`, so ``np.asarray(result)``
    yields the IR, and any array consumer, such as
    :func:`phonometry.speech.sti_from_impulse_response`, takes it. Indexing,
    ``len(result)`` and the ``size``/``ndim``/``shape``/``dtype`` attributes
    forward to ``ir``.

    :ivar method: One of ``"spectral"``, ``"farina"``, ``"mls"`` or ``"golay"``.
    :ivar reference: The excitation the response was deconvolved with, held
        as a read-only ``float64`` array; ``None`` for a periodic excitation,
        a full deconvolution sequence and a record built by hand without it.
    :ivar n_recorded_samples: Samples of the recording it was deconvolved
        from; ``None`` exactly where ``reference`` is.
    """

    ir: NDArray[np.float64]
    fs: float | None
    method: ExcitationMethod
    reference: NDArray[np.float64] | None = field(default=None, kw_only=True)
    n_recorded_samples: int | None = field(default=None, kw_only=True)

    if TYPE_CHECKING:

        def __init__(
            self,
            ir: NumericArrayLike,
            fs: float | None,
            method: ExcitationMethod,
            *,
            reference: NumericArrayLike | None = None,
            n_recorded_samples: int | None = None,
        ) -> None: ...

    def __post_init__(self) -> None:
        """Hold the impulse response as a read-only ``float64`` array.

        Whatever sequence it was given as: a list kept as given would answer
        ``len``, indexing and ``np.asarray`` as the list does, and leave the
        frozen record open to an ``append``. The reference is held the same
        way.

        :raises TypeError: if ``ir`` or ``reference`` holds a text or a value
            that is not a real number, or ``n_recorded_samples`` is not a
            whole number.
        :raises ValueError: if only one of ``reference`` and
            ``n_recorded_samples`` is given, the reference is not a
            non-empty 1-D array of finite samples, or the count is under 1.
        """
        ir = real_array(self.ir, "ir")
        object.__setattr__(self, "ir", read_only(ir))
        if (self.reference is None) != (self.n_recorded_samples is None):
            msg = (
                "'reference' and 'n_recorded_samples' go together: the "
                "recording is read as far as it holds the reference, which "
                "needs both, or neither for a response read whole."
            )
            raise ValueError(msg)
        if self.reference is not None:
            reference = real_array(self.reference, "reference")
            if reference.ndim != 1 or reference.size == 0:
                msg = (
                    "'reference' must be the excitation as a non-empty 1-D "
                    f"array; got shape {reference.shape}."
                )
                raise ValueError(msg)
            if not np.all(np.isfinite(reference)):
                msg = "'reference' must contain only finite samples."
                raise ValueError(msg)
            object.__setattr__(self, "reference", read_only(reference))
            count = require_count(self.n_recorded_samples, "n_recorded_samples")
            object.__setattr__(self, "n_recorded_samples", count)

    def __array__(
        self, dtype: DTypeLike | None = None, *, copy: bool | None = None
    ) -> NDArray[Any]:
        """Return the impulse response as an array (optionally recast)."""
        return np.asarray(self.ir, dtype=dtype, copy=copy)

    def __len__(self) -> int:
        """Number of impulse-response samples (the length of ``ir``'s last axis)."""
        return int(self.ir.shape[-1])

    # Mirrors ndarray indexing, whose key union numpy does not export.
    def __getitem__(self, key: Any) -> Any:  # noqa: ANN401
        """Forward indexing to ``ir``: ``result[key]`` yields ``ir[key]``."""
        return self.ir[key]

    @property
    def size(self) -> int:
        """Number of samples in the impulse response."""
        return int(self.ir.size)

    @property
    def ndim(self) -> int:
        return int(self.ir.ndim)

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(self.ir.shape)

    @property
    def dtype(self) -> np.dtype[np.float64]:
        return self.ir.dtype

    @overload
    def plot(
        self, ax: None = None, *, language: Language = "en", **kwargs: Any
    ) -> TwoPanels: ...

    @overload
    def plot(self, ax: Axes, *, language: Language = "en", **kwargs: Any) -> Axes: ...

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes | TwoPanels:
        """Plot the impulse response: waveform and log-magnitude decay.

        Draws the (normalised) time-domain waveform and, below it, the
        log-magnitude envelope in dB with a Schroeder energy-decay overlay.
        With ``ax`` given, only the decay panel is drawn on it. Requires
        matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` it drew on, or the tuple of two without ``ax``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_impulse_response

        check_language(language)
        return plot_impulse_response(self, ax=ax, language=language, **kwargs)


def sweep_signal(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    amplitude: float = 1.0,
    fade: float = 0.01,
) -> NDArray[np.float64]:
    r"""Generate an exponential sine sweep (ESS) with exact analytic phase.

    The instantaneous frequency rises exponentially from ``f1`` to ``f2``,
    :math:`f(t) = f_1 (f_2/f_1)^{t/T}`, so the time spent per octave is
    constant and the sweep mimics a pink-noise excitation
    (ISO 18233:2006, B.3.2). The phase is the closed-form integral of
    :math:`2 \pi f(t)` (Farina, AES 108th Conv., 2000; ISO 18233 Bibliography
    [14]), avoiding numerical phase accumulation.

    :param fs: Sampling frequency in Hz.
    :param f1: Start frequency in Hz (at or below the lowest band edge to be
        measured, ISO 18233 B.3.1). Must be > 0.
    :param f2: Stop frequency in Hz (at or above the highest band edge). Must
        satisfy :math:`f_1 < f_2 \le f_\mathrm{s}/2`.
    :param duration_s: Sweep duration in seconds. Any duration may be used; a
        longer sweep raises the effective signal-to-noise ratio (B.2, B.6).
    :param amplitude: Peak amplitude of the sweep. Default 1.0.
    :param fade: Half-Hann fade-in/out length as a fraction of the sweep
        duration, applied to suppress start/stop transients (B.3.3). Default
        0.01. Set to 0.0 to disable. Because the sweep frequency is
        logarithmic in time, the fades consume roughly ``fade*log2(f2/f1)``
        octaves at each band edge (the fade-out lands on the highest
        frequencies): with the default 0.01 the top ~29 dB of the highest
        band is unusable, so choose ``f1``/``f2`` with margin beyond the
        analysis range (ISO 18233 B.3.1) rather than relying on a smaller
        fade.
    :return: The sweep samples, length ``round(duration_s*fs)``.
    :raises TypeError: if ``f1``, ``f2``, ``fade`` or ``fs`` is not a single number.
    """
    require_scalar(fs, "fs")
    require_scalar(f1, "f1")
    require_scalar(f2, "f2")
    require_scalar(fade, "fade")
    if f1 <= 0.0:
        msg = "f1 must be positive"
        raise ValueError(msg)
    if f2 <= f1:
        msg = "f2 must be greater than f1"
        raise ValueError(msg)
    if f2 > fs / 2.0:
        msg = "f2 must not exceed the Nyquist frequency fs/2"
        raise ValueError(msg)
    if not 0.0 <= fade < _MAX_FADE_FRACTION:
        msg = "fade must be in [0, 0.5)"
        raise ValueError(msg)

    n = round(duration_s * fs)
    # The fewest values the step below can work with, not a quantity.
    if n < 2:  # noqa: PLR2004
        msg = "duration_s*fs must yield at least 2 samples"
        raise ValueError(msg)

    t = np.arange(n) / fs
    ts = n / fs
    ratio = f2 / f1
    # Instantaneous phase of the exponential sweep: the integral of a rate
    # that multiplies by f2/f1 over the sweep time.
    k = 2.0 * np.pi * f1 * ts / np.log(ratio)
    phase = k * (ratio ** (t / ts) - 1.0)
    sweep: NDArray[np.float64] = amplitude * np.sin(phase)

    if fade > 0.0:
        sweep = _apply_fade(sweep, fade)
    return sweep


def inverse_filter(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    amplitude: float = 1.0,
    fade: float = 0.01,
) -> NDArray[np.float64]:
    """Build the Farina inverse filter for an exponential sine sweep.

    The inverse filter is the time-reversed sweep multiplied by an amplitude
    envelope that rises by 6 dB/octave (``prop. to the instantaneous
    frequency``), which whitens the ESS's pink (-3 dB/octave) spectrum so
    that convolving the sweep with its inverse yields an impulse
    (ISO 18233:2006, B.5, Figure B.2; Farina 2000, Bibliography [14]). The
    filter is scaled to unit in-band magnitude: it is normalised by the
    median in-band magnitude of the compressed pulse ``sweep * inverse`` so
    that the deconvolution reproduces a system's true in-band level, matching
    the spectral-division convention (rather than a unit pulse peak).

    :param fs: Sampling frequency in Hz.
    :param f1: Sweep start frequency in Hz (same value used for the sweep).
    :param f2: Sweep stop frequency in Hz.
    :param duration_s: Sweep duration in seconds.
    :param amplitude: Peak amplitude used for the source sweep. Default 1.0.
    :param fade: Fade fraction used for the source sweep. Default 0.01.
    :return: The inverse-filter samples (same length as the sweep).
    """
    sweep = sweep_signal(fs, f1, f2, duration_s, amplitude=amplitude, fade=fade)
    n = sweep.size
    ts = n / fs
    t = np.arange(n) / fs
    ratio = f2 / f1
    # Reversed-sweep instantaneous frequency, normalised to f2:
    # f_rev(t) = f2 * (f1/f2) ** (t/T) = f2 * ratio ** (-t/T). Multiplying the
    # reversed sweep by f_rev(t)/f2 = ratio ** (-t/T) weights the spectrum by
    # a factor proportional to frequency (+6 dB/octave), which flattens the
    # ESS's pink (-3 dB/octave) magnitude so the compressed output is an
    # impulse (Farina 2000).
    env = ratio ** (-t / ts)  # decreases from 1 (at f2) to f1/f2 (at f1)
    inv = sweep[::-1] * env
    # Normalise so that the compressed pulse (sweep * inverse) has unit
    # magnitude across the sweep band. Scaling by the in-band gain (rather
    # than the pulse peak) makes the deconvolution reproduce a system's true
    # in-band level, matching the spectral-division convention.
    comp = signal.fftconvolve(sweep, inv)
    freqs = np.fft.rfftfreq(comp.size, d=1.0 / fs)
    band = (freqs >= f1) & (freqs <= f2)
    if not np.any(band):
        msg = (
            "no frequency bin falls within the sweep band [f1, f2]; the "
            "sweep is too short for this frequency resolution; increase "
            "'duration_s' or widen the (f1, f2) range."
        )
        raise ValueError(msg)
    gain = float(np.median(np.abs(np.fft.rfft(comp)[band])))
    if gain > 0.0:
        inv = inv / gain
    return inv


def _integer_sqrt(values: NDArray[np.intp]) -> NDArray[np.intp]:
    """The integer part of the square root of each integer, exactly."""
    root = np.sqrt(values).astype(np.intp)
    root[root * root > values] -= 1
    root[(root + 1) * (root + 1) <= values] += 1
    return root


def _slope_continued(
    near: NDArray[np.float64], further: NDArray[np.float64]
) -> NDArray[np.float64]:
    r"""What a spectrum that kept its slope plays beyond the nearer band.

    ``near`` and ``further`` are what the reference plays in two adjacent
    bands of the same frequency ratio, the nearer to the edge first. A power
    law plays in each such band ``near / further`` times what it plays in the
    one before, whatever its exponent, so beyond the nearer band it plays the
    sum of that geometric series, :math:`N^2 / (F - N)`. Where the further
    band holds no more than the nearer, the spectrum does not fall towards
    the edge and the series has no sum: infinity, which bounds nothing.
    """
    beyond = np.full(near.shape, np.inf)
    falls = further > near
    beyond[falls] = near[falls] * (near[falls] / (further[falls] - near[falls]))
    return beyond


def _reference_range(
    power: NDArray[np.float64], edge_fraction: float
) -> tuple[int, int, int]:
    """The reference's range, bins ``lower`` to ``upper - 1``, and the bin
    that halves its energy, as ``(lower, upper, middle)``.
    """
    size = power.size
    played = np.concatenate(([0.0], np.cumsum(power)))
    middle = int(np.searchsorted(played[1:], 0.5 * float(played[-1])))
    # Below bin k: what lies beyond (bins 0 to k - 1) against the octave above
    # it (bins k to 2k - 1), and against the slope of that octave and the next
    # (bins 2k to 4k - 1) continued. Where the next octave would pass the
    # middle, the two bands are the halves, of equal ratio, of bins k to
    # middle.
    low = np.arange(middle + 1)
    below = played[low]
    octave = played[np.minimum(2 * low, size)] - below
    end = np.minimum(4 * low, middle + 1)
    split = _integer_sqrt(low * end)
    expected = np.minimum(
        octave, _slope_continued(played[split] - below, played[end] - played[split])
    )
    lower = np.flatnonzero(below < edge_fraction * expected)
    n_below = int(lower[-1]) if lower.size else 0
    # Above bin k, the same mirrored: what lies beyond (bins k + 1 to the
    # last) against the bins that end at k, an octave or as many as lie
    # beyond, whichever is fewer, and against the slope of the two bands that
    # end at k and start a quarter of the way up to it, or at the middle. The
    # sums run from the top down: as differences from the whole, what a
    # reference plays 150 dB under its strongest frequency is rounding.
    tail = np.concatenate((np.cumsum(power[::-1])[::-1], [0.0]))
    high = np.arange(middle, size)
    end = high + 1
    above = tail[end]
    width = np.minimum(high - high // 2, size - 1 - high)
    inside = tail[end - width] - above
    start = np.maximum(-(-end // 4), middle)
    split = _integer_sqrt(end * start - 1) + 1
    expected = np.minimum(
        inside, _slope_continued(tail[split] - above, tail[start] - tail[split])
    )
    upper = np.flatnonzero(above < edge_fraction * expected)
    top = middle + int(upper[0]) + 1 if upper.size else size
    return n_below, top, middle


class _SweepLaw(NamedTuple):
    """The law an exponential sweep is read to follow.

    The lowest and the highest frequency, in cycles per sample, and two counts
    of cycles at the end the lowest is played at: those the sweep lacks of what
    the law gives from the half of its fade on, and those that stray from it
    over all that was kept.
    """

    lowest: float
    highest: float
    missing: float
    stray: float


def _law_above(reference: NDArray[np.float64], silence: float) -> _SweepLaw | None:
    """The law of the reference between its first and last sample over ``silence``.

    ``silence`` is a fraction of its peak. The frequency is read from the phase
    of the analytic signal, and the law is the straight line its logarithm goes
    as over the middle 70 %; ``None`` where it does not go as one, or where the
    line ends over half the sampling rate, which no sweep reaches and silence
    taken for a part of it does.

    The line is continued to where the sweep starts. That is the first sample
    kept, or before it by as much of a half-Hann fade as was left out with the
    silence, which the envelope tells: such a fade starts ``_FADE_REACH`` times
    the time from its foot to its half before its half.
    """
    level = np.abs(reference)
    loud = np.flatnonzero(level > silence * float(level.max()))
    if loud.size < 2 * _SWEEP_STRETCHES:
        return None
    swept = reference[loud[0] : loud[-1] + 1]
    analytic = signal.hilbert(swept, fft.next_fast_len(swept.size))[: swept.size]
    cycles = np.unwrap(np.angle(analytic)) / (2.0 * np.pi)
    envelope = np.abs(analytic)
    left_out = int(loud[0])
    if 2.0 * cycles[swept.size // 2] > cycles[0] + cycles[-1]:
        # More cycles in the first half than in the second: a downward sweep,
        # read from its end.
        cycles, envelope = -cycles[::-1], envelope[::-1]
        left_out = reference.size - 1 - int(loud[-1])
    ends = np.linspace(0, swept.size - 1, _SWEEP_STRETCHES + 1).astype(np.intp)
    read = slice(_SWEEP_END_STRETCHES, _SWEEP_STRETCHES - _SWEEP_END_STRETCHES)
    frequency = (np.diff(cycles[ends]) / np.diff(ends))[read]
    if not np.all(frequency > 0.0):
        return None
    times = (0.5 * (ends[1:] + ends[:-1]))[read]
    logarithm = np.log(frequency)
    offset, slope = (
        float(value) for value in np.polynomial.polynomial.polyfit(times, logarithm, 1)
    )
    span = slope * (swept.size - 1)
    misfit = float(np.median(np.abs(logarithm - (offset + slope * times))))
    highest = math.exp(offset + span)
    if misfit >= _SWEEP_LAW_MISFIT * span or highest > 0.5 * (1.0 + _SWEEP_TOP_SLACK):
        return None
    first = int(ends[_SWEEP_END_STRETCHES])
    middle = _SWEEP_STRETCHES // 2
    full = float(
        np.median(
            envelope[
                ends[middle - _SWEEP_MIDDLE_STRETCHES] : ends[
                    middle + _SWEEP_MIDDLE_STRETCHES
                ]
            ]
        )
    )
    reach = envelope[: int(ends[_SWEEP_FADE_STRETCHES])]
    half = _first_over(reach, _FADE_HALF * full, _ANALYTIC_JUMP)
    if half == reach.size:
        return None
    foot = min(_first_over(reach, _FADE_FOOT * full, 0), half)
    faded = min(max(_FADE_REACH * (half - foot) - half, 0.0), left_out)
    # The cycles from each sample to the first one the law was fitted from, by
    # the law and as played.
    line = np.exp(offset + slope * np.arange(first + 1)) / slope
    missing = (line[-1] - line) - (cycles[first] - cycles[: first + 1])
    return _SweepLaw(
        lowest=math.exp(offset - slope * faded),
        highest=highest,
        missing=float(missing[half if half < first else 0]),
        stray=abs(float(missing[0])),
    )


def _first_over(envelope: NDArray[np.float64], level: float, start: int) -> int:
    """The first sample from ``start`` over ``level``, or the length without one."""
    over = np.flatnonzero(envelope[start:] > level)
    return start + int(over[0]) if over.size else envelope.size


def _exponential_law(reference: NDArray[np.float64]) -> _SweepLaw | None:
    """The law of an exponential sweep, up or down; ``None`` for anything else.

    The spectrum of a short sweep does not show where it starts: one of 1 s from
    20 Hz falls away below it so slowly that no edge is seen. The time does, once
    the silence on both sides is taken off (:func:`_law_above`). Silence that
    holds noise is told by the cycles it adds, which are none the law gives, and
    is looked for again closer to the peak.

    A noise, an MLS, a linear sweep over more than about a third of an octave and
    two sweeps in a row follow no such law, and a sweep of one octave shows it
    only from about 15 periods of its first frequency on. Neither does a shaped
    sweep that plays its first octaves at a lower level than the law asks: it
    spends less time on them, so it lacks cycles there, and a start read off the
    law would lie over frequencies it means to play. That told every such sweep
    of 3 s and 10 s that was tried; in one of 1 s or less the lower octaves may
    be too few cycles to tell.
    """
    found = []
    for silence in _EXCITATION_SILENCES:
        law = _law_above(reference, silence)
        if law is None:
            continue
        found.append(law)
        if law.stray < _SWEEP_STRAY_CYCLES:
            break
    if not found:
        return None
    best = min(found, key=lambda law: law.stray)
    return best if best.missing < _SWEEP_MISSING_CYCLES else None


def _held_under_a_sweep(
    guarded: NDArray[np.float64],
    power: NDArray[np.float64],
    reference: NDArray[np.float64],
    size: int,
) -> NDArray[np.float64]:
    """``guarded`` raised under the first frequency of an exponential sweep.

    ``size`` is the length of the transform ``power`` was taken with. Nothing a
    sweep plays under its first frequency measures the system, so of what comes
    back from there no more is kept than a high-pass of fourth order at that
    frequency lets through: the floor of the power is what the sweep plays at
    it, and rises as the fourth power of the distance under it, by which the
    amplitude of the response falls. The two meet there, so the spectrum of the
    response has no step, which would ring for seconds. From that frequency up
    not a bin moves, whatever the fade of the sweep.

    ``guarded`` as it stands for a reference that is no exponential sweep
    (:func:`_exponential_law`).
    """
    law = _exponential_law(reference)
    if law is None:
        return guarded
    corner = law.lowest * size * (law.lowest / law.highest) ** _SWEEP_START_MARGIN
    bins = np.arange(math.ceil(corner))
    distance = corner / np.maximum(bins, 0.5)
    floor = float(power[bins.size]) * distance**_HIGH_PASS_ORDER
    held = guarded.copy()
    held[: bins.size] = np.maximum(guarded[: bins.size], floor)
    return held


def _guarded_power(
    power: NDArray[np.float64], edge_fraction: float
) -> NDArray[np.float64]:
    r"""The power the spectral division divides by.

    ``power`` is the one-sided :math:`\lvert X \rvert^2` of the reference on
    the division's grid. Inside the reference's range it is returned as it
    stands; outside it, on each side, it is never less than the least the
    reference plays inside the range on that side, so the division does not
    enhance the extraneous noise of the recording where the reference plays
    next to nothing (ISO 18233:2006, B.5; after Farina 2007, eq. (4), whose
    regularisation is small inside the sweep's range and large outside).

    The range ends, on each side, where what the reference plays beyond a
    frequency is less than ``edge_fraction`` of what it would play there had
    it gone on as it goes just inside. Two bounds say what that is, and the
    lesser counts. The first is what it plays in the band of the same width
    just inside, an octave at most: a reference that went on level would
    play as much beyond. The second continues its slope: where the octave
    just inside holds :math:`N` and the octave after it :math:`F`, a
    spectrum that goes as :math:`f^a` plays beyond them
    :math:`N^2 / (F - N)`, whatever :math:`a` is. So an emphasis slope is
    not an edge, however steep, and the kind ISO 18233:2006, 6.2.2.1, asks
    of a sweep, pink for a room and rising for sound insulation, keeps every
    band it covers; a fade and the skirt of a steep filter, which fall away
    faster than the slope they start with, are edges. The two octaves stop
    at the frequency that halves the reference's energy, past which they
    would read the other end of the range: from there on they are the two
    halves, of equal ratio, of what lies between. Scanning outwards from
    that frequency, the lower edge is the highest frequency below it where
    the condition holds and the upper edge the lowest above it.

    A spectrum that bends as an edge does reads as one: a rise steeper than
    about 12 dB per octave of magnitude that levels off inside the range, a
    fall steeper than about 18 dB per octave that starts inside it (the
    skirt of a filter of fourth order is one, that of a filter of second
    order is a slope), and a step in level within a third of an octave,
    from about 13 dB with two octaves of the range or more beyond the step,
    12 dB with one octave and 7 dB with a third of an octave. With 0.02
    rises of 18 dB per octave and falls of 24 dB per octave are read, and
    neither the fade of a sweep into the Nyquist frequency nor the lower
    edge of a sweep from 20 Hz shorter than 2 s is found, which 0.05 finds
    from 1.3 s.

    The comparison is local, and not a share of the reference's whole
    energy, because a share puts the edge inside a sweep with emphasis: such
    a sweep plays little at one end of its range, so a share of its whole
    energy lies inside the range there, and bands the sweep covers would be
    divided as if it did not.

    The floor is per side because one floor for both sides leaves the low
    side of a pink sweep enhanced by 23 to 36 dB. It is a maximum and not a
    weight, so not a bin moves where the reference plays at least the floor:
    a noise or MLS reference, which has no fall at its ends, is divided as
    before but at 0 Hz where it plays next to nothing there, as an MLS
    always does and a noise draw rarely.

    Under the first frequency of an exponential sweep that floor is too low,
    6 dB to 10 dB under what a sweep of 1 s to 15 s from 20 Hz to 20 kHz plays
    at it, and
    :func:`_held_under_a_sweep` raises it.
    """
    lower, upper, middle = _reference_range(power, edge_fraction)
    guarded = power.copy()
    if lower:
        guarded[:lower] = np.maximum(power[:lower], power[lower : middle + 1].min())
    if upper < power.size:
        guarded[upper:] = np.maximum(power[upper:], power[middle:upper].min())
    return guarded


def _spectral_divisor(
    power: NDArray[np.float64],
    reference: NDArray[np.float64],
    size: int,
    edge_fraction: float,
) -> NDArray[np.float64]:
    """What the spectral division divides by, before the Tikhonov term.

    ``power``, the power spectrum of ``reference`` by a transform of ``size``
    samples, held outside the reference's range (:func:`_guarded_power`) and
    under the first frequency of an exponential sweep
    (:func:`_held_under_a_sweep`); held nowhere with ``edge_fraction=0``.
    """
    guarded = _guarded_power(power, edge_fraction)
    if edge_fraction > 0.0:
        return _held_under_a_sweep(guarded, power, reference, size)
    return guarded


def _farina_deconvolve(
    rec: NDArray[np.float64],
    ref: NDArray[np.float64],
    fs: float,
    f_range: tuple[float, float] | None,
) -> NDArray[np.float64]:
    """Farina inverse-filter deconvolution (ISO 18233:2006, Figure B.2).

    Rebuilds the analytic inverse filter from ``ref`` and convolves it with the
    recording, returning the full sequence with the causal IR rolled to index
    0 (matching the spectral-method layout). Raises ``ValueError`` if
    ``f_range`` is missing or if ``ref`` is zero-padded (the correct input for
    the spectral method, which would silently produce a wrong inverse filter).
    """
    if f_range is None:
        msg = "method='farina' requires f_range=(f1, f2)"
        raise ValueError(msg)
    # A reference that was zero-padded to the recording length - the correct
    # input for method="spectral" - makes the rebuilt sweep longer than the
    # real excitation, silently producing a wrong inverse filter (the IR peak
    # is mislocated and orders of magnitude too small). Detect trailing
    # zero-padding and reject it: a genuine (optionally faded) sweep has no
    # trailing run of exact zeros.
    nonzero = np.flatnonzero(ref)
    last_nonzero = int(nonzero[-1]) if nonzero.size else -1
    n_trailing = ref.size - 1 - last_nonzero
    if n_trailing > _FARINA_MAX_TRAILING_ZEROS:
        msg = (
            f"method='farina' requires the unpadded excitation sweep as "
            f"'reference', but it ends in {n_trailing} zero samples "
            "(zero-padding to the recording length is only correct for "
            "method='spectral'). Pass the exact-length sweep from "
            "sweep_signal(), or use method='spectral'."
        )
        raise ValueError(msg)
    inv = inverse_filter(fs, f_range[0], f_range[1], ref.size / fs)
    conv = signal.fftconvolve(rec, inv)
    # The linear IR peaks where the inverse aligns with the sweep, at index
    # len(reference)-1. Roll it to index 0 so the layout matches the spectral
    # method (causal at 0, negative times in the tail).
    response: NDArray[np.float64] = np.roll(conv, -(ref.size - 1))
    return response


def _divide_spectra(
    rec: NDArray[np.float64],
    ref: NDArray[np.float64],
    regularization: float,
    edge_fraction: float,
) -> NDArray[np.float64]:
    """The recording deconvolved by the spectrum of its reference.

    :param rec: The recording.
    :param ref: The reference.
    :param regularization: What is added to the power of the reference, over its
        largest.
    :param edge_fraction: The limit at the edges of a sweep, 0 for none.
    :return: The response, its negative times at the end.
    """
    n = rec.size + ref.size - 1
    spec_x = np.fft.rfft(ref, n=n)
    spec_y = np.fft.rfft(rec, n=n)
    power = np.abs(spec_x) ** 2
    reg = regularization * float(power.max())
    divisor = _spectral_divisor(power, ref, n, edge_fraction)
    return np.fft.irfft(spec_y * np.conj(spec_x) / (divisor + reg), n=n)


def _warn_offset(
    rec: NDArray[np.float64],
    ref: NDArray[np.float64],
    fs: float | None,
    *,
    method: str,
    edge_fraction: float,
) -> None:
    """Warn of a recording on an offset that the division makes a tail of.

    The offset is what a record cut at its direct sound is read for
    (:func:`phonometry.room._offset.constant_at_the_end`), and is told where it
    stands over what the end of the recording holds about it. At that level it took at
    most 2.6 dB of the range of the 63 Hz octave in 72 recordings of a room of 1 s with
    a noise reference, their background 40 dB to 80 dB under the peak. One ten times
    over it takes 6 dB to 13 dB.

    Two divisions take it out, and no octave from 63 Hz up loses anything: the one
    held under the first frequency of an exponential sweep
    (:func:`_held_under_a_sweep`), and that of Farina, by a sweep too, which leaves a
    constant 100 dB or more under the peak.

    Exact zeros put before the recording, as where it is aligned, never stood on the
    offset. They are left out of where it is read, and have to be left out before the
    mean is taken off, which would leave a step where they end: under a noise reference
    and after 480 of them ``remove_dc`` gives the 63 Hz octave back none of its range.

    :param rec: The recording, as it is deconvolved.
    :param ref: The reference.
    :param fs: Sample rate in Hz, or ``None``.
    :param method: How it is deconvolved.
    :param edge_fraction: The limit of the spectral division, 0 for none.
    """
    if method == "farina":
        return
    padding = int(np.argmax(exactly_nonzero(rec)))
    rec = rec[padding:]
    offset = constant_at_the_end(rec, fs)
    end = rec[-max(round(NOISE_TAIL_FRACTION * rec.size), 1) :]
    stands_over = abs(offset) > float(np.std(end))
    if not stands_over:
        return
    if edge_fraction > 0.0 and _exponential_law(ref) is not None:
        return
    under_peak = 20.0 * math.log10(float(np.max(np.abs(rec))) / abs(offset))
    cure = (
        "Leave out the exact zeros it starts with, which never stood on it, and pass "
        "remove_dc=True to subtract the mean of the rest: the response then starts "
        "that many samples earlier."
        if padding
        else "Pass remove_dc=True to subtract the mean of the recording."
    )
    warn_caller(
        f"The recording ends on a constant offset {under_peak:.0f} dB under its peak. "
        "It does not deconvolve into an offset but into the offset through the inverse "
        "filter, a low-frequency artefact along the whole response that can take the "
        f"range of its low bands. {cure}",
        ImpulseResponseWarning,
    )


@overload
def impulse_response(
    recorded: Signal | NumericArrayLike,
    reference: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    method: Literal["farina"],
    f_range: tuple[float, float],
    regularization: float = ...,
    edge_fraction: float = ...,
    remove_dc: bool = ...,
    length: int | None = ...,
    return_full: bool = ...,
) -> ImpulseResponseResult: ...


@overload
def impulse_response(
    recorded: Signal | NumericArrayLike,
    reference: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    method: Literal["spectral", "farina"] = ...,
    f_range: tuple[float, float] | None = ...,
    regularization: float = ...,
    edge_fraction: float = ...,
    remove_dc: bool = ...,
    length: int | None = ...,
    return_full: bool = ...,
) -> ImpulseResponseResult: ...


def impulse_response(
    recorded: Signal | NumericArrayLike,
    reference: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    method: Literal["spectral", "farina"] = "spectral",
    f_range: tuple[float, float] | None = None,
    regularization: float = 1e-6,
    edge_fraction: float = 0.05,
    remove_dc: bool = False,
    length: int | None = None,
    return_full: bool = False,
) -> ImpulseResponseResult:
    r"""Recover the broadband impulse response by sweep deconvolution.

    Implements the linear (non-circular) deconvolution of ISO 18233:2006,
    B.5. Both signals are zero-padded to ``len(recorded)+len(reference)-1``
    to avoid circular convolution (B.5). The causal IR occupies the start of
    the result; distortion products from a low-to-high sweep fall at negative
    arrival times (the wrapped tail) and are discarded by returning only the
    causal part (B.5).

    :param recorded: Recorded system response to the sweep. Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples, so the recovered impulse response comes out in pascals per
        unit of excitation.
    :param reference: The emitted sweep (excitation signal). Accepts a
        :class:`phonometry.io.Signal` for the rate; it is the excitation
        rather than a measurement, so a calibration factor on it is not
        applied.
    :param fs: Sampling frequency in Hz. Optional for the default spectral
        division, which is sample-rate agnostic and only stores the rate on
        the result so that a plot can label its time axis; **required** for
        ``method="farina"``, which rebuilds the analytic inverse filter and
        so needs the rate to know what its band edges mean. Either record
        may be a :class:`~phonometry.io.Signal` and supply it, an explicit
        value that disagrees with one raises, and two Signals recorded at
        different rates are refused rather than arbitrated.
    :param method: ``"spectral"`` for spectral division
        :math:`H = Y \overline{X} / (\max(\lvert X \rvert^2, m) + \text{reg})`
        (Figure B.3, default), where :math:`m` is zero inside the
        reference's range and, outside it, the least the reference plays
        inside the range on that side, or more under the first frequency of
        an exponential sweep (``edge_fraction``); or ``"farina"``
        for convolution with the analytic inverse filter (Figure B.2). The
        Farina method requires ``f_range`` and the **exact-length, unpadded**
        excitation sweep as ``reference`` (it rebuilds the inverse filter from
        ``reference.size/fs`` as the sweep duration); a reference zero-padded
        to the recording length, the correct input for the spectral method,
        is rejected with a ``ValueError`` because it would silently produce a
        wrong inverse filter. It also assumes the reference sweep was
        generated with the default ``amplitude``/``fade`` of
        :func:`sweep_signal`; a non-unit amplitude or custom fade yields a
        scaled IR, so use the spectral method in that case.
    :param f_range: ``(f1, f2)`` of the sweep, required for ``method="farina"``
        to rebuild the inverse filter; ignored for the spectral method.
    :param regularization: Tikhonov term added to the denominator, expressed
        as a fraction of the peak spectral energy
        :math:`\max(\lvert X \rvert^2)` (spectral
        method only). Default 1e-6. It bounds the division where the
        reference plays nothing at all inside its range (a tone, a comb);
        what lies outside the range is ``edge_fraction``'s.
    :param edge_fraction: Where the reference's range ends (spectral method
        only): on each side, where what the reference plays beyond a frequency
        is less than this fraction of what it would play there had it gone on
        as it goes just inside, level or with the slope of the two octaves
        just inside, whichever leaves less. A fade and the skirt of a steep
        filter are edges; a slope is not, however steep. Outside the range the
        division never divides by less than the least the reference plays
        inside it on that side, so the noise of the recording there is not
        enhanced (ISO 18233:2006, B.5; after Farina 2007). Not a frequency
        changes inside the range: a noise reference, an MLS and a sweep that
        reaches 0 Hz or the Nyquist frequency with no fade have no edge there
        and are divided as before, but for the 0 Hz bin of an MLS, or of a
        noise draw that plays next to nothing there; a sweep with emphasis,
        however steep its slope, keeps its range, and the one-third octaves it
        covers move by 0.03 dB at most; a 6 s sweep of :func:`sweep_signal`
        from 20 Hz to 20 kHz keeps every frequency from 20 Hz to 18.8 kHz. What
        lies outside comes back weighted by the reference's own spectrum and
        not equalised: a band inside a fade reads low (an exponential sweep
        that ends exactly on the upper edge of a one-third-octave band reads
        it 0.8 dB low), and a system of bare impulses comes back limited to
        the sweep's range, as ``method="farina"`` returns it. Sweep past the
        bands you read (B.3.1), or pass 0 for the plain division. A spectrum
        that bends as an edge does reads as one: a rise steeper than about
        12 dB per octave that levels off inside the range, a fall steeper than
        about 18 dB per octave that starts inside it, or a step in level
        within a third of an octave, from about 13 dB, and from less when
        little of the range lies beyond it (7 dB with a third of an octave);
        0.02 reads rises of 18 dB and falls of 24 dB per octave, and no longer
        finds the fade of a sweep into the Nyquist frequency.

        An exponential sweep, up or down, is held besides under the first
        frequency it plays, whatever fraction over 0 is given. That frequency
        is read from the time and not from the spectrum, where a short sweep
        falls away so slowly that no edge is seen. Silence before or after
        the sweep does not hide it, nor does the noise a captured reference
        holds in that silence while it stays 45 dB or more under the level of
        the sweep; trim one with more. What comes back from under it falls as
        through a high-pass of fourth order there, so noise that rises towards
        the low frequencies does not read as a decay: with a sweep of 1 s from
        20 Hz and noise falling as 1/f^2 20 dB under it, a room of 1.00 s reads
        a broadband T20 of 1.00 s, and 3.50 s by the plain division. The end of
        the range rings, which moves EDT, C50, C80, D50 and Ts in the bands
        next to it: after a sweep of 1 s from 20 Hz, C80 in the 31.5 Hz octave
        lies 1.7 dB from the room's on average and up to 4 dB, and EDT 7 % and
        up to 16 %. Read those five in bands whose lower edge lies an octave
        above the first frequency or more; T20 and T30 stay within 2 % there.
        Not held so are a noise, an MLS, a linear sweep, two sweeps in a row, a
        sweep of an octave or less shorter than some 15 periods of its first
        frequency, and a shaped sweep that plays its first octaves lower than
        the rest of it asks. One of these last of 1 s or less may be too short
        to be told, and the lowest one-third octaves it plays then come back
        low: pass 0 for it. A linear sweep that
        fades in over several octaves (from 20 Hz, over its first 200 Hz) has
        no lower edge at all, for its fade is a slope. Default 0.05.
    :param remove_dc: Subtract the mean of the recording before
        deconvolving, with either method. An offset does not deconvolve into
        an offset but into the offset through the inverse filter, a
        low-frequency artefact along the whole response (Novak et al. 2015,
        Sec. A.2.3). An exponential sweep is not divided by at 0 Hz
        (``edge_fraction``), so it is for the Farina filter and for the other
        references. A recording that ends on an offset over its noise is told
        of with those other references, and not with the Farina filter, where
        it costs the octaves from 63 Hz up less than 1 dB of range. The mean
        is taken off every sample, so leave out first any exact zeros put before
        the recording, which never stood on its offset. Default
        False: the mean of a recording is also what the system passes at 0 Hz,
        so taking it off a take with no offset changes it where the reference
        reaches 0 Hz and the system passes it.
    :param length: Number of samples of the causal IR to return. Defaults to
        ``len(recorded)``. Ignored when ``return_full`` is True.
    :param return_full: If True, return the full deconvolution sequence
        (causal IR at index 0, negative-time distortion products in the
        tail) instead of the trimmed causal IR. Default False.
    :return: An :class:`ImpulseResponseResult` wrapping the recovered impulse
        response, with the reference and the length of the recording unless
        ``return_full`` is True. Hand the result itself to the room
        functions: they read each band of it only as far as the recording
        holds what the reference played in that band (ISO 18233:2006, B.2
        and B.5). ``np.asarray(result)``, ``result.ir``, a slice or a file
        carry the samples alone, and are read as any measured response, on
        into the tail where no band shows its noise fall at once: a cut at
        ``len(recorded) - len(reference) + 1`` is right only where the
        silence after the sweep holds the whole decay.
    :raises TypeError: if ``method`` is not a text, or ``regularization`` or
        ``edge_fraction`` is not a single number.
    :raises ValueError: if ``edge_fraction`` is not in [0, 1), if a record
        is empty or not one-dimensional, or if ``method="farina"`` is not
        given ``fs`` and ``f_range`` or is given a zero-padded reference.
    :warns ImpulseResponseWarning: with ``method="spectral"`` and without
        ``remove_dc``, when the recording ends on a constant offset over its
        noise and the reference is no exponential sweep, or
        ``edge_fraction`` is 0.
    """
    require_scalar(regularization, "regularization")
    edge_fraction = require_fraction(edge_fraction, "edge_fraction")
    require_choice(method, "method", ("spectral", "farina"))
    fs = resolve_optional_pair_fs(
        recorded, reference, fs, names=("recorded", "reference")
    )
    rec = apply_calibration(recorded, _typesignal(recorded, name="recorded"))
    ref = _typesignal(reference, name="reference")
    if rec.ndim != 1 or ref.ndim != 1:
        msg = "'recorded' and 'reference' must be one-dimensional."
        raise ValueError(msg)
    if rec.size == 0 or ref.size == 0:
        msg = "'recorded' and 'reference' must be non-empty."
        raise ValueError(msg)
    out_len = length if length is not None else rec.size
    if remove_dc:
        rec = rec - float(np.mean(rec))

    if method == "spectral":
        full = _divide_spectra(rec, ref, regularization, edge_fraction)
    elif method == "farina":
        if fs is None:
            msg = (
                "method='farina' requires fs: unlike the spectral division, "
                "it rebuilds the analytic inverse filter, which is defined "
                "in hertz. Pass fs, or hand a Signal that carries it"
            )
            raise ValueError(msg)
        full = _farina_deconvolve(rec, ref, fs, f_range)
    else:
        msg = f"unknown method {method!r}"
        raise ValueError(msg)

    if return_full:
        result = ImpulseResponseResult(ir=np.asarray(full), fs=fs, method=method)
    else:
        result = ImpulseResponseResult(
            ir=np.asarray(full[:out_len]),
            fs=fs,
            method=method,
            reference=ref,
            n_recorded_samples=rec.size,
        )
    # After every refusal: the advisory is for a result that stands.
    if not remove_dc:
        _warn_offset(rec, ref, fs, method=method, edge_fraction=edge_fraction)
    return result


def mls_signal(order: int | np.integer[Any]) -> NDArray[np.float64]:
    """Generate a maximum-length sequence (MLS) of the given order.

    A Fibonacci LFSR with primitive-polynomial feedback taps produces a
    binary sequence of length ``2**order - 1`` whose circular
    autocorrelation is a near-perfect periodic delta
    (ISO 18233:2006, A.1). The binary values are mapped to ``+1``/``-1``.

    :param order: Register length ``N`` (2 to 20). The sequence length is
        ``2**order - 1``.
    :return: The bipolar MLS samples (values in ``{-1.0, +1.0}``).
    :raises ValueError: if ``order`` is not a whole number from 2 to 20.
    :raises TypeError: if ``order`` is a flag, a text or an array where an
        order goes.
    """
    order = require_count(order, "order", at_least=None)
    if order not in _MLS_TAPS:
        msg = f"order must be one of {sorted(_MLS_TAPS)} (got {order})"
        raise ValueError(msg)
    taps = _MLS_TAPS[order]
    length = (1 << order) - 1
    # LFSR state as a boolean register, seeded with all ones (any non-zero
    # seed produces the same sequence up to a cyclic shift).
    state = np.ones(order, dtype=np.int8)
    out = np.empty(length, dtype=np.float64)
    tap_idx = [t - 1 for t in taps]
    for i in range(length):
        bit = state[-1]
        out[i] = 1.0 - 2.0 * bit  # 0 -> +1, 1 -> -1
        feedback = 0
        for t in tap_idx:
            feedback ^= state[t]
        state[1:] = state[:-1]
        state[0] = feedback
    return out


def mls_impulse_response(
    recorded: Signal | NumericArrayLike,
    mls: Signal | NumericArrayLike,
    *,
    length: int | None = None,
    fs: float | None = None,
) -> ImpulseResponseResult:
    """Recover an impulse response from a periodic MLS excitation.

    The recording must span an integer number of MLS periods; the periods
    are averaged (raising the effective signal-to-noise ratio by 3 dB per
    doubling, ISO 18233:2006, 6.3.6) and the IR is obtained by circular
    cross-correlation of the averaged period with the sequence, normalised by
    ``2**N`` (A.1). Because the sequence is periodic, the recovery is a
    circular deconvolution: a system IR longer than one period aliases back
    into the record (A.1).

    :param recorded: Recorded response, length a multiple of ``2**N - 1``.
        Accepts a :class:`phonometry.io.Signal`, whose
        calibration is applied to the samples, so the recovered impulse
        response comes out in pascals per unit of excitation.
    :param mls: The excitation sequence returned by :func:`mls_signal`.
        Accepts a :class:`phonometry.io.Signal` for the rate; it is the
        excitation rather than a measurement, so a calibration factor on it
        is not applied.
    :param length: Number of IR samples to return. Defaults to the sequence
        length ``2**N - 1``.
    :param fs: Optional sample rate in Hz, stored on the result so that
        :meth:`ImpulseResponseResult.plot` can label a time axis in seconds
        (the recovery itself is sample-rate agnostic). Default ``None``.
        Either record may be a :class:`~phonometry.io.Signal` and supply it
        instead; an explicit value that disagrees with one raises, and two
        Signals recorded at different rates are refused rather than
        arbitrated.
    :return: An :class:`ImpulseResponseResult` wrapping the recovered impulse
        response. It behaves like the raw IR array for every downstream
        consumer and adds :meth:`ImpulseResponseResult.plot`.

    .. note::
        An :class:`ImpulseResponseWarning` is emitted when the recovered IR retains significant
        energy at the end of the period (a circular-aliasing symptom). The
        tail-RMS heuristic is advisory: a high ambient noise floor in the
        recording raises the tail RMS on its own and can trigger a
        false positive even when the IR fits within one period, so treat the
        warning as a prompt to check the noise floor and MLS order rather than
        a definitive aliasing diagnosis.
    """
    fs = resolve_optional_pair_fs(recorded, mls, fs, names=("recorded", "mls"))
    rec = apply_calibration(recorded, _typesignal(recorded, name="recorded"))
    seq = _typesignal(mls, name="mls")
    if rec.ndim != 1 or seq.ndim != 1:
        msg = "'recorded' and 'mls' must be one-dimensional."
        raise ValueError(msg)
    if rec.size == 0 or seq.size == 0:
        msg = "'recorded' and 'mls' must be non-empty."
        raise ValueError(msg)
    period = seq.size
    if rec.size % period != 0:
        msg = "recorded length must be a positive multiple of the MLS length"
        raise ValueError(msg)
    # Average the recorded periods (synchronous averaging, ISO 18233 6.3.6).
    averaged = rec.reshape(-1, period).mean(axis=0)
    # Circular cross-correlation: DFT{corr} = conj(SEQ) * REC.
    spec = np.conj(np.fft.rfft(seq)) * np.fft.rfft(averaged)
    corr = np.fft.irfft(spec, n=period)
    ir = corr / (period + 1.0)  # normalise by 2**N so the delta peaks at 1

    # Circular-aliasing guard: if the system IR is longer than one MLS period
    # it folds back into the record (A.1). The symptom is undecayed energy in
    # the last part of the period; warn (do not raise) so short-order misuse is
    # visible instead of silently biasing the result.
    _warn_alias_tail(ir, period, "MLS", "Use a higher MLS order.")
    out = _periodic_output(ir, period, length)
    return ImpulseResponseResult(ir=out, fs=fs, method="mls")


def _warn_alias_tail(
    ir: NDArray[np.float64], period: int, excitation: str, remedy: str
) -> None:
    """Warn when a circularly recovered IR keeps energy at the period end.

    A system IR longer than one excitation period aliases back into the
    record under any circular (periodic) deconvolution; the symptom is
    undecayed energy in the last 10 % of the period. Warn (do not raise) so
    short-period misuse is visible instead of silently biasing the result.
    """
    peak = float(np.max(np.abs(ir)))
    if peak <= 0.0:
        return
    tail = ir[int(0.9 * period) :]
    tail_rms = float(np.sqrt(np.mean(tail**2)))
    if tail_rms > peak * 10.0 ** (_MLS_ALIAS_TAIL_DB / 20.0):
        warn_caller(
            f"Recovered {excitation} impulse response still has energy near "
            f"the end of the {period}-sample period "
            f"({20 * np.log10(tail_rms / peak):.0f} dB re peak, above "
            f"{_MLS_ALIAS_TAIL_DB:.0f} dB): the impulse response is likely "
            f"longer than one period and aliases circularly. {remedy}",
            ImpulseResponseWarning,
        )


def _periodic_output(
    ir: NDArray[np.float64], period: int, length: int | None
) -> NDArray[np.float64]:
    """Trim or periodically extend a one-period IR to ``length`` samples."""
    out_len = length if length is not None else period
    if out_len <= period:
        out = ir[:out_len]
    else:
        # Periodic extension for requests longer than one period.
        reps = (out_len + period - 1) // period
        out = np.tile(ir, reps)[:out_len]
    return np.asarray(out)


# Largest supported Golay order: 2**22 samples per code (~87 s at 48 kHz)
# keeps the pair comfortably in memory while covering any realistic IR.
_GOLAY_MAX_ORDER = 22

#: Band-edge taper width of the shaped sweep's magnitude, in octaves. The
#: half-cosine roll-off lives *outside* the requested band, so the target
#: magnitude is honoured across all of ``[f1, f2]`` (Mueller & Massarani
#: 2001, Sec. 4.2: band-limiting the synthesis magnitude avoids the ripple
#: of an abrupt spectral start/stop).
_SHAPED_EDGE_OCTAVES = 1.0 / 6.0


def golay_pair(
    order: int | np.integer[Any],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    r"""Generate a complementary Golay pair of length ``2**order``.

    Built with the append recursion of Golay (1961): starting from
    ``a1 = (+1, +1)``, ``b1 = (+1, -1)``, each step appends ``b`` to ``a``
    and ``-b`` to ``a`` (Havelock, Handbook of Signal Processing in
    Acoustics, Springer 2008, Part I Ch. 6 (N. Xiang), Eq. (1)). The pair is
    *complementary*: the sum of the two periodic autocorrelations is exactly
    :math:`2L` at zero lag and exactly zero everywhere else (Xiang Eq. (2)):
    an algebraic identity, not an approximation, unlike the near-delta
    autocorrelation of an MLS.

    :param order: Number of recursion steps ``n`` (1 to 22). Each code has
        :math:`L = 2^{\text{order}}` samples.
    :return: The pair ``(a, b)`` as bipolar float arrays (values ``+1/-1``).
    :raises TypeError: if ``order`` is not a single number.
    """
    order = require_count(order, "order", at_least=None)
    if not 1 <= order <= _GOLAY_MAX_ORDER:
        msg = f"order must be between 1 and {_GOLAY_MAX_ORDER} (got {order})"
        raise ValueError(msg)
    a = np.array([1.0, 1.0])
    b = np.array([1.0, -1.0])
    for _ in range(order - 1):
        a, b = np.concatenate((a, b)), np.concatenate((a, -b))
    return a, b


def golay_impulse_response(
    recorded_a: Signal | NumericArrayLike,
    recorded_b: Signal | NumericArrayLike,
    pair: tuple[NumericArrayLike, NumericArrayLike],
    *,
    length: int | None = None,
    fs: float | None = None,
) -> ImpulseResponseResult:
    r"""Recover an impulse response from a complementary Golay-pair excitation.

    Each code of the pair is emitted periodically (as with an MLS, record in
    the steady state: at least one settling period before acquisition); the
    recorded periods of each code are averaged and the IR is the sum of the
    two circular cross-correlations, normalised by :math:`2L` (Havelock 2008,
    Part I Ch. 6 (N. Xiang), Eq. (4) and the measurement procedure of
    Fig. 2):

    .. math::

       h = \operatorname{IFFT}\!\left[ \overline{A}\, \operatorname{FFT}(y_a)
       + \overline{B}\, \operatorname{FFT}(y_b) \right] / (2L)

    Because the pair's autocorrelations are *exactly* complementary
    (Xiang Eq. (2)), the recovery has no correlation noise: for a noiseless
    linear time-invariant system the IR is exact to machine precision,
    whereas an MLS leaves a small deterministic residue. Uncorrelated
    background noise is only attenuated by the averaging, and the price is
    a doubled excitation time and two steady states, which makes the pair
    more exposed to time variance than a single sweep (Xiang, Sec. 2).

    :param recorded_a: Recorded response to the periodic ``a`` code; its
        length must be a positive multiple of the code length ``L``.
    :param recorded_b: Recorded response to the periodic ``b`` code; its
        length must be a positive multiple of ``L`` (the period counts of
        the two recordings may differ). Both recordings accept a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples, so the recovered impulse response comes out in pascals per
        unit of excitation; two Signals recorded at different rates are
        refused rather than arbitrated.
    :param pair: The complementary pair ``(a, b)`` from :func:`golay_pair`,
        each code an array or a sequence of numbers.
    :param length: Number of IR samples to return. Defaults to ``L``;
        longer requests are periodic extensions.
    :param fs: Optional sample rate in Hz, stored on the result so that
        :meth:`ImpulseResponseResult.plot` can label a time axis in seconds
        (the recovery itself is sample-rate agnostic). Default ``None``.
        Either record may be a :class:`~phonometry.io.Signal` and supply it
        instead; an explicit value that disagrees with one raises, and two
        Signals recorded at different rates are refused rather than
        arbitrated.
    :return: An :class:`ImpulseResponseResult` (``method="golay"``). It
        behaves like the raw IR array for every downstream consumer and
        adds :meth:`ImpulseResponseResult.plot`.

    .. note::
        As with any periodic (circular) recovery, a system IR longer than
        one code period aliases back into the record; an
        :class:`ImpulseResponseWarning` flags undecayed energy at the end
        of the period (see the note in :func:`mls_impulse_response` about
        the heuristic's noise-floor false positives).
    """
    fs = resolve_optional_pair_fs(
        recorded_a, recorded_b, fs, names=("recorded_a", "recorded_b")
    )
    code_a, code_b = (_typesignal(c, name="pair") for c in pair)
    if code_a.ndim != 1 or code_b.ndim != 1:
        msg = "both Golay codes must be one-dimensional."
        raise ValueError(msg)
    period = code_a.size
    # A Golay code takes two samples at least.
    if period < 2 or code_b.size != period:  # noqa: PLR2004
        msg = (
            "'pair' must hold two equal-length codes of at least 2 samples "
            "(use golay_pair())."
        )
        raise ValueError(msg)
    responses = []
    for name, rec_in, code in (
        ("recorded_a", recorded_a, code_a),
        ("recorded_b", recorded_b, code_b),
    ):
        rec = apply_calibration(rec_in, _typesignal(rec_in, name=name))
        if rec.ndim != 1:
            msg = f"'{name}' must be one-dimensional."
            raise ValueError(msg)
        if rec.size == 0 or rec.size % period != 0:
            msg = (
                f"'{name}' length must be a positive multiple of the "
                f"{period}-sample code length"
            )
            raise ValueError(msg)
        # Synchronous averaging of the recorded periods (as with the MLS).
        averaged = rec.reshape(-1, period).mean(axis=0)
        # Circular cross-correlation: DFT{corr} = conj(CODE) * REC.
        responses.append(np.conj(np.fft.rfft(code)) * np.fft.rfft(averaged))
    # Complementary sum, normalised by 2L (Xiang Eq. (4)).
    ir = np.fft.irfft(responses[0] + responses[1], n=period) / (2.0 * period)

    _warn_alias_tail(ir, period, "Golay", "Use a higher Golay order.")
    out = _periodic_output(ir, period, length)
    return ImpulseResponseResult(ir=out, fs=fs, method="golay")


@dataclass(frozen=True)
class ShapedSweepResult(OwnsArrays):
    """A sweep synthesized to follow an arbitrary target magnitude spectrum.

    Returned by :func:`shaped_sweep_signal`. The playable samples live in
    ``signal``; the object implements :meth:`__array__`, so it can be passed
    straight to a sound-card writer or as the ``reference`` of
    :func:`impulse_response` (spectral method). The synthesis metadata
    (the frequency grid, the band-limited magnitude actually imposed on the
    spectrum and the group delay that encodes the sweep's time-frequency
    trajectory, Mueller & Massarani 2001, Secs. 4.2-4.3) travels with
    the result, together with the achieved crest factor.

    :ivar signal: The sweep samples (peak ``amplitude``).
    :ivar fs: Sample rate, in Hz.
    :ivar frequencies: Frequency grid of the synthesis FFT, in Hz.
    :ivar magnitude: Band-limited magnitude imposed on the synthesis
        spectrum, normalised to a peak of 1 (linear).
    :ivar group_delay: Synthesized group delay ``tau_G(f)`` on
        :attr:`frequencies`, in seconds: the time at which each frequency
        is swept through.
    :ivar f_range: ``(f1, f2)`` band covered by the sweep, in Hz.
    :ivar crest_factor_db: Peak-to-RMS ratio over the sweep's central
        (constant-envelope) interval, in dB. A time-domain swept sine has
        the ideal 3.01 dB; the frequency-domain synthesis stays close to
        it (Mueller & Massarani 2001, Sec. 4.3: normally below 4 dB).
        Their figure assumes the slight magnitude smoothing the paper
        applies before synthesis, which this module does not implement:
        typical shaped sweeps here measure about 4.2-4.3 dB.
    """

    #: The units the field names do not say, as the docstring gives them.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {"f_range": "Hz", "group_delay": "s"}
    )

    signal: NDArray[np.float64]
    fs: float
    frequencies: NDArray[np.float64]
    magnitude: NDArray[np.float64]
    group_delay: NDArray[np.float64]
    f_range: tuple[float, float]
    crest_factor_db: float

    def __post_init__(self) -> None:
        """Reject synthesis metadata that does not lie on one frequency grid.

        The three arrays are the synthesis FFT grid written down three times:
        the magnitude is the band-limited target evaluated bin by bin on
        :attr:`frequencies`, and the group delay is the running sum of that
        magnitude's power over the same bins, so the length they share is the
        grid's own and nothing downstream re-derives the pairing.

        The spectrum panel of :meth:`plot` normalises the target to its
        in-band maximum by masking :attr:`frequencies` for the band and
        applying that mask to the dB curve built from :attr:`magnitude`.
        A grid and a magnitude of different lengths stop there, in either
        direction, with numpy's ``IndexError`` about a boolean index and two
        axis sizes, a message that names neither field nor the result they
        came from. :attr:`group_delay` has no reader at all: the plot never
        opens it, so a trajectory of the wrong length raises nothing anywhere
        and travels out to the caller, whose own pairing of it against
        :attr:`frequencies` is what finally fails, one call site away from the
        synthesis that built it.

        The rank half is the silent one. A magnitude of shape ``(bin, 2)``
        carries one row per bin and so passes every length check above, and
        the plot draws its second column as a second dashed curve under the
        single "Synthesis target" legend entry, having first normalised both
        by the larger of the two, which pushes the genuine target down by the
        distance between the columns (12 dB for a second column four times the
        first) while the Welch spectrum, normalised on its own, stays put. The
        sweep is then read as missing a target it actually follows.

        :raises ValueError: if the grid, the imposed magnitude and the group
            delay span different numbers of bins, or one of them carries an
            extra axis.
        """
        require_ranks(self, frequencies=1, magnitude=1, group_delay=1)
        require_same_length(
            self, "frequencies", "magnitude", "group_delay", axis="frequency bin"
        )

    def __array__(
        self, dtype: DTypeLike | None = None, *, copy: bool | None = None
    ) -> NDArray[Any]:
        """Return the sweep samples as an array (optionally recast)."""
        return np.asarray(self.signal, dtype=dtype, copy=copy)

    def __len__(self) -> int:
        """Number of sweep samples (the length of ``signal``'s last axis)."""
        return int(self.signal.shape[-1])

    # Mirrors ndarray indexing, whose key union numpy does not export.
    def __getitem__(self, key: Any) -> Any:  # noqa: ANN401
        """Forward indexing to ``signal``: ``result[key]`` yields ``signal[key]``."""
        return self.signal[key]

    @property
    def size(self) -> int:
        """Number of samples in the sweep."""
        return int(self.signal.size)

    @overload
    def plot(
        self, ax: None = None, *, language: Language = "en", **kwargs: Any
    ) -> TwoPanels: ...

    @overload
    def plot(self, ax: Axes, *, language: Language = "en", **kwargs: Any) -> Axes: ...

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes | TwoPanels:
        """Plot the sweep waveform and its spectrum against the target.

        Two stacked panels: the time-domain waveform, and the sweep's Welch
        magnitude spectrum overlaid on the synthesis target (both in dB re
        their in-band maximum). With ``ax`` given, only the spectrum panel
        is drawn on it. Requires matplotlib
        (the ``[plot]`` extra).

        :param language: Label language, ``"en"`` (default) or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_shaped_sweep

        check_language(language)
        return plot_shaped_sweep(self, ax=ax, language=language, **kwargs)


def _shaped_target_db(
    target: str | tuple[NumericArrayLike, NumericArrayLike],
    freqs: NDArray[np.float64],
    f_range: tuple[float, float],
) -> NDArray[np.float64]:
    r"""Evaluate the target magnitude, in dB, on the synthesis grid.

    Named targets: ``"white"`` is flat; ``"pink"`` falls 3 dB per octave in
    magnitude (:math:`-10 \log_{10}(f/f_1)`), the spectrum of the classical
    logarithmic sweep (Mueller & Massarani 2001, Sec. 4). An arbitrary
    target is a ``(frequencies, magnitude_db)`` pair, interpolated
    linearly in dB over log-frequency and held constant beyond its ends. A
    text that is not a ``str`` (``b"pink"``, a text among the numbers of the
    pair) is refused before the numbers are read, and so is anything that is
    not a pair of arrays, each with the parameter's name.
    """
    safe = np.maximum(freqs, freqs[1] if freqs.size > 1 else 1.0)
    if isinstance(target, str):
        if require_choice(target, "target", ("white", "pink")) == "white":
            return np.zeros_like(freqs)
        return np.asarray(-10.0 * np.log10(safe / f_range[0]))
    refuse_text_beside_choice(target, "target", ("white", "pink"))
    t_freq, t_db = arrays_of(
        target,
        "target",
        "one of ('white', 'pink') or a (frequencies, magnitude_db) pair of two arrays",
        2,
    )
    # The number is a count of array axes, not a quantity.
    if t_freq.ndim != 1 or t_freq.size < 2:  # noqa: PLR2004
        msg = (
            "'target' must be a (frequencies, magnitude_db) pair of 1-D "
            "arrays with at least 2 points."
        )
        raise ValueError(msg)
    require_equal_shapes(
        "shaped_sweep_signal",
        {"frequencies": t_freq.shape, "magnitude_db": t_db.shape},
        "frequency",
    )
    if np.any(t_freq <= 0.0) or np.any(np.diff(t_freq) <= 0.0):
        msg = "target frequencies must be positive and increasing"
        raise ValueError(msg)
    if not np.all(np.isfinite(t_db)):
        msg = "target magnitudes must be finite"
        raise ValueError(msg)
    return np.asarray(np.interp(np.log10(safe), np.log10(t_freq), t_db))


def _band_edge_taper(
    freqs: NDArray[np.float64], f_range: tuple[float, float], fs: float
) -> NDArray[np.float64]:
    """Half-cosine band-edge weights (1 inside ``f_range``, 0 far outside).

    The tapers roll off over ``_SHAPED_EDGE_OCTAVES`` octaves *outside* the
    band, so the requested range keeps the full target magnitude; the upper
    taper is clipped at Nyquist. DC is always zeroed (a real periodic
    signal cannot carry an arbitrary DC magnitude).
    """
    f1, f2 = f_range
    ratio = 2.0**_SHAPED_EDGE_OCTAVES
    lo_start = f1 / ratio
    hi_stop = min(f2 * ratio, fs / 2.0)
    weight = np.zeros_like(freqs)
    inside = (freqs >= f1) & (freqs <= f2)
    weight[inside] = 1.0
    below = (freqs >= lo_start) & (freqs < f1)
    if np.any(below):
        x = np.log2(freqs[below] / lo_start) / np.log2(f1 / lo_start)
        weight[below] = 0.5 - 0.5 * np.cos(np.pi * x)
    above = (
        (freqs > f2) & (freqs <= hi_stop)
        if hi_stop > f2
        else np.zeros_like(freqs, dtype=bool)
    )
    if np.any(above):
        x = np.log2(freqs[above] / f2) / np.log2(hi_stop / f2)
        weight[above] = 0.5 + 0.5 * np.cos(np.pi * x)
    weight[0] = 0.0
    return weight


def shaped_sweep_signal(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    target: Literal["white", "pink"]
    | tuple[NumericArrayLike, NumericArrayLike] = "pink",
    amplitude: float = 1.0,
    start_delay: float | None = None,
    fade: float = 0.01,
) -> ShapedSweepResult:
    r"""Synthesize a sweep with an arbitrary target magnitude spectrum.

    Implements the frequency-domain sweep construction of
    Mueller & Massarani ("Transfer-Function Measurement with Sweeps", JAES
    49(6), 2001, Secs. 4.2-4.3): the magnitude of the synthesis spectrum is
    set to the band-limited target, and the group delay grows in proportion
    to the target's spectral power (Eqs. (11)-(12)):

    .. math::

       \tau_\mathrm{G}(f) = \tau_\mathrm{G}(f - df) + C\, |H(f)|^2

       C = \frac{\tau_\mathrm{G}(f_{\text{end}}) - \tau_\mathrm{G}(f_{\text{start}})}
       {\sum |H|^2}

    so the sweep dwells on each frequency for a time proportional to the
    energy it must radiate there and its temporal envelope stays nearly
    constant: the crest factor stays close to a swept sine's ideal
    3.01 dB regardless of the spectral shape (Sec. 4.3). The phase is the
    integral of the group delay, corrected to land on a real spectrum at
    Nyquist (Eq. (10)), and the sweep is obtained by inverse FFT over a
    block at least double the sweep length so the pre-ringing of the
    band-limited spectrum cannot fold onto the sweep's tail (Sec. 4.2).

    Deconvolve the recording with :func:`impulse_response`
    (``method="spectral"``), passing ``np.asarray(result)`` zero-padded as
    the reference, exactly as with :func:`sweep_signal`; the sweep's
    coloration divides out, so the target emphasis only re-weights the
    measurement's noise floor (that is its purpose: SNR shaping).

    :param fs: Sampling frequency in Hz.
    :param f1: Start frequency of the sweep band in Hz. Must be > 0. The
        magnitude rolls off over 1/6 octave *below* ``f1`` (clipped at the
        first FFT bin), so the full target level holds across ``[f1, f2]``.
    :param f2: Stop frequency in Hz. Must satisfy :math:`f_1 < f_2 \le f_\mathrm{s}/2`;
        keep some margin below Nyquist so the upper roll-off has room.
    :param duration_s: Sweep duration :math:`\tau_\mathrm{G}(f_2) - \tau_\mathrm{G}(f_1)` in
        seconds.
        The returned signal is slightly longer (lead-in plus tail margin,
        see ``start_delay``).
    :param target: The magnitude shape: ``"pink"`` (default; 3 dB per
        octave falling, the classical room-measurement emphasis),
        ``"white"`` (flat), or a ``(frequencies, magnitude_db)`` pair of
        arrays interpolated in dB over log-frequency (only the shape
        matters; any overall offset is normalised away).
    :param amplitude: Peak amplitude of the returned sweep. Default 1.0.
    :param start_delay: Group delay assigned to ``f1``, in seconds; the
        same margin is left after ``tau_G(f2)``, so the signal lasts
        ``duration_s + 2*start_delay``. The sweep spreads slightly beyond its
        nominal start (Sec. 4.2: the group delay of the lowest bin "should
        not be set to zero"), so the default ``0.05*duration_s`` gives the
        first half-wave room to evolve.
    :param fade: Half-Hann fade-in/out length as a fraction of the returned
        signal, applied to pin the ends to zero (Sec. 4.2). Default 0.01;
        0.0 disables.
    :return: A :class:`ShapedSweepResult` wrapping the sweep samples and
        the synthesis metadata (grid, imposed magnitude, group delay,
        crest factor).
    :raises TypeError: if ``amplitude``, ``duration_s``, ``f1``, ``f2``, ``fade`` or
        ``fs`` is not a single number, or ``target`` is neither a text nor a
        pair of arrays of numbers (a ``bytes``, ``None``, a text among the
        numbers).
        ``start_delay`` is refused the same way when it is not one real number.
    """
    require_scalar(amplitude, "amplitude")
    require_scalar(fade, "fade")
    require_scalar(duration_s, "duration_s")
    require_scalar(fs, "fs")
    fs_v = float(fs)
    if fs_v <= 0.0:
        msg = "fs must be positive"
        raise ValueError(msg)
    require_scalar(f1, "f1")
    if f1 <= 0.0:
        msg = "f1 must be positive"
        raise ValueError(msg)
    require_scalar(f2, "f2")
    if f2 <= f1:
        msg = "f2 must be greater than f1"
        raise ValueError(msg)
    if f2 > fs_v / 2.0:
        msg = "f2 must not exceed the Nyquist frequency fs/2"
        raise ValueError(msg)
    if duration_s <= 0.0:
        msg = "duration_s must be positive"
        raise ValueError(msg)
    if amplitude <= 0.0:
        msg = "amplitude must be positive"
        raise ValueError(msg)
    if not 0.0 <= fade < _MAX_FADE_FRACTION:
        msg = "fade must be in [0, 0.5)"
        raise ValueError(msg)
    lead = (
        0.05 * duration_s
        if start_delay is None
        else real_number(start_delay, "start_delay")
    )
    if lead <= 0.0:
        msg = "start_delay must be positive"
        raise ValueError(msg)

    # FFT block at least double the total signal so low-frequency
    # pre-ringing folding to "negative times" stays clear of the tail
    # (Mueller & Massarani 2001, Sec. 4.2).
    total = duration_s + 2.0 * lead
    n_keep = round(total * fs_v)
    if n_keep < _MIN_SHAPED_SWEEP_SAMPLES:
        msg = "duration_s*fs must yield at least 16 samples"
        raise ValueError(msg)
    n_fft = int(2 ** np.ceil(np.log2(2 * n_keep)))
    freqs = np.asarray(np.fft.rfftfreq(n_fft, 1.0 / fs_v), dtype=np.float64)
    if not np.any((freqs >= f1) & (freqs <= f2)):
        msg = (
            "no frequency bin falls within [f1, f2]; lengthen 'duration_s' or "
            "widen the (f1, f2) range."
        )
        raise ValueError(msg)

    # Band-limited target magnitude (linear, normalised to peak 1).
    target_db = _shaped_target_db(target, freqs, (float(f1), float(f2)))
    magnitude = 10.0 ** (target_db / 20.0) * _band_edge_taper(
        freqs, (float(f1), float(f2)), fs_v
    )
    magnitude /= float(np.max(magnitude))

    # Group delay grows with the spectral power (Eqs. (11)-(12)); the
    # cumulative sum is the discrete form of the bin-by-bin recursion.
    power = magnitude**2
    tau = lead + duration_s * np.cumsum(power) / float(np.sum(power))

    # Phase = -2*pi * integral of the group delay; then force the Nyquist
    # phase onto a multiple of pi with a linear-in-f correction (Eq. (10)).
    df = fs_v / n_fft
    phase = -2.0 * np.pi * df * np.cumsum(tau)
    phase -= phase[0]
    residual = phase[-1] - np.pi * np.round(phase[-1] / np.pi)
    phase -= residual * freqs / (fs_v / 2.0)

    spectrum = magnitude * np.exp(1j * phase)
    sweep = np.fft.irfft(spectrum, n=n_fft)[:n_keep]
    if fade > 0.0:
        sweep = _apply_fade(sweep, fade)
    sweep *= amplitude / float(np.max(np.abs(sweep)))

    # Crest factor over the constant-envelope interval [lead, lead+seconds].
    # A tiny 'duration_s' next to a dominant 'start_delay' can round the two
    # edges onto the same sample, leaving an empty (or single-sample) core
    # that would make the statistic blow up; fall back to the whole
    # retained sweep in that degenerate case.
    core = sweep[round(lead * fs_v) : round((lead + duration_s) * fs_v)]
    # The fewest values the step below can work with, not a quantity.
    if core.size < 2:  # noqa: PLR2004
        core = sweep
    rms = float(np.sqrt(np.mean(core**2)))
    crest_db = 20.0 * np.log10(float(np.max(np.abs(core))) / rms)

    return ShapedSweepResult(
        signal=sweep,
        fs=fs_v,
        frequencies=freqs,
        magnitude=magnitude,
        group_delay=tau,
        f_range=(float(f1), float(f2)),
        crest_factor_db=crest_db,
    )
