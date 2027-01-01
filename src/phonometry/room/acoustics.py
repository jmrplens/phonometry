#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Room acoustic parameters from impulse responses per ISO 3382-1:2009
(performance spaces) and ISO 3382-2:2008 (ordinary rooms).

The measured impulse response (acquired e.g. with the swept-sine or MLS
front end of :func:`phonometry.room.impulse_response`, ISO 18233) is analysed
in fractional-octave bands (IEC 61260) in three steps.

**The start of the direct sound** is found once, on the broadband response,
"where the signal first rises significantly above the background but is more
than 20 dB below the maximum" (ISO 3382-1:2009, A.3.4), and every band counts
its time from it.

**Decay times.** Each band signal is obtained with the time-reversal
technique (ISO 3382-1:2009, 4.2.2.3; ISO 3382-2:2008, 7.3 NOTE): the response
is reversed in time, filtered once and reversed back, so the filter rings
before a sound and not into its decay. The decay curve is the backward
integral of the squared band signal (5.3.3, Equation (1)). To limit the
influence of background noise, the integration is truncated at the crossing
point between the background-noise level and a sloping line fitted to the
squared impulse response, and the missing tail is compensated assuming an
exponential decay with the rate of the last 10 dB above the noise (5.3.3,
Equation (3) and the paragraph after it). On a decay of two slopes the line is
drawn again through the slower part where that part meets the noise: 5.3.3
asks for a line "through a representative part of the squared impulse
response". The noise power is also subtracted
from the samples before the truncation point; 5.3.3 does not prescribe that,
and Clause 6 admits it ("Other algorithms that provide similar results may be
used"). The reverberation times are least-squares line fits (ISO 3382-2:2008,
Clause 6 and Annex C): T20 over -5 dB to -25 dB and T30 over -5 dB to -35 dB,
each extrapolated to a 60 dB decay (T = -60/slope). The traditional forward
analysis stays available (``decay_filtering="forward"``). A response that
ends in separate arrivals, with digital silence between them, has no
background noise to truncate at and no decay to continue: it is integrated
whole, and a range is read only 10 dB clear of its last arrival and of
the decay the record lacks.

