#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Decay analysis of one band of an impulse response (ISO 3382-1:2009, ISO 3382-2:2008).

What :mod:`phonometry.room.acoustics` and :mod:`phonometry.room.auditorium`
share once a response is accepted: where its direct sound starts, how one band
of it becomes a decay curve, and how a decay time is read from that curve.

**The start of the direct sound** is found once, on the broadband response
(ISO 3382-1:2009, A.3.4: "where the signal first rises significantly above the
background but is more than 20 dB below the maximum"), and every band and
every measure counts its time from it. The first sample within 20 dB of the
maximum bounds that point from above, so every integral whose lower limit is
t = 0 opens 1 ms before it, where the clause puts the start.

**Decay times** are read from the backward integral of the squared band
signal (5.3.3, Equation (1)). The band signal is obtained with the
time-reversal technique (4.2.2.3; ISO 3382-2:2008, 7.3 NOTE), one pass of the
filter over the reversed response, which rings before a sound and not after
it; the integral therefore starts before the direct sound, so that 0 dB is the
whole energy of the band (Clause 6). The integration stops where a line fitted
to the squared response crosses the background noise, and the part cut off is
added as the constant C of Equation (3), computed from the rate of the last
10 dB above the noise, as the paragraph after that equation recommends. The
noise power is also subtracted from the samples before that point. 5.3.3 does
not prescribe the subtraction; Clause 6 admits it ("Other algorithms that
provide similar results may be used").

**A constant offset of the background**, the DC a microphone or an
interface adds, is a step where a reversed filter starts: the filter starts
from rest on the last sample of the record. In the 100 Hz one-third octave,
with the offset 40 dB under the peak, the response of the filter to that
step stands 12 dB under the maximum of the band at the end of the record,
past :data:`END_GUARD_BANDWIDTHS`; the noise of the last tenth reads 14 dB
high, the line fitted to the decay never crosses it, and the tail C
continues a line of T = 231 s that holds 47 % of the energy. A record that
ends in its background (:func:`ends_in_its_background`), with nothing of its
own in its last tenth over the offset, has the mean of that last tenth taken
from every sample whose energy is measured (:func:`background_offset`). A
record that ends in sound is left as it is: the mean of its end is sound,
not offset. The tests that read the record itself, where it ends, where its
sound starts and whether a stretch is digital silence, read it as it was
given.

**A response that ends in separate arrivals**, a direct sound and reflections
with digital silence between them (:func:`ends_in_arrivals`), holds neither a
background noise for the truncation to find nor a decay for its line to
follow: the "noise" of its last tenth is the ringing of the filter around its
last arrivals, and a line through the ringing of separate arrivals continues
past the record a decay that is not there, or meets that ringing before the
later arrivals and cuts them off. Such a band is integrated whole, as
Equation (1) reads with no noise, and C, D and Ts are then those of the
record.

**A response cut by a window** and followed by zeros ends on its own decay,
and the level of its last tenth is that of the decay there: a line fitted to
the first part of a two-slope decay meets it as it would meet a noise. 5.3.3
truncates and compensates "if the level of the background noise is known",
and the end of a window is not that level. Digital silence after the record
says that it was recorded whole, so each band holds the energy of its
samples, nothing taken out and nothing added, unless it ends in its
background (:func:`_meets_its_background`). The decay times are still read
from the truncated integral, and the early decay time from the compensated
curve wherever no noise was found.

**The early curve** follows A.3.4 and A.3.5: "time-window the broadband
impulse response before any filtering". The energy a band filter delivers
when it is fed the broadband response from sample j on is
:math:`\lVert g * (x\,1_{m \ge j})\rVert^2`, with g the impulse response of
the filter. Written with the autocorrelation r of g it is a running sum of the
increments

.. math::

   e[m] = x[m] \sum_{u \ge 0} K[u]\, x[m + u], \qquad
   K[0] = r[0],\; K[u] = 2\, r[u]

so one convolution gives the curve for every j. The early decay time, the
late energy of a clarity index and the centre time are read from it; the
early energy of a clarity index is the energy of the window itself, cut and
filtered alone (:func:`window_energy`).

The standards print no worked example of this chain. It is anchored in closed
form: a damped mode at the centre of a band, a pair of impulses, an
exponential decay.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy import fft, signal

from .._internal.boundary import settled
from .._internal.validation import exactly_nonzero
from ._shared import (
    MIN_LINE_FIT_POINTS,
    NO_DECAY_SLOPE_DB_PER_S,
    NOISE_TAIL_FRACTION,
    TRUST_MARGIN_DB,
)

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from ._shared import BandBank

#: The start of the direct sound is the first sample of the squared broadband
#: response within this many decibels of its maximum (ISO 3382-1:2009, A.3.4:
#: the start is "more than 20 dB below the maximum", which this sample bounds
#: from above). A lower threshold follows the background instead of the
#: sound: with one 40 dB under the maximum, an artefact 45 dB down and 200 ms
#: early became the onset.
ONSET_BELOW_PEAK_DB = 20.0

#: Level of the maximum over the noise before it under which the onset cannot
#: be trusted, in dB: the 20 dB of the threshold and 15 dB for the peaks of
#: the noise. Exact at 40 dB; wrong by 0.49 s at 30 dB in the measured case.
ONSET_MIN_SNR_DB = 35.0

#: Seconds before the onset at which every integral with lower limit t = 0
#: starts, so that the edge of the window falls in the background and not
#: inside the rise of the direct sound. The time origin stays at the onset.
ONSET_GUARD_S = 0.001

#: Samples the noise before the direct sound must hold to be estimated,
#: exact zeros not counted.
_MIN_PRE_ROLL_SAMPLES = 16

#: A record that starts at its sound has no background before it. What comes
#: before the maximum is taken for background there only when it lies within
#: this many decibels of the level the record ends at; above it, it is sound.
#: The same margin, read the other way, says whether a record ends in its
#: background: its last tenth no more than this above the noise before the
#: sound (:func:`ends_in_its_background`).
_BACKGROUND_OVER_TAIL_DB = 10.0

#: Decibels under the whole energy of a band at which the tail cut off at its
#: noise must lie for that noise to be believed in a record that digital
#: silence follows and that holds no background before its sound to compare
#: its end with. The 30 dB of decay ISO 3382-1:2009, A.2.1 asks an integral
#: to reach.
_BELIEVED_TAIL_DB = -30.0

#: Exact zeros a record must end with for them to be digital silence put
#: after it, which says it was recorded whole, and not a sample of its own
#: sound that rounded to zero: one record of 3.5 s in 16 bits, of a hall
#: whose noise stands 66 dB under its peak, ends in a single zero.
_MIN_SILENCE_SAMPLES = 16

#: The median of a squared Gaussian variable over its mean.
_MEDIAN_OVER_MEAN_OF_SQUARE = 0.4549

#: Zeros in front of a response filtered in reverse, in reciprocal bandwidths:
#: the room the filter needs to ring before the direct sound.
REVERSED_LEAD_BANDWIDTHS = 8.0

#: Where the backward integral of a reversed pass starts, in reciprocal
#: bandwidths before the onset. Started at the onset it discards the energy
#: the filter put before it (39 % in one measured band) and moves the 0 dB
#: reference; 6/B leaves 30 dB (octave) and 38 dB (one-third octave) less
#: than the band energy outside.
INTEGRATION_LEAD_BANDWIDTHS = 6.0

#: Reciprocal bandwidths at the end of a reversed band signal that are not
#: used: the filter starts there on whatever the record ends with, and a
#: record cut during the decay ends on a step.
END_GUARD_BANDWIDTHS = 4.0

#: Length of the boxcar that smooths the squared response before the decay
#: line is fitted, in reciprocal bandwidths, and its floor in seconds. With
#: 10 ms in every band, T30 read 30 % long in the 50 Hz one-third octave.
SMOOTH_BANDWIDTHS = 8.0
MIN_SMOOTH_S = 0.010

#: Length of the early-curve kernel, and of the zeros a window is given to
#: ring down into, in reciprocal bandwidths. 20/B is already exact to
#: 1e-5 dB; 30/B leaves 144 dB less than the band energy outside.
KERNEL_BANDWIDTHS = 30.0

#: Span above the noise, in dB, of the part of the squared response the rate
#: of the tail is read from (ISO 3382-1:2009, 5.3.3: "a level 10 dB higher
#: than the level at t1").
_LATE_RATE_SPAN_DB = 10.0

#: Samples the late-rate line needs at least, and the seconds they must span.
_MIN_LATE_RATE_POINTS = 5
_MIN_LATE_RATE_S = 0.010

#: A late rate is taken only within a factor of two of the rate of the whole
#: decay line; outside it the line's own rate stands.
_LATE_RATE_BOUNDS = (0.5, 2.0)

#: A record is stored on a grid when its smallest non-zero magnitude, the
#: step, lies at least 40 dB under its largest and every non-zero sample is a
#: whole number of steps to within this many steps, as an int16, 24-bit, 12-bit
#: or 10-bit record read as fractions of full scale is.
_GRID_MAX_STEP_OVER_PEAK = 1e-2
_GRID_TOLERANCE_STEPS = 1e-6
#: The spacing of doubles near one: a span of more steps than the tolerance
#: over it cannot be told a whole number of them.
_DOUBLE_EPSILON = float(np.finfo(np.float64).eps)

#: A stretch of a record stored on a grid holds quantised noise, not separate
#: arrivals, when at least this many of its samples are not zero and their
#: median magnitude lies under this many steps: a noise under half a step
#: leaves most samples at zero and nearly all the others one step away, 97 %
#: of them at 0.6 step rms.
_QUANTISED_NOISE_MIN_SAMPLES = 10
_QUANTISED_NOISE_MAX_MEDIAN_STEPS = 1.5

#: Samples a band must hold between the start of its integration and the end
#: of what can be used of it; fewer and nothing is estimated.
_MIN_BAND_SAMPLES = 4

#: The decay line is fitted from this many decibels under the smoothed peak.
_LINE_START_BELOW_PEAK_DB = 5.0

#: Decibels the decay line must fall over the part it is fitted to. A part
#: that offers less is not "a representative part of the squared impulse
#: response" (ISO 3382-1:2009, 5.3.3): the line follows the ripple of the
#: smoothed response there, and a slope near zero gives a tail longer than
#: the record. Sized on 1157 lines fitted to bands of noisy responses, each
#: analysed with its line and without it: of the 32 lines that fell less than
#: 0.25 dB, 62 % left the centre time further from that of the same response
#: without noise than no line did, and 47 % put it beyond half the record; of
#: the 37 that fell 0.25 dB to 0.5 dB, 14 % did; of the 1088 that fell more,
#: none. A higher threshold costs more than it saves: with no line nothing is
#: truncated, and the centre time of those bands was 0.1 s to 1.1 s off in
#: the median where a line of 0.5 dB to 15 dB left it 1 ms to 28 ms off.
_MIN_LINE_FALL_DB = 0.5


@dataclass(frozen=True)
class Onset:
    """Where the direct sound starts in a record.

    :ivar index: Sample of the start of the direct sound, the time origin.
    :ivar start: Sample at which an integral from t = 0 starts,
        :data:`ONSET_GUARD_S` earlier (or the first sample of the record).
    :ivar snr: Level of the maximum over the noise before it, in dB;
        infinite when the record holds no noise to estimate before the sound,
        or only digital silence.
    """

    index: int
    start: int
    snr: float


@dataclass(frozen=True)
class Integration:
    """The backward integral of one band (ISO 3382-1:2009, 5.3.3).

    Indices count the samples of the band signal that was integrated, in
    which the first sample of the record sits at ``record_start``.

    :ivar energy: The integral from each sample to the truncation point, tail
        included, from ``start`` to ``stop``.
    :ivar start: First sample of the integration.
    :ivar stop: The truncation point, one past the last sample integrated.
    :ivar record_start: Sample of the band signal the record starts at.
    :ivar noise: Power of the background noise (NaN for a band too short to
        estimate it).
    :ivar noise_used: Noise power subtracted from each recorded sample: the
        noise power where the record reaches it, otherwise zero.
    :ivar tail_energy: The constant C of Equation (3).
    :ivar line_power: Power of the decay line at ``stop``.
    :ivar decay_constant: Rate of the tail, in 1/s; NaN when no decay line
        could be fitted.
    :ivar dynamic_range: Maximum of the squared band signal over the noise,
        in dB.
    :ivar truncation_level: Level of C under the whole energy, in dB;
        ``+inf`` when no line could be fitted, ``-inf`` when the integration
        was stopped at a limit and nothing was added. For a band integrated
        whole, the level under the whole energy of what the band holds from
        the start of the last tenth of the record on, which a decay time
        keeps clear of as it keeps clear of C.
    :ivar whole: Whether the band was integrated whole, with no noise
        estimate, no truncation and no tail (:func:`integrate`): the record
        ends in separate arrivals (:func:`ends_in_arrivals`), or digital
        silence follows the point at which its band was said to meet its
        noise.
    """

    energy: NDArray[np.float64]
    start: int
    stop: int
    record_start: int
    noise: float
    noise_used: float
    tail_energy: float
    line_power: float
    decay_constant: float
    dynamic_range: float
    truncation_level: float
    whole: bool = False

    @property
    def seen(self) -> bool:
        """Whether the decay line crosses the noise inside the record."""
        return self.noise_used > 0.0

    @property
    def limited(self) -> bool:
        """Whether the integration stopped at an integration limit."""
        return not self.whole and bool(np.isneginf(self.truncation_level))


@dataclass(frozen=True)
class EarlyCurve:
    """The decay curve of a band windowed before it is filtered (A.3.5).

    Indices count the samples of the record.

    :ivar energy: Energy the band holds of the response from each sample on,
        from ``start`` to ``stop``, tail included.
    :ivar start: First sample, the start of the integrals from t = 0.
    :ivar stop: The truncation point, one past the last sample integrated.
    :ivar onset: Sample of the start of the direct sound.
    :ivar noise_used: Noise power subtracted from each sample.
    :ivar first_moment: First moment of the energy about the onset, tail
        included: the numerator of the centre time.
    :ivar truncation_level: Level of the tail under the whole energy, in dB;
        ``-inf`` when no tail was added. For a band integrated whole, at
        least the level of its last arrival alone under the whole energy,
        which an early decay time keeps clear of as the decay times of the
        backward integral do.
    """

    energy: NDArray[np.float64]
    start: int
    stop: int
    onset: int
    noise_used: float
    first_moment: float
    truncation_level: float


@dataclass(frozen=True)
class DecayFit:
    """A least-squares line through part of a decay curve.

    :ivar decay_time: Time the line takes to fall 60 dB, in seconds; NaN
        when the range could not be evaluated.
    :ivar nonlinearity: The parameter of ISO 3382-2:2008, Equation (B.3),
        1000 (1 - r²), in permille.
    :ivar slope: Slope of the line, in dB/s.
    :ivar intercept: Level of the line at time zero, in dB.
    :ivar start_time: Time of the first sample fitted, in seconds.
    :ivar stop_time: Time of the last sample fitted, in seconds.
    """

    decay_time: float
    nonlinearity: float
    slope: float
    intercept: float
    start_time: float
    stop_time: float


_NAN = float("nan")
_NO_FIT = DecayFit(_NAN, _NAN, _NAN, _NAN, _NAN, _NAN)


def live_length(x: NDArray[np.float64]) -> int:
    """Samples of a record up to its last one that is not zero.

    What follows is digital silence, added by whoever padded the record. It
    holds no background noise, so it enters no noise estimate, no dynamic
    range and no truncation.

    :param x: The record.
    :return: Index of the last non-zero sample plus one; zero for silence.
    """
    nonzero = np.flatnonzero(x)
    return int(nonzero[-1]) + 1 if nonzero.size else 0


def followed_by_silence(size: int, live: int) -> bool:
    """Whether digital silence follows a record: it was recorded whole.

    :param size: Samples given, the zeros after the last non-zero one
        included.
    :param live: Samples up to the last one that is not zero
        (:func:`live_length`).
    :return: Whether at least :data:`_MIN_SILENCE_SAMPLES` exact zeros
        follow the last sample that is not zero.
    """
    return size - live >= _MIN_SILENCE_SAMPLES


def mostly_silence(samples: NDArray[np.float64]) -> bool:
    """Whether most samples of a stretch are exact zeros.

    Background noise leaves no sample at zero, bar those a quantiser rounds
    there; a noise under half a step of the grid a record is stored on
    leaves most of them there (:func:`quantised_noise`). A stretch that is
    mostly exact zeros, and not such noise, is digital silence with, at
    most, separate arrivals in it (:func:`digital_silence`).
    """
    return bool(2 * np.count_nonzero(samples) < samples.size)


def _grid_step(x: NDArray[np.float64]) -> float:
    """The step of the grid a record is stored on; ``0.0`` if it is on none.

    A record stored on integers and read as fractions of full scale keeps
    every sample on a grid whose step is its smallest non-zero magnitude: it
    is on a grid when that magnitude lies at least 40 dB under its largest
    and every non-zero sample is a whole number of steps.

    :param x: The record.
    :return: The step, or ``0.0`` for a record that is not on a grid or
        holds only zeros.
    :raises TypeError: if *x* is not an array of ``float64``.
    """
    nonzero = np.abs(x[exactly_nonzero(x)])
    if not nonzero.size:
        return 0.0
    step = float(np.min(nonzero))
    if step > _GRID_MAX_STEP_OVER_PEAK * float(np.max(nonzero)):
        return 0.0
    steps = nonzero / step
    if not np.allclose(steps, np.round(steps), rtol=0.0, atol=_GRID_TOLERANCE_STEPS):
        return 0.0
    return step


def quantised_noise(x: NDArray[np.float64], stretch: NDArray[np.float64]) -> bool:
    """Whether the non-zero samples of a stretch are noise on a coarse grid.

    A record stored on a grid (:func:`_grid_step`) keeps every sample a whole
    number of steps from zero. A background noise under about 0.74 step rms
    rounds more than half of its samples to zero and most of the others to
    one step: the stretch is then a dense scatter of one-step samples, which
    no set of separate arrivals is. A pair has one non-zero sample after its
    direct sound, and the arrivals of an image-source response each have a
    height of their own.

    :param x: The record, which sets the grid.
    :param stretch: Part of the record.
    :return: Whether the stretch holds background noise quantised on the
        grid of the record.
    :raises TypeError: if *x* or *stretch* is not an array of ``float64``.
    """
    step = _grid_step(x)
    if step <= 0.0:
        return False
    held = np.abs(stretch[exactly_nonzero(stretch)])
    return (
        held.size >= _QUANTISED_NOISE_MIN_SAMPLES
        and float(np.median(held)) < _QUANTISED_NOISE_MAX_MEDIAN_STEPS * step
    )


def digital_silence(x: NDArray[np.float64], stretch: NDArray[np.float64]) -> bool:
    """Whether a stretch of a record holds no background noise.

    True when most of its samples are exact zeros (:func:`mostly_silence`)
    and the others are not the steps of a background noise quantised on the
    grid of the record (:func:`quantised_noise`).

    :param x: The record.
    :param stretch: Part of the record.
    :return: Whether the stretch is digital silence, with at most separate
        arrivals in it.
    """
    return mostly_silence(stretch) and not quantised_noise(x, stretch)


def ends_in_arrivals(x: NDArray[np.float64], onset: Onset) -> bool:
    """Whether a record ends in separate arrivals and not in noise or a decay.

    True when its last tenth, the stretch the noise of a band is estimated
    from, counted from the start of the integrals to the last sample that is
    not zero, is digital silence (:func:`digital_silence`): mostly exact
    zeros, and the rest not the steps of a quantised noise. That is a direct
    sound and reflections with digital silence between them, as a response
    computed from image sources is. Such a record holds no background noise
    to estimate and no decay a line could follow; what a band filter shows
    in its last tenth is its own ringing around the last arrivals.

    :param x: The record, cut at its live length (:func:`live_length`).
    :param onset: Where the direct sound starts.
    :return: Whether the record ends in arrivals.
    """
    held = x.size - onset.start
    tail = max(1, round(NOISE_TAIL_FRACTION * held))
    return digital_silence(x, x[-tail:])


def broadband_onset(
    x: NDArray[np.float64], fs: float, *, index: int | None = None
) -> Onset:
    """Start of the direct sound, from the broadband response (A.3.4).

    The first sample of the squared response within
    :data:`ONSET_BELOW_PEAK_DB` of its maximum. The noise before the sound is
    estimated from the median of the squared samples up to 1 ms before that
    sample, exact zeros left out: they are digital silence, put there by
    whoever padded or aligned the record, and with them in front of a noisy
    pre-roll the median would be zero and the noise would go unseen. Where
    nothing comes before that sample, because the record starts there or
    holds only zeros up to it, the samples up to 1 ms before the maximum
    stand in, but only when they lie at the level the record ends at: a
    background that set the threshold off at once is the background of the
    whole record, while a sound that is not at its maximum when the record
    starts is not.

    :param x: The record, cut at its live length.
    :param fs: Sample rate in Hz.
    :param index: The start of the direct sound, when the caller knows it;
        nothing is searched then.
    :return: The onset, the start of the integrals and the level of the
        maximum over the noise before it.
    """
    guard = round(ONSET_GUARD_S * fs)
    if index is not None:
        return Onset(index, max(index - guard, 0), math.inf)
    power = x * x
    peak_index = int(np.argmax(power))
    peak = float(power[peak_index])
    threshold = peak * 10.0 ** (-ONSET_BELOW_PEAK_DB / 10.0)
    onset = int(np.argmax(power[: peak_index + 1] >= threshold))
    background = _median_power(power[: max(onset - guard, 0)])
    if background is None:
        before_peak = _median_power(power[: max(peak_index - guard, 0)])
        tail = float(np.mean(power[-max(int(NOISE_TAIL_FRACTION * power.size), 1) :]))
        ceiling = tail * 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
        if before_peak is not None and before_peak <= ceiling:
            background = before_peak
    snr = math.inf
    if background is not None:
        snr = 10.0 * math.log10(peak / background)
    return Onset(onset, max(onset - guard, 0), snr)


def ends_in_its_background(x: NDArray[np.float64], fs: float, onset: Onset) -> bool:
    """Whether a record ends at the level of the noise before its sound.

    The noise before the direct sound is estimated as :func:`broadband_onset`
    does, up to 1 ms before the onset, and compared with the mean power of
    the last tenth of the record. A record that ends within
    :data:`_BACKGROUND_OVER_TAIL_DB` of that noise, or under it, has decayed
    into a background that runs through all of it; one that ends above has
    not, and one with nothing before its sound does not say.

    :param x: The record, cut at its live length.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :return: Whether the end of the record is its background.
    """
    power = x * x
    guard = round(ONSET_GUARD_S * fs)
    background = _median_power(power[: max(onset.index - guard, 0)])
    if background is None:
        return False
    tail = float(np.mean(power[-max(int(NOISE_TAIL_FRACTION * power.size), 1) :]))
    return bool(tail <= background * 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0))


def background_offset(x: NDArray[np.float64], fs: float, onset: Onset) -> float:
    """The constant offset of the background a record ends in.

    The mean of the last :data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`
    of the record when it ends in its background
    (:func:`ends_in_its_background`), and exactly ``0.0`` otherwise. A
    record that ends in sound holds sound there, whose mean is no offset: a
    decay cut 80 ms after its direct sound, with the mean of its last tenth
    taken off, read the early decay time of its 100 Hz one-third octave 74 %
    long. The mean of the whole record holds the sound too, and is no offset
    either. An offset on a record that holds no background before its sound
    is not told from that sound and stays. So does an offset within about
    20 dB of the peak: :func:`broadband_onset` reads the raw record and can
    take the offset for the direct sound, and with the onset on the first
    samples the record holds no background before its sound to end in. An
    offset 20 dB under the peak of a decay with noise 45 dB under it stays;
    one 26 dB under it is taken off.

    The offset counts in the power :func:`ends_in_its_background` compares
    on both sides, and a sound that rides on it can pass that test: 50 ms
    of an offset of 0.01 before a 100 Hz tone of amplitude 0.1 decaying
    60 dB per second on that offset, cut 80 ms later, ends with a tone of
    0.043 rms over its offset, and the mean of its last tenth is 0.00045,
    the tone's mean and not the offset. So the last tenth must also hold no
    sound of its own besides the offset (:func:`_holds_only_its_offset`);
    the same decay followed for 6 s, long enough to fall into its offset,
    gives the offset 0.0100.

    :param x: The record, cut at its live length (:func:`live_length`).
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :return: The offset to take from every sample whose energy is measured.
    :raises TypeError: if *x* is not an array of ``float64``.
    """
    if not ends_in_its_background(x, fs, onset):
        return 0.0
    tail = x[-max(1, round(NOISE_TAIL_FRACTION * x.size)) :]
    if not _holds_only_its_offset(x, fs, onset, tail):
        return 0.0
    return float(np.mean(tail))


def _holds_only_its_offset(
    x: NDArray[np.float64],
    fs: float,
    onset: Onset,
    tail: NDArray[np.float64],
) -> bool:
    """Whether the end of a record holds its offset and its noise and no sound.

    The offset is the median of the samples up to 1 ms before the onset,
    exact zeros left out, and the noise their power about it, from the
    median of their squared distances to it as :func:`broadband_onset` reads
    a noise (zero when they are the offset alone). On a background stored on
    a grid (:func:`_background_step`) the noise is read no lower than one
    step of it. The median is zero there whenever more than half of the
    samples round onto the offset, which a noise up to 0.74 step rms does,
    and up to 1.01 step rms with the offset one step from zero, whose
    samples one step under it are exact zeros and left out. The power such
    a noise leaves on the grid, the mean squared distance of its rounded
    samples to the offset, is then at most 1.10 square step: read as one
    square step, it lies within the margin the end is allowed over it. Read
    as zero, the end of the record is taken for sound and the offset stays.
    The grid is read from the background, where the noise lives, and not
    from the whole record (:func:`_grid_step`), which tells no grid where
    the peak stands less than 40 dB over the step.

    What the last tenth holds besides the offset is its power about that
    same offset: a decay still running there, and a mean of its own. It is
    the background's when it lies within :data:`_BACKGROUND_OVER_TAIL_DB`
    of the noise, the margin of :func:`ends_in_its_background` with the
    offset out of both sides, or at least that margin under the power of
    the offset: the mean of the last tenth then differs from the offset by
    no more than the root mean square of what it holds, a third of the
    offset, and taking it off still takes the offset 10 dB down.

    :param x: The record, cut at its live length (:func:`live_length`).
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param tail: The last tenth of the record.
    :return: Whether the last tenth is the background of the record.
    """
    guard = round(ONSET_GUARD_S * fs)
    stretch = x[: max(onset.index - guard, 0)]
    before = stretch[exactly_nonzero(stretch)]
    if not before.size:
        return False
    offset = float(np.median(before))
    noise = max(
        float(np.median((before - offset) ** 2)) / _MEDIAN_OVER_MEAN_OF_SQUARE,
        _background_step(x, stretch) ** 2,
    )
    held = float(np.mean((tail - offset) ** 2))
    margin = 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
    return bool(held <= margin * noise or margin * held <= offset * offset)


def _background_step(x: NDArray[np.float64], stretch: NDArray[np.float64]) -> float:
    """The step of the grid a record is stored on, read from its background.

    The smallest distance between two distinct values of the stretch before
    the direct sound, its exact zeros among them, when every sample of the
    record that is not zero lies a whole number of that distance from them,
    to within :data:`_GRID_TOLERANCE_STEPS`. The background shows the step
    wherever the peak of the record stands: a quantised noise holds its
    offset and the steps around it, and the zeros it rounds there are steps
    of the grid too, though they hold no noise to measure. A background of
    one value, the offset alone, holds no noise and shows no step. The
    exact zeros that open the stretch are left out: they are digital
    silence put before the record, no value of its background, and with an
    offset of 0.01 behind them they made the two values of a step of 0.01
    that held no noise, under which a tone still decaying on that offset
    passed for its noise. A
    background that is not quantised holds values no whole number of their
    smallest distance apart, and a click on an offset is two values whose
    distance the rest of the record is not stored on. Nor does a record
    whose samples span more steps than a double resolves to that tolerance
    show a step, since every value would be a whole number of them.

    :param x: The record.
    :param stretch: The samples before its direct sound.
    :return: The step, or ``0.0`` for a record that is not on the grid of
        its background, or whose background is digital silence.
    """
    held = np.flatnonzero(exactly_nonzero(stretch))
    if not held.size:
        return 0.0
    values = np.unique(stretch[held[0] :])
    distances = np.diff(values)
    if not distances.size:
        return 0.0
    step = float(np.min(distances))
    samples = x[exactly_nonzero(x)]
    steps = (samples - values[0]) / step
    span = float(np.max(steps) - np.min(steps))
    if span * _DOUBLE_EPSILON > _GRID_TOLERANCE_STEPS:
        return 0.0
    if not np.allclose(steps, np.round(steps), rtol=0.0, atol=_GRID_TOLERANCE_STEPS):
        return 0.0
    return step


def _median_power(power: NDArray[np.float64]) -> float | None:
    """Mean power of a stretch of noise, from its median; ``None`` if too short.

    Exact zeros are digital silence and hold no noise: they are left out,
    and the stretch is too short when fewer than
    :data:`_MIN_PRE_ROLL_SAMPLES` samples remain.
    """
    live = power[power > 0.0]
    if live.size < _MIN_PRE_ROLL_SAMPLES:
        return None
    return float(np.median(live)) / _MEDIAN_OVER_MEAN_OF_SQUARE


def band_kernel(bank: BandBank, index: int) -> NDArray[np.float64]:
    """Kernel of the early curve of one band.

    The autocorrelation r of the band filter's impulse response, as
    ``K[0] = r[0]`` and ``K[u] = 2 r[u]``, over :data:`KERNEL_BANDWIDTHS`
    reciprocal bandwidths.

    :param bank: The bands of the analysis.
    :param index: Which band.
    :return: The kernel, one value per lag from zero.
    """
    length = math.ceil(KERNEL_BANDWIDTHS / float(bank.bandwidths[index]) * bank.fs)
    response = bank.filter(index, np.ones(1), lead=bank.pad(index), trail=length - 1)
    size = fft.next_fast_len(2 * response.size, real=True)
    spectrum = fft.rfft(response, size)
    correlation = fft.irfft(spectrum.real**2 + spectrum.imag**2, size)[:length]
    kernel = 2.0 * np.asarray(correlation, dtype=np.float64)
    kernel[0] *= 0.5
    return kernel


def early_increments(
    x: NDArray[np.float64], kernel: NDArray[np.float64] | None
) -> NDArray[np.float64]:
    """Increments of the early curve: the energy each sample adds to a band.

    The sum of the increments from sample j on is the energy the band filter
    delivers when it is fed the response from j on.

    :param x: The record, cut at its live length, with its background
        offset taken off (:func:`background_offset`).
    :param kernel: The band's kernel (:func:`band_kernel`), or ``None`` for
        the broadband response, whose increments are its squared samples.
    :return: One increment per sample of ``x``.
    """
    if kernel is None:
        return x * x
    ahead = signal.oaconvolve(x, kernel[::-1], mode="full")[kernel.size - 1 :]
    return np.asarray(x * ahead, dtype=np.float64)


def sum_of_products(a: NDArray[np.float64], b: NDArray[np.float64]) -> float:
    """Sum of the products of two arrays.

    Through ``einsum`` and not ``dot``: a threaded BLAS gains nothing on a
    sum of this size and, on a machine that is busy, takes fifteen times as
    long to hand it out to its threads.
    """
    return float(np.einsum("i,i->", a, b))


def _line(
    times: NDArray[np.float64], levels: NDArray[np.float64]
) -> tuple[float, float, float]:
    """Least-squares line through ``levels``: slope, intercept and 1 - r²."""
    mean_time = float(np.mean(times))
    mean_level = float(np.mean(levels))
    centred_times = times - mean_time
    centred_levels = levels - mean_level
    time_spread = sum_of_products(centred_times, centred_times)
    level_spread = sum_of_products(centred_levels, centred_levels)
    if time_spread <= 0.0:
        return _NAN, _NAN, _NAN
    covariance = sum_of_products(centred_times, centred_levels)
    slope = covariance / time_spread
    residual = (
        1.0 - covariance * covariance / (time_spread * level_spread)
        if level_spread > 0.0
        else _NAN
    )
    return slope, mean_level - slope * mean_time, residual


def _backward_sum(values: NDArray[np.float64], fs: float) -> NDArray[np.float64]:
    """Sum of ``values`` from each sample to the last, over ``fs``."""
    return np.asarray(np.cumsum(values[::-1])[::-1] / fs, dtype=np.float64)


def _level_db(power: float) -> float:
    """Level of a power in dB; ``-inf`` for none."""
    return 10.0 * math.log10(power) if power > 0.0 else -math.inf


def _decay_line(
    smoothed: NDArray[np.float64], window: int, fs: float, noise: float
) -> tuple[float, float] | None:
    """Line through the smoothed squared response: slope and intercept.

    Fitted from 5 dB under the smoothed peak to 10 dB over the noise
    (ISO 3382-1:2009, 5.3.3: "a sloping line through a representative part of
    the squared impulse response"). ``None`` when that part holds fewer than
    two points, does not decay, or is a sliver the line falls less than
    :data:`_MIN_LINE_FALL_DB` over: a band whose smoothed peak stands barely
    15 dB above its noise leaves no more.
    """
    peak_index = int(np.argmax(smoothed))
    peak = float(smoothed[peak_index])
    if not (noise > 0.0 and peak > noise):
        return None
    tiny = np.finfo(np.float64).tiny
    levels = 10.0 * np.log10(np.maximum(smoothed[peak_index:], tiny))
    part = np.flatnonzero(
        (levels <= levels[0] - _LINE_START_BELOW_PEAK_DB)
        & (levels >= _level_db(noise) + TRUST_MARGIN_DB)
    )
    if part.size < MIN_LINE_FIT_POINTS:
        return None
    times = np.asarray((part + peak_index + 0.5 * window) / fs, dtype=np.float64)
    slope, intercept, _ = _line(times, levels[part])
    if math.isnan(slope) or slope >= NO_DECAY_SLOPE_DB_PER_S:
        return None
    if settled(-slope * float(times[-1] - times[0])) < _MIN_LINE_FALL_DB:
        return None
    return slope, intercept


def _late_slope(
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    slope: float,
    crossing_time: float,
) -> float:
    """Rate of the last 10 dB above the noise, or the line's own (5.3.3).

    The rate C is computed with: that "given by the squared impulse response
    between t0 and t1, where t0 is the time corresponding to a level 10 dB
    higher than the level at t1". Read from the smoothed response less the
    noise, and taken only when it has enough points and stays within a factor
    of two of the line's.
    """
    first = max(
        math.ceil((crossing_time + _LATE_RATE_SPAN_DB / slope) * fs - 0.5 * window), 0
    )
    last = min(math.floor(crossing_time * fs - 0.5 * window), smoothed.size - 1)
    if last < first:
        return slope
    excess = smoothed[first : last + 1] - noise
    above = np.flatnonzero(excess > 0.0)
    if above.size < max(_MIN_LATE_RATE_POINTS, int(_MIN_LATE_RATE_S * fs)):
        return slope
    times = np.asarray((above + first + 0.5 * window) / fs, dtype=np.float64)
    late, _, _ = _line(times, 10.0 * np.log10(excess[above]))
    lowest, highest = _LATE_RATE_BOUNDS
    if late < NO_DECAY_SLOPE_DB_PER_S and lowest <= settled(late / slope) <= highest:
        return late
    return slope


def integrate(
    q: NDArray[np.float64],
    fs: float,
    *,
    start: int,
    record_start: int,
    record_stop: int,
    guard: int,
    smooth: int,
    integration_limit: float | None = None,
    origin: int | None = None,
    whole: bool = False,
    last_arrival: float = 0.0,
) -> Integration:
    """Backward integral of a squared band signal, truncated and compensated.

    ISO 3382-1:2009, 5.3.3. The noise power is the mean of the last tenth of
    the usable samples. A line is fitted to the smoothed squared signal from
    5 dB under its peak to 10 dB over the noise; the integration stops where
    that line crosses the noise, and the tail cut off is added as the
    constant C of Equation (3), with the rate of the last 10 dB above the
    noise. Where the record ends before the line reaches the noise, the
    integration runs to its end and the tail continues the line from there.
    Where no line can be fitted, or the part it would be fitted to is too
    thin to give its slope, nothing is cut and nothing is added.

    The noise power is subtracted from each recorded sample before the
    truncation point when the record reaches the noise. 5.3.3 does not
    prescribe that; it is an algorithm in the sense of Clause 6.

    A record that ends in separate arrivals holds no background noise and no
    decay for a line to follow (:func:`ends_in_arrivals`). Asked to, the
    band is integrated whole instead, as Equation (1) reads with no noise to
    compensate: every sample counts, the ringing of the last arrivals
    included, nothing is subtracted and nothing is added
    (:func:`_whole_integration`).

    :param q: The squared band signal.
    :param fs: Sample rate in Hz.
    :param start: Sample the integration starts at.
    :param record_start: First sample of ``q`` that was recorded.
    :param record_stop: One past the last sample of ``q`` that was recorded.
    :param guard: Samples at the end of the record that are not used.
    :param smooth: Length of the smoothing boxcar, in samples.
    :param integration_limit: Level under the decay line at ``origin`` at
        which the integration stops, in dB (negative), when that comes before
        the truncation point; nothing is added then. ``None`` leaves the
        truncation to the noise.
    :param origin: Sample of ``q`` the direct sound starts at, which the
        integration limit is counted from: the integration stops where the
        line has fallen ``integration_limit`` from its level there, whatever
        the length of the smoothing. ``None`` takes ``start``.
    :param whole: Integrate the band whole, to the last sample of ``q``, with
        no noise estimate, no line, no truncation and no tail.
    :param last_arrival: Energy the band holds of the last sample of the
        record alone, its last arrival; read only with ``whole``.
    :return: The integral and what it was truncated with.
    """
    stop = record_stop - guard
    usable = stop - max(start, record_start)
    if usable < _MIN_BAND_SAMPLES:
        if whole:
            return _whole_integration(
                q,
                fs,
                start=start,
                record_start=record_start,
                end=stop,
                cut=None,
                last_arrival=last_arrival,
            )
        return Integration(
            energy=_backward_sum(q[start:record_stop], fs),
            start=start,
            stop=record_stop,
            record_start=record_start,
            noise=_NAN,
            noise_used=0.0,
            tail_energy=0.0,
            line_power=0.0,
            decay_constant=_NAN,
            dynamic_range=_NAN,
            truncation_level=math.inf,
        )
    tail = max(1, round(NOISE_TAIL_FRACTION * usable))
    noise = float(np.mean(q[stop - tail : stop]))
    segment = q[start:record_stop]
    window = min(max(smooth, 1), segment.size)
    # Summed from the end: the running sum is then of the order of what is
    # left of the decay, and its differences keep their digits down the tail.
    # Summed from the start they are lost under 1e-13 of the whole energy.
    running = np.concatenate((np.cumsum(segment[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    del running
    peak_power = float(np.max(segment))
    dynamic_range = (
        10.0 * math.log10(peak_power / noise)
        if noise > 0.0 and peak_power > 0.0
        else math.inf
    )
    line = _decay_line(smoothed, window, fs, noise)
    cut = _Truncation(stop, seen=False, limited=False)
    if line is not None:
        cut = _truncate(
            line,
            smoothed,
            window,
            fs,
            noise,
            start=start,
            stop=stop,
            tail=tail,
            integration_limit=None if whole else integration_limit,
            origin=start if origin is None else origin,
        )
    del smoothed
    if whole:
        return _whole_integration(
            q,
            fs,
            start=start,
            record_start=record_start,
            end=stop - tail,
            cut=None if line is None else cut,
            last_arrival=last_arrival,
        )
    noise_used = noise if cut.seen else 0.0
    increments = q[start : cut.stop].copy()
    increments[max(record_start - start, 0) :] -= noise_used
    energy = _backward_sum(increments, fs) + cut.tail_energy
    return Integration(
        energy=energy,
        start=start,
        stop=cut.stop,
        record_start=record_start,
        noise=noise,
        noise_used=noise_used,
        tail_energy=cut.tail_energy,
        line_power=cut.line_power,
        decay_constant=cut.decay_constant,
        dynamic_range=dynamic_range,
        truncation_level=_truncation_level(
            cut, float(energy[0]), fitted=line is not None
        ),
    )


def _whole_integration(
    q: NDArray[np.float64],
    fs: float,
    *,
    start: int,
    record_start: int,
    end: int,
    cut: _Truncation | None,
    last_arrival: float,
) -> Integration:
    """Backward integral of a band whose record holds no noise to estimate.

    Every sample from ``start`` to the last one of ``q`` counts, nothing is
    subtracted and nothing is added. The curve is the record's own down to
    its end, but its end is not a decay: the record stops where its arrivals
    stop, and under the last of them the curve is the ringing of the filter
    on one impulse. The truncation level, which a decay time keeps 10 dB
    clear of (:func:`fit_range`), says how far down the curve can be read.
    With no decay line it is ``+inf``: a single impulse is no decay, and its
    curve is the ringing of the filter. Otherwise it is the higher of the
    level of the last arrival alone under the whole energy, which keeps a
    pair or a few arrivals from giving a decay time, and of how much of a
    decay the record lacks:

    - with a line that stays above the "noise" of the last tenth to the end
      of the record, the level of the tail C the line would add there: the
      record ends before its train of arrivals has decayed, and that tail is
      the decay it lacks, as for a record cut during its decay;
    - with a line that meets that "noise" inside the record, the line is the
      ringing of the filter after one arrival, and the level is that of what
      the band holds from the start of the last tenth of the record on.

    :param q: The squared band signal.
    :param fs: Sample rate in Hz.
    :param start: Sample the integration starts at.
    :param record_start: First sample of ``q`` that was recorded.
    :param end: Sample of ``q`` at which the last tenth of the record starts.
    :param cut: Where the decay line fitted to the band would truncate it,
        with no integration limit; ``None`` when no line was fitted.
    :param last_arrival: Energy the band holds of the last arrival alone.
    :return: The integral, with no noise and an infinite dynamic range.
    """
    energy = _backward_sum(q[start:], fs)
    total = float(energy[0])
    if cut is None:
        level = math.inf
    else:
        if cut.seen:
            rest = float(energy[min(max(end - start, 0), energy.size - 1)])
            lacking = _ratio_db(rest, total)
        else:
            lacking = _ratio_db(cut.tail_energy, total + cut.tail_energy)
        level = max(lacking, _ratio_db(last_arrival, total))
    return Integration(
        energy=energy,
        start=start,
        stop=q.size,
        record_start=record_start,
        noise=0.0,
        noise_used=0.0,
        tail_energy=0.0,
        line_power=0.0,
        decay_constant=_NAN,
        dynamic_range=math.inf,
        truncation_level=level,
        whole=True,
    )


def _ratio_db(part: float, total: float) -> float:
    """Level of a part of an energy under the whole, in dB; ``-inf`` for none."""
    return 10.0 * math.log10(part / total) if part > 0.0 and total > 0.0 else -math.inf


@dataclass(frozen=True)
class _Truncation:
    """Where the backward integral of a band stops, and the tail it adds there.

    :ivar stop: The truncation point, one past the last sample integrated.
    :ivar seen: Whether the decay line crosses the noise inside the record.
    :ivar limited: Whether the integration stopped at an integration limit.
    :ivar line_power: Power of the decay line at ``stop``; zero without a line.
    :ivar tail_energy: The constant C of Equation (3); zero without a line or
        at an integration limit.
    :ivar decay_constant: Rate of the tail, in 1/s; NaN without a line.
    """

    stop: int
    seen: bool
    limited: bool
    line_power: float = 0.0
    tail_energy: float = 0.0
    decay_constant: float = _NAN


def _truncate(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    *,
    start: int,
    stop: int,
    tail: int,
    integration_limit: float | None,
    origin: int,
) -> _Truncation:
    """Truncation point and tail of a band whose decay line was fitted (5.3.3).

    The integration stops where the line crosses the noise, when it does so
    before the last tenth of the record the noise was measured on, and the
    tail decays at the rate of the last 10 dB above the noise; otherwise it
    runs to ``stop`` and the tail continues the line. An integration limit
    that comes first stops it there instead, and nothing is added.

    :param line: Slope and intercept of the decay line.
    :param smoothed: The squared band signal smoothed by a moving boxcar.
    :param window: Length of the boxcar, in samples.
    :param fs: Sample rate in Hz.
    :param noise: Power of the background noise.
    :param start: Sample the integration starts at.
    :param stop: One past the last usable sample.
    :param tail: Samples at the end of the usable record the noise is
        measured on.
    :param integration_limit: Level under the line at ``origin`` at which the
        integration stops, in dB, or ``None``.
    :param origin: Sample the integration limit is counted from.
    :return: The truncation.
    """
    slope, intercept = line
    crossing_time = (_level_db(noise) - intercept) / slope
    crossing = start + round(crossing_time * fs)
    seen = crossing < stop - tail
    rate = slope
    if seen:
        rate = _late_slope(smoothed, window, fs, noise, slope, crossing_time)
        stop = min(max(crossing, start + 2), stop)
    decay_constant = -rate * math.log(10.0) / 10.0
    limited = False
    if integration_limit is not None:
        limit = origin + round(integration_limit / slope * fs)
        if limit < stop:
            stop = max(limit, start + 2)
            limited = True
    line_power = 10.0 ** ((intercept + slope * (stop - start) / fs) / 10.0)
    return _Truncation(
        stop,
        seen=seen,
        limited=limited,
        line_power=line_power,
        tail_energy=0.0 if limited else line_power / decay_constant,
        decay_constant=decay_constant,
    )


def _truncation_level(cut: _Truncation, total: float, *, fitted: bool) -> float:
    """Level of the tail under the whole energy of a band, in dB.

    :param cut: The truncation of the band.
    :param total: The whole energy, tail included.
    :param fitted: Whether a decay line was fitted to the band.
    :return: The level; ``+inf`` without a line or a tail, ``-inf`` when the
        integration stopped at an integration limit.
    """
    if not fitted:
        return math.inf
    if cut.tail_energy > 0.0 and total > 0.0:
        return 10.0 * math.log10(cut.tail_energy / total)
    return -math.inf if cut.limited else math.inf


def early_curve(
    increments: NDArray[np.float64],
    fs: float,
    onset: Onset,
    integration: Integration,
) -> EarlyCurve:
    """Decay curve of a band windowed before filtering, with its tail (A.3.5).

    The truncation is the one of the band's backward integral
    (:func:`integrate`): where the record reaches the noise the curve stops
    at the same time, the same noise power is subtracted from each increment
    and the same tail is added. Where the record ends first the curve runs
    to its last sample, which holds no filter transient to guard, and the
    tail continues the decay line from there. Where no line was fitted the
    curve is the whole energy of the record in the band and nothing is added.

    :param increments: The increments of the early curve
        (:func:`early_increments`), one per sample of the record.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param integration: The backward integral of the same band.
    :return: The curve from the start of the integrals to its truncation.
    """
    n = increments.size
    crossing = integration.stop - integration.record_start
    alpha = integration.decay_constant
    tail_power = 0.0
    if integration.seen or integration.limited:
        stop = min(max(crossing, onset.start), n)
        tail_power = integration.line_power
    else:
        stop = n
        if integration.tail_energy > 0.0:
            tail_power = integration.line_power * math.exp(-alpha * (n - crossing) / fs)
    tail_energy = tail_moment = 0.0
    if tail_power > 0.0 and integration.tail_energy > 0.0:
        tail_energy = tail_power / alpha
        tail_moment = tail_power * (
            (stop - onset.index) / (fs * alpha) + 1.0 / alpha**2
        )
    kept = increments[onset.start : stop] - integration.noise_used
    energy = _backward_sum(kept, fs) + tail_energy
    if not energy.size:
        energy = np.array([tail_energy])
    total = float(energy[0])
    times = (np.arange(onset.start, stop) - onset.index) / fs
    first_moment = sum_of_products(times, kept) / fs + tail_moment
    truncation_level = (
        10.0 * math.log10(tail_energy / total)
        if tail_energy > 0.0 and total > 0.0
        else -math.inf
    )
    return EarlyCurve(
        energy=energy,
        start=onset.start,
        stop=stop,
        onset=onset.index,
        noise_used=integration.noise_used,
        first_moment=first_moment,
        truncation_level=truncation_level,
    )


def holds_no_energy(energy: float) -> bool:
    """Whether an energy is none that can be read: zero, negative or NaN.

    An energy from which the noise power was taken can come out at or under
    zero, and one of a record whose squares overflowed comes out NaN; neither
    gives a level.
    """
    return math.isnan(energy) or energy <= 0.0


def decay_levels(energy: NDArray[np.float64]) -> NDArray[np.float64]:
    """Levels of a decay curve in dB, 0 dB at its first sample.

    :param energy: The backward integral.
    :return: The levels; NaN throughout when the first sample holds no energy.
    """
    total = float(energy[0])
    if holds_no_energy(total):
        return np.full(energy.size, np.nan)
    tiny = np.finfo(np.float64).tiny
    return np.asarray(10.0 * np.log10(np.maximum(energy, tiny) / total))


def _fit(
    times: NDArray[np.float64], levels: NDArray[np.float64], first: int, last: int
) -> DecayFit:
    """Line through the samples ``first`` to ``last``, both included."""
    if last - first < MIN_LINE_FIT_POINTS - 1:
        return _NO_FIT
    slope, intercept, residual = _line(
        times[first : last + 1], levels[first : last + 1]
    )
    if math.isnan(slope) or slope >= NO_DECAY_SLOPE_DB_PER_S:
        return _NO_FIT
    return DecayFit(
        decay_time=-60.0 / slope,
        nonlinearity=1000.0 * residual,
        slope=slope,
        intercept=intercept,
        start_time=float(times[first]),
        stop_time=float(times[last]),
    )


def fit_range(
    times: NDArray[np.float64],
    levels: NDArray[np.float64],
    evaluation_range: tuple[float, float],
    truncation_level: float,
) -> DecayFit:
    """Decay time over an evaluation range of a decay curve.

    The least-squares line (ISO 3382-2:2008, Annex C) through the samples
    from the first at or below the upper level to the first at or below the
    lower one, both included, and the time it takes to fall 60 dB. Not
    evaluated when the lower level lies within 10 dB of the level of the
    tail the curve was compensated with: there the curve is the
    extrapolation, not the measurement.

    :param times: Times of the curve, in seconds.
    :param levels: Levels of the curve, in dB, 0 dB at its first sample.
    :param evaluation_range: ``(upper, lower)`` levels in dB, as ``(-5, -25)``
        for T20.
    :param truncation_level: Level of the tail compensation, in dB.
    :return: The fit; every value NaN when the range could not be evaluated.
    """
    upper, lower = evaluation_range
    if lower < truncation_level + TRUST_MARGIN_DB:
        return _NO_FIT
    below_upper = np.flatnonzero(levels <= upper)
    below_lower = np.flatnonzero(levels <= lower)
    if not (below_upper.size and below_lower.size):
        return _NO_FIT
    return _fit(times, levels, int(below_upper[0]), int(below_lower[0]))


def fit_early_decay(
    times: NDArray[np.float64],
    levels: NDArray[np.float64],
    truncation_level: float,
    *,
    lower: float = -10.0,
) -> DecayFit:
    """Early decay time of an early curve (ISO 3382-1:2009, A.2.2).

    The least-squares line through the samples from the start of the direct
    sound, time zero, to the first one at or below ``lower``, that sample
    included, so that a curve which falls 10 dB in one sample still gives a
    line. ``stop_time`` is the time the curve takes to fall that far.

    :param times: Times of the curve from the start of the direct sound, in
        seconds.
    :param levels: Levels of the curve, in dB, 0 dB at its first sample.
    :param truncation_level: Level of the tail compensation, in dB.
    :param lower: Level the fit runs down to, in dB.
    :return: The fit; every value NaN when the curve does not fall that far.
    """
    if lower < truncation_level + TRUST_MARGIN_DB:
        return _NO_FIT
    first = int(np.searchsorted(times, 0.0))
    reached = np.flatnonzero(levels[first:] <= lower)
    if not reached.size:
        return _NO_FIT
    last = first + max(int(reached[0]), 1)
    if last >= levels.size:
        return _NO_FIT
    return _fit(times, levels, first, last)


def ring_down(bank: BandBank, index: int) -> int:
    """Zeros a window of one band is given to ring down into, in samples."""
    return math.ceil(KERNEL_BANDWIDTHS / float(bank.bandwidths[index]) * bank.fs)


def window_energy(
    windows: NDArray[np.float64],
    fs: float,
    bank: BandBank | None = None,
    index: int = 0,
) -> NDArray[np.float64]:
    """Energy a band holds of a window cut from the broadband response (A.3.4).

    "The early and late components of the impulse response are filtered
    separately, and the integration periods [...] are increased to include
    the energy delayed by the filters": the window is filtered alone, between
    zeros, and the whole output is integrated, the ringing before and after
    the window included.

    :param windows: The windows, samples on the last axis; windows of
        different lengths share an array with zeros after the shorter ones.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :return: The energy of each window, the sum of its squared samples over
        ``fs``, of the shape of ``windows`` less its last axis.
    """
    if bank is None:
        return np.asarray(np.sum(windows * windows, axis=-1) / fs, dtype=np.float64)
    filtered = bank.filter(
        index, windows, lead=bank.pad(index), trail=ring_down(bank, index)
    )
    return np.asarray(np.sum(filtered * filtered, axis=-1) / fs, dtype=np.float64)


@dataclass(frozen=True)
class BandDecay:
    """The decay analysis of one band of a record.

    :ivar bandwidth: Bandwidth of the band in Hz; infinite for the broadband
        response.
    :ivar integration: The backward integral the decay times are read from.
    :ivar early: The early curve the early decay time is read from, or
        ``None`` when it was not asked for.
    :ivar energies: The early curve the energies are read from: ``early``,
        or the energy of the samples alone where ``recorded``. ``None``
        when the early curve was not asked for.
    :ivar recorded: Whether digital silence follows the record and the band
        does not end in its background, so that its energies are those of
        the samples it holds, nothing taken out and nothing added.
    """

    bandwidth: float
    integration: Integration
    early: EarlyCurve | None
    energies: EarlyCurve | None = None
    recorded: bool = False

    def times(self, fs: float, onset: Onset) -> NDArray[np.float64]:
        """Times of the backward integral from the direct sound, in seconds."""
        origin = self.integration.record_start + onset.index
        first = self.integration.start - origin
        times = np.arange(first, first + self.integration.energy.size, dtype=np.float64)
        times /= fs
        return times


def early_times(early: EarlyCurve, fs: float) -> NDArray[np.float64]:
    """Times of an early curve from the direct sound, in seconds."""
    first = early.start - early.onset
    return np.asarray(
        np.arange(first, first + early.energy.size) / fs, dtype=np.float64
    )


def _last_arrival(
    x: NDArray[np.float64], fs: float, bank: BandBank | None, index: int
) -> float:
    """Energy one band holds of the last sample of a record alone.

    :param x: The record, cut at its live length, whose last sample is its
        last arrival.
    :param fs: Sample rate in Hz.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :return: The square of the sample times the energy of the band filter's
        impulse response, over ``fs``.
    """
    if not x.size:
        return 0.0
    gain = 1.0
    if bank is not None:
        response = bank.filter(
            index, np.ones(1), lead=bank.pad(index), trail=ring_down(bank, index)
        )
        gain = sum_of_products(response, response)
    return float(x[-1]) ** 2 * gain / fs


@dataclass(frozen=True)
class _BandSetup:
    """Where the backward integral of one band of a record starts.

    :ivar bandwidth: Bandwidth of the band in Hz; infinite for the broadband
        response.
    :ivar lead: Samples of filter lead before the first sample of the record.
    :ivar guard: Samples kept clear of the end of the record.
    :ivar start: Sample of the squared band the backward integral starts at.
    :ivar smooth: Samples of the smoothing window.
    :ivar kernel: The band kernel of the early curve, or ``None`` where it is
        not asked for or the response is broadband.
    """

    bandwidth: float
    lead: int
    guard: int
    start: int
    smooth: int
    kernel: NDArray[np.float64] | None


def _band_energy(
    x: NDArray[np.float64],
    fs: float,
    onset: Onset,
    bank: BandBank | None,
    index: int,
    *,
    time_reversed: bool,
    early: bool,
    arrivals: bool,
) -> tuple[_BandSetup, NDArray[np.float64]]:
    """Filter and square one band of a record (see :func:`analyse_band`).

    :param x: The record, cut at its live length, with its background offset
        taken off (:func:`background_offset`).
    :return: Where its integral starts, and the squared band, ``lead``
        samples of filter lead first.
    """
    if bank is None:
        setup = _BandSetup(
            bandwidth=math.inf,
            lead=0,
            guard=0,
            start=onset.index,
            smooth=round(MIN_SMOOTH_S * fs),
            kernel=None,
        )
        return setup, x * x
    bandwidth = float(bank.bandwidths[index])
    lead = guard = 0
    start = onset.index
    if time_reversed:
        lead = math.ceil(REVERSED_LEAD_BANDWIDTHS / bandwidth * fs)
        guard = round(END_GUARD_BANDWIDTHS / bandwidth * fs)
        start = max(
            lead + onset.index - round(INTEGRATION_LEAD_BANDWIDTHS / bandwidth * fs),
            0,
        )
    # A forward filter rings after the last arrival, into the digital
    # silence that follows a record which ends in arrivals.
    trail = 0
    if arrivals and not time_reversed:
        trail = ring_down(bank, index)
    band = bank.filter(index, x, lead=lead, trail=trail, reverse=time_reversed)
    setup = _BandSetup(
        bandwidth=bandwidth,
        lead=lead,
        guard=guard,
        start=start,
        smooth=round(max(MIN_SMOOTH_S, SMOOTH_BANDWIDTHS / bandwidth) * fs),
        kernel=band_kernel(bank, index) if early else None,
    )
    return setup, band * band


def _whole_early_curve(
    curve: EarlyCurve,
    x: NDArray[np.float64],
    fs: float,
    bank: BandBank | None,
    index: int,
) -> EarlyCurve:
    """The early curve of separate arrivals, kept clear of the last one.

    It ends on the ringing of the filter around the last arrival, as the
    backward integral does: an early decay time keeps clear of it too.
    """
    floor = _ratio_db(_last_arrival(x, fs, bank, index), float(curve.energy[0]))
    return EarlyCurve(
        energy=curve.energy,
        start=curve.start,
        stop=curve.stop,
        onset=curve.onset,
        noise_used=curve.noise_used,
        first_moment=curve.first_moment,
        truncation_level=max(curve.truncation_level, floor),
    )


def _meets_its_background(
    x: NDArray[np.float64],
    centred: NDArray[np.float64],
    fs: float,
    onset: Onset,
    bank: BandBank | None,
    index: int,
    integration: Integration,
) -> bool:
    """Whether the noise a band was truncated at is the background's.

    Asked of a record that digital silence follows, whose last tenth can as
    well be the end of a window laid over its decay. A background runs
    through the whole record, so where the record holds some before its
    direct sound the two are compared: the record must end in it
    (:func:`ends_in_its_background`), and so must the band, the noise read
    at its end no more than :data:`_BACKGROUND_OVER_TAIL_DB` above the mean
    power the band holds of the samples before the sound, read through a
    Hann taper so that their square ends add no energy from outside the
    band. The band is asked
    apart because the rumble of a background can stand over a decay in the
    broadband response and nowhere near it in the 2 kHz octave. A record
    that holds no background before its sound has nothing to compare with,
    and its noise is believed only when the tail cut off there lies under
    :data:`_BELIEVED_TAIL_DB`.

    :param x: The record, cut at its live length, as it was given.
    :param centred: The record with its background offset taken off.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param integration: The backward integral of the band, truncated at the
        noise in question.
    :return: Whether that noise is the background of the band.
    :raises TypeError: if *x* is not an array of ``float64``.
    """
    stop = max(onset.index - round(ONSET_GUARD_S * fs), 0)
    if _median_power(x[:stop] * x[:stop]) is None:
        return bool(settled(integration.truncation_level) <= _BELIEVED_TAIL_DB)
    if not ends_in_its_background(x, fs, onset):
        return False
    if bank is None:
        return True
    # Zeros put before the record hold no background and would dilute it.
    before = centred[int(np.argmax(exactly_nonzero(x))) : stop]
    # A stretch cut square puts in the band the rumble from outside it: a
    # Hann taper keeps the band to what the background holds there.
    taper = np.hanning(before.size)
    background = float(window_energy(before * taper, fs, bank, index)) * fs
    background /= float(np.sum(taper * taper))
    margin = 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
    return bool(integration.noise_used <= margin * background)


def _recorded_curve(
    increments: NDArray[np.float64],
    fs: float,
    onset: Onset,
) -> EarlyCurve:
    """The early curve of the samples a record holds, with no noise and no tail.

    It is :func:`early_curve` of an integral that met no noise and has no
    tail: it runs to the last sample, and nothing is taken out or added.
    """
    kept = increments[onset.start :]
    energy = _backward_sum(kept, fs)
    if not energy.size:
        energy = np.zeros(1)
    times = (np.arange(onset.start, increments.size) - onset.index) / fs
    return EarlyCurve(
        energy=energy,
        start=onset.start,
        stop=increments.size,
        onset=onset.index,
        noise_used=0.0,
        first_moment=sum_of_products(times, kept) / fs,
        truncation_level=-math.inf,
    )


def _kept_clear_of_tail(recorded: EarlyCurve, compensated: EarlyCurve) -> EarlyCurve:
    """The curve of the samples, holding the level of the tail it was not given.

    The level of the tail is that of the compensated curve, carried from its
    whole energy, tail included, to the energy of the samples, the 0 dB of
    the curve it is held on: the levels an early decay time is read from and
    the level its range keeps clear of are then in dB re the same energy.
    """
    level = compensated.truncation_level
    total = float(recorded.energy[0])
    if math.isfinite(level) and not holds_no_energy(total):
        level += 10.0 * math.log10(float(compensated.energy[0]) / total)
    return EarlyCurve(
        energy=recorded.energy,
        start=recorded.start,
        stop=recorded.stop,
        onset=recorded.onset,
        noise_used=recorded.noise_used,
        first_moment=recorded.first_moment,
        truncation_level=level,
    )


def analyse_band(
    x: NDArray[np.float64],
    fs: float,
    onset: Onset,
    bank: BandBank | None = None,
    index: int = 0,
    *,
    time_reversed: bool = True,
    early: bool = True,
    integration_limit: float | None = None,
    offset: float = 0.0,
    complete: bool = False,
) -> BandDecay:
    """Backward integral and early curve of one band of a record.

    :param x: The record, cut at its live length (:func:`live_length`), as
        it was given: where it ends and whether a stretch of it is digital
        silence are read from it.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts (:func:`broadband_onset`).
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param time_reversed: Filter with the time-reversal technique; otherwise
        forward. Not read for the broadband response.
    :param early: Whether to compute the early curve as well.
    :param integration_limit: Passed to :func:`integrate`.
    :param offset: The offset of the background of the record
        (:func:`background_offset`), taken from every sample before its
        energy is measured.
    :param complete: Whether digital silence follows the record, which was
        then recorded whole: unless the band ends in its background
        (:func:`_meets_its_background`), its energies are those of its
        samples.
    :return: The analysis of the band. Its integral is taken whole
        (:func:`integrate`) where the record ends in separate arrivals
        (:func:`ends_in_arrivals`), and where what follows the point at
        which the band is said to meet its noise is mostly digital silence,
        which no noise floor is: there the line was fitted to the ringing of
        the filter, and stopping at it would drop the arrivals after it.
    :raises TypeError: if *x* is not an array of ``float64``.
    """
    n = x.size
    arrivals = ends_in_arrivals(x, onset)
    centred = x - offset
    setup, q = _band_energy(
        centred,
        fs,
        onset,
        bank,
        index,
        time_reversed=time_reversed,
        early=early,
        arrivals=arrivals,
    )
    lead = setup.lead
    integration = integrate(
        q,
        fs,
        start=setup.start,
        record_start=lead,
        record_stop=lead + n,
        guard=setup.guard,
        smooth=setup.smooth,
        integration_limit=integration_limit,
        origin=lead + onset.index,
        whole=arrivals,
        last_arrival=_last_arrival(centred, fs, bank, index) if arrivals else 0.0,
    )
    if integration.seen and digital_silence(
        x, x[max(integration.stop - lead, onset.start) :]
    ):
        if bank is not None and not time_reversed and not arrivals:
            # Integrated whole, the forward filter's ringing after the last
            # sample counts too, as it does for a record that ends in arrivals.
            band = bank.filter(index, centred, trail=ring_down(bank, index))
            q = band * band
            del band
        integration = integrate(
            q,
            fs,
            start=setup.start,
            record_start=lead,
            record_stop=lead + n,
            guard=setup.guard,
            smooth=setup.smooth,
            whole=True,
            last_arrival=_last_arrival(centred, fs, bank, index),
        )
    del q
    recorded = (
        complete
        and integration_limit is None
        and not integration.whole
        and not (
            integration.seen
            and _meets_its_background(x, centred, fs, onset, bank, index, integration)
        )
    )
    curve = energies = None
    if early:
        increments = early_increments(centred, setup.kernel)
        curve = energies = early_curve(increments, fs, onset, integration)
        if integration.whole:
            curve = energies = _whole_early_curve(curve, centred, fs, bank, index)
        elif recorded:
            energies = _recorded_curve(increments, fs, onset)
            if integration.seen:
                # Truncated at the end of a window the curve falls too soon;
                # the early decay time reads the samples instead, kept as far
                # from their end as from the tail the line would have added.
                curve = _kept_clear_of_tail(energies, curve)
    return BandDecay(
        bandwidth=setup.bandwidth,
        integration=integration,
        early=curve,
        energies=energies,
        recorded=recorded,
    )