**Early decay time and energy ratios.** A.3.4 asks to "time-window the
broadband impulse response before any filtering", and A.3.5 lets the other
measures be read from the decay curves "assuming the correct time-windowing
is carried out". The early curve of a band is therefore the energy the band
filter delivers when it is fed the broadband response from each instant on.
EDT is the least-squares line through its first 10 dB (A.2.2); the late
energy of the clarity C50/C80 (Equation (A.10)) and of the definition D50
(Equation (A.11)) is read from it, and their early energy is that of the
early part cut from the broadband response and filtered alone, ring-down
included ("The early and late components of the impulse response are
filtered separately, and the integration periods [...] are increased to
include the energy delayed by the filters"). t = 0 is the start of the direct
sound (A.2.1), and each integral from t = 0 opens 1 ms before it, in the
background the clause places the start in.

**Centre time.** Ts is "the time of the centre of gravity of the squared
impulse response" (A.2.3, Equation (A.13)), which has no early or late part to
cut. That of a band is the centre of gravity of its squared response from the
same start, with the delay of the band filter removed exactly: the half-sum of
the centres of the band filtered forward and filtered in reverse. A lone
impulse reads 0 in every band.

**Validity.** A decay time is flagged valid when it could be evaluated, the
decay curve starts far enough above the background noise and the band can
resolve it. ISO 3382-1:2009, 5.3.2 asks for "a decay curve starting at least
35 dB above the background noise in the corresponding frequency band", and
45 dB "if T30 is to be measured"; the flags ask those levels of the decay
range of the band, how far the tail C of Equation (3) lies under the start of
its decay curve, and more of a band whose product of bandwidth and decay time
is low, where the noise scatters a decay time further. A band that holds no
such range is judged on its dynamic range, the maximum of the impulse response
over the noise, from 35 dB (EDT), 46 dB (T20) and 54 dB (T30).
ISO 3382-2:2008, 7.3 bounds what a band of width B can resolve:
B T > 16 for the traditional forward analysis and B T > 4 with the
time-reversal technique. The curvature indicator C = 100 (T30/T20 - 1)
follows ISO 3382-2:2008, B.3, and the non-linearity parameter
:math:`\xi = 1000\,(1 - r^2)` its Equation (B.3); values above 10 % and 10 ‰
flag a decay curve that is far from a straight line. A decay time is not flagged
valid on a line that leaves more than 300 ‰, a level of this library: T20 and T30
wherever it does, EDT where it is over twice the T20 of its band as well. Nor
are the times of one band that no decay can have together: an EDT over three
times its T20, and a T20 over 1.25 times its T30 by more than the scatter of
the two.

Neither standard prints a worked example of the analysis. It is anchored in
closed form (a damped mode at the centre of a band, a pair of impulses, an
exponential decay) and on a measured response with published results.
"""

from __future__ import annotations

import math
from dataclasses import KW_ONLY, dataclass, field, replace
from operator import itemgetter
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    ClassVar,
    Literal,
    NamedTuple,
    Self,
    cast,
    overload,
)

import numpy as np

from .._internal.boundary import settled, settled_ratio
from .._internal.decay_limits import (
    BANDWIDTH_PER_CENTRE_FREQUENCY,
    TIME_REVERSED_BANDWIDTH_TIME_PRODUCT,
)
from .._internal.frozen import OwnsArrays
from .._internal.resolve import resolve_fs
from .._internal.types import as_float_or_array
from .._internal.validation import (
    check_engine,
    pair_of_floats,
    real_array,
    require_choice,
    require_finite,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, advisories_held, warn_caller
from . import _decay
from . import auditorium as _auditorium
from ._impulse_response import ImpulseResponseResult
from ._offset import moved_by_an_offset, offset_text
from ._shared import (
    NOISE_TAIL_FRACTION,
    TRUST_MARGIN_DB,
    BandBank,
    given_onset,
    holds_a_band,
    validate_ir,
)
from ._silence import (
    MOVES_THE_RATIOS,
    OF_THE_BACKWARD_INTEGRAL,
    BandsBeforeSilence,
    SilenceTexts,
    of_its_samples,
)
from ._untailed import Shift, UntailedBand, untailed_text
from ._window_cuts import (
    OVER_THE_EARLY_DECAY,
    Cut,
    delivered,
    delivery_text,
    is_of_its_cuts,
    leading_cuts,
    listed,
    withheld_text,
)

if TYPE_CHECKING:
    import os
    from collections.abc import Callable, Mapping, Sequence

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.signal import Signal
    from .._internal.types import (
        NumericArrayLike,
        RealScalar,
        RealValues,
        ReportEngine,
        TwoPanels,
    )
    from .._report.metadata import ReportMetadata

#: How the band signal a decay time is read from is filtered.
DecayFiltering = Literal["time_reversed", "forward"]
#: What a decay curve is the curve of.
DecayCurveQuantity = Literal["reverberation", "early_decay"]

__all__ = [
    "DECAY_CURVE_QUANTITIES",
    "DECAY_FILTERINGS",
    "DECAY_UNCERTAINTY_COEFFICIENTS",
    "FILTER_BANDWIDTH_FRACTION",
    "INTEGRATED_RESPONSE_DECAYS",
    "DecayCurve",
    "DecayTimeResult",
    "RoomAcousticsResult",
    "RoomAcousticsWarning",
    "decay_curve",
    "decay_time",
    "filter_bandwidth",
    "min_reliable_reverberation_time",
    "reverberation_time_standard_deviation",
    "room_parameters",
    "MIN_BANDWIDTH_TIME_PRODUCT",
    "MIN_DETECTOR_MULTIPLE",
]

#: The two ways a band is filtered for its decay times: ``"time_reversed"``,
#: one pass of the filter over the response reversed in time (ISO 3382-1:2009,
#: 4.2.2.3; reliable for B T > 4, ISO 3382-2:2008, 7.3 NOTE), and
#: ``"forward"``, the traditional analysis (reliable for B T > 16).
DECAY_FILTERINGS: tuple[DecayFiltering, ...] = ("time_reversed", "forward")

#: The two decay curves of a band: ``"reverberation"``, the backward integral
#: of the squared band signal that T20 and T30 are read from, and
#: ``"early_decay"``, the curve of the response windowed before it is
#: filtered (ISO 3382-1:2009, A.3.5), which the early decay time is read from.
DECAY_CURVE_QUANTITIES: tuple[DecayCurveQuantity, ...] = (
    "reverberation",
    "early_decay",
)

#: Default octave-band analysis range (ISO 3382-1:2009, 5.1: engineering
#: and precision methods cover at least 125 Hz to 4 kHz in octave bands).
_DEFAULT_BANDS = (125.0, 4000.0)

#: Evaluation ranges in dB re the steady-state level, from the level a fit
#: starts at to the level it ends at: EDT 0 -> -10 (ISO 3382-1, A.2.2);
#: T20 -5 -> -25 and T30 -5 -> -35 (ISO 3382-2:2008, Clause 6).
_EDT_RANGE = (0.0, -10.0)
_T20_RANGE = (-5.0, -25.0)
_T30_RANGE = (-5.0, -35.0)

#: A decay time that could not be read.
_NO_FIT = _decay.DecayFit(*(math.nan,) * 6)

#: The ranges over which each band is asked whether it holds a steady sound
#: that stops (:func:`phonometry.room._decay.holds_steady_sound`): those of
#: T20 and T30, which start past the direct sound.
_STEADY_TEST_RANGES = (_T20_RANGE, _T30_RANGE)

#: Least decay range, in dB, a decay time is flagged valid from, whatever its
#: evaluation range: ISO 3382-1:2009 and ISO 3382-2:2008, 5.3.2 ask the
#: excitation to be "sufficient to ensure a decay curve starting at least
#: 35 dB above the background noise in the corresponding frequency band. If
#: T30 is to be measured, it is necessary to create a level at least 45 dB
#: above the background level", and ISO 3382-2:2008, Introduction c), says of
#: an evaluation range of 20 dB that "this requires a signal-to-noise level of
#: at least 35 dB". Both levels are the depth of the lower end of the
#: evaluation range, 25 dB and 35 dB, plus the 10 dB
#: (:data:`~phonometry.room._shared.TRUST_MARGIN_DB`) a fitted range keeps
#: over the tail, and any other range is asked for that sum and no less than
#: this. The decay range is how far the tail C of 5.3.3, Equation (3), lies
#: under the start of the curve. C is the noise power over the rate of the
#: decay, and the start of the curve is the energy of the response, so the
#: ratio is that of the steady state a source would raise the band to, whose
#: decay the curve is (ISO 3382-2:2008, Clause 6), over its noise: the level
#: 5.3.2 speaks of, which the maximum of the impulse response is not.
_MIN_DECAY_RANGE_DB = 35.0

#: Products of bandwidth and decay time under which 5.3.2's levels are not
#: enough for one band of one record: the level asked grows by
#: 10 lg(P / (B T)) dB there, with P = 100 for an evaluation range of 30 dB
#: and 250 for one of 20 dB. No clause prints them. They were measured with
#: this analysis as the products with which the 95th percentile of the error
#: noise leaves in a straight decay, at the level asked, stays at 5 %, the
#: just noticeable difference of ISO 3382-1:2009, Table A.1: over 8243 bands
#: of decaying noise under stationary noise, T = 0.5 s to 2 s, each against
#: the same decay without the noise, 4.2 % for T30 at 100 (5.4 % at 70) and
#: 5.0 % for T20 at 250 (4.1 % at 370). With 35 dB and 45 dB alone it was
#: 20 % for T30 at B T of 4 to 12, and 14 % to 34 % for T20 under B T of 32.
#: They follow the variance ISO 3382-2:2008, Equation (A.4), gives a decay
#: time with the n = 10 of an integrated impulse response (A.3): its
#: G^2 (1 + H/10), from Table A.1, stands as 11.7 : 2.64 : 1 for ranges of
#: 10 dB, 20 dB and 30 dB, and the products measured as 10 to 12 : 2.5 : 1.
#: Any other range takes the power law through the two.
_T30_NOISE_PRODUCT = 100.0
_T20_NOISE_PRODUCT = 250.0

#: Dynamic range, in dB, a decay time is flagged valid from in a band that
#: holds no decay range, or in a result built without one: a band whose curve
#: carries no tail C, and every band of a record that holds no single decay
#: (:func:`room_parameters`), where the tail is not the noise of the record.
#: It is the maximum of the squared band response over the noise, not the
#: level of 5.3.2: ISO 3382-1:2009, 5.3.3 asks the noise to lie at least the
#: evaluation range plus 15 dB below that maximum (35 dB for T20, 45 dB for
#: T30) for an integration without tail compensation (C = 0), and the maximum
#: stands 1 dB to 30 dB over the start of the decay curve with the signal.
#: From these levels, with noise at exactly them under the maximum of a 1 s
#: decay, 100 draws each, the values differ in the mean from the same decay
#: without noise by +0.1 %, +0.7 % and +0.7 % (T20), 0.0 %, +0.3 % and
#: +0.1 % (T30) and +0.9 %, +1.4 % and +1.9 % (EDT) in the 1 kHz octave, the
#: 125 Hz octave and the 100 Hz one-third octave.
_MIN_DYNAMIC_RANGE_DB: Mapping[tuple[float, float], float] = MappingProxyType(
    {_EDT_RANGE: 35.0, _T20_RANGE: 46.0, _T30_RANGE: 54.0}
)

#: Dynamic range asked, in such a band, of any other evaluation range, in dB
#: above the depth of its lower level: the 21 dB that T20 has (25 dB + 21 dB =
#: 46 dB) for a range of the reverberation curve, and the 25 dB of the early
#: decay time (10 dB + 25 dB = 35 dB) for one that starts at 0 dB. Not
#: measured for those ranges themselves.
_DYNAMIC_RANGE_MARGIN_DB = 21.0
_EARLY_DYNAMIC_RANGE_MARGIN_DB = 25.0

#: The most non-linearity, 1000 (1 - r^2) in permille (ISO 3382-2:2008,
#: Equation (B.3)), the line of a T20 or a T30 can leave for the time to be
#: flagged valid. ISO 3382-1:2009, Clause 6 fits a line where the decay follows
#: "approximately a straight line" and neither standard prints a level past
#: which it does not: Annex B of the second calls more than 10 permille
#: suspicious, which the T20 and T30 of measured rooms pass often. This level
#: is this library's, measured on 2346 room responses of 14 published sets, in
#: octave and one-third-octave bands. The highest non-linearity of a published
#: value within one just noticeable difference of the one read here is 204 for
#: T20 and 196 for T30, and that of the two slopes of a pair of coupled rooms
#: 194 to 216; seven T20 and T30 of 10 s to 35 s, read from the background of a
#: church after its decay, leave 337 to 646. On an ideal decay of two
#: slopes the line passes the level only where the second is 15 to 18 times
#: longer than the first.
_MAX_NONLINEARITY_PERMILLE = 300.0

#: The evaluation ranges the level is asked of, those of T20 and T30: the line
#: of an early decay time runs over the direct sound, and is asked for the level
#: only beside the T20 of its band (:func:`_early_line_stands`), and another
#: range has no level measured.
_STRAIGHT_RANGES = frozenset({_T20_RANGE, _T30_RANGE})

#: How many times the valid T20 of its band an early decay time can be and be
#: flagged valid on a line that leaves more than
#: :data:`_MAX_NONLINEARITY_PERMILLE`. A direct sound that falls shortens the
#: early decay time and bends its line; one over twice the late decay on a bent
#: line is a regression over a shelf and a step. The two are asked together,
#: because neither tells such a value alone. Of the early decay times of 2346
#: room responses that lie within one just noticeable difference of a published
#: one, the longest beside its T20 is 1.95 times it (1.98 filtered forward) on a
#: line of 61 permille, and the longest on a line over 300 permille is 1.66 times
#: it, at 378. Of the values the two take together, the 5 of 71 computed rooms
#: read 33 % to 136 % over those of the same response through a high-pass
#: filter, and the 41 of synthetic decays near their source 1.8 to 3.9 times the
#: decay they were made with.
_MAX_EDT_OVER_T20 = 2.0

#: How many times the T20 of its band an early decay time can be and be flagged
#: valid at all, whatever its line leaves and whether that T20 is itself valid. A
#: click 0.6 s before a hall of 1 s bends the T20 as well, which loses its flag
#: and leaves an early decay time of 727 s with nothing to be compared with. Of
#: 61 919 valid early decay times of the 2346 room responses, 168 are over twice
#: the T20 of their band, 68 over 2.5 times, 32 over 3 times and 15 over 4 times.
#: Three stands well over the 1.95 that a published value has reached
#: (:data:`_MAX_EDT_OVER_T20`).
_MAX_EDT_OVER_ANY_T20 = 3.0

#: How many times the T30 of its band a T20 can be before neither is flagged
#: valid. The level of a sum of decays that start together is convex in time, and
#: the line fitted to a convex curve is no steeper over a longer range, so T30 is
#: no shorter than T20. A room fed by another one bends its curve the other way,
#: by the most where the two have one decay time, and T20 is then 1.03 times T30.
#: Past 1.25 the range of T20 holds something that is not that decay: the gap
#: between a strong direct sound, or a click, and what follows it, or a sound
#: that is held or repeated and then stops.
_MAX_T20_OVER_T30 = 1.25

#: How many standard deviations of that ratio the excess of T20 over T30 has to
#: be as well, for the two scatter in a narrow band or a short decay. The
#: deviation is that of ISO 3382-1:2009, 7.1, Equations (4) and (5), with n = 1:
#: that of a single decay of interrupted noise. Clause 7.2 values an integrated
#: impulse response at n = 10 and its deviations are 1.6 and 1.5 times smaller,
#: and T20 and T30 share 20 dB of one curve, so that four of these are six or
#: more of the scatter of a room: the flag stays wherever there is a doubt. A
#: broadband response is given no scatter, so that one filtered to a band before it
#: was read is held to the ratio alone.
_STEEPENING_DEVIATIONS = 4.0

#: The fraction of the averaging detector's own reverberation time a decay
#: time must exceed when it is analysed with the time-reversal technique
#: (ISO 3382-2:2008, 7.3 NOTE: "BT > 4 and T > Tdet/4"). The product of the
#: same NOTE is ``TIME_REVERSED_BANDWIDTH_TIME_PRODUCT``.
_TIME_REVERSED_DETECTOR_MULTIPLE = 0.25

#: The evaluation ranges the product of the time-reversal technique is taken
#: for. ISO 3382-2:2008, 7.3 NOTE states it for the reverberation time, which
#: that standard reads as T20 or T30 from 5 dB below the start of the curve,
#: and ISO 10848-1:2017, 7.3.5 for a structural reverberation time in
#: one-third-octave bands, whose range may be as short as 10 dB (7.3.4). The
#: curve of a band filtered in reverse sits below 0 dB before the direct
#: sound arrives (4.2 dB at B T = 16, more at a lower product), so a range
#: that starts above -5 dB begins in the ringing of the filter, and a short
#: one leans on it. Worst error of a damped mode at the centre of a band, of
#: eight phases, at B T = 4.01: T20 +3.7 % and T30 +1.8 % in an octave;
#: -10 dB to -30 dB +1.9 %; -5 dB to -20 dB +5.9 % in an octave and +2.6 % in
#: a one-third octave; -5 dB to -15 dB +10.7 % in an octave and +5.2 % in a
#: one-third octave (+4.3 % at B T = 4.2); -3 dB to -13 dB +18 % and -1 dB to
#: -11 dB +46 % in an octave at B T = 4.2. From B T = 16 every one of those
#: ranges is within 1 %.
_REVERSED_RANGE_START_DB = -5.0
_REVERSED_RANGE_SPAN_DB = 20.0
_REVERSED_NARROW_BAND_SPAN_DB = 10.0

#: A decay that is a straight line falls its first 10 dB in one sixth of the
#: time it takes to fall 60 dB.
_SPANS_PER_DECAY = 6.0

#: The decay a decay time is extrapolated to, in dB (ISO 3382-1:2009, 3.5:
#: "to decrease by 60 dB").
_DECAY_TIME_DB = 60.0

#: ISO 3382-1:2009, A.2.1: the upper limit of the integrals of the sound
#: strength "should correspond to a time that is greater than or equal to the
#: point at which the decay curve has decreased by 30 dB".
_MIN_DECAY_BEFORE_TAIL_DB = 30.0

#: The early part of the clarity indices and of the definition, in seconds
#: (ISO 3382-1:2009, A.2.3: 50 ms for speech, 80 ms for music).
_EARLY_LIMITS_S = (0.050, 0.080)


class RoomAcousticsWarning(PhonometryWarning):
    """A decay analysis outside the conditions ISO 3382 states for it."""


def _resolves(
    bandwidth: NDArray[np.float64] | None,
    times: NDArray[np.float64],
    limit: float | NDArray[np.float64],
) -> NDArray[np.bool_]:
    """Per band, whether ``B T`` clears the limit of 7.3 (true with no bandwidth)."""
    if bandwidth is None:
        return np.ones(np.shape(times), dtype=np.bool_)
    with np.errstate(invalid="ignore"):
        product = settled(bandwidth * times)
    return np.asarray(product > limit, dtype=np.bool_)


def _takes_reversed_limit(
    evaluation_range: tuple[float, float],
    bandwidth: NDArray[np.float64] | None,
    frequencies: NDArray[np.float64] | None,
) -> NDArray[np.bool_]:
    """Per band, whether the range earns the product of the time-reversal technique.

    A range that starts at -5 dB or below and spans 20 dB or more does in any
    band; one that spans 10 dB or more does in a band no wider than a
    one-third octave, the bands ISO 10848-1:2017, 7.3.5 states its limit for.
    A band of unknown width is taken for a wide one.
    """
    upper, lower = evaluation_range
    span = float(settled(upper - lower))
    never, always = np.zeros((), dtype=np.bool_), np.ones((), dtype=np.bool_)
    if upper > _REVERSED_RANGE_START_DB or span < _REVERSED_NARROW_BAND_SPAN_DB:
        return never
    if span >= _REVERSED_RANGE_SPAN_DB:
        return always
    if bandwidth is None or frequencies is None:
        return never
    with np.errstate(invalid="ignore", divide="ignore"):
        relative = settled(bandwidth / frequencies)
    return np.asarray(relative <= BANDWIDTH_PER_CENTRE_FREQUENCY[3], dtype=np.bool_)


def _bandwidth_time_limit(
    decay_filtering: DecayFiltering,
    evaluation_range: tuple[float, float],
    bandwidth: NDArray[np.float64] | None,
    frequencies: NDArray[np.float64] | None,
) -> NDArray[np.float64]:
    """Per band, the product ``B T`` a decay time must exceed.

    16 for the forward analysis (ISO 3382-2:2008, 7.3) and 4 for the
    time-reversed one (its NOTE) over the ranges that product was stated
    and measured for; 16 for the time-reversed analysis of any other range.
    """
    if decay_filtering != "time_reversed":
        return np.asarray(MIN_BANDWIDTH_TIME_PRODUCT)
    return np.where(
        _takes_reversed_limit(evaluation_range, bandwidth, frequencies),
        TIME_REVERSED_BANDWIDTH_TIME_PRODUCT,
        MIN_BANDWIDTH_TIME_PRODUCT,
    )


def _noise_product(span: float) -> float:
    """The product ``B T`` under which a range of ``span`` dB asks for more range.

    :data:`_T30_NOISE_PRODUCT` for 30 dB, :data:`_T20_NOISE_PRODUCT` for
    20 dB and the power of the span through the two for any other: 479 for
    15 dB and 1197 for 10 dB.
    """
    t30, t20 = (upper - lower for upper, lower in (_T30_RANGE, _T20_RANGE))
    exponent = math.log(_T20_NOISE_PRODUCT / _T30_NOISE_PRODUCT) / math.log(t30 / t20)
    return float(_T30_NOISE_PRODUCT * (t30 / span) ** exponent)


def _decay_range_needed(
    evaluation_range: tuple[float, float],
    bandwidth: NDArray[np.float64] | None,
    times: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Per band, the decay range a decay time is flagged valid from, in dB.

    The depth of the lower level of the range and
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB`, no less than the 35 dB
    of ISO 3382-1:2009, 5.3.2, which makes the 35 dB of T20 and the 45 dB of
    T30 the clause prints, and the margin of a band whose product of
    bandwidth and decay time is under :func:`_noise_product`. A broadband
    analysis, and a band of unknown width, takes no margin.
    """
    upper, lower = evaluation_range
    margin = np.zeros(np.shape(times), dtype=np.float64)
    if bandwidth is not None:
        with np.errstate(invalid="ignore", divide="ignore"):
            short = 10.0 * np.log10(_noise_product(upper - lower) / (bandwidth * times))
        margin = np.where(np.isfinite(short), np.maximum(short, 0.0), 0.0)
    return np.maximum(_MIN_DECAY_RANGE_DB, TRUST_MARGIN_DB - lower + margin)


def _straight_enough(
    times: NDArray[np.float64],
    evaluation_range: tuple[float, float],
    nonlinearity: NDArray[np.float64] | None,
) -> NDArray[np.bool_]:
    """Per band, whether a line stands for the decay over an evaluation range.

    Asked of T20 and T30 alone (:data:`_STRAIGHT_RANGES`), and of no result
    that does not carry the non-linearity of its fits: a band is then taken for
    straight, as one whose non-linearity is NaN is.

    :param times: The decay times, for the shape.
    :param evaluation_range: The range they are fitted over, in dB.
    :param nonlinearity: The non-linearity of the fits, in permille, or
        ``None``.
    """
    if nonlinearity is None or evaluation_range not in _STRAIGHT_RANGES:
        return np.ones(np.shape(times), dtype=np.bool_)
    return ~np.asarray(
        settled(nonlinearity) > _MAX_NONLINEARITY_PERMILLE, dtype=np.bool_
    )


def _steepens(
    t20: NDArray[np.float64],
    t30: NDArray[np.float64],
    bandwidth: NDArray[np.float64] | None,
) -> NDArray[np.bool_]:
    """Per band, whether T20 is longer than its T30 than a decay can leave it.

    Over :data:`_MAX_T20_OVER_T30` times it, and by
    :data:`_STEEPENING_DEVIATIONS` standard deviations of the ratio of two times
    read from a straight decay of that T20. Those are the ones of
    ISO 3382-1:2009, 7.1, Equations (4) and (5), for one decay at one position,
    added as if the two were independent. A broadband response is given no
    scatter, and the ratio alone is asked of it. False where either time is NaN, and in
    every band of a result that does not carry its bandwidth, whose scatter is unknown.

    :param t20: The T20 of each band, in seconds.
    :param t30: Its T30, in seconds.
    :param bandwidth: Its bandwidth in Hz, ``inf`` for a broadband response, or
        ``None``.
    """
    if bandwidth is None:
        return np.zeros(np.shape(t20), dtype=np.bool_)
    ratio = settled_ratio(t20, t30)
    unit = math.hypot(
        *(g * math.sqrt(1.0 + h) for g, h in DECAY_UNCERTAINTY_COEFFICIENTS.values())
    )
    with np.errstate(invalid="ignore", divide="ignore"):
        spread = _STEEPENING_DEVIATIONS * unit / np.sqrt(bandwidth * t20)
        beyond = settled(ratio - 1.0) > settled(spread)
    return np.asarray((ratio > _MAX_T20_OVER_T30) & beyond, dtype=np.bool_)


def _early_line_stands(
    edt: NDArray[np.float64],
    t20: NDArray[np.float64],
    t20_valid: NDArray[np.bool_],
    nonlinearity: NDArray[np.float64] | None,
) -> NDArray[np.bool_]:
    """Per band, whether a line stands for the first 10 dB of the decay.

    False where the early decay time is over :data:`_MAX_EDT_OVER_ANY_T20` times
    the T20 of its band, or over :data:`_MAX_EDT_OVER_T20` times a valid one
    while its line leaves more than :data:`_MAX_NONLINEARITY_PERMILLE`. The
    second is not asked of a result that does not carry the non-linearity of its
    early fit.

    :param edt: The early decay times.
    :param t20: The T20 of the same bands.
    :param t20_valid: Whether those can be relied on by themselves.
    :param nonlinearity: The non-linearity of the early fits, in permille, or
        ``None``.
    """
    ratio = settled_ratio(edt, t20)
    stands = np.asarray(~(ratio > _MAX_EDT_OVER_ANY_T20), dtype=np.bool_)
    if nonlinearity is None:
        return stands
    bent = settled(nonlinearity) > _MAX_NONLINEARITY_PERMILLE
    longer = (ratio > _MAX_EDT_OVER_T20) & t20_valid & bent
    return np.asarray(stands & ~longer, dtype=np.bool_)


def _range_suffices(
    evaluation_range: tuple[float, float],
    times: NDArray[np.float64],
    *,
    decay_range: NDArray[np.float64] | None,
    dynamic_range: NDArray[np.float64],
    bandwidth: NDArray[np.float64] | None,
) -> NDArray[np.bool_]:
    """Per band, whether the noise lies far enough under a decay time.

    By the decay range where the band has one (:func:`_decay_range_needed`),
    and by its dynamic range where it has none.
    """
    upper, lower = evaluation_range
    margin = (
        _EARLY_DYNAMIC_RANGE_MARGIN_DB if upper >= 0.0 else _DYNAMIC_RANGE_MARGIN_DB
    )
    peak = _MIN_DYNAMIC_RANGE_DB.get(evaluation_range, margin - lower)
    with np.errstate(invalid="ignore"):
        enough = np.asarray(settled(dynamic_range) >= peak, dtype=np.bool_)
        if decay_range is None:
            return enough
        needed = _decay_range_needed(evaluation_range, bandwidth, times)
        reached = settled(decay_range) >= settled(needed)
    return np.where(np.isnan(decay_range), enough, reached)


@dataclass(frozen=True)
class RoomAcousticsResult(OwnsArrays):
    """Per-band room acoustic parameters from one impulse response.

    All arrays have one entry per analysis band (``frequencies`` holds the
    exact band centre frequencies; it is ``None`` for a broadband
    analysis, in which case the arrays have length 1). ``edt``, ``t20``
    and ``t30`` are decay times in seconds extrapolated to 60 dB
    (ISO 3382-1:2009, A.2.2; ISO 3382-2:2008, Clause 6); ``c50``/``c80``
    are early-to-late indices in dB (Equation (A.10)), ``d50`` the
    definition ratio (Equation (A.11)) and ``ts`` the centre time in
    seconds (Equation (A.13); the Table A.1 JND is 10 ms). ``ts`` is the
    centre of gravity of the squared band response from the start of the
    direct sound, with no filter delay in it; an analyser that filters
    forward and times each band from the broadband start reads it longer by
    the delay of its filter, about 31 ms in the 100 Hz one-third octave and
    3 ms at 1 kHz for a filter of six poles, and apart by what a filter of
    another shape lets through beside the band. A weak band whose arrivals nearly
    cancel, or whose noise was about all it held, can have its centre of gravity
    before the direct sound, and its ``ts`` is then negative: of 56 304 one-third
    octaves of 2346 measured responses, 176 are, and 59 lie more than the 1 ms
    before it at which the integral opens. :func:`room_parameters` names the lowest
    of those in a warning and keeps its value.

    ``dynamic_range`` is the peak-to-noise-floor distance of the squared
    band impulse response in dB. ``decay_range`` is how far the decay curve
    of the band starts over its background noise, in dB, the level
    ISO 3382-1:2009, 5.3.2 asks the excitation for: the level of the start of
    the curve T20 and T30 are read from over the tail C it was compensated
    with (5.3.3, Equation (3)). ``early_decay_range`` is that of the curve
    EDT is read from, which starts at the direct sound; C50, C80, D50 and Ts
    are read with no tail in a band whose tail lies less than 15 dB under it,
    unless the band is read to where a recording stops holding it.
    ``decay_range_is_lower_bound`` is true where the band is read to the end of
    its record without being seen to meet its noise. The record then shows
    only that the noise is no higher than the mean of its last tenth, the
    decay there included: the two ranges are taken over the C of that level,
    and the range of the band is at least the one given where the record ends
    within the decay. Where it ends past the point at which the band meets its
    noise, that mean is an estimate of the noise from 2 B tau independent
    values (tau the length of the tenth), and the band is read this way only
    where the estimate came out low, so that the range given can stand over the
    one a longer record shows: on decays of 0.5 s to 4 s, by more than 3 dB in
    fewer than 1 of 100 such bands where the record ends with the decay line
    5 dB under the noise, in 2 to 5 of 100 with it 10 dB under and in 6 to 30
    of 100 with it 15 dB under, where few bands are still read this way, and in
    1 of 12 905 with 32 values or more.
    The two ranges are NaN in a band with no tail (no decay line could be
    fitted, or the response is integrated whole) and in every band of a
    response that holds no single decay (:func:`room_parameters`), where the
    tail is not the noise of the record.

    ``edt_valid``, ``t20_valid`` and
    ``t30_valid`` are read from the fields, so they are not fields
    themselves. Each is true where the value could be evaluated, the range
    suffices and the band can resolve the decay, and where a straight line
    stands for the curve, which EDT is asked only where it is over twice the T20
    of its band. The range asked is 35 dB of
    ``early_decay_range`` for EDT, 35 dB of ``decay_range`` for T20 and 45 dB
    for T30 (5.3.2), and in a narrow band or a short decay 10 lg(P/(B T)) dB
    more, B T the product of ``bandwidth`` and the decay time: P is 250 for
    T20 and 100 for T30, from which product up nothing is added, and EDT asks
    for more under a product of 38. The 35 dB of EDT are those of the curve it
    is read from: 95 of 100 values of its fit hold within 5 % from about 30 dB
    where the product of bandwidth and EDT is 120 or more, and not before
    32 dB, or the level asked under a product of 38, where it is less
    (:meth:`edt_valid`). The products P and 38 were measured on this analysis
    and are not the standard's
    (:meth:`t20_valid`). A band whose range is NaN, and a
    result built without the ranges, is judged on ``dynamic_range`` instead,
    from 35 dB (EDT), 46 dB (T20) and 54 dB (T30). The range bounds what
    noise and the end of the record leave in a straight decay; it says
    nothing of a decay that is not straight, as one a strong direct sound
    bends, which ``nonlinearity_edt``, ``nonlinearity_t20``,
    ``nonlinearity_t30`` and ``curvature`` show. A reverberation time is specified from a curve that follows
    approximately a straight line (ISO 3382-1:2009, Clause 6;
    ISO 3382-2:2008, Clause 6), and T20 or T30 is not valid where its line
    leaves more than 300 permille. That level is this library's, measured, and
    not the standard's, whose Annex B calls more than 10 permille suspicious: a
    second decay up to 15 times longer than the first stays under it, and above
    it lie a background read as a second decay and the knee of a direct sound
    20 dB or more over the reverberation. An EDT is not valid where its line
    leaves more than those 300 permille and it is over twice a T20 of its band
    that is valid by itself as well (:meth:`edt_valid`); the first alone is what
    a direct sound does to it near the source.

    The decay times of a band are held to each other as well. An EDT over three
    times its T20 is not valid, whatever its line and whether that T20 is itself
    valid; and where T20 is over 1.25 times T30, by more than four standard
    deviations of the two, neither is (:meth:`t20_valid`), with a warning of
    :func:`room_parameters`. A flag that is taken off moves no value: each is
    kept as it was fitted.
    The band resolves the decay with
    ``bandwidth`` times the decay time above 4 for the
    time-reversed analysis and above 16 for the forward one
    (ISO 3382-2:2008, 7.3 and its NOTE). For the early decay time the product
    is taken with six times ``early_decay_span``, the decay time of a
    straight decay that falls its first 10 dB in that span, and must exceed
    16: that is this library's reading, the clause states its limit for a
    reverberation time. A result built without ``bandwidth`` or
    ``early_decay_span`` is judged on the range alone.

    ``curvature`` is C = 100*(T30/T20 - 1) in percent (ISO 3382-2:2008, B.3);
    values above 10 % indicate an unreliable, non-straight decay.
    ``nonlinearity_t20`` and ``nonlinearity_t30`` are the parameter
    1000 (1 - r²) of ISO 3382-2:2008, Equation (B.3), in permille, of the two
    fits: 0 ‰ to 5 ‰ is typical and more than 10 ‰ a curve far from a
    straight line. ``nonlinearity_edt`` is that of the fit of EDT, whose line runs
    over the direct sound and leaves more: the levels of Annex B are of a
    reverberation time. ``truncation_level`` is the level, in dB re the start of
    the decay curve, of the tail the integration was compensated with
    (ISO 3382-1:2009, 5.3.3, the C of Equation (3)); a decay time whose range
    reaches within 10 dB of it is NaN, and it is ``+inf`` where no decay line
    could be fitted. Where the response holds no decay to read
    (:func:`room_parameters`), it is the level the reading of its broadband
    response sets: ``+inf`` for a steady sound or separate arrivals, and the
    level of the decay a record that stops lacks, or of the energy a later
    sound holds, where that lies above the tail, and ``+inf`` in a band that
    shows no decay line before the later sound. In a band read as the record
    cut before a later sound, it is the higher of the level that record gives
    and of what the band holds after the cut. A response that ends in
    separate arrivals, with digital silence between them (one computed from
    image sources), holds no noise
    and no tail: it is integrated whole, its ``dynamic_range`` is ``inf``,
    and ``truncation_level`` is the level under which its curve holds no
    more decay: ``+inf`` where no decay line could be fitted, as for a single
    impulse; where one could, the higher of the level of its last arrival
    alone and, if the line stays above the noise of the last tenth to the
    end, the level of the tail it would add past the end, or, if it meets
    that noise inside the record, the level of what the band holds from the
    start of its last tenth on.
    ``bandwidth`` is the bandwidth of each band in Hz, ``inf`` for a
    broadband analysis: the value ISO 3382-1:2009, 7.1 prints for the octave
    and one-third-octave filters, the width of the band for another
    fraction. ``early_decay_span`` is the time, in seconds from the
    start of the direct sound, the early curve takes to fall its first 10 dB.

    ``edt_cut_share``, ``c50_cut_share``, ``c80_cut_share`` and ``ts_cut_share``
    say how much of what a band holds of the response the cuts of the window a
    reading rests on deliver by themselves, 0 to 1 and more
    (:func:`room_parameters`). That of C50, and of D50, is the share of the cut
    at the start of the integrals and of the one at 50 ms, added; that of C80
    takes the one at 80 ms instead. That of Ts is the share of the cut at the
    start alone where the band shows a decay line and neither that share nor that
    of the step the record ends on is over 0.1; elsewhere it is that share and the
    larger of the two inner ones, added. A finite ``truncation_level`` does not
    say that a band has such a line: where the sound of a record stops, or sounds
    again, it is the level the band has there, with a line or without.
    That of EDT is the larger of the share of the cut at the start and of the part
    of ``early_decay_span`` over which the cut at each sample delivers more
    than half of what the band holds from there on. A reading is NaN where its
    share is over 0.5. Under it the reading is given, and is less sure the
    larger its own share: on a source that rolls off, against the same response
    not rolled off, C80 lay within 1 dB in 94 % or 95 % of the bands with its
    share under 0.02, 47 % to 68 % from 0.02 to 0.1, 22 % to 44 % from 0.1 to 0.2
    and 17 % to 33 % from 0.2 to 0.5, and a valid EDT within 10 % in 86 % to 97 %
    under 0.02 and in 42 % to 78 % from 0.02 to 0.5, over three sets of decays and
    filters. A cut that takes energy out of the band counts as
    zero. The four are NaN for a broadband analysis, which no filter spreads a
    cut in, and in a band that holds nothing.

    A Ts given where C50 and C80 are not is less sure than the others: in the
    one-third octaves of measured rooms 85 % of those lay within a factor of 2
    of the Ts of the bands beside them, against 98 % of the rest of the same
    records, and most of the ones apart at 50 Hz and 63 Hz. The decay line is
    that of ``decay_filtering``, so the two filterings can disagree on whether
    a band has one. No range of decay is asked of Ts: in a band whose line stops
    a few decibels under its start it holds the noise of the band, and where that
    band is read without its tail the warning says what that can be.

    :ivar decay_filtering: The analysis ``t20`` and ``t30`` come from:
        ``"time_reversed"``, one pass of the filter over the response reversed
        in time, or ``"forward"``, the traditional analysis.
    """

    #: The units the field names do not say, as the docstring gives them.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {
            "bandwidth": "Hz",
            "c50": "dB",
            "c80": "dB",
            "curvature": "%",
            "decay_range": "dB",
            "dynamic_range": "dB",
            "early_decay_range": "dB",
            "early_decay_span": "s",
            "edt": "s",
            "nonlinearity_edt": "‰",
            "nonlinearity_t20": "‰",
            "nonlinearity_t30": "‰",
            "t20": "s",
            "t30": "s",
            "ts": "s",
        }
    )

    frequencies: NDArray[np.float64] | None
    edt: NDArray[np.float64]
    t20: NDArray[np.float64]
    t30: NDArray[np.float64]
    c50: NDArray[np.float64]
    c80: NDArray[np.float64]
    d50: NDArray[np.float64]
    ts: NDArray[np.float64]
    dynamic_range: NDArray[np.float64]
    curvature: NDArray[np.float64]
    _: KW_ONLY
    truncation_level: NDArray[np.float64] | None = None
    bandwidth: NDArray[np.float64] | None = None
    early_decay_span: NDArray[np.float64] | None = None
    nonlinearity_edt: NDArray[np.float64] | None = None
    nonlinearity_t20: NDArray[np.float64] | None = None
    nonlinearity_t30: NDArray[np.float64] | None = None
    decay_range: NDArray[np.float64] | None = None
    early_decay_range: NDArray[np.float64] | None = None
    decay_range_is_lower_bound: NDArray[np.bool_] | None = None
    edt_cut_share: NDArray[np.float64] | None = None
    c50_cut_share: NDArray[np.float64] | None = None
    c80_cut_share: NDArray[np.float64] | None = None
    ts_cut_share: NDArray[np.float64] | None = None
    decay_filtering: DecayFiltering = "time_reversed"

    def __post_init__(self) -> None:
        """Reject a result whose parameters do not run over the same bands.

        The ISO 3382 fiche prints one row per band, taking the row count from
        ``t30`` and reading every other parameter at that row's index, with
        the band label of the row taken from ``frequencies``. A parameter one
        entry longer than the rest is dropped off the end of the table; one
        entry shorter raises an index error out of the row builder itself,
        while the rows are still plain lists, naming neither the field nor
        the two lengths. Worse than either, the boxed mid-frequency
        reverberation time is read by looking the 500 Hz and 1000 Hz bands up
        in ``frequencies`` and taking ``t30`` at the index found there, so a
        band axis that has slipped against the parameters quotes another
        band's decay time under the "500-1000 Hz" label, on a sheet that
        renders without complaint and whose verdict row then compares that
        number with the target.

        The validity flags are read from the ranges, ``bandwidth`` and
        ``early_decay_span`` along the same axis, and the plot greys and
        hatches the bars of the bands they reject, pairing each bar with its
        flag under a strict zip.

        :raises ValueError: if any per-band array disagrees with the rest, or
            ``decay_filtering`` is not one of the two analyses.
        :raises TypeError: if ``decay_filtering`` is not a text.
        """
        require_choice(self.decay_filtering, "decay_filtering", DECAY_FILTERINGS)
        require_ranks(
            self,
            frequencies=1,
            edt=1,
            t20=1,
            t30=1,
            c50=1,
            c80=1,
            d50=1,
            ts=1,
            dynamic_range=1,
            curvature=1,
            truncation_level=1,
            bandwidth=1,
            early_decay_span=1,
            nonlinearity_edt=1,
            nonlinearity_t20=1,
            nonlinearity_t30=1,
            decay_range=1,
            early_decay_range=1,
            decay_range_is_lower_bound=1,
            edt_cut_share=1,
            c50_cut_share=1,
            c80_cut_share=1,
            ts_cut_share=1,
        )
        require_same_length(
            self,
            "frequencies",
            "edt",
            "t20",
            "t30",
            "c50",
            "c80",
            "d50",
            "ts",
            "dynamic_range",
            "curvature",
            "truncation_level",
            "bandwidth",
            "early_decay_span",
            "nonlinearity_edt",
            "nonlinearity_t20",
            "nonlinearity_t30",
            "decay_range",
            "early_decay_range",
            "decay_range_is_lower_bound",
            "edt_cut_share",
            "c50_cut_share",
            "c80_cut_share",
            "ts_cut_share",
        )

    def _judged(
        self, name: Literal["edt", "t20", "t30"]
    ) -> tuple[NDArray[np.bool_], NDArray[np.bool_], NDArray[np.bool_]]:
        """The three parts of a validity flag a decay time earns by itself.

        :param name: The decay time the flag is of.
        :return: Per band, whether the range suffices for it
            (:func:`_range_suffices`), whether the band can resolve it and
            whether a line stands for its decay: that of T20 and T30 by itself
            (:func:`_straight_enough`), that of EDT beside the T20 of its band
            (:func:`_early_line_stands`).
        """
        if name == "edt":
            reached = _range_suffices(
                _EDT_RANGE,
                self.edt,
                decay_range=self.early_decay_range,
                dynamic_range=self.dynamic_range,
                bandwidth=self.bandwidth,
            )
            stands = _early_line_stands(
                self.edt, self.t20, self._stands("t20"), self.nonlinearity_edt
            )
            if self.early_decay_span is None:
                return reached, np.ones(np.shape(self.edt), dtype=np.bool_), stands
            straight = _SPANS_PER_DECAY * self.early_decay_span
            resolved = _resolves(self.bandwidth, straight, MIN_BANDWIDTH_TIME_PRODUCT)
            return reached, resolved, stands
        times, evaluation_range, nonlinearity = (
            (self.t20, _T20_RANGE, self.nonlinearity_t20)
            if name == "t20"
            else (self.t30, _T30_RANGE, self.nonlinearity_t30)
        )
        reached = _range_suffices(
            evaluation_range,
            times,
            decay_range=self.decay_range,
            dynamic_range=self.dynamic_range,
            bandwidth=self.bandwidth,
        )
        limit = _bandwidth_time_limit(
            self.decay_filtering, evaluation_range, self.bandwidth, self.frequencies
        )
        return (
            reached,
            _resolves(self.bandwidth, times, limit),
            _straight_enough(times, evaluation_range, nonlinearity),
        )

    def _stands(self, name: Literal["edt", "t20", "t30"]) -> NDArray[np.bool_]:
        """Whether a decay time is there and holds every part of its flag.

        That is the whole flag of EDT. Those of T20 and T30 also ask that the two
        can be of one decay (:func:`_steepens`), which says nothing of how far
        the noise lies nor of the line of either: EDT is compared with a T20 that
        stands by itself.
        """
        there = np.isfinite(np.asarray(getattr(self, name), dtype=np.float64))
        return np.asarray(
            np.logical_and.reduce((there, *self._judged(name))), dtype=np.bool_
        )

    def _steepened(self) -> NDArray[np.bool_]:
        """Per band, whether its T20 and T30 cannot be of one decay."""
        return _steepens(self.t20, self.t30, self.bandwidth)

    @property
    def edt_valid(self) -> NDArray[np.bool_]:
        """Per band, whether the EDT can be relied on.

        The value could be evaluated, ``early_decay_range`` reaches 35 dB
        (ISO 3382-1:2009, 5.3.2), or 20 dB + 10 lg(1197/(B EDT)) dB where
        that is more, at a product of ``bandwidth`` and EDT under 38, and
        ``bandwidth`` times six times ``early_decay_span`` exceeds 16
        (ISO 3382-2:2008, 7.3, read for a decay that is a straight line over
        its first 10 dB). A band with no early decay range is judged on a
        ``dynamic_range`` of 35 dB instead.

        The 35 dB are the level 5.3.2 asks of a decay curve, and A.2.2 reads
        the EDT from that curve ("as the conventional reverberation time")
        without a level of its own: they say that the curve meets the standard,
        not where an EDT turns wrong. An EDT that is given and not flagged for
        its range or its bandwidth is of two kinds. Where ``bandwidth`` times
        six times ``early_decay_span`` does not exceed 16, the band filter
        cannot follow the fall of the first 10 dB and the value is not the
        room's, whatever its range. Where that product is exceeded and only
        ``early_decay_range`` is short, the value is that of a curve the
        standard does not accept, to be reported with its range and not as
        measured to ISO 3382-1.

        Of 22 measured responses with stationary noise added, an EDT of that
        second kind with 30 dB to 35 dB of range lay within 5 %, the just
        noticeable difference of Table A.1, of that of the response without the
        noise in 99 of 100 bands with a product of ``bandwidth`` and EDT from
        120, in 92 of 100 from 38 to 120 and in 82 of 100 under 38; with 25 dB
        to 30 dB in 94, 77 and 60 of 100; with 20 dB to 25 dB in 75, 44 and 33
        of 100. Synthetic decays agree from a product of 120, 98 of 100 at
        30 dB to 35 dB, unless the direct sound stands 10 dB over the
        reverberation: then 39 of 100, and 63 of 100 with the flag at 35 dB to
        40 dB, a decay that is not straight, of which the range says nothing.

        Where the result carries ``nonlinearity_edt``, an EDT over twice a
        T20 of its band that is valid by itself, whatever its T30 says of it, is
        also asked for a line that leaves no more than 300 permille. A direct sound that falls shortens the EDT and bends its
        line, and that is the EDT of A.2.2, so the line alone is not asked. An
        EDT over twice the late decay on a line that is not straight is a
        regression over a shelf and a step: the sound that follows the direct one
        is too weak for the curve to fall, until more of it comes and goes, and
        no straight line stands for that (Clause 6). The two levels are this
        library's. In the Whispering Gallery of St Paul's Cathedral the EDT of
        seven one-third octaves of three responses, 15.3 s to 16.8 s beside a T20
        of 2.2 s to 4.5 s, is not flagged, its lines leaving 753 to 826 permille;
        the value stays. Of the values read within one just noticeable difference
        of a published one, the highest is 1.95 times its T20, on a line of
        61 permille, and the highest on a line over 300 permille 1.66 times.

        An EDT over three times the T20 of its band is not flagged at all, on
        any line and beside any T20, valid or not: the sound of a click 0.6 s
        before a hall of 1 s bends the line of T20 as well, and an EDT of 727 s
        would stand beside it. A level line is also a straight one: a direct
        sound 9 dB over the rest of a decay of 2 s, most of which comes 0.3 s
        later, reads 26.8 s in the 500 Hz octave beside a T20 of 2.59 s, on
        251 permille. Of the 61 919 values of 2346 measured responses that the
        other questions leave valid, 32 are over three times their T20.

        What it leaves flagged: an EDT of two to three times its T20 on a
        straighter line, which in a low band can be a slow build-up of the sound,
        and one that starts on a shelf and stays under twice T20. And between two
        and three times a T20 that is not valid by itself its line is not asked: of
        those responses, 1 octave band and 6 one-third-octave bands keep the flag
        on a line over 300 permille, one of them of 3.62 s beside 1.72 s on
        416 permille. An EDT with no T20 is compared with nothing. Compare an EDT
        with the T20 of its band, and with T30 where that T20 has no flag.
        """
        return self._stands("edt")

    @property
    def t20_valid(self) -> NDArray[np.bool_]:
        """Per band, whether T20 can be relied on.

        The value could be evaluated, ``decay_range`` reaches the 35 dB of
        ISO 3382-1:2009, 5.3.2, and 10 lg(250/(B T20)) dB more where the
        product of ``bandwidth`` and T20 is under 250, and that product
        exceeds the limit of ISO 3382-2:2008, 7.3 for ``decay_filtering``. A
        band with no decay range is judged on a ``dynamic_range`` of 46 dB
        instead. Its line leaves no more than 300 permille of
        ``nonlinearity_t20``, where the result carries it: past that no
        straight line stands for the decay (Clause 6), and the level is this
        library's.

        Within 2 dB over the level asked, of the T20 that the straight decays of
        measured responses read under noise of their own spectrum, 9 in 100 lie
        more than 5 % off the one read without it up to a product of 100, 7 in
        100 from 100 to 250 and 3 in 1000 over that, by up to 11 %. Where the
        decay is not straight, its curvature over 10 %, 36 in 100 do, most of
        them short, by up to 24 % and one by 68 %, for the noise hides its
        slower part.

        Neither T20 nor T30 is flagged where T20 is over 1.25 times T30 and that
        excess is over four standard deviations of the ratio of the two, whatever
        the flag of the other. The integrated curve of decays that start together is
        convex in level, however many they are, and a line fitted further down a
        convex curve is no steeper, so T30 is no shorter than T20. A room fed by
        another one bends its curve the other way, by 3.1 % at most. A T20 well over
        its T30 is read over something else: the gap after a direct sound or a click
        far stronger than what follows it, a sound held or repeated that then stops,
        or a simulation that runs out of reflections. The 1.25 is this library's.

        The deviation is that of ISO 3382-1:2009, 7.1, with n = 1, a single decay
        of interrupted noise: 0.88 (2.90/(B T20))^(1/2) for T20 and
        0.55 (2.52/(B T20))^(1/2) for T30. It is 1.5 times that of an integrated
        response (7.2, n = 10), so the flag stays where there is a doubt. Where
        ``bandwidth`` is not given the two are not compared. Of 2346 measured
        responses 42 have a band that loses a flag so.

        A broadband response is given no scatter. One that was filtered to a band
        before it was read scatters as that band does, and can lose the two flags
        of a straight decay: read it with that band as ``limits``.

        The flag says that the two disagree, not which of them is wrong, and the
        T30 can be the right one. In a library and two halls with 169 to 221
        measured responses each, the 11 values of T30 that lose their flag,
        time-reversed, lie within 10 % of the median T30 of the band in the room,
        and the T20 beside them 15 % to 121 % over it.

        Under 1.25 times, or within the scatter of a narrow band, both keep their
        flags over the same gap. A hall of T = 1 s that starts 0.2 s after a click
        reads T20 1.47 s and T30 1.20 s broadband, both flagged valid. Its
        ``curvature`` of -18 % is what shows it: but for the scatter of a narrow
        band, that of a sum of decays is not under zero, nor that of a room fed by
        another one under -3 %.
        """
        return self._stands("t20") & ~self._steepened()

    @property
    def t30_valid(self) -> NDArray[np.bool_]:
        """Per band, whether T30 can be relied on.

        The value could be evaluated, ``decay_range`` reaches the 45 dB of
        ISO 3382-1:2009, 5.3.2, and 10 lg(100/(B T30)) dB more where the
        product of ``bandwidth`` and T30 is under 100, and that product
        exceeds the limit of ISO 3382-2:2008, 7.3 for ``decay_filtering``. A
        band with no decay range is judged on a ``dynamic_range`` of 54 dB
        instead. Its line leaves no more than 300 permille of
        ``nonlinearity_t30``, where the result carries it, as that of T20.
        It is not flagged beside a T20 over 1.25 times as long, beyond the
        scatter of the two (:meth:`t20_valid`).
        """
        return self._stands("t30") & ~self._steepened()

    @overload
    def plot(
        self, ax: None = None, *, language: Language = "en", **kwargs: Any
    ) -> TwoPanels: ...

    @overload
    def plot(self, ax: Axes, *, language: Language = "en", **kwargs: Any) -> Axes: ...

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes | TwoPanels:
        """Plot per-band decay times (EDT/T20/T30) and clarity (C50/C80).

        Invalid bands are hatched and greyed. With ``ax`` given, only the
        decay-times panel is drawn on it. Requires matplotlib
        (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` it drew on, or the tuple of two without ``ax``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_room_acoustics

        check_language(language)
        return plot_room_acoustics(self, ax=ax, language=language, **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render a room acoustic parameters fiche to a PDF (ISO 3382-1/-2).

        Writes a one-page report laid out like a room-acoustics measurement
        report: the standard-basis line, an optional metadata header block
        (room, volume, source/receiver positions, climate ...), the full-width
        per-band parameter table (T20/T30/EDT and C50/C80/D50/Ts) above the
        result's own per-band decay-time plot (:meth:`plot`), the boxed
        mid-frequency reverberation time T_mid (the mean of the 500 Hz and
        1000 Hz band T30; a one-third-octave analysis averages the 500 Hz and
        1 kHz one-third-octave bands and labels them as such), an optional
        verdict row and a footer with the fixed disclaimer. ISO 3382-1/-2 are
        characterisation standards with no intrinsic pass/fail, so the verdict
        row appears only when a target T is supplied through
        ``metadata.requirement`` (read as the maximum acceptable value of
        whichever descriptor the box carries). A broadband result
        (``frequencies`` is ``None``) has no 500 Hz and 1000 Hz bands to average,
        so the box and the verdict fall back to the plain broadband T30 instead
        of a mid-frequency average, with no "500-1000 Hz" label; so does a
        banded result that does not span both mid bands, or that spans them
        with a NaN T30 in either, which box and compare the first finite T30
        band (the box names that band, the verdict line does not).

        :param path: Destination path of the PDF file.
        :param metadata: Optional
            :class:`~phonometry.ReportMetadata`; ``None`` produces a bare
            characterisation fiche (body, result and disclaimer only). The
            room-specific fields ``room_volume``, ``n_source_positions`` and
            ``n_receiver_positions`` populate the header; ``requirement`` is read
            as the maximum acceptable reverberation time, compared with the
            descriptor the result box shows (the mid-frequency T where both mid
            bands carry a finite T30, otherwise a single band's T30).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: Accepted for parity with the other fiches; the room
            table already shows every computed parameter, so it has no effect.
        :param language: Fiche language: ``"en"`` (default, English) or
            ``"es"`` (Spanish, with a comma decimal separator).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"``, or the table
            and its footnotes are longer than the page, as those of a
            one-third-octave range under a full header can be.
        :raises ImportError: If reportlab is not installed
            (the ``[report]`` extra), or matplotlib is missing for
            the embedded figure (the ``[plot]`` extra).
        """
        from .._i18n import check_language

        check_language(language)
        check_engine(engine)
        from .._report.iso3382 import render_iso3382_report

        return render_iso3382_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


@dataclass(frozen=True)
class DecayCurve(OwnsArrays):
    """Decay curve of an impulse response, from one of its two integrals.

    ``times`` holds the sample times in seconds from the start of the direct
    sound and ``levels`` the decay levels in dB, 0 dB at the first sample, up
    to the noise truncation point (ISO 3382-1:2009, 5.3.3). ``band`` is the
    octave/third-octave band centre in Hz, or ``None`` for a broadband decay.
    The curve is read by name, ``curve.times`` and ``curve.levels``, like every
    other record: it does not unpack as the ``(time, level)`` pair
    :func:`decay_curve` returned before it.

    ``quantity`` says which curve it is. ``"reverberation"`` is the backward
    integral of the squared band signal, which T20 and T30 are read from. For
    a band analysed with the time-reversal technique it starts before the
    direct sound, at a negative time, because the filter rings before the
    sound there, and its 0 dB is the whole energy of the band (Clause 6: "the
    steady state level is the total level of the integrated impulse
    response"). ``"early_decay"`` is the curve of the response windowed
    before it is filtered (A.3.5), which the early decay time is read from;
    it starts 1 ms before the direct sound.

    ``truncation_level`` is the level, in dB re the first sample, of the tail
    the integration was compensated with (5.3.3, the C of Equation (3)). A
    decay range that reaches within 10 dB of it is extrapolation and is not
    evaluated. ``-inf``, the default, says nothing was added. The early curve
    of a band that a window cut before its background (:func:`decay_curve`)
    adds nothing either, and holds the level of the tail it would otherwise
    have been given, re the energy of the samples it holds, under which no
    range is read; where its record ends over the background it holds before the
    direct sound, the level of what the curve holds from the start of its last
    tenth on if that is higher. On the
    reverberation curve ``+inf`` says no decay line could be fitted, so no
    range is evaluated; the early curve of such a response, unless it ends
    in separate arrivals, is the whole of what was recorded, with nothing
    added, and holds the level of what it holds from the start of the last
    tenth of the record on, where the library measures the noise of 5.3.3:
    nothing told a decay from what the record ends on. Where the response holds no decay to
    read (:func:`room_parameters`), the level is the one its verdict sets on
    both curves: ``+inf`` for a steady sound that stops or separate
    arrivals, and for a sound that stops above its background or sounds
    again after its decay, the higher of the tail and the level of the decay
    it lacks or of the energy the later sound holds, and ``+inf`` in a band
    that shows no decay line before the later sound; in a band read as the
    record cut before a later sound, the higher of the level that record gives
    and of what the band holds after the cut. A response
    that ends in separate arrivals, with digital silence between them, is
    integrated whole and nothing is added to it; on its reverberation curve
    the level is ``+inf`` where no decay line could be fitted, as for a
    single impulse, and where one could, the higher of that of the last
    arrival alone and, if the line stays above the noise of the last tenth
    to the end, that of the tail it would add past the end of the record,
    or, if it meets that noise inside the record, that of what the band
    holds from the start of its last tenth on; on its early curve it is that of the last arrival
    alone, 0 dB for a single impulse, so that no range is read under the
    point where the arrivals stop.

    :ivar quantity: Which curve it is: ``"reverberation"``, the backward
        integral of the squared band signal, or ``"early_decay"``, the curve
        of the response windowed before it is filtered.
    """

    times: NDArray[np.float64]
    levels: NDArray[np.float64]
    band: float | None = None
    _: KW_ONLY
    quantity: DecayCurveQuantity = "reverberation"
    truncation_level: float = -math.inf

    def __post_init__(self) -> None:
        """Reject a curve whose two halves are not the same curve.

        ``times`` and ``levels`` are one sampled decay read off by position:
        the plot draws the levels against the times point for point, and each
        straight-line fit cuts its evaluation range as a mask over ``levels``
        and indexes ``times`` with it, so a decay time is only ever as right as
        the pairing. Nothing downstream re-establishes it, and the two arrays
        are read off the record and handed on into code that never sees this
        class again. Left to be discovered there, the halves are reported by
        matplotlib or numpy as a pair of shapes, from inside whatever finally
        drew them, which for a curve computed once and plotted later is a long
        way from the point the two parted company.

        ``band`` is a single centre frequency labelling the whole curve, not
        an axis, and is left out.

        :raises ValueError: if ``times`` and ``levels`` differ in length, or
            ``quantity`` is not one of the two curves.
        :raises TypeError: if ``quantity`` is not a text.
        """
        require_choice(self.quantity, "quantity", DECAY_CURVE_QUANTITIES)
        require_ranks(self, times=1, levels=1)
        require_same_length(self, "times", "levels", axis="sample")

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the decay curve with optional straight T-fit overlays.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`. Pass ``fits=False`` to omit the
        EDT/T20/T30 fit lines.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_decay_curve

        check_language(language)
        return plot_decay_curve(self, ax=ax, language=language, **kwargs)


def _evaluation_range(evaluation_range: object) -> tuple[float, float]:
    """The two levels of an evaluation range, checked to run downwards.

    :param evaluation_range: ``(upper, lower)`` levels in dB.
    :return: The two levels as floats.
    :raises TypeError: if it is not a pair of numbers.
    :raises ValueError: if the first level is above 0 dB, or the second is
        not a finite level below the first.
    """
    upper, lower = pair_of_floats(
        evaluation_range, "evaluation_range", "(upper, lower)"
    )
    if not (math.isfinite(lower) and lower < upper <= 0.0):
        msg = (
            "'evaluation_range' must run downwards from 0 dB or below, as "
            f"(-5.0, -25.0); got {(upper, lower)}."
        )
        raise ValueError(msg)
    return upper, lower


@dataclass(frozen=True)
class DecayTimeResult(OwnsArrays):
    """Per-band decay times over one evaluation range of the decay curve.

    All arrays have one entry per analysis band (``frequencies`` holds the
    exact band centre frequencies; it is ``None`` for a broadband analysis,
    in which case the arrays have length 1). ``times`` are the decay times in
    seconds, extrapolated to a 60 dB decay, of the least-squares line over
    ``evaluation_range``, the two levels in dB the fit starts and ends at, the
    higher one first as the standards print a range, ``(-5.0, -25.0)``; NaN
    where the range could not be evaluated.

    ``dynamic_range`` is the peak-to-noise-floor distance of the squared band
    impulse response in dB, ``decay_range`` how far the curve the range was
    read from starts over the background noise of the band, in dB, as
    :class:`RoomAcousticsResult` gives it for the two curves, NaN where the
    curve carries no tail, and ``decay_range_is_lower_bound`` whether the record
    ends before the band is seen to meet that noise, so that the range is at
    least the one given where the record ends within the decay, and an estimate
    of few values where it ends just past the point at which the band meets its
    noise (:class:`RoomAcousticsResult`).
    ``truncation_level`` is the level in dB re the start
    of the decay curve of the tail the integration was compensated with,
    ``bandwidth`` the bandwidth of each band in Hz (``inf`` for a broadband
    analysis) and ``nonlinearity`` the parameter 1000 (1 - r²) of
    ISO 3382-2:2008, Equation (B.3), in permille. ``truncation_level`` is
    ``-inf`` where nothing was added: the integration stopped at an
    integration limit, or the range starts at 0 dB and no decay line could
    be fitted, the early curve being then the whole of what was recorded.
    For a range that starts below 0 dB it is ``+inf`` where no decay line
    could be fitted. A response that ends in separate arrivals is integrated
    whole, as :class:`RoomAcousticsResult` says, and its level is the one
    under which its curve holds no more decay; for a range that starts at
    0 dB, the level of its last arrival alone, 0 dB for a single impulse.

    ``early_decay_span`` is the time, in seconds from the start of the direct
    sound, the early curve takes to fall to the lower level of a range that
    starts at 0 dB, which ``valid`` judges such a range on; it is ``None``
    for a range that starts below 0 dB.

    :ivar decay_filtering: The analysis the times come from:
        ``"time_reversed"``, one pass of the filter over the response reversed
        in time, or ``"forward"``, the traditional analysis.
    """

    #: The units the field names do not say, as the docstring gives them.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {
            "bandwidth": "Hz",
            "decay_range": "dB",
            "dynamic_range": "dB",
            "early_decay_span": "s",
            "evaluation_range": "dB",
            "nonlinearity": "‰",
        }
    )

    frequencies: NDArray[np.float64] | None
    times: NDArray[np.float64]
    _: KW_ONLY
    evaluation_range: tuple[float, float]
    dynamic_range: NDArray[np.float64]
    truncation_level: NDArray[np.float64]
    bandwidth: NDArray[np.float64]
    nonlinearity: NDArray[np.float64]
    decay_filtering: DecayFiltering = "time_reversed"
    early_decay_span: NDArray[np.float64] | None = None
    decay_range: NDArray[np.float64] | None = None
    decay_range_is_lower_bound: NDArray[np.bool_] | None = None

    def __post_init__(self) -> None:
        """Reject a result ``valid`` could not judge.

        ``valid`` reads the decay time, the ranges, the bandwidth and
        the span of the early decay of a band at one index, so an array that
        has slipped against the others would judge one band by another's
        numbers. It reads the range a band needs from
        ``evaluation_range``, which is held to what :func:`decay_time` takes
        and kept as a pair of floats.

        :raises ValueError: if any per-band array disagrees with the rest,
            ``evaluation_range`` does not run downwards from 0 dB or below,
            or ``decay_filtering`` is not one of the two analyses.
        :raises TypeError: if ``evaluation_range`` is not a pair of numbers,
            or ``decay_filtering`` is not a text.
        """
        object.__setattr__(
            self, "evaluation_range", _evaluation_range(self.evaluation_range)
        )
        require_choice(self.decay_filtering, "decay_filtering", DECAY_FILTERINGS)
        require_ranks(
            self,
            frequencies=1,
            times=1,
            dynamic_range=1,
            truncation_level=1,
            bandwidth=1,
            nonlinearity=1,
            early_decay_span=1,
            decay_range=1,
            decay_range_is_lower_bound=1,
        )
        require_same_length(
            self,
            "frequencies",
            "times",
            "dynamic_range",
            "truncation_level",
            "bandwidth",
            "nonlinearity",
            "early_decay_span",
            "decay_range",
            "decay_range_is_lower_bound",
        )

    @property
    def valid(self) -> NDArray[np.bool_]:
        """Per band, whether the decay time can be relied on.

        The value could be evaluated, the range suffices and the band
        can resolve the decay (ISO 3382-2:2008, 7.3). For a range that starts
        below 0 dB, ``bandwidth`` times the decay time exceeds 16 for the
        forward analysis. For the time-reversed one it exceeds 4 where that
        limit was stated and measured: a range that starts at -5 dB or below
        and spans 20 dB or more, as T20 and T30 do (7.3 NOTE), and, in a band
        no wider than a one-third octave, one that starts at -5 dB or below
        and spans 10 dB or more (ISO 10848-1:2017, 7.3.5). Any other range
        keeps 16 under the time-reversed analysis too: the curve of a band
        filtered in reverse is already 4.2 dB down at the direct sound when
        the product is 16, and further at a lower one, so a range that starts
        above -5 dB begins in the ringing of the filter. On a damped mode at
        the centre of an octave, -1 dB to -11 dB reads 46 % long at a product
        of 4.2 and -5 dB to -15 dB reads 9 % long, against the 4 % of T20 at
        a product of 4. A range that
        starts at 0 dB is read from the early curve and judged as the early
        decay time of :class:`RoomAcousticsResult` is: the product is taken
        with the decay time of a straight decay that falls to the lower level
        in ``early_decay_span``, which is the span times 60 dB over the depth
        of that level, and must exceed 16, so that ``(0.0, -10.0)`` carries
        the verdict of ``edt_valid`` but for its comparison with T20, which a
        result of one range cannot make. A result built without
        ``early_decay_span`` is judged there on the decay time itself.

        The decay range asked for is the larger of 35 dB and
        10 dB + L + max(0, 10 lg(P/(B T))) dB, with L the depth of the lower
        level of the range and B T the product of bandwidth and decay time:
        10 dB + L is the 35 dB of T20 and the 45 dB of T30 of
        ISO 3382-1:2009, 5.3.2, and 20 dB for the early decay time.
        P = 100 (30/D)^2.26 for a range of D dB: 100 for the 30 dB of T30,
        250 for the 20 dB of T20, 479 for 15 dB and 1197 for 10 dB, the first
        two measured (:attr:`RoomAcousticsResult.t20_valid`). A shallow range
        is so asked for more than 35 dB only at a product well under its P:
        ``(-5.0, -15.0)`` under 120 and ``(0.0, -10.0)`` under 38. A band whose ``decay_range``
        is NaN, or a result built without it, is judged on its dynamic range:
        46 dB for the range of T20, 54 dB for that of T30 and 35 dB for that
        of the early decay time, and for another range the depth of its lower
        level plus the 21 dB that T20 has, or plus the 25 dB of the early
        decay time when it starts at 0 dB.

        The ranges of T20 and T30 are also asked for a line that leaves no more
        than 300 permille of ``nonlinearity``, as ``t20_valid`` and
        ``t30_valid`` do; no other range is. Those two and ``edt_valid`` also
        hold the decay times of a band to each other, and a result of one range
        has nothing to compare it with: a time that is valid here may not be
        there.
        """
        upper, lower = self.evaluation_range
        early = upper >= 0.0
        judged = self.times
        limit: float | NDArray[np.float64] = MIN_BANDWIDTH_TIME_PRODUCT
        if not early:
            limit = _bandwidth_time_limit(
                self.decay_filtering,
                self.evaluation_range,
                self.bandwidth,
                self.frequencies,
            )
        elif self.early_decay_span is not None:
            judged = (-_DECAY_TIME_DB / lower) * self.early_decay_span
        enough = _range_suffices(
            self.evaluation_range,
            self.times,
            decay_range=self.decay_range,
            dynamic_range=self.dynamic_range,
            bandwidth=self.bandwidth,
        )
        straight = _straight_enough(
            self.times, self.evaluation_range, self.nonlinearity
        )
        resolved = _resolves(self.bandwidth, judged, limit)
        return np.asarray(
            np.isfinite(self.times) & enough & resolved & straight, dtype=np.bool_
        )


def _band_label(label: str | None) -> str:
    """How a warning names a band: by its nominal frequency, or as broadband."""
    return "broadband response" if label is None else f"{label} Hz band"


@dataclass
class _Causes:
    """Which bands of a record lost a decay time, and to which rule.

    :ivar applied: Bands the verdict of the record was read in, every band
        not integrated whole.
    :ivar stopped: Bands read to where the record stops above its background.
    :ivar steady: Bands whose own T20 or T30 range holds a steady sound
        that stops (:func:`phonometry.room._decay.holds_steady_sound`).
    :ivar withheld: Bands where the decay a record that stops lacks held
        back a decay time that its own tail would have left, or where a band
        with no decay line before the stop reads as a steady sound.
    :ivar again: Bands that sound again before they meet their background
        (:attr:`phonometry.room._decay.Integration.sounds_again`), each with
        the seconds from the direct sound at which it falls lowest before it
        does and the level there under its whole energy, in dB.
    :ivar later: Bands read as the record cut at its first later sound, or before
        they rise to the level they end at
        (:attr:`phonometry.room._decay.BandDecay.later`), each with what was left
        out of it.
    :ivar cut: Bands with a value withheld because the cuts of the window
        deliver most of what they hold (:class:`_ReadingCuts`), each with the
        names of the values that could be evaluated and where those cuts lie.
    :ivar untailed: Bands of the whole record whose C50, C80, D50 and Ts were
        read without the tail the early curve holds, as under 15 dB of decay
        (:data:`phonometry.room._decay._TAIL_READ_BELOW_DB`), and that kept one
        of them, each with what its other readings would move them by
        (:func:`_untailed_band`).
    :ivar lined: Bands truncated where a decay line of their own meets the level
        they end at, that level taken off.
    :ivar shortened: Bands read to an end short of the record
        (:attr:`phonometry.room._decay.BandDecay.ends`), as those of a response
        deconvolved from a recording that stopped soon.
    :ivar unmet: Bands whose decay line met a level read as their own decay and
        not taken off, each with what shows it
        (:attr:`phonometry.room._decay.Integration.unmet`).
    :ivar silence: Bands of a record that digital silence follows whose end it
        cannot tell.
    """

    applied: list[int] = field(default_factory=list)
    stopped: list[int] = field(default_factory=list)
    steady: list[int] = field(default_factory=list)
    withheld: list[int] = field(default_factory=list)
    again: list[tuple[int, float, float]] = field(default_factory=list)
    later: list[tuple[int, _decay.LaterSound]] = field(default_factory=list)
    cut: list[tuple[int, list[str], list[float]]] = field(default_factory=list)
    untailed: dict[int, UntailedBand] = field(default_factory=dict)
    lined: list[int] = field(default_factory=list)
    shortened: list[int] = field(default_factory=list)
    unmet: dict[int, _decay.OwnLevel] = field(default_factory=dict)
    silence: BandsBeforeSilence = field(default_factory=BandsBeforeSilence)

    def lowest_first(self) -> None:
        """Put the bands in order, whatever order they were read in.

        A warning names the first of them.
        """
        for bands in (
            self.applied,
            self.stopped,
            self.steady,
            self.withheld,
            self.lined,
            self.shortened,
        ):
            bands.sort()
        self.again.sort(key=itemgetter(0))
        self.later.sort(key=itemgetter(0))
        self.cut.sort(key=itemgetter(0))


#: What shows that the level the line of a band met is its own decay
#: (:attr:`_Causes.unmet`), as the advisory of its short decay says it.
_OWN_LEVEL_SHOWN: Mapping[_decay.OwnLevel, str] = MappingProxyType(
    {
        "falls": (
            "the band is shown to fall 3 dB or more after the point where its decay "
            "line met the level it ends at"
        ),
        "record": (
            "its broadband response still decays where the record ends, while the "
            "band falls 3 dB or more after the point where its decay line met the "
            "level it ends at, by the best estimate of that fall, and is not shown to "
            "keep that level"
        ),
        "arrivals": "it holds separate arrivals",
    }
)


@dataclass(frozen=True)
class _Record:
    """A response ready for its bands: the live samples, the onset, the bank.

    ``given`` is the record as it was given, cut at its live length and timed
    from its direct sound, and answers what is asked of it as a whole once for
    all its bands (:class:`phonometry.room._decay.GivenRecord`).
    ``size`` counts the samples given, the digital silence after the last
    non-zero one included. ``offset`` is the constant offset the record ends
    on, taken from every sample whose energy is
    measured (:func:`phonometry.room._decay.background_offset`); ``given``
    stays as it was. ``verdict`` is what its broadband response says of its
    decay (:func:`phonometry.room._decay.record_verdict`), read once for all
    its bands; ``causes`` gathers, band by band, what it took away.

    A response deconvolved from a recording
    (:class:`phonometry.room.ImpulseResponseResult` with its reference) is
    read as a whole up to ``covered``, the lag up to which the recording
    holds all of the reference, and each band up to its entry of ``stops``
    (:func:`phonometry.room._decay.recorded_stops`); ``judged`` says whether
    the verdict was read on that part
    (:class:`phonometry.room._decay.Reading`). ``covered`` and ``stops``
    are ``None`` for a response read whole, and ``after_reference`` counts
    the samples the recording runs after its reference ends.
    """

    given: _decay.GivenRecord
    size: int
    offset: float
    verdict: _decay.Verdict
    bank: BandBank | None
    time_reversed: bool
    onset_given: bool
    causes: _Causes = field(default_factory=_Causes)
    covered: int | None = None
    stops: tuple[int, ...] | None = None
    judged: bool = True
    after_reference: int = 0

    @property
    def x(self) -> NDArray[np.float64]:
        """The samples of the record."""
        return self.given.x

    @property
    def fs(self) -> float:
        """Sample rate in Hz."""
        return self.given.fs

    @property
    def onset(self) -> _decay.Onset:
        """Where the direct sound starts."""
        return self.given.onset

    @property
    def part(self) -> _decay.GivenRecord:
        """What is read as a whole: the record, or the part recorded whole."""
        return self.given if self.covered is None else self.given.cut_at(self.covered)

    def stop(self, index: int) -> int | None:
        """One past the last sample a band is read to; ``None`` for the whole record."""
        if self.stops is None or self.stops[index] >= self.x.size:
            return None
        return self.stops[index]

    def held(self, index: int) -> int:
        """Samples given of a band, up to where it is read to.

        Where digital silence follows the last sample that is not zero, that
        silence was recorded up to the stop of the band and no further, even
        if the band stops inside it and :meth:`stop` is ``None``.
        """
        return self.size if self.stops is None else min(self.size, self.stops[index])

    @property
    def n_bands(self) -> int:
        return 1 if self.bank is None else self.bank.n_bands

    @property
    def frequencies(self) -> NDArray[np.float64] | None:
        return None if self.bank is None else self.bank.frequencies

    def label(self, index: int) -> str:
        return _band_label(None if self.bank is None else self.bank.labels[index])

    @property
    def ends_over_its_background(self) -> bool:
        """Whether it does, read as a whole (:class:`phonometry.room._decay.GivenRecord`)."""
        return self.part.ends_over_its_background

    @property
    def followed_by_silence(self) -> bool:
        """Whether digital silence follows it, which says it was recorded whole."""
        return _decay.followed_by_silence(self.size, self.x.size)

    def cut_ends_over_its_background(self, later: _decay.LaterSound) -> bool:
        """The same of the record cut at a later sound a band of it is read without."""
        live = _decay.live_length(self.x[: later.cut])
        part = self.given.cut_at(live, of_one_band=later.cut_for_it_alone)
        return part.ends_over_its_background

    def of_each_band(
        self, read: Callable[[int], tuple[float, ...]]
    ) -> NDArray[np.float64]:
        """What is read of every band, a row for each, the lowest first.

        They are read from the highest down. A low band is the one that asks the others
        where their background falls
        (:class:`phonometry.room._decay._BandsTogether`), and those over it, which show
        it best, are then read already.

        :param read: What reads one band.
        """
        rows = [read(index) for index in reversed(range(self.n_bands))]
        self.causes.lowest_first()
        return np.array(rows[::-1])

    def analyse(
        self,
        index: int,
        *,
        early: bool = True,
        integration_limit: float | None = None,
    ) -> _decay.BandDecay:
        stop = self.stop(index)
        return _decay.analyse_band(
            self.given,
            self.bank,
            index,
            time_reversed=self.time_reversed,
            early=early,
            integration_limit=integration_limit,
            offset=self.offset,
            complete=stop is None and self.followed_by_silence,
            verdict=self.verdict,
            stop=stop,
        )

    def held_back(
        self,
        index: int,
        analysis: _decay.BandDecay,
        fits: Sequence[_decay.DecayFit],
        own: Sequence[_decay.DecayFit],
        *,
        steady: bool,
    ) -> list[_decay.DecayFit]:
        """The decay times of one band, with what the record's verdict took.

        A band whose own T20 or T30 range holds a steady sound that stops
        reads none. Where the record stops above its background, a band read to
        that stop notes whether the decay the record lacks held back a decay time
        that its own tail alone would have left; one that sounds again before the
        stop, and keeps clear of a level no lower for it, is named for that instead.
        A band of such a record that shows no decay line before the stop is
        integrated to the stop with nothing added, and its curve falls to nothing
        there as the curve of a steady sound does, whatever the band holds: where it
        reads as one, the stop is named as the cause, not a steady sound.

        :param index: Which band.
        :param analysis: Its analysis.
        :param fits: Its decay times, read clear of every floor.
        :param own: The same, read clear of the band's own tail alone.
        :param steady: Whether the band's own range holds a steady sound.
        :return: ``fits``, every value NaN for a steady band.
        """
        whole = analysis.integration.whole
        if not whole:
            self.causes.applied.append(index)
        again = analysis.integration.sounds_again
        level = analysis.integration.sounds_again_level
        if not math.isnan(again):
            self.causes.again.append((index, again, level))
        if analysis.later is not None:
            self.causes.later.append((index, analysis.later))
        stopped = analysis.kind == "stopped" and not whole
        if stopped:
            self.causes.stopped.append(index)
        if steady:
            if stopped and math.isnan(analysis.integration.decay_constant):
                self.causes.withheld.append(index)
            else:
                self.causes.steady.append(index)
            return [_NO_FIT] * len(fits)
        lacks = stopped and self.verdict.level > level
        if lacks and any(
            math.isnan(fit.decay_time) and not math.isnan(free.decay_time)
            for fit, free in zip(fits, own, strict=True)
        ):
            self.causes.withheld.append(index)
        return list(fits)

    def note_reading(
        self,
        index: int,
        analysis: _decay.BandDecay,
        values: tuple[float, float, float, float],
        *,
        untailed: bool,
    ) -> None:
        """Note what the C, D and Ts of one band rest on, for the warnings.

        A band none of them is read in has nothing to say, and one read as the
        record cut before a later sound has its own warning
        (:meth:`_warn_later_sound`).

        :param index: Which band.
        :param analysis: Its analysis.
        :param values: Its C50, C80, D50 and Ts, those withheld NaN.
        :param untailed: Whether they were read without its tail.
        """
        if analysis.later is not None or not any(map(math.isfinite, values)):
            return
        self.note_silence(index, analysis)
        integration = analysis.integration
        if (
            integration.seen
            and math.isfinite(integration.decay_constant)
            and not analysis.recorded
        ):
            self.causes.lined.append(index)
        if integration.unmet:
            self.causes.unmet[index] = integration.unmet
        if analysis.ends is not None:
            self.causes.shortened.append(index)
        if untailed:
            _, c80, _, ts = values
            self.causes.untailed[index] = _untailed_band(self, index, analysis, c80, ts)

    def note_silence(self, index: int, analysis: _decay.BandDecay) -> None:
        """Note what the end of a band before digital silence does not tell.

        :param index: Which band.
        :param analysis: Its analysis.
        """
        silence = analysis.silence
        if silence is not None and silence.past is not None and not silence.past.moves:
            silence = silence._replace(past=None)
        self.causes.silence.note(index, self.label(index), silence)

    def warn_before_silence(self, ends: SilenceTexts) -> None:
        """What the record cannot tell of the end of a band before digital silence.

        :param ends: What was read of the band, as the warnings end.
        """
        for text in self.causes.silence.texts(ends):
            warn_caller(text, RoomAcousticsWarning)

    def cut_away(
        self, index: int, cuts: _ReadingCuts, values: Mapping[CutReading, float]
    ) -> set[CutReading]:
        """The values of one band that are more of the cuts of the window than of it.

        Those that could be evaluated are noted for the warning
        (:meth:`warn_window_cuts`).

        :param index: Which band.
        :param cuts: The cuts its values rest on.
        :param values: Its values, by name.
        :return: The names of the values to withhold, those already NaN included.
        """
        taken = [name for name in values if is_of_its_cuts(cuts.of(name))]
        lost = [name for name in taken if math.isfinite(values[name])]
        if lost:
            leading = leading_cuts(cuts.of(name) for name in lost)
            self.causes.cut.append((index, [*lost], leading))
        return set(taken)

    def warn_window_cuts(self, rest: str = "") -> None:
        """The lowest band with a value withheld for the cuts of the window.

        :param rest: What the warning adds of the other values, a space first
            (:func:`_decay_times_beside`).
        """
        if not self.causes.cut:
            return
        (index, lost, cuts), *others = self.causes.cut
        warn_caller(
            withheld_text(self.label(index), lost, cuts, len(others)) + rest,
            RoomAcousticsWarning,
        )

    def warn_cut_curve(self, index: int, early: _decay.EarlyCurve) -> None:
        """An early decay curve no early decay time is read from.

        :param index: Which band.
        :param early: Its early curve.
        """
        fit = _decay.fit_early_decay(
            _decay.early_times(early, self.fs),
            _decay.decay_levels(early.energy),
            early.read_floor,
            lower=_EDT_RANGE[1],
        )
        cuts = _ReadingCuts.of_band(self, early, fit.stop_time).of("EDT")
        if not is_of_its_cuts(cuts):
            return
        warn_caller(
            f"The early decay curve of the {self.label(index)} is more of the "
            f"window than of the response: {delivery_text(leading_cuts([cuts]))}. "
            "The curve is given as it is, and no early decay time is read from it.",
            RoomAcousticsWarning,
        )

    def warn_curve_end(
        self, index: int, analysis: _decay.BandDecay, quantity: DecayCurveQuantity
    ) -> None:
        """What a decay curve is read to, where that is no background of the band.

        A band read as the record cut before a sound it holds is told of what was
        left out (:meth:`_warn_later_sound`). One with no decay line, in a record
        that ends over the background it holds before its direct sound, holds the
        level the record ends at. Where digital silence follows that record this is
        said of the broadband response alone, which is not asked whether it rises
        to that level, and what the end of a filtered band does not tell is said
        instead (:meth:`warn_before_silence`).

        :param index: Which band.
        :param analysis: Its analysis.
        :param quantity: Which curve was asked for.
        """
        if analysis.later is not None:
            self.causes.later.append((index, analysis.later))
            self._warn_later_sound({})
            return
        self.note_silence(index, analysis)
        self.warn_before_silence(_of_the_curve(early=quantity == "early_decay"))
        integration = analysis.integration
        if (
            not np.isposinf(integration.truncation_level)
            or integration.whole
            or integration.seen
            or analysis.buried
            or (self.followed_by_silence and self.bank is not None)
            or not self.ends_over_its_background
        ):
            return
        level = "" if quantity == "early_decay" else " (truncation_level is +inf)"
        warn_caller(
            f"No decay could be told in the {self.label(index)}, and the record ends "
            "over the background it holds before its direct sound, so it does not "
            "show the final background level of the band (ISO 3382-1:2009, 4.2.2.3). "
            "The curve is integrated from the last sample of the record with nothing "
            f"truncated, taken off or compensated{level}: it holds the level the "
            "record ends at, which is the response still decaying, a later sound or a "
            "louder background, and the record cannot tell which.",
            RoomAcousticsWarning,
        )

    def warn_onset(self) -> None:
        """W1: the automatic onset is not to be trusted against this background."""
        snr = self.onset.snr
        if (
            self.onset_given
            or math.isnan(snr)
            or settled(snr) >= _decay.ONSET_MIN_SNR_DB
        ):
            return
        warn_caller(
            "The start of the direct sound could not be told from the "
            f"background: the peak is {snr:.0f} dB above the noise before it, "
            "and this library finds the start by the rule of "
            "ISO 3382-1:2009, A.3.4 only when the peak is "
            f"{_decay.ONSET_MIN_SNR_DB:.0f} dB above that noise; pass "
            "onset_time_s.",
            RoomAcousticsWarning,
        )

    def _energy(self, index: int) -> float:
        """What a band holds from the direct sound on, as :meth:`analyse` reads it."""
        energies = self.analyse(index).energies
        return math.nan if energies is None else float(energies.energy[0])

    def warn_offset(self, bands: Sequence[int]) -> None:
        """An offset taken off a record with nothing before its direct sound.

        Only where it would move what a band holds by more than 0.5 dB
        (:func:`phonometry.room._offset.moved_by_an_offset`). An offset read against
        the background before the direct sound is taken off with nothing said.

        :param bands: The bands read, the lowest first.
        """
        if self.given.holds_background_before or abs(self.offset) <= 0.0:
            return
        left_in = replace(self, offset=0.0)
        moved = moved_by_an_offset(bands, self._energy, left_in._energy)
        if moved is not None:
            band = self.label(moved.band)
            text = offset_text("The record", self.x, self.offset, band, moved.shift)
            warn_caller(text, RoomAcousticsWarning)

    def warn_unresolved(
        self,
        symbol: str,
        times: NDArray[np.float64],
        bandwidth: NDArray[np.float64],
        evaluation_range: tuple[float, float],
    ) -> bool:
        """W2: the lowest band whose decay time its filter cannot resolve.

        The message says which limit the band missed. A range the product of
        the time-reversal technique was not stated for keeps the 16 of the
        forward analysis under either technique, and the text says so, so
        that the 16 is not laid to the time-reversal technique nor a change
        of technique advised that would change nothing.
        """
        decay_filtering: DecayFiltering = (
            "time_reversed" if self.time_reversed else "forward"
        )
        limits = np.broadcast_to(
            _bandwidth_time_limit(
                decay_filtering, evaluation_range, bandwidth, self.frequencies
            ),
            times.shape,
        )
        failing = np.flatnonzero(
            np.isfinite(times) & ~_resolves(bandwidth, times, limits)
        )
        if not failing.size:
            return False
        index = int(failing[0])
        product = bandwidth[index] * times[index]
        reversible = bool(
            np.broadcast_to(
                _takes_reversed_limit(evaluation_range, bandwidth, self.frequencies),
                times.shape,
            )[index]
        )
        message = (
            f"{symbol} in the {self.label(index)} is {times[index]:.2f} s, so "
            f"B T = {product:.1f}: not above the {limits[index]:g} that "
        )
        if self.time_reversed and not reversible:
            upper, lower = evaluation_range
            message += (
                f"the range {upper:g} dB to {lower:g} dB keeps in this band. "
                "The B T > 4 of time-reversed analysis is stated for T20 and "
                "T30 (ISO 3382-2:2008, 7.3 NOTE) and, in one-third-octave "
                "bands, for a structural reverberation time "
                "(ISO 10848-1:2017, 7.3.5); any other range keeps the limit "
                "of forward analysis."
            )
        else:
            technique = "time-reversed" if self.time_reversed else "forward"
            message += f"ISO 3382-2:2008, 7.3 asks of {technique} analysis."
            resolvable = settled(product) > TIME_REVERSED_BANDWIDTH_TIME_PRODUCT
            if not self.time_reversed and reversible and resolvable:
                message += " decay_filtering='time_reversed' is reliable from B T > 4."
        warn_caller(message, RoomAcousticsWarning)
        return True

    def warn_short_decays(
        self,
        thin: Sequence[int],
        level: NDArray[np.float64],
        recorded: NDArray[np.float64],
        unfitted: NDArray[np.float64],
    ) -> None:
        """The bands that decay less than 30 dB, by what their C, D and Ts rest on.

        The lowest band read with a tail, or with none because its samples or
        its line end first, has one warning. The bands read without the tail
        their line gives have their own, whether or not a lower band is short:
        one for those whose line met the noise and one for those read to the end
        with nothing taken off (:func:`phonometry.room._untailed.untailed_text`).
        In a record that ends over the background it holds before its direct
        sound (:attr:`ends_over_its_background`), the warning that names the
        lowest of all these bands says as well what the level their decays meet
        was taken for (:meth:`_said_of_the_level`), unless that band ends at the
        digital silence after the record or where the recording stops holding it.

        :param thin: Those bands, but for the ones left with no C, D or Ts and
            the ones read as the record cut before a later sound.
        :param level: The level of the tail of each early curve, in dB.
        :param recorded: Positive where the energies of a band are those of the
            samples of a record that digital silence follows.
        :param unfitted: Positive where a band has no line to continue it past
            the stop its reference sets.
        """
        untailed = self.causes.untailed
        said: dict[int, str] = {}
        for index in [band for band in thin if band not in untailed][:1]:
            cause = (
                "its noise floor or the end of the record, so C, D and "
                "Ts rest on an extrapolated tail"
            )
            if recorded[index] > 0.0:
                cause = (
                    "the digital silence after the record, so C, D and Ts are "
                    "those of the samples it holds"
                )
            elif unfitted[index] > 0.0:
                cause = (
                    "the end of what the recording holds of it, with no decay "
                    "line to continue past there, so C, D and Ts leave out all "
                    "it holds after that point"
                )
            said[index] = (
                f"The {self.label(index)} decays {-level[index]:.0f} dB "
                f"before {cause}; ISO 3382-1:2009, A.2.1 asks "
                "the integrals of sound strength to reach 30 dB of decay and "
                "this library holds C, D and Ts to the same."
            )
        for met in (True, False):
            bands = sorted(index for index, band in untailed.items() if band.met is met)
            if bands:
                said[bands[0]] = untailed_text([untailed[index] for index in bands])
        if not said:
            return
        lowest = min(said)
        if self.ends_over_its_background and not (
            recorded[lowest] > 0.0 or unfitted[lowest] > 0.0
        ):
            said[lowest] += self._said_of_the_level(lowest)
        for text in said.values():
            warn_caller(text, RoomAcousticsWarning)

    def _said_of_the_level(self, index: int) -> str:
        """What the level the decays meet was taken for, where the record ends over its background.

        Its own decay, where the band is read so (:attr:`_Causes.unmet`), and
        nothing was then taken off. A noise not shown to be one, where a level was
        taken off it or, where its line met none, off another band of the record,
        whose lowest is named; where it was taken off none there is nothing to say.

        :param index: The lowest band under 30 dB of decay.
        :return: The sentence, a space first; empty for none.
        """
        shown = _OWN_LEVEL_SHOWN.get(self.causes.unmet.get(index, ""))
        if shown is not None:
            return (
                " The record ends over the background it holds before its direct "
                f"sound, and {shown}: that level was read as the decay of the band "
                "and not as its background noise (ISO 3382-1:2009, 5.3.3), so "
                "nothing was taken off."
            )
        if not self.causes.lined:
            return ""
        decay = "this decay"
        if index not in self.causes.lined:
            decay = f"the decay of the {self.label(min(self.causes.lined))}"
        return (
            " The record ends over the background it holds before its direct "
            f"sound, so the level {decay} meets is not shown to be "
            "background noise (ISO 3382-1:2009, 4.2.2.3): where it is the "
            "response still decaying, or a later sound, the bands that meet "
            "it were read as if it were their noise, and C, D and Ts of every "
            "band the record cuts short can be decibels off."
        )

    def warn_no_decay(
        self,
        truncation_level: NDArray[np.float64],
        dynamic_range: NDArray[np.float64],
        noise_used: NDArray[np.float64],
        floor_noise: NDArray[np.float64],
        *,
        buried: NDArray[np.float64],
        bound: NDArray[np.float64],
    ) -> None:
        """The lowest bands of a noisy record that show no decay to fit.

        Where no decay line is fitted nothing is truncated, subtracted or
        compensated, which is right for a response that is all there (a
        direct sound and a few reflections) and wrong for a band that does
        not rise far enough over a background that runs through the record:
        its integrals then hold the noise of all of it. A band the record
        shows to lie in its noise (``buried``,
        :func:`phonometry.room._decay._lies_in_its_noise`) has its energies
        read up to where it meets that noise, less its power, and the
        message names the lowest one. The lowest band with no line that is not
        shown to is named apart, whichever of the two lies lower: what was done
        to one is not what was done to the other. Of that band the record says
        which of the two it is by where it ends: at the level of the noise before its direct sound, or
        above it. A record whose broadband response holds no decay to read
        has its noise taken from every sample of the band instead
        (``noise_used``), and the message says so. A band of such a record
        that ends in a sound of its own, more than
        :data:`~phonometry.room._decay._BACKGROUND_OVER_TAIL_DB` over what it
        holds before the direct sound, has nothing taken off
        (``floor_noise``, the noise power its later floor still takes off the
        later sounds, is positive there), and the message says that instead.
        A record that holds nothing before its direct sound cannot say, nor can
        one that ends over the background it holds there: the lowest band where
        the level it ends at, were it background noise, would move C80 by more
        than its just noticeable difference (``bound``, in dB; ``inf`` where
        nothing of the band would stand over it) is named, and nothing more is
        done (:meth:`_warn_unknown_background`).
        """
        lineless = np.isposinf(truncation_level) & np.isfinite(dynamic_range)
        if not np.any(lineless):
            return
        lying = np.flatnonzero(lineless & (buried > 0.0))
        if lying.size:
            index = int(lying[0])
            warn_caller(
                "No decay could be told from the background noise in the "
                f"{self.label(index)}, whose maximum stands "
                f"{dynamic_range[index]:.0f} dB above the level the "
                "record ends at, a level its second half keeps within 1 dB. C, "
                "D and Ts are read up to where the band meets that noise, less "
                "its power and with nothing added: they rest on the estimate of "
                "that noise, C and D can be a decibel or more off, and Ts reads "
                "low.",
                RoomAcousticsWarning,
            )
        lineless &= ~(buried > 0.0)
        if not np.any(lineless):
            return
        index = int(np.flatnonzero(lineless)[0])
        label, above = self.label(index), f"{dynamic_range[index]:.0f}"
        if not self.part.ends_in_its_background:
            self._warn_unknown_background(lineless, dynamic_range, bound)
            return
        if floor_noise[index] > 0.0:
            warn_caller(
                f"No decay could be told in the {label}, whose maximum stands "
                f"{above} dB above the level the record ends at. That level "
                "is no background noise: the band ends in a sound of its own, "
                f"more than {_decay._BACKGROUND_OVER_TAIL_DB:.0f} dB over what "
                "it holds before the direct sound. Nothing was taken from it "
                "and nothing was added, so EDT, C, D and Ts hold every sample "
                "of the record, that sound included.",
                RoomAcousticsWarning,
            )
            return
        held = (
            "Its noise power was taken from every sample there and nothing was "
            "added, so C, D and Ts are the record's own integrals less that "
            "noise."
            if noise_used[index] > 0.0
            else "Nothing was truncated or compensated there, so EDT, C, D and "
            "Ts hold the noise of the whole record."
        )
        warn_caller(
            f"No decay could be told from the background noise in the "
            f"{label}, whose maximum stands {above} dB above the level the "
            f"record ends at. {held}",
            RoomAcousticsWarning,
        )

    def _warn_unknown_background(
        self,
        lineless: NDArray[np.bool_],
        dynamic_range: NDArray[np.float64],
        bound: NDArray[np.float64],
    ) -> None:
        """A band with no decay line in a record that does not end in its background.

        Named only where the level the band ends at, were it background
        noise, would move C80 by more than the just noticeable difference of
        ISO 3382-1:2009, Table A.1 (``bound``). A record that holds nothing
        before its direct sound cannot tell whether that level is background
        noise. One that holds a background there and ends over it does not show
        the final background level (4.2.2.3), and the level is the response
        still decaying, a later sound or a louder background: nothing was taken
        off the band and nothing was added, so its readings lack what is left
        of the decay or hold that level. Digital silence after that record says no
        more of its broadband response, and the warning is given of it as well. A
        band read to an end short of the
        record (:attr:`_Causes.shortened`) is said to hold its samples up to
        there, and not every sample of the record.
        """
        jnd = cast("float", _auditorium.TABLE_A1["C80"].just_noticeable_difference)
        flagged = np.flatnonzero(lineless & (settled(np.abs(bound)) > jnd))
        if not flagged.size:
            return
        index = int(flagged[0])
        off = (
            "nothing of the band stands over it"
            if np.isinf(bound[index])
            else f"C80 there is {abs(bound[index]):.0f} dB off"
        )
        level, ends, there, held = (
            (
                "it holds at the point it is read to",
                "stands there",
                " up to there",
                "up to that point",
            )
            if index in self.causes.shortened
            else ("the record ends at", "ends", "", "of the record")
        )
        if self.ends_over_its_background:
            warn_caller(
                f"No decay could be told in the {self.label(index)}, whose maximum "
                f"stands {dynamic_range[index]:.0f} dB above the level {level}, "
                f"and the record {ends} over the background it holds before "
                "its direct sound, so it does not show the final background level "
                "of the band (ISO 3382-1:2009, 4.2.2.3): that level is the "
                "response still decaying, a later sound or a louder background, "
                "and the record cannot tell which. Nothing was truncated, taken "
                f"off or compensated{there}, so EDT, C, D and Ts hold every sample "
                f"{held} and nothing after it: they lack the rest of the decay if "
                "the response still decays, and if it does not they hold that "
                f"level, where {off.replace('there ', '')}.",
                RoomAcousticsWarning,
            )
            return
        warn_caller(
            f"No decay could be told in the {self.label(index)}, whose maximum "
            f"stands {dynamic_range[index]:.0f} dB above the level {level}, "
            "and the record holds nothing before its direct sound to "
            f"tell whether that level is background noise. If it is, {off}; "
            f"nothing was truncated or compensated{there}.",
            RoomAcousticsWarning,
        )

    def warn_steepening(self, result: RoomAcousticsResult) -> None:
        """The lowest band whose T20 or T30 lost its flag to the other.

        One message for all of them. A band where neither would have been flagged
        valid by itself has nothing taken from it, and is not named.

        :param result: The parameters of the record.
        """
        lost = result._steepened() & (result._stands("t20") | result._stands("t30"))
        bands = np.flatnonzero(lost)
        if not bands.size:
            return
        index = int(bands[0])
        others = bands.size - 1
        excess = "by more than the scatter of the two (ISO 3382-1:2009, 7.1)"
        more = rest = ""
        if others:
            more = f" The same holds in {others} more band{'s' if others > 1 else ''}."
        if self.bank is None:
            excess = "so that T20 is over 1.25 times T30"
            rest = (
                " If the response was filtered to one band before, give that band as "
                "limits: the scatter of its times is counted then."
            )
        elif bands.size < result.t20.size:
            rest = (
                " A band that keeps its flags can hold the same, where its two times "
                "differ less or scatter more."
            )
        warn_caller(
            f"T20 in the {self.label(index)} is {result.t20[index]:.3g} s and T30 "
            f"{result.t30[index]:.3g} s: the decay curve falls faster further down, "
            f"{excess}, and a sum of decays that start together does not. Both values "
            f"are kept and neither is flagged valid.{more} The range of T20 holds "
            "something that is not one decay: the gap after a direct sound or a click "
            "far stronger than what follows it, a sound held or repeated that then "
            "stops, or a simulation that runs out of reflections. If what follows a "
            "click is the response to be read, cut the record at its arrival and "
            f"read it again.{rest}",
            RoomAcousticsWarning,
        )

    def warn_centre_time(self, ts: NDArray[np.float64]) -> None:
        """The lowest band whose Ts lies before its integral opens.

        The integral of Ts opens :data:`~phonometry.room._decay.ONSET_GUARD_S`
        before the direct sound, so a Ts under that is earlier than any arrival
        counted in it. The band filter, its modulus and no phase, spreads each
        arrival to both sides of its instant, and what is left where arrivals
        cancel in part, or where noise is taken off, can have its centre there. The
        value is kept: the noise that takes one band early takes another late, and
        a mean without the early ones is long.

        :param ts: Ts of each band, in seconds.
        """
        early = np.flatnonzero(settled(ts) < -_decay.ONSET_GUARD_S)
        if not early.size:
            return
        index, others = int(early[0]), early.size - 1
        more = ""
        if others:
            more = f" So does that of {others} more band{'s' if others > 1 else ''}."
        warn_caller(
            f"Ts in the {self.label(index)} is {1000.0 * ts[index]:.1f} ms: it lies "
            f"before its integral opens, {1000.0 * _decay.ONSET_GUARD_S:.0f} ms ahead "
            f"of the direct sound (ISO 3382-1:2009, A.2.3).{more} That is earlier than "
            "any arrival counted in it: the band filter spreads each arrival to both "
            "sides of its instant, and arrivals that cancel one another in part, or "
            "noise taken off that was about all the band held, can leave the centre "
            "there. The value is kept, because a mean of bands or positions that "
            "leaves such values out comes out too long; do not read it by itself as "
            "the centre time of the room.",
            RoomAcousticsWarning,
        )

    def warn_recorded(self, read: NDArray[np.bool_], what: str) -> None:
        """Why a response deconvolved from a recording read no decay time.

        The broadband response is read only as far as the recording holds all
        of its reference (ISO 18233:2006, B.2): where that leaves its decay
        time unread, the part it reads not ending in its background, the
        message says how long the recording runs after the reference. A part
        that ends in its background holds the whole decay, and a decay time
        it leaves unread is held back by what the record itself says
        (:meth:`warn_no_decay`), which recording longer would not change.
        Where the bands read none and the record could not be
        judged as a whole (:class:`phonometry.room._decay.Reading`), the
        message names that cause, which a recording that holds noise alone
        has too.

        :param read: Per band, whether a decay time was read: for the
            broadband response, every one that was asked for.
        :param what: What no band read, as the message names it.
        """
        if self.covered is None or np.any(read):
            return
        after = f"{self.after_reference / self.fs:.3f}"
        if self.bank is None:
            if self.covered >= self.x.size or self.judged:
                return
            warn_caller(
                f"The recording runs {after} s after its reference ends, and "
                "the broadband response is read only that far: past it the "
                "deconvolution holds the response to a part of the reference "
                "only. The recording has to run past the sweep until the "
                "reverberation has decayed under the noise floor, and the gap "
                "after a sweep holds the reverberation at the highest "
                "frequencies, played last (ISO 18233:2006, B.2), so a decay "
                "range it does not hold is not read. Octave and "
                "one-third-octave bands are read further, each as far as the "
                "recording holds what the reference played in it; record "
                "longer after the reference for a broadband decay time.",
                RoomAcousticsWarning,
            )
            return
        if self.judged:
            return
        warn_caller(
            f"No band reads a {what}, and the record is not judged as a whole: "
            f"the recording runs {after} s after its reference ends, too short "
            "for its broadband response to meet its background there "
            "(ISO 18233:2006, B.2), and each band is read only as far as the "
            "recording holds what the reference played in it. A recording "
            "that holds noise alone reads so too; if it holds a response, "
            "record longer after the reference.",
            RoomAcousticsWarning,
        )

    def warn_edited_end(self, *, read: bool) -> None:
        """The record ends under the background its decay met (4.2.2.3).

        Its end was left out of every band read with the record's verdict
        (:attr:`phonometry.room._decay.Verdict.faded`), whatever was read of
        them: a decay curve, a decay time or a parameter.

        :param read: Whether a band was read with the record's verdict.
        """
        faded = self.verdict.faded
        if not read or math.isnan(faded):
            return
        warn_caller(
            "The record ends under the background its decay met: its "
            "broadband response holds a level and then falls 10 dB or more "
            "under it, as a record faded out or gated at its end does, so "
            "its last tenth is not the final background level following "
            "the decay (ISO 3382-1:2009, 4.2.2.3). Every band is read as "
            f"the record that ends {faded:.3f} s after its direct "
            "sound, before that fall, and a band whose own level falls "
            "that way earlier ends there.",
            RoomAcousticsWarning,
        )

    def warn_no_decay_held(
        self,
        thin: Sequence[int] = (),
        cautions: Mapping[int, _CutCaution] | None = None,
        lined: Sequence[int] | None = None,
    ) -> None:
        """Why decay times were not read: the record's verdict, or a band's own.

        One warning per cause, each naming what was left out. A record that
        stops above its background warns only where the decay it lacks held
        back a decay time, or where a band it was read in rests on an
        extrapolated tail (``thin``): elsewhere it reads as the same record
        ending at the stop would, and needs no word. A record that ends under
        the background its decay met, faded out or gated, always warns: its
        end was left out of every band (:meth:`warn_edited_end`).

        :param thin: Bands whose C, D and Ts rest on an extrapolated tail.
        :param cautions: For each band read as the record cut before a later
            sound, what its C, D and Ts rest on there; ``None`` where they
            were not read.
        :param lined: Bands with a C, D or Ts read up to where a decay line of
            their own meets the level they end at, less that level: in a record
            of separate arrivals their C, D and Ts are not those of the record.
            ``None`` where C, D and Ts were not read, and nothing is said of
            them there.
        """
        verdict = self.verdict
        kind = verdict.kind if self.causes.applied else "decay"
        self.warn_edited_end(read=bool(self.causes.applied))
        if kind == "steady":
            warn_caller(
                "The response holds no decay: from the start of its direct "
                "sound its broadband curve keeps its level and then falls, as "
                "the curve of a steady sound that stops does, and a straight "
                "line describes it less well than that curve "
                "(ISO 3382-1:2009, 3.1 and Clause 6). No decay time is read in "
                "any band, T20 and T30 included: they start 5 dB down, inside "
                "the fall of that sound. C, D and Ts are the record's own "
                "integrals. If the start was found on an artefact before the "
                "direct sound, pass onset_time_s.",
                RoomAcousticsWarning,
            )
        elif kind == "arrivals":
            warn_caller(
                "The response holds separate arrivals and no decay: its "
                "broadband response stands 25 dB or more over its background, "
                "and either no part of it falls for longer than the 10 ms "
                "window it is smoothed over and it is not one sound that keeps "
                "its rate as it falls, as a decay does however short, or the "
                "part that holds the most energy shows no fall a decay line "
                "can be fitted to (ISO 3382-1:2009, 3.1 and 5.3.3). No decay "
                "time is read in any band, and no tail is added"
                f"{self._arrivals_energies(lined)}.",
                RoomAcousticsWarning,
            )
        elif kind == "resounds":
            warn_caller(
                f"The response sounds again {verdict.time:.3f} s after its "
                "direct sound: after its decay has met its background or "
                "digital silence (ISO 3382-1:2009, 5.3.3), or more than its "
                "own reverberation time after the sound before it. The record "
                "cannot tell whether that sound belongs to the response. No "
                "decay time is read within 10 dB of the energy it holds; C, D "
                "and Ts are the record's own integrals, with it, except in a "
                "band that meets its background before that sound, which is "
                "read up to its t1 as 5.3.3 reads a decay and leaves the "
                "later sound out, and in a band shown to hold that sound, "
                "which is read as the record cut before it reads it. If that "
                "sound is not part of the response, "
                "as a distortion image of a swept sine or a second shot is "
                "not, the record can be cut before it and read again. The cut "
                "record need not read the decay times withheld here, can lose "
                "some that are read here, as in a band that still decays at "
                "the cut, and can sound again itself.",
                RoomAcousticsWarning,
            )
        elif kind == "stopped" and (
            self.causes.withheld or set(thin) & set(self.causes.stopped)
        ):
            warn_caller(
                f"The sound of the response stops {verdict.time:.3f} s after "
                "its direct sound, while its decay line still stands 10 dB or "
                "more over its background: the record is gated or interrupted "
                "there (ISO 3382-1:2009, 4.2.2.3), and is read as one that "
                "ends there, its tail continued along the line of each band "
                "(5.3.3), except in a band whose decay meets a background of its "
                "own, which is read up to where that background falls. No decay "
                "time is read within 10 dB of the decay the response lacks after "
                "that point, except in such a band.",
                RoomAcousticsWarning,
            )
        if self.causes.steady and kind != "steady":
            warn_caller(
                f"The {self.label(self.causes.steady[0])} holds a steady sound "
                "that stops: over the range of T20 or T30 its decay curve is "
                "better described by a sound that keeps its level than by a "
                "straight line (ISO 3382-1:2009, Clause 6). No decay time is "
                "read there.",
                RoomAcousticsWarning,
            )
        self._warn_later_sound(cautions or {})
        for index, again, level in self.causes.again:
            warn_caller(
                f"The {self.label(index)} sounds again before its decay meets "
                f"its background: it falls lowest {again:.3f} s after the "
                "direct sound, then rises 10 dB or more over that level and "
                "over its decay line, and what it holds from that point on "
                f"lies {-level:.1f} dB under its whole energy. The band has no "
                "point where its decay meets the background "
                "(ISO 3382-1:2009, 5.3.3), and the record cannot tell whether "
                "that sound belongs to the response: no decay time is read "
                "within 10 dB of that level, the margin 5.3.2 keeps from the "
                "background.",
                RoomAcousticsWarning,
            )

    def _arrivals_energies(self, lined: Sequence[int] | None) -> str:
        """What the warning of separate arrivals says of C, D and Ts.

        :param lined: The bands on a line of their own, the lowest first;
            ``None`` where C, D and Ts were not read.
        :return: The clause, a semicolon first; empty where they were not read.
        """
        if lined is None:
            return ""
        own = "; C, D and Ts are the record's own integrals"
        if not lined:
            return own
        if self.bank is None:
            return (
                f"{own}, except that the broadband response shows a line of its own and "
                "is read up to where that line meets the level it ends at, less "
                "that level"
            )
        return (
            f"{own}, except in a band that shows a line of its own, the "
            f"{self.label(lined[0])} the lowest, which is read up to where that "
            "line meets the level the band ends at, less that level"
        )

    def _warn_later_sound(self, cautions: Mapping[int, _CutCaution]) -> None:
        """The lowest band read as the record cut before a later sound, by reading.

        What shows that a band holds that sound is not the same in every band
        (:attr:`phonometry.room._decay.LaterSound.witness`), nor is what the cut
        record gives it, so each gets its own warning.

        :param cautions: What C, D and Ts of each such band rest on, where they
            were read (:func:`_cut_caution`); empty where they were not.
        """
        lowest: dict[tuple[str, bool, str], tuple[int, _decay.LaterSound]] = {}
        for index, sound in self.causes.later:
            basis = cautions.get(index, _CutCaution()).basis
            lowest.setdefault((sound.witness, sound.met, basis), (index, sound))
        for index, sound in lowest.values():
            side = "over" if sound.level > 0.0 else "under"
            caution = cautions.get(index, _CutCaution()).text
            warn_caller(
                f"The {self.label(index)} {_later_sound_shown(sound)}, and what it "
                f"holds after the cut, {abs(sound.level):.1f} dB {side} the "
                "energy it is read with, is left out of C, D, Ts and its decay "
                "curve: the record cannot tell whether that sound belongs to the "
                "response. No decay time is read within 10 dB of that level."
                f"{caution}",
                RoomAcousticsWarning,
            )


def _of_the_curve(*, early: bool) -> SilenceTexts:
    """How the warnings of a band before digital silence end, for a decay curve.

    :param early: Whether it is the early decay curve, which holds the samples of
        such a band, and not the backward integral of ISO 3382-1:2009, 5.3.3.
    """
    if not early:
        return OF_THE_BACKWARD_INTEGRAL
    return of_its_samples("its decay curve holds", "the decay curve holds")


def _later_sound_shown(sound: _decay.LaterSound) -> str:
    """What shows a later sound in a band, and how the band is read for it.

    ISO 3382-1:2009, 5.3.3 is cited for a band whose decay meets its background
    on the record cut before that sound; one that ends in the later sound and
    shows no such point there is said to show none. A band that rises to the level
    it ends at has no later sound of its record to name, and 4.2.2.3 is cited for
    what the record does not show.

    :param sound: The later sound.
    """
    cut = (
        f"the record cut {sound.time:.3f} s after its direct sound, where the "
        "response first sounds again,"
    )
    read = (
        "It is read as that cut record reads it, as ISO 3382-1:2009, 5.3.3 reads a "
        "band up to where its decay meets its background"
        if sound.met
        else "It is read as that cut record reads it, which shows no point where "
        "the decay of the band meets its background (ISO 3382-1:2009, 5.3.3)"
    )
    if sound.witness == "rises":
        return (
            "rises to the level it ends at from a stretch it holds lower: the "
            "record ends over the background it holds before its direct sound, so "
            "it does not show the final background level of the band "
            "(ISO 3382-1:2009, 4.2.2.3), and a decay does not rise. The record is "
            f"cut {sound.time:.3f} s after its direct sound, at the lowest "
            f"tenth-long stretch of the band. {read}"
        )
    if sound.witness == "holds":
        return (
            "holds a later sound and shows no decay over the whole record: on "
            f"{cut} its decay meets its background, and what it holds after that "
            f"point stands over that background. {read}"
        )
    held = "after its decay" if sound.met else "over its last fifth"
    return (
        "ends in a later sound: the level it ends at stands over all that "
        f"{cut} holds {held}. {read}"
    )


class _CutCaution(NamedTuple):
    """What C, D and Ts of a band rest on, on the record cut before a later sound.

    :ivar basis: A name for it, one for each text.
    :ivar text: What the warning of the band adds of it, a space first; empty
        where they need no word.
    """

    basis: str = ""
    text: str = ""


def _cut_caution(
    level: float,
    *,
    lineless: bool,
    untailed: bool,
    buried: bool,
    over: bool,
    met: bool,
) -> _CutCaution:
    """What C, D and Ts of a band rest on, on the record cut before a later sound.

    The cautions :func:`room_parameters` gives of a band of the whole record,
    said of the cut one: it can show no decay to fit, or end before 30 dB of
    it.

    :param level: The level of the tail of the early curve, in dB.
    :param lineless: Whether the band shows no decay line.
    :param untailed: Whether C, D and Ts were read without that tail.
    :param buried: Whether the band is read as lying in its noise.
    :param over: Whether the cut record ends over the background it holds before
        its direct sound, so that what the band ends at there is not shown to be
        noise (:attr:`phonometry.room._decay.GivenRecord.ends_over_its_background`).
    :param met: Whether the decay of the band meets a level there
        (:attr:`phonometry.room._decay.LaterSound.met`); one that meets none has
        none to doubt.
    """
    if lineless and over and not buried:
        return _CutCaution(
            "unsettled",
            " That record shows no decay to fit there and ends over the background "
            "it holds before its direct sound, so it does not show the final "
            "background level of the band (ISO 3382-1:2009, 4.2.2.3): C, D and Ts "
            "hold every sample of it, and lack the rest of the decay or hold a "
            "level that is not the response.",
        )
    if lineless:
        held = (
            "are read up to where the band meets its noise, less its power and "
            "with nothing added, and rest on the estimate of that noise"
            if buried
            else "hold the noise of all of it"
        )
        return _CutCaution(
            "buried" if buried else "noise",
            f" That record shows no decay to fit there: C, D and Ts {held}.",
        )
    if math.isnan(level) or settled(level) <= -_MIN_DECAY_BEFORE_TAIL_DB:
        return _CutCaution()
    basis = "untailed" if untailed else "tail"
    held = (
        "are read from its samples up to that point, with no tail added"
        if untailed
        else "rest on an extrapolated tail"
    )
    return _CutCaution(
        basis,
        f" On that record the band decays {-level:.0f} dB before its noise floor or "
        f"the end of the record, so C, D and Ts {held}; ISO 3382-1:2009, A.2.1 "
        "asks the integrals of sound strength to reach 30 dB of decay and this "
        "library holds C, D and Ts to the same."
        + (
            " It ends over the background it holds before its direct sound, so the "
            "level that decay meets is not shown to be background noise (4.2.2.3)."
            if over and met
            else ""
        ),
    )


def _deprecated_zero_phase(function: str, *, zero_phase: bool | None) -> None:
    """Tell a caller who still passes ``zero_phase`` that it does nothing."""
    if zero_phase is None:
        return
    warn_caller(
        f"'zero_phase' of {function}() is deprecated since phonometry 4.2.0 and "
        "will be removed in 5.0.0; it no longer has an effect. Forward-backward "
        "filtering is not the time-reversal technique of ISO 3382-2:2008, 7.3 "
        "NOTE, which decay_filtering='time_reversed', the default, now applies; "
        "remove the argument, or pass decay_filtering='forward' for the forward "
        "analysis.",
        DeprecationWarning,
    )


def _record(
    ir: Signal | NumericArrayLike,
    fs: float | None,
    limits: tuple[float, float] | None,
    fraction: int | np.integer[Any],
    decay_filtering: object,
    onset_time_s: float | None,
) -> _Record:
    """Accept a response and its analysis: every refusal, before any advisory."""
    fs = resolve_fs(ir, fs, name="ir")
    x = validate_ir(ir, fs)
    choice = require_choice(decay_filtering, "decay_filtering", DECAY_FILTERINGS)
    size = x.size
    x = x[: _decay.live_length(x)]
    index = given_onset(onset_time_s, fs, x)
    bank = None if limits is None else BandBank(fs, limits, fraction)
    onset = _decay.broadband_onset(x, fs, index=index)
    time_reversed = choice == "time_reversed"
    covered = stops = None
    after = 0
    if isinstance(ir, ImpulseResponseResult) and ir.n_recorded_samples is not None:
        found, lags = _decay.recorded_stops(
            cast("NDArray[np.float64]", ir.reference),
            ir.n_recorded_samples,
            bank,
            time_reversed=time_reversed,
        )
        after = max(found - 1, 0)
        covered = _decay.read_lag(found, x, onset)
        stops = tuple(max(lag, onset.index + 1) for lag in lags)
    given = _decay.GivenRecord(x, fs, onset)
    reading = _decay.recorded_reading(given, covered)
    return _Record(
        given=given,
        size=size,
        offset=reading.offset,
        verdict=reading.verdict,
        bank=bank,
        time_reversed=time_reversed,
        onset_given=index is not None,
        covered=covered,
        stops=stops,
        judged=reading.judged,
        after_reference=after,
    )


def decay_curve(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    band: float | None = None,
    fraction: int | np.integer[Any] = 1,
    *,
    quantity: DecayCurveQuantity = "reverberation",
    decay_filtering: DecayFiltering = "time_reversed",
    onset_time_s: float | None = None,
    zero_phase: bool | None = None,
) -> DecayCurve:
    """Decay curve of an impulse response.

    The curve a decay time of :func:`room_parameters` is read from, so that
    what is drawn and what is reported agree. They part in one case: a band whose
    background falls at once while the record runs and that does not show it is read
    there to the fall the other bands show, and this function reads one band alone.

    ``quantity="reverberation"`` is the backward integral of the squared
    impulse response (ISO 3382-1:2009, 5.3.3, Equation (1)), with noise
    truncation at the crossing of the background-noise level with the fitted
    decay slope, that of the slower part on a decay of two slopes, and
    exponential compensation of the missing tail (Equation (3)). The level is
    referenced to the steady-state level (the total energy of the integrated
    impulse response, Clause 6). A band
    analysed with the time-reversal technique rings before the direct sound,
    so its curve starts six reciprocal bandwidths before it, at a negative
    time, and is below 0 dB at time zero: by 0.1 dB at B T = 710 and by
    4.2 dB at B T = 16 on a damped mode at the centre of the band.

    ``quantity="early_decay"`` is the curve of the response windowed before
    it is filtered (A.3.4, A.3.5): at each time, the energy the band filter
    delivers when it is fed the broadband response from that time on, with
    the same truncation and tail. Where at least 16 zeros follow the record,
    a band truncated at a level that is not its background
    (:func:`room_parameters`), such as the end of a window laid over its
    decay, is the energy of the samples it holds instead: the curve runs to
    the last sample, nothing taken out and nothing added, and its
    ``truncation_level`` is that of the tail the early curve would have been
    given, re the energy of the samples it holds, which the early decay time
    is read clear of. In a record that ends over the background it holds before
    its direct sound it is the higher of that and of what the band holds from the
    start of its last tenth on. It starts 1 ms before the direct sound.

    A band that shows no decay line is returned whole. What
    :func:`room_parameters` says of such a band is not repeated here, but for
    one in a record that ends over the background it holds before its direct
    sound: its curve holds the level the record ends at, and a warning says so.
    Where digital silence follows the record, that warning is given of the
    broadband response alone, and the filtered bands told of are one that rises to
    the level it ends at and is kept as recorded, one whose decay line met that
    level, and one read up to a background it met inside the record. Its
    ``truncation_level`` is plus infinity on the reverberation curve, and on
    the early curve too for a steady sound that stops. On any other early
    curve it is the level under which that curve holds what the record ends
    on: that of what the band holds from the start of its last tenth on, and
    that of the last arrival alone, 0 dB for a single impulse, in a response
    that ends in separate arrivals (:class:`DecayCurve`).

    A band shown to hold a later sound of its record is read as the record
    cut before that sound reads it (:func:`room_parameters`): its curve ends
    no later than that sound starts, and its ``truncation_level`` is at least
    the level of what the band holds from there on. So is one that rises to the
    level it ends at in a record that ends over its background, at the lowest
    stretch it holds before. A warning says what was left out.

    Time zero is the start of the direct sound (A.2.1), found on the
    broadband response (A.3.4).

    :param ir: Measured impulse response (1D), e.g. from
        :func:`phonometry.room.impulse_response` (ISO 18233). Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: the curve is normalised to 0 dB at its
        start, so a factor on the record moves neither the levels nor the
        decay times read off them.
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference, as :func:`phonometry.room.impulse_response` returns it, is
        read band by band only as far as its recording holds what the
        reference played in that band, and its broadband response only as far
        as the recording runs after the reference (ISO 18233:2006, B.2 and
        B.5); hand the result itself. An array, a slice or a file is read
        as any measured response, on into the tail of the deconvolution where
        no band shows its noise fall at once: a cut at
        ``len(recorded) - len(reference) + 1`` is right only where the silence
        after the sweep holds the whole decay.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param band: Optional band centre frequency in Hz. When given, the curve
        is that of the matching IEC 61260 fractional-octave band; when None
        the broadband response is integrated directly.
    :param fraction: Bandwidth fraction of the band filter (1 = octave,
        3 = one-third octave). Only used when ``band`` is not None.
    :param quantity: Which curve: ``"reverberation"``, the backward integral
        T20 and T30 are read from, or ``"early_decay"``, the curve the early
        decay time is read from.
    :param decay_filtering: How the band is filtered for the reverberation
        curve: ``"time_reversed"``, one pass of the filter over the response
        reversed in time (ISO 3382-1:2009, 4.2.2.3; ISO 3382-2:2008, 7.3
        NOTE), or ``"forward"``, the traditional analysis. The early curve
        takes from it only where it is truncated. Only used when ``band`` is
        not None.
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of the record. ``None`` finds it: the first sample of the
        squared broadband response within 20 dB of its maximum.
    :param zero_phase: Deprecated since 4.2.0 and removed in 5.0.0. It no
        longer has an effect: any value given raises a ``DeprecationWarning``
        and the analysis is the one ``decay_filtering`` names. Up to 4.1.0,
        True filtered each band forward and backward, which is not the
        time-reversed filtering of ISO 3382-2:2008, 7.3 NOTE (one pass over
        the time-inverted response) and does not earn its B T > 4.
        :meth:`phonometry.filters.OctaveFilterBank.filter` still filters
        forward and backward with ``zero_phase=True``.
    :return: A :class:`DecayCurve` with ``times`` in seconds from the direct
        sound and ``levels`` in dB (0 dB at the first sample), up to the
        noise truncation point, read by name, with :meth:`DecayCurve.plot`.
    :raises TypeError: if ``band``, ``fraction`` or ``onset_time_s`` is not a
        single number, or ``quantity`` or ``decay_filtering`` is not a text.
    :raises ValueError: if the response is not one-dimensional or is silent,
        ``band`` or ``fraction`` is not positive, the band has no filter
        below the Nyquist frequency, ``quantity`` or ``decay_filtering`` is
        not one of its options, or ``onset_time_s`` falls outside the record.
    :warns RoomAcousticsWarning: when the start of the direct sound was
        searched for and the maximum of the response is less than 35 dB above
        the noise before it; when the record holds no background before its
        direct sound and an offset was taken off it that would move the energy
        of a band by more than 0.5 dB; when the record ends under the background its
        decay met, faded out or gated, with where the band is read to end
        (ISO 3382-1:2009, 4.2.2.3); when the band is read as the record cut
        before a later sound, or before it rises to the level it ends at, with
        what was left out; when it shows no decay line in a record that ends
        over the background it holds before its direct sound (4.2.2.3), or, with
        digital silence after that record, rises to the level it ends at, has a
        decay line that met it or is read up to a background it met before; when
        the early decay curve is more of the
        cuts of the window than of the response, so that
        :func:`room_parameters` reads no early decay time from it (A.3.4): the
        curve is returned as it is.
    :warns DeprecationWarning: when ``zero_phase`` is given.
    """
    require_scalar(band, "band")
    require_scalar(fraction, "fraction")
    chosen = require_choice(quantity, "quantity", DECAY_CURVE_QUANTITIES)
    limits = None
    if band is not None:
        if math.isnan(band) or band <= 0.0:
            msg = "Band centre frequency 'band' must be positive."
            raise ValueError(msg)
        if not np.isfinite(fraction) or fraction <= 0:
            msg = "Bandwidth 'fraction' must be positive."
            raise ValueError(msg)
        half_width = 2.0 ** (1.0 / (4.0 * fraction))
        limits = (band / half_width, band * half_width)
    with advisories_held():
        resolved = resolve_fs(ir, fs, name="ir")
        if limits is not None and not holds_a_band(resolved, fraction, limits):
            validate_ir(ir, resolved)
            msg = (
                f"'band' ({band:g} Hz) has no filter at fs={resolved} Hz; "
                "its upper edge exceeds the Nyquist frequency."
            )
            raise ValueError(msg)
        record = _record(ir, fs, limits, fraction, decay_filtering, onset_time_s)
        index = 0
        if record.bank is not None and band is not None:
            index = int(np.argmin(np.abs(record.bank.frequencies - band)))
        early = chosen == "early_decay"
        analysis = record.analyse(index, early=early)
        if analysis.early is not None:
            energy = analysis.early.energy
            times = _decay.early_times(analysis.early, record.fs)
            truncation_level = analysis.early.read_floor
        else:
            energy = analysis.integration.energy
            times = analysis.times(record.fs, record.onset)
            truncation_level = analysis.integration.truncation_level
        if _decay.holds_no_energy(float(energy[0])):
            msg = "The selected band has no energy."
            raise ValueError(msg)
        curve = DecayCurve(
            times=times,
            levels=_decay.decay_levels(energy),
            band=band,
            quantity=chosen,
            truncation_level=truncation_level,
        )
        _deprecated_zero_phase("decay_curve", zero_phase=zero_phase)
        record.warn_onset()
        record.warn_offset((index,))
        record.warn_edited_end(read=not analysis.integration.whole)
        if analysis.early is not None:
            record.warn_cut_curve(index, analysis.early)
        record.warn_curve_end(index, analysis, chosen)
    return curve


def _early_energies(
    record: _Record, index: int, early: _decay.EarlyCurve, *, whole: bool
) -> list[tuple[float, float]]:
    """Early and late energy at 50 ms and 80 ms (NaN where the late part is unknown).

    The early part is cut from the broadband response, its background offset
    taken off, from the start of the integrals to the limit, and filtered
    alone with its ring-down
    (ISO 3382-1:2009, A.3.4); the late part is the early curve at the limit.

    A band integrated whole (``whole``) holds the response to its last
    arrival. Where the limit falls after that arrival, inside the digital
    silence given after it, the late part is none: the early part is the
    whole energy of the band and D50 is 1. The sample at the limit is the
    first of the late part, and the record must hold it: where the curve
    stops before it otherwise, or the record given or the part of it the
    band is read to (:meth:`_Record.held`) ends before it, the late part is
    unknown and both are NaN.
    """
    onset = record.onset
    stops = [onset.index + round(limit * record.fs) for limit in _EARLY_LIMITS_S]
    reach = (record.held(index) if whole else early.stop) - 1
    kept = [stop for stop in stops if stop <= reach]
    if not kept:
        return [(math.nan, math.nan)] * len(stops)
    windows = np.zeros((len(kept), kept[-1] - onset.start))
    for row, stop in enumerate(kept):
        held = record.x[onset.start : stop] - record.offset
        windows[row, : held.size] = held
    energies = _decay.window_energy(windows, record.fs, record.bank, index)
    pairs = []
    for row, stop in enumerate(stops):
        if row >= len(kept):
            pairs.append((math.nan, math.nan))
            continue
        noise = early.noise_used * (stop - onset.start) / record.fs
        late = float(early.energy[stop - early.start]) if stop < early.stop else 0.0
        pairs.append((float(energies[row]) - noise, late))
    return pairs


def _background_bound(
    record: _Record,
    analysis: _decay.BandDecay,
    energies: _decay.EarlyCurve,
    pair: tuple[float, float],
) -> float:
    """How far C80 of a band with no decay line moves were its end its noise, in dB.

    Asked of a band that shows no decay line, is not read as lying in its
    noise (:attr:`phonometry.room._decay.BandDecay.buried`) and had nothing
    taken off it; of a record that digital silence follows, of its broadband
    response alone (:func:`_is_an_open_broadband`). Were the power of its last tenth background noise, the
    early part of C80 would hold that power over its window and the late
    part over the rest of the record, and taking them off would move C80 by
    the value returned. Where the band has no noise estimate over zero and the
    record ends over the background it holds before its direct sound
    (:attr:`_Record.ends_over_its_background`), that power is the mean of the
    last tenth of the curve its energies were read from.

    :param record: The record.
    :param analysis: The analysis of the band.
    :param energies: The curve its energies were read from.
    :param pair: Its early and late energy at 80 ms.
    :return: The shift; ``inf`` where taking that power off would leave
        nothing of the band in either part, NaN for any other band and
        where C80 is not read.
    """
    integration = analysis.integration
    if (
        analysis.buried
        or (analysis.recorded and not _is_an_open_broadband(record))
        or integration.whole
        or not np.isposinf(integration.truncation_level)
        or math.isnan(integration.noise)
        or integration.noise_used > 0.0
    ):
        return math.nan
    early, late = pair
    if not (early > 0.0 and late > 0.0):
        return math.nan
    noise = integration.noise / record.fs
    if noise <= 0.0:
        if not record.ends_over_its_background:
            return math.nan
        tenth = max(int(NOISE_TAIL_FRACTION * energies.energy.size), 1)
        noise = float(energies.energy[-tenth]) / tenth
        if math.isnan(noise) or noise <= 0.0:
            return math.nan
    limit = record.onset.index + round(_EARLY_LIMITS_S[1] * record.fs)
    early_left = early - noise * (limit - record.onset.start)
    late_left = late - noise * (energies.stop - limit)
    if not (early_left > 0.0 and late_left > 0.0):
        return math.inf
    return 10.0 * math.log10(early_left / late_left * late / early)


def _is_an_open_broadband(record: _Record) -> bool:
    """Whether the broadband response of a record ends over its background.

    A filtered band of such a record that digital silence follows is asked whether
    it rises to the level it ends at (:attr:`phonometry.room._decay.BandDecay.silence`).
    The broadband response is not, and one with no decay line says nothing of a
    later sound over its end.
    """
    return record.bank is None and record.ends_over_its_background


def _early_of(analysis: _decay.BandDecay) -> _decay.EarlyCurve:
    """The early curve of a band whose analysis was asked for it."""
    return cast("_decay.EarlyCurve", analysis.early)


def _untailed_band(
    record: _Record, index: int, analysis: _decay.BandDecay, c80: float, ts: float
) -> UntailedBand:
    """A band read without its tail, with what its other readings would move it by.

    The reading with the tail is that of the early curve the early decay time is
    read from. In a band whose line had not met the noise where it is read to
    end, the other is that of its samples less the power of its last tenth
    (:attr:`phonometry.room._decay.BandDecay.less_noise`).

    :param record: The record.
    :param index: Which band.
    :param analysis: Its analysis.
    :param c80: The C80 given of it.
    :param ts: The Ts given of it.
    """

    def shift(curve: _decay.EarlyCurve) -> Shift:
        _, (early, late) = _early_energies(record, index, curve, whole=False)
        return Shift(_clarity(early, late) - c80, curve.centre_time - ts)

    early = _early_of(analysis)
    less_noise = analysis.less_noise
    return UntailedBand(
        label=record.label(index),
        decay=-early.truncation_level,
        met=analysis.integration.seen,
        own=analysis.integration.unmet != "",
        shortened=analysis.ends is not None,
        tail=shift(early),
        less_noise=None if less_noise is None else shift(less_noise),
    )


def _decay_ranges(
    record: _Record, analysis: _decay.BandDecay
) -> tuple[float, float, bool]:
    """How far the two decay curves of a band start over its background noise.

    The level of the start of each curve over the tail C it was compensated
    with alone (ISO 3382-1:2009, 5.3.3, Equation (3)): not the level its decay
    times keep clear of (:attr:`phonometry.room._decay.Integration.truncation_level`),
    which is no noise where a band sounds again or a record stops. C is the
    noise of the band only in a record that holds one decay, and a band that
    carries no C has no such range.

    Where the band does not meet its noise the C it was given is that of its
    line where the record ends, and says nothing of the noise: both curves are
    held to the C of the highest noise the record allows
    (:attr:`phonometry.room._decay.Integration.background_tail`), so that the
    range is one the band has at least.

    :param record: The record.
    :param analysis: The analysis of the band.
    :return: The range of the backward integral and that of the early curve,
        in dB, NaN where there is none, and whether the record ends before
        the band is seen to meet its noise, which then lies no higher than
        they say.
    """
    integration, early = analysis.integration, analysis.early
    if record.verdict.kind != "decay" or integration.whole:
        return math.nan, math.nan, False
    read = [(integration.tail_level, integration.energy)]
    read.append(
        (-math.inf, integration.energy)
        if early is None
        else (early.truncation_level, early.energy)
    )
    ranges = []
    for level, energy in read:
        start = float(energy[0])
        if not (math.isfinite(level) and start > 0.0):
            ranges.append(math.nan)
        elif integration.seen:
            ranges.append(-level)
        else:
            highest = 10.0 * math.log10(integration.background_tail / start)
            ranges.append(-max(level, highest))
    curve, first = ranges
    held = not (math.isnan(curve) and math.isnan(first))
    return curve, first, held and not integration.seen


#: Where the cuts of :class:`_ReadingCuts` lie, in seconds from the direct sound.
_CUT_TIMES_S = (0.0, *_EARLY_LIMITS_S, OVER_THE_EARLY_DECAY)

#: The most of what a band with a decay line holds that the cut at the start, and
#: the step the record ends on, can each deliver for its Ts to be asked the cut at
#: the start alone, whatever those at 50 ms and 80 ms deliver. The level is this
#: library's, measured for the start on the one-third octaves up to 400 Hz of 223
#: room responses. Of the centre times the two inner cuts
#: would have withheld, those that move by more than the just noticeable
#: difference of 10 ms (ISO 3382-1:2009, Table A.1) when nothing is cut at the
#: start are 3.6 % where the cut at the start delivers under 0.05 and 18 % from
#: 0.05 to 0.1, against 15 % there of those the inner cuts do not touch. Past
#: the level they are 43 % from 0.1 to 0.2 and 47 % from 0.2 to 0.5.
#:
#: For the end it was measured on 864 synthetic records of a source that rolls
#: off, stopped 20 dB to 50 dB down, each band set against the same record not
#: rolled off. Of the centre times the inner cuts would have withheld, those off
#: by more than 10 ms are 9 % where the end delivers under 0.02, 14 % from 0.02 to
#: 0.05, 25 % from 0.05 to 0.1, 31 % from 0.1 to 0.2, 37 % from 0.2 to 0.5 and
#: 73 % above, up to one of -0.19 s where the record not rolled off reads 0.03 s.
#: Asked at the start alone 32 % of those given would be off, and with the end
#: 12 %, most of them in records stopped 50 dB down, where a band that holds that
#: little holds the noise of the record.
_MAX_END_SHARE_OF_TS = 0.1

#: A value read from the windowed response, as a warning names it.
CutReading = Literal["EDT", "C50", "C80", "D50", "Ts", "the decay time"]


class _ReadingCuts(NamedTuple):
    """What the cuts of the window deliver over what one band holds.

    Of the cut at the start of the integrals, of those at 50 ms and at 80 ms
    (:meth:`phonometry.room._window_cuts.WindowCuts.share`) and of those over the
    span of the early decay
    (:meth:`~phonometry.room._window_cuts.WindowCuts.share_of_span`). NaN for a
    broadband response and in a band that holds nothing. Only Ts asks the last
    two: ``end``, what the step the record ends on delivers
    (:attr:`~phonometry.room._window_cuts.WindowCuts.share_at_the_end`), and
    ``lined``, whether the band shows a decay line.
    """

    start: Cut
    at_50: Cut
    at_80: Cut
    span: Cut
    end: float
    lined: bool

    @classmethod
    def of_band(
        cls,
        record: _Record,
        early: _decay.EarlyCurve,
        stop: float,
        *,
        lined: bool = True,
    ) -> Self:
        """Those of one band.

        :param record: The record.
        :param early: The early curve of the band.
        :param stop: Seconds from the direct sound to where its early decay has
            been read to; NaN where none was read, which leaves no span.
        :param lined: Whether the band shows a decay line.
        """
        onset, fs, cuts = record.onset, record.fs, early.cuts
        shares, end = (math.nan,) * 4, math.nan
        if cuts is not None:
            end = cuts.share_at_the_end
            at_50, at_80 = (onset.index + round(at * fs) for at in _EARLY_LIMITS_S)
            last = -1 if math.isnan(stop) else onset.index + round(stop * fs)
            shares = (
                cuts.share(onset.start),
                cuts.share(at_50),
                cuts.share(at_80),
                cuts.share_of_span(onset.index, last),
            )
        start, first, second, span = map(Cut, _CUT_TIMES_S, shares)
        return cls(start, first, second, span, end=end, lined=lined)

    def of(self, reading: CutReading) -> list[Cut]:
        """The cuts one value rests on, whose shares are added.

        The early part of C50 is bounded by the cut at the start and the one at
        50 ms, and its late part by the second. An early decay time rests on the
        cut at the start, or on those over its span.

        Ts is the centre time of the band filtered whole from the start of the
        integrals on, with the modulus of its filter and no phase
        (:func:`phonometry.room._decay.centre_increments`). What the cuts at
        50 ms and 80 ms deliver cancels in that first moment, and only the two
        ends of what is integrated are cuts of it: the start of the integrals and
        the last sample of the record. The two inner ones are asked with the cut
        at the start, the larger of the two, where the band shows no decay line,
        since Ts then holds the noise of the whole record, or the steps of the
        window where the sound of the record stops, and where either end
        delivers over :data:`_MAX_END_SHARE_OF_TS`, since a band that holds so
        little beside the rest is read from that step.
        """
        if reading in {"C50", "D50"}:
            return [self.start, self.at_50]
        if reading == "C80":
            return [self.start, self.at_80]
        if reading == "Ts":
            ends = max(self.start.share, self.end)
            if self.lined and settled(ends) <= _MAX_END_SHARE_OF_TS:
                return [self.start]
            return [self.start, max(self.at_50, self.at_80, key=_share_of)]
        return [max(self.start, self.span, key=_share_of)]


def _share_of(cut: Cut) -> float:
    """What a cut delivers of what the band holds."""
    return cut.share


def _clarity(early: float, late: float) -> float:
    """Early-to-late index in dB (Equation (A.10)); NaN unless both are positive."""
    if early > 0.0 and late > 0.0:
        return 10.0 * math.log10(early / late)
    return math.nan


def _definition(early: float, late: float) -> float:
    """Early-to-total ratio (Equation (A.11)); NaN unless both hold energy."""
    if early >= 0.0 and late >= 0.0 and early + late > 0.0:
        return early / (early + late)
    return math.nan


def _band_parameters(record: _Record, index: int) -> tuple[float, ...]:
    """All ISO 3382 parameters for one band.

    :return: ``(edt, t20, t30, c50, c80, d50, ts, dynamic_range,
        truncation_level, bandwidth, early_decay_span, nonlinearity_t20,
        nonlinearity_t30, early_truncation_level, recorded, noise_used,
        floor_noise, unfitted, untailed, buried, bound, decay_range,
        early_decay_range, decay_range_is_lower_bound, edt_cut_share,
        c50_cut_share, c80_cut_share, ts_cut_share, nonlinearity_edt)``.
        ``early_truncation_level`` is ``-inf`` where the early curve carries
        no extrapolated tail, as a band integrated whole never does: its C,
        D and Ts are those of the record. A band read to a stop short of the
        record (:meth:`_Record.stop`) with no line to continue past it has
        no tail either, and its C, D and Ts lack all it holds after the
        stop: ``unfitted`` is 1 there and 0 otherwise, and
        ``early_truncation_level`` is how far it falls before the stop, its
        dynamic range with a minus sign. ``recorded`` is 1 where they are
        those of the samples of a record that digital silence follows
        (:class:`phonometry.room._decay.BandDecay`), and 0 otherwise.
        ``noise_used`` is the noise power taken from each sample of the band.
        ``floor_noise`` is, for a band of a record with no single decay that
        ends in a sound of its own and had nothing taken off, the noise power
        its later floor still takes off the later sounds, and 0 otherwise
        (:attr:`phonometry.room._decay.Integration.floor_noise`).
        ``untailed`` is 1 where C, D and Ts were read without the tail the
        early curve holds, as under 15 dB of decay
        (:data:`phonometry.room._decay._TAIL_READ_BELOW_DB`), and 0 otherwise.
        ``buried`` is 1 where the band is read as lying in its noise
        (:attr:`phonometry.room._decay.BandDecay.buried`), and 0 otherwise.
        ``bound`` is what :func:`_background_bound` gives, and the three after
        it what :func:`_decay_ranges` does. The four shares are what the cuts of
        the window deliver of the band (:class:`_ReadingCuts`): a value they
        deliver most of is NaN, with ``early_decay_span``,
        ``early_decay_range`` and ``nonlinearity_edt`` where it is the early
        decay time.
    """
    analysis = record.analyse(index)
    integration = analysis.integration
    early = _early_of(analysis)
    energies = cast("_decay.EarlyCurve", analysis.energies)
    times = analysis.times(record.fs, record.onset)
    levels = _decay.decay_levels(integration.energy)
    level = integration.truncation_level
    early_times = _decay.early_times(early, record.fs)
    early_levels = _decay.decay_levels(early.energy)

    fits = [
        [
            _decay.fit_early_decay(
                early_times, early_levels, early_floor, lower=_EDT_RANGE[1]
            ),
            _decay.fit_range(times, levels, _T20_RANGE, floor),
            _decay.fit_range(times, levels, _T30_RANGE, floor),
        ]
        for floor, early_floor in (
            (level, early.read_floor),
            (integration.tail_level, early.truncation_level),
        )
    ]
    edt, t20, t30 = record.held_back(
        index,
        analysis,
        *fits,
        steady=_decay.holds_steady_sound(times, levels, level, _STEADY_TEST_RANGES),
    )
    del times, levels, early_times, early_levels
    (early_50, late_50), (early_80, late_80) = _early_energies(
        record, index, energies, whole=integration.whole or analysis.recorded
    )
    early_level = -math.inf if integration.whole else early.truncation_level
    unfitted = (
        record.stop(index) is not None
        and not integration.whole
        and not math.isfinite(integration.decay_constant)
        and math.isfinite(integration.dynamic_range)
    )
    bound = _background_bound(record, analysis, energies, (early_80, late_80))
    untailed = (
        not analysis.recorded
        and math.isfinite(early_level)
        and math.isinf(energies.truncation_level)
    )
    if unfitted:
        early_level = -integration.dynamic_range
    decay_range, early_range, is_bound = _decay_ranges(record, analysis)
    # The level alone does not tell a line: where the sound of the record stops,
    # or sounds again, it is finite without one. A band integrated whole keeps no
    # rate of its line, and has no level without one.
    lined = not np.isposinf(level) and (
        integration.whole or math.isfinite(integration.decay_constant)
    )
    cuts = _ReadingCuts.of_band(record, early, edt.stop_time, lined=lined)
    centre_time = energies.centre_time
    taken = record.cut_away(
        index,
        cuts,
        {
            "EDT": edt.decay_time,
            "C50": _clarity(early_50, late_50),
            "C80": _clarity(early_80, late_80),
            "D50": _definition(early_50, late_50),
            "Ts": centre_time,
        },
    )
    if "EDT" in taken:
        edt, early_range = _NO_FIT, math.nan
    if "C50" in taken:
        early_50 = late_50 = math.nan
    if "C80" in taken:
        early_80 = late_80 = bound = math.nan
    if "Ts" in taken:
        centre_time = math.nan
    c50, c80 = _clarity(early_50, late_50), _clarity(early_80, late_80)
    d50 = _definition(early_50, late_50)
    record.note_reading(
        index, analysis, (c50, c80, d50, centre_time), untailed=untailed
    )
    return (
        edt.decay_time,
        t20.decay_time,
        t30.decay_time,
        c50,
        c80,
        d50,
        centre_time,
        integration.dynamic_range,
        level,
        analysis.bandwidth,
        edt.stop_time,
        t20.nonlinearity,
        t30.nonlinearity,
        early_level,
        float(analysis.recorded),
        integration.noise_used,
        integration.floor_noise,
        float(unfitted),
        float(untailed),
        float(analysis.buried),
        bound,
        decay_range,
        early_range,
        float(is_bound),
        delivered(cuts.of("EDT")),
        delivered(cuts.of("C50")),
        delivered(cuts.of("C80")),
        delivered(cuts.of("Ts")),
        edt.nonlinearity,
    )


def room_parameters(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    *,
    decay_filtering: DecayFiltering = "time_reversed",
    onset_time_s: float | None = None,
    zero_phase: bool | None = None,
) -> RoomAcousticsResult:
    """Room acoustic parameters per ISO 3382-1:2009 / ISO 3382-2:2008.

    The impulse response (e.g. acquired with the ISO 18233 swept-sine or
    MLS methods of :func:`phonometry.room.impulse_response`) is analysed in
    fractional-octave bands (IEC 61260). The start of the direct sound is
    found on the broadband response (ISO 3382-1:2009, A.3.4) and shared by
    every band.

    T20 (-5 dB to -25 dB) and T30 (-5 dB to -35 dB) are least-squares line
    fits (ISO 3382-2:2008, Annex C) to the backward integral of each squared
    band signal, truncated at the noise and compensated for the tail
    (ISO 3382-1:2009, 5.3.3), each extrapolated to 60 dB. The band signal is
    obtained with the time-reversal technique by default (4.2.2.3), which is
    reliable for B T > 4 where the traditional forward analysis needs
    B T > 16 (ISO 3382-2:2008, 7.3 and its NOTE).

    EDT (0 dB to -10 dB, A.2.2), clarity C50/C80 and definition D50
    (Equations (A.10) and (A.11)) follow A.3.4: the response is
    time-windowed before it is filtered. The early part of C and D is cut
    from the broadband response and filtered alone, and its whole ring-down
    is integrated; the late part and EDT are read from the curve of the
    response windowed before filtering (A.3.5). The centre time Ts (Equation
    (A.13)) has no early or late part: it is the centre of gravity of the
    squared band response, with the delay of the filter removed. t = 0 is the
    start of the direct sound, and the integrals from t = 0 open 1 ms before
    it.

    C50, C80, D50, Ts and the early decay time are read from the broadband
    response windowed before the band filter (ISO 3382-1:2009, A.3.4 and
    A.3.5). A cut of a response puts a step into every band, and the two sides
    of the cut, filtered apart, hold more than they hold together; half of that
    excess is what the cut delivers of itself. Where a band holds little beside
    the rest of the response, as above a source that plays no high frequencies
    or under the lowest frequency of a sweep, that is most of what its filter
    delivers. A reading is NaN in a band where the cuts it rests on, at the
    start of the integrals and 50 ms or 80 ms after the direct sound, deliver
    more than half of what the band holds of the response. So is the early
    decay time where the cut at the start does, or where, over more than half
    of its span, the cut at each sample delivers more than half of what the
    band holds from there on. Ts is read from the band filtered whole from the
    start of the integrals on, and what the cuts at 50 ms and 80 ms deliver
    cancels in it, but not what its two ends do: the cut at the start, and the
    step a record ends on that stops while it still sounds, read from the cuts in
    its last tenth. Where the band shows a decay line and neither end delivers
    more than a tenth of what the band holds, Ts is given whatever the cuts at
    50 ms and 80 ms deliver, and elsewhere the cut at the start and the larger of
    those two are asked together. A ``RoomAcousticsWarning`` names the band. T20
    and T30, read from the band filtered whole, are not touched. The levels are
    this library's, and ``edt_cut_share``, ``c50_cut_share``,
    ``c80_cut_share`` and ``ts_cut_share`` give the share of each reading. A
    response of T = 1.8 s over a noise 60 dB down, low-passed at 250 Hz, would
    read C80 0.0 dB in every octave from 1 kHz up, and reads NaN; low-passed at
    1 kHz it loses C80 -0.58 dB in the 2 kHz octave, where it holds -0.85 dB: a value
    that came near by chance is withheld with the rest.

    Values that cannot be evaluated (evaluation range unreachable, or
    reaching within 10 dB of the compensated tail) are NaN: a response with
    no decay to fit a line to, such as a single impulse, has no decay time.
    The validity flags ask the decay curve to start 35 dB (EDT and T20) or
    45 dB (T30) over the background noise (ISO 3382-1:2009, 5.3.2), more in a
    band whose product of bandwidth and decay time is low, and for the limit
    of 7.3, and those of T20 and T30 a line that leaves no more than
    300 permille of non-linearity, which that of EDT asks where EDT is over twice
    T20. An EDT over three times its T20 is not flagged valid, nor are a T20 and
    a T30 where the first is over 1.25 times the second beyond the scatter of
    ISO 3382-1:2009, 7.1, which no decay reads
    (:attr:`RoomAcousticsResult.t20_valid`); the values stay.
    ``decay_range`` and ``early_decay_range`` give the range per
    band. Zeros after the
    last non-zero sample of the record are digital silence, not background
    noise, and are left out of the analysis. At least 16 of them say the
    record was recorded whole, and it may have been cut by a window before
    it reached its background: a band then counts as ending in its
    background only when the record holds one before its direct sound and the
    record and the band end no more than 10 dB above it, or, with nothing
    before the direct sound, when the tail cut off at the noise lies more than
    30 dB under the whole energy. Any other band has C50, C80, D50 and Ts of
    the samples it holds, nothing taken out and nothing added; T20 and T30
    keep the truncation, and EDT the tail of a band that met no level.

    On a decay of two slopes the line of 5.3.3 fitted from 5 dB under the
    maximum follows the first slope and meets the noise while the band still
    stands over it. Where the band holds more than twice what the line holds
    from 10 dB over the noise to 10 dB under it, and all it holds over the
    noise falls along a line that meets the noise before the last tenth of
    the record, the line is drawn again through the response less the noise
    until two successive lines agree within 1 dB, and that line gives the
    truncation point and the rate of the tail. It is taken only where it is
    10 dB under the noise before that last tenth begins. A record that ends
    earlier, or a slower part that holds less than that, keeps the line of
    the first slope: a decay of T = 1 s and, from 25 dB down, of T = 4 s over
    steady noise, recorded for 2 s after its direct sound, reads T30 1.64 s,
    flagged valid, where recorded for 3 s it reads 1.90 s and without the
    noise 1.94 s.

    A background that stands after the decay of a band and then falls at once
    while the record runs, as when a machine stops, is not the level the
    last tenth of the record holds: each filtered band is read to where it
    falls, and the level it held is its background (5.3.3), which the
    validity flags count from as well. A fall is read where the band shows a
    level of at least four cells, of up to 64 from where the line of its
    decay stands 10 dB over the noise the record ends in, that falls by 5 dB;
    or, of up to 64 from its maximum on, a steady level of eight that falls
    by 10 dB, with the decay 10 dB or more under it at the fall, 35 dB or more
    under that maximum, or 15 dB and scattered no more than noise, or 15 dB in
    a band that goes on to 140 dB or more under its maximum, unless the level
    can be the slower part of the decay.
    That reaches the noise of a one-third octave of a response deconvolved linearly
    from a sweep and given as an array (ISO 18233:2006, B.5). In a record that
    stops over its background or sounds again, each band is asked the same of
    itself, and is read to the fall only where its decay lies 10 dB or more
    under the level that falls; a level that scatters more than noise must
    then also have stood for the time the decay takes to fall 60 dB, for the
    slower part of a decay fluctuates. A band read as the record cut before
    the later sound is read to a fall before that cut in the same way.

    A band that shows no fall of its own is read to the one the others show: where a
    third of the bands analysed together, and two at least, fall, each within 40 ms of
    the middle one of them, and the level of the band falls there by 3 dB or more over
    what its decay was losing just before, with that decay 10 dB or more under the level
    it held. Where machines stop one after another, each such fall is asked of it. The
    low and the narrow bands hold too few cells of a noise that stops to show it. A
    noise that stops before the decay lies some 10 dB to 15 dB under it is not found,
    however many bands show it: one 8 dB or 10 dB louder that stops 0.9 s into a decay
    of 1 s leaves T30 up to 29 % long, flagged valid. The noises that a linear
    deconvolution leaves end one after another, further apart than those 40 ms after a
    sweep of some seconds; after one of 0.5 s or less they can be taken for one fall. A
    band analysed alone, as :func:`decay_curve` does, has no other to ask: over a noise
    50 dB under a decay of T = 1 s, 10 dB louder until 1.6 s of a record of 3.55 s, the
    125 Hz octave reads T30 2.8 s alone, flagged valid, and none with the octaves up
    to 4 kHz.

    The broadband response is not read so, nor is a background that falls
    steadily in decibels, in two steps, by less than 5 dB or inside the last
    tenth. One that fades slowly beside the cells may not be shown to fall:
    10 dB lost over 0.4 s of a record of 4 s are read as a fall in the five
    octaves from 250 Hz to 4 kHz, and over 0.6 s in two of them, to which the other
    octaves of the analysis are then read. Read to the end of the record, over a
    noise 6 dB louder that
    dies down before the last tenth, the 125 Hz octave of a decay of T = 1 s
    reads T30 1.15 s with ``decay_filtering="forward"``, flagged valid, for
    1.04 s, and over one 10 dB louder that fades for 3 s the 4 kHz octave of
    a decay of T = 0.5 s reads 0.67 s for 0.49 s. A louder or a longer fade
    reads longer still.

    A band of a record that holds one decay and falls less than 15 dB
    before its noise or the end of the record has C50, C80, D50 and Ts read
    from its samples up to there, with no tail added: the line of 5.3.3
    starts 5 dB under the smoothed peak and the rate of its tail is read
    over the 10 dB above t1, too little to extrapolate a decay from. EDT,
    T20 and T30 keep the line. A ``RoomAcousticsWarning`` of its own, one for
    the bands whose line met the noise, read less that noise, and one for those
    read to the end with nothing taken off, says what the readings not given
    would move C80 and Ts by: the one with the tail and, where no noise was
    taken off, the one with the power of the last tenth of the band taken off
    every sample. Neither is a bound on the error.

    A band that shows no decay line holds the noise of the whole record in
    its integrals. Where its record shows that it lies in that noise, C50,
    C80, D50 and Ts are read up to where it meets the noise, less its power,
    with nothing added: it meets the level the record ends at within the
    first half of what is read of it; what it holds after that, less the
    power of that level, would change its energy by less than 1 dB, the just
    noticeable difference of C80 (Table A.1); its second half keeps that
    level within the same 1 dB; and its maximum stands 15 dB or more over
    it. A record that holds background before its
    direct sound must end in it as well. Any other such band keeps the noise
    of the whole record.

    A record that holds a background before its direct sound and ends over it
    does not show the final background level that 4.2.2.3 asks of it: what it
    ends at is the response still decaying, a later sound or a louder
    background, and the record cannot tell which. The clause says nothing of
    how to read a record without that level, so what follows, and the levels it
    is held to, are this library's. A band of such a record takes the level it
    ends at for its background only where nothing shows otherwise:

    - A band that rises to it, shown to stand over twice what the band holds
      over the lowest tenth of its length with 99 % confidence, is read as the
      record cut there reads it, as a decay does not rise. That record has to
      give the band a decay line truncated 15 dB or more under its energy and
      a C80 and a Ts of its own, one of which moves by more than its just
      noticeable difference (Table A.1). What the band holds after the cut is
      left out as a later sound is, and no decay time is read within 10 dB of
      it. A sound held from 1.15 s after the direct sound to the end of the
      record, 10 dB under the start of a decay of T = 0.8 s, leaves C80 of the
      125 Hz octave at 10.15 dB, for 10.14 dB without that sound. A strong
      late reflection, or the late energy of a coupled space, is left out in
      the same way where the record is cut soon after it, and C80 can then read
      10 dB high: the record cannot tell it from a sound that is not of the
      response.
    - A band whose decay line meets that level, more than 10 dB over what it
      holds before the direct sound, is read to its last sample with nothing
      taken off where the level is shown to be its own decay: where the band
      falls 3 dB or more after that point, by two standard errors; where it
      does by its best estimate and the broadband response still decays where
      the record ends; or where the record holds separate arrivals. The
      first two are not asked of a band shown to keep its level after that
      point, which has met a steady one. A decay of T = 2 s cut 0.5 s after a
      direct sound 10 dB stronger than it reads C80 12.4 dB in the 250 Hz
      octave, for 12.5 dB in the record not cut, and the warning of the lowest
      band that decays less than 30 dB says what that level was taken for. Its
      decay ranges are then lower bounds (``decay_range_is_lower_bound``), so an
      EDT can lose its flag and keep its value, as in decays of two slopes cut
      short. A
      steady sound louder than the background before the direct sound can be
      taken so for the decay of a band that falls into it.
    - Any other band with no decay line has nothing taken off and nothing
      added, and the warning names the lowest where that level would move C80
      by more than 1 dB. Any other one with a line meets that level as if it
      were its noise, and the warning of the lowest band that decays less than
      30 dB says that it is not shown to be. Where every band decays 30 dB or
      more nothing is said.

    Where digital silence follows such a record it was recorded whole, and it
    can be a window laid over a measured decay: its bands hold what their
    samples hold, as said above, and the second reading is not asked. Three bands
    are still read as if no silence followed. One rises to the level it ends at,
    and the record cut before it rises ends in the background held before the
    direct sound: C80 of the 125 Hz octave above is 10.15 dB with half a second
    of zeros after the record too. Another has a decay line that met a
    background inside the record, 10 dB or more under what the band ends at. The
    third met a level within 10 dB of what it holds before the direct sound and is
    shown to keep it, within 3 dB: that is its background, whatever another band
    ends the record in. The EDT of every other band keeps 10 dB clear of what the
    band holds over its last tenth.

    What such a record cannot tell is said of the lowest band of each kind. A band
    that rises and is not cut holds the sound it ends in, and one whose decay line
    met the level it ends at holds that level, which can be a background; this is
    also said of windows laid on purpose. A band read up to a background far under
    its end leaves out what it holds after it, where that would move C80 by more
    than 1 dB or Ts by more than 10 ms: a later sound, or an echo of the room that
    the window closed into, and C80 is then far too high. The broadband response is
    not asked whether it rises, and with no decay line it has the warning of a
    record that no silence follows. A filtered band with no decay line that does
    not rise holds its samples, and nothing is said of it.

    A response that ends in separate arrivals, a direct sound and
    reflections with digital silence between them as one computed from image
    sources is, holds no background noise and no decay for 5.3.3 to
    truncate: most samples of its last tenth are exact zeros, and the others
    are not the one-step scatter that a background noise under half a step
    leaves in a record stored on integers, which keeps its noise subtraction
    and its truncation. Each band is then integrated whole, nothing taken
    out and nothing added, so C50, C80, D50 and Ts are those of the record
    (Clause 6: "Other algorithms that provide similar results may be used"),
    and no decay time, EDT included, is read within 10 dB of the energy of
    its last arrival. Where its last arrival comes before 50 ms and digital
    silence follows it past 50 ms, the late part of D50 and C50 is none: D50
    is 1 and C50, the ratio of the early part to none, is NaN; where it
    comes before 80 ms and silence follows past 80 ms, C80 is NaN for the
    same reason. A last arrival at 60 ms is late for D50 and C50 and early
    for C80. A record that ends on its last arrival before 50 ms says nothing
    of what follows: D50 and C50 are NaN, and C80 too before 80 ms.

    A decay curve is the decay "after the sound source has stopped"
    (ISO 3382-1:2009, 3.1), and the record runs on into "the final
    background level following the decay" (4.2.2.3). The broadband response
    says, once for all bands, whether the record holds one, and a
    ``RoomAcousticsWarning`` names the cause where it does not:

    - a steady sound that stops, whose broadband curve from the direct sound
      to 10 dB down is better described by the curve of a constant power
      that stops than by a straight line (3.1 and Clause 6), reads no decay
      time in any band: T20 and T30 start 5 dB down, inside the fall of that
      sound, and the early decay time is its stop. A gap is no such sound:
      where the record falls silent inside those 10 dB, a 10 ms window
      10 dB or more under their mean power, the question is asked of the
      sound that follows the silence, so the direct sound of a hall, the
      gap before its first reflections and a reverberation that holds ten
      or a hundred times its energy read as one decay. A start found on
      an artefact before the direct sound, within the reverberation time
      of the response, reads as the direct sound of a hall with that gap;
      pass ``onset_time_s``. A train
      of separate
      arrivals that goes on to decay is no such sound: the reflections of a
      response computed from image sources hold their level for a while
      but leave the record at its background between them, and 12 orders of
      them over a background 80 dB down read EDT 0.552 s, T20 0.286 s and
      T30 0.275 s broadband, as without the background. A train of clicks
      held and stopped stays a steady sound, however uneven its clicks;
    - separate arrivals that stand 25 dB or more over their background,
      none of which falls for longer than the 10 ms window it is smoothed
      over, read none either, and no tail is added to them. A band that
      shows a line of its own all the same is read up to where that line
      meets the level the band ends at, less that level, and the warning
      names the lowest. One sound
      alone that falls within that window and keeps its rate, the line
      fitted to its fall within a factor of two of its first 5 dB, is a
      decay however short, and is read: T = 10 ms over a background 60 dB
      down gives EDT 0.0103 s, T20 0.0102 s and T30 0.0101 s broadband. A
      sound that keeps its level and stops, and an arrival with what rings
      after it, keep no rate. Of 400 records of noise falling 60 dB in
      5 ms, 6 to 8 fall their first 5 dB over twice as fast as the rest by
      chance and read as arrivals; of T = 12 ms one, from 20 ms none. A
      train whose part with the most energy stands 25 dB or more over its
      background and shows no fall a 5.3.3 line can be fitted to is
      separate arrivals too, as a decay that stands that far over its
      noise always offers one: clicks of uneven heights every 7 ms or
      10 ms, held for 50 ms or 100 ms, read no decay time. A part too low
      to show a fall, under 15 dB over the background, that holds more
      than the one window an arrival fills is no arrival: the
      reverberation of a hall heard 10 dB to 15 dB over its background
      after a strong direct sound reads its early decay time;
    - a sound that starts again after the decay has met its background, or
      digital silence, cannot be told from part of the response: no decay
      time is read within 10 dB of the energy it holds, less what a band's
      own decay, still following its line, holds there continued, nor
      within 10 dB of the tail C a band has read as one decay of the whole
      record. The decay is the
      sound that holds the most energy, and it is itself such a later
      sound when it starts after an earlier sound, falling for longer than
      the window, has decayed along its own line into the background: a
      response that stands 50 dB or more over its background, followed
      0.3 s to 1.2 s later, once it has met that background, by a burst as
      loud as it or up to 15 dB louder, reads no decay time. A burst 20 dB
      or more louder can be taken for the direct sound, and its own decay
      is read then. The decay is a later sound too when it starts later
      than its own reverberation time, 60 dB over the slope of its 5.3.3
      line, after an earlier arrival or sound, from the maximum of the
      one to that of the other: the first reflection of a room arrives
      within 1.5 mean free times of its direct sound, and by Sabine's
      formula its reverberation time is 13.8 mean free times or more. A
      click followed 0.3 s or 1.2 s later by a burst that falls 60 dB in
      42 ms, as loud as it or 15 dB louder, reads no decay time, through
      a measuring chain or not, whether what the click rings through it
      has met the background before the burst or not; nor does a
      response of T = 0.6 s that the burst follows 0.7 s after its direct
      sound, before it has met a background 90 dB down. A start found on
      an artefact more than a reverberation time before the response
      makes the record sound again; within that time the decay is taken
      for the reverberation of the arrival, as that of a hall is, and a
      click and 0.9 s later a decay of T = 1 s read T20 1.00 s and an
      early decay time of 15.5 s. The direct sound of a hall is no such
      earlier sound, nor a decay its reverberation sounds again after: the
      measuring
      chain leaves it ringing at the edges of the band it passes, 60 dB
      in 72 ms for the 40 Hz edge of a band-pass of the fourth order and
      in 0.28 s to 0.31 s for the high-pass filter of an interface at
      5 Hz to 20 Hz, into the background or up to the first reflections.
      Its 5.3.3 line passes 10 dB or more under its maximum, where a
      decay falls along its line from its maximum, and in the octave at
      1 kHz, where such a chain does not ring, it is an arrival alone,
      where the reverberation of a room falls in every band. Where a
      source or a microphone rings there for longer than the window, it
      falls there no slower than a resonance of Q = 24 rings, 60 dB in
      53 ms, and falls within the window to 10 dB over the background in
      the octaves at 500 Hz, 2 kHz and 4 kHz, where what the resonance
      leaves can ring on under that. A response
      of T = 1 s through a 40 Hz to 16 kHz band-pass, with 80 ms of
      silence after its direct sound, over a background 80 dB down,
      reads T20 1.02 s broadband, as in 4.1.0, and one of T = 0.5 s
      through a high-pass filter of the eighth order at 20 Hz, 150 ms
      after its direct sound and over a background 90 dB down, T20
      0.491 s. A response close to its source, whose direct sound holds
      4 to 100 times what its reverberation does, is no such direct
      sound, whatever follows it: T = 0.4 s with its direct sound 6 dB
      over its reverberation, then a decay of T = 1 s as loud, sounds
      again. Arrivals that only follow one another through a measuring
      chain, each with what it rings, are separate arrivals;
    - a decay that stops while its line still stands 10 dB or more over the
      background, gated or interrupted, is read as a record that ends where
      it stops: its integral runs to the stop, less the noise in a band
      that ends in its background as the record does, and the tail of 5.3.3
      continues the line of each band from there. No decay time is
      read within 10 dB of the decay the whole record lacks after the stop,
      and the warning is given only where that holds a decay time back or a
      band rests on an extrapolated tail. A band whose decay meets a
      background of its own is read up to where that background falls, as
      above, as one decay that lacks nothing. A band that sounds again before
      the stop keeps its decay times 10 dB clear of all it holds from where it
      falls lowest before that sound, and the warning names it. The record
      holds no more than its background between the stop and where the line
      meets it, as a gate leaves it; the reflections of a response that goes
      on still add their energy there. A response of 3 orders of image sources ends on its
      last reflection far over its background and stops there: over a
      background 60 dB to 100 dB down it reads its early decay time and no
      T20 or T30 broadband, as without the background.

    C50, C80, D50 and Ts are the record's own integrals in each case,
    Equations (A.10), (A.11) and (A.13), which need no decay, except in a
    band on a line of its own among separate arrivals, in a
    band that meets its background before a record sounds again, which is
    read up to its t1 as 5.3.3 reads a decay and leaves the later sound out,
    and in a band shown to hold that sound, which is read as the record cut
    before it reads it; a steady sound reads C80 = -10.6 dB. A band is shown
    to hold it, on the record cut where it first sounds again, in either of
    two cases: the level the whole record ends at stands over twice the level
    the cut one ends at and over twice all the cut one holds after its decay,
    or over its last fifth where its decay meets no background;
    or the band shows no decay line over the whole record, meets its
    background on the cut one, and holds over twice that background from
    there on, each with 99 % confidence. Its decay curve then ends there, and
    :func:`decay_time`, :func:`decay_curve` and the measures of Annexes A, B and
    C read the same band the same way, except that a window with a closing time
    keeps every sample up to it, a later sound inside it included, and takes from
    the cut record only the noise it leaves out. Zeros put after the record do
    not change that, unless the cut record does not end in a background either,
    as one computed without noise does not: every sample of it then counts. Any
    other band is read on the whole record. The broadband response is not asked, and
    each ``decay_filtering`` asks its own band signal, so that a band near the
    limit can be read so under one of the two alone. A later sound that is not part of
    the response, as a distortion image of a swept sine or a second shot is
    not, can be left out of every band by cutting the record before it and
    reading that. The cut record can give decay times the whole one
    withholds, and can lose some that it gives: a band that still decays at
    the cut is read only down to there, and one that has met its background
    by then is flagged by its decay range, which the whole record does not
    measure and which can fall short. Each band also asks whether its own
    T20 or T30 range is better described by a steady sound that stops than
    by a line, and reads no decay time where it is. A tail is added only where a
    band still follows its decay line where the record ends, not where it
    lies 10 dB or more under it. The analysis cannot tell a decay from the
    regularisation of a deconvolution so exact that the response it returns
    falls 100 dB and more after its last arrival: such a response reads
    decay times, flagged valid, that are not those of a room. Nor does it
    tell one arrival seen through a band filter from a decay: a direct sound
    held flat for up to 11 ms before a decay of T = 1 s reads T20 and T30
    as short as 0.02 s and 0.05 s in the 125 Hz and 250 Hz octaves, flagged
    valid. An arrival, or a response that stands too little over its
    background to fall through the part a 5.3.3 line is fitted to, is not
    told from the early part of a louder sound that starts within its own
    reverberation time of it: 8 orders of image sources followed 0.3 s or
    0.8 s later by a decay of T = 1 s 15 dB louder, over a background
    50 dB under that decay, read broadband EDT 3.5 s and 12.9 s and T20 1.00 s,
    the T20 flagged valid. That T20 is the one of the later decay. An EDT with no
    flag and over three times a T20 that has one is a reason to look at the
    record, which can hold two sounds, or one with a gap after its direct
    sound; an EDT without its flag says nothing of the kind by itself. A
    response whose reverberation does not reach the
    octave at 1 kHz over the noise of that octave is not told from a direct
    sound with what a chain rings at its low edge: a direct sound, a
    reverberation of T = 0.4 s under 250 Hz that holds a tenth of its
    energy and, 0.3 s after that has fallen 60 dB, a decay of T = 1 s as
    loud, over a background 70 dB down, read broadband EDT 10.3 s, T20
    1.00 s and T30 1.00 s, the last two flagged valid. Nor are clicks heard through a
    measuring chain told from a decay where they come 30 ms apart or closer
    over a background 80 dB or more under them, which the ringing of the
    octave filter fills between them at 1 kHz: four clicks 15 ms apart
    through a 40 Hz to 16 kHz band-pass, over a background 90 dB down,
    read broadband EDT 0.78 s, flagged valid, and T20 1.29 s and T30 0.089 s,
    not flagged valid. A direct
    sound heard through a resonance at 1 kHz is told from a decay by the
    octaves at 500 Hz, 2 kHz and 4 kHz, and where the resonance reaches
    one of those for longer than the 10 ms window it is not: a hall of
    T = 1 s with 80 ms or 150 ms after its direct sound, heard through one
    of Q = 12 at 800 Hz over a background 80 dB down, or one of Q = 24 at
    1 kHz over one 90 dB down, sounds again and reads no decay time, and
    so does one heard through one that rings for much longer than that of
    Q = 24, as one of Q = 36 over a background 80 dB down. A
    reverberation of a third of an octave around 1 kHz whose skirts the
    background covers, in turn, is taken for what a resonance rings where
    it falls 60 dB in up to about 0.1 s, the 53 ms of one of Q = 24 and
    the window over it, and a decay that follows it is read as the
    reverberation of the whole: of T = 0.05 s, 20 dB under its direct sound
    over a background 70 dB down, and followed by a decay of T = 1 s, it
    reads broadband T20 and T30 1.00 s, flagged valid. The tail of the copy that the
    harmonic distortion of a sweep leaves ahead of the response can fill
    the gap after the direct sound, and the record then reads as a decay
    that stops: a hall of T = 1 s with 200 ms after its direct sound,
    deconvolved by hand from a sweep of 4 s whose second harmonic lies 30 dB
    under it, over a background 90 dB down, reads no T30 broadband. A sweep of
    8 s or more puts that copy further ahead and gives it. So does the result of
    :func:`phonometry.room.impulse_response` after 4 s where the recording starts
    with the sweep, for the function leaves out what comes back before the first
    sample of the recording; one that starts 0.1 s or more before the sweep holds
    the copy or its tail, and needs the 8 s too.
    Two more classes of record, not single records, read as a decay, or as
    a decay that stops. A response of separate impulses
    repeated and stopped is one: 18 of 24 responses of image sources
    repeated every 3 ms or 5 ms read decay times flagged valid in some octave
    or broadband. 4 orders repeated every 3 ms for 0.3 s over a background
    60 dB down read EDT 1.98 s, T20 0.370 s and T30 0.277 s broadband, none of
    them flagged valid because a decay does not steepen, and T20 0.379 s and
    T30 0.297 s at 1 kHz, flagged valid: the scatter of so narrow a band covers
    the difference. Decays of noise of
    T = 15 ms to 40 ms that follow one another 20 ms to 50 ms apart are the
    other: less than one 10 ms window of background separates them, and 22
    of 40 such records read decay times flagged valid; four of T = 40 ms,
    20 ms apart, over a background 80 dB down read EDT 0.392 s, T20 0.109 s
    and T30 0.079 s broadband, not flagged valid, and a valid T20 of 0.10 s to
    0.21 s in the octaves.

    What stands far over all that follows it is read as the start of the
    decay: a click 0.6 s before a hall of T = 1 s reads broadband EDT 727 s,
    T20 4.40 s and T30 2.54 s, given and not flagged valid. Where the response
    to be read is what follows, cut the record at its arrival. A strong direct
    sound can also leave a T20 of its own fall beside a T30 of the room,
    0.027 s and 0.94 s at 250 Hz for one held 3 ms, both flagged valid, as a
    small room does: ``curvature`` shows it. A click closer to the hall is not
    told: 0.2 s before it the broadband T20 is 1.47 s and T30 1.20 s, both flagged
    valid with no warning, because the first is under 1.25 times the second, and
    ``curvature`` is -18 %.

    ISO 3382-1:2009, A.2.1 asks the integrals of the sound strength to run
    "greater than or equal to the point at which the decay curve has
    decreased by 30 dB"; A.2.3 prints no such bound for C, D and Ts, and this
    function holds them to the same one, with a warning.

    :param ir: Measured impulse response (1D). Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: every parameter here is a decay time, a
        ratio of energies or a centre time, and none of them moves with a
        factor on the record.
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference, as :func:`phonometry.room.impulse_response` returns it, is
        read band by band only as far as its recording holds what the
        reference played in that band, and its broadband response only as far
        as the recording runs after the reference (ISO 18233:2006, B.2 and
        B.5); hand the result itself. An array, a slice or a file is read
        as any measured response, on into the tail of the deconvolution where
        no band shows its noise fall at once: a cut at
        ``len(recorded) - len(reference) + 1`` is right only where the silence
        after the sweep holds the whole decay.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default
        octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). Use
        ``(100.0, 5000.0)`` with ``fraction=3`` for the one-third-octave
        engineering/precision range. ``None`` analyses the broadband
        response as a single band (``frequencies`` is then ``None``).
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third
        octave). Default 1.
    :param decay_filtering: How each band is filtered for T20 and T30:
        ``"time_reversed"`` (default), one pass of the filter over the
        response reversed in time (ISO 3382-1:2009, 4.2.2.3), reliable for
        B T > 4, or ``"forward"``, the traditional analysis, reliable for
        B T > 16. EDT, C50, C80, D50 and Ts take from it only the noise
        estimate, the truncation point and the tail they share with the
        decay times: with the noise 46 dB under the peak of the band the two
        choices differ by about 5 ms in EDT, 0.003 dB in C80 and 0.2 ms in Ts
        in the 100 Hz one-third-octave band of a 1 s decay, and by less at
        60 dB.
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of the record. ``None`` finds it: the first sample of the
        squared broadband response within 20 dB of its maximum, which needs
        the maximum 35 dB above the noise before it.
    :param zero_phase: Deprecated since 4.2.0 and removed in 5.0.0. It no
        longer has an effect: any value given raises a ``DeprecationWarning``
        and the analysis is the one ``decay_filtering`` names. Up to 4.1.0,
        True filtered each band forward and backward, which is not the
        time-reversed filtering of ISO 3382-2:2008, 7.3 NOTE (one pass over
        the time-inverted response) and does not earn its B T > 4.
        :meth:`phonometry.filters.OctaveFilterBank.filter` still filters
        forward and backward with ``zero_phase=True``.
    :return: :class:`RoomAcousticsResult` with one entry per band.
    :raises TypeError: if ``onset_time_s`` is not a single number, or
        ``decay_filtering`` is not a text.
    :raises ValueError: if the response is not one-dimensional or is silent,
        ``limits`` leaves no band below the Nyquist frequency,
        ``decay_filtering`` is not one of its options, or ``onset_time_s``
        falls outside the record.
    :warns RoomAcousticsWarning: when the start of the direct sound was
        searched for and the maximum of the response is less than 35 dB above
        the noise before it; when the record holds no background before its
        direct sound and an offset was taken off it that would move the energy
        of a band by more than 0.5 dB; when a band cannot resolve its T20 or T30
        (ISO 3382-2:2008, 7.3); when a band decays less than 30 dB before
        its noise, so that C, D and Ts rest on an extrapolated tail; when a
        band decays less than 15 dB, so that C, D and Ts are read with no tail
        added, said apart for the bands whose decay line met the noise and for
        those read to the end with nothing taken off, each with what the other
        reading would move C80 and Ts by; when no
        decay can be told from the background noise of a band, so that
        nothing is truncated or added there and EDT, C, D and Ts hold the
        noise of the whole record, so that its noise was taken from every
        sample, or so that C, D and Ts are read up to where the band meets
        the noise its record shows it lies in, this last said apart of the
        lowest band read so; when a band shows no decay
        line in a record that holds nothing before its direct sound, or ends
        over the background it holds there (ISO 3382-1:2009, 4.2.2.3), and the
        level it ends at would move C80 by more than 1 dB were it background
        noise; when a band of a record that ends over that background rises to
        the level it ends at and is read as the record cut before reads it, or,
        where digital silence follows the record, is kept as recorded; when the
        decay line of a band met the level it ends at in such a record, and the
        level was kept because digital silence follows; when a band of it is read
        up to a background it met far under its end, and what it holds after
        that would move C80 or Ts by more than their just noticeable
        differences (Table A.1);
        when the cuts of the window deliver more than half of what a
        band holds of the response, or those over most of the span of its early
        decay more than half of what it holds from there on, so that the
        readings that rest on them are withheld (NaN; ISO 3382-1:2009, A.3.4),
        with the readings and the cuts of the lowest such band, how many more
        there are, and which decay times the lowest of them with no T20 and no
        T30 lacks; when the response holds no decay to read, with the cause;
        when a band's own T20 or T30 range holds a steady sound that stops;
        when T20 or T30 loses its flag to the other, the first over 1.25 times
        the second beyond their scatter, with the two times of the lowest such
        band and what to do; when Ts lies more than 1 ms before the direct sound,
        where its integral opens, with the lowest such band and its value, which
        is kept;
        when a band is shown to hold a later sound and is read as the record
        cut before it reads it, with what was left out and what C, D and Ts
        rest on where that record shows no decay to fit in the band, or under
        30 dB of it;
        when the record ends under the background its decay met, faded out
        or gated, with where every band is read to end (ISO 3382-1:2009,
        4.2.2.3); for a response deconvolved from a recording, when its
        broadband response, read as far as the recording runs after the
        reference, leaves T20 or T30 not valid without ending in its
        background there; when no band reads a valid T20 or T30 and the
        record could not be judged as a whole, with how long the recording
        runs after the reference (ISO 18233:2006, B.2); and when a band read
        as far as the recording holds it falls less than 30 dB there with no
        line to continue past it, so that C, D and Ts leave out all it holds
        after that point.
    :warns DeprecationWarning: when ``zero_phase`` is given.
    """
    with advisories_held():
        record = _record(ir, fs, limits, fraction, decay_filtering, onset_time_s)
        values = record.of_each_band(lambda index: _band_parameters(record, index))
        columns = [np.array(values[:, k]) for k in range(values.shape[1])]
        edt, t20, t30, c50, c80, d50, ts, dynamic_range = columns[:8]
        truncation_level, bandwidth, span, xi_t20, xi_t30 = columns[8:13]
        early_level, recorded, noise_used, floor_noise, unfitted = columns[13:18]
        untailed, buried, bound = columns[18:21]
        decay_range, early_decay_range, is_bound = columns[21:24]
        edt_cuts, c50_cuts, c80_cuts, ts_cuts, xi_edt = columns[24:]
        with np.errstate(invalid="ignore"):
            curvature = 100.0 * (t30 / t20 - 1.0)
        result = RoomAcousticsResult(
            frequencies=record.frequencies,
            edt=edt,
            t20=t20,
            t30=t30,
            c50=c50,
            c80=c80,
            d50=d50,
            ts=ts,
            dynamic_range=dynamic_range,
            curvature=curvature,
            truncation_level=truncation_level,
            bandwidth=bandwidth,
            early_decay_span=span,
            nonlinearity_edt=xi_edt,
            nonlinearity_t20=xi_t20,
            nonlinearity_t30=xi_t30,
            decay_range=decay_range,
            early_decay_range=early_decay_range,
            decay_range_is_lower_bound=is_bound > 0.0,
            edt_cut_share=edt_cuts,
            c50_cut_share=c50_cuts,
            c80_cut_share=c80_cuts,
            ts_cut_share=ts_cuts,
            decay_filtering="time_reversed" if record.time_reversed else "forward",
        )
        _deprecated_zero_phase("room_parameters", zero_phase=zero_phase)
        record.warn_onset()
        record.warn_offset(range(record.n_bands))
        if not record.warn_unresolved("T20", t20, bandwidth, _T20_RANGE):
            record.warn_unresolved("T30", t30, bandwidth, _T30_RANGE)
        # A band read as the record cut before a later sound has its own
        # warning, which says what it was read with and what was left out.
        left_out = dict(record.causes.later)
        cut_short = np.zeros(record.n_bands, dtype=np.bool_)
        cut_short[list(left_out)] = True
        # A band with no C, D or Ts left rests on none of what is said of them.
        emptied = _without_energies(record, (c50, c80, d50, ts))
        cautions = {
            index: _cut_caution(
                float(early_level[index]),
                lineless=bool(np.isposinf(truncation_level[index])),
                untailed=bool(untailed[index] > 0.0),
                buried=bool(buried[index] > 0.0),
                over=record.cut_ends_over_its_background(left_out[index]),
                met=left_out[index].met,
            )
            for index in np.flatnonzero(cut_short & ~emptied).tolist()
        }
        thin = np.flatnonzero(
            (settled(early_level) > -_MIN_DECAY_BEFORE_TAIL_DB) & ~cut_short & ~emptied
        )
        record.warn_short_decays(thin.tolist(), early_level, recorded, unfitted)
        record.warn_no_decay(
            np.where(cut_short | emptied, math.nan, truncation_level),
            dynamic_range,
            noise_used,
            floor_noise,
            buried=buried,
            bound=bound,
        )
        record.warn_no_decay_held(thin.tolist(), cautions, record.causes.lined)
        record.warn_before_silence(
            of_its_samples("its values hold", "C, D and Ts hold", MOVES_THE_RATIOS)
        )
        lineless = np.isposinf(truncation_level)
        ratios = _without_energies(record, (c50, c80, d50))
        record.warn_window_cuts(_decay_times_beside(record, result, ratios, lineless))
        record.warn_steepening(result)
        record.warn_centre_time(ts)
        # How long the recording runs says nothing of a line that is not
        # straight, nor of a decay that steepens: the advisory asks the rest of
        # the two flags.
        asked = replace(result, nonlinearity_t20=None, nonlinearity_t30=None)
        stands = asked._stands("t20"), asked._stands("t30")
        read = stands[0] & stands[1]
        if record.bank is not None:
            read = stands[0] | stands[1]
        record.warn_recorded(read, "valid T20 or T30")
    return result


def _without_energies(
    record: _Record, energies: Sequence[NDArray[np.float64]]
) -> NDArray[np.bool_]:
    """Per band, whether the cuts of the window left it with none of some values.

    :param record: The record, its bands read.
    :param energies: The values asked for, C, D and Ts or C and D alone, of every
        band, the withheld ones NaN.
    """
    emptied = np.zeros(record.n_bands, dtype=np.bool_)
    for index, lost, _ in record.causes.cut:
        emptied[index] = lost != ["EDT"] and not any(
            np.isfinite(values[index]) for values in energies
        )
    return emptied


def _decay_times_beside(
    record: _Record,
    result: RoomAcousticsResult,
    emptied: NDArray[np.bool_],
    lineless: NDArray[np.bool_],
) -> str:
    """What the warning of the cuts of the window says of the decay times.

    That T20 and T30 are read from the band filtered whole, where the band it
    names has either. And, of the lowest band left with no C or D that has
    neither, which decay times are NaN there and whether it shows no decay
    line. The warnings that would say so speak of what C, D and Ts rest on
    (:meth:`_Record.warn_no_decay`): they are not given of a band left with none
    of the three, and of one left with its Ts they say how far it decays and not
    that its decay times are NaN.

    :param record: The record, its bands read.
    :param result: Its parameters.
    :param emptied: Per band, whether the cuts left it with no C or D
        (:func:`_without_energies`).
    :param lineless: Per band, whether it shows no decay line.
    :return: The sentences, each with a space first; empty for neither.
    """
    if not record.causes.cut:
        return ""
    lost = {index: names for index, names, _ in record.causes.cut}
    named = record.causes.cut[0][0]
    unread = np.isnan(result.t20) & np.isnan(result.t30)
    text = ""
    if not unread[named]:
        text = " T20 and T30 are read from the band filtered whole."
    for index in np.flatnonzero(emptied & unread)[:1].tolist():
        whose = f"The {record.label(index)}"
        missing = ["T20", "T30"]
        if np.isnan(result.edt[index]) and "EDT" not in lost[index]:
            missing.insert(0, "EDT")
        text += (
            f" {whose} shows no decay a line can be fitted to, so its "
            f"{listed(missing)} are NaN as well."
            if lineless[index]
            else f" {whose} has no {listed(missing, 'or')} either."
        )
    return text


def _decay_time_of_band(
    record: _Record,
    index: int,
    evaluation_range: tuple[float, float],
    integration_limit: float | None,
) -> tuple[float, ...]:
    """The decay time of one band over an evaluation range.

    :return: ``(time, dynamic_range, truncation_level, bandwidth, nonlinearity,
        stop_time, decay_range, decay_range_is_lower_bound)``.
    """
    upper, lower = evaluation_range
    early = upper >= 0.0
    analysis = record.analyse(index, early=early, integration_limit=integration_limit)
    integration = analysis.integration
    curve_times = analysis.times(record.fs, record.onset)
    curve_levels = _decay.decay_levels(integration.energy)
    steady = _decay.holds_steady_sound(
        curve_times,
        curve_levels,
        integration.truncation_level,
        _STEADY_TEST_RANGES + (() if early else ((upper, lower),)),
    )
    curve = analysis.early
    if curve is not None:
        early_times = _decay.early_times(curve, record.fs)
        early_levels = _decay.decay_levels(curve.energy)
        level = curve.read_floor
        fits = [
            _decay.fit_early_decay(early_times, early_levels, floor, lower=lower)
            for floor in (level, curve.truncation_level)
        ]
    else:
        level = integration.truncation_level
        fits = [
            _decay.fit_range(curve_times, curve_levels, (upper, lower), floor)
            for floor in (level, integration.tail_level)
        ]
    record.note_silence(index, analysis)
    (fit,) = record.held_back(index, analysis, fits[:1], fits[1:], steady=steady)
    full, first, is_bound = _decay_ranges(record, analysis)
    if curve is not None and record.cut_away(
        index,
        _ReadingCuts.of_band(record, curve, fit.stop_time),
        {"the decay time": fit.decay_time},
    ):
        fit, first = _NO_FIT, math.nan
    return (
        fit.decay_time,
        integration.dynamic_range,
        level,
        analysis.bandwidth,
        fit.nonlinearity,
        fit.stop_time,
        first if early else full,
        float(is_bound),
    )


def decay_time(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    limits: tuple[float, float] | None = _DEFAULT_BANDS,
    fraction: int | np.integer[Any] = 1,
    *,
    evaluation_range: tuple[float, float] = _T20_RANGE,
    integration_limit: float | None = None,
    decay_filtering: DecayFiltering = "time_reversed",
    onset_time_s: float | None = None,
) -> DecayTimeResult:
    """Decay time of an impulse response over any evaluation range.

    The reverberation time of :func:`room_parameters` for the ranges other
    standards evaluate: the 5 dB to 15 dB of a structural reverberation time
    (ISO 10848-1:2017, 7.3.4), the -5 dB to -20 dB of a scattering
    measurement (ISO 17497-1:2004, 7.5), the first 10 dB or 15 dB of a decay.
    ``(-5.0, -25.0)`` is T20, ``(-5.0, -35.0)`` T30 and ``(0.0, -10.0)`` the
    early decay time, and each returns what :func:`room_parameters` does.

    A range that starts below 0 dB is fitted on the backward integral of the
    squared band signal (ISO 3382-1:2009, 5.3.3), from the first sample at or
    below its upper level to the first at or below its lower level. A range
    that starts at 0 dB is fitted on the curve of the response windowed
    before it is filtered (A.3.5), from the start of the direct sound to the
    first sample at or below its lower level, as the early decay time is
    (A.2.2). The time is extrapolated to a 60 dB decay in both cases. A
    response that holds no decay to read is read as :func:`room_parameters`
    reads it: no decay time where it holds none, and none within 10 dB of
    what a later sound holds or of the decay a record that stops lacks. A
    band shown to hold a later sound, or to rise to the level its record ends at
    over its background, is read as the record cut before it, up to
    ``integration_limit`` where one is given.

    ISO 17497-1:2004, 7.5 asks to "set the integration limit at -30 dB". The
    clause does not say what the limit is counted from; this function counts
    it along the line fitted to the squared band response, from the level of
    that line at the start of the direct sound, whatever the band. The
    integration stops where the line has fallen that far, which for -30 dB
    on a decay of one slope is half the decay time of the line after the
    direct sound, and no tail is added, when that comes before the noise. On
    a decay of two slopes, whose line is drawn again, the level is counted
    from the first line and reached on the one that falls to it later. The
    curve of a band analysed
    with the time-reversal technique has its 0 dB before the direct sound,
    so on that curve the limit lies deeper than the figure given: 4.2 dB
    deeper at B T = 16, 2.1 dB at B T = 32 and 1.1 dB at B T = 64, measured
    on a damped mode at the centre of an octave and of a one-third octave.

    :param ir: Measured impulse response (1D). Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels.
        An :class:`~phonometry.room.ImpulseResponseResult` that carries its
        reference, as :func:`phonometry.room.impulse_response` returns it, is
        read band by band only as far as its recording holds what the
        reference played in that band, and its broadband response only as far
        as the recording runs after the reference (ISO 18233:2006, B.2 and
        B.5); hand the result itself. An array, a slice or a file is read
        as any measured response, on into the tail of the deconvolution where
        no band shows its noise fall at once: a cut at
        ``len(recorded) - len(reference) + 1`` is right only where the silence
        after the sweep holds the whole decay.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param limits: ``(f_min, f_max)`` band-centre limits in Hz; default
        octave bands 125 Hz to 4 kHz. ``None`` analyses the broadband
        response as a single band (``frequencies`` is then ``None``).
    :param fraction: Bandwidth fraction (1 = octave, 3 = one-third
        octave). Default 1.
    :param evaluation_range: The two levels the fit starts and ends at, in
        dB re the start of the decay curve, the higher one first as the
        standards print a range: ``(-5.0, -25.0)`` by default. The first is
        0 dB or below and the second below the first.
    :param integration_limit: Level, in dB below the fitted decay line at the
        start of the direct sound, at which the backward integration stops
        with no tail added; negative and below the lower level of
        ``evaluation_range``. On a decay of two slopes the level is counted
        from the line of the first slope at the direct sound, and the
        integration stops where the later of the two lines falls to it; a
        limit the band reaches only under its noise leaves the truncation to
        the noise. What the band met, a noise or its own decay, is told with no
        limit, and the limit then stops that reading of it. ``None`` (default)
        truncates at the noise and compensates the tail (ISO 3382-1:2009,
        5.3.3). A response that ends in separate arrivals is integrated whole
        with or without it, as :func:`room_parameters` says: there is no decay
        line to stop under.
    :param decay_filtering: How each band is filtered: ``"time_reversed"``
        (default), one pass of the filter over the response reversed in time
        (ISO 3382-1:2009, 4.2.2.3; ISO 10848-1:2017, 7.3.5), or
        ``"forward"``, the traditional analysis, reliable for B T > 16. The
        time-reversed analysis is reliable for B T > 4 over a range that
        starts at -5 dB or below and spans 20 dB or more, and in bands no
        wider than a one-third octave over one that starts at -5 dB or below
        and spans 10 dB or more; over any other range it needs B T > 16 as
        well (see :attr:`DecayTimeResult.valid`).
    :param onset_time_s: Start of the direct sound, in seconds from the first
        sample of the record. ``None`` finds it: the first sample of the
        squared broadband response within 20 dB of its maximum.
    :return: :class:`DecayTimeResult` with one entry per band; its
        ``early_decay_span`` is set for a range that starts at 0 dB.
    :raises TypeError: if ``integration_limit`` or ``onset_time_s`` is not a
        single number, ``evaluation_range`` is not a pair of numbers, or
        ``decay_filtering`` is not a text.
    :raises ValueError: if the response is not one-dimensional or is silent,
        ``limits`` leaves no band below the Nyquist frequency,
        ``evaluation_range`` does not run downwards from 0 dB or below,
        ``integration_limit`` is not below it, ``decay_filtering`` is not one
        of its options, or ``onset_time_s`` falls outside the record.
    :warns RoomAcousticsWarning: when the start of the direct sound was
        searched for and the maximum of the response is less than 35 dB above
        the noise before it; when the record holds no background before its
        direct sound and an offset was taken off it that would move the energy
        of a band by more than 0.5 dB; when a band cannot resolve its decay time over
        a range that starts below 0 dB (ISO 3382-2:2008, 7.3); when the
        response holds no decay to read, with the cause, or a band's own
        range, or the T20 and T30 ranges, holds a steady sound that stops,
        as :func:`room_parameters` reads them; when a band is shown to hold a
        later sound, or to rise to the level its record ends at over its
        background, and is read as the record cut before it reads it; when
        digital silence follows a record that ends over its background, and a
        band rises to the level it ends at, has a decay line that met it or is read
        up to a background it met before, with an integration limit or none; when
        the record ends under the
        background its decay met, with where every band is read to end; for a
        response deconvolved from a recording, when its broadband decay time
        or every band's is not read, as :func:`room_parameters` warns; when
        the time over a range that starts at 0 dB is withheld (NaN) because the
        cut at the start of the window delivers more than half of what the band
        holds of the response, or the cut at each sample of most of its span
        more than half of what the band holds from there on
        (ISO 3382-1:2009, A.3.4).
    """
    upper, lower = _evaluation_range(evaluation_range)
    if integration_limit is not None:
        limit = require_finite(integration_limit, "integration_limit")
        if limit >= lower:
            msg = (
                "'integration_limit' must lie below the lower level of "
                f"'evaluation_range' ({lower:g} dB); got {limit:g} dB."
            )
            raise ValueError(msg)
    early = upper >= 0.0
    with advisories_held():
        record = _record(ir, fs, limits, fraction, decay_filtering, onset_time_s)
        values = record.of_each_band(
            lambda index: _decay_time_of_band(
                record, index, (upper, lower), integration_limit
            )
        )
        columns = [np.array(values[:, k]) for k in range(values.shape[1])]
        times, dynamic_range, truncation_level, bandwidth, nonlinearity = columns[:5]
        span, decay_range, bounded = columns[5:]
        result = DecayTimeResult(
            frequencies=record.frequencies,
            times=times,
            evaluation_range=(upper, lower),
            dynamic_range=dynamic_range,
            truncation_level=truncation_level,
            bandwidth=bandwidth,
            nonlinearity=nonlinearity,
            decay_filtering="time_reversed" if record.time_reversed else "forward",
            early_decay_span=span if early else None,
            decay_range=decay_range,
            decay_range_is_lower_bound=bounded > 0.0,
        )
        record.warn_onset()
        record.warn_offset(range(record.n_bands))
        if not early:
            record.warn_unresolved("The decay time", times, bandwidth, (upper, lower))
        record.warn_no_decay_held()
        record.warn_before_silence(_of_the_curve(early=early))
        record.warn_window_cuts()
        record.warn_recorded(np.isfinite(times), "decay time")
    return result


#: Bandwidth of a fractional-octave filter as a fraction of its mid-band
#: frequency, for the uncertainty of ISO 3382-1:2009, 7.1: "For an octave
#: filter, B = 0,71 f_c, and for one-third-octave filter, B = 0,23 f_c".
#:
#: These are the printed working values, not filter design values. The exact
#: IEC 61260 band-edge widths are 2^(1/2) - 2^(-1/2) = 0.7071 and
#: 2^(1/6) - 2^(-1/6) = 0.2316, so the printed pair is each of those rounded
#: to two figures, 0.4 % and 0.7 % away. Since sigma follows the square root
#: of B, that is at most 0.4 % on the answer.
FILTER_BANDWIDTH_FRACTION = BANDWIDTH_PER_CENTRE_FREQUENCY

#: The coefficients ISO 3382-1:2009, Equations (4) and (5) print, keyed by the
#: evaluation range in dB they belong to: ``(prefactor, decay term)``.
#:
#: They are the D = 20 dB and D = 30 dB rows of the general form ISO
#: 3382-2:2008 prints as Equation (A.4), at its Table A.1 column for
#: gamma = T/T_det = 5, which ISO 3382-1 does not print: G = 88 % with
#: H = 1.90, and G = 55 % with H = 1.52.
DECAY_UNCERTAINTY_COEFFICIENTS = MappingProxyType(
    {20.0: (0.88, 1.90), 30.0: (0.55, 1.52)}
)

#: Decays per position the integrated impulse response method is worth
#: (ISO 3382-1:2009, 7.2). The theory says an infinite number, but the clause
#: puts the practical figure at ten and that is what an uncertainty is
#: computed with: the two differ by 7 % on sigma(T30) and 9 % on sigma(T20).
INTEGRATED_RESPONSE_DECAYS = 10

#: The bandwidth-time product ISO 3382-1:2009, Equation (6) asks a reliable
#: decay time to clear.
MIN_BANDWIDTH_TIME_PRODUCT = 16.0

#: The multiple of the averaging detector's own reverberation time that
#: Equation (7) asks a reliable decay time to clear.
MIN_DETECTOR_MULTIPLE = 2.0


@overload
def filter_bandwidth[S: RealScalar](
    center: S, fraction: int | np.integer[Any] = 1
) -> float: ...


@overload
def filter_bandwidth[V: RealValues](
    center: V, fraction: int | np.integer[Any] = 1
) -> NDArray[np.float64]: ...


@overload
def filter_bandwidth[A: NumericArrayLike](
    center: A, fraction: int | np.integer[Any] = 1
) -> float | NDArray[np.float64]: ...


def filter_bandwidth(
    center: NumericArrayLike, fraction: int | np.integer[Any] = 1
) -> float | NDArray[np.float64]:
    """Bandwidth of a fractional-octave filter (ISO 3382-1:2009, 7.1).

    The ``B`` of Equations (4) to (6), as the clause prints it: 0.71 times
    the mid-band frequency for an octave filter and 0.23 times it for a
    one-third-octave one. See :data:`FILTER_BANDWIDTH_FRACTION` for how
    those two figures sit against the exact IEC 61260 band edges.

    :param center: Mid-band frequency, in Hz.
    :param fraction: Bandwidth fraction: 1 for an octave filter, 3 for a
        one-third-octave one.
    :return: The bandwidth in Hz, in the shape of ``center``; a ``float`` for a number;
        an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If ``fraction`` is not one the clause prints a
        coefficient for, or a centre frequency is not positive and finite.
    :raises TypeError: if ``center`` holds a text or a value that is not a real number,
        or ``fraction`` is not a single number.
    """
    require_scalar(fraction, "fraction")
    if fraction not in FILTER_BANDWIDTH_FRACTION:
        msg = (
            f"ISO 3382-1:2009, 7.1 prints a bandwidth for the octave and "
            f"one-third-octave filters, so 'fraction' must be one of "
            f"{sorted(FILTER_BANDWIDTH_FRACTION)}; got {fraction!r}."
        )
        raise ValueError(msg)
    frequencies = real_array(center, "center")
    if not np.all(np.isfinite(frequencies)) or np.any(frequencies <= 0.0):
        msg = "'center' must be a positive, finite frequency in Hz."
        raise ValueError(msg)
    width = np.asarray(
        FILTER_BANDWIDTH_FRACTION[cast("int", fraction)] * frequencies, dtype=np.float64
    )
    return as_float_or_array(width, like=(center,))


def reverberation_time_standard_deviation(
    reverberation_time: NumericArrayLike,
    bandwidth: NumericArrayLike,
    *,
    evaluation_range: float = 30.0,
    decays: NumericArrayLike = INTEGRATED_RESPONSE_DECAYS,
    positions: NumericArrayLike = 1,
) -> float | NDArray[np.float64]:
    r"""Standard deviation of a measured reverberation time (7.1).

    ISO 3382-1:2009, Equations (4) and (5):

    .. math::

       \sigma(T_{20}) = 0.88\, T_{20} \sqrt{\frac{1 + 1.90/n}{N B T_{20}}},
       \qquad
       \sigma(T_{30}) = 0.55\, T_{30} \sqrt{\frac{1 + 1.52/n}{N B T_{30}}}

    The uncertainty is a property of the *excitation*, not of the room: the
    interrupted-noise method restarts a random process for every decay, and
    the clause quantifies how much of the answer that randomness owns. The
    integrated impulse response method is deterministic, and 7.2 values it at
    ten interrupted-noise decays per position rather than at the infinity the
    theory gives, which is what ``decays`` defaults to.

    Note that :math:`\sigma` grows as :math:`\sqrt{T}`, not as :math:`T`: the
    prefactor's :math:`T` and the :math:`T` under the radical leave one half
    power between them, so a long reverberation time is measured with a
    larger absolute uncertainty and a smaller relative one.

    :param reverberation_time: The measured decay time, in seconds.
    :param bandwidth: Bandwidth of the analysis filter, in Hz;
        :func:`filter_bandwidth` gives the clause's own figure for it.
    :param evaluation_range: The range the decay time was fitted over, in
        dB: 20 for :math:`T_{20}` or 30 for :math:`T_{30}`, the two the
        clause prints coefficients for.
    :param decays: Decays measured in each position, the ``n`` of the
        equations. Broadcast against the rest.
    :param positions: Independent measurement positions, the ``N``: source
        and receiver combinations, not receivers alone. Broadcast against
        the rest, so a sweep over survey sizes is one call.
    :return: The standard deviation in seconds; a ``float`` when the four arguments that
        broadcast are all numbers; an array of their broadcast shape when one is a
        sequence or an array, a zero-dimensional one included.
    :raises ValueError: If ``evaluation_range`` is not one the clause prints
        coefficients for, if ``decays`` or ``positions`` is below one, or if a
        reverberation time or bandwidth is not positive and finite. An
        infinite ``decays`` is taken: it is the limit 7.2 declines to use.
    :raises TypeError: if ``evaluation_range`` is not a single number, or ``bandwidth``,
        ``decays``, ``positions`` or ``reverberation_time`` holds a text or a value that
        is not a real number.
    """
    require_scalar(evaluation_range, "evaluation_range")
    key = float(evaluation_range)
    if key not in DECAY_UNCERTAINTY_COEFFICIENTS:
        msg = (
            f"ISO 3382-1:2009, 7.1 prints coefficients for the 20 dB and "
            f"30 dB evaluation ranges, so 'evaluation_range' must be one of "
            f"{sorted(DECAY_UNCERTAINTY_COEFFICIENTS)}; got "
            f"{evaluation_range!r}."
        )
        raise ValueError(msg)
    counted = real_array(decays, "decays")
    places = real_array(positions, "positions")
    if np.any(np.isnan(counted)) or np.any(counted < 1.0) or np.any(places < 1.0):
        msg = "'decays' and 'positions' count measurements, so both must be at least 1."
        raise ValueError(msg)
    times = real_array(reverberation_time, "reverberation_time")
    width = real_array(bandwidth, "bandwidth")
    finite = np.all(np.isfinite(times)) and np.all(np.isfinite(width))
    if not finite or np.any(times <= 0.0) or np.any(width <= 0.0):
        msg = "'reverberation_time' and 'bandwidth' must be positive and finite."
        raise ValueError(msg)
    prefactor, decay_term = DECAY_UNCERTAINTY_COEFFICIENTS[key]
    sigma = np.asarray(
        prefactor
        * times
        * np.sqrt((1.0 + decay_term / counted) / (places * width * times)),
        dtype=np.float64,
    )
    return as_float_or_array(
        sigma, like=(reverberation_time, bandwidth, decays, positions)
    )


@overload
def min_reliable_reverberation_time[S: RealScalar](
    bandwidth: S, detector_time: float = 0.0, *, time_reversed: bool = False
) -> float: ...


@overload
def min_reliable_reverberation_time[V: RealValues](
    bandwidth: V, detector_time: float = 0.0, *, time_reversed: bool = False
) -> NDArray[np.float64]: ...


@overload
def min_reliable_reverberation_time[A: NumericArrayLike](
    bandwidth: A, detector_time: float = 0.0, *, time_reversed: bool = False
) -> float | NDArray[np.float64]: ...


def min_reliable_reverberation_time(
    bandwidth: NumericArrayLike,
    detector_time: float = 0.0,
    *,
    time_reversed: bool = False,
) -> float | NDArray[np.float64]:
    r"""Shortest decay time an analysis can be trusted with (7.3).

    ISO 3382-1:2009, Equations (6) and (7) put two lower limits on a
    reverberation time measured by traditional forward analysis, and both
    are normative:

    .. math::

       B T > 16, \qquad T > 2\, T_\mathrm{det}

    The first is the filter's: a band of width ``B`` cannot resolve a decay
    faster than its own impulse response. The second is the averaging
    detector's, and it drops out when the analysis has no detector, which is
    the case for the backward integration of 5.3.3. This function returns the
    larger of the two, which is the limit that binds. Both relations are
    strict, so the value returned is a bound the decay time has to clear and
    not one it may equal: a room whose decay time is exactly this long is
    already outside what a forward analysis can be trusted with.

    ISO 3382-2:2008, 7.3 NOTE gives the limits of the time-reversal technique
    of ISO 3382-1:2009, 4.2.2.3, in which the response is reversed in time
    before it is filtered:

    .. math::

       B T > 4, \qquad T > T_\mathrm{det} / 4

    ``time_reversed=True`` returns that bound, which is the one that holds
    for the decay times of :func:`phonometry.room.room_parameters` with its
    default ``decay_filtering="time_reversed"``.

    :param bandwidth: Bandwidth of the analysis filter, in Hz;
        :func:`filter_bandwidth` gives the clause's own figure for it.
    :param detector_time: Reverberation time of the averaging detector, in
        seconds. Zero, the default, for an analysis with no detector.
    :param time_reversed: Return the limit of the time-reversal technique
        (ISO 3382-2:2008, 7.3 NOTE) and not that of the traditional forward
        analysis.
    :return: The exclusive lower bound on a reliable reverberation time, in seconds, of
        the shape of ``bandwidth``; a ``float`` for a number; an array for a sequence or
        an array, a zero-dimensional one included.
    :raises ValueError: If a bandwidth is not positive and finite, or the
        detector time is not a finite time of zero seconds or more.
    :raises TypeError: if ``detector_time`` is not a single number, or ``bandwidth``
        holds a text or a value that is not a real number.
    """
    width = real_array(bandwidth, "bandwidth")
    if not np.all(np.isfinite(width)) or np.any(width <= 0.0):
        msg = "'bandwidth' must be a positive, finite bandwidth in Hz."
        raise ValueError(msg)
    require_scalar(detector_time, "detector_time")
    if not math.isfinite(detector_time) or detector_time < 0.0:
        msg = "'detector_time' must be a finite time of zero seconds or more."
        raise ValueError(msg)
    product, multiple = MIN_BANDWIDTH_TIME_PRODUCT, MIN_DETECTOR_MULTIPLE
    if time_reversed:
        product = TIME_REVERSED_BANDWIDTH_TIME_PRODUCT
        multiple = _TIME_REVERSED_DETECTOR_MULTIPLE
    limit = np.asarray(
        np.maximum(product / width, multiple * detector_time), dtype=np.float64
    )
    return as_float_or_array(limit, like=(bandwidth,))
