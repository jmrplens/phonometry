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
provide similar results may be used"). The line is asked to be drawn "through
a representative part of the squared impulse response": where the band holds
more than twice what its line does where the two meet the noise, as on a
decay of two slopes, the line is drawn again through the slower part
(:func:`_representative_line`).

**A constant offset of the background**, the DC a microphone or an
interface adds, is a step where a reversed filter starts: the filter starts
from rest on the last sample of the record. In the 100 Hz one-third octave,
with the offset 40 dB under the peak, the response of the filter to that
step stands 12 dB under the maximum of the band at the end of the record,
past :data:`END_GUARD_BANDWIDTHS`; the noise of the last tenth reads 14 dB
high, the line fitted to the decay never crosses it, and the tail C
continues a line of T = 231 s that holds 47 % of the energy. A record that
ends in its background (:attr:`GivenRecord.ends_in_its_background`), with nothing of its
own in its last tenth over the offset, has the mean of that last tenth taken
from every sample whose energy is measured (:func:`background_offset`). A
record that ends in sound is left as it is: the mean of its end is sound,
not offset. One cut at its direct sound, with no background before it, has the
constant it ends on taken off where its end alone shows one
(:attr:`GivenRecord.offset_at_its_end`). The tests that read the record itself,
where it ends, where its sound starts and whether a stretch is digital silence,
read it as it was given.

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
background (:func:`_meets_its_background`). A window laid over a measured
response ends over the background held before its direct sound, and a later sound
over the end of a record does too: a band of such a record is read as the cut
record or up to its own noise where the record shows that it ends in something
else (:func:`analyse_band`). The decay times are still read
from the truncated integral, and the early decay time from the compensated
curve wherever no noise was found.

**A record that holds no decay to read**, or not only one, is told by its
broadband response, once for all its bands (:func:`record_verdict`): ISO
3382-1:2009, 3.1 defines the decay curve after the source has stopped, and
4.2.2.3 asks the record to end in the background that follows the decay. A
steady sound that stops, whose curve keeps its level and then falls, and
separate arrivals with no decay between them read no decay time in any band.
One sound that falls within the smoothing window and keeps its rate is a
decay as short as that, and the reflections of a response computed from
image sources, heard over a background, are no steady sound, nor a decay
that stops while more of them follow.
A sound that starts again after the decay has met its background, and a
decay that stops above its background, read decay times only 10 dB clear of
what the later sound holds or of the decay the record lacks; the second is
read as a record that ends where its sound stops. A band whose own decay meets a
background of its own is read up to where that background falls, whatever the
broadband response does after it (:func:`_ends_where_its_background_falls`), and
one that does not show that fall to where the other bands show it together
(:class:`_BandsTogether`).
The direct sound of a
hall, which rings through its measuring chain into the background, or up
to the first reflections, before they arrive, is no decay before the one
that follows it, and the gap between them no steady sound: they are one
response. It is told from a decay in the octave at 1 kHz, where the chain
does not ring and it is an arrival, or, where a source or a microphone rings
there, in the octaves at 500 Hz, 2 kHz and 4 kHz (:func:`_is_direct_sound`); arrivals
that only follow one another, each with what it rings, are no decay
either. The first reflections of a room arrive within a ninth of its
reverberation time, and a decay that starts later than its own
reverberation time after an earlier arrival is no reverberation of it
(:func:`_within_its_time`), whether what sounds before it has met the
background by then or not: the record sounds again there. C, D and Ts are
then the record's own integrals, nothing extrapolated past its end but the
tail of a record that stops, except in a band that meets its background
before the record sounds again, which is read up to its t1 as 5.3.3 reads a
decay and leaves the later sound out, and in a band shown to hold that sound,
because it ends in it or shows no decay line for it, which is read as the
record cut before it reads it (:func:`analyse_band`). Each band also asks
itself whether its own T20 or T30 range is a steady sound that stops
(:func:`holds_steady_sound`), and adds a tail only where it still follows its
line where the record ends (:func:`_truncate`). A band that sounds again while it still decays, before
it meets its background, has no t1 of 5.3.3 before that sound, and reads no
decay time within 10 dB of all it holds from where it falls lowest before it
(:func:`_band_sounds_again`).

**The early curve** follows A.3.4 and A.3.5: "time-window the broadband
impulse response before any filtering". The energy a band filter delivers
when it is fed the broadband response from sample j on is
:math:`\lVert g * (x\,1_{m \ge j})\rVert^2`, with g the impulse response of
the filter. Written with the autocorrelation r of g it is a running sum of the
increments

.. math::

   e[m] = x[m] \sum_{u \ge 0} K[u]\, x[m + u], \qquad
   K[0] = r[0],\; K[u] = 2\, r[u]

so one convolution gives the curve for every j. The early decay time and the
late energy of a clarity index are read from it; the early energy of a
clarity index is the energy of the window itself, cut and filtered alone
(:func:`window_energy`). What the cut at each sample delivers of itself, which
a band that holds little beside the rest of the response is made of, is read
from the same increments
(:class:`phonometry.room._window_cuts.WindowCuts`).

**The centre time** has no early or late component to window: Equation
(A.13) is "the time of the centre of gravity of the squared impulse
response", and the band's is read with no filter delay in it. A.3.4 says why
there would be one: "Filters create signal delays". With x the record, every
sample before the integrals from t = 0 set to zero, and r taken on both
sides,

.. math::

   c[m] = x[m] \sum_{u} r[u]\, x[m + u], \qquad
   T_s = \frac{\sum t_m\, c[m]}{\sum c[m]}

(:func:`centre_increments`). Two identities hold for any filter. The sum of c
is :math:`\lVert g * x\rVert^2`, the energy of the band. Its first moment is
that of the squared band signal filtered with the modulus of the filter's
response and no phase, which is the half-sum of the first moments of the band
filtered forward and of the band filtered in reverse: the delay of one pass is
the advance of the other. An isolated impulse at t = 0 reads 0 in every band,
and two equal impulses read half their distance, whatever their answers do to
each other in the filter. The area under the early curve is no such moment:
it counts every two samples at the time of the first and not midway between
them, which tells where two arrivals overlap in the filter or the band is
weak beside its neighbours.

Both increments of a band are products of the record with itself convolved, and
both come from one transform of the record, which the bands of about the same
width share (:class:`BandIncrements`).

The standards print no worked example of this chain. It is anchored in closed
form: a damped mode at the centre of a band, a pair of impulses, an
exponential decay.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field, replace
from functools import cached_property
from typing import TYPE_CHECKING, Literal, NamedTuple, Self, cast

import numpy as np
from scipy import fft, optimize, signal, special

from .._internal.boundary import settled, settled_net_share, settled_ratio
from .._internal.frozen import read_only
from .._internal.validation import exactly_nonzero
from ._offset import constant_at_the_end
from ._shared import (
    MIN_LINE_FIT_POINTS,
    MIN_SILENCE_SAMPLES,
    NO_DECAY_SLOPE_DB_PER_S,
    NOISE_TAIL_FRACTION,
    TRUST_MARGIN_DB,
    ArrayCache,
    BandBank,
    single_band,
)
from ._window_cuts import WindowCuts, window_cuts

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from numpy.typing import NDArray

#: The reverberation time of a room over the longest gap after its direct
#: sound, before its first reflections arrive (:func:`_within_its_time`): a
#: band that falls lowest within that gap falls into it, not to the end of
#: its decay.
_REVERBERATION_OVER_GAP = 9.0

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
#: sound (:attr:`GivenRecord.ends_in_its_background`).
_BACKGROUND_OVER_TAIL_DB = 10.0

#: The same margin as a ratio of powers, for what a record holds about its
#: constant offset (:class:`_AboutItsOffset`).
_BACKGROUND_OVER_TAIL_RATIO: float = 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)

#: Decibels under the whole energy of a band at which the tail cut off at its
#: noise must lie for that noise to be believed in a record that digital
#: silence follows and that holds no background before its sound to compare
#: its end with. The 30 dB of decay ISO 3382-1:2009, A.2.1 asks an integral
#: to reach.
_BELIEVED_TAIL_DB = -30.0

#: How many times over its background the level a band ends at must be shown
#: to stand for that level to be a sound of its own, where the band has no
#: decay line (:func:`shown_over`). The level is the sum of that sound and of
#: the noise. Taken off every sample it takes the sound with it, and left in
#: it leaves the noise: the first errs by more where the sound is the stronger
#: of the two, over twice the background.
_OWN_SOUND_OVER_BACKGROUND = 2.0

#: Confidence with which it must be shown, on the scatter that two mean powers
#: of the same noise have for the lengths they are read over.
_OWN_SOUND_CONFIDENCE = 0.99

#: Confidence with which a band with no decay line must be shown to have gone
#: flat before its end to be no decay there (:func:`_has_gone_flat`). A decay
#: of few reflections bends as much by chance as one that has met a background
#: at a lower confidence, and at a higher one few that have are told.
_GONE_FLAT_CONFIDENCE = 0.95

#: Degrees of freedom, twice the bandwidth times the length, a band must hold
#: before the direct sound for the level there to be taken as its background.
#: Under 2 the tapered stretch does not resolve the band, and under 4 the
#: level of a measured background, which wanders, is not held by it.
_MIN_BACKGROUND_DOF = 4.0

#: Degrees of freedom of the least a band can hold: one sample of its
#: envelope, which has a level and a phase.
_ONE_ENVELOPE_SAMPLE_DOF = 2.0

#: Times a record that sounds again is cut at its later sound, at most, to
#: find the first of them (:func:`record_verdict`).
_MAX_LATER_SOUNDS = 8

#: What shows that a band holds the later sound of its record
#: (:class:`LaterSound`).
LaterWitness = Literal["ends", "holds", "rises"]

#: What shows that the level the line of a band met is the band's own decay
#: (:func:`_own_level`); empty where nothing does.
OwnLevel = Literal["", "falls", "record", "arrivals"]

#: Which level the line of a band met in a record that ends over its background
#: and that digital silence follows (:func:`_level_before_silence`).
SilencedLevel = Literal["", "under", "before", "end"]

#: Whether a record was cut from another one where a band of it is read to end,
#: and whether digital silence followed that one (:func:`analyse_band`).
CutFrom = Literal["", "record", "silence"]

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

#: A 5.3.3 line is no representative part of the response where it meets the
#: noise when the band holds, from t0 to where the line has fallen 10 dB under
#: the noise, more than this many times the energy the line holds there. A
#: straight decay over a steady noise holds as much as its line.
_OVER_ITS_LINE = 2.0

#: A line drawn again has settled when it lies within this many decibels of
#: the line it was drawn from, at its own t1 and at its own t0: a tenth of the
#: 10 dB between them.
_SETTLED_WITHIN_DB = 1.0

#: A band whose noise steps down is told from a slower part by three measures
#: of what it holds from the t1 of its first line on, taken together
#: (:func:`_stops_as_a_level`), and keeps its first line, also where it is not
#: read to the step (:func:`_background_falls`): two levels leave less than
#: this share of the squared level the line drawn again leaves,
_STEP_OVER_LINE = 0.6

#: the second lies more than this many decibels under the first,
_STEP_DB = 5.0

#: and up to it the band falls at less than this share of the rate of the line.
_LEVEL_FALL_OVER_LINE = 0.4

#: Cells the two are held against the band on, at most and at least, and the
#: cells the fall up to the step is read from, at least.
_STEP_CELLS = 64
_MIN_STEP_CELLS = 8
_MIN_LEVEL_CELLS = 4

#: A level a band held after its decay is taken to fall where what follows it
#: lies this many decibels or more under it, read from the peak of the band on
#: (:func:`_background_falls`). Read from where the first line stands 10 dB
#: over the noise, where the decay is no longer in the cells, :data:`_STEP_DB`
#: are enough.
_LEVEL_FALL_DB = 10.0

#: Read from the peak, the level drifts by no more than this over its cells.
_LEVEL_DRIFT_DB = 3.0

#: Read from the peak, the level stands this far under it, the least decay
#: range a decay time is read over (ISO 3382-1:2009, 4.2.1), or its cells
#: scatter no more than noise of the band's width does, or the band goes on to
#: what the arithmetic of a deconvolution leaves (:data:`_ARITHMETIC_UNDER_PEAK_DB`).
_LEVEL_UNDER_PEAK_DB = 35.0

#: What lies this many decibels under the peak of a smoothed response is taken for
#: what the arithmetic of a computation left there. The 24 bits of a converter span
#: 138.5 dB from one step to full scale; a filtered band holds only its share of their
#: rounding, and those of a file of 24 bits can end some decibels lower, 140 dB to
#: 144 dB under their peak in eight responses of the MIT survey. A computation goes on
#: further down: after the last impulse of a system deconvolved without noise the
#: residue lies 150 dB and more under the peak and falls, and the octaves of a linear
#: deconvolution of a sweep from 1 kHz up end some 145 dB to 250 dB under theirs once
#: the recording holds nothing of what the sweep played in them. It decides what a
#: record or a band is asked, and is taken off nothing.
_ARITHMETIC_UNDER_PEAK_DB = 140.0

#: The background of a record is taken to fall at once in several bands where this
#: share of the bands read together, and two at least, show it to.
_BANDS_THAT_FALL = 1.0 / 3.0

#: Falls no further than this from the middle one, in seconds, are one: the time of
#: a fall at once is read within some milliseconds in the octaves from 500 Hz up, and
#: that of a noise that fades over half a second further apart.
_ONE_FALL_S = 0.040

#: A band that shows no fall is read to the one the others show where it loses this many
#: decibels there over what a decay would (:func:`_loses_more_than_a_decay`).
_SHARED_FALL_DB = 3.0

#: And is shown to with this confidence. The time is known from the other bands, so that
#: each fall is asked of it once: less is asked than of one looked for along the band.
_SHARED_FALL_CONFIDENCE = 0.95

#: The levels compared are those of stretches of this many tenths of the band up to the
#: fall: two of them before it and one after.
_SHARED_FALL_TENTHS = 2

#: At how many places a band is asked whether it can hold a fall, before the others are
#: read for one.
_SHARED_FALL_PLACES = 256

#: The readings of the other bands are kept for their turn up to this many bytes.
_BYTES_OF_BANDS_HELD = 64 * 2**20

#: Variance of a least-squares line through k levels where it is continued k
#: cells past their middle, over that of their mean: 1 for the mean and 12 for
#: the slope.
_CONTINUED_LINE_VARIANCE = 13.0

#: Lines drawn at most from one 5.3.3 line: the first, and the five
#: iterations Lundeby et al. (1995) allow.
_MAX_LINES_DRAWN = 6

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

#: The early decay time is read down to this level under the start of its
#: curve (ISO 3382-1:2009, A.2.2), in dB.
_EDT_LOWER_DB = -10.0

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

#: A band whose early curve is truncated less than this many decibels under
#: its energy (:attr:`EarlyCurve.truncation_level` above minus this) has C50,
#: C80, D50 and Ts read without the tail C of ISO 3382-1:2009, 5.3.3,
#: Equation (3): from its samples up to t1, or to the end of the record, the
#: noise taken off as before. The line starts
#: :data:`_LINE_START_BELOW_PEAK_DB` under the smoothed peak and 5.3.3 reads
#: the rate of C over the :data:`_LATE_RATE_SPAN_DB` above t1, so a band cut
#: sooner holds too little to read the two apart, and the tail extrapolated
#: from them outweighs what was measured. The 1 kHz octave of a 1 s decay cut
#: 0.3 s after its direct sound, 8 dB down, read C80 1.26 dB and Ts 138 ms
#: with the tail, for the 3.28 dB and 71 ms of the whole record, and reads
#: 3.49 dB and 66 ms without it. G, L_pE and L_J are integrals of the same
#: curve and are read the same way (:func:`tail_outweighs`). Decay times and
#: the early decay time keep the tail.
_TAIL_READ_BELOW_DB = _LINE_START_BELOW_PEAK_DB + _LATE_RATE_SPAN_DB

#: A band with no decay line lies in its noise only where it meets that noise
#: within this share of what it holds from the start of its integrals on: a
#: band that meets it later has too little after the meeting to show that
#: what it ends at is a level and not the end of its own decay.
_BURIED_MEETING_SHARE = 0.5

#: Cells the second half of such a band is read in to show it keeps its
#: level: enough for a line through their levels to have a standard error,
#: few enough that each holds the many samples a mean power needs.
_LEVEL_CELLS = 20

#: Standard errors of the slope the fall of that line is held within, both
#: ways: a band whose second half rises is no more level than one that falls.
_LEVEL_STANDARD_ERRORS = 2.0

#: Decibels a band must fall after the point where its decay line met the level
#: the record ends at for that level to be read as its own decay
#: (:func:`_own_level`), and the most its second half may be shown to move for
#: that level to be a steady one. At t1 the decay and the noise it meets hold the
#: same power, so a band that met a noise stands 3 dB over it there and falls
#: those 3 dB to it.
_OWN_DECAY_FALL_DB = 10.0 * math.log10(_OWN_SOUND_OVER_BACKGROUND)

#: The fewest tenths a band must hold for the lowest of its tenth-long stretches
#: to be told from the one it ends on (:meth:`_BandReader.rises_from`).
_MIN_TENTHS_OF_A_RISE = 3

#: Where the early part of C80 ends, in seconds from the direct sound
#: (ISO 3382-1:2009, A.2.3).
_C80_LIMIT_S = 0.080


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
        noise power where the record reaches it or, with no decay line, ends
        in it and so does the band (:func:`_holds_its_own_sound`), otherwise
        zero.
    :ivar tail_energy: The constant C of Equation (3).
    :ivar line_power: Power of the decay line at ``stop``.
    :ivar decay_constant: Rate of the tail, in 1/s; NaN when no decay line
        could be fitted.
    :ivar dynamic_range: Maximum of the squared band signal over the noise,
        in dB.
    :ivar truncation_level: Level of C under the whole energy, in dB;
        ``+inf`` when no line could be fitted, ``-inf`` when the integration
        was stopped at a limit and nothing was added. For a band that no
        longer follows its line where the record ends, and so adds no C, the
        level of the C it does not add under the whole energy and that C:
        the decay the record lacks after its end. For a band integrated
        whole, the level under the whole energy of what the band holds from
        the start of the last tenth of the record on, which a decay time
        keeps clear of as it keeps clear of C. For a record whose broadband
        response holds no decay to read (:func:`record_verdict`), the level
        its verdict sets: ``+inf`` for a steady sound or separate arrivals,
        and for a sound that stops above its background or sounds again
        after its decay, the higher of C and the level of the decay the
        record lacks or of the energy the later sounds hold; ``+inf`` where
        a band that sounds again shows no decay line before the later sound
        (:meth:`_Band.line_before`). For a band that sounds again while it still
        decays, at least :attr:`sounds_again_level`. For a band read as the
        record cut at its first later sound (:attr:`BandDecay.later`), the
        higher of the level that record gives it and that of what it holds
        after the cut.
    :ivar whole: Whether the band was integrated whole, with no noise
        estimate, no truncation and no tail (:func:`integrate`): the record
        ends in separate arrivals (:func:`ends_in_arrivals`), or digital
        silence follows the point at which its band was said to meet its
        noise.
    :ivar sounds_again: For a band that sounds again while it still decays,
        before it meets its background (:func:`_band_sounds_again`), the
        seconds from the direct sound at which it falls lowest before it
        does; NaN otherwise.
    :ivar sounds_again_level: The level under the whole energy, in dB, of
        what the band holds from that point on, which its decay times keep
        10 dB clear of; ``-inf`` where it does not sound again.
    :ivar lacking: For a band that no longer follows its line where the
        record ends, and so adds no C, the energy of the C it does not add:
        the decay the record lacks after ``stop``; zero otherwise.
    :ivar continued_power: For a band of a record that sounds again after
        its decay (:func:`_continued_decay`), which follows the 5.3.3 line
        it holds before the later sound from its maximum down to 10 dB over
        its noise, the power of that line where the later sound starts; zero
        otherwise. Its own decay, continued past that point, is no part of
        the later sound its decay times keep clear of.
    :ivar continued_constant: The rate of that line, in 1/s; NaN where
        ``continued_power`` is zero.
    :ivar floor_noise: For a band of a record with no single decay that ends
        in a sound of its own where the record ends in its background
        (:func:`_holds_its_own_sound`), and so had nothing taken off its
        integral, the noise power per sample that its later floor still
        takes off the later sounds (:meth:`with_floor_of`); zero otherwise.
    :ivar meeting: For a band of one decay with no decay line, the sample at
        which its smoothed square first meets its noise after its maximum
        (:func:`_meets_background`), counted as ``stop`` is; ``None`` where
        it does not, and for every other band. The band is read as lying in
        its noise from there only where the record shows it does
        (:func:`_lies_in_its_noise`).
    :ivar last_tenth: For a band of a record read as one decay, the power per
        sample it holds over the last tenth of what is integrated, its decay
        there included: the most its background noise can be. It is
        ``noise``, except in a band whose line was drawn down to a stop short
        of the record with no noise to keep clear of (:func:`integrate`);
        zero otherwise.
    :ivar first_crossing: The sample at which the line fitted from 5 dB under the
        maximum of the band meets its noise, counted as ``stop`` is, where the
        band is cut with a line drawn again after it
        (:func:`_representative_line`); ``None`` everywhere else, where
        ``stop`` is that sample.
    :ivar unmet: For a band whose line met a level shown to be its own decay,
        which is then read to its last sample with nothing taken off
        (:func:`_own_level`), what shows it: ``"falls"`` where the band is shown
        to fall after that point, ``"record"`` where its broadband response
        still decays where the record ends and the band falls by its best
        estimate, ``"arrivals"`` where the record holds separate arrivals.
        Empty for every other band.
    :ivar can_be_own: Whether the line of the band met a level that can be its own
        decay, and the integral takes it for noise all the same: it stands over what
        the band holds before its direct sound, in a record that ends over its
        background (:func:`_can_be_its_own`) or before a stop its reference sets
        (:func:`_over_its_background`), and nothing shows it to be that decay.
    :ivar silenced: For a band whose line met a level in a record that ends over
        its background and that digital silence follows
        (:func:`_level_before_silence`): ``"under"`` where that level lies 10 dB
        or more under the one the band ends at, a background met inside the
        record; ``"before"`` where it is the background the band held before the
        direct sound too; ``"end"`` where it is the one the band ends at and
        nothing shows it to be a background or the band's own decay. Empty for
        every other band.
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
    sounds_again: float = math.nan
    sounds_again_level: float = -math.inf
    lacking: float = 0.0
    continued_power: float = 0.0
    continued_constant: float = math.nan
    floor_noise: float = 0.0
    meeting: int | None = None
    last_tenth: float = 0.0
    first_crossing: int | None = None
    unmet: OwnLevel = ""
    can_be_own: bool = False
    silenced: SilencedLevel = ""

    def with_floor_of(self, held: Integration) -> Self:
        """This integral with nothing taken off, holding the floor of ``held``.

        What the decay times of the band keep clear of is still read on the
        integral with the noise of its last tenth taken off: its level is
        re-referred to the whole energy of this integral, and the same noise
        is taken off the later sounds (:attr:`floor_noise`). An infinite
        level stands as it is. Where the integral with the noise off holds no
        energy at its start there is no level to re-refer, and the one read
        on this integral stands.

        :param held: The integral of the same band with the noise of its last
            tenth taken off.
        :return: This integral, with the floor of ``held``.
        """
        level = self.truncation_level
        reduced, whole = float(held.energy[0]), float(self.energy[0])
        if not (holds_no_energy(reduced) or holds_no_energy(whole)):
            level = held.truncation_level
            if math.isfinite(level):
                level += 10.0 * math.log10(reduced / whole)
        return replace(
            self,
            truncation_level=level,
            continued_power=held.continued_power,
            continued_constant=held.continued_constant,
            floor_noise=held.noise_used,
        )

    def of_one_decay(self, last_tenth: float, meeting: int | None) -> Self:
        """The same integral, of a band read as one decay.

        :param last_tenth: Its :attr:`last_tenth`.
        :param meeting: Its :attr:`meeting`.
        """
        return replace(self, last_tenth=last_tenth, meeting=meeting)

    def before_silence(self, level: SilencedLevel) -> Self:
        """The same integral, of a band of a record that digital silence follows.

        :param level: Its :attr:`silenced`.
        """
        return replace(self, silenced=level)

    def met_as(self, unlimited: Integration) -> Self:
        """The same integral, its line said to have met what it did with no limit.

        :param unlimited: The integral of the same reading of the band with no
            integration limit, whose :attr:`unmet` and :attr:`silenced` it takes.
        """
        return replace(self, unmet=unlimited.unmet, silenced=unlimited.silenced)

    @property
    def met_a_background(self) -> bool:
        """Whether the band is shown to meet one before digital silence.

        Its energies are then read up to where it did, and are not those of every
        sample (``"under"`` and ``"before"`` of :attr:`silenced`).
        """
        return self.silenced in {"under", "before"}

    @property
    def seen(self) -> bool:
        """Whether the noise was taken off: the band meets or ends in it."""
        return self.noise_used > 0.0

    @property
    def ends_at(self) -> float:
        """The power per sample the band ends at, its own decay or not.

        ``noise``, but for a band whose line was drawn down to its last sample
        with no noise to keep clear of: that of its last tenth.
        """
        return self.last_tenth if self.last_tenth > 0.0 else self.noise

    @property
    def limited(self) -> bool:
        """Whether the integration stopped at an integration limit.

        A decay line continued by no C, where the band does not lack one
        (``lacking``) nor hold separate arrivals (``truncation_level`` of
        ``+inf``). The level its decay times keep clear of says nothing of
        it: a band that sounds again before the limit has a finite one.
        """
        return bool(
            not self.whole
            and math.isfinite(self.decay_constant)
            and holds_no_energy(self.tail_energy)
            and holds_no_energy(self.lacking)
            and not np.isposinf(self.truncation_level)
        )

    @property
    def tail_level(self) -> float:
        """Level of the tail C alone under the whole energy, in dB.

        ``-inf`` where nothing was added. Beside ``truncation_level`` it says
        what a record's verdict holds back: the two differ where the level
        of the decay a record lacks after it stops lies above its tail.
        """
        return _ratio_db(self.tail_energy, float(self.energy[0]))

    @property
    def background_tail(self) -> float:
        """The tail C of the highest background the band can have (Equation (3)).

        C itself in a band that meets its noise. In one that does not, C is
        that of the level the line has where the band was stopped, and the
        noise can lie over it: a line that would cross the noise inside the
        last tenth of the record, or in the samples left out for the filter,
        is carried on under it. What such a record shows of its noise is that
        it is no higher than all the band holds over that tenth
        (:attr:`last_tenth`), whose C is that power over the rate of the
        decay.
        """
        if self.seen or self.tail_energy <= 0.0:
            return self.tail_energy
        return max(self.tail_energy, self.last_tenth / self.decay_constant)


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
    :ivar centre_time: Centre of gravity of the squared response of the
        band, in seconds from the onset, tail included
        (:func:`centre_increments`). NaN where the band holds no energy
        over its noise, and in a curve built without the increments it is
        read from.
    :ivar truncation_level: Level of the tail under the whole energy, in dB;
        ``-inf`` when no tail was added. For a band integrated whole, at
        least the level of its last arrival alone under the whole energy,
        which an early decay time keeps clear of as the decay times of the
        backward integral do.
    :ivar floor: Level under the whole energy, in dB, that an early decay
        time keeps 10 dB clear of beside the tail: what the band holds from
        the start of the last tenth of the record on where no decay line was
        fitted (:func:`early_curve`), the level the verdict of a record
        that holds no decay to read sets, or what the curve holds from
        where a band that sounds again before it meets its background falls
        lowest before it does (:func:`analyse_band`); ``-inf`` where none
        applies.
    :ivar cuts: What the cuts of the window deliver by themselves into the
        band, on the curve the early decay time is read from
        (:meth:`BandIncrements.cuts`); ``None`` for the broadband response, which no
        filter spreads a cut in, and on the other curves.
    """

    energy: NDArray[np.float64]
    start: int
    stop: int
    onset: int
    noise_used: float
    centre_time: float
    truncation_level: float
    floor: float = -math.inf
    cuts: WindowCuts | None = None

    @property
    def last_tenth_level(self) -> float:
        """The level of what it holds from the start of its last tenth on, in dB.

        Of a curve that runs to the end of its record (:func:`_last_tenth_level`).
        """
        return _last_tenth_level(self.energy, self.stop - self.start)

    @property
    def read_floor(self) -> float:
        """The level an early decay time keeps 10 dB clear of: its tail or its floor."""
        return max(self.truncation_level, self.floor)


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
_TINY = float(np.finfo(np.float64).tiny)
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
    :return: Whether at least
        :data:`~phonometry.room._shared.MIN_SILENCE_SAMPLES` exact zeros
        follow the last sample that is not zero.
    """
    return size - live >= MIN_SILENCE_SAMPLES


#: Share of the energy a reference plays in a band that a recording must still
#: hold at a lag for that band of the response deconvolved from it to be read
#: there (:func:`recorded_stops`). Past the lag at which a recording stops
#: holding all of the reference, a linear deconvolution (ISO 18233:2006, B.5)
#: returns the response scaled by the share it still holds, and the noise by
#: the root of it: at nine tenths the noise of the band has lost 0.46 dB and
#: its signal at most 0.92 dB.
RECORDED_SHARE = 0.9

#: Level re the whole energy of a reference of what it plays after the sample
#: at which it is taken to end, in dB (:func:`reference_end`). Its last sample
#: that is not zero is no end: a reference recorded with the take (a loopback)
#: carries its own noise to its last sample, and would leave a recording one
#: lag that holds all of it.
REFERENCE_END_DB = -60.0


def reference_end(reference: NDArray[np.float64]) -> int:
    """Samples of a reference up to the one by which it has played.

    The first sample after which the reference plays less than
    :data:`REFERENCE_END_DB` of its whole energy, plus one.

    :param reference: The excitation the response was deconvolved with.
    :return: The sample count; zero for a reference of zeros.
    """
    live = reference[: live_length(reference)]
    if not live.size:
        return 0
    played = np.cumsum(live * live)
    share = 1.0 - 10.0 ** (REFERENCE_END_DB / 10.0)
    found = int(np.searchsorted(played, share * float(played[-1]))) + 1
    return min(found, live.size)


def recorded_stops(
    reference: NDArray[np.float64],
    n_recorded_samples: int,
    bank: BandBank | None,
    *,
    time_reversed: bool,
) -> tuple[int, tuple[int, ...]]:
    """How far a deconvolved response holds what its recording held.

    A linear deconvolution (ISO 18233:2006, B.5) of a recording of
    ``n_recorded_samples`` returns at each lag the response to the part of
    the reference the recording still holds there: whole up to the lag
    ``n_recorded_samples - M + 1`` of a reference that ends at sample ``M``
    (:func:`reference_end`), less of it after. The recording runs past the
    sweep until the reverberation has decayed under the noise floor, and of
    a long sweep the gap after it holds the reverberation at the highest
    frequencies alone, the lower ones having arrived while the sweep went on
    upwards (B.2). So a band of the response is read as far as the recording
    still holds :data:`RECORDED_SHARE` of the energy the reference plays in
    that band, which for a sweep is the lag at which the sweep has passed
    the band.

    :param reference: The excitation the response was deconvolved with.
    :param n_recorded_samples: Samples of the recording.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param time_reversed: Whether the bands are filtered with the
        time-reversal technique, which the reference is filtered with too.
    :return: The lag up to which the recording holds all of the reference,
        and the lag up to which it holds enough of each band; for the
        broadband response, the first one alone. A band in which the
        reference plays nothing is read to the end of the recording.
    """
    live = reference[: live_length(reference)]
    covered = n_recorded_samples - reference_end(reference) + 1
    if bank is None:
        return covered, (covered,)
    stops = []
    for index in range(bank.n_bands):
        band = bank.filter(index, live, reverse=time_reversed)
        played = np.cumsum(band * band)
        if not played.size or played[-1] <= 0.0:
            stops.append(n_recorded_samples)
            continue
        found = int(np.searchsorted(played, RECORDED_SHARE * float(played[-1]))) + 1
        stops.append(n_recorded_samples - min(found, live.size) + 1)
    return covered, tuple(stops)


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
    tail = samples_of_a_tenth(held)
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


@dataclass(frozen=True, eq=False)
class GivenRecord:
    """A record as it was given, and what is asked of it as a whole, once for all its bands.

    Each question is answered when it is first asked and kept with the record, so
    that its bands, the measures read from them and the warnings that name them
    share one answer. A part of the record is a record of its own
    (:meth:`cut_at`), whose answers are kept as well: every band cut at the same
    sample asks the same one. The answers are numbers; of the arrays a band is
    filtered from (:meth:`centred`), only those of the record and of the part asked
    for last are held, for every band can be cut at a sample of its own. Nothing
    outlives the analysis that made it.

    :ivar x: The record, cut at its live length (:func:`live_length`).
    :ivar fs: Sample rate in Hz.
    :ivar onset: Where the direct sound starts (:func:`broadband_onset`).
    :ivar of_one_band: Whether it is a part cut for one of its bands, the only one read
        on it.
    """

    x: NDArray[np.float64]
    fs: float
    onset: Onset
    of_one_band: bool = False
    _parts: dict[int, GivenRecord] = field(default_factory=dict, init=False, repr=False)
    _parts_of_one_band: dict[int, GivenRecord] = field(
        default_factory=dict, init=False, repr=False
    )
    _last_centred: dict[tuple[int, float], CentredRecord] = field(
        default_factory=dict, repr=False, compare=False
    )
    _last_centred_part: dict[tuple[int, float], CentredRecord] = field(
        default_factory=dict, repr=False, compare=False
    )
    _bands: dict[_HowRead, _BandsTogether] = field(
        default_factory=dict, init=False, repr=False
    )

    def cut_at(self, stop: int, *, of_one_band: bool = False) -> GivenRecord:
        """The record up to a sample, timed from the same direct sound.

        :param stop: One past the last sample kept.
        :param of_one_band: Whether one band alone is to be read on it. The part its
            bands are read on together is another, whichever is asked for first.
        :return: That part; this record where it ends there or before.
        """
        if stop >= self.x.size:
            return self
        parts = self._parts_of_one_band if of_one_band else self._parts
        if stop not in parts:
            # Its parts and theirs hold one centred record between them.
            held = self._last_centred_part
            parts[stop] = GivenRecord(
                self.x[:stop],
                self.fs,
                self.onset,
                of_one_band=of_one_band,
                _last_centred=held,
                _last_centred_part=held,
            )
        return parts[stop]

    def centred(self, offset: float) -> CentredRecord:
        """The record with the offset of its background taken off, one for its bands.

        Exact zeros put before a record cut at its direct sound stay zero: they never
        stood on its offset.

        :param offset: That offset (:func:`background_offset`).
        """
        asked = (self.x.size, offset)
        if asked not in self._last_centred:
            self._last_centred.clear()
            x = self.x - offset
            if not self.holds_background_before:
                x[: self._padding] = 0.0
            self._last_centred[asked] = CentredRecord(
                read_only(x), self.onset.start, offset
            )
        return self._last_centred[asked]

    def bands(self, how: _HowRead) -> _BandsTogether:
        """The bands of the record read one way, and where each is found to fall.

        The offset taken off is a part of how they are read, so what an offset would
        move, which is asked with it left in
        (:func:`phonometry.room._offset.moved_by_an_offset`), shares none of them.

        :param how: Which bands, and how they are read.
        """
        if how not in self._bands:
            self._bands[how] = _BandsTogether(how)
        return self._bands[how]

    @cached_property
    def _noise_before(self) -> float | None:
        """Mean power of the noise before the direct sound (:func:`_median_power`).

        Of the samples up to 1 ms before the onset, as :func:`broadband_onset`
        reads them; ``None`` where they hold none to read.
        """
        guard = round(ONSET_GUARD_S * self.fs)
        before = self.x[: max(self.onset.index - guard, 0)]
        return _median_power(before * before)

    @property
    def holds_background_before(self) -> bool:
        """Whether the record holds background noise before its direct sound to read.

        The samples up to 1 ms before the onset, exact zeros left out, as
        :attr:`ends_in_its_background` reads them: at least
        :data:`_MIN_PRE_ROLL_SAMPLES` of them.
        """
        return self._noise_before is not None

    @cached_property
    def ends_in_its_background(self) -> bool:
        """Whether the record ends at the level of the noise before its sound.

        The noise before the direct sound is estimated as :func:`broadband_onset`
        does, up to 1 ms before the onset, and compared with the mean power of
        the last tenth of the record. A record that ends within
        :data:`_BACKGROUND_OVER_TAIL_DB` of that noise, or under it, has decayed
        into a background that runs through all of it; one that ends above has
        not, and one with nothing before its sound does not say.
        """
        if self._noise_before is None:
            return False
        tail = self.x[-max(int(NOISE_TAIL_FRACTION * self.x.size), 1) :]
        ceiling = self._noise_before * 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
        return bool(float(np.mean(tail * tail)) <= ceiling)

    @cached_property
    def _padding(self) -> int:
        """How many exact zeros the record starts with, before its first sample."""
        return int(np.argmax(exactly_nonzero(self.x))) if self.x.size else 0

    @cached_property
    def offset_at_its_end(self) -> float:
        """The offset a record that holds no background before its sound ends on.

        Read from its end alone (:func:`phonometry.room._offset.constant_at_the_end`),
        from the direct sound on. In the ear the sound reaches last, and in a lateral
        record, the direct sound it is timed from is that of the other record, and exact
        zeros put between that and its own first sample are left out: they never stood on
        its offset (:meth:`centred`). ``0.0`` where the record holds a background before
        its direct sound, which says it better (:func:`background_offset`), where it
        shows no constant, and where its end reaches the level the start of the direct
        sound is found at, :data:`ONSET_BELOW_PEAK_DB` under the peak: whether a sound
        comes later in such a record cannot be told. Nor is any read in a lateral
        record that ends before the direct sound it is timed from.
        """
        held = self.x[max(self.onset.index, self._padding) :]
        if self.holds_background_before or held.size == 0:
            return 0.0
        end = float(np.max(np.abs(held[-samples_of_a_tenth(held.size) :])))
        peak = float(np.max(np.abs(self.x)))
        if end >= peak * 10.0 ** (-ONSET_BELOW_PEAK_DB / 20.0):
            return 0.0
        return constant_at_the_end(held, self.fs)

    @cached_property
    def about_its_offset(self) -> _AboutItsOffset | None:
        """The end of the record about the offset it stands on, if it stands on one."""
        return _AboutItsOffset.of(self.x, self.fs, self.onset)

    @cached_property
    def ends_over_its_background(self) -> bool:
        """Whether the record holds a background before its direct sound and ends over it.

        ISO 3382-1:2009, 4.2.2.3 asks for a recording time "sufficiently long to
        enable determination of the final background level following the decay".
        Such a record does not show that level: what it ends at is the response
        still decaying, a later sound or a louder background, and the record cannot
        tell which.

        A constant offset counts in both powers that comparison takes, and one that
        stands well over the noise of the record hides the level it ends at. Both are
        then taken about that offset instead (:attr:`_AboutItsOffset.runs_on`).
        """
        if not self.holds_background_before:
            return False
        if not self.ends_in_its_background:
            return True
        about = self.about_its_offset
        return about is not None and about.runs_on and about.ends_over_it

    @cached_property
    def ends_in_arrivals(self) -> bool:
        """Whether the record ends in separate arrivals (:func:`ends_in_arrivals`)."""
        return ends_in_arrivals(self.x, self.onset)


def background_offset(record: GivenRecord) -> float:
    """The constant offset of the background a record ends in.

    The mean of the last :data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`
    of the record when it ends in its background
    (:attr:`GivenRecord.ends_in_its_background`). A record that holds a background
    before its sound and ends over it has none taken, exactly ``0.0``. A
    record that ends in sound holds sound there, whose mean is no offset: a
    decay cut 80 ms after its direct sound, with the mean of its last tenth
    taken off, lost the early decay time of its 100 Hz one-third octave and
    moved C50 of its 50 Hz one by 1.8 dB. The mean of the whole record holds
    the sound too, and is no offset either.

    A record that holds no background before its sound has nothing to compare its
    end with. It has the constant it ends on taken off where its end alone shows one
    (:attr:`GivenRecord.offset_at_its_end`): that asks 0.2 s of it, and the offset of
    a shorter one stays. So does an offset within about 20 dB of the peak:
    :func:`broadband_onset` reads the raw record and can take the offset for the
    direct sound, and with the onset on the first samples the record holds no
    background before its sound to end in. An offset 20 dB under the peak of a
    decay with noise 45 dB under it stays; one 26 dB under it is taken off.

    The offset counts in the power :attr:`GivenRecord.ends_in_its_background` compares
    on both sides, and a sound that rides on it can pass that test: 50 ms
    of an offset of 0.01 before a 100 Hz tone of amplitude 0.1 decaying
    60 dB per second on that offset, cut 80 ms later, ends with a tone of
    0.043 rms over its offset, and the mean of its last tenth is 0.00045,
    the tone's mean and not the offset. So the last tenth must also hold no
    sound of its own besides the offset (:attr:`_AboutItsOffset.holds_only_it`);
    the same decay followed for 6 s, long enough to fall into its offset,
    gives the offset 0.0100.

    :param record: The record.
    :return: The offset to take from every sample whose energy is measured.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    if not record.holds_background_before:
        return record.offset_at_its_end
    if not record.ends_in_its_background:
        return 0.0
    tail = record.x[-samples_of_a_tenth(record.x.size) :]
    about = record.about_its_offset
    if about is None or not about.holds_only_it:
        return 0.0
    return float(np.mean(tail))


@dataclass(frozen=True)
class _AboutItsOffset:
    """The offset of a record, and the powers it holds about it before and after.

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

    :ivar offset: The offset.
    :ivar noise: The power of the noise about it before the direct sound.
    :ivar mean: The mean of the last tenth of the record.
    :ivar held: The power that tenth holds about the offset.
    """

    offset: float
    noise: float
    mean: float
    held: float

    @classmethod
    def of(cls, x: NDArray[np.float64], fs: float, onset: Onset) -> Self | None:
        """The offset of a record and what it holds about it.

        :param x: The record, cut at its live length (:func:`live_length`).
        :param fs: Sample rate in Hz.
        :param onset: Where the direct sound starts.
        :return: Them; ``None`` where nothing comes before the direct sound.
        """
        guard = round(ONSET_GUARD_S * fs)
        stretch = x[: max(onset.index - guard, 0)]
        before = stretch[exactly_nonzero(stretch)]
        if not before.size:
            return None
        offset = float(np.median(before))
        noise = max(
            float(np.median((before - offset) ** 2)) / _MEDIAN_OVER_MEAN_OF_SQUARE,
            _background_step(x, stretch) ** 2,
        )
        tail = x[-samples_of_a_tenth(x.size) :]
        held = float(np.mean((tail - offset) ** 2))
        return cls(offset, noise, float(np.mean(tail)), held)

    @property
    def holds_only_it(self) -> bool:
        """Whether the last tenth holds the offset and its noise and no sound.

        What it holds besides the offset is its power about that same offset: a
        decay still running there, and a mean of its own. It is the background's
        when it lies within :data:`_BACKGROUND_OVER_TAIL_DB` of the noise, the
        margin of :attr:`GivenRecord.ends_in_its_background` with the offset out of both
        sides, or at least that margin under the power of the offset: the mean of
        the last tenth then differs from the offset by no more than the root mean
        square of what it holds, a third of the offset, and taking it off still
        takes the offset 10 dB down.
        """
        return bool(
            self.held <= _BACKGROUND_OVER_TAIL_RATIO * self.noise
            or _BACKGROUND_OVER_TAIL_RATIO * self.held <= self.offset * self.offset
        )

    @property
    def runs_on(self) -> bool:
        """Whether the offset stands well over its noise and runs to the end.

        Its power is :data:`_BACKGROUND_OVER_TAIL_DB` or more over that of the
        noise about it, and over that of what the mean of the last tenth differs
        from it by. The second tells a constant of the record from the slow noise
        a few milliseconds before the direct sound hold: 33 of 2283 measured
        responses read an offset 10 dB to 15 dB over its noise in the 4 ms to 7 ms
        they hold there, and end about zero. ``False`` where there is no noise
        about it: the offset alone, as digital silence, is no background to end
        over.
        """
        apart = (self.mean - self.offset) ** 2
        least = _BACKGROUND_OVER_TAIL_RATIO * max(self.noise, apart)
        return self.noise > 0.0 and least <= self.offset * self.offset

    @property
    def ends_over_it(self) -> bool:
        """Whether the last tenth holds ten times the power of that noise."""
        return self.held > _BACKGROUND_OVER_TAIL_RATIO * self.noise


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


#: The kernels of the bands analysed last, up to 32 MB of them. Eight octaves at
#: 48 kHz hold 0.5 MB and 24 one-third octaves 4.8 MB; 31 one-third octaves from
#: 20 Hz at 192 kHz would hold 49 MB, and keep the 32 MB used last.
_BAND_KERNELS = ArrayCache(32_000_000)


def band_kernel(bank: BandBank, index: int) -> NDArray[np.float64]:
    """Kernel of the early curve of one band.

    The autocorrelation r of the band filter's impulse response, as
    ``K[0] = r[0]`` and ``K[u] = 2 r[u]``, over :data:`KERNEL_BANDWIDTHS`
    reciprocal bandwidths.

    It depends on the rate and the band and on nothing of the record, so it is
    computed once and kept for the analyses that follow (:data:`_BAND_KERNELS`).

    :param bank: The bands of the analysis.
    :param index: Which band.
    :return: The kernel, one value per lag from zero, read-only.
    """
    # A rate of single precision equals one of double and hashes as it, and does
    # not compute as it: the rate is told apart by how it is written.
    band = (
        repr(bank.fs),
        float(bank.fraction),
        float(bank.frequencies[index]),
        float(bank.bandwidths[index]),
    )
    return _BAND_KERNELS.get(band, lambda: _computed_kernel(bank, index))


def _computed_kernel(bank: BandBank, index: int) -> NDArray[np.float64]:
    """The kernel of :func:`band_kernel`, computed from the filter of the band."""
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


def centre_increments(
    x: NDArray[np.float64], kernel: NDArray[np.float64] | None, start: int
) -> NDArray[np.float64]:
    r"""Increments the centre time of a band is read from (Equation (A.13)).

    :math:`c[m] = x[m]\,(r \star x)[m]`, with r the autocorrelation of the
    impulse response g of the band filter, on both sides. Their sum is
    :math:`\lVert g * x\rVert^2`, the energy of the band. Their first moment
    is that of the squared band signal filtered with the modulus of the
    filter's response and no phase, and so the half-sum of the first moments
    of the band filtered forward and of the band filtered in reverse: no delay
    of the filter is left in it.

    :param x: The record, cut at its live length, with its background
        offset taken off (:func:`background_offset`).
    :param kernel: The band's kernel (:func:`band_kernel`), the one-sided
        autocorrelation with every lag but zero counted twice; or ``None``
        for the broadband response, whose increments are its squared samples.
    :param start: First sample of the integrals from t = 0. What comes before
        it is set to zero before the filter, so that none of it enters the
        band.
    :return: One increment per sample of ``x``, zero before ``start``.
    """
    held = x.copy()
    held[:start] = 0.0
    if kernel is None:
        return held * held
    both = np.concatenate((0.5 * kernel[:0:-1], kernel[:1], 0.5 * kernel[1:]))
    around = signal.oaconvolve(held, both, mode="same")
    return np.asarray(held * around, dtype=np.float64)


#: The samples a record holds from the start of its integrals on, under which its
#: increments are convolved one by one (:func:`early_increments`,
#: :func:`centre_increments`): there is little to share.
_BLOCKS_FROM = 4096

#: The shortest kernel the blocks of a record are made for. A shorter one is taken
#: for one of this length, so that the high bands share their transform.
_SHORTEST_KERNEL = 1024

#: Transforms of up to 2**14 samples cost the same for each n log n, and from there
#: to 2**17 each doubling adds 0.8 of that, for the samples stop fitting in the cache
#: of a core. It was measured on one Intel processor, where one of 2**17 or more cost
#: 3.1 to 3.6 times as much. Others lose less, and later: an AMD one, 1.5 to 1.8 times
#: at 2**17 and 2.2 to 2.5 at 2**19. No analysis timed on the two is slower for it.
_IN_CACHE, _OUT_OF_CACHE, _COST_PER_OCTAVE = 14.0, 17.0, 0.8


class _Blocks(NamedTuple):
    """How a record is cut into blocks to be convolved with the kernel of a band.

    :ivar size: The samples of one transform.
    :ivar hop: The samples of the record in each, the rest being zeros: at least the
        lags of the kernel after the first, unless one block holds the record.
    """

    size: int
    hop: int

    @classmethod
    def of(cls, samples: int, lags: int) -> Self:
        """The blocks that cost least, among those of kernels of about this length.

        The length of the kernel is rounded up to a power of two first, and the
        bands whose kernels come to the same one share the transform of the record.

        :param samples: The samples of the record from the start of its integrals on.
        :param lags: The samples of the kernel.
        """
        longest = max(2 ** math.ceil(math.log2(lags)), _SHORTEST_KERNEL)
        whole = cls(int(fft.next_fast_len(samples + longest, real=True)), samples)
        blocks = [cls(longest * n, longest * (n - 1)) for n in (2, 4, 8, 16)]
        shorter = [each for each in blocks if each.hop < samples]
        return min([whole, *shorter], key=lambda each: each.cost(samples))

    def cost(self, samples: int) -> float:
        """What the transforms of a record of some samples cost, as n log n.

        Weighted by :data:`_COST_PER_OCTAVE` for the transforms too long to be made
        in the cache of a processor core.
        """
        octaves = math.log2(self.size)
        beyond = min(max(octaves - _IN_CACHE, 0.0), _OUT_OF_CACHE - _IN_CACHE)
        weight = 1.0 + _COST_PER_OCTAVE * beyond
        return -(-samples // self.hop) * self.size * octaves * weight


@dataclass(frozen=True)
class _RecordTransform:
    """A record and the transform of its blocks, shared by the bands that ask for it.

    The transform for blocks of one size is kept, the last one asked for: the bands
    are read in the order of their frequencies, and those whose kernels are of about
    the same length follow each other. That of the kernel of the last band is kept
    too, for its two increments.

    :ivar x: The samples, the background offset taken off.
    :ivar start: First sample of the integrals from t = 0 (:attr:`Onset.start`).
    """

    x: NDArray[np.float64]
    start: int
    _spectra: dict[_Blocks, NDArray[np.complex128]] = field(
        default_factory=dict, init=False, repr=False
    )
    of_the_kernel: list[tuple[NDArray[np.float64], NDArray[np.complex128]]] = field(
        default_factory=list, init=False, repr=False
    )

    def of(self, blocks: _Blocks) -> NDArray[np.complex128]:
        """The transform of each block of the record from ``start`` on, one per row."""
        if blocks not in self._spectra:
            held = self.x[self.start :]
            rows = np.zeros((-(-held.size // blocks.hop), blocks.hop))
            rows.ravel()[: held.size] = held
            self._spectra.clear()
            self._spectra[blocks] = fft.rfft(rows, blocks.size, axis=-1)
        return self._spectra[blocks]

    def of_kernel(
        self, kernel: NDArray[np.float64], blocks: _Blocks
    ) -> NDArray[np.complex128]:
        """The transform of the kernel of a band, for blocks of its length."""
        if not self.of_the_kernel or self.of_the_kernel[0][0] is not kernel:
            self.of_the_kernel[:] = [(kernel, fft.rfft(kernel, blocks.size))]
        return self.of_the_kernel[0][1]

    def let_go(self) -> None:
        """Hold no transform; one asked for again is computed anew, to the same digits."""
        self._spectra.clear()
        self.of_the_kernel.clear()


@dataclass(frozen=True)
class BandIncrements:
    r"""The increments of one band of a record, each computed when it is asked for.

    With A the samples of the record convolved with the kernel ahead of each sample
    and B behind it, both of the record from the start of its integrals on,

    .. math::

       A[m] = \sum_{u \ge 0} K[u]\, x[m + u], \qquad
       B[m] = \sum_{u \ge 0} K[u]\, x[m - u],

    the increments of the early curve are :math:`x A` and those of the centre time
    :math:`x (A + B)/2`, for the kernel counts every lag but zero twice. Two products
    of the same two transforms give A and B. The early increments of the samples
    before the start take what those samples add by themselves
    (:attr:`_before_the_start`).

    They are what :func:`early_increments` and :func:`centre_increments` give, but
    for the rounding of a transform: about 1e-16 of the energy of the whole record in
    each increment, whatever the band holds of it.

    :ivar record: The record, its offset taken off, and its transform.
    :ivar kernel: The band's kernel (:func:`band_kernel`), or ``None`` for the
        broadband response, whose increments are its squared samples.
    """

    record: _RecordTransform
    kernel: NDArray[np.float64] | None

    @cached_property
    def _blocks(self) -> _Blocks | None:
        """The blocks it is convolved in; ``None`` for a short record.

        ``None`` as well for a broadband response and for a kernel of one sample,
        which convolves nothing.
        """
        held = self.record.x.size - self.record.start
        if self.kernel is None or self.kernel.size == 1 or held < _BLOCKS_FROM:
            return None
        return _Blocks.of(held, self.kernel.size)

    @cached_property
    def early(self) -> NDArray[np.float64]:
        """One increment of the early curve per sample (:func:`early_increments`)."""
        x, start, blocks = self.record.x, self.record.start, self._blocks
        if self.kernel is None or blocks is None:
            return read_only(early_increments(x, self.kernel))
        spectrum = self.record.of_kernel(self.kernel, blocks)
        ahead = fft.irfft(
            self.record.of(blocks) * np.conj(spectrum), blocks.size, axis=-1
        )
        # The lags before a block come out at the end of its transform.
        lags = self.kernel.size - 1
        before, held = ahead[:, blocks.size - lags :], ahead[:, : blocks.hop]
        if before.shape[0] > 1:
            held[:-1, blocks.hop - lags :] += before[1:]
        found = np.empty(x.size)
        np.multiply(held.ravel()[: x.size - start], x[start:], out=found[start:])
        if start:
            found[:start] = self._before_the_start
            reach = min(start, lags)
            found[start - reach : start] += (
                x[start - reach : start] * before[0, lags - reach :]
            )
        return read_only(found)

    @cached_property
    def _before_the_start(self) -> NDArray[np.float64]:
        """The early increments of the samples before the start, fed alone."""
        start = self.record.start
        # No lag of the kernel past those samples reaches any of them.
        kernel = None if self.kernel is None else self.kernel[:start]
        return early_increments(self.record.x[:start], kernel)

    @cached_property
    def centre(self) -> NDArray[np.float64]:
        """One increment of the centre time per sample (:func:`centre_increments`)."""
        x, start, blocks = self.record.x, self.record.start, self._blocks
        if self.kernel is None or blocks is None:
            return read_only(centre_increments(x, self.kernel, start))
        spectrum = self.record.of_kernel(self.kernel, blocks)
        behind = fft.irfft(self.record.of(blocks) * spectrum, blocks.size, axis=-1)
        held, after = behind[:, : blocks.hop], behind[:, blocks.hop :]
        if held.shape[0] > 1:
            lags = self.kernel.size - 1
            held[1:, :lags] += after[:-1, :lags]
        found = np.zeros(x.size)
        np.multiply(held.ravel()[: x.size - start], x[start:], out=found[start:])
        found[start:] += self.early[start:]
        found *= 0.5
        # Both increments are made, and nothing else asks for this transform.
        self.record.of_the_kernel.clear()
        return read_only(found)

    def cuts(self, ends: int | None = None) -> WindowCuts:
        """What each cut of the record delivers by itself into the band.

        :param ends: One past the last sample the band is read to; ``None`` for all.
        """
        before = float(np.sum(self._before_the_start)) if self.record.start else 0.0
        return window_cuts(
            self.early[:ends], self.centre[:ends], self.record.start, before
        )


@dataclass(frozen=True)
class CentredRecord:
    """A record with its background offset taken off, which its bands are filtered from.

    The increments of the last band asked for are kept, for several measures read
    them. Nothing of the record outlives the analysis it is of.

    :ivar x: The samples.
    :ivar start: First sample of the integrals from t = 0 (:attr:`Onset.start`).
    :ivar offset: The offset taken off.
    """

    x: NDArray[np.float64]
    start: int
    offset: float = 0.0
    _last: list[BandIncrements] = field(default_factory=list, init=False, repr=False)

    @cached_property
    def _transform(self) -> _RecordTransform:
        """The transform its bands share."""
        return _RecordTransform(self.x, self.start)

    def band(self, kernel: NDArray[np.float64] | None) -> BandIncrements:
        """The increments of a band.

        :param kernel: The band's kernel (:func:`band_kernel`), or ``None`` for the
            broadband response.
        """
        if not self._last or self._last[0].kernel is not kernel:
            self._last[:] = [BandIncrements(self._transform, kernel)]
        return self._last[0]

    def without_its_transforms(self) -> None:
        """Hold the samples and the last increments, and no transform of them.

        The next band makes the transform of the record again.
        """
        self._transform.let_go()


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


def _levels_of(power: NDArray[np.float64]) -> NDArray[np.float64]:
    """Levels of powers in dB, those of none read as the least a float holds."""
    levels = np.maximum(power, _TINY)
    np.log10(levels, out=levels)
    levels *= 10.0
    return levels


def _smoothed(power: NDArray[np.float64], window: int) -> NDArray[np.float64]:
    """Mean of a squared signal over the window that starts at each sample.

    Summed from the end: the running sum is then of the order of what is left of
    the decay, and its differences keep their digits down the tail. Summed from
    the start they are lost under 1e-13 of the whole energy.
    """
    running = np.zeros(power.size + 1)
    np.cumsum(power[::-1], out=running[-2::-1])
    means = running[:-window] - running[window:]
    means /= window
    return means


def _decay_line(
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    first: int | None = None,
    *,
    levels: NDArray[np.float64] | None = None,
    after: int | None = None,
    cut: bool = False,
) -> tuple[float, float] | None:
    """Line through the smoothed squared response: slope and intercept.

    Fitted from 5 dB under the smoothed peak to 10 dB over the noise
    (ISO 3382-1:2009, 5.3.3: "a sloping line through a representative part of
    the squared impulse response"). ``None`` when that part holds fewer than
    two points, does not decay, or is a sliver the line falls less than
    :data:`_MIN_LINE_FALL_DB` over: a band whose smoothed peak stands barely
    15 dB above its noise leaves no more. ``first`` takes the peak of one
    stretch of the response in place of the maximum of all of it.

    With ``after``, the index where the decay of the record meets its noise,
    the part ends where the decay meets its background
    (:func:`_meets_background`): a sound that starts once the decay has died
    away in it is no part of the decay the line is drawn through. ``cut``
    says that ``smoothed`` stops short of the end of the record, where a rise
    is a later sound and not the ringing of a reversed filter. ``levels`` are
    those of ``smoothed`` (:func:`_levels_of`) where they have been taken.
    """
    peak_index = int(np.argmax(smoothed)) if first is None else first
    peak = float(smoothed[peak_index])
    if not (noise > 0.0 and peak > noise):
        return None
    if levels is None:
        levels = _levels_of(smoothed)
    levels = levels[peak_index:]
    if after is not None:
        levels = levels[
            : _meets_background(levels, peak_index, window, noise, after, cut=cut)
        ]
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


def _meets_background(
    levels: NDArray[np.float64],
    peak: int,
    window: int,
    noise: float,
    after: int,
    *,
    cut: bool = False,
) -> int:
    """Samples from a decay's maximum to where it meets its background.

    The first smoothed window at or under the noise after which the
    response rises again 10 dB over it, only once the decay of the record
    has met its noise: ``after``, where the 5.3.3 line of its broadband
    response does (:attr:`Verdict.meeting`). A record sounds again only after that
    (:func:`record_verdict`); a band of it can, with a sound the broadband
    response does not show over its own background, and what sounds there
    is no part of the decay of the band. A band that meets its background
    in the gap after the direct sound of a hall rises again with the
    reverberation, before the decay of the record has met its noise. A rise
    of any length counts: a click, or the distortion products ISO 18233:2006,
    B.5 places in the noise of a deconvolved sweep "where they can be safely
    discarded by windowing", is no part of the decay either. One rise is
    read through: a rise no longer than the window that starts less than
    ``window // 2`` samples before the end of the smoothed band, where a
    reversed filter starts on the record's last sample. That span is 4/B, as
    :data:`END_GUARD_BANDWIDTHS`, where :data:`SMOOTH_BANDWIDTHS` sets the
    window, and more than 4/B where :data:`MIN_SMOOTH_S` does; the exception
    holds in both filterings. Where the band is ``cut`` short of the record,
    at the sound that comes back, a rise there is that sound and ends the
    decay. The length from the maximum where the band never meets its
    background so.

    :param levels: The levels of the smoothed squared band from the maximum of
        the decay on, in dB (:func:`_levels_of`).
    :param peak: Index of that maximum in the smoothed band.
    :param window: Samples of the smoothing window.
    :param noise: Noise power of the band.
    :param after: Index in the smoothed band where the decay of the record
        meets its noise.
    :param cut: Whether the band stops short of the end of the record.
    """
    noise_db = _level_db(noise)
    # Every window at or under the noise and every one 10 dB over it, found
    # once: each rise read through is then looked up, not scanned for again.
    met = np.flatnonzero(levels <= noise_db)
    loud = np.flatnonzero(levels >= noise_db + TRUST_MARGIN_DB)
    position = 0
    while True:
        under = int(np.searchsorted(met, position))
        if under == met.size:
            return int(levels.size)
        meeting = int(met[under])
        over = int(np.searchsorted(loud, meeting))
        if over == loud.size:
            return meeting
        rise = int(loud[over])
        under = int(np.searchsorted(met, rise))
        end = int(met[under]) if under < met.size else levels.size
        lasting = int(np.searchsorted(loud, end)) - over
        if peak + rise >= after and (
            lasting > window or cut or rise + window // 2 <= levels.size
        ):
            return meeting
        position = rise


def _background_after_decay(band: _Band) -> _Band:
    """The background a decay meets, where the record ends in more than it.

    This library reads the background noise of 5.3.3 as the mean of the
    last tenth of the record
    (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`), which 4.2.2.3
    asks to be "the final background level following the decay". A
    sound that starts after the decay has died away, or the images a sweep
    leaves at the end of a deconvolved record, can put more than that
    background in the last tenth. The background is then read again where
    the decay has died away under the level it was read at: on the tenth
    that starts where the 5.3.3 line through the decay
    (:func:`_decay_line`), through its slower part where it has two
    (:func:`_representative_line`), has fallen
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under it, where the
    decay holds a tenth of that level. The line is drawn again to the new
    level, and so on while the tenth read holds less than the level before
    it and holds some, at most once for each tenth of the record (a tenth
    of exact zeros is digital silence, read as such elsewhere): the
    iteration of Lundeby et al. (1995). ISO 18233:2006, 6.3.5.2 recommends
    ending the integral where the decay meets "the tail of the measured
    response determined by the extraneous background noise" and leaves the
    method to the literature. The level found is taken where it lies
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` or more under the last
    tenth, a margin a mean over a tenth of a background never strays by
    from its own; elsewhere the last tenth is the background, as the
    library reads the noise of 5.3.3. A later sound less than that over the
    background is then left in the level the band ends at, which is asked
    against the record cut before it (:meth:`_TwoReadings.witness`).

    :param band: The band, with the mean power of its last tenth for its noise.
    :return: The band with that background; *band* itself where it is the mean of
        the last tenth.
    """
    start, size = band.span.start, band.span.stop - band.span.start
    met = band
    for _ in range(round(1.0 / NOISE_TAIL_FRACTION)):
        if met.line is None:
            break
        slope, intercept = _representative_line(
            met.line,
            met.smoothed,
            met.window,
            met.fs,
            met.noise,
            usable=size,
            tail=met.tail,
        )
        trusted = _level_db(met.noise) - TRUST_MARGIN_DB
        clear = math.ceil((trusted - intercept) / slope * met.fs)
        if clear < 0 or clear + met.tail > size:
            break
        tenth = met.q[start + clear : start + clear + met.tail]
        if not np.count_nonzero(tenth):
            break
        following = float(np.mean(tenth))
        if math.isnan(following) or following >= met.noise:
            break
        met = replace(
            met,
            noise=following,
            dynamic_range=_over_noise_db(met.q, met.span, following),
        )
    if settled(_ratio_db(met.noise, band.noise)) <= -TRUST_MARGIN_DB:
        return met
    return band


def _band_sounds_again(
    band: _Band, line: tuple[float, float], *, end: int
) -> int | None:
    """Where a band that never meets its background falls lowest before it sounds again.

    ISO 3382-1:2009, 5.3.3 integrates a band up to t1, where its decay
    meets the background, and leaves out what follows. A band that sounds
    again before its decay meets its background has no t1 before that
    sound: the standard says nothing of it, and the record cannot tell
    whether that sound belongs to the response. The band then reads no
    decay time within 10 dB of all it holds from the window where it falls
    lowest before the sound (:func:`integrate`), as a record that sounds
    again after its decay reads none within 10 dB of what its later sounds
    hold. That window is found on the band's smoothed power from its
    maximum on, in levels, where all of the following hold:

    1. a stretch stands 10 dB or more
       (:data:`~phonometry.room._shared.TRUST_MARGIN_DB`) over the lowest
       level the band has fallen to a window or more before, for longer
       than the window: the definition of a sound of :func:`_sound_parts`,
       which a single arrival does not meet;
    2. the lowest window before that stretch comes later than the gap
       after the direct sound, the reverberation time of the band's line
       over :data:`_REVERBERATION_OVER_GAP`, which the first reflections
       end and no later sound does, and lies less than 10 dB under the
       band's background: a band that falls 10 dB or more under its
       background has met it. A window of a band that stays over it lies
       at most a few decibels under the mean power of its noise; the
       5 kHz one-third octave of a sum of decaying tones with no noise
       falls 364 dB and lies 28 dB under the noise read for it,
       where the step the record ends on rings in a reversed filter;
    3. the band offers a 5.3.3 line up to that window
       (:func:`_decay_line`);
    4. that window lies within 10 dB of that line: the band still follows
       its decay there, where a dropout or the gap of a flutter lies
       further under it and a band already at a plateau over it;
    5. after that window the band stands 10 dB or more over that line, for
       longer than the window: it does not fall back to the line it
       followed. This adds little to the first condition, as the line
       keeps falling; it is no confirmation of its own.

    :param band: The band.
    :param line: Its 5.3.3 line, slope in dB per second and intercept in dB.
    :param end: Samples from the start of the integration to where it is
        truncated.
    :return: The sample of that window from the start of the integration;
        ``None`` where the band does not sound again so.
    """
    smoothed, window, fs, noise = band.smoothed, band.window, band.fs, band.noise
    limit = min(end - window + 1, smoothed.size)
    if limit <= 2 * window:
        return None
    peak = int(np.argmax(smoothed[:limit]))
    levels = band.levels[peak:limit]
    if levels.size <= 2 * window + 1:
        return None
    lagged = np.minimum.accumulate(levels)[:-window]
    over = levels[window:] >= lagged + TRUST_MARGIN_DB
    edges = np.flatnonzero(
        np.diff(np.concatenate(([False], over, [False])).astype(np.int8))
    )
    gap = (-60.0 / line[0]) / _REVERBERATION_OVER_GAP
    for first, last in zip(edges[::2], edges[1::2], strict=True):
        if last - first <= window:
            continue
        lowest = int(np.argmin(levels[: first + 1]))
        if lowest / fs <= gap or levels[lowest] + TRUST_MARGIN_DB <= 10.0 * np.log10(
            max(noise, _TINY)
        ):
            continue
        before = band.line_through(peak + lowest + 1)
        if before is None:
            continue
        slope, intercept = before
        drawn = intercept + slope * (
            (np.arange(peak + lowest, peak + levels.size) + 0.5 * window) / fs
        )
        if settled(abs(float(levels[lowest] - drawn[0]))) >= TRUST_MARGIN_DB:
            continue
        above = levels[lowest:] >= drawn + TRUST_MARGIN_DB
        runs = np.flatnonzero(
            np.diff(np.concatenate(([False], above, [False])).astype(np.int8))
        )
        if np.any(runs[1::2] - runs[::2] > window):
            return peak + lowest
    return None


def _arithmetic_under(peak: float, margin_db: float = 0.0) -> float:
    """The power under which what a response holds is taken for a computation's.

    :param peak: The peak of the smoothed response, in power.
    :param margin_db: Decibels to stand over it.
    :return: The power :data:`_ARITHMETIC_UNDER_PEAK_DB` under the peak, and
        ``margin_db`` over that.
    """
    return peak * math.pow(10.0, (margin_db - _ARITHMETIC_UNDER_PEAK_DB) / 10.0)


#: Half tenths of a record between the level it holds and the end that lies
#: under it: the fall of an edited end takes a tenth at most
#: (:func:`_under_its_background`).
_FALL_PIECES = 2


def _under_its_background(
    power: NDArray[np.float64],
    window: int,
    *,
    pieces: int,
    held: int,
    lowest: bool = False,
) -> tuple[int, int]:
    """Samples at the end of a squared response under the background its decay met.

    ISO 3382-1:2009, 4.2.2.3 asks the record of each decay to be long
    enough "to enable determination of the final background level following
    the decay", and 5.3.3 draws its horizontal line through that level. A
    record whose end was faded out or gated, by a noise gate or by whoever
    edited the file, ends under it: its last tenth is no background, and
    what the response held before the fall is. No response makes a record
    fall that way: once its decay has met a background, the level of the
    record is that background's.

    The response is read in half tenths of its length from its end, the
    tenth :data:`~phonometry.room._shared.NOISE_TAIL_FRACTION` reads the
    noise on, split in two. Where ``held`` stretches of ``pieces`` half
    tenths each hold their level within half of
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB`, and every half tenth
    after the tenth that follows them lies that margin or more under them
    all, the fall between is an edit and the stretches are the background.
    A decay does not pass: one that falls 10 dB from the last stretch to the
    first half tenth after the fall falls more than 5 dB across the
    stretches. With ``lowest``, no half tenth before the stretches may lie
    that margin under them either: the response then falls once, at its
    end, and not first to a background and later to a lower one. A steady
    sound that stops falls from a level it held too, whatever that level:
    no decay meets it, and :func:`_edited_end` reads that record whole.

    The counts are not the standard's: a record is read in three stretches
    of a tenth, a band in four half tenths, and the fall takes a tenth at
    most (:data:`_FALL_PIECES`). They were chosen by measuring them on the
    2346 measured responses this library is checked against and on
    synthetic records gated or faded at their end.

    :param power: The squared response from the start of its integral to the
        end of its usable samples.
    :param window: Samples of the smoothing window; a half tenth shorter
        than it reads nothing.
    :param pieces: Half tenths in each stretch.
    :param held: Stretches that hold the level.
    :param lowest: Whether the stretches must be the lowest level the
        response holds before its fall.
    :return: The samples at the end to leave out, the fall with the stretch
        beside it, which can hold the start of the fall; and the samples
        from the end to the start of the earliest stretch. Both are whole
        half tenths of ``power``, and ``(0, 0)`` where the response ends in
        its background or on its decay.
    """
    piece = max(1, round(0.5 * NOISE_TAIL_FRACTION * power.size))
    count = power.size // piece
    if count < _FALL_PIECES + 1 + pieces * held or piece < max(window, 2):
        return 0, 0
    summed = np.concatenate(([0.0], np.cumsum(power)))
    edges = power.size - piece * np.arange(count + 1)
    means = (summed[edges[:-1]] - summed[edges[1:]]) / piece
    levels = 10.0 * np.log10(np.maximum(means, _TINY))
    for dropped in range(_FALL_PIECES + 1, count - pieces * held + 1):
        stretches = means[dropped : dropped + pieces * held].reshape(held, pieces)
        level = 10.0 * np.log10(np.maximum(np.mean(stretches, axis=1), _TINY))
        floor = float(np.min(level)) - TRUST_MARGIN_DB
        if (
            float(np.max(level) - np.min(level)) < 0.5 * TRUST_MARGIN_DB
            and float(np.max(levels[: dropped - _FALL_PIECES])) <= floor
            and not (
                lowest
                and float(np.min(levels[dropped + pieces * held :], initial=math.inf))
                <= floor
            )
        ):
            return (dropped + pieces) * piece, (dropped + pieces * held) * piece
    return 0, 0


@dataclass(frozen=True)
class _HeldLevel:
    """A level a band held over some cells, and where it falls.

    :ivar fall: How far what follows lies under the level continued, in dB.
    :ivar sample: Samples from the start of the integration to the fall.
    :ivar level: Mean level of the cells, in dB.
    :ivar as_noise: Whether the levels of the cells scatter about their line
        no more than those of noise of the band's width do.
    :ivar lasts: Samples it was held for.
    """

    fall: float
    sample: int
    level: float
    as_noise: bool
    lasts: int


class _CellLines(NamedTuple):
    """The least-squares lines through the k cells before one, for several k.

    Over the levels in dB and the cell index.

    :ivar level: Mean level of the k cells.
    :ivar rate: Slope of the line, in dB per cell.
    :ivar left: Sum of the squares the line leaves.
    """

    level: NDArray[np.float64]
    rate: NDArray[np.float64]
    left: NDArray[np.float64]


@dataclass(frozen=True)
class _Cells:
    """A stretch of the smoothed band in cells of one length, to a sample.

    :ivar edges: Sample each cell starts at, and where the last one ends.
    :ivar levels: Level of the mean power of each cell, in dB.
    :ivar energy: Sum of the smoothed band before each edge.
    :ivar dof: Degrees of freedom of the mean power of one cell, 2 B T.
    """

    edges: NDArray[np.intp]
    levels: NDArray[np.float64]
    energy: NDArray[np.float64]
    dof: float

    @classmethod
    def of(cls, band: _Band, bandwidth: float, first: int) -> Self | None:
        """The cells of a band from a sample to its usable end.

        Up to :data:`_STEP_CELLS` of them, none shorter than the smoothing
        window; ``None`` where fewer than :data:`_MIN_STEP_CELLS` fit.
        """
        smoothed, window, fs = band.smoothed, band.window, band.fs
        last = min(band.span.stop - band.span.start - window, smoothed.size - 1)
        count = min((last - first) // window, _STEP_CELLS)
        if count < _MIN_STEP_CELLS:
            return None
        edges = np.linspace(first, last, count + 1).astype(np.intp)
        sums = np.add.reduceat(smoothed[: edges[-1]], edges[:-1])
        levels = 10.0 * np.log10(np.maximum(sums / np.diff(edges), _TINY))
        width = float(np.mean(np.diff(edges)))
        return cls(
            edges=edges,
            levels=levels,
            energy=np.concatenate(([0.0], np.cumsum(sums))),
            dof=2.0 * min(bandwidth, 0.5 * fs) * width / fs,
        )

    @property
    def count(self) -> int:
        """How many cells there are."""
        return self.levels.size

    @property
    def width(self) -> float:
        """Mean length of a cell, in samples."""
        return float(np.mean(np.diff(self.edges)))

    @cached_property
    def blocks(self) -> NDArray[np.float64]:
        """Level of each run of :data:`_MIN_LEVEL_CELLS` cells, in dB."""
        power = self.power(
            np.arange(self.count - _MIN_LEVEL_CELLS + 1),
            np.arange(_MIN_LEVEL_CELLS, self.count + 1),
        )
        return _levels_of(power)

    @cached_property
    def quietest_up_to(self) -> NDArray[np.float64]:
        """The lowest of the blocks up to each one."""
        return np.minimum.accumulate(self.blocks)

    @cached_property
    def loudest_from(self) -> NDArray[np.float64]:
        """The highest of the blocks from each one on."""
        return np.maximum.accumulate(self.blocks[::-1])[::-1]

    def can_fall_at(self, cell: int) -> bool:
        """Whether a level that ends before a cell can have fallen there at all.

        Every block before the fall lies over the middle of it and every block
        after it under (:func:`_held_levels`), whatever the level and however many
        cells it holds. Where the loudest after the cell stands over the quietest
        before it there is no such middle, and no line needs to be drawn.
        """
        before = float(self.quietest_up_to[cell - _MIN_LEVEL_CELLS])
        return float(self.loudest_from[cell + 1]) <= before

    def power(
        self, first: int | NDArray[np.intp], end: NDArray[np.intp]
    ) -> NDArray[np.float64]:
        """Mean power from one cell up to each of others."""
        return np.asarray(
            (self.energy[end] - self.energy[first])
            / (self.edges[end] - self.edges[first]),
            dtype=np.float64,
        )

    def lines_before(self, cell: int, sizes: NDArray[np.intp]) -> _CellLines:
        """The line through the last ``sizes`` cells before *cell*, for each size."""
        levels = self.levels[:cell][::-1]
        back = np.arange(1.0, cell + 1.0)
        n = 1.0 * sizes
        # Sums over the cells counted back from the one asked about.
        mean = np.cumsum(levels)[sizes - 1] / n
        product = np.cumsum(back * levels)[sizes - 1] / n
        square = np.cumsum(levels * levels)[sizes - 1]
        middle = 0.5 * (n + 1.0)
        rate = (middle * mean - product) * 12.0 / (n * n - 1.0)
        spread = n * (n * n - 1.0) / 12.0
        left = np.maximum(square - n * mean * mean - rate * rate * spread, 0.0)
        return _CellLines(mean, rate, left)

    def scatter(self) -> float:
        """Variance of the level of one cell of noise of the band's width, in dB^2."""
        return float(_level_scatter(self.dof))


def _holds_a_level(power: NDArray[np.float64], dof: float) -> bool:
    """Whether no cell stands out of the powers of several, each over its line.

    The loudest is not shown over the mean of the others, nor that mean over
    the quietest (:func:`shown_over`): a burst is no level.

    :param power: The mean power of each cell over that of its line.
    :param dof: Degrees of freedom of one cell.
    """
    others = power.size - 1
    total, loud, quiet = (
        float(np.sum(power)),
        float(np.max(power)),
        float(np.min(power)),
    )
    return not (
        shown_over(loud, dof, (total - loud) / others, others * dof)
        or shown_over((total - quiet) / others, others * dof, quiet, dof)
    )


def _levels_that_fall_at(
    cells: _Cells, cell: int, fewest: int, *, fall_db: float, steady: bool
) -> list[_HeldLevel]:
    """The levels that end at one cell and fall there (:func:`_held_levels`).

    :param cells: The cells of the band.
    :param cell: The cell the levels end before.
    :param fewest: The fewest cells a level holds.
    :param fall_db: The least fall, in dB.
    :param steady: Whether the level is asked to keep steady.
    """
    if fewest > cell:
        return []
    resumes = cell + 1
    sizes = np.arange(fewest, cell + 1)
    lines = cells.lines_before(cell, sizes)
    ends = np.minimum(resumes + sizes, cells.count)
    after = cells.power(resumes, ends)
    ahead = 0.5 * (sizes + ends - resumes) + 1.0
    continued = lines.level + np.minimum(lines.rate, 0.0) * ahead
    fall = continued - 10.0 * np.log10(np.maximum(after, _TINY))
    half = continued - 0.5 * fall
    falls = (
        (fall >= fall_db)
        & (float(cells.loudest_from[resumes]) <= half)
        & (float(cells.quietest_up_to[cell - _MIN_LEVEL_CELLS]) >= half)
    )
    if steady:
        falls &= np.abs(lines.rate) * sizes <= _LEVEL_DRIFT_DB
    found = []
    for i in np.flatnonzero(falls):
        size = int(sizes[i])
        along = np.arange(size) - 0.5 * (size - 1)
        line = lines.level[i] + min(float(lines.rate[i]), 0.0) * along
        held = 10.0 ** ((cells.levels[cell - size : cell] - line) / 10.0)
        if _holds_a_level(held, cells.dof) and shown_over(
            10.0 ** (float(continued[i]) / 10.0),
            size * cells.dof / _CONTINUED_LINE_VARIANCE,
            float(after[i]),
            float(ends[i] - resumes) * cells.dof,
            times=10.0 ** (fall_db / 10.0),
        ):
            most = float(special.chdtri(size - 2, 1.0 - _OWN_SOUND_CONFIDENCE))
            found.append(
                _HeldLevel(
                    fall=float(fall[i]),
                    sample=int(cells.edges[cell]),
                    level=float(lines.level[i]),
                    as_noise=float(lines.left[i]) <= most * cells.scatter(),
                    lasts=int(cells.edges[cell] - cells.edges[cell - size]),
                )
            )
    return found


def _held_levels(
    band: _Band,
    bandwidth: float,
    first: int,
    *,
    fall_db: float,
    least: int,
    steady: bool,
) -> list[_HeldLevel]:
    """The levels a band held from a sample on that fall at once, largest fall first.

    The smoothed band from ``first`` to its usable end is read in cells
    (:meth:`_Cells.of`). The k cells that end at a cell s hold a level that
    falls there where:

    - the k cells after the one that follows s (one cell is left out: the
      fall can lie anywhere in it) lie ``fall_db`` or more under the
      least-squares line through the levels of the k before, continued to the
      middle of those after and never rising, and are shown to (:func:`shown_over`
      at that ratio, the line with the degrees of freedom of its k cells over
      :data:`_CONTINUED_LINE_VARIANCE`);
    - no :data:`_MIN_LEVEL_CELLS` cells after the fall come back within half
      the fall of the line, and none before the fall lie lower than that;
    - the fall lies before the last tenth of the band;
    - no cell of the k stands out of their line (:func:`_holds_a_level`);
    - and, where ``steady``, the line moves no more than
      :data:`_LEVEL_DRIFT_DB` over the k cells, up or down, and the k cells
      span the last tenth of the band read to the fall.

    :param band: The band.
    :param bandwidth: Its bandwidth in Hz.
    :param first: Sample of the smoothed band the cells start at.
    :param fall_db: The least fall, in dB.
    :param least: The fewest cells a level holds.
    :param steady: Whether the last two conditions are asked.
    :return: The levels, one for each s and k, the largest fall first.
    """
    cells = band.cells(bandwidth, first)
    if cells is None:
        return []
    before_tail = band.span.stop - band.span.start - band.tail
    found: list[_HeldLevel] = []
    for cell in range(_MIN_LEVEL_CELLS, cells.count - _MIN_LEVEL_CELLS):
        ends = int(cells.edges[cell])
        if ends > before_tail:
            break
        if not cells.can_fall_at(cell):
            continue
        fewest = least
        if steady:
            fewest = max(least, math.ceil(NOISE_TAIL_FRACTION * ends / cells.width))
        found += _levels_that_fall_at(
            cells, cell, fewest, fall_db=fall_db, steady=steady
        )
    found.sort(key=lambda held: -held.fall)
    return found


def _decay_is_under(cut: _Band) -> bool:
    """Whether the decay of a band lies 10 dB under the level it is read to.

    The band is read to where that level falls, and has its noise in the last tenth
    before. Its 5.3.3 line, continued to there, lies :data:`_LATE_RATE_SPAN_DB` or
    more under that noise where the level stood while the decay would have
    fallen that far: a decay cut while it still falls has its line at the
    level it is cut at.

    :param cut: The band read to where its level falls.
    """
    line = cut.line
    if line is None or math.isnan(cut.noise) or cut.noise <= 0.0:
        return False
    at = (cut.span.stop - cut.span.start + 0.5 * cut.window) / cut.fs
    return _level_db(cut.noise) - (line[1] + line[0] * at) >= _LATE_RATE_SPAN_DB


def _is_its_own_decay(held: _HeldLevel, cut: _Band) -> bool:
    """Whether a level a band holds can be a slower part of its decay, that fluctuates.

    One that scatters more than noise does and stood for less than the band takes to
    fall 60 dB along its line. The decay of two slopes of a room can hold a level
    for a few cells, 10 dB over the line of its first part, and fall on from there.

    :param held: The level.
    :param cut: The band read to where it falls.
    """
    line = cut.line
    if line is None or held.as_noise:
        return False
    return held.lasts / cut.fs < -60.0 / line[0]


def _read_to_a_background(
    squared: SquaredBand, levels: list[_HeldLevel]
) -> SquaredBand | None:
    """A band read to where the first of some levels that is a background falls.

    The first of them in a record that holds one decay alone, and otherwise the first
    that is not a part of its decay (:func:`_is_its_own_decay`).

    :param squared: The squared band signal, read as its record ends.
    :param levels: The levels, the largest fall first.
    :return: The signal up to that fall, or ``None`` where there is none.
    """
    one_decay = squared.verdict.kind == "decay"
    for held in levels:
        short = squared.read_to(squared.span.start + held.sample)
        if one_decay or not _is_its_own_decay(held, short.band):
            return short
    return None


def _background_falls(squared: SquaredBand, bandwidth: float) -> SquaredBand | None:
    """A band read to where the background it rests on after its decay falls.

    ISO 3382-1:2009, 5.3.3 draws "a horizontal line through the background
    noise" the decay line meets, and 4.2.2.3 asks for "the final background
    level following the decay". A background that stands and then falls while
    the record runs, as the noise of each band of a response deconvolved
    linearly from a sweep does (ISO 18233:2006, B.5: "a decaying noise tail
    that is increasingly low-pass filtered towards its end", not to be
    confused "with the reverberant tail of the room"), leaves in the last
    tenth a level the decay never met. The band is then read to where the
    level it held falls, and that level is its background.

    Asked twice (:func:`_held_levels`). From where the first 5.3.3 line
    stands 10 dB over the noise, where the decay is no longer in the cells: a
    level of :data:`_MIN_LEVEL_CELLS` cells or more that falls by
    :data:`_STEP_DB` or more. Where that finds none, from the peak of the
    smoothed band: a steady level of :data:`_MIN_STEP_CELLS` cells or more
    that falls by :data:`_LEVEL_FALL_DB` or more, stands
    :data:`_LEVEL_UNDER_PEAK_DB` or more under the peak, or
    :data:`_TAIL_READ_BELOW_DB` or more and scatters as noise does, and under
    which the decay lies (:func:`_decay_is_under`). The scatter is not asked of a
    band that ends in what the arithmetic of a deconvolution leaves
    (:func:`_arithmetic_under`), for the noise of a long sweep can already be on its
    way down where it is met. The largest fall is taken.

    A level that can be the decay's own (:func:`_is_its_own_decay`) is passed over
    both times where the record stops or sounds again, which is not known to hold
    one decay alone, and the second time where only that end lets a level that
    scatters be taken: a response computed by image sources ends in arithmetic too,
    and what its last orders leave, 15 dB to 35 dB down, is its reverberation. The
    scatter is then asked of the other levels of the band, which can be shorter parts
    of the same one.

    Not reached, and read as before: a level that falls in steps or by less,
    one that stood for too few cells or is not steady, a fall inside the last
    tenth, a background that falls steadily in decibels, which no reading of
    the decay tells from a slower part of it, and one that fades slowly
    beside the cells. No one length of fade divides the last from a fall: a
    noise 10 dB louder until 3 s of a record of 4 s, which the octaves from
    250 Hz to 4 kHz show to fall at once, is read to its fall in the five of
    them where it fades over 0.4 s, some 9 to 15 cells, and in two where it
    fades over 0.6 s.

    The fall lies four smoothing windows or more after the start of the
    integration, and so inside the record, which the integration starts less
    than one window before.

    :param squared: The squared band signal, read as its record ends.
    :param bandwidth: Its bandwidth in Hz.
    :return: The signal up to the fall, or ``None`` where it does not fall.
    """
    band, line = squared.band, squared.band.line
    if line is not None:
        slope, intercept = line
        t1 = (_level_db(band.noise) - intercept) / slope
        late = (t1 + _LATE_RATE_SPAN_DB / slope) * band.fs
        first = max(math.ceil(late - 0.5 * band.window), 0)
        near = _held_levels(
            band,
            bandwidth,
            first,
            fall_db=_STEP_DB,
            least=_MIN_LEVEL_CELLS,
            steady=False,
        )
        short = _read_to_a_background(squared, near)
        if short is not None:
            return short
    return _steady_level_falls(squared, bandwidth)


def _steady_level_falls(squared: SquaredBand, bandwidth: float) -> SquaredBand | None:
    """A band read to where a steady level it held from its peak on falls.

    The second question of :func:`_background_falls`, which says what is asked of the
    level.

    :param squared: The squared band signal, read as its record ends.
    :param bandwidth: Its bandwidth in Hz.
    :return: The signal up to the fall, or ``None`` where no such level falls.
    """
    band, start = squared.band, squared.span.start
    smoothed, window = band.smoothed, band.window
    last = min(band.span.stop - band.span.start - window, smoothed.size - 1)
    if last <= 0:
        return None
    first = int(np.argmax(smoothed[: last + 1]))
    peak_db = _level_db(float(smoothed[first]))
    ends_in_arithmetic = band.noise <= _arithmetic_under(float(smoothed[first]))
    one_decay = squared.verdict.kind == "decay"
    for held in _held_levels(
        band,
        bandwidth,
        first,
        fall_db=_LEVEL_FALL_DB,
        least=_MIN_STEP_CELLS,
        steady=True,
    ):
        under = peak_db - held.level
        near = under < _LEVEL_UNDER_PEAK_DB
        if under < _TAIL_READ_BELOW_DB or (
            near and not (held.as_noise or ends_in_arithmetic)
        ):
            continue
        short = squared.read_to(start + held.sample)
        if (near or not one_decay) and _is_its_own_decay(held, short.band):
            # A shorter part of the same level is no more a background than it is.
            ends_in_arithmetic = False
            continue
        if _decay_is_under(short.band):
            return short
    return None


#: What the broadband response can say of a record (:attr:`Verdict.kind`) whose bands
#: are asked where their own background falls. The noises a sweep leaves in a
#: response, and those of bands gated one after another, end at another time in each
#: band: where the last of them ends the broadband response can sound again or stop.
#: A steady sound and separate arrivals leave no decay for a background to follow.
_ASKED_WHERE_THEIR_BACKGROUND_FALLS = frozenset({"decay", "stopped", "resounds"})


def _ends_where_its_background_falls(
    squared: SquaredBand, bandwidth: float
) -> SquaredBand:
    """Where a band ends whose background stood after its decay and then fell.

    At the fall (:func:`_background_falls`). The broadband response is not asked:
    its spectrum is not flat, so that its levels scatter more than their degrees of
    freedom say, and the decay of a hall can then pass for a background that fell.

    What stops or sounds again in the broadband response is not what every band
    does. Where the record does either, the band ends at the fall only where its
    decay lies under the level that falls (:func:`_decay_is_under`): a decay gated
    over its background falls there too. In a record that stops, the band then has
    the background its decay meets, whatever stops later in another band or holds
    that level in all of them, and is read as one decay (:meth:`SquaredBand.of_one_decay`)
    and not integrated to the stop. In one that sounds again it still keeps clear of
    what it holds of the later sounds.

    :param squared: The squared band signal.
    :param bandwidth: Its bandwidth in Hz; infinite for the broadband
        response.
    :return: The signal up to the fall, with the verdict it is to be read with, or
        *squared* itself.
    """
    kind = squared.verdict.kind
    if (
        math.isinf(bandwidth)
        or kind not in _ASKED_WHERE_THEIR_BACKGROUND_FALLS
        or squared.span.usable < _MIN_BAND_SAMPLES
    ):
        return squared
    short = _background_falls(squared, bandwidth)
    if short is None or not (kind == "decay" or _decay_is_under(short.band)):
        return squared
    return _as_one_decay_if_it_stops(short)


def _as_one_decay_if_it_stops(short: SquaredBand) -> SquaredBand:
    """A band read to the fall of its background, as one decay in a record that stops."""
    return short.of_one_decay() if short.verdict.kind == "stopped" else short


def _falls_at(squared: SquaredBand, short: SquaredBand) -> int:
    r"""The sample of a band signal at which the level it is read to falls.

    A band is read to the start of a cell the fall lies in or after
    (:func:`_held_levels`), and the cells of two bands are not the same. Of a signal
    of band noise whose mean power steps from one value to another, the likeliest
    sample of the step is the one up to which the powers less

    .. math::

       \frac{u v}{u - v} \ln\frac{u}{v}

    add up to most, with u and v the mean power before and after.

    :param squared: The squared band signal.
    :param short: The same, read to the fall.
    """
    stop, last = short.span.stop, squared.span.stop
    cell = max(squared.span.smooth, squared.span.usable // _STEP_CELLS)
    end = min(stop + 2 * cell, last)
    before, after = short.band.noise, _mean_power(squared.q, end, last)
    if not before > after > 0.0:
        return stop
    even = before * after / (before - after) * math.log(before / after)
    first = max(stop - cell, squared.span.start)
    return first + 1 + int(np.argmax(np.cumsum(squared.q[first:end] - even)))


class _Stretches(NamedTuple):
    """Stretches of a band of noise: one, or as many as places are asked about.

    :ivar power: The mean power of each.
    :ivar dof: Its degrees of freedom, 2 B T.
    """

    power: NDArray[np.float64]
    dof: NDArray[np.float64]

    @property
    def levels(self) -> NDArray[np.float64]:
        """Their levels in dB."""
        return _levels_of(self.power)

    @property
    def scatter(self) -> NDArray[np.float64]:
        """The variance of those levels, in dB^2 (:func:`_level_scatter`)."""
        return _level_scatter(self.dof)


def _level_scatter(dof: float | NDArray[np.float64]) -> NDArray[np.float64]:
    """Variance of the level of a mean power of band noise, in dB^2.

    :param dof: Its degrees of freedom, 2 B T.
    """
    neper = 10.0 / math.log(10.0)
    return np.asarray(neper * neper * special.polygamma(1, 0.5 * np.asarray(dof)))


def _loses_more_than_a_decay(
    before: _Stretches, held: _Stretches, after: _Stretches, ahead: NDArray[np.float64]
) -> NDArray[np.bool_]:
    r"""Whether a band falls between two stretches as no decay does.

    A sum of decays over a steady background is convex in level, and so is its mean over
    a stretch of one length as that stretch moves on: it never loses more than it lost
    just before. With L the levels of three stretches, the last of them starting *ahead*
    times as far after the second as the second after the first, what

    .. math::

       L_2 - L_3 - a \max(L_1 - L_2, 0)

    holds over zero is a fall of the background. The slower part of a decay of two
    slopes, which loses as much on both sides, holds none. It is one where it holds
    :data:`_SHARED_FALL_DB` or more, and more than noise of the bandwidth of the band
    leaves by chance with :data:`_SHARED_FALL_CONFIDENCE`.

    :param before: The first of the three.
    :param held: The second, that ends at the fall.
    :param after: The third, that starts after it.
    :param ahead: How far the third starts after the second, over the way from the first
        to the second.
    """
    lost = before.levels - held.levels
    carried = np.where(lost > 0.0, ahead, 0.0)
    fall = settled(held.levels - after.levels - carried * lost)
    variance = (
        carried**2 * before.scatter
        + (1.0 + carried) ** 2 * held.scatter
        + after.scatter
    )
    by_chance = float(special.ndtri(_SHARED_FALL_CONFIDENCE)) * np.sqrt(variance)
    return np.asarray((fall >= _SHARED_FALL_DB) & (fall > by_chance))


class _HowRead(NamedTuple):
    """How the bands of a record are read together.

    :ivar bank: The bands.
    :ivar time_reversed: Whether they are filtered with the time-reversal technique.
    :ivar verdict: What the broadband response says of the record.
    :ivar offset: The offset taken off it (:class:`CentredRecord`).
    """

    bank: BandBank | None
    time_reversed: bool
    verdict: Verdict
    offset: float


@dataclass(frozen=True)
class _ReadToItsEnd:
    """One band of a record, filtered, squared and read to where it ends.

    :ivar setup: Where its integral starts.
    :ivar recorded: The squared band signal, as it was recorded.
    :ivar squared: The same up to where the band ends
        (:func:`_ends_where_the_record_does`,
        :func:`_ends_where_its_background_falls`).
    :ivar falls: The sample of the record its background falls at
        (:func:`_falls_at`); ``None`` where it shows no fall.
    """

    setup: _BandSetup
    recorded: SquaredBand
    squared: SquaredBand
    falls: int | None

    @classmethod
    def of(cls, record: _BandRecord, how: _HowRead) -> Self:
        """The band of a record, read as its own samples say.

        :param record: The record and the band.
        :param how: How it is read.
        """
        setup, recorded = record.squared(how.verdict, time_reversed=how.time_reversed)
        whole = _ends_where_the_record_does(recorded)
        short = _ends_where_its_background_falls(whole, setup.bandwidth)
        falls = None if short is whole else _falls_at(whole, short) - setup.lead
        return cls(setup, recorded, short, falls)

    @cached_property
    def _energy_from(self) -> NDArray[np.float64]:
        """The energy the band holds from each sample of its signal on, times fs."""
        q = self.squared.q[: self.squared.span.stop]
        energy = np.zeros(q.size + 1)
        np.cumsum(q[::-1], out=energy[-2::-1])
        return energy

    def _stretch(self, first: NDArray[np.intp], last: NDArray[np.intp]) -> _Stretches:
        """The band from samples of its signal to others."""
        size = np.maximum(last - first, 1)
        power = (self._energy_from[first] - self._energy_from[last]) / size
        dof = 2.0 * self.setup.bandwidth * size / self.squared.fs
        return _Stretches(power, np.asarray(dof, dtype=np.float64))

    def falls_at(self, falls: NDArray[np.intp]) -> NDArray[np.bool_]:
        """Whether the band falls at samples of its signal by more than its decay does.

        What it holds over :data:`_SHARED_FALL_TENTHS` tenths of what is read of it up to
        there is compared with as much before it, and with as much from one smoothing
        window after the fall on (:func:`_loses_more_than_a_decay`). The fall lies
        before the last tenth of the band, as one of its own does.

        :param falls: The samples.
        """
        span = self.squared.span
        tail = span.stop - self.squared.band.tail
        stop = falls - self.setup.guard
        inside = (span.start + _MIN_BAND_SAMPLES <= stop) & (stop < tail)
        size = _SHARED_FALL_TENTHS * NOISE_TAIL_FRACTION * (stop - span.start)
        size = np.where(inside, np.maximum(np.rint(size), 1.0), 1.0).astype(np.intp)
        stop = np.where(inside, stop, span.start + 2)
        resumes = np.minimum(falls + span.smooth, tail)
        lost = _loses_more_than_a_decay(
            self._stretch(stop - 2 * size, stop - size),
            self._stretch(stop - size, stop),
            self._stretch(resumes, np.minimum(resumes + size, span.stop)),
            (resumes - stop + size) / size,
        )
        return np.asarray(inside & lost)

    def may_hide_a_fall(self) -> bool:
        """Whether a band that shows no fall of its background can hold one.

        Asked before the other bands are read for it: whether it falls
        (:meth:`falls_at`) at one of :data:`_SHARED_FALL_PLACES` places, from where it
        first lies as far under its peak as a 5.3.3 line needs to be drawn, which starts
        5 dB under the peak and ends 10 dB over the level the band falls from.
        """
        band, span = self.squared.band, self.squared.span
        if span.usable < _MIN_BAND_SAMPLES:
            return False
        peak = int(np.argmax(band.levels))
        least = float(band.levels[peak]) - _LINE_START_BELOW_PEAK_DB - TRUST_MARGIN_DB
        low = np.flatnonzero(band.levels[peak:] <= least)
        if not low.size:
            return False
        places = np.linspace(
            span.start + peak + int(low[0]),
            span.stop - band.tail + self.setup.guard,
            _SHARED_FALL_PLACES,
        )
        return bool(np.any(self.falls_at(places.astype(np.intp))))

    def _falls_by_its_own_decay(self) -> bool:
        """Whether the level it holds before a fall can be a slower part of its decay.

        Such a level is no background of the band (:func:`_is_its_own_decay`), which
        it is in a record known to hold one decay alone.
        """
        band, bandwidth = self.squared, self.setup.bandwidth
        if band.verdict.kind == "decay":
            return False
        one = SquaredBand(band.q, band.fs, band.span, Verdict(), known=band.band)
        return (
            _background_falls(band, bandwidth) is None
            and _background_falls(one, bandwidth) is not None
        )

    def ending_as(self, squared: SquaredBand) -> Self:
        """The same band of the record, ending where another reading of it does."""
        return type(self)(self.setup, self.recorded, squared, self.falls)

    def to_the_fall_of_others(self, at: int) -> SquaredBand | None:
        """The band read to where the background falls in the other ones.

        Up to there less the samples at the end of a record that a reversed filter
        leaves unused (:data:`END_GUARD_BANDWIDTHS`), for it brings the fall that much
        forward. The band has to fall there itself (:meth:`falls_at`), and the level it
        then ends at to be the one its decay met, which lies under it
        (:func:`_decay_is_under`).

        :param at: The sample of the record they fall at.
        :return: The signal up to the fall; ``None`` for a band that does not fall.
        """
        falls = self.setup.lead + at
        if not self.falls_at(np.array([falls]))[0]:
            return None
        short = self.squared.read_to(falls - self.setup.guard)
        if not _decay_is_under(short.band) or self._falls_by_its_own_decay():
            return None
        return _as_one_decay_if_it_stops(short)


def _one_fall(falls: Sequence[int], enough: int, within: float) -> int | None:
    """The middle of the falls of enough bands that lie close together, if they do.

    Of as many falls as are enough, those that lie closest to their middle one, so that
    what other bands show at other times does not count.

    :param falls: The samples the bands fall at, in order.
    :param enough: How many bands have to fall together.
    :param within: How far, in samples, each can lie from the middle one.
    """
    furthest, one = within, None
    for first in range(len(falls) - enough + 1):
        near = falls[first : first + enough]
        middle = float(np.median(near))
        apart = max(middle - near[0], near[-1] - middle)
        if apart <= furthest:
            furthest, one = apart, round(middle)
    return one


@dataclass
class _BandsTogether:
    """The bands of a record, and the fall of its background that several show.

    A background that falls at once, as that of a machine that is switched off while
    the record runs, falls in every band at one time. The narrow bands at the bottom
    of an analysis hold too few cells of the level, or their line is bent by it, and
    show nothing (:func:`_background_falls`): their decay is then read down to the
    level the record ends at, which it never met. What the other bands show says when.

    Asked of a band that shows no fall and can hold one
    (:meth:`_ReadToItsEnd.may_hide_a_fall`). The others are then read, the highest
    first, until enough of them agree and the band falls where they do: machines can
    stop one after another, each heard in some of the bands. Where each falls is kept in
    every case, and its reading for its own turn as long as the readings kept fit in
    :data:`_BYTES_OF_BANDS_HELD`; a band past that is read again on its turn. An
    analysis that reads its bands from the highest down
    (:meth:`phonometry.room.acoustics._Record.of_each_band`) finds those over the
    one that asks read already.

    The noise that a linear deconvolution leaves in each band ends at another time in
    each (ISO 18233:2006, B.5), and so do bands gated one after another: further apart
    than :data:`_ONE_FALL_S` they show no fall together, as after a sweep of some
    seconds. After one of half a second or less they can. A band read alone has no other
    to ask, nor has the one a part of a record is cut for.

    :ivar how: How they are read.
    """

    how: _HowRead
    _falls: dict[int, int | None] = field(default_factory=dict, init=False, repr=False)
    _held: dict[int, _ReadToItsEnd] = field(
        default_factory=dict, init=False, repr=False
    )

    def read(self, record: _BandRecord) -> _ReadToItsEnd:
        """One band, read to where its background falls, in it or in the others.

        :param record: The record and the band.
        """
        band = self._held.pop(record.index, None)
        if band is None:
            band = _ReadToItsEnd.of(record, self.how)
        self._falls[record.index] = band.falls
        if (
            band.falls is not None
            or record.bank is None
            or record.stopped_short
            or record.given.of_one_band
            or band.squared.verdict.kind not in _ASKED_WHERE_THEIR_BACKGROUND_FALLS
            or not band.may_hide_a_fall()
        ):
            return band
        for at in self._falls_together(record, record.bank.n_bands):
            short = band.to_the_fall_of_others(at)
            if short is not None:
                return band.ending_as(short)
        return band

    def _falls_together(self, record: _BandRecord, bands: int) -> Iterator[int]:
        """The samples of the record at which enough of its bands fall together.

        Enough are :data:`_BANDS_THAT_FALL` of the bands, and two at least
        (:func:`_one_fall`). Machines switched off one after another are a fall each, and
        what falls in some bands at other times takes nothing from those that fall
        together. Each fall is given once, when enough bands are found to show it, and no
        more bands are read for the next one unless it is asked for. None are once those
        left are too few.

        :param record: The record, and the band that asks.
        :param bands: How many bands are read together.
        """
        enough = max(2, math.ceil(_BANDS_THAT_FALL * bands))
        within = _ONE_FALL_S * record.fs
        falls: list[int] = []
        found: list[int] = []
        for index in reversed(range(bands)):
            at = self._fall_of(
                _BandRecord(record.given, record.source, record.bank, index)
            )
            if at is not None and all(abs(at - fall) > within for fall in found):
                bisect.insort(falls, at)
                together = _one_fall(falls, enough, within)
                if together is not None:
                    yield together
                    found.append(together)
                    falls = [fall for fall in falls if abs(fall - together) > within]
            if len(falls) + index < enough:
                return

    def _fall_of(self, record: _BandRecord) -> int | None:
        """The sample of the record at which one of its bands shows a fall."""
        index = record.index
        if index not in self._falls:
            band = _ReadToItsEnd.of(record, self.how)
            self._falls[index] = band.falls
            # Of a band the squared signal, what it is smoothed to and its levels.
            size = 3 * sum(each.recorded.q.nbytes for each in self._held.values())
            if size + 3 * band.recorded.q.nbytes <= _BYTES_OF_BANDS_HELD:
                self._held[index] = band
        return self._falls[index]


def _last_fall(
    line: tuple[float, float],
    window: int,
    fs: float,
    noise: float,
    size: int,
    *,
    under: float = 0.0,
) -> tuple[int, int]:
    """Smoothed windows from t0 of a line to where it has fallen ``under`` dB under the noise.

    t0 is where the line stands 10 dB over the noise (5.3.3). The last index
    comes before the first where the stretch holds no window.
    """
    slope, intercept = line
    crossing_time = (_level_db(noise) - intercept) / slope
    first = max(
        math.ceil((crossing_time + _LATE_RATE_SPAN_DB / slope) * fs - 0.5 * window), 0
    )
    last = min(
        math.floor((crossing_time - under / slope) * fs - 0.5 * window), size - 1
    )
    return first, last


def _line_before_noise(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> tuple[float, float] | None:
    """Line through the response less the noise between t0 and t1 of a line (5.3.3).

    ``None`` where that stretch holds too few windows over the noise or does
    not decay.
    """
    first, last = _last_fall(line, window, fs, noise, smoothed.size)
    return _line_over_noise(smoothed, first, last, window, fs, noise)


def _line_down_to_noise(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> tuple[float, float] | None:
    """Line through the response less the noise from t0 of a line to where the band meets the noise.

    From t0 of ``line`` to the first smoothed window at or after its t1 that
    holds no more than the noise, or to the last window where none does:
    all the band holds over the noise after t0, where the stretch from t0
    to t1 of a line that follows the first slope of a decay of two holds
    the bend alone. ``None`` as :func:`_line_before_noise`.
    """
    first, last = _last_fall(line, window, fs, noise, smoothed.size)
    if last < first:
        return None
    met = np.flatnonzero(smoothed[last:] <= noise)
    end = last + int(met[0]) if met.size else smoothed.size - 1
    return _line_over_noise(smoothed, first, end, window, fs, noise)


def _line_over_noise(
    smoothed: NDArray[np.float64],
    first: int,
    last: int,
    window: int,
    fs: float,
    noise: float,
) -> tuple[float, float] | None:
    """Least-squares line through 10 lg of the smoothed band less the noise, ``first`` to ``last``.

    ``None`` where the stretch holds too few windows over the noise or does
    not decay.
    """
    if last < first:
        return None
    excess = smoothed[first : last + 1] - noise
    above = np.flatnonzero(excess > 0.0)
    if above.size < max(_MIN_LATE_RATE_POINTS, int(_MIN_LATE_RATE_S * fs)):
        return None
    times = np.asarray((above + first + 0.5 * window) / fs, dtype=np.float64)
    late, intercept, _ = _line(times, 10.0 * np.log10(excess[above]))
    if math.isnan(late) or late >= NO_DECAY_SLOPE_DB_PER_S:
        return None
    return late, intercept


def _meets_noise(line: tuple[float, float], noise_db: float) -> float:
    """Seconds from the start of the integration to t1, where a line meets the noise."""
    return (noise_db - line[1]) / line[0]


def _line_between(
    one: tuple[float, float], other: tuple[float, float], noise_db: float
) -> tuple[float, float]:
    """The line whose t0 and t1 are the means of those of two lines (5.3.3).

    t1 is where a line meets the noise and t0 where it stands 10 dB over it.
    """
    meets_one = (noise_db - one[1]) / one[0]
    meets_other = (noise_db - other[1]) / other[0]
    meets = 0.5 * (meets_other + meets_one)
    start = 0.5 * (
        meets_other
        + _LATE_RATE_SPAN_DB / other[0]
        + meets_one
        + _LATE_RATE_SPAN_DB / one[0]
    )
    rate = -_LATE_RATE_SPAN_DB / (meets - start)
    return rate, noise_db - rate * meets


def _late_slope(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> float:
    """Rate of the last 10 dB above the noise, or the line's own (5.3.3).

    The rate C is computed with: that "given by the squared impulse response
    between t0 and t1, where t0 is the time corresponding to a level 10 dB
    higher than the level at t1". Read from the smoothed response less the
    noise, and taken only when it has enough points and stays within a factor
    of two of the line's.
    """
    slope = line[0]
    drawn = _line_before_noise(line, smoothed, window, fs, noise)
    lowest, highest = _LATE_RATE_BOUNDS
    if drawn is not None and lowest <= settled(drawn[0] / slope) <= highest:
        return drawn[0]
    return slope


def _held_over_line(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> float | None:
    """Energy a band holds where its line meets the noise, over what the line holds there.

    Both from t0 of the line to where it has fallen
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under the noise, the
    band's less the noise. ``None`` where that stretch holds no window.
    """
    first, last = _last_fall(
        line, window, fs, noise, smoothed.size, under=TRUST_MARGIN_DB
    )
    if last <= first:
        return None
    slope, intercept = line
    times = (np.arange(first, last + 1) + 0.5 * window) / fs
    drawn = float(np.sum(10.0 ** ((intercept + slope * times) / 10.0)))
    if drawn <= 0.0:
        return None
    return float(np.sum(smoothed[first : last + 1] - noise)) / drawn


def _representative_line(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    *,
    usable: int,
    tail: int,
) -> tuple[float, float]:
    """The 5.3.3 line, through a part of the response representative where it meets the noise.

    ISO 3382-1:2009, 5.3.3 takes t1 where the noise meets "a sloping line
    through a representative part of the squared impulse response". The line
    of :func:`_decay_line`, fitted from 5 dB under the maximum, is that part
    of a decay of one slope. On a decay of two it follows the first and
    meets the noise while the band still stands over it: the integration
    stops early, the tail C continues a rate the band no longer has, and the
    tenth read as the background after the decay
    (:func:`_background_after_decay`) is still the decay.

    The line is asked whether it represents the band where it meets the
    noise. From its t0, where it stands 10 dB over the noise, to where it
    has fallen :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under it, a
    band that follows the line holds, less the noise, what the line holds
    (:func:`_held_over_line`), and one that decays more slowly there holds
    more. Over :data:`_OVER_ITS_LINE` times as much, the band is first asked
    whether all it holds over the noise after t0 is a decay: a line through
    the response less the noise from t0 to where the band meets the noise
    (:func:`_line_down_to_noise`) must fall and meet the noise before the
    tenth the noise is read from. A band that rests on a level over that
    tenth, as over a noise louder during the decay than where the record
    ends, has no such line, and keeps the line it came with.

    The line is then drawn again through the response less the noise between
    its t0 and its t1, the stretch 5.3.3 reads the rate of C from
    (:func:`_line_before_noise`), and that line again between its own t0 and
    t1, as Lundeby et al. (1995) iterate the point where the decay meets the
    noise, until a line lies within :data:`_SETTLED_WITHIN_DB` of the line
    it was drawn from, at its own t1 and at its own t0. Two things keep that
    from settling on a decay of two slopes, and each has its remedy. Between
    t0 and t1 of a line that follows the first slope the band holds the bend
    or the first of the slower part, a fraction of a second in which the
    response less the noise need not fall, or falls so slowly that its line
    meets the noise long after the band does. Of that line and the one
    through all the band holds over the noise, the first drawn is the one
    that meets the noise sooner: a t1 taken too soon costs the band range,
    and one taken too late integrates the noise as decay. The line through
    all the band holds is the later of the two where the noise fades towards
    the end of the record and the band stands over its last tenth for
    seconds, and the line through the stretch is the later where that
    stretch holds too little of the slower part to show its rate. And two
    lines drawn from one another can alternate, each a decibel or two from
    the other, without end: from the third line on, a line is drawn between
    the means of the t0 and of the t1 of the last two (:func:`_line_between`).

    The line drawn is taken only where the record shows it meeting the
    noise: it settled within :data:`_MAX_LINES_DRAWN` lines; it has fallen
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under the noise before
    the tenth the noise is read from begins, so that the record holds its
    background following the decay (4.2.2.3) and the band is compared with
    the line over the whole of that stretch; the band holds there no more
    than :data:`_OVER_ITS_LINE` times what the line holds; and what it holds
    from the t1 of the first line on is not a background that stands and
    steps down (:func:`_stops_as_a_level`). Anywhere else the line of
    :func:`_decay_line` is returned as it came, and the band is read as it
    was before this function: a noise that fades towards the end of the
    record, a slower part the record does not follow down to its background,
    a stretch from t0 to t1 shorter than the smoothing window. A slower part
    that holds, over that stretch, no more than the line itself does is not
    told from a decay of one slope either.

    :param line: Slope in dB/s and intercept in dB of the line of
        :func:`_decay_line`.
    :param smoothed: Moving mean of the squared signal over ``window``
        samples, from the start of the integration; where the record sounds
        again, only the windows that end before it does.
    :param window: Samples in the smoothing window.
    :param fs: Sample rate in Hz.
    :param noise: Noise power the line meets.
    :param usable: Usable samples of the record from the start of the
        integration.
    :param tail: Samples of the tenth the noise is read from.
    :return: The line the integration is cut with: ``line`` itself, the
        same object, wherever no other is taken.
    """
    slope, intercept = line
    noise_db = _level_db(noise)
    if round((noise_db - intercept) / slope * fs) >= usable - tail:
        return line
    first, last = _last_fall(line, window, fs, noise, smoothed.size)
    if last - first + 1 < window:
        return line
    held = _held_over_line(line, smoothed, window, fs, noise)
    if held is None or settled(held) <= _OVER_ITS_LINE:
        return line
    whole = _line_down_to_noise(line, smoothed, window, fs, noise)
    if whole is None or round(_meets_noise(whole, noise_db) * fs) >= usable - tail:
        return line
    drawn = _settled_line(line, whole, smoothed, window, fs, noise, usable - tail)
    if drawn is None:
        return line
    under = (noise_db - drawn[1]) / drawn[0] - TRUST_MARGIN_DB / drawn[0]
    if math.ceil(under * fs) > usable - tail:
        return line
    held = _held_over_line(drawn, smoothed, window, fs, noise)
    if held is None or settled(held) > _OVER_ITS_LINE:
        return line
    if _stops_as_a_level(line, drawn, smoothed, window, fs, noise):
        return line
    return drawn


def _settled_line(
    line: tuple[float, float],
    whole: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    before: int,
) -> tuple[float, float] | None:
    """The line drawn again from its own t0 and t1 until it settles.

    The iteration of :func:`_representative_line`.

    :param line: The line of :func:`_decay_line` it starts from.
    :param whole: The line through all the band holds over the noise
        (:func:`_line_down_to_noise`), drawn first where it meets the noise
        sooner than the one from the t0 and t1 of ``line``.
    :param smoothed: Moving mean of the squared signal.
    :param window: Samples in the smoothing window.
    :param fs: Sample rate in Hz.
    :param noise: Noise power the lines meet.
    :param before: Samples from the start of the integration to the tenth the
        noise is read from, which a line that has not settled may not reach.
    :return: The first line within :data:`_SETTLED_WITHIN_DB` of the one it
        was drawn from, or ``None`` where none is within
        :data:`_MAX_LINES_DRAWN`.
    """
    noise_db = _level_db(noise)
    again = _line_before_noise(line, smoothed, window, fs, noise)
    if again is None or _meets_noise(again, noise_db) > _meets_noise(whole, noise_db):
        again = whole
    drawn = line
    for _ in range(_MAX_LINES_DRAWN):
        if settled(_lines_apart(drawn, again, noise_db)) < _SETTLED_WITHIN_DB:
            return again
        if round(_meets_noise(again, noise_db) * fs) >= before:
            return None
        drawn = again if drawn is line else _line_between(drawn, again, noise_db)
        again = _line_before_noise(drawn, smoothed, window, fs, noise)
        if again is None:
            return None
    return None


def _lines_apart(
    drawn: tuple[float, float], again: tuple[float, float], noise_db: float
) -> float:
    """How far two lines lie apart, in dB: the larger gap at the t1 and t0 of the second."""
    late, intercept = again
    meets = _meets_noise(again, noise_db)
    start = meets + _LATE_RATE_SPAN_DB / late
    return max(
        abs(drawn[1] + drawn[0] * meets - noise_db),
        abs(drawn[1] + drawn[0] * start - (intercept + late * start)),
    )


def _stops_as_a_level(
    line: tuple[float, float],
    drawn: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> bool:
    """Whether what a band holds past its first line is a level that stops, not a decay.

    5.3.3 takes the background as steady. Where it steps down before the last
    tenth, a door closed or a machine stopped while the record runs, the band
    rests on the louder background from the t1 of its first line to the step,
    and a line from that level to the noise read past the step can pass for
    that of a slower part. The slower part falls all the way at the rate of
    its line; the background stands, and falls at once. A band shown to hold
    such a fall is also read to it (:func:`_background_falls`); one whose fall
    is not shown there keeps here the line of its decay.

    From the t1 of ``line`` to where ``drawn`` has fallen
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under the noise, the
    mean levels of up to :data:`_STEP_CELLS` cells, none shorter than the
    smoothing window, are held against ``drawn`` over the noise and against
    two levels, each the mean of its cells, with the step where they fit
    best. The band is a level that stops where the two leave less than
    :data:`_STEP_OVER_LINE` of the squared residual the line leaves, the
    step is of more than :data:`_STEP_DB`, and a line through the cells
    before it falls at less than :data:`_LEVEL_FALL_OVER_LINE` of the rate of
    ``drawn``. ``False`` where the stretch holds fewer than
    :data:`_MIN_STEP_CELLS` cells, or the first level fewer than
    :data:`_MIN_LEVEL_CELLS`: too few to tell one from the other.
    """
    noise_db = _level_db(noise)
    slope, intercept = drawn
    first = max(math.ceil(_meets_noise(line, noise_db) * fs - 0.5 * window), 0)
    under = _meets_noise(drawn, noise_db) - TRUST_MARGIN_DB / slope
    last = min(math.floor(under * fs - 0.5 * window), smoothed.size - 1)
    count = min((last - first) // window, _STEP_CELLS)
    if count < _MIN_STEP_CELLS:
        return False
    edges = np.linspace(first, last, count + 1).astype(np.intp)
    means = np.add.reduceat(smoothed[: edges[-1]], edges[:-1]) / np.diff(edges)
    levels = 10.0 * np.log10(np.maximum(means, _TINY))
    times = np.asarray(
        (0.5 * (edges[:-1] + edges[1:]) + 0.5 * window) / fs, dtype=np.float64
    )
    decay = 10.0 * np.log10(10.0 ** ((intercept + slope * times) / 10.0) + noise)
    along = float(np.sum((levels - decay) ** 2))
    left = [
        float(np.var(levels[:at])) * at + float(np.var(levels[at:])) * (count - at)
        for at in range(2, count - 1)
    ]
    at = 2 + int(np.argmin(left))
    if at < _MIN_LEVEL_CELLS or settled(min(left)) >= settled(_STEP_OVER_LINE * along):
        return False
    step = float(np.mean(levels[:at]) - np.mean(levels[at:]))
    fall, _, _ = _line(times[:at], levels[:at])
    return bool(
        settled(step) > _STEP_DB and settled(fall / slope) < _LEVEL_FALL_OVER_LINE
    )


#: What the broadband response of a record says of its decay
#: (:attr:`Verdict.kind`): one decay; a steady sound that stops; separate
#: arrivals with no decay between them; a sound that starts again after the
#: decay; a decay that stops above its background.
VerdictKind = Literal["decay", "steady", "arrivals", "resounds", "stopped"]

#: A stretch of the broadband response holds separate arrivals only when it
#: stands this many decibels over the noise: the 5 dB under its maximum a
#: 5.3.3 line starts at, the 10 dB of fall over which 5.3.3 reads the rate
#: of its tail C (t0 to t1, "a level 10 dB higher than the level at t1"),
#: and the 10 dB it keeps clear of the noise: under it a line falls less
#: than that and does not tell a decay.
_ARRIVALS_OVER_NOISE_DB = _LINE_START_BELOW_PEAK_DB + 2.0 * TRUST_MARGIN_DB

#: Standard deviations of its own sum that what a background holds over its
#: mean may reach between the end of a decay and where the decay's line meets
#: the noise, for the record to hold nothing there: the normal quantile of
#: P = 8.2e-26, the chance that the smoothed power of a noise stands 10 dB
#: over its mean (:func:`_sound_parts`, 16 degrees of freedom at least). The
#: squared samples of a Gaussian background vary by twice the square of their
#: mean, so n of them sum to n N within N (2 n)^(1/2) per standard deviation.
_NOTHING_AFTER_STOP_Z = 10.44

#: Where a steady sound that stops is searched for its stop, after the last
#: sample of the curve it is set against, as a share of the span of that
#: curve: from a millionth of it, a stop at the last sample, to a thousand
#: times it, a sound that holds its level over the whole curve. The search
#: takes this many points between the two on a logarithmic scale, and then
#: narrows on the best of them.
_STEADY_STOP_SPAN = (1e-6, 1e3)
_STEADY_STOP_POINTS = 61

#: Stretches of time a curve is cut into, twice over, before a steady sound is
#: searched for in it (:func:`_least_steady_misses`): this many of one length, and
#: this many that grow away from its end, where the curve of a steady sound bends.
#: The spans of its stop are cut twice as finely as the search samples them.
_STEADY_CELLS = 96

#: Samples up to which a curve is searched at once: the search then costs no more
#: than the bound that would spare it.
_STEADY_SEARCHED_SAMPLES = 256

#: What the bound is asked to stand over the error of the line, for its own
#: rounding and that of the search never to decide between them.
_STEADY_BOUND_MARGIN = 1e-6

#: The share of the broadband curve, in dB under its whole energy, that the
#: background of a record ending in it may hold for the first 10 dB of that
#: curve to say whether they are a steady sound: those 10 dB, and the 10 dB
#: a reading keeps clear of what is not the sound. The background floors the
#: backward integral most at its start, by the noise power of the last tenth
#: times the span of the record. A decay in a narrow band of white noise
#: stands a few decibels over that noise in broadband, and its broadband
#: curve is the background, which keeps its level to the end of the record.
_STEADY_CURVE_CLEAR_DB = _EDT_LOWER_DB - TRUST_MARGIN_DB

#: Samples a part of a curve must hold to be asked whether a steady sound
#: describes it better than a line: one more than the two the line has
#: free, as the steady sound has one.
_STEADY_MIN_POINTS = 3


def _keeps_its_rate(rate_kept: float) -> bool:
    """Whether a fall keeps the rate it starts with, as a decay does.

    Within the factor of two either way by which the rate of the tail of a
    decay is taken for that of its line or not (:data:`_LATE_RATE_BOUNDS`),
    here the line over the fall against its first 5 dB (:func:`_rate_kept`).
    """
    if math.isnan(rate_kept):
        return False
    lowest, highest = _LATE_RATE_BOUNDS
    return bool(lowest <= settled(rate_kept) <= highest)


@dataclass(frozen=True)
class Verdict:
    """What the broadband response says of the decay of a record (A.3.4).

    Read once per record (:func:`record_verdict`) on the squared broadband
    response from the direct sound on, smoothed over :data:`MIN_SMOOTH_S`,
    the boxcar of a broadband 5.3.3 line, against the background noise of
    5.3.3, which this library reads as the mean of the last tenth of the
    record (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`). It holds
    what was measured; :attr:`kind` reads the verdict from it.

    :ivar steadiness: How much better a steady sound that stops describes
        the start of the curve than a straight line does
        (:func:`_steady_gain`), in dB²; positive for a steady sound. Of the
        curve of the sound that follows a silence, where the record falls
        silent inside the first 10 dB of its own
        (:func:`_steadiness_after_silence`). ``-inf`` where it was not
        asked.
    :ivar peak_over_noise: Power of the tallest stretch of the smoothed
        response over the noise.
    :ivar longest_fall: Samples over which the stretch that falls longest
        does so, from 5 dB under its maximum to 10 dB over the noise; ``-1``
        where none falls that far.
    :ivar window: Samples of the smoothing window.
    :ivar falling: How many stretches fall over that part.
    :ivar beside_arrivals: The most that a stretch too low over the noise
        to show a fall holds outside the window at its maximum
        (:func:`_beside_arrivals`), in standard deviations of the sum of as
        many samples of the background; 0 where none stands that low.
    :ivar rate_kept: Rate of the fall of the only stretch that falls over
        the rate of its first 5 dB (:func:`_rate_kept`): 1 for a decay,
        which keeps its rate. NaN where it was not asked: more or fewer
        than one stretch falls, or one falls for longer than the window.
    :ivar spans: ``(first, last)`` samples of the record of each sound that
        starts after the decay has met its background.
    :ivar resumes: Seconds from the direct sound at which the first of them
        starts; NaN where none does.
    :ivar lacking: Level, under the whole energy and the decay together, in
        dB, of the decay the record lacks after its sound stops; ``-inf``
        where it does not stop.
    :ivar stops: Seconds from the direct sound at which its sound stops
        while its decay line still stands 10 dB over the noise; NaN where it
        does not.
    :ivar decay_over_noise: Power of the smoothed maximum of the stretch
        read as the decay, the sound that holds the most energy over the
        noise or the one it is the direct sound of
        (:func:`_is_direct_sound`), less the direct sound it starts with
        (:func:`_at_its_rise`), over the noise; 0 where none was read.
    :ivar decay_slope: Slope, in dB per second, of the 5.3.3 line through
        that stretch (:func:`_decay_line`); NaN where it offers none, where
        the line it offers is what an arrival rings after another one, or
        where none was read.
    :ivar meeting: Seconds from the direct sound at which that line meets the
        noise, or at which the stretch ends where it offers none; NaN where
        no stretch was read as the decay, or where the record holds no noise
        before its sound (:func:`_noise_before`) and so no background a
        decay is seen to meet (4.2.2.3).
    :ivar before: For a record that sounds again, the verdict of the record
        cut where it does (:func:`record_verdict`); ``None`` otherwise. The
        cut record can sound again itself, and then carries its own.
    :ivar faded: For a record that ends under the background its decay met,
        faded out or gated (:func:`_under_its_background`), the seconds from
        the direct sound at which it is read to end: every band ends there
        (:func:`integrate`); NaN otherwise.
    :ivar still_decays: For a record of one decay that ends over the background
        it holds before its direct sound, whether its broadband response still
        decays where the record ends (:func:`_still_decays`).
    :ivar over_arithmetic: Whether the record holds arrivals, or sounds again, only
        over a background raised above what the arithmetic of a computation leaves
        (:func:`_asked_over_the_arithmetic`). It is then not cut where it sounds
        again, and its bands are integrated whole.
    """

    steadiness: float = -math.inf
    peak_over_noise: float = 0.0
    longest_fall: int = -1
    window: int = 1
    falling: int = 0
    beside_arrivals: float = 0.0
    rate_kept: float = math.nan
    spans: tuple[tuple[int, int], ...] = ()
    resumes: float = math.nan
    lacking: float = -math.inf
    stops: float = math.nan
    decay_over_noise: float = 0.0
    decay_slope: float = math.nan
    meeting: float = math.nan
    before: Verdict | None = None
    faded: float = math.nan
    still_decays: bool = False
    over_arithmetic: bool = False

    @property
    def kind(self) -> VerdictKind:
        """What the record holds, read in this order.

        - ``"steady"``: the start of its curve is a steady sound that stops;
        - ``"arrivals"``: a stretch stands :data:`_ARRIVALS_OVER_NOISE_DB`
          over the noise, none falls for longer than the window, none too
          low to show a fall holds more than one window of arrivals does
          (:data:`_NOTHING_AFTER_STOP_Z`), and
          they are not one sound that falls as a decay does: none falls at
          all, two or more do, or the one that does keeps no rate
          (:func:`_keeps_its_rate`). Or the stretch read as the decay
          stands that far over the noise and offers no 5.3.3 line: a decay
          that does always offers one, and what an arrival rings through
          the measuring chain after another arrival is no such line;
        - ``"resounds"``: a sound starts after the decay has met its
          background;
        - ``"stopped"``: its sound stops above its background;
        - ``"decay"``: one decay, read as 5.3.3 reads it.
        """
        if self.steadiness > 0.0:
            return "steady"
        one_decay = self.falling == 1 and _keeps_its_rate(self.rate_kept)
        if (
            10.0 * math.log10(max(self.peak_over_noise, _TINY))
            >= _ARRIVALS_OVER_NOISE_DB
            and self.longest_fall <= self.window
            and settled(self.beside_arrivals) <= _NOTHING_AFTER_STOP_Z
            and not one_decay
        ) or (
            10.0 * math.log10(max(self.decay_over_noise, _TINY))
            >= _ARRIVALS_OVER_NOISE_DB
            and math.isnan(self.decay_slope)
        ):
            return "arrivals"
        if self.spans:
            return "resounds"
        if not math.isnan(self.stops):
            return "stopped"
        return "decay"

    @property
    def level(self) -> float:
        """The level under the whole energy, in dB, decay times keep 10 dB clear of.

        ``+inf`` for a steady sound or separate arrivals, which hold no decay
        time; the level of the decay the record lacks after its sound stops,
        when it does; ``-inf`` otherwise.
        """
        kind = self.kind
        if kind in {"steady", "arrivals"}:
            return math.inf
        if kind in {"resounds", "stopped"}:
            return self.lacking
        return -math.inf

    @property
    def time(self) -> float:
        """Seconds from the direct sound at which the record sounds again or stops."""
        kind = self.kind
        if kind == "resounds":
            return self.resumes
        if kind == "stopped":
            return self.stops
        return math.nan

    def with_decay(self, over_noise: float, slope: float) -> Self:
        """The same reading with the stretch read as the decay.

        :param over_noise: Its :attr:`decay_over_noise`.
        :param slope: Its :attr:`decay_slope`.
        """
        return replace(self, decay_over_noise=over_noise, decay_slope=slope)

    def with_sequel(
        self,
        *,
        spans: tuple[tuple[int, int], ...],
        resumes: float,
        lacking: float,
        stops: float,
        meeting: float,
    ) -> Self:
        """The same reading with what follows the decay, each under its own name."""
        return replace(
            self,
            spans=spans,
            resumes=resumes,
            lacking=lacking,
            stops=stops,
            meeting=meeting,
        )

    def of_one_decay(self) -> Self:
        """The same reading for a band whose decay meets a background of its own.

        Of a record whose sound stops: the band lacks nothing of its decay there.
        """
        return replace(self, lacking=-math.inf, stops=math.nan)

    def of_a_computation(self) -> Self:
        """The same reading, taken over what the arithmetic of a computation leaves."""
        return replace(self, over_arithmetic=True)

    def cut_before(self, before: Verdict) -> Self:
        """The same reading with that of the record cut where it sounds again."""
        return replace(self, before=before)


@dataclass(frozen=True)
class _Part:
    """A stretch of the smoothed broadband response above its background.

    :ivar start: First index of the smoothed squared response in the stretch.
    :ivar stop: One past its last index.
    :ivar peak: Index of its maximum.
    :ivar excess: Energy the stretch holds over the background noise.
    :ivar sound: Whether it stays 10 dB over the background longer than
        the smoothing window: a sound, not a single arrival.
    """

    start: int
    stop: int
    peak: int
    excess: float
    sound: bool


def _sound_parts(
    smoothed: NDArray[np.float64],
    segment: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
    end: int,
) -> list[_Part]:
    """The stretches of the broadband response between meetings with its background.

    The response meets its background where its smoothed power falls to the
    background noise of 5.3.3, which this library reads as the mean of the
    last tenth of the record
    (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`). A stretch above
    it that reaches 10 dB over it holds sound: the bottom of the part 5.3.3
    fits its line to, and more than the smoothed power of a noise rises
    (16 degrees of freedom at least: P = 8e-26). Only what comes before the
    last tenth is read. A stretch that stays 10 dB over the background for
    no longer than the window is one arrival: the window around one sample
    is that long. An arrival of two samples or more is a sound, and the
    energy it holds is what a decay time keeps clear of
    (:func:`analyse_band`).
    """
    if math.isnan(noise) or noise <= 0.0 or end <= 0:
        return []
    head = smoothed[:end]
    above = head > noise
    edges = np.flatnonzero(
        np.diff(np.concatenate(([False], above, [False])).astype(np.int8))
    )
    loud = noise * 10.0 ** (TRUST_MARGIN_DB / 10.0)
    parts = []
    for first, last in zip(edges[::2], edges[1::2], strict=True):
        stretch = head[first:last]
        if float(np.max(stretch)) < loud:
            continue
        held = segment[first : last + window - 1]
        lasting = int(np.count_nonzero(stretch >= loud))
        parts.append(
            _Part(
                start=int(first),
                stop=int(last),
                peak=int(first) + int(np.argmax(stretch)),
                excess=float(np.sum(held - noise)) / fs,
                sound=lasting > window,
            )
        )
    return parts


def _fall(part: _Part, levels: NDArray[np.float64], noise: float) -> int:
    """Samples over which a stretch falls through the part 5.3.3 fits its line to.

    From 5 dB under its maximum to 10 dB over the noise; ``-1`` where it
    does not fall that far.

    :param part: The stretch.
    :param levels: The levels of the smoothed squared response, in dB.
    :param noise: Noise power.
    """
    levels = levels[part.peak : part.stop]
    fitted = np.flatnonzero(
        (levels <= levels[0] - _LINE_START_BELOW_PEAK_DB)
        & (levels >= _level_db(noise) + TRUST_MARGIN_DB)
    )
    return int(fitted[-1] - fitted[0]) if fitted.size else -1


def _held_fall(levels: NDArray[np.float64], noise: float) -> int:
    """Samples over which a stretch falls after it last holds its level.

    From the last sample within 5 dB of its maximum to the last 10 dB over
    the noise; ``-1`` where none stands that far over it. :func:`_fall`
    counts from the first sample 5 dB down, which a held train of uneven
    arrivals meets at its first dip; a sound that holds its level and stops
    falls within the window after its last sample near the top, and a
    decay falls for as long as it lasts.

    :param levels: The levels of the smoothed squared response over the stretch,
        in dB.
    :param noise: Noise power.
    """
    near = np.flatnonzero(levels >= float(np.max(levels)) - _LINE_START_BELOW_PEAK_DB)
    over = np.flatnonzero(levels >= _level_db(noise) + TRUST_MARGIN_DB)
    if not (near.size and over.size):
        return -1
    return int(over[-1] - near[-1])


def _falls_as_arrivals(
    part: _Part,
    smoothed: NDArray[np.float64],
    segment: NDArray[np.float64],
    noise: float,
    ring: float = 0.0,
) -> bool:
    """Whether a stretch falls to its background as fast as arrivals do.

    No longer than the window after it last stands near its top
    (:func:`_held_fall`), whatever it holds under 10 dB over the noise from
    there on, and than what a resonance that rings 60 dB down in ``ring``
    samples takes over that fall.

    :param part: The stretch.
    :param smoothed: The smoothed squared response.
    :param segment: The squared response it was smoothed from.
    :param noise: Noise power.
    :param ring: Samples in which what an arrival rings falls 60 dB.
    :return: Whether it falls so.
    """
    window = segment.size - smoothed.size + 1
    levels = _levels_of(smoothed[part.start : part.stop])
    fall_db = float(np.max(levels)) - _level_db(noise)
    fall_db -= _LINE_START_BELOW_PEAK_DB + TRUST_MARGIN_DB
    return _held_fall(levels, noise) <= window + ring * max(fall_db, 0.0) / 60.0


def _stops_as_arrivals(
    part: _Part,
    smoothed: NDArray[np.float64],
    segment: NDArray[np.float64],
    noise: float,
) -> bool:
    """Whether a stretch stops as arrivals do, and does not decay.

    An arrival, or a train of them, falls from its level to its background
    within the window after its last sample: no longer than the window
    after it last stands near its top (:func:`_falls_as_arrivals`), and from one
    window after its last sample 10 dB over the noise it holds its
    background alone (:func:`_holds_nothing`). A decay falls for as long as
    it lasts, and one heard low over its background, too low to show a
    fall, still holds its energy long after it has sunk under those 10 dB.

    :param part: The stretch.
    :param smoothed: The smoothed squared response.
    :param segment: The squared response it was smoothed from.
    :param noise: Noise power.
    :return: Whether it stops so.
    """
    if not _falls_as_arrivals(part, smoothed, segment, noise):
        return False
    window = segment.size - smoothed.size + 1
    stretch = smoothed[part.start : part.stop]
    loud = noise * 10.0 ** (TRUST_MARGIN_DB / 10.0)
    over = np.flatnonzero(stretch >= loud)
    last = part.start + int(over[-1]) if over.size else part.peak
    return _holds_nothing(segment[last + window : part.stop + window - 1], noise)


def _sound_start(part: _Part, segment: NDArray[np.float64], window: int) -> int:
    """Sample at which the sound of a stretch starts.

    The first sample of the squared response the stretch was smoothed from
    that lies within :data:`ONSET_BELOW_PEAK_DB` of its maximum there, as
    the direct sound of the record is found (A.3.4). The stretch itself
    starts a window earlier, where the window first reaches that sound.
    """
    held = segment[part.start : part.stop + window - 1]
    threshold = float(np.max(held)) * 10.0 ** (-ONSET_BELOW_PEAK_DB / 10.0)
    return part.start + int(np.argmax(held >= threshold))


def _rate_kept(
    part: _Part,
    smoothed: NDArray[np.float64],
    segment: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> float:
    """Rate of the fall of a stretch over the rate of its first 5 dB.

    The window averages the samples ahead of it. From the start of a sound
    no longer than the window, the smoothed response is the energy that
    sound still holds, over the window: its own backward integral. A decay
    keeps its rate there, as the mean of an exponential over a window is
    the same exponential whatever its length: the line 5.3.3 fits, from
    5 dB under the level at the start of the sound to 10 dB over the noise,
    has the rate at which the curve fell those first 5 dB. A sound that
    keeps its level and stops falls them late and then at once, on
    10 lg((tau - t)/tau), the edge of the window: its line is several
    times as steep as its start. One arrival falls them in a sample, and
    what rings after it is many times slower; so do two arrivals inside one
    window when the first holds over two thirds of their energy. Two of
    like height that ring as one sound are not told from a decay of that
    length.

    :param part: The stretch.
    :param smoothed: The smoothed squared response.
    :param segment: The squared response it was smoothed from.
    :param window: Samples of the smoothing window.
    :param fs: Sample rate in Hz.
    :param noise: Noise power.
    :return: The slope of the line over the slope from the start of the
        sound (:func:`_sound_start`) to its first sample 5 dB down, 1 for a
        decay; NaN where the fall holds fewer than three samples, the edge
        of one arrival.
    """
    curve = smoothed[_sound_start(part, segment, window) : part.stop]
    if curve.size < _STEADY_MIN_POINTS:
        return _NAN
    levels = 10.0 * np.log10(np.maximum(curve, _TINY))
    levels -= levels[0]
    floor = _level_db(noise) + TRUST_MARGIN_DB - _level_db(float(curve[0]))
    fitted = np.flatnonzero((levels <= -_LINE_START_BELOW_PEAK_DB) & (levels >= floor))
    if fitted.size < _STEADY_MIN_POINTS:
        return _NAN
    first, last = int(fitted[0]), int(fitted[-1])
    times = np.arange(first, last + 1, dtype=np.float64) / fs
    slope, _, _ = _line(times, levels[first : last + 1])
    if math.isnan(slope):
        return _NAN
    return slope * float(times[0]) / float(levels[first])


def _between_arrivals(power: NDArray[np.float64], noise: float) -> bool:
    """Whether a stretch of a response is at its background most of the time.

    A sound that fills a stretch stands over the background in every
    sample of it. Separate arrivals, a direct sound and reflections as a
    response computed from image sources holds them, leave the record at
    its background between them, as they leave it at exact zeros where
    there is none (:func:`mostly_silence`). The median of the squared
    samples tells the two apart whatever the arrivals hold: read as the
    power of a noise (:data:`_MEDIAN_OVER_MEAN_OF_SQUARE`), it is that of
    the sound where the sound fills more than half of the samples, and that
    of the background where the background does. The stretch is between
    arrivals when both hold, by the margin a sound is told from what is not
    it (:data:`~phonometry.room._shared.TRUST_MARGIN_DB`):

    - that median power does not stand 10 dB over the noise, the level a
      stretch sounds from (:func:`_sound_parts`): most samples are at the
      background;
    - the mean power of the stretch stands 10 dB or more over it: what the
      stretch holds is not in those samples. A sound that fills a stretch
      barely over its background meets the first condition alone, and a
      decay meets neither while it stands 20 dB over the noise nor the
      second under that: the mean of an exponential that falls S dB lies
      10 lg(10^(S/20) (1 - 10^(-S/10)) / (0.23 S)) over its median, 3.3 dB
      for S = 20 dB.

    :param power: The squared samples of the stretch.
    :param noise: Noise power of the record.
    :return: Whether the stretch holds separate arrivals with the
        background between them; never where the record holds no noise.
    """
    if not power.size:
        return False
    margin = 10.0 ** (TRUST_MARGIN_DB / 10.0)
    typical = float(np.median(power)) / _MEDIAN_OVER_MEAN_OF_SQUARE
    mean = float(np.mean(power))
    return bool(typical < noise * margin and mean >= typical * margin)


def _holds_nothing(power: NDArray[np.float64], noise: float) -> bool:
    """Whether squared samples hold nothing over a background of that power.

    What they hold over it sums to no more than
    :data:`_NOTHING_AFTER_STOP_Z` standard deviations of the sum of as many
    samples of the background: a gate leaves only the background after it,
    where reflections too few in a window to stand 10 dB over it, or a
    decay sunk under those 10 dB, still add their energy to it.

    :param power: The squared samples.
    :param noise: Noise power of the record.
    :return: Whether they are the background alone; so are no samples.
    """
    excess = float(np.sum(power - noise))
    return bool(excess <= _NOTHING_AFTER_STOP_Z * noise * math.sqrt(2.0 * power.size))


def _least_steady_misses(
    times: NDArray[np.float64], levels: NDArray[np.float64], origin: float
) -> NDArray[np.float64]:
    """The least any steady sound that stops can miss the levels of a curve by.

    The level of such a sound, 10 lg((tau - t)/(tau - origin)), falls as the time
    t runs. As its stop tau grows it rises after ``origin`` and falls before it, so
    that over a stretch of time and a span of stops it lies between its values at
    the corners: those of both ends of the span are taken at each time. The levels
    of the stretch lie between the lowest and the highest of them. What separates
    the two ranges is missed at every sample of the stretch by every sound of that
    span, whatever the levels do between.

    :param times: Times of the part of the curve, in seconds.
    :param levels: Its levels, in dB.
    :param origin: Time the steady sound starts at, before the last of them.
    :return: For each span of stops of :data:`_STEADY_STOP_SPAN`, a sum of squared
        misses, in dB², that no steady sound that stops in it comes under.
    """
    size = times.size
    back = np.unique(np.geomspace(1.0, size - 1.0, _STEADY_CELLS).astype(np.intp))
    starts = np.union1d(
        size - 1 - np.concatenate((back, [0])),
        np.linspace(0, size - 1, _STEADY_CELLS).astype(np.intp),
    )
    ends = np.append(starts[1:], size)
    low = np.minimum.reduceat(levels, starts)
    high = np.maximum.reduceat(levels, starts)
    last = float(times[-1])
    span = last - origin
    shortest, longest = _STEADY_STOP_SPAN
    gaps = span * np.exp(
        np.linspace(
            math.log(shortest), math.log(longest), 2 * (_STEADY_STOP_POINTS - 1) + 1
        )
    )

    def steady(at: NDArray[np.intp]) -> NDArray[np.float64]:
        """Levels of the sounds that stop each gap after the end, at some samples."""
        left = (last - times[at])[None, :] + gaps[:, None]
        return np.asarray(10.0 * np.log10(left / (span + gaps)[:, None]))

    first, final = steady(starts), steady(ends - 1)
    highest = np.maximum(first[1:], first[:-1])
    lowest = np.minimum(final[1:], final[:-1])
    missed = np.maximum(np.maximum(low - highest, lowest - high), 0.0)
    return np.asarray((missed * missed) @ (ends - starts).astype(np.float64))


def _steady_gain(
    times: NDArray[np.float64],
    levels: NDArray[np.float64],
    slope: float,
    intercept: float,
    origin: float,
) -> float:
    """How much better a steady sound that stops describes a curve than a line.

    The backward integral of a constant power that starts at ``origin`` and
    stops at tau is 10 lg((tau - t)/(tau - origin)), 0 dB at ``origin``:
    ISO 3382-1:2009, 7.2 makes the integral of any record the mean decay of
    an interrupted noise through it, and an interrupted noise is the sound of
    3.1 before its source stops. That curve has one free parameter, tau,
    where the line through the same samples has two. A decay time is the
    slope of a decay that follows a straight line (Clause 6); a part of the
    curve that the steady sound fits better than the line holds none, as
    its fall is the stop of a sound that held its level. No margin: the
    closed form is exact for a steady sound, and a decay is a line.

    The search for tau is not made where no steady sound can fit better, which is
    so of nearly every decay: where the least any of them misses the curve by
    (:func:`_least_steady_misses`) is over what the line does.

    :param times: Times of the part of the curve, in seconds.
    :param levels: Its levels, in dB.
    :param slope: Slope of the least-squares line through them, in dB/s.
    :param intercept: Level of that line at time zero, in dB.
    :param origin: Time the steady sound starts at, in seconds.
    :return: The sum of the squared misses of the line less that of the
        steady sound, in dB²; positive where the steady sound fits better,
        ``-inf`` where the part is too short to ask or none can.
    """
    if times.size < _STEADY_MIN_POINTS:
        return -math.inf
    residual = levels - (intercept + slope * times)
    line_error = sum_of_products(residual, residual)
    last = float(times[-1])
    span = last - origin
    if span <= 0.0 or line_error <= 0.0:
        return -math.inf
    if times.size > _STEADY_SEARCHED_SAMPLES:
        least = float(np.min(_least_steady_misses(times, levels, origin)))
        if least >= line_error * (1.0 + _STEADY_BOUND_MARGIN):
            return -math.inf

    def error(log_gap: float) -> float:
        tau = last + math.exp(log_gap)
        miss = levels - 10.0 * np.log10((tau - times) / (tau - origin))
        return sum_of_products(miss, miss)

    shortest, longest = _STEADY_STOP_SPAN
    grid = np.linspace(
        math.log(span * shortest), math.log(span * longest), _STEADY_STOP_POINTS
    )
    errors = np.array([error(float(gap)) for gap in grid])
    best = int(np.argmin(errors))
    if errors[best] < line_error:
        return line_error - float(errors[best])
    found = optimize.minimize_scalar(
        error,
        bounds=(grid[max(best - 1, 0)], grid[min(best + 1, grid.size - 1)]),
        method="bounded",
    )
    return line_error - min(float(errors[best]), float(found.fun))


def _curve_steadiness(
    x: NDArray[np.float64], fs: float, onset: Onset
) -> tuple[float, int]:
    """How much better a steady sound describes the start of a broadband curve.

    The curve the broadband early decay time is read from (A.2.2), from the
    start of the direct sound to its first sample 10 dB down, against the
    curve of a steady sound that starts with the record's sound
    (:func:`_steady_gain`). The broadband curve holds the whole band of the
    record and none of the fluctuation of a narrow band, so a decay leaves
    the steady sound no chance there.

    :param x: The record, its offset taken off.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :return: The gain of :func:`_steady_gain`, ``-inf`` where the curve does
        not fall 10 dB over three samples or more; and the samples from the
        direct sound to the first one 10 dB down.
    """
    q = x * x
    span = BandSpan(
        start=onset.start,
        record_start=0,
        record_stop=x.size,
        guard=0,
        smooth=round(MIN_SMOOTH_S * fs),
        origin=onset.start,
    )
    integration = integrate(SquaredBand(q, fs, span))
    curve = early_curve(q, fs, onset, integration, centre=None)
    times = early_times(curve, fs)
    levels = decay_levels(curve.energy)
    first = int(np.searchsorted(times, 0.0))
    reached = np.flatnonzero(levels[first:] <= _EDT_LOWER_DB)
    if not reached.size or int(reached[0]) + 1 < _STEADY_MIN_POINTS:
        return -math.inf, 0
    last = first + int(reached[0])
    span_times, span_levels = times[first : last + 1], levels[first : last + 1]
    slope, intercept, _ = _line(span_times, span_levels)
    if math.isnan(slope):
        return -math.inf, 0
    gain = _steady_gain(span_times, span_levels, slope, intercept, float(times[0]))
    return gain, last - first + 1


def _after_silence(
    segment: NDArray[np.float64],
    smoothed: NDArray[np.float64],
    window: int,
    start: int,
    span: int,
) -> int:
    """Sample past the last silence inside the first 10 dB of a curve.

    A steady sound holds its power in every window from its start to its
    stop, and the first 10 dB of its curve are the first nine tenths of
    it. A window inside them that stands 10 dB or more under their mean
    power, the margin a sound is told from what is not it
    (:data:`~phonometry.room._shared.TRUST_MARGIN_DB`), is no part of a
    sound of that power: the record is silent there, as it is between the
    direct sound and the first reflections of a large room, whatever the
    direct sound rings into that gap and however far the background lies
    under it.

    :param segment: The squared response from the direct sound on.
    :param smoothed: Its mean over the window that starts at each sample.
    :param window: Samples of the smoothing window.
    :param start: Sample the curve starts at.
    :param span: Samples from there to its first one 10 dB down.
    :return: The first sample past the last such window that lies inside
        those samples; ``start`` where there is none.
    """
    if span < window:
        return start
    inside = smoothed[start : start + span - window + 1]
    mean = float(np.mean(segment[start : start + span]))
    silent = np.flatnonzero(inside * 10.0 ** (TRUST_MARGIN_DB / 10.0) <= mean)
    return start + int(silent[-1]) + window if silent.size else start


def _steadiness_after_silence(
    held: NDArray[np.float64],
    fs: float,
    segment: NDArray[np.float64],
    smoothed: NDArray[np.float64],
    start: int,
) -> float:
    """How steady the sound is that follows a silence after the direct sound.

    Where the record falls silent inside the first 10 dB of its curve
    (:func:`_after_silence`), the curve keeps its level because nothing
    sounds, not because a sound holds its own: a direct sound, the initial
    time delay gap of a hall and its reverberation give that curve, and so
    does a steady sound that starts after the gap. The question is asked of
    the sound that follows the silence, from its own start, as it is of
    each sound that digital silence sets apart (:func:`_sounds_steadiness`),
    and again for as long as that sound falls silent inside the first 10 dB
    of its own curve.

    :param held: The record from the direct sound on, its offset taken off.
    :param fs: Sample rate in Hz.
    :param segment: Its squares, dropouts filled.
    :param smoothed: Their mean over the window that starts at each sample.
    :param start: Sample past the first silence.
    :return: The gain of :func:`_steady_gain` for the curve of the last
        sound so found.
    """
    window = segment.size - smoothed.size + 1
    while True:
        steadiness, span = _curve_steadiness(held[start:], fs, Onset(0, 0, math.inf))
        following = _after_silence(segment, smoothed, window, start, span)
        if not (steadiness > 0.0 and following > start):
            return steadiness
        start = following


def _silent_runs(silent: NDArray[np.bool_]) -> list[tuple[int, int]]:
    """``(first, last)`` of each run of exact zeros, ``last`` one past its end."""
    edges = np.flatnonzero(
        np.diff(np.concatenate(([False], silent, [False])).astype(np.int8))
    )
    return [
        (int(first), int(last))
        for first, last in zip(edges[::2], edges[1::2], strict=True)
    ]


def _sounds_steadiness(
    x: NDArray[np.float64],
    fs: float,
    onset: Onset,
    silent: NDArray[np.bool_],
    window: int,
) -> float:
    """How steady the sounds that digital silence sets apart are.

    Runs of exact zeros a smoothing window long or longer, after the direct
    sound, split the response into sounds. Each is read on its own, as the
    broadband curve of a record is (:func:`_curve_steadiness`). A sound no
    longer than the window is an arrival, which may start a response, and
    ends the test.

    :param x: The record, its offset taken off.
    :param silent: Where the record from the direct sound on is exactly zero.
    :return: The least gain of a steady sound over a line among the sounds:
        positive when every sound is a steady sound that stops; ``-inf``
        where no such run of zeros follows the direct sound or a sound is
        one arrival.
    """
    runs = [
        (first, last)
        for first, last in _silent_runs(silent)
        if first > 0 and last - first >= window
    ]
    if not runs:
        return -math.inf
    sounds, begin = [], 0
    for first, last in runs:
        sounds.append((begin, first))
        begin = last
    if begin < silent.size:
        sounds.append((begin, silent.size))
    least = math.inf
    for first, last in sounds:
        if last - first <= window:
            return -math.inf
        part = x[onset.index + first : onset.index + last]
        least = min(least, _curve_steadiness(part, fs, Onset(0, 0, math.inf))[0])
        if least <= 0.0:
            break
    return least


def _resumes(
    segment: NDArray[np.float64], silent: NDArray[np.bool_], window: int
) -> list[tuple[int, int, float, float]]:
    """Each run of exact zeros inside the response, with the power on each side.

    The power on each side is the mean of one window of the squared
    response next to the run. Runs at the start or the end of ``segment``
    are left out.

    :return: ``(first, last, before, after)`` for each run, in order,
        ``last`` one past its end.
    """
    found = []
    for first, last in _silent_runs(silent):
        if first == 0 or last >= segment.size:
            continue
        before = float(np.mean(segment[max(first - window, 0) : first]))
        after = float(np.mean(segment[last : last + window]))
        found.append((first, last, before, after))
    return found


#: A response that resumes after a run of exact zeros this many times over
#: the power it left off at starts a new sound: 10 dB. A decay does not rise,
#: and a dropout resumes where it left off.
_RESUMED_RISE = 10.0 ** (TRUST_MARGIN_DB / 10.0)


def _closed_dropouts(
    segment: NDArray[np.float64], silent: NDArray[np.bool_], window: int
) -> NDArray[np.float64]:
    """The squared response with its dropouts filled in.

    A run of exact zeros is digital silence, not background: no noise leaves
    a sample at zero. Where the response resumes after it no more than
    10 dB over where it left off (:data:`_RESUMED_RISE`), the run is a
    dropout inside one sound, and its samples take the mean power of the two
    sides; where it resumes higher, a new sound starts and the silence is
    kept.
    """
    closed = segment.copy()
    for first, last, before, after in _resumes(segment, silent, window):
        if after <= _RESUMED_RISE * before:
            closed[first:last] = 0.5 * (before + after)
    return closed


def _last_separate_sound(
    segment: NDArray[np.float64], silent: NDArray[np.bool_], window: int
) -> int | None:
    """Start of the last sound that digital silence sets apart, if any.

    The last run of exact zeros that the response resumes after 10 dB or
    more over where it left off (:data:`_RESUMED_RISE`): the record ends in
    a sound of its own, as a response that ends in separate arrivals ends in
    its last arrival.
    """
    starts = [
        last
        for _, last, before, after in _resumes(segment, silent, window)
        if after > _RESUMED_RISE * before
    ]
    return starts[-1] if starts else None


def _beside_arrivals(
    segment: NDArray[np.float64],
    smoothed: NDArray[np.float64],
    parts: list[_Part],
    noise: float,
) -> float:
    """What the low stretches of a record hold beside one window of arrivals.

    A stretch that stands under 15 dB over the noise, the 5 dB a 5.3.3
    line starts under its maximum and the 10 dB the line keeps clear of the
    noise, shows no fall whatever it is. An arrival, or arrivals inside
    one window, hold all their energy in the window at the maximum of the
    stretch, and outside it the stretch holds its background alone
    (:func:`_holds_nothing`). The reverberation of a hall heard 10 dB over
    its background after a strong direct sound holds its energy over
    hundreds of windows: it is a sound too low to be told a decay or not,
    and no arrival.

    :param segment: The squared response from the direct sound on.
    :param smoothed: Its mean over the window that starts at each sample.
    :param parts: The stretches of the response above its background.
    :param noise: Noise power of the record.
    :return: The most that a stretch under 15 dB over the noise holds over
        it outside the window at its maximum, in standard deviations of
        the sum of as many samples of the background; 0 where no stretch
        stands that low or none has samples outside that window.
    """
    window = segment.size - smoothed.size + 1
    tall = noise * 10.0 ** ((_LINE_START_BELOW_PEAK_DB + TRUST_MARGIN_DB) / 10.0)
    most = 0.0
    for part in parts:
        if float(smoothed[part.peak]) >= tall:
            continue
        outside = np.concatenate(
            (
                segment[part.start : part.peak],
                segment[part.peak + window : part.stop + window - 1],
            )
        )
        if outside.size:
            held = float(np.sum(outside - noise))
            most = max(most, held / (noise * math.sqrt(2.0 * outside.size)))
    return most


#: Mid-band frequency, in Hz, of the octave a stretch of the broadband
#: response is asked in whether it holds arrivals alone
#: (:func:`_is_direct_sound`): the reference frequency of the band filters
#: (IEC 61260-1:2014, 5.3), one of the two octaves the single figure of
#: ISO 3382-1:2009, 9.1 is read from and in the middle of the six octaves,
#: 125 Hz to 4 kHz, that 5.1 says the engineering and precision methods
#: should cover. A chain that measures a room
#: passes those six, so the edges of its band, where it rings, lie as far
#: from this octave as from any.
_ARRIVAL_OCTAVE_HZ = 1000.0

#: Mid-band frequencies, in Hz, of the octaves asked the same where the one
#: at 1 kHz answers no (:func:`_is_direct_sound`): the three beside it that a
#: resonance in it leaves alone. All three have to answer yes. The one under
#: it is there for a reverberation that lives in the low octaves, whose upper
#: skirt reaches 1 kHz and stays out of the two over it.
_OCTAVES_BESIDE_A_RESONANCE_HZ = (500.0, 2000.0, 4000.0)

#: Seconds in which a resonance of quality 24 at 1 kHz rings 60 dB down,
#: 3 ln(10) Q / (pi f): 53 ms. What falls in the octave at 1 kHz slower than
#: that and the window over it, 60 dB in about 0.1 s, is taken for a
#: reverberation, whatever the octaves beside it hold.
_LONGEST_RESONANCE_S = 3.0 * math.log(10.0) * 24.0 / (math.pi * _ARRIVAL_OCTAVE_HZ)


class _MidOctave:
    """The octaves in the middle of a record, read as its broadband response is.

    Filtered with the time-reversal technique of ISO 3382-1:2009, 4.2.2.3,
    so that the filter rings before an arrival and not after it, and started
    where the backward integral of a reversed pass starts
    (:data:`INTEGRATION_LEAD_BANDWIDTHS` before the direct sound): what the
    band holds of an arrival at one sample of the broadband response lies
    between that sample and that lead after it, inside one window, and no
    window that starts before a stretch of the broadband response does
    reaches what the band holds of it. Each is filtered when it is
    first asked for, once for a record, and kept by its frequency.
    """

    __slots__ = ("_found", "_fs", "_held", "_onset", "_window")

    def __init__(
        self, held: NDArray[np.float64], fs: float, onset: Onset, window: int
    ) -> None:
        """Keep what the octaves are filtered from.

        :param held: The record, its offset taken off.
        :param fs: Sample rate in Hz.
        :param onset: Where the direct sound starts.
        :param window: Samples of the smoothing window of the broadband
            response, which smooths each octave too.
        """
        self._held = held
        self._fs = fs
        self._onset = onset
        self._window = window
        self._found: dict[
            float, tuple[NDArray[np.float64], NDArray[np.float64], float] | None
        ] = {}

    def response(
        self, centre: float
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], float] | None:
        """The squared band, its mean over each window and its noise power.

        :param centre: Mid-band frequency of the octave, in Hz.
        :return: The squared band from its start on, its mean over the
            window that starts at each sample, and the mean of its last
            tenth; ``None`` where the sample rate does not hold the band,
            the band is shorter than the window or its noise is nil.
        """
        if centre not in self._found:
            self._found[centre] = self._filtered(centre)
        return self._found[centre]

    def _filtered(
        self, centre: float
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], float] | None:
        bank = single_band(self._fs, centre, 1)
        if bank is None:
            return None
        setup, band = _band_energy(
            self._held,
            self._fs,
            self._onset,
            bank,
            0,
            time_reversed=True,
            arrivals=False,
        )
        window = self._window
        segment = band[setup.start : band.size - setup.guard]
        if segment.size < window:
            return None
        tail = samples_of_a_tenth(segment.size)
        noise = float(np.mean(segment[-tail:]))
        if math.isnan(noise) or noise <= 0.0:
            return None
        return segment, _smoothed(segment, window), noise


def _arrivals_in_the_octave(
    part: _Part,
    fs: float,
    window: int,
    octave: _MidOctave,
    centre: float,
    *,
    ring_s: float | None = None,
) -> bool:
    """Whether a stretch holds arrivals alone in one octave.

    Over the samples of the stretch, the band stands
    :data:`_ARRIVALS_OVER_NOISE_DB` or more over its own noise, so that a
    decay would show there, and each stretch of the band stops as arrivals
    do (:func:`_stops_as_arrivals`): within the window after it last stands
    near its top, with its background alone from there on. The band is
    read up to its lowest sample after it last stands near its top: past
    it the band rises with what the filter, run backwards, rings before
    the sound that follows the stretch. Between arrivals 30 ms apart or
    closer that ringing does not fall to a background 80 dB or more under
    them, and such a train is not read as arrivals alone.

    An octave beside a resonance holds its skirt, which rings on with it
    once it has sunk under 10 dB over the background, and adds up there to
    about what the scatter of that background does: whether the octave
    then held its background alone would turn with the draw of the noise.
    There the stretches are asked only to fall within the window, and in
    the octave the resonance rings in, within what it takes over the window.

    :param part: The stretch of the broadband response.
    :param fs: Sample rate in Hz.
    :param window: Samples of the smoothing window.
    :param octave: The octaves of the record.
    :param centre: Mid-band frequency of the octave asked, in Hz.
    :param ring_s: Where a resonance may ring, seconds in which it falls
        60 dB in this octave at the most, 0 in the octaves beside it, which
        may hold its skirt; ``None`` where the octave is asked for arrivals
        alone.
    :return: Whether it does; not where the record does not hold the band
        or the band does not stand that far over its noise, and the
        question cannot be answered.
    """
    response = octave.response(centre)
    if response is None:
        return False
    segment, smoothed, noise = response
    band = smoothed[part.start : min(part.stop, smoothed.size)]
    if not band.size:
        return False
    near = np.flatnonzero(
        band * 10.0 ** (_LINE_START_BELOW_PEAK_DB / 10.0) >= float(np.max(band))
    )
    last = int(near[-1])
    band = band[: last + int(np.argmin(band[last:])) + 1]
    held = segment[part.start : part.start + band.size + window - 1]
    parts = _sound_parts(band, held, window, fs, noise, band.size)
    if not parts:
        return False
    stands = max(float(band[found.peak]) for found in parts) / noise
    if _level_db(stands) < _ARRIVALS_OVER_NOISE_DB:
        return False
    if ring_s is None:
        return all(_stops_as_arrivals(found, band, held, noise) for found in parts)
    ring = ring_s * fs
    return all(_falls_as_arrivals(found, band, held, noise, ring) for found in parts)


def _holds_arrivals_alone(
    part: _Part, fs: float, window: int, octave: _MidOctave
) -> bool:
    """Whether a stretch holds arrivals alone, but for what a resonance rings.

    In the octave at 1 kHz (:data:`_ARRIVAL_OCTAVE_HZ`), or, where that one
    answers no and falls no slower than a resonance does
    (:data:`_LONGEST_RESONANCE_S`), in the three beside it that a resonance
    in it leaves alone (:data:`_OCTAVES_BESIDE_A_RESONANCE_HZ`), which are
    filtered only then and one after another until one answers no.

    :param part: The stretch of the broadband response.
    :param fs: Sample rate in Hz.
    :param window: Samples of the smoothing window.
    :param octave: The octaves of the record.
    :return: Whether it does; not where the octaves that have to answer are
        not in the record or do not stand far enough over their noise
        (:func:`_arrivals_in_the_octave`).
    """
    if _arrivals_in_the_octave(part, fs, window, octave, _ARRIVAL_OCTAVE_HZ):
        return True
    asked = ((_ARRIVAL_OCTAVE_HZ, _LONGEST_RESONANCE_S),) + tuple(
        (centre, 0.0) for centre in _OCTAVES_BESIDE_A_RESONANCE_HZ
    )
    return all(
        _arrivals_in_the_octave(part, fs, window, octave, centre, ring_s=ring_s)
        for centre, ring_s in asked
    )


def _is_direct_sound(
    part: _Part,
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    fs: float,
    window: int,
    octave: _MidOctave,
) -> bool:
    """Whether a stretch is the direct sound of a decay, not a decay before it.

    An impulse response starts with one arrival, its direct sound, seen
    through the chain that measured it: a band-pass leaves it ringing, at
    the rate of the chain. In a hall the first reflections come tens of
    milliseconds later, within a ninth of its reverberation time
    (:func:`_within_its_time`), and with a background far enough under the
    response the ringing meets it in that gap, as a decay that ends before
    another sound does. Two things tell the two apart, and a stretch is the
    direct sound, or a group of early reflections, only where both hold:

    - its own 5.3.3 line passes 10 dB or more under its maximum
      (:data:`~phonometry.room._shared.TRUST_MARGIN_DB`, the margin a
      sound is told from what is not it): what it falls along is what an
      arrival rings, not a sound of its own. A decay falls along its line
      from its maximum, and so does the response of a room whose direct
      sound holds less than nine times what follows it within the window;
    - in the octave at 1 kHz (:data:`_ARRIVAL_OCTAVE_HZ`) it holds arrivals alone,
      or falls no slower than a resonance rings there and within the window in the
      three at 500 Hz, 2 kHz and 4 kHz (:data:`_OCTAVES_BESIDE_A_RESONANCE_HZ`,
      :func:`_holds_arrivals_alone`). A chain rings at
      the edges of the band it passes, far from that octave, where an
      arrival stays an arrival; the reverberation of a room falls in
      every band, however strong the direct sound before it and however
      fast or slowly the sound after it falls. The rate of the ringing
      says nothing: the high-pass filter of an interface, at 5 Hz or
      10 Hz, rings as slowly as a small room decays, and
      ISO 3382-1:2009, 7.3, Equation (7) bounds the detector of the band
      that is analysed, not what rings outside it. A reverberation that
      does not reach that octave over its noise is what a chain rings at
      its low edge, and is not told from it.

    The three octaves are for a source or a microphone that rings inside the
    one at 1 kHz for longer than the window: a resonance of Q there rings
    60 dB down in 3 ln(10) Q / (1000 pi) seconds, 26 ms for Q = 12, and the
    direct sound heard through it is no arrival in that octave. It is one in
    the three, which a resonance at 1 kHz leaves alone, where a reverberation
    under them shows in the one at 500 Hz and one in the octave at 1 kHz
    shows in those beside it, by its skirts. What stays is a resonance that
    reaches one of the three over its noise for longer than the window, as
    one near 707 Hz does, one of Q = 12 or more over a background 90 dB
    down, a second one there, or one that rings for much longer than that
    of Q = 24: the direct sound is then a decay of
    its own, which its reverberation sounds again after. And a reverberation
    in one third of an octave around 1 kHz, whose skirts the background
    covers, is taken for what a resonance rings where it falls 60 dB in up
    to about 0.1 s, the 53 ms of one of Q = 24 (:data:`_LONGEST_RESONANCE_S`)
    and the window over it.

    :param part: The earlier stretch.
    :param line: Slope and intercept of its 5.3.3 line (:func:`_decay_line`).
    :param smoothed: The smoothed squared response.
    :param fs: Sample rate in Hz.
    :param window: Samples of the smoothing window.
    :param octave: The octaves of the record.
    :return: Whether the stretch is an arrival, with what it rings, of the
        response a later stretch is the decay of.
    """
    slope, intercept = line
    top = _level_db(float(smoothed[part.peak]))
    under = top - (intercept + slope * (part.peak + 0.5 * window) / fs)
    return bool(
        settled(under) >= TRUST_MARGIN_DB
        and _holds_arrivals_alone(part, fs, window, octave)
    )


def _within_its_time(first: _Part, tail: _Part, slope: float, fs: float) -> bool:
    """Whether a decay starts within its own reverberation time of an earlier stretch.

    The reverberation of a room follows the sound that fed it, and its
    first reflections arrive long before one reverberation time has passed.
    That time is the 60 dB of ISO 3382-1:2009, 3.5, and by Sabine's formula
    13.8 mean free times of the room over its mean absorption coefficient:
    24 ln(10) V / (c A), with a mean free path of 4 V / S. The first
    reflection reaches the receiver within twice its distance to the
    nearest surface, 1.5 mean free times at the most in a convex room,
    whose inscribed sphere has a radius of 3 V / S or less. So the gap
    after the direct sound of a room is a ninth of its reverberation time
    or less, and a decay that starts later than its own reverberation time
    after an arrival is no reverberation of it, in a room of any size: the
    arrival is an earlier sound, and the record cannot tell which of the
    two is the response. The time is read from the 5.3.3 line of the decay,
    60 dB over its slope, and the gap from the window that holds the most
    of the earlier stretch to the one that holds the most of the decay,
    where its line starts. A reverberation is at its strongest where its
    first reflections arrive, by the same statistics. Where it builds up,
    as in a room coupled to that of the source, the energy of the second
    room, fed by the first as it decays, exp(-t/a), and decaying at its
    own rate, exp(-t/b), follows exp(-t/a) - exp(-t/b): it is greatest at
    a b ln(a/b) / (a - b), between the two time constants, and never
    falls faster after that than the slower of the two does, so its
    maximum comes within 1/13.8 of the reverberation time of its line.
    The stretch a decay lies in may start long before the decay does,
    with what an earlier arrival still rings through the measuring chain,
    and says nothing of where the decay starts.

    :param first: The earlier stretch.
    :param tail: The decay.
    :param slope: Slope of the 5.3.3 line of the decay, in dB per second.
    :param fs: Sample rate in Hz.
    :return: Whether the maximum of the decay comes no later than its
        reverberation time after the maximum of the earlier stretch.
    """
    return (tail.peak - first.peak) / fs <= -60.0 / slope


def _at_its_rise(
    part: _Part,
    smoothed: NDArray[np.float64],
    segment: NDArray[np.float64],
    window: int,
    fs: float,
    noise: float,
) -> tuple[_Part, _Part] | None:
    """A stretch divided where it rises 10 dB or more over a level it fell to.

    A decay does not rise, and a response that resumes 10 dB or more over
    where it left off starts a new sound (:data:`_RESUMED_RISE`). The
    direct sound of a hall may ring through its measuring chain up to the
    first reflections without meeting the background on the way, as the
    high-pass filter of an interface rings for tenths of a second: the
    stretch then holds the direct sound, what it rings and the
    reverberation, one after the other.

    :param part: The stretch.
    :param smoothed: The smoothed squared response.
    :param segment: The squared response it was smoothed from.
    :param window: Samples of the smoothing window.
    :param fs: Sample rate in Hz.
    :param noise: Noise power of the record.
    :return: The stretch up to its lowest sample between the first one
        10 dB under a level it has reached and the first one after it that
        stands 10 dB over a level it has fallen to, and the stretch from
        there on; ``None`` where it never falls and rises that far.
    """
    levels = smoothed[part.start : part.stop]
    fallen = np.flatnonzero(_RESUMED_RISE * levels <= np.maximum.accumulate(levels))
    if not fallen.size:
        return None
    first = int(fallen[0])
    after = levels[first:]
    risen = np.flatnonzero(after >= _RESUMED_RISE * np.minimum.accumulate(after))
    if not risen.size:
        return None
    lowest = part.start + first + int(np.argmin(after[: int(risen[0])]))
    held = segment[lowest : part.stop + window - 1]
    rest = _Part(
        start=lowest,
        stop=part.stop,
        peak=lowest + int(np.argmax(smoothed[lowest : part.stop])),
        excess=float(np.sum(held - noise)) / fs,
        sound=True,
    )
    head = _Part(
        start=part.start,
        stop=lowest,
        peak=part.start + int(np.argmax(smoothed[part.start : lowest])),
        excess=part.excess - rest.excess,
        sound=True,
    )
    return head, rest


def record_verdict(record: GivenRecord, offset: float = 0.0) -> Verdict:
    """What the broadband response says of the decay of a record (A.3.4).

    ISO 3382-1:2009, 3.1 defines the decay curve as the decay of the sound
    pressure level "after the sound source has stopped", and 4.2.2.3 asks
    the record to run long enough "to enable determination of the final
    background level following the decay". A.3.4 reads the start of the
    response on its broadband response; this reads the rest of it the same
    way, from the direct sound on, smoothed over the window of a broadband
    5.3.3 line, against the background noise of 5.3.3, which this library
    reads as the mean of the last tenth of the record
    (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`):

    - **digital silence first**, where the record does not end in its
      background and is not quantised noise (:func:`quantised_noise`):
      sounds that runs of exact zeros a window long or longer set apart are
      all steady sounds that stop (:func:`_sounds_steadiness`), or the last
      of them starts 10 dB or more over where the record left off, a later
      sound. Every other run of exact zeros is a dropout inside one sound,
      filled for this reading with the mean power of its two sides;
    - **steady**: the broadband curve from the direct sound to its first
      sample 10 dB down is better described by a steady sound that stops
      than by a line (:func:`_curve_steadiness`), and takes longer than the
      window to fall those 10 dB: a curve that falls them within it is one
      arrival with what leads it, a direct sound a record starts a few
      milliseconds before, which the window does not resolve. Not asked where the record
      ends in a background that holds more than
      :data:`_STEADY_CURVE_CLEAR_DB` of that curve: the curve is then the
      background's. Nor of a train of separate arrivals that goes on to
      decay, as the reflections of a response computed from image sources
      do: a steady sound fills every sample, and there the record is at its
      background most of the time over those 10 dB
      (:func:`_between_arrivals`), the smoothed response never meets that
      background inside them, and the stretch they lie in falls for longer
      than the window after it last stands near its top
      (:func:`_held_fall`) or keeps its rate (:func:`_rate_kept`). A train
      that holds its level and stops within the window, a buzz, stays a
      steady sound, however uneven its arrivals. Where the record falls
      silent inside those 10 dB, a window 10 dB or more under their mean
      power (:func:`_after_silence`), the curve keeps its level because
      nothing sounds, and the question is asked of the sound that follows
      the silence, from its own start
      (:func:`_steadiness_after_silence`): a direct sound, the initial
      time delay gap of a hall and its reverberation are no steady sound,
      and a steady sound that starts after a gap is one. A start found on
      an artefact before the direct sound reads as the response of a hall
      with that gap, which the record cannot tell it from;
    - **arrivals**: a stretch stands :data:`_ARRIVALS_OVER_NOISE_DB` over
      the noise, so that a 5.3.3 line has the 10 dB of fall over which
      5.3.3 reads the rate of its tail C, none
      falls over that part for longer than the window, none too low over
      the noise to show a fall holds more than one window of arrivals does
      (:func:`_beside_arrivals`), as the reverberation of a hall heard
      10 dB over its background after a strong direct sound does, and they
      are not one sound that falls as a decay does. Where no stretch falls
      over that part, each is an arrival and offers no line; where two or
      more do,
      they are separate sounds with the background between them and no
      decay from one to the next. One alone is asked whether it keeps the
      rate it starts with (:func:`_rate_kept`): a decay does, however
      short, and is read, T = 10 ms as T = 1 s; a sound that stops does
      not, nor an arrival and what rings after it. Arrivals too where the
      stretch read as the decay (next item) stands
      :data:`_ARRIVALS_OVER_NOISE_DB` over the noise and offers no 5.3.3
      line: a decay that stands that far over its noise has the 5 dB start
      and the 10 dB of clearance a line needs, and the 10 dB of fall over
      which 5.3.3 reads the rate of its tail C, so it always offers one. A train of uneven arrivals held and stopped offers
      none after its maximum, yet falls 5 dB at its first low arrival and
      so for longer than the window. And where that stretch is itself an
      arrival with what it rings, after another one that was set aside as
      its direct sound (:func:`_is_direct_sound`): a direct sound is that
      of a decay, and arrivals heard one after another through a measuring
      chain are a train, whose only falls are what the chain rings;
    - **resounds**: of the stretches that are sounds, the decay is the one
      that holds the most energy over the noise, and its 5.3.3 line meets
      the noise at t1; a sound that starts after t1 is a later sound, which
      the record cannot tell from part of the response. A stretch that is
      at the background most of the time from the start of its sound and
      falls within the window is not taken for the decay: it is a direct
      sound with the reflections next to it, and a line through it follows
      the edge of the window around the last of them. Nor is the sound
      that holds the most energy the decay where it is the direct sound of
      a later one (:func:`_is_direct_sound`): its line passes 10 dB or
      more under its maximum and in the octave at 1 kHz, where a measuring
      chain does not ring, or in those at 500 Hz, 2 kHz and 4 kHz, where it
      rings at 1 kHz, it holds arrivals alone, as a direct sound does
      that rings through the chain into the background before the first
      reflections of a hall arrive. So it is where it offers no line and
      falls for longer than the window after it last stands near its top
      (:func:`_held_fall`), as a direct sound with a few reflections long
      after it does, where a train held and stopped falls within the
      window: the decay is then the later sound that holds the most
      energy among those that start within their own reverberation time
      of it (:func:`_within_its_time`), asked the same in turn, and where
      none does it is a sound of its own, which the record sounds again
      after. A direct sound that rings up to the
      first reflections without meeting the background on the way, as it
      does through the high-pass filter of an interface, lies in one
      stretch with them: the stretch is divided where it rises 10 dB or
      more over a level it has fallen to (:func:`_at_its_rise`), and what
      comes before the rise is set aside by the same test, so that the
      line is that of the reverberation and meets the noise where the
      reverberation does. Where the record ends in its background, the
      decay is itself a later sound when it starts after an earlier
      stretch that falls for longer than the window has met the noise
      along its own line, or along that of the decay it leads to as a
      direct sound does to its reverberation, unless it leads to the
      decay itself: a response followed by a louder sound would otherwise
      read that sound as the decay and the response as its early part,
      and the record cannot tell which of the two is the response either
      way. A response falls in the octave at 1 kHz as it does in every
      band, however strong its direct sound and whatever follows it: it
      is never that direct sound. So is the decay a later sound when it
      starts later than its own reverberation time after an earlier
      stretch, an arrival or a sound: no room sends its first reflections
      that late, and a click and a burst a second after it are two
      sounds, heard through a chain or not. What the stretch of the
      decay holds before it rises 10 dB or more over a level it has
      fallen to (:func:`_at_its_rise`), ahead of the maximum its line
      starts at, is such an earlier stretch too, a direct sound set aside
      or a response: neither what an arrival rings nor a decay need have
      met the background for the sound after it to be another one. What
      sounds from the last such stretch on is then the later sound;
    - **stopped**: where the record ends in its background, the decay falls
      over more than the window, its line still stands 10 dB or more over
      the noise where the stretch ends, and nothing sounds between that end
      and t1: the record is gated or interrupted there, and lacks the decay
      the line would have continued. Nothing sounds there when the record
      holds no more than its background from that end to t1
      (:func:`_holds_nothing`): a gate leaves the background alone, where
      the reflections of a response that goes on, too few in a window to
      stand 10 dB over the background, still add their energy to it. A
      response of image sources that ends on its last reflection far over
      the background stops there too.

    A record that ends under the background its decay met, faded out or
    gated at its end, holds no background in its last tenth (4.2.2.3): it is
    read first as the record cut before that end (:func:`_edited_end`),
    which every band then ends at (:attr:`Verdict.faded`,
    :func:`integrate`), and what follows reads that cut record.

    A record that reads as one decay, or as one that stops, over a last tenth that
    only a computation reaches is asked again over a background raised to there
    (:func:`_asked_over_the_arithmetic`).

    A record that sounds again is read a second time, cut where it does
    (:attr:`Verdict.before`): a band whose decay meets its background before
    that point is then read as 5.3.3 reads it, up to its own t1
    (:func:`integrate`). The cut record can sound again before that: it is
    then cut at that sound in its turn, :data:`_MAX_LATER_SOUNDS` times at
    most, and each verdict carries that of the record cut where it sounds
    again, down to the first later sound (:func:`first_later_sound`). A band
    shown to hold the later sound is read on the record cut there
    (:func:`analyse_band`).

    A record of one decay that ends over the background it holds before its
    direct sound is asked besides whether its broadband response still decays
    there (:attr:`Verdict.still_decays`): its bands are asked of it whether the
    level they end at is their own decay (:func:`_own_level`).

    :param record: The record as it was given: its exact zeros, where it ends
        and whether it is quantised are read from it.
    :param offset: The offset of its background (:func:`background_offset`),
        taken from every sample whose power is read.
    :return: What was measured, with its verdict; one decay for a record
        that ends in separate arrivals (:func:`ends_in_arrivals`), which
        :func:`integrate` reads whole.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    fs, onset = record.fs, record.onset
    edited = _edited_end(record, offset)
    cut = record
    if edited is None:
        found = _broadband_verdict(record, offset)
    else:
        found, kept = edited
        offset = read_offset(record, found, offset)
        cut = record.cut_at(kept)
    # Each record cut where it sounds again, down to one that does not.
    chain = [found]
    while (
        chain[-1].kind == "resounds"
        and not chain[-1].over_arithmetic
        and len(chain) <= _MAX_LATER_SOUNDS
    ):
        stop = onset.index + round(chain[-1].resumes * fs)
        if not onset.index + 2 < stop < cut.x.size:
            break
        cut = record.cut_at(stop)
        chain.append(_broadband_verdict(cut, offset))
    before = chain.pop()
    if edited is None and _still_decays(
        record.cut_at(live_length(cut.x)), before, offset
    ):
        before = replace(before, still_decays=True)
    for verdict in reversed(chain):
        before = verdict.cut_before(before)
    return before


def first_later_sound(verdict: Verdict | None) -> Verdict | None:
    """The verdict of a record that sounds again for the first time.

    A record can hold more than one later sound, and what comes before the
    last of them can sound again itself: the verdicts are followed down
    (:attr:`Verdict.before`) to the one whose record, cut where it sounds
    again, is one decay.

    :param verdict: What the broadband response says of the record
        (:func:`record_verdict`), or ``None``.
    :return: That verdict: its :attr:`Verdict.time` is when the first later
        sound starts and its :attr:`Verdict.before` the verdict of the record
        cut there. ``None`` where the record does not sound again, or where
        what comes before is not one decay.
    """
    while verdict is not None and verdict.kind == "resounds":
        if verdict.before is not None and verdict.before.kind == "decay":
            return verdict
        verdict = verdict.before
    return None


def _edited_end(record: GivenRecord, offset: float) -> tuple[Verdict, int] | None:
    """The verdict of a record cut before an end that lies under its background.

    ISO 3382-1:2009, 4.2.2.3: a record faded out or gated at its end holds no
    "final background level following the decay" in its last tenth
    (:func:`_under_its_background`, read on the squared broadband response
    from the direct sound on, with the window of a broadband 5.3.3 line).
    The fall and the stretch beside it are left out, but only where the
    5.3.3 line of the record so cut, read on the offset the level was found
    on, meets its noise at or before the start of the level it held
    (:attr:`Verdict.meeting`): a decay that runs into a fade, or a second,
    slower slope under it, meets it later, and the record is then read
    whole. A record with no noise before its sound has no meeting, and is
    read whole too. The record is then read to end where the level it held
    falls (:func:`_where_it_falls`, :attr:`Verdict.faded`), on the offset of
    the record read to there (:func:`read_offset`), and its verdict is that
    of the record cut before the stretch beside the fall, on that offset:
    read further, a record whose fall starts inside a window reads as one
    that stops there.

    Two edited ends are not found here: a record whose bands are gated one
    after another, so that its broadband response never falls under a level
    it held, and the tail a linear deconvolution of a sweep leaves at the
    end of a response handed over as a bare array (ISO 18233:2006, B.5),
    whose broadband response holds no fall from a level it held either. Each
    band of such a record is read to where the level it holds after its decay
    falls at once (:func:`_background_falls`). A band whose level fades
    instead, and the broadband response, are read to the end of the record.

    :param record: The record.
    :param offset: The offset of its background (:func:`background_offset`).
    :return: The verdict of the record so cut, with the samples it keeps,
        or ``None`` where it ends in its background, on its decay, or in
        separate arrivals (:func:`ends_in_arrivals`).
    """
    if record.ends_in_arrivals:
        return None
    x, fs, onset = record.x, record.fs, record.onset
    held = np.where(exactly_nonzero(x), x - offset, 0.0)[onset.index :]
    power = held * held
    window = round(MIN_SMOOTH_S * fs)
    under, hold = _under_its_background(power, window, pieces=2, held=3, lowest=True)
    if not under or x.size - under <= onset.index + 2:
        return None
    kept = x.size - under
    part = record.cut_at(kept)
    seen = _broadband_verdict(part, offset)
    # NaN, where no noise before the sound gives the line anything to meet.
    if math.isnan(seen.meeting) or seen.meeting * fs > x.size - hold - onset.index:
        return None
    ends = onset.index + _where_it_falls(power, window, under, hold)
    own = background_offset(record.cut_at(ends))
    seen = _broadband_verdict(part, own)
    return replace(seen, faded=(ends - onset.index) / fs), kept


def _where_it_falls(
    power: NDArray[np.float64], window: int, under: int, hold: int
) -> int:
    """Where the level a record held before an edited end falls (4.2.2.3).

    :func:`_under_its_background` finds the level in half tenths, and leaves
    out the stretch beside the fall with the fall: the edit can start
    anywhere in them, two tenths of the record. The level the stretches it
    keeps hold is followed into them in steps of the smoothing window, and
    held while the window lies no more than half of
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` under the lower of
    those stretches, and the half tenth that ends with it no more under it
    than the two differ from each other: a gate falls that far within a
    window, and a fade takes the half tenth under that level. A record gated
    9.55 s after its direct sound, whose two tenths are 2.18 s, is read to
    9.53 s and not to 8.17 s, and its 125 Hz octave, still decaying there,
    is truncated 51 dB under its start, past the 45 dB its T30 needs, where
    it was truncated 44 dB down; a decay faded over the last 40 % of its
    record is read 0.9 s into the fade, 0.8 dB down.

    :param power: The squared response from the direct sound to the end of
        the record, as :func:`_under_its_background` read it.
    :param window: Samples of the smoothing window.
    :param under: The samples at its end it leaves out.
    :param hold: The samples from the end to the start of the earliest
        stretch.
    :return: The samples from the direct sound at which the record is read
        to end, ``power.size - under`` where the level falls at once.
    """
    piece = max(1, round(0.5 * NOISE_TAIL_FRACTION * power.size))
    summed = np.concatenate(([0.0], np.cumsum(power)))
    span = (hold - under) // 2
    starts = power.size - hold + span * np.arange(2)
    levels = 10.0 * np.log10(
        np.maximum((summed[starts + span] - summed[starts]) / span, _TINY)
    )
    lowest = float(np.min(levels))
    spread = float(np.max(levels)) - lowest
    first = power.size - under
    width = max(window, 1)
    stop = min(first + span + _FALL_PIECES * piece, power.size)
    ends = np.arange(first + width, stop + 1, width)
    short = 10.0 * np.log10(
        np.maximum((summed[ends] - summed[ends - width]) / width, _TINY)
    )
    running = 10.0 * np.log10(
        np.maximum((summed[ends] - summed[ends - piece]) / piece, _TINY)
    )
    fell = np.flatnonzero(
        (short < lowest - 0.5 * TRUST_MARGIN_DB) | (running < lowest - spread)
    )
    held_for = int(fell[0]) if fell.size else ends.size
    return int(ends[held_for - 1]) if held_for else first


def read_offset(record: GivenRecord, verdict: Verdict, offset: float) -> float:
    """The offset of the background of a record as its verdict reads it.

    A record that ends under the background its decay met (:attr:`Verdict.faded`)
    holds in its last tenth what the edit left of its offset, a hundredth of
    it under a gate of 40 dB: the offset is that of the record read to the
    end its verdict gives (:func:`background_offset`), and ``offset``, that
    of the whole record, otherwise. A record measured on an offset of -130,
    on a peak of 23792, and gated with it, read 0 as its offset, and its
    decay, which falls under that offset 5 s after the direct sound, was
    read on it.

    :param record: The record.
    :param verdict: Its verdict (:func:`record_verdict`).
    :param offset: The offset of the whole record.
    """
    if math.isnan(verdict.faded):
        return offset
    ends = record.onset.index + round(verdict.faded * record.fs)
    return background_offset(record.cut_at(ends))


def read_lag(lag: int, x: NDArray[np.float64], onset: Onset) -> int:
    """A lag of :func:`recorded_stops`, kept between the direct sound and the end.

    :param lag: The lag.
    :param x: The record, cut at its live length.
    :param onset: Where the direct sound starts.
    :return: The lag, at least one past the onset and at most the samples
        of ``x``.
    """
    return max(min(lag, x.size), onset.index + 1)


@dataclass(frozen=True)
class Reading:
    """How a record is read as a whole, as far as it holds what was recorded.

    :ivar covered: Samples of the record read as a whole: all of them, or,
        for a response deconvolved from a recording, those up to the lag at
        which the recording still holds all of its reference
        (:func:`recorded_stops`).
    :ivar offset: The offset of its background (:func:`read_offset`).
    :ivar verdict: What its broadband response says of its decay
        (:func:`record_verdict`).
    :ivar judged: Whether the record was judged as a whole: ``False`` where
        the part read stops short of the record and short of the background
        its decay meets, so that the decay is cut there and no verdict is
        read from it, and the whole record, tail included, holds a decay of
        some kind; the verdict is then one decay. Where the whole record
        holds no decay at all (a steady sound, separate arrivals), that
        verdict is kept.
    """

    covered: int
    offset: float
    verdict: Verdict
    judged: bool = True


def recorded_reading(record: GivenRecord, covered: int | None = None) -> Reading:
    """The offset and verdict of a record, read as far as it was recorded.

    :param record: The record.
    :param covered: For a response deconvolved from a recording, the lag up
        to which the recording holds all of its reference
        (:func:`recorded_stops`); ``None`` reads the whole record.
    :return: The reading. The offset is that of the part read, and so is the
        verdict where that part is the whole record or ends in its
        background (:attr:`GivenRecord.ends_in_its_background`).
    """
    x, onset = record.x, record.onset
    stop = x.size if covered is None else read_lag(covered, x, onset)
    part = record.cut_at(stop)
    offset = background_offset(part)
    if stop == x.size or part.ends_in_its_background:
        verdict = record_verdict(part, offset)
        return Reading(stop, read_offset(part, verdict, offset), verdict)
    whole = record_verdict(record, background_offset(record))
    if whole.kind in {"steady", "arrivals"}:
        return Reading(stop, offset, whole)
    return Reading(stop, offset, Verdict(), judged=False)


@dataclass(frozen=True)
class _Broadband:
    """The broadband response of a record, as :func:`record_verdict` reads it.

    :ivar held: The record, its offset taken off.
    :ivar fs: Sample rate in Hz.
    :ivar onset: Where the direct sound starts.
    :ivar background: Whether the record ends in its background
        (:attr:`GivenRecord.ends_in_its_background`).
    :ivar segment: The squared response from the direct sound on, its
        dropouts filled (:func:`_closed_dropouts`).
    :ivar smoothed: Its mean over the window that starts at each sample.
    :ivar levels: The levels of that mean in dB (:func:`_levels_of`), which every
        line is drawn through.
    :ivar window: Samples of the smoothing window.
    :ivar noise: The background noise of 5.3.3, the mean of the last tenth, or the
        level it is read over in its place (:meth:`over`).
    :ivar parts: The stretches above that background (:func:`_sound_parts`).
    :ivar falls: How long each of them falls (:func:`_fall`).
    :ivar octave: The octaves of the record, each filtered when it is
        first asked for.
    """

    held: NDArray[np.float64]
    fs: float
    onset: Onset
    background: bool
    segment: NDArray[np.float64]
    smoothed: NDArray[np.float64]
    levels: NDArray[np.float64]
    window: int
    noise: float
    parts: list[_Part]
    falls: list[int]
    octave: _MidOctave

    def over(self, noise: float) -> Self:
        """The same response with its stretches found over another background.

        :param noise: The power of that background.
        """
        parts = _sound_parts(
            self.smoothed,
            self.segment,
            self.window,
            self.fs,
            noise,
            self.segment.size - samples_of_a_tenth(self.segment.size),
        )
        falls = [_fall(part, self.levels, noise) for part in parts]
        return replace(self, noise=noise, parts=parts, falls=falls)

    def held_fall(self, part: _Part) -> int:
        """Samples over which a stretch falls after it last holds its level."""
        return _held_fall(self.levels[part.start : part.stop], self.noise)

    def rate_kept(self, part: _Part) -> float:
        """Rate of the fall of a stretch over the rate of its first 5 dB."""
        return _rate_kept(
            part, self.smoothed, self.segment, self.window, self.fs, self.noise
        )

    def line_of(self, part: _Part) -> tuple[float, float] | None:
        """The 5.3.3 line through a stretch, from its own maximum."""
        return _decay_line(
            self.smoothed[: part.stop],
            self.window,
            self.fs,
            self.noise,
            first=part.peak,
            levels=self.levels[: part.stop],
        )

    def meets_noise(self, part: _Part, line: tuple[float, float]) -> int:
        """Sample at which the line of a stretch meets the noise, or its end."""
        slope, intercept = line
        crossing = math.ceil((_level_db(self.noise) - intercept) / slope * self.fs)
        return max(part.stop, crossing)

    def is_direct_sound(self, part: _Part, line: tuple[float, float] | None) -> bool:
        """Whether a stretch with a line is the direct sound of a later decay."""
        return line is not None and _is_direct_sound(
            part, line, self.smoothed, self.fs, self.window, self.octave
        )

    def divided(self, part: _Part) -> tuple[_Part, _Part] | None:
        """A stretch divided where it rises 10 dB or more over a level it fell to."""
        return _at_its_rise(
            part, self.smoothed, self.segment, self.window, self.fs, self.noise
        )

    def sounds_from(self, sample: int) -> list[_Part]:
        """The sounds that start at a sample or after it."""
        return [part for part in self.parts if part.start >= sample and part.sound]


@dataclass(frozen=True)
class _Decay:
    """A stretch of the broadband response read as a decay.

    :ivar whole: The stretch as the background sets it apart.
    :ivar part: What is read of it: all of it, or what follows the direct
        sound it starts with (:func:`_read_decay`).
    :ivar line: Slope and intercept of the 5.3.3 line through ``part``;
        ``None`` where it offers none.
    """

    whole: _Part
    part: _Part
    line: tuple[float, float] | None


def _broadband_verdict(record: GivenRecord, offset: float) -> Verdict:
    """What :func:`record_verdict` reads of a record, without reading it cut again."""
    if record.ends_in_arrivals:
        return Verdict()
    x, fs, onset = record.x, record.fs, record.onset
    nonzero = exactly_nonzero(x)
    held = np.where(nonzero, x - offset, 0.0)
    silent = ~nonzero[onset.index :]
    segment = held[onset.index :] ** 2
    if segment.size < _MIN_BAND_SAMPLES:
        return Verdict()
    window = min(max(round(MIN_SMOOTH_S * fs), 1), segment.size)
    background = record.ends_in_its_background
    end_tail = x[-samples_of_a_tenth(x.size - onset.start) :]
    if not background and not quantised_noise(x, end_tail):
        apart = _silence_verdict(held, segment, silent, window, fs, onset)
        if apart is not None:
            return apart
    response = _broadband(
        held,
        _closed_dropouts(segment, silent, window),
        window,
        fs,
        onset,
        background=background,
    )
    steadiness = _broadband_steadiness(response)
    if steadiness > 0.0:
        return Verdict(steadiness=steadiness)
    found = _sounds_verdict(record, response, steadiness)
    return _asked_over_the_arithmetic(record, response, found)


def _asked_over_the_arithmetic(
    record: GivenRecord, response: _Broadband, found: Verdict
) -> Verdict:
    """What a record holds over what the arithmetic of a computation leaves.

    A few impulses deconvolved without noise leave a residue after them that falls,
    far over the last tenth of the record: over that tenth it reads as their decay.
    A record that reads as one decay, whether it stops or not, is therefore asked
    again over a background :data:`~phonometry.room._shared.TRUST_MARGIN_DB` over
    that of :func:`_arithmetic_under`, 130 dB under its peak: the skirt of an impulse
    limited to the range of its sweep is that far down 10 ms to 20 ms after it, and
    over a lower background it falls as a decay would.

    Two readings are taken from there. Separate arrivals, and a later sound where what
    comes before it is an arrival: its line falls
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB` or more within the smoothing
    window, as a decay of T = 60 ms or less does. The skirt of an impulse falls 55 dB
    to 71 dB in it, and the reverberation of a computed room 1 dB to 2 dB, whose last
    images can stand apart over the raised background and are no later sound. Such a
    record is not cut where it sounds again: it holds arrivals before and after, and
    C, D and Ts are those of all of them. Where its sound stops is not taken from
    there, for every band is integrated to that sample, and a decay computed without
    noise is to keep all of it.

    :param record: The record as it was given.
    :param response: Its broadband response, over the noise of its last tenth.
    :param found: What it says there.
    :return: The verdict over the raised background where it is one of those two, and
        *found* otherwise.
    """
    if found.kind not in {"decay", "stopped"}:
        return found
    raised = _arithmetic_under(float(np.max(response.smoothed)), TRUST_MARGIN_DB)
    if response.noise >= raised:
        return found
    asked = _sounds_verdict(record, response.over(raised), found.steadiness)
    within = float(settled(asked.decay_slope * response.window / response.fs))
    if asked.kind == "arrivals" or (
        asked.kind == "resounds" and within <= -TRUST_MARGIN_DB
    ):
        return asked.of_a_computation()
    return found


def _silence_verdict(
    held: NDArray[np.float64],
    segment: NDArray[np.float64],
    silent: NDArray[np.bool_],
    window: int,
    fs: float,
    onset: Onset,
) -> Verdict | None:
    """What the digital silence between the sounds of a record says of them.

    Sounds that runs of exact zeros a window long or longer set apart are all
    steady sounds that stop (:func:`_sounds_steadiness`), or the last of them
    starts 10 dB or more over where the record left off, a later sound
    (:func:`_last_separate_sound`).

    :param held: The record, its offset taken off.
    :param segment: The squared response from the direct sound on.
    :param silent: Where the record from there on is exactly zero.
    :param window: Samples of the smoothing window.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :return: The verdict, or ``None`` where the silence gives none.
    """
    steadiness = _sounds_steadiness(held, fs, onset, silent, window)
    if steadiness > 0.0:
        return Verdict(steadiness=steadiness)
    last = _last_separate_sound(segment, silent, window)
    if last is None:
        return None
    return Verdict(spans=((onset.index + last, held.size),), resumes=last / fs)


def _broadband(
    held: NDArray[np.float64],
    segment: NDArray[np.float64],
    window: int,
    fs: float,
    onset: Onset,
    *,
    background: bool,
) -> _Broadband:
    """Smooth the squared broadband response and find its stretches (5.3.3)."""
    tail = samples_of_a_tenth(segment.size)
    noise = float(np.mean(segment[-tail:]))
    smoothed = _smoothed(segment, window)
    return _Broadband(
        held=held,
        fs=fs,
        onset=onset,
        background=background,
        segment=segment,
        smoothed=smoothed,
        levels=_levels_of(smoothed),
        window=window,
        noise=noise,
        parts=[],
        falls=[],
        octave=_MidOctave(held, fs, onset, window),
    ).over(noise)


def _broadband_steadiness(response: _Broadband) -> float:
    """How much better a steady sound that stops describes a record than a line.

    The :attr:`Verdict.steadiness` of the broadband curve, or of the sound
    that follows a silence inside its first 10 dB
    (:func:`_steadiness_after_silence`); ``-inf`` where the question is not
    asked: of a curve its background holds too much of
    (:data:`_STEADY_CURVE_CLEAR_DB`), of one that falls 10 dB within the
    window, and of a train of arrivals that goes on to decay
    (:func:`_is_decaying_train`).
    """
    segment, window = response.segment, response.window
    buried = _ratio_db(response.noise * segment.size, float(np.sum(segment)))
    if response.background and buried > _STEADY_CURVE_CLEAR_DB:
        return -math.inf
    steadiness, span = _curve_steadiness(response.held, response.fs, response.onset)
    if span <= window:
        # The curve falls its first 10 dB within the window: what keeps
        # its level before that is one arrival with what leads it, as
        # the direct sound is, and no sound the window can resolve.
        return -math.inf
    if steadiness > 0.0:
        sounding = _after_silence(segment, response.smoothed, window, 0, span)
        if sounding > 0:
            return _steadiness_after_silence(
                response.held[response.onset.index :],
                response.fs,
                segment,
                response.smoothed,
                sounding,
            )
        if _is_decaying_train(response, span):
            return -math.inf
    return steadiness


def _is_decaying_train(response: _Broadband, span: int) -> bool:
    """Whether a record starts with separate arrivals that go on to decay.

    A steady sound fills every sample, and a response computed from image
    sources is at its background most of the time over the first 10 dB of
    its curve (:func:`_between_arrivals`), never meets that background inside
    them, and falls for longer than the window after it last stands near its
    top (:func:`_held_fall`) or keeps its rate (:func:`_rate_kept`).

    :param response: The broadband response.
    :param span: Samples from the direct sound to the first one 10 dB down
        its curve.
    """
    if not (response.background and response.parts):
        return False
    first = response.parts[0]
    if first.start != 0 or first.stop + response.window - 1 < span:
        return False
    if not _between_arrivals(response.segment[:span], response.noise):
        return False
    return response.held_fall(first) > response.window or _keeps_its_rate(
        response.rate_kept(first)
    )


def _sounds_verdict(
    record: GivenRecord, response: _Broadband, steadiness: float
) -> Verdict:
    """What the stretches of a broadband response that is no steady sound say.

    :param record: The record as it was given.
    :param response: Its broadband response.
    :param steadiness: What :func:`_broadband_steadiness` read of it.
    """
    found = _stretches_verdict(response, steadiness)
    if found.kind == "arrivals":
        return found
    sounds = _decaying_sounds(response)
    if not sounds:
        return found
    decay = _decay_of_the_record(response, sounds)
    found = found.with_decay(
        float(response.smoothed[decay.part.peak]) / response.noise,
        math.nan if decay.line is None else decay.line[0],
    )
    if found.kind == "arrivals":
        return found
    return _sequel_verdict(
        found,
        response,
        sounds,
        decay,
        noise_before=_noise_before(record),
    )


def _stretches_verdict(response: _Broadband, steadiness: float) -> Verdict:
    """What every stretch of a response measures, before one is read as its decay."""
    parts, falls = response.parts, response.falls
    noise, window = response.noise, response.window
    peaks = (float(response.smoothed[part.peak]) / noise for part in parts)
    longest_fall = max(falls, default=-1)
    falling = [part for part, fall in zip(parts, falls, strict=True) if fall >= 0]
    rate_kept = math.nan
    if len(falling) == 1 and longest_fall <= window:
        rate_kept = response.rate_kept(falling[0])
    return Verdict(
        steadiness=steadiness,
        peak_over_noise=max(peaks, default=0.0),
        longest_fall=longest_fall,
        window=window,
        falling=len(falling),
        beside_arrivals=_beside_arrivals(
            response.segment, response.smoothed, parts, noise
        ),
        rate_kept=rate_kept,
    )


def _decaying_sounds(response: _Broadband) -> list[_Part]:
    """The stretches of a response one of which can be its decay.

    Those that are sounds, less, where the record ends in its background,
    the ones that are at the background most of the time from the start of
    their sound and fall within the window: a direct sound with the
    reflections next to it.
    """

    def between_arrivals(part: _Part) -> bool:
        begins = _sound_start(part, response.segment, response.window)
        sound = response.segment[begins : part.stop]
        return response.background and _between_arrivals(sound, response.noise)

    return [
        part
        for part, fall in zip(response.parts, response.falls, strict=True)
        if part.sound and not (fall <= response.window and between_arrivals(part))
    ]


def _read_decay(response: _Broadband, part: _Part) -> _Decay:
    """A stretch read as a decay, with the direct sound it starts with set aside.

    It is divided where it rises 10 dB or more over a level it has fallen to
    (:func:`_at_its_rise`), for as long as what follows the rise offers a
    line and what comes before it is its direct sound.
    """
    found = _Decay(part, part, response.line_of(part))
    while found.line is not None:
        halves = response.divided(found.part)
        if halves is None:
            break
        head, rest = halves
        line = response.line_of(rest)
        if line is None or not response.is_direct_sound(head, response.line_of(head)):
            break
        found = _Decay(part, rest, line)
    return found


def _ends_as_direct_sound(response: _Broadband, found: _Decay) -> int | None:
    """Where a stretch ends that can be the direct sound of a later decay.

    At the end of the stretch where it offers no line and falls for longer
    than the window after it last stands near its top (:func:`_held_fall`),
    as a direct sound with a few reflections long after it does, where a
    train held and stopped falls within the window; where its line meets the
    noise where it offers one and is a direct sound
    (:func:`_is_direct_sound`). ``None`` for a stretch that is neither.
    """
    if found.line is None:
        if response.held_fall(found.part) <= response.window:
            return None
        return found.part.stop
    if response.is_direct_sound(found.part, found.line):
        return response.meets_noise(found.part, found.line)
    return None


def _leads_to(response: _Broadband, sounds: list[_Part], part: _Part) -> _Decay:
    """The decay a stretch is, or leads to as a direct sound does.

    Where the stretch is the direct sound of a later one
    (:func:`_ends_as_direct_sound`), the decay is the later sound that holds
    the most energy among those that start within their own reverberation
    time of it (:func:`_within_its_time`), asked the same in turn; where none
    does, the stretch is a sound of its own.

    :param response: The broadband response.
    :param sounds: Its sounds one of which can be the decay.
    :param part: The stretch asked.
    """
    found = _read_decay(response, part)
    while True:
        ends = _ends_as_direct_sound(response, found)
        if ends is None:
            return found
        tails = [
            _read_decay(response, other) for other in sounds if other.start >= ends
        ]
        within = [
            tail
            for tail in tails
            if tail.line is not None
            and _within_its_time(found.part, tail.part, tail.line[0], response.fs)
        ]
        if not within:
            return found
        found = max(within, key=lambda tail: tail.whole.excess)


def _decay_of_the_record(response: _Broadband, sounds: list[_Part]) -> _Decay:
    """The stretch a record's decay is read from: the loudest sound or its decay.

    It offers no line where it is itself an arrival with what it rings, after
    another one that was set aside as its direct sound
    (:func:`_is_direct_sound`): a direct sound is that of a decay, and
    arrivals heard one after another through a measuring chain are a train.
    """
    found = _leads_to(response, sounds, max(sounds, key=lambda part: part.excess))
    if not response.is_direct_sound(found.part, found.line):
        return found
    follows_another = found.part is not found.whole or any(
        part.stop <= found.part.start
        and response.is_direct_sound(part, response.line_of(part))
        for part in sounds
    )
    return _Decay(found.whole, found.part, None) if follows_another else found


def _sequel_verdict(
    found: Verdict,
    response: _Broadband,
    sounds: list[_Part],
    decay: _Decay,
    *,
    noise_before: bool,
) -> Verdict:
    """What follows the decay of a record: later sounds, a stop, or neither.

    :param found: What was read of the record up to its decay.
    :param response: Its broadband response.
    :param sounds: Its sounds one of which can be the decay.
    :param decay: The decay.
    :param noise_before: Whether the record holds noise before its sound.
    """
    t1 = decay.part.stop
    if decay.line is not None:
        t1 = response.meets_noise(decay.part, decay.line)
    later = response.sounds_from(t1)
    lacking, stops = -math.inf, math.nan
    ahead = None
    if response.background and not later:
        ahead = _as_a_later_sound(response, sounds, decay)
    if ahead is not None:
        later = ahead
    else:
        lacking, stops = _stop_above_background(response, decay, t1)
    onset, fs = response.onset.index, response.fs
    return found.with_sequel(
        spans=tuple(
            (onset + part.start, onset + part.stop + response.window - 1)
            for part in later
        ),
        resumes=later[0].start / fs if later else math.nan,
        lacking=lacking,
        stops=stops,
        meeting=t1 / fs if noise_before else math.nan,
    )


def _stop_above_background(
    response: _Broadband, decay: _Decay, t1: int
) -> tuple[float, float]:
    """Where a decay is gated or interrupted over its background, if it is.

    Where the record ends in its background, the decay falls over more than
    the window, its line still stands 10 dB or more over the noise where the
    stretch ends, and nothing sounds between that end and ``t1``
    (:func:`_holds_nothing`), the record stops there.

    :param response: The broadband response.
    :param decay: The decay.
    :param t1: Sample at which its line meets the noise.
    :return: The :attr:`Verdict.lacking` and the :attr:`Verdict.stops` of the
        record; ``-inf`` and NaN where its decay does not stop.
    """
    part, noise, fs = decay.part, response.noise, response.fs
    fall = _fall(part, response.levels, noise)
    if decay.line is None or not response.background or fall <= response.window:
        return -math.inf, math.nan
    slope, intercept = decay.line
    stand = intercept + slope * part.stop / fs
    if not (
        stand >= _level_db(noise) + TRUST_MARGIN_DB
        and not any(part.stop <= other.start < t1 for other in response.parts)
        and _holds_nothing(response.segment[part.stop : t1], noise)
    ):
        return -math.inf, math.nan
    rate = -slope * math.log(10.0) / 10.0
    lost = 10.0 ** (stand / 10.0) / rate
    total = float(np.sum(response.segment - noise)) / fs
    return _ratio_db(lost, total + lost), part.stop / fs


def _as_a_later_sound(
    response: _Broadband, sounds: list[_Part], decay: _Decay
) -> list[_Part] | None:
    """The later sounds of a record whose decay is itself one of them.

    Asked where the record ends in its background and nothing sounds after
    the decay: a response followed by a louder sound would otherwise read
    that sound as the decay and the response as its early part, and the
    record cannot tell which of the two is the response either way.

    :return: The sounds from the earlier one on; ``None`` where the decay is
        no later sound.
    """
    later = _after_an_earlier_decay(response, sounds, decay)
    if later or decay.line is None:
        return later
    late = _after_its_time(response, decay, decay.line[0])
    return later if late is None else late


def _after_an_earlier_decay(
    response: _Broadband, sounds: list[_Part], decay: _Decay
) -> list[_Part] | None:
    """The sounds after an earlier stretch that met the noise before the decay.

    An earlier stretch that falls for longer than the window has met the
    noise along its own line, or along that of the decay it leads to as a
    direct sound does to its reverberation (:func:`_leads_to`), unless it
    leads to the decay itself.

    :return: The sounds from that meeting on; ``None`` where no earlier
        stretch met the noise before the decay starts.
    """
    begins = decay.part.start
    falling = [
        part
        for part in sounds
        if part.stop <= begins
        and _fall(part, response.levels, response.noise) > response.window
    ]
    for part in falling:
        if decay.line is None:
            earlier = _read_decay(response, part)
        else:
            earlier = _leads_to(response, sounds, part)
        if earlier.line is None or earlier.part == decay.part:
            continue
        met = response.meets_noise(earlier.part, earlier.line)
        if begins >= met:
            return response.sounds_from(met)
    return None


def _after_its_time(
    response: _Broadband, decay: _Decay, slope: float
) -> list[_Part] | None:
    """The sounds after an earlier stretch the decay starts too late to follow.

    The decay is a later sound when it starts later than its own
    reverberation time after an earlier stretch, an arrival or a sound
    (:func:`_within_its_time`): no room sends its first reflections that
    late. What the stretch of the decay holds before it rises
    (:func:`_risen_from`) is such an earlier stretch too.

    :param response: The broadband response.
    :param decay: The decay.
    :param slope: Slope of its 5.3.3 line, in dB per second.
    :return: The sounds from the last such stretch on, the decay among them;
        ``None`` where there is none.
    """
    before = [part for part in response.parts if part.stop <= decay.part.start]
    risen = _risen_from(response, decay.whole, decay.part.peak)
    for part in reversed([*before, *risen]):
        if _within_its_time(part, decay.part, slope, response.fs):
            continue
        later = response.sounds_from(part.stop)
        if part.start >= decay.whole.start:
            return [replace(decay.part, start=part.stop), *later]
        return later
    return None


def _risen_from(response: _Broadband, part: _Part, top: int) -> list[_Part]:
    """What a stretch holds before each rise of 10 dB or more ahead of ``top``."""
    left: list[_Part] = []
    halves = response.divided(part)
    while halves is not None and halves[0].stop <= top:
        head, rest = halves
        left.append(head)
        halves = response.divided(rest)
    return left


def _noise_before(record: GivenRecord) -> bool:
    """Whether a record holds noise before its sound, the background it decays to.

    A start found on the record says so by its level over that noise
    (:attr:`Onset.snr`); a start the caller gave is read from the samples
    before it, which hold none where they are digital silence or too few
    (:attr:`GivenRecord.holds_background_before`).
    """
    return math.isfinite(record.onset.snr) or record.holds_background_before


@dataclass(frozen=True)
class BandSpan:
    """Where a squared band signal was recorded and where it is integrated.

    Indices count the samples of the squared band signal.

    :ivar start: Sample the integration starts at.
    :ivar record_start: First sample that was recorded.
    :ivar record_stop: One past the last sample that was recorded.
    :ivar guard: Samples at the end of the record that are not used.
    :ivar smooth: Length of the smoothing boxcar, in samples.
    :ivar origin: Sample the direct sound starts at, which an integration
        limit is counted from: the integration stops where the line has
        fallen that limit from its level there, whatever the length of the
        smoothing.
    :ivar ringing: Samples after ``record_stop`` that hold the ringing of a
        forward filter, integrated with a record read whole.
    """

    start: int
    record_start: int
    record_stop: int
    guard: int
    smooth: int
    origin: int
    ringing: int = 0

    @property
    def stop(self) -> int:
        """One past the last usable sample."""
        return self.record_stop - self.guard

    @property
    def usable(self) -> int:
        """Usable samples from the start of the integration on."""
        return self.stop - max(self.start, self.record_start)

    def read_to(self, stop: int) -> Self:
        """The same span read up to the sample *stop*, with no ringing after it."""
        return replace(self, guard=self.record_stop - stop, ringing=0)


def integrate(
    squared: SquaredBand,
    *,
    integration_limit: float | None = None,
    whole: bool = False,
    last_arrival: float = 0.0,
    background: bool = False,
    stopped_short: bool = False,
    unmet: bool = False,
) -> Integration:
    """Backward integral of a squared band signal, truncated and compensated.

    ISO 3382-1:2009, 5.3.3. The noise power is the mean of the last tenth of
    the usable samples. A line is fitted to the smoothed squared signal from
    5 dB under its peak to 10 dB over the noise; the integration stops where
    that line crosses the noise, and the tail cut off is added as the
    constant C of Equation (3), with the rate of the last 10 dB above the
    noise. Where the band stands over that line as it meets the noise, on a
    decay of two slopes, the line is drawn again through the slower part, and
    gives the point the integration stops at and the rate of C
    (:func:`_representative_line`). Where the record ends before the line
    reaches the noise, the integration runs to its end and the tail continues
    the line from there. Where no line can be fitted, or the part it would be
    fitted to is too thin to give its slope, nothing is cut and nothing is
    added.

    The noise power is subtracted from each recorded sample before the
    truncation point when the record reaches the noise. 5.3.3 does not
    prescribe that; it is an algorithm in the sense of Clause 6.

    A record that ends in separate arrivals holds no background noise and no
    decay for a line to follow (:func:`ends_in_arrivals`). Asked to, the
    band is integrated whole instead, as Equation (1) reads with no noise to
    compensate: every sample counts, the ringing of the last arrivals
    included, nothing is subtracted and nothing is added
    (:func:`_whole_integration`).

    A record whose broadband response holds no decay to read
    (:func:`record_verdict`) is integrated as its verdict says:

    - a steady sound that stops, or a sound that starts again after its
      decay, is integrated whole to its last sample with the noise power
      taken off where the record and the band both end in their background
      (:func:`_held_integration`, :func:`_holds_its_own_sound`), and nothing
      added: C, D and Ts are the record's own integrals, and a band that
      ends in a sound of its own keeps every sample. Its decay times keep
      10 dB clear of what it holds from where the record sounds again, less
      what its own decay, continued, holds there (:func:`_continued_decay`),
      and of the tail C it has read as one decay of the whole record
      (:func:`_decay_level`). A band that meets its background before the
      record sounds again is read as one decay instead, integrated up to its
      own t1 as 5.3.3 reads a decay, and what it holds after t1 enters
      neither its integral nor its clarity (:func:`_met_before`); its decay
      times still keep 10 dB clear of the energy it holds of the record's
      later sounds (:func:`analyse_band`). A band shown to hold the later
      sound is integrated again on the record cut before it, one decay, by
      :func:`analyse_band`;
    - separate arrivals keep the truncation of their line, which bounds the
      noise a band integrates, but no tail is added, as no decay is there for
      C to continue; with no line they are integrated whole as above;
    - a decay that stops above its background is read as a record that ends
      where it stops (:func:`_stopped_integration`). A band of such a record
      whose decay meets a background of its own comes here as one decay
      (:func:`_ends_where_its_background_falls`).

    A tail is added only where the band still follows its line where the
    record ends (:func:`_truncate`).

    :param squared: The squared band signal, with what the broadband response
        says of its record. That is not read with ``whole``.
    :param integration_limit: Level under the decay line at the start of the
        direct sound (:attr:`BandSpan.origin`) at which the integration
        stops, in dB (negative), when that comes before the truncation point;
        nothing is added then. It is reached on the line the band is
        truncated with (:func:`_truncate`). ``None`` leaves the truncation to
        the noise.
    :param whole: Integrate the band whole, to the last sample of ``q``, with
        no noise estimate, no line, no truncation and no tail.
    :param last_arrival: Energy the band holds of the last sample of the
        record alone, its last arrival; read only with ``whole``.
    :param background: Whether the record ends in its background
        (:attr:`GivenRecord.ends_in_its_background`), so that its noise power is taken
        off where it is integrated whole. The band is asked apart afterwards
        (:func:`_holds_its_own_sound`).
    :param stopped_short: Whether the band is read to a stop short of the
        record that its reference sets (:func:`recorded_stops`), not its
        background. Where the line of one decay does not reach the noise
        read on the last tenth before that stop, the band has not met its
        background there: that tenth is its decay, and the line is fitted
        from 5 dB under the peak down to the stop, with no noise to keep
        10 dB clear of, the integral runs to the stop with nothing taken
        off, and the tail continues that line (5.3.3, Equation (3)). Kept
        10 dB over a level its decay crosses, the line would be drawn
        through the first few decibels after the direct sound only, and its
        tail, too slow, would carry C, D and Ts with it.
    :param unmet: Whether the level the line of the band meets is known to be
        its own decay and not a background, before a stop its reference sets
        (:func:`_over_its_background`) or before the end of a record that ends
        over its background (:func:`_own_level`): the band is then read so
        whatever the line does, and one of separate arrivals with no line.
    :return: The integral and what it was truncated with.
    """
    span = squared.span
    if span.usable < _MIN_BAND_SAMPLES:
        return _short_integration(squared, whole=whole, last_arrival=last_arrival)
    if whole:
        integration_limit = None
        squared = SquaredBand(squared.q, squared.fs, span)
    reading, band = squared.verdict, squared.band
    kind = reading.kind
    if kind == "stopped":
        return _stopped_integration(
            band, reading, subtract=background, integration_limit=integration_limit
        )
    line = _line_to_integrate(band, reading, unmet=unmet)
    if line is None and kind != "decay":
        return _held_integration(band, reading, subtract=background)
    cut = band.truncated(
        line, integration_limit=integration_limit, head=band.head_of(reading)
    )
    last_tenth = band.noise
    if whole:
        return _whole_integration(
            squared,
            end=span.stop - band.tail,
            cut=None if line is None else cut,
            last_arrival=last_arrival,
        )
    if kind == "decay" and (unmet or (stopped_short and not cut.seen)):
        band, line, cut = band.drawn_to_its_stop(line, cut, integration_limit)
    integration = _truncated_integration(band, line, cut, arrivals=kind == "arrivals")
    if kind != "decay":
        return integration
    return integration.of_one_decay(
        last_tenth, _first_meeting(band) if line is None else None
    )


def _first_meeting(band: _Band) -> int | None:
    """Sample at which a band with no decay line first meets its noise.

    The first smoothed window at or under the noise after the band's
    maximum, read through the rises :func:`_meets_background` reads through
    once the decay of the record has met its own noise
    (:attr:`Verdict.meeting`); the first such window where the record gives
    no meeting. Counted at the middle of the window, on the samples of the
    band signal.

    :param band: The band.
    :return: The sample, or ``None`` where the band never meets its noise.
    """
    smoothed = band.smoothed
    if band.noise <= 0.0 or not smoothed.size:
        return None
    peak = int(np.argmax(smoothed))
    if band.after is None:
        under = np.flatnonzero(smoothed[peak:] <= band.noise)
        if not under.size:
            return None
        met = int(under[0])
    else:
        levels = band.levels[peak:]
        met = _meets_background(levels, peak, band.window, band.noise, band.after)
        if met >= smoothed.size - peak:
            return None
    return band.span.start + peak + met + band.window // 2


def _ends_where_the_record_does(squared: SquaredBand) -> SquaredBand:
    """Where a band of a record that ends under its background ends (4.2.2.3).

    At the end the record is read to have (:attr:`Verdict.faded`), whatever
    its verdict, and earlier where the band's own end lies under the level
    it held before (:func:`_under_its_background`, in four half tenths of
    the band with its own smoothing window): a record gated band by band
    closes each band at its own time. The ringing of a forward filter after
    the record is not read either: it rings the fall. A band too short for
    that, and one of a record that is not edited, is read as it was recorded.

    :param squared: The squared band signal.
    :return: The signal up to that end, or *squared* itself.
    """
    span, faded = squared.span, squared.verdict.faded
    if math.isnan(faded):
        return squared
    first = max(span.start, span.record_start)
    ends = min(span.stop, span.origin + round(faded * squared.fs))
    power = squared.q[first:ends]
    ends -= _under_its_background(power, span.smooth, pieces=1, held=4)[0]
    if ends - first < _MIN_BAND_SAMPLES:
        return squared
    return squared.read_to(ends)


@dataclass(frozen=True)
class _Band:
    """A squared band signal with what 5.3.3 reads of it before integrating it.

    :ivar q: The squared band signal.
    :ivar fs: Sample rate in Hz.
    :ivar span: Where it was recorded and where the integration starts.
    :ivar smoothed: The band from the start of the integration on, smoothed
        by a moving boxcar of ``window`` samples.
    :ivar levels: Its levels in dB (:func:`_levels_of`), which every line drawn
        through the band and every question of where it falls is read from.
    :ivar window: Length of the boxcar, in samples.
    :ivar tail: Samples of the last tenth the noise is read from.
    :ivar noise: The noise power of the band.
    :ivar after: Samples from the start of the integration to where the
        decay of the record meets its background, or ``None``.
    :ivar dynamic_range: Maximum of the band over the noise read of it, in dB. A
        band drawn with no noise to keep clear of keeps it
        (:meth:`drawn_to_its_stop`).
    """

    q: NDArray[np.float64]
    fs: float
    span: BandSpan
    smoothed: NDArray[np.float64]
    levels: NDArray[np.float64]
    window: int
    tail: int
    noise: float
    after: int | None
    dynamic_range: float
    _cells: dict[tuple[float, int], _Cells | None] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    @cached_property
    def line(self) -> tuple[float, float] | None:
        """The 5.3.3 line of the whole band (:func:`_decay_line`)."""
        return self.line_through(self.smoothed.size, after=self.after)

    def cells(self, bandwidth: float, first: int) -> _Cells | None:
        """The cells of the band from a sample on (:meth:`_Cells.of`), read once.

        :param bandwidth: Its bandwidth in Hz.
        :param first: Sample of the smoothed band the first of them starts at.
        """
        asked = (bandwidth, first)
        if asked not in self._cells:
            self._cells[asked] = _Cells.of(self, bandwidth, first)
        return self._cells[asked]

    def line_through(
        self, stop: int, *, after: int | None = None, cut: bool = False
    ) -> tuple[float, float] | None:
        """The 5.3.3 line of the first windows of the band (:func:`_decay_line`).

        :param stop: One past the last window.
        :param after: As for :func:`_decay_line`, and so is the other.
        """
        return _decay_line(
            self.smoothed[:stop],
            self.window,
            self.fs,
            self.noise,
            levels=self.levels[:stop],
            after=after,
            cut=cut,
        )

    def line_before(self, resume: int) -> tuple[float, float] | None:
        """The 5.3.3 line fitted to the windows that end before a later sound.

        :param resume: Samples from the start of the integration to it.
        """
        return self.line_through(self.head_before(resume), after=self.after, cut=True)

    def truncated(
        self,
        line: tuple[float, float] | None,
        *,
        integration_limit: float | None,
        head: int | None = None,
    ) -> _Truncation:
        """Where the band is truncated along a line (:func:`_truncate`).

        At the end of the usable record, with nothing added, without a line.

        :param line: The decay line of the band, or ``None``.
        :param integration_limit: Passed to :func:`_truncate`.
        :param head: Smoothed windows a line can be drawn again from: those
            that end before the record sounds again (:meth:`head_before`), or
            ``None`` for all of them.
        """
        if line is None:
            return _Truncation(self.span.stop, seen=False, limited=False)
        return _truncate(
            line,
            self.smoothed,
            self.window,
            self.fs,
            self.noise,
            start=self.span.start,
            stop=self.span.stop,
            tail=self.tail,
            integration_limit=integration_limit,
            origin=self.span.origin,
            head=head,
        )

    def drawn_to_its_stop(
        self,
        line: tuple[float, float] | None,
        cut: _Truncation,
        integration_limit: float | None,
    ) -> tuple[_Band, tuple[float, float] | None, _Truncation]:
        """The band read as one that has not met its background at its stop.

        Its line is fitted down to the stop, with no noise to keep clear of.
        Where no such line can be fitted the band is left as it was read.

        :param line: The line the band was read along, or ``None``.
        :param cut: Where it was truncated along it.
        :param integration_limit: As for :func:`integrate`.
        :return: The band, its line and its truncation.
        """
        bare = replace(self, noise=_TINY)
        drawn = bare.line
        if drawn is None:
            return self, line, cut
        return bare, drawn, bare.truncated(drawn, integration_limit=integration_limit)

    def head_before(self, resume: int) -> int:
        """Smoothed windows that end before a later sound, ``resume`` samples on."""
        return max(resume - self.window + 1, 1)

    def head_of(self, reading: Verdict) -> int | None:
        """The windows a line can be drawn again from, ``None`` for all of them.

        Those that end before the record sounds again, where it does.
        """
        if reading.kind != "resounds":
            return None
        return self.head_before(self.resumes(reading))

    def resumes(self, verdict: Verdict) -> int:
        """Samples from the start of the integration to where the record sounds again."""
        return self.span.origin + round(verdict.time * self.fs) - self.span.start


def _over_noise_db(q: NDArray[np.float64], span: BandSpan, noise: float) -> float:
    """Maximum of a squared band signal over its noise, in dB; ``inf`` over none."""
    peak = float(np.max(q[span.start : span.record_stop]))
    if noise > 0.0 and peak > 0.0:
        return 10.0 * math.log10(peak / noise)
    return math.inf


def _read_band(
    q: NDArray[np.float64], fs: float, span: BandSpan, meeting: float
) -> _Band:
    """Smooth a squared band signal and read the noise it decays to (5.3.3).

    :param q: The squared band signal.
    :param fs: Sample rate in Hz.
    :param span: Where it was recorded and where the integration starts.
    :param meeting: Seconds from the direct sound at which the decay of the
        record meets its background (:attr:`Verdict.meeting`), or NaN.
    """
    start, stop = span.start, span.stop
    tail = samples_of_a_tenth(span.usable)
    segment = q[start : span.record_stop]
    window = min(max(span.smooth, 1), segment.size)
    smoothed = _smoothed(segment, window)
    after = None
    if not math.isnan(meeting):
        after = span.origin - start + round(meeting * fs)
    noise = float(np.mean(q[stop - tail : stop]))
    return _background_after_decay(
        _Band(
            q=q,
            fs=fs,
            span=span,
            smoothed=smoothed,
            levels=_levels_of(smoothed),
            window=window,
            tail=tail,
            noise=noise,
            after=after,
            dynamic_range=_over_noise_db(q, span, noise),
        )
    )


@dataclass(frozen=True)
class SquaredBand:
    """A squared band signal, read once for whatever is asked of it (5.3.3).

    Where the band ends, which line it is truncated along and whether the level
    it met is its own decay are asked one after another of the same samples, and
    each integral of them is taken from the same reading. The same signal read to
    another sample is another one.

    :ivar q: The squared band signal.
    :ivar fs: Sample rate in Hz.
    :ivar span: Where it was recorded and where the integration starts.
    :ivar verdict: What the broadband response says of the record: one decay
        where nothing was read of it.
    :ivar known: The band as it was read, where these samples already were with
        another verdict (:meth:`of_one_decay`).
    """

    q: NDArray[np.float64]
    fs: float
    span: BandSpan
    verdict: Verdict = field(default_factory=Verdict)
    known: _Band | None = None

    def read_to(self, stop: int) -> SquaredBand:
        """The same signal read to an earlier end (:meth:`BandSpan.read_to`)."""
        span = self.span.read_to(stop)
        return SquaredBand(self.q, self.fs, span, self.verdict)

    def of_one_decay(self) -> SquaredBand:
        """The same signal and the same reading of it, as that of one decay."""
        one = self.verdict.of_one_decay()
        return SquaredBand(self.q, self.fs, self.span, one, known=self.band)

    @cached_property
    def band(self) -> _Band:
        """The band smoothed, with the noise it decays to (:func:`_read_band`)."""
        if self.known is not None:
            return self.known
        return _read_band(self.q, self.fs, self.span, self.verdict.meeting)


def _line_to_integrate(
    band: _Band, verdict: Verdict, *, unmet: bool
) -> tuple[float, float] | None:
    """The line a band is truncated along, as the verdict of its record says.

    Its 5.3.3 line, or that of a band that meets its background before the
    record sounds again (:func:`_met_before`); ``None`` for a steady sound,
    which has no decay for a line to follow, and for a band of separate
    arrivals whose line met their own level (``unmet``, :func:`integrate`).
    """
    kind = verdict.kind
    if kind == "steady" or (unmet and kind == "arrivals"):
        return None
    if kind == "resounds":
        return _met_before(band, verdict)
    return band.line


def _short_integration(
    squared: SquaredBand, *, whole: bool, last_arrival: float
) -> Integration:
    """Backward integral of a band too short to estimate its noise.

    Every recorded sample counts, with no line, no truncation and no tail;
    ``whole`` integrates the ringing after them too
    (:func:`_whole_integration`).
    """
    span = squared.span
    if whole:
        return _whole_integration(
            squared, end=span.stop, cut=None, last_arrival=last_arrival
        )
    return Integration(
        energy=_backward_sum(squared.q[span.start : span.record_stop], squared.fs),
        start=span.start,
        stop=span.record_stop,
        record_start=span.record_start,
        noise=_NAN,
        noise_used=0.0,
        tail_energy=0.0,
        line_power=0.0,
        decay_constant=_NAN,
        dynamic_range=_NAN,
        truncation_level=math.inf,
    )


def _truncated_integration(
    band: _Band,
    line: tuple[float, float] | None,
    cut: _Truncation,
    *,
    arrivals: bool,
) -> Integration:
    """Backward integral of a band truncated along its line, with its tail (5.3.3).

    :param band: The band.
    :param line: The line it is truncated along, or ``None``.
    :param cut: Where that line truncates it.
    :param arrivals: Whether the record holds separate arrivals, which have
        no decay for C to continue.
    :return: The integral. A band that sounds again before it meets its
        background keeps its decay times 10 dB clear of all it holds from
        where it falls lowest before that sound (:func:`_band_sounds_again`).
    """
    start, fs = band.span.start, band.fs
    # No decay for C to continue: a band past where it follows its line,
    # or a record of arrivals (5.3.3, Equation (3)). The tail it would
    # have added is what the record lacks of its decay there.
    continued = cut.supported and not arrivals
    tail_energy = cut.tail_energy if continued else 0.0
    lacking = 0.0 if cut.supported or arrivals else cut.tail_energy
    noise_used = band.noise if cut.seen else 0.0
    increments = band.q[start : cut.stop].copy()
    increments[max(band.span.record_start - start, 0) :] -= noise_used
    energy = _backward_sum(increments, fs) + tail_energy
    total = float(energy[0])
    level = _truncation_level(cut, total, fitted=line is not None and continued)
    if lacking > 0.0:
        level = _ratio_db(lacking, total + lacking)
    held = _HeldFrom()
    if not arrivals and not cut.seen:
        held = _held_from(band, line, energy, end=cut.stop - start)
    return Integration(
        energy=energy,
        start=start,
        stop=cut.stop,
        record_start=band.span.record_start,
        noise=band.noise,
        noise_used=noise_used,
        tail_energy=tail_energy,
        line_power=cut.line_power,
        decay_constant=cut.decay_constant,
        dynamic_range=band.dynamic_range,
        truncation_level=max(level, held.level),
        sounds_again=held.time,
        sounds_again_level=held.level,
        lacking=lacking,
        first_crossing=cut.first_crossing,
    )


class _HeldFrom(NamedTuple):
    """Where a band falls lowest before it sounds again, and what it holds after.

    :ivar time: Seconds from the direct sound; NaN where it does not
        (:attr:`Integration.sounds_again`).
    :ivar level: Level of what it holds from there on under its whole energy, in
        dB; ``-inf`` where it does not (:attr:`Integration.sounds_again_level`).
    """

    time: float = math.nan
    level: float = -math.inf


def _held_from(
    band: _Band,
    line: tuple[float, float] | None,
    energy: NDArray[np.float64],
    *,
    end: int,
) -> _HeldFrom:
    """What a band that sounds again before it meets its background holds from there.

    No decay time is read within 10 dB of all it holds from where it falls lowest
    before that sound (:func:`_band_sounds_again`).

    :param band: The band.
    :param line: The line it is truncated along, or ``None``: with no line no
        window of the band can be told from its decay.
    :param energy: Its backward integral, tail included.
    :param end: Samples from the start of the integration to where it ends.
    """
    if line is None:
        return _HeldFrom()
    again = _band_sounds_again(band, line, end=end)
    if again is None:
        return _HeldFrom()
    span = band.span
    return _HeldFrom(
        time=(span.start + again - span.origin) / band.fs,
        level=_ratio_db(float(energy[again]), float(energy[0])),
    )


def _decay_level(band: _Band, total: float, head: int) -> float:
    """Level of the tail a band of a record that sounds again has as one decay.

    The band read as one decay of the whole record, as 5.3.3 reads a band of
    a record that does not sound again: its line (:func:`_decay_line`), which
    ends where the decay of the record meets its background, truncated as
    :func:`_truncate` truncates it. The tail C it adds there, where the line
    meets the noise or where the record ends, or the decay the record lacks
    where the band no longer follows the line at its end, is a level its
    decay times keep 10 dB clear of, under the band's whole energy and that
    tail, as they do in a record that does not sound again. A band integrated
    whole to its last sample keeps clear of no less than that: a band that
    falls through its line and then holds a plateau over its noise until the
    later sound would read that plateau as its decay.

    :param band: The band.
    :param total: The whole energy of the band's integral.
    :param head: Smoothed windows that end before the later sound, those its
        line can be drawn again from.
    :return: The level in dB; ``-inf`` where the band holds no line.
    """
    line = band.line
    if line is None:
        return -math.inf
    cut = band.truncated(line, integration_limit=None, head=head)
    return _ratio_db(cut.tail_energy, total + cut.tail_energy)


def _continued_decay(
    band: _Band, line: tuple[float, float], resume: int
) -> tuple[float, float] | None:
    """The decay a band of a record that sounds again still holds when it does.

    The 5.3.3 line the band holds before the later sound
    (:meth:`_Band.line_before`), where the band follows it: every
    smoothed window but one window's worth, from the band's maximum to where
    the line reaches 10 dB over the noise, lies within 10 dB of the line,
    after the later sound starts as well as before. That decay, continued
    past the later sound, is the band's own, as C continues it (5.3.3,
    Equation (3)), and the later sound adds nothing to the band it holds.
    A band that sounds again in itself, over its line, is not taken for one.

    :param band: The band.
    :param line: That line.
    :param resume: Samples from the start of the integration to the later
        sound.
    :return: The power of the line where the later sound starts and its rate
        in 1/s; ``None`` where the band does not follow one.
    """
    window, fs, size = band.window, band.fs, band.smoothed.size
    slope, intercept = line
    first = int(np.argmax(band.smoothed[: band.head_before(resume)]))
    levels = band.levels[first:]
    drawn = intercept + slope * (np.arange(first, size) + 0.5 * window) / fs
    above = drawn > _level_db(band.noise) + TRUST_MARGIN_DB
    off = settled(np.abs(levels - drawn)[above]) > TRUST_MARGIN_DB
    if np.count_nonzero(off) > window:
        return None
    constant = -slope * math.log(10.0) / 10.0
    return 10.0 ** ((intercept + slope * resume / fs) / 10.0), constant


def _met_before(band: _Band, verdict: Verdict) -> tuple[float, float] | None:
    """The 5.3.3 line of a band that meets its background before the record sounds again.

    The record, cut where it sounds again, reads as one decay
    (:attr:`Verdict.before`), and the band's own line, fitted to what it
    holds before that point, crosses its noise there too: the band has its
    t1 of ISO 3382-1:2009, 5.3.3, and 5.3.3 integrates it up to that point
    and leaves out all that follows, whatever it is. What the record holds
    later then enters neither the band's integral nor its clarity, and the
    band is read as one decay; its decay times still keep 10 dB clear of
    the energy it holds of the record's later sounds
    (:func:`_later_energy`), on both curves. ``None`` where the record cut
    there holds no decay or the band does not meet its noise before it.

    The question is asked of the band signal filtered from the whole record,
    where a filter run in reverse rings the later sound back into the stretch
    before it: a band can then show no line there although the record cut at
    that sound gives it one. That is asked of the cut record itself
    (:meth:`_TwoReadings.witness`).

    :param band: The band.
    :param verdict: What the broadband response says of the record, a
        record that sounds again.
    :return: The line, slope in dB per second and intercept in dB.
    """
    if verdict.before is None or verdict.before.kind != "decay":
        return None
    resume = band.resumes(verdict)
    line = band.line_before(resume)
    if line is None:
        return None
    cut = band.truncated(line, integration_limit=None, head=band.head_before(resume))
    return line if cut.seen and cut.stop - band.span.start <= resume else None


def _held_integration(band: _Band, verdict: Verdict, *, subtract: bool) -> Integration:
    """Backward integral of a band whose record holds no single decay.

    A steady sound that stops, separate arrivals with no line, or a decay
    followed by a later sound: the integral is the record's own, to its last
    usable sample, with the noise power taken off the recorded samples where
    the record ends in its background, and nothing added. C, D and Ts are
    then the record's own integrals (Equations (A.10), (A.11) and (A.13)
    integrate the squared response over windows and need no decay). Where
    the band, with no decay line, ends in a sound of its own instead, it is
    integrated again with nothing taken off (:func:`_holds_its_own_sound`).

    :param band: The band.
    :param verdict: What the broadband response says of the record, whose
        level (:attr:`Verdict.level`) decay times keep 10 dB clear of.
    :param subtract: Whether the noise power is taken off each recorded
        sample: where the record ends in its background.
    :return: The integral.
    """
    span = band.span
    start, stop = span.start, span.stop + span.ringing
    noise = band.noise if subtract else 0.0
    increments = band.q[start:stop].copy()
    recorded = slice(
        max(span.record_start - start, 0),
        max(min(span.record_stop, stop) - start, 0),
    )
    increments[recorded] -= noise
    energy = _backward_sum(increments, band.fs)
    floor = _LaterFloor(verdict.level)
    if verdict.kind == "resounds":
        floor = _later_floor(band, verdict, energy)
    return Integration(
        energy=energy,
        start=start,
        stop=stop,
        record_start=span.record_start,
        noise=band.noise,
        noise_used=noise,
        tail_energy=0.0,
        line_power=0.0,
        decay_constant=_NAN,
        dynamic_range=band.dynamic_range,
        truncation_level=floor.level,
        continued_power=floor.continued_power,
        continued_constant=floor.continued_constant,
    )


@dataclass(frozen=True)
class _LaterFloor:
    """What the decay times of a band of a record with no single decay keep clear of.

    :ivar level: The level they keep 10 dB clear of, in dB.
    :ivar continued_power: :attr:`Integration.continued_power`.
    :ivar continued_constant: :attr:`Integration.continued_constant`.
    """

    level: float
    continued_power: float = 0.0
    continued_constant: float = math.nan


def _later_floor(
    band: _Band, verdict: Verdict, energy: NDArray[np.float64]
) -> _LaterFloor:
    """What the decay times of a band keep clear of where its record sounds again.

    ``+inf`` where the band shows no decay line before the later sound
    (:meth:`_Band.line_before`): it then has no decay there for a decay time to
    read, whatever the later sound holds of the band. Otherwise the highest of
    the level the verdict sets, that of the tail the band has as one decay
    (:func:`_decay_level`) and that of what it holds from the later sound on. What it holds there
    is read on ``energy``, which has the level the band ends at taken off
    each sample where the record ends in its background: that level is taken
    off the stretch after the record sounds again, besides the band's own
    decay continued (:func:`_continued_decay`). It stays so for a band that
    ends in a sound of its own and is integrated again with nothing taken
    off (:meth:`Integration.with_floor_of`).

    :param band: The band.
    :param verdict: What the broadband response says of the record.
    :param energy: The backward integral of the band, to its last sample.
    """
    total = float(energy[0])
    resume = band.resumes(verdict)
    level = math.inf
    line = band.line_before(resume)
    if line is not None:
        level = max(verdict.level, _decay_level(band, total, band.head_before(resume)))
    if not 0 <= resume < energy.size:
        return _LaterFloor(level)
    # The later sound of the record holds its own share of each band:
    # no decay time is read within 10 dB of what the band holds from it,
    # less what its own decay, continued, holds there. That decay still
    # ends in its noise, and keeps clear of the C 5.3.3 adds where its
    # line meets it.
    later = float(energy[resume])
    continued = None if line is None else _continued_decay(band, line, resume)
    if continued is None:
        return _LaterFloor(max(level, _ratio_db(later, total)))
    power, constant = continued
    later = min(later, max(later - power / constant, band.noise / constant))
    return _LaterFloor(max(level, _ratio_db(later, total)), power, constant)


def _stopped_integration(
    band: _Band,
    verdict: Verdict,
    *,
    subtract: bool,
    integration_limit: float | None,
) -> Integration:
    """Backward integral of a band whose sound stops above its background.

    Read as a record that ends where its sound stops (ISO 3382-1:2009,
    4.2.2.3): the band is integrated to the stop with its noise power taken
    off, and the tail C of Equation (3) continues the line fitted, as 5.3.3
    fits one, to the smoothed windows that end at or before the stop, from
    the power of that line there. A band with no such line is integrated to
    the stop and nothing is added. Background added after the stop then
    changes nothing. Decay times keep 10 dB clear of the higher of C and the
    level of the decay the whole record lacks (:attr:`Verdict.lacking`),
    which is read on the broadband response and holds a band whose own line
    the window bends short of the stop, and of what the band holds from where it
    falls lowest before a sound of its own (:func:`_held_from`): a sound held up to
    the stop is no part of the decay. An integration limit the line reaches
    before the stop ends the integral there instead, with nothing added, as
    :func:`_truncate` ends one that comes before the noise: what the record
    lacks after the stop is then no part of the curve.

    :param band: The band.
    :param verdict: What the broadband response says of the record: when its
        sound stops and the level of the decay it lacks.
    :param subtract: Whether the noise power is taken off each recorded
        sample: where the last tenth of the band is its background. Where it
        is not, as where a window laid over the decay ends there, it is the
        band's own ringing, and taking it off every sample would take the
        band's own sound out of its early energies.
    :param integration_limit: Level under the line at the start of the direct
        sound at which the integration stops, in dB, or ``None``.
    :return: The integral, stopped where the sound does or at the limit.
    """
    span, fs = band.span, band.fs
    start = span.start
    stop = min(span.origin + round(verdict.time * fs), span.stop)
    line = band.line_through(band.head_before(stop - start))
    limited = False
    if integration_limit is not None and line is not None:
        limit = span.origin + round(integration_limit / line[0] * fs)
        if limit < stop:
            stop = max(limit, start + 2)
            limited = True
    used = band.noise if subtract else 0.0
    increments = band.q[start:stop].copy()
    increments[max(span.record_start - start, 0) :] -= used
    line_power = tail_energy = 0.0
    decay_constant = _NAN
    if line is not None:
        slope, intercept = line
        decay_constant = -slope * math.log(10.0) / 10.0
        line_power = 10.0 ** ((intercept + slope * (stop - start) / fs) / 10.0)
        tail_energy = 0.0 if limited else line_power / decay_constant
    energy = _backward_sum(increments, fs) + tail_energy
    level = -math.inf
    if not limited:
        level = max(_ratio_db(tail_energy, float(energy[0])), verdict.level)
    held = _held_from(band, line, energy, end=stop - start)
    return Integration(
        energy=energy,
        start=start,
        stop=stop,
        record_start=span.record_start,
        noise=band.noise,
        noise_used=used,
        tail_energy=tail_energy,
        line_power=line_power,
        decay_constant=decay_constant,
        dynamic_range=band.dynamic_range,
        truncation_level=max(level, held.level),
        sounds_again=held.time,
        sounds_again_level=held.level,
    )


def _whole_integration(
    squared: SquaredBand,
    *,
    end: int,
    cut: _Truncation | None,
    last_arrival: float,
) -> Integration:
    """Backward integral of a band whose record holds no noise to estimate.

    Every sample from the start of the integration to the last one counts,
    nothing is subtracted and nothing is added. The curve is the record's own down to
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

    :param squared: The squared band signal.
    :param end: Sample of it at which the last tenth of the record starts.
    :param cut: Where the decay line fitted to the band would truncate it,
        with no integration limit; ``None`` when no line was fitted.
    :param last_arrival: Energy the band holds of the last arrival alone.
    :return: The integral, with no noise and an infinite dynamic range.
    """
    q, start = squared.q, squared.span.start
    energy = _backward_sum(q[start:], squared.fs)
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
        record_start=squared.span.record_start,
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
    :ivar supported: Whether the band still follows its line where the
        record ends, so that the tail continues a decay; true where the line
        meets the noise inside the record.
    :ivar first_crossing: Where the line the band came with meets the noise, when
        the band is cut with a line drawn again
        (:func:`_representative_line`); ``None`` otherwise.
    """

    stop: int
    seen: bool
    limited: bool
    line_power: float = 0.0
    tail_energy: float = 0.0
    decay_constant: float = _NAN
    supported: bool = True
    first_crossing: int | None = None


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
    head: int | None = None,
) -> _Truncation:
    """Truncation point and tail of a band whose decay line was fitted (5.3.3).

    The integration stops where the line crosses the noise, when it does so
    before the last tenth of the record the noise was measured on, and the
    tail decays at the rate of the last 10 dB above the noise; otherwise it
    runs to ``stop`` and the tail continues the line. Where that line does
    not represent the band as it meets the noise, on a decay of two slopes,
    the line drawn again through the slower part gives both the point and the
    rate (:func:`_representative_line`). An integration limit
    that comes first stops it there instead, and nothing is added.

    C continues "an exponential decay of energy with the same rate" (5.3.3),
    so where the record ends before the line meets the noise it continues
    the line only where the band still follows it there. A band whose last
    smoothed window lies 10 dB or more under its line has stopped sounding
    inside the record, and the truncation says it is not supported. With 16
    degrees of freedom, the fewest a band smoothed over 8/B has, a smoothed
    noise falls under a tenth of its mean with a probability of 2.1e-6 per
    window: a decay that follows its line is not taken for one that stopped.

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
        integration stops, in dB, or ``None``. Where the band is cut with a
        line drawn again (:func:`_representative_line`), the level is that
        of ``line`` at ``origin`` and the integration stops where the later
        of the two lines reaches it: the band stands on the line drawn again
        from where the two cross, so a limit under the noise is not reached,
        as on a decay of one slope.
    :param origin: Sample the integration limit is counted from.
    :param head: Smoothed windows the line is drawn again from, those that
        end before a later sound of the record; ``None`` for all of them.
    :return: The truncation.
    """
    slope, intercept = line
    crossing_time = (_level_db(noise) - intercept) / slope
    crossing = start + round(crossing_time * fs)
    seen = crossing < stop - tail
    rate = slope
    drawn = line
    first_crossing = None
    if seen:
        drawn = _representative_line(
            line,
            smoothed if head is None else smoothed[:head],
            window,
            fs,
            noise,
            usable=stop - start,
            tail=tail,
        )
        if drawn is line:
            rate = _late_slope(line, smoothed, window, fs, noise)
        else:
            first_crossing = crossing
            rate = drawn[0]
            crossing = start + round((_level_db(noise) - drawn[1]) / rate * fs)
        stop = min(max(crossing, start + 2), stop)
    decay_constant = -rate * math.log(10.0) / 10.0
    limited = False
    if integration_limit is not None:
        limit = origin + round(integration_limit / slope * fs)
        if drawn is not line:
            level = intercept + slope * (origin - start) / fs + integration_limit
            limit = max(limit, start + round((level - drawn[1]) / drawn[0] * fs))
        if limit < stop:
            stop = max(limit, start + 2)
            limited = True
    line_power = 10.0 ** ((drawn[1] + drawn[0] * (stop - start) / fs) / 10.0)
    supported = (
        seen or limited or _follows_line(line, smoothed, window, fs, stop - start)
    )
    return _Truncation(
        stop,
        seen=seen,
        limited=limited,
        line_power=line_power,
        tail_energy=0.0 if limited else line_power / decay_constant,
        decay_constant=decay_constant,
        supported=supported,
        first_crossing=first_crossing,
    )


def _follows_line(
    line: tuple[float, float],
    smoothed: NDArray[np.float64],
    window: int,
    fs: float,
    end: int,
) -> bool:
    """Whether a band still follows its decay line where its record ends.

    True unless its last smoothed window lies 10 dB or more under the line
    there (:func:`_truncate`).

    :param line: Slope and intercept of the decay line.
    :param smoothed: The squared band signal smoothed by a moving boxcar.
    :param window: Length of the boxcar, in samples.
    :param fs: Sample rate in Hz.
    :param end: Samples from the start of the integration to the end of the
        usable record.
    """
    slope, intercept = line
    last = end - window
    if not 0 <= last < smoothed.size:
        return True
    under_line = intercept + slope * (last + 0.5 * window) / fs - TRUST_MARGIN_DB
    return _level_db(float(smoothed[last])) > under_line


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


def _centre_time(
    centre: NDArray[np.float64] | None,
    fs: float,
    onset: Onset,
    stop: int,
    *,
    noise: float = 0.0,
    tail_energy: float = 0.0,
    tail_moment: float = 0.0,
) -> float:
    """Centre of gravity of the squared response of a band (Equation (A.13)).

    :param centre: The increments of :func:`centre_increments`, one per
        sample of the record, or ``None`` where no centre time is asked for.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts, the origin of the time.
    :param stop: One past the last sample integrated.
    :param noise: Noise power taken off each sample, in the squared unit of
        the response.
    :param tail_energy: Energy added past ``stop``, in that unit times
        seconds.
    :param tail_moment: First moment of that energy about the onset, in that
        unit times seconds squared.
    :return: The time in seconds; NaN with no increments and where the band
        holds no energy over its noise.
    """
    if centre is None:
        return _NAN
    kept = centre[onset.start : stop] - noise
    energy = float(np.sum(kept)) / fs + tail_energy
    if holds_no_energy(energy):
        return _NAN
    times = (np.arange(onset.start, stop) - onset.index) / fs
    return (sum_of_products(times, kept) / fs + tail_moment) / energy


def early_curve(
    increments: NDArray[np.float64],
    fs: float,
    onset: Onset,
    integration: Integration,
    *,
    centre: NDArray[np.float64] | None,
    tail: bool = True,
) -> EarlyCurve:
    """Decay curve of a band windowed before filtering, with its tail (A.3.5).

    The truncation is the one of the band's backward integral
    (:func:`integrate`): where the record reaches the noise the curve stops
    at the same time, the same noise power is subtracted from each increment
    and the same tail is added. Where the record ends first the curve runs
    to its last sample, which holds no filter transient to guard, and the
    tail continues the decay line from there; so it does in a band of a
    record whose sound stops where the band's last tenth is its own sound and
    not its background (:func:`analyse_band`), which the band holds after the
    stop. Where no line was fitted the curve is the whole energy of the
    record in the band and nothing is added.

    Where no line was fitted, nothing told a decay from what the record ends
    on (4.2.2.3), and the last tenth is where the library measures the
    noise of 5.3.3: the
    curve's ``floor`` is then the level of what the band holds from the
    start of that tenth on, which an early decay time keeps 10 dB clear of.
    A steady sound holds exactly a tenth of its energy there, -10 dB, so its
    early decay time is NaN in closed form.

    :param increments: The increments of the early curve
        (:func:`early_increments`), one per sample of the record up to where
        the band is read to (:attr:`BandDecay.ends`).
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param integration: The backward integral of the same band.
    :param centre: The increments of the centre time
        (:func:`centre_increments`), integrated between the same two samples,
        with the same noise taken off and the same tail added; ``None`` where
        no centre time is read, which leaves it NaN.
    :param tail: Whether the tail C is added. Without it the curve ends at
        the same sample, nothing added past it (:data:`_TAIL_READ_BELOW_DB`).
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
    if tail and tail_power > 0.0 and integration.tail_energy > 0.0:
        tail_energy = tail_power / alpha
        tail_moment = tail_power * (
            (stop - onset.index) / (fs * alpha) + 1.0 / alpha**2
        )
    kept = increments[onset.start : stop] - integration.noise_used
    energy = _backward_sum(kept, fs) + tail_energy
    if not energy.size:
        energy = np.array([tail_energy])
    total = float(energy[0])
    truncation_level = (
        10.0 * math.log10(tail_energy / total)
        if tail_energy > 0.0 and total > 0.0
        else -math.inf
    )
    floor = -math.inf
    if not integration.whole and np.isposinf(integration.truncation_level):
        floor = _last_tenth_level(energy, n - onset.start)
    elif integration.lacking > 0.0:
        # The band no longer follows its line where the record ends and no
        # tail was added: the decay it lacks there, carried to the end of
        # the curve and taken on its energy, is a level the early decay time
        # keeps clear of, as the decay times of the backward integral do.
        lacking = integration.lacking * math.exp(-alpha * (n - crossing) / fs)
        floor = _ratio_db(lacking, total + lacking)
    return EarlyCurve(
        energy=energy,
        start=onset.start,
        stop=stop,
        onset=onset.index,
        noise_used=integration.noise_used,
        centre_time=_centre_time(
            centre,
            fs,
            onset,
            stop,
            noise=integration.noise_used,
            tail_energy=tail_energy,
            tail_moment=tail_moment,
        ),
        truncation_level=truncation_level,
        floor=floor,
    )


def samples_of_a_tenth(held: int) -> int:
    """How many samples the last tenth of a stretch has, to the nearest, one or more.

    The library measures the noise of 5.3.3 on it
    (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`).

    :param held: The samples of the stretch: a record, or what a band is read over.
    """
    return max(round(NOISE_TAIL_FRACTION * held), 1)


def _last_tenth_energy(energy: NDArray[np.float64], held: int) -> float:
    """Energy a curve holds from the start of the last tenth of its record on.

    :param energy: The curve, from its first sample to the end of the record.
    :param held: Samples of the record the curve spans.
    """
    end = held - samples_of_a_tenth(held)
    return float(energy[min(max(end, 0), energy.size - 1)])


def _last_tenth_level(energy: NDArray[np.float64], held: int) -> float:
    """Level, under the whole energy, of what a curve holds in its last tenth.

    :param energy: The curve, from its first sample to the end of the record.
    :param held: Samples of the record the curve spans.
    :return: The level in dB of that energy (:func:`_last_tenth_energy`).
    """
    return _ratio_db(_last_tenth_energy(energy, held), float(energy[0]))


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


def holds_steady_sound(
    times: NDArray[np.float64],
    levels: NDArray[np.float64],
    truncation_level: float,
    ranges: tuple[tuple[float, float], ...],
) -> bool:
    """Whether the decay curve of a band is that of a steady sound that stops.

    Asked over each range a decay time could be read from, whose lower level
    keeps 10 dB clear of the truncation level: the part of the curve from
    the first sample at or under its upper level to the first at or under
    its lower one, against the closed form of a steady sound that starts
    with the direct sound, at time zero (:func:`_steady_gain`). The curve of
    a band filtered in reverse starts :data:`INTEGRATION_LEAD_BANDWIDTHS`
    reciprocal bandwidths before that, where only the ringing of the filter
    sounds: a steady sound set to start there held its level over that lead
    whatever followed, and a decay no longer than the lead, T = 30 ms in
    the 1.25 kHz one-third octave, read as one. A band can hold a steady
    sound that the broadband response does not show, as a tone in a band of
    a noisy record does.

    :param times: Times of the curve from the direct sound, in seconds.
    :param levels: Levels of the curve, in dB, 0 dB at its first sample.
    :param truncation_level: The level its decay times keep 10 dB clear of.
    :param ranges: ``(upper, lower)`` levels of each range, in dB: those of
        T20 and T30, which start past the direct sound, and of any other
        decay time read from the backward integral.
    :return: Whether a steady sound fits one of them better than a line.
    """
    for upper, lower in ranges:
        if lower < truncation_level + TRUST_MARGIN_DB:
            continue
        below_upper = np.flatnonzero(levels <= upper)
        below_lower = np.flatnonzero(levels <= lower)
        if not (below_upper.size and below_lower.size):
            continue
        first, last = int(below_upper[0]), int(below_lower[0])
        if last - first + 1 < _STEADY_MIN_POINTS:
            continue
        span_times, span_levels = times[first : last + 1], levels[first : last + 1]
        slope, intercept, _ = _line(span_times, span_levels)
        if math.isnan(slope):
            continue
        origin = max(float(times[0]), 0.0)
        if _steady_gain(span_times, span_levels, slope, intercept, origin) > 0.0:
            return True
    return False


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
    extrapolation, not the measurement. The 10 dB are
    :data:`~phonometry.room._shared.TRUST_MARGIN_DB`, the 35 dB and 45 dB
    over the background that ISO 3382-1:2009, 5.3.2 asks of a T20 and of a
    T30.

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
    lower: float = _EDT_LOWER_DB,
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
class LaterSound:
    """The later sound a band is shown to hold, which was left out of it.

    :ivar witness: What shows it (:meth:`_TwoReadings.witness`): ``"ends"``
        where the level the band ends at stands over all it holds after its
        decay on the record cut at that sound, ``"holds"`` where it shows no
        decay line over the whole record, meets its background on the cut
        one, and holds more than that background after the cut. ``"rises"``
        where the band rises to the level it ends at from a stretch it holds
        lower, in a record that ends over its background
        (:func:`_before_it_rises`).
    :ivar met: Whether the decay of the band meets its background on the cut
        record, the t1 of 5.3.3. A band that ends in the later sound can lack
        it: its energies then hold the noise of that record, or rest on a
        tail continued from its end.
    :ivar cut: The sample of the record its first later sound starts at, or the
        end or the middle of that lower stretch, where the band is read to end.
    :ivar time: Seconds from the direct sound to that sample.
    :ivar level: Level of what the band holds from there on, less its noise
        and its own decay, continued, under the energy it is read with, in dB;
        its decay times keep 10 dB clear of it.
    :ivar verdict: What the broadband response says of the record cut there.
    """

    witness: LaterWitness
    met: bool
    cut: int
    time: float
    level: float
    verdict: Verdict

    @property
    def cut_for_it_alone(self) -> bool:
        """Whether the record was cut for this band and no other is read on that part.

        Before it rises, and not where the record sounds again, which cuts it for all
        the bands that hold that sound.
        """
        return self.witness == "rises"


class PastItsBackground(NamedTuple):
    """What a band holds after a background it met inside its record.

    Of a record that ends over its background and that digital silence follows,
    in a band read up to that background (``"under"`` of
    :attr:`Integration.silenced`).

    :ivar time: Seconds from the direct sound at which its decay line met it.
    :ivar rise: How far the level the band ends at stands over it, in dB.
    :ivar moves: Whether the band read from every sample would move C80 or the
        centre time by more than their just noticeable differences
        (ISO 3382-1:2009, Table A.1), or give one that is given none.
    """

    time: float
    rise: float
    moves: bool


class BeforeSilence(NamedTuple):
    """What a record that digital silence follows does not tell of a band.

    Of one that ends over the background it holds before its direct sound
    (:attr:`GivenRecord.ends_over_its_background`), read with no integration limit whatever
    limit the caller asked for: what the band ends at does not depend on it.

    :ivar rises: For a band that rises to the level it ends at and that
        :func:`_before_it_rises` would cut there but for the silence, the seconds
        from the direct sound to that cut: its samples hold the sound it ends in.
        ``None`` for any other.
    :ivar level: The level its decay line met (:attr:`Integration.silenced`);
        with ``"end"`` its samples hold it.
    :ivar past: What it holds after a background it met inside the record, and is
        read without; ``None`` for a band that met none.
    """

    rises: float | None
    level: SilencedLevel
    past: PastItsBackground | None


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
        does not end in its background, nor met one in a record that ends over
        it (:attr:`Integration.met_a_background`), so that its energies are those
        of the samples it holds, nothing taken out and nothing added.
    :ivar ends: One past the last sample of the record the band is read to,
        where the record ends under the background its decay met
        (:attr:`Verdict.faded`), where the background the band rests on after
        its decay falls, in it (:func:`_background_falls`) or in the other bands
        (:class:`_BandsTogether`), or where the band is read as the record cut
        at its first later sound, or before it rises to the level it ends at
        (``later``): what both curves hold ends there at the latest. ``None``
        where the record is read whole.
    :ivar buried: Whether the band shows no decay line and the record shows
        that it lies in its noise from where it meets it
        (:func:`_lies_in_its_noise`): its energies are then those of its
        samples up to there, less the power of that noise, nothing added
        (:func:`_buried_curve`). A buried band is not ``recorded``, and its
        early decay time is read from ``early`` as that of any band with no
        line.
    :ivar later: The later sound of the record left out of the band, which is
        read as the record cut before it reads it (:func:`analyse_band`);
        ``None`` for a band not shown to hold one.
    :ivar less_noise: The energies of an untailed band whose line had not met
        the noise where it is read to end, with the power of its last tenth
        taken off every sample; told by the advisory, read by no measure.
        ``None`` for every other band.
    :ivar silence: What the record does not tell of the end of the band, where it
        ends over its background and digital silence follows it; ``None`` for any
        other record, and for a band read as the record cut before a sound it
        holds (``later``).
    :ivar kind: What its integral was read as (:attr:`Verdict.kind`): what the
        broadband response says of the record, but one decay for a band integrated
        whole and for one of a record that stops whose decay meets a background of
        its own (:func:`_ends_where_its_background_falls`).
    """

    bandwidth: float
    integration: Integration
    early: EarlyCurve | None
    energies: EarlyCurve | None = None
    recorded: bool = False
    ends: int | None = None
    buried: bool = False
    later: LaterSound | None = None
    less_noise: EarlyCurve | None = None
    silence: BeforeSilence | None = None
    kind: VerdictKind = "decay"

    def times(self, fs: float, onset: Onset) -> NDArray[np.float64]:
        """Times of the backward integral from the direct sound, in seconds."""
        origin = self.integration.record_start + onset.index
        first = self.integration.start - origin
        times = np.arange(first, first + self.integration.energy.size, dtype=np.float64)
        times /= fs
        return times

    def before_silence(
        self,
        unlimited: BandDecay,
        rises: float | None,
        past: PastItsBackground | None,
    ) -> Self:
        """This analysis with what digital silence after its record leaves untold.

        A band stopped at an integration limit holds no energies of its samples,
        and its early decay time keeps clear of the last tenth of the band all the
        same.

        :param unlimited: The analysis with no integration limit, this one where
            the caller asked for none.
        :param rises: :attr:`BeforeSilence.rises`.
        :param past: :attr:`BeforeSilence.past`.
        """
        early, samples = self.early, unlimited.energies
        if early is not None and samples is not None and unlimited.recorded:
            early = replace(early, floor=max(early.floor, samples.last_tenth_level))
        level = unlimited.integration.silenced
        return replace(self, early=early, silence=BeforeSilence(rises, level, past))

    def without_early_curves(self) -> Self:
        """This analysis as read for a caller that asked for no early curve."""
        return replace(self, early=None, energies=None, less_noise=None)

    def clear_of(self, left: float, later: LaterSound) -> Self:
        """This analysis, of a record cut at a later sound, as the band is read.

        Both curves are kept clear of the energy the band holds after the cut
        as well, each under its own whole energy.

        :param left: That energy.
        :param later: The later sound left out.
        """
        integration, early = self.integration, self.early
        if early is not None:
            held = _ratio_db(left, float(early.energy[0]))
            early = replace(early, floor=max(early.floor, held))
        return replace(
            self,
            integration=replace(
                integration,
                truncation_level=max(integration.truncation_level, later.level),
            ),
            early=early,
            ends=later.cut if self.ends is None else self.ends,
            later=later,
        )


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
    :ivar ends: One past the last sample of the record the band is read to,
        where the record ends under the background its decay met
        (:attr:`Verdict.faded`), or where the background the band rests on
        after its decay falls, in it (:func:`_background_falls`) or in the other
        bands (:class:`_BandsTogether`): the level it ends at is then that
        background, whatever follows the record. ``None`` where it is read
        whole.
    """

    bandwidth: float
    lead: int
    guard: int
    start: int
    smooth: int
    kernel: NDArray[np.float64] | None
    ends: int | None = None


def _band_energy(
    x: NDArray[np.float64],
    fs: float,
    onset: Onset,
    bank: BandBank | None,
    index: int,
    *,
    time_reversed: bool,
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
        kernel=None,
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
        centre_time=curve.centre_time,
        truncation_level=max(curve.truncation_level, floor),
    )


def _meets_its_background(
    record: _BandRecord, integration: Integration, *, noise: float | None = None
) -> bool:
    """Whether the noise a band was truncated at is the background's.

    Asked of a record that digital silence follows, whose last tenth can as
    well be the end of a window laid over its decay. A background runs
    through the whole record, so where the record holds some before its
    direct sound the two are compared: the record must end in it
    (:attr:`GivenRecord.ends_in_its_background`), and so must the band, the noise read
    at its end no more than :data:`_BACKGROUND_OVER_TAIL_DB` above the mean
    power the band holds of the samples before the sound, read through a
    Hann taper so that their square ends add no energy from outside the
    band. The band is asked
    apart because the rumble of a background can stand over a decay in the
    broadband response and nowhere near it in the 2 kHz octave. A record
    that holds no background before its sound has nothing to compare with,
    and its noise is believed only when the tail cut off there lies under
    :data:`_BELIEVED_TAIL_DB`.

    :param record: The record and the band.
    :param integration: The backward integral of the band, truncated at the
        noise in question.
    :param noise: That noise, where the integral had none taken off it;
        ``None`` for the one it had (:attr:`Integration.noise_used`).
    :return: Whether that noise is the background of the band.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    bank, background = record.bank, _background_before(record)
    if background is None:
        return bool(settled(integration.truncation_level) <= _BELIEVED_TAIL_DB)
    if not record.given.ends_in_its_background:
        return False
    if bank is None:
        return True
    margin = 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
    met = integration.noise_used if noise is None else noise
    return bool(met <= margin * background)


def _background_before(record: _BandRecord) -> float | None:
    """Mean power the band holds of the samples before the direct sound.

    ``None`` where the record holds no background before its sound to read
    (:func:`_background_stretch`).

    :param record: The record and the band; the broadband response with
        no bank.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    stretch = _background_stretch(record)
    return None if stretch is None else stretch[0]


def _background_stretch(record: _BandRecord) -> tuple[float, float] | None:
    r"""What the band holds before the direct sound: its mean power, over how long.

    Read through a Hann taper, so that the square ends of the stretch add
    no energy from outside the band; the zeros put before a record hold no
    background and are left out.

    :param record: The record and the band; the broadband response with
        no bank.
    :return: The mean power, and the seconds of an untapered stretch whose
        mean power scatters as much as that of the tapered one,
        :math:`(\sum w^2)^2 / \sum w^4` samples for the taper w; ``None``
        where the record holds no background before its sound to read.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    x, fs, onset, bank = record.x, record.fs, record.onset, record.bank
    stop = max(onset.index - round(ONSET_GUARD_S * fs), 0)
    if not record.given.holds_background_before:
        return None
    # Zeros put before the record hold no background and would dilute it.
    before = record.centred[int(np.argmax(exactly_nonzero(x))) : stop]
    # A stretch cut square puts in the band the rumble from outside it: a
    # Hann taper keeps the band to what the background holds there.
    taper = np.hanning(before.size)
    if bank is None:
        energy = float(np.sum((before * taper) ** 2))
    else:
        energy = float(window_energy(before * taper, fs, bank, record.index)) * fs
    weight = float(np.sum(taper * taper))
    return energy / weight, weight * weight / float(np.sum(taper**4)) / fs


def _level_line(
    power: NDArray[np.float64], start: int, end: int, *, half: bool = False
) -> tuple[float, float] | None:
    """How far a stretch of a squared signal falls, and how well that is known, in dB.

    The stretch in :data:`_LEVEL_CELLS` equal cells, the level of the mean of
    each, and a least-squares line through those levels over the cell index: the
    fall of that line from the first cell to the last, negative for a rise, and
    its standard error.

    :param power: A squared band signal, or the increments of its early curve.
    :param start: First sample of the stretch.
    :param end: One past its last sample.
    :param half: Whether to read the second half of the stretch alone.
    :return: The fall and its standard error; ``None`` where a cell holds no
        power.
    """
    first, parts = (_LEVEL_CELLS, 2 * _LEVEL_CELLS) if half else (0, _LEVEL_CELLS)
    edges = start + (end - start) * np.arange(first, parts + 1) // parts
    means = np.add.reduceat(power[:end], edges[:-1]) / np.diff(edges)
    if not np.all(means > 0.0):
        return None
    levels = 10.0 * np.log10(means)
    cells = np.arange(float(_LEVEL_CELLS))
    centred = cells - float(np.mean(cells))
    spread = sum_of_products(centred, centred)
    slope = sum_of_products(centred, levels) / spread
    residual = levels - float(np.mean(levels)) - slope * centred
    error = math.sqrt(sum_of_products(residual, residual) / (_LEVEL_CELLS - 2) / spread)
    return -slope * (_LEVEL_CELLS - 1), error * (_LEVEL_CELLS - 1)


def _shown_level(increments: NDArray[np.float64], start: int, end: int) -> float:
    """How far the second half of a stretch can be from keeping its level, in dB.

    The fall of the second half of the increments from ``start`` to ``end``
    (:func:`_level_line`), up or down, plus :data:`_LEVEL_STANDARD_ERRORS` times
    its standard error.

    :param increments: The increments of the early curve of the band, or its
        squared signal.
    :param start: First sample of the stretch.
    :param end: One past its last sample.
    :return: The fall and its margin; ``inf`` where a cell holds no power.
    """
    line = _level_line(increments, start, end, half=True)
    if line is None:
        return math.inf
    fall, error = line
    return abs(fall) + _LEVEL_STANDARD_ERRORS * error


def _just_noticeable(symbol: Literal["C80", "Ts"]) -> float:
    """The just noticeable difference of a quantity (ISO 3382-1:2009, Table A.1).

    :param symbol: Its symbol.
    :return: The difference, in the unit of the quantity.
    """
    # The table lives with the auditorium measures, which import this module.
    from .auditorium import TABLE_A1

    return cast("float", TABLE_A1[symbol].just_noticeable_difference)


def _lies_in_its_noise(
    record: _BandRecord,
    integration: Integration,
    increments: NDArray[np.float64],
) -> int | None:
    """Where a band with no decay line lies in its noise, where the record shows it.

    A band whose smoothed square stands too little over its noise to fit a
    decay line holds that noise in every sample of its integrals, and taking
    it off every one of them, as a band that meets its noise has it taken
    off up to t1, is right only where the noise is what the band ends at. A
    record cut in its decay, or one that ends near its noise, ends at a level
    that is still the band's own decay, and taking that off loses the C80 the
    record reads right. So the band is read as lying in its noise only where
    the record itself shows it, by four premises, the second and the third
    held to the just noticeable difference of C80 (ISO 3382-1:2009,
    Table A.1, 1 dB):

    - it meets its noise (:attr:`Integration.meeting`) within the first
      :data:`_BURIED_MEETING_SHARE` of the samples from the start of its
      integrals to the end of what is used of it;
    - what it holds after that meeting, less the noise, would change the
      energy it holds before it by less than that decibel, up or down;
    - its second half keeps its level within that decibel
      (:func:`_shown_level`), falling or rising;
    - its maximum stands :data:`_TAIL_READ_BELOW_DB` or more over the level
      it ends at, as a decay line asks.

    Where the record holds background before its direct sound, the band must
    also end in it (:func:`_meets_its_background`); with nothing before the
    sound, the four premises are all the record can show. The premises need
    roughly B T over 1500 to pass, the wide or high bands of long records.

    :param record: The record and the band.
    :param integration: The backward integral of the band, with no line.
    :param increments: The increments of the early curve of the band, up to
        where it is read to end.
    :return: The sample of the record at which it meets its noise; ``None``
        where it is not shown to lie in it.
    """
    noise = integration.noise
    start = record.onset.start
    end = min(integration.stop - integration.record_start, increments.size)
    if (
        integration.meeting is None
        or noise <= 0.0
        or end - start < _MIN_BAND_SAMPLES * _LEVEL_CELLS
        or settled(integration.dynamic_range) < _TAIL_READ_BELOW_DB
    ):
        return None
    meeting = min(max(integration.meeting - integration.record_start, start + 1), end)
    if meeting - start > _BURIED_MEETING_SHARE * (end - start):
        return None
    jnd = _just_noticeable("C80")
    held = increments[start:end] - noise
    kept = float(np.sum(held[: meeting - start]))
    left = float(np.sum(held[meeting - start :]))
    if settled_net_share(held[: meeting - start]) <= 0.0 or kept + left <= 0.0:
        return None
    if settled(abs(_ratio_db(kept + left, kept))) > jnd:
        return None
    if _shown_level(increments, start, end) >= jnd:
        return None
    if _background_before(record) is not None and not _meets_its_background(
        record, integration, noise=noise
    ):
        return None
    return meeting


def _over_its_background(record: _BandRecord, integration: Integration) -> bool:
    """Whether the noise a band was truncated at stands over its background.

    Asked of a band whose 5.3.3 line reached the noise read on its last tenth,
    before a stop short of its record (:func:`recorded_stops`) or in a record
    that ends over its background (:func:`_own_level`). That end is not set by
    the background, and the last tenth before it can be
    the band's own decay, which a line drawn steeper than it crosses before
    the end: the noise read there then stands more than
    :data:`_BACKGROUND_OVER_TAIL_DB` above the mean power the band holds of
    the samples before its direct sound (:func:`_background_before`). A
    record that holds no background before its sound has nothing to compare
    with, and its noise is believed where the tail cut off there lies under
    :data:`_BELIEVED_TAIL_DB`, as in :func:`_meets_its_background`.

    :param record: The record and the band, cut at the stop where it has one.
    :param integration: The backward integral of the band, truncated at the
        noise in question.
    :return: Whether it does.
    """
    background = _background_before(record)
    if background is None:
        return bool(settled(integration.truncation_level) > _BELIEVED_TAIL_DB)
    margin = 10.0 ** (_BACKGROUND_OVER_TAIL_DB / 10.0)
    return bool(integration.noise > margin * background)


def _can_be_its_own(
    record: _BandRecord, integration: Integration, reading: Verdict
) -> bool:
    """Whether the level the line of a band met can be its own decay.

    ISO 3382-1:2009, 5.3.3 takes t1 where the decay meets a horizontal line
    through the background noise. A record that ends over the background it holds
    before its direct sound (:attr:`GivenRecord.ends_over_its_background`) does not show that
    level (4.2.2.3), and where the band ends more than
    :data:`_BACKGROUND_OVER_TAIL_DB` over what it holds before the direct sound
    (:func:`_over_its_background`) the level its line met can be its own decay,
    which a line drawn through its first decibels crosses before the end.

    :param record: The record and the band.
    :param integration: The backward integral of the band, truncated where its
        line met the level in question.
    :param reading: What the broadband response says of the record.
    :return: Whether it can; what shows that it is one is :func:`_own_level`.
    """
    return (
        reading.kind in {"decay", "arrivals"}
        and integration.seen
        and record.given.ends_over_its_background
        and _over_its_background(record, integration)
    )


def _own_level(
    record: _BandRecord,
    integration: Integration,
    reading: Verdict,
    q: NDArray[np.float64],
    stop: int,
) -> OwnLevel:
    """What shows that the level the line of a band met is the band's own decay.

    Asked where it can be (:func:`_can_be_its_own`). It is read as that where one
    of three things shows it:

    - ``"arrivals"``: the record holds separate arrivals, and no decay that could
      have met anything;
    - ``"falls"``: the band is shown to fall :data:`_OWN_DECAY_FALL_DB` or more
      after t1, that far less :data:`_LEVEL_STANDARD_ERRORS` standard errors;
    - ``"record"``: its best estimate falls so far, and the broadband response,
      which has more degrees of freedom, still decays where the record ends
      (:attr:`Verdict.still_decays`). Not asked of the broadband response itself,
      as the other two are.

    The last two are not asked of a band whose second half after t1 is shown to
    keep its level within :data:`_OWN_DECAY_FALL_DB` (:func:`_shown_level`): it
    has met a steady level, a background louder than the one before the direct
    sound. The squared signal of the band is asked, and not the increments of its
    early curve: those are signed, and a cell of them can hold no power.

    :param record: The record and the band.
    :param integration: The backward integral of the band, truncated where its
        line met the level in question.
    :param reading: What the broadband response says of the record.
    :param q: The squared band signal.
    :param stop: One past the last sample of it that is used.
    :return: The witness; empty where the level is taken for noise.
    """
    if reading.kind == "arrivals":
        return "arrivals"
    met = integration.stop
    if stop - met < _MIN_BAND_SAMPLES * _LEVEL_CELLS or _keeps_its_level(
        q, integration, stop
    ):
        return ""
    fall = _level_line(q, met, stop)
    if fall is None or fall[0] < _OWN_DECAY_FALL_DB:
        return ""
    if fall[0] - _LEVEL_STANDARD_ERRORS * fall[1] >= _OWN_DECAY_FALL_DB:
        return "falls"
    return "record" if reading.still_decays and record.bank is not None else ""


def _level_before_silence(
    record: _BandRecord,
    integration: Integration,
    squared: SquaredBand,
) -> SilencedLevel:
    """Which level the line of a band met before the digital silence after its record.

    Silence after a record says that it was recorded whole, and a window laid
    over a decay is such a record: it holds a background before its direct sound
    and ends over it (:attr:`GivenRecord.ends_over_its_background`), and what a band of it
    ends at is what the window kept, to be read as recorded. Two things are told
    of a band whose decay line met a level there:

    - ``"under"``: that level lies :data:`TRUST_MARGIN_DB` or more under the one
      the band ends at. The band met a background inside the record
      (:func:`_background_after_decay`) and ends in something else, not where a
      window cut its decay: ISO 3382-1:2009, 5.3.3 reads it up to its t1.
    - ``"before"``: it lies no more than :data:`_BACKGROUND_OVER_TAIL_DB` over what
      the band holds before the direct sound (:func:`_over_its_background`), and
      the band is shown to keep it, within :data:`_OWN_DECAY_FALL_DB`, over the
      second half of what it holds after t1 (:func:`_shown_level`). That is the
      background that was there before the direct sound too, whatever another band
      ends the record in, and no decay cut by a window, which falls.
    - ``"end"``: it is the level the band ends at, nothing shows it to be either
      of the two above, and nothing shows it to be the band's own decay
      (:func:`_own_level`). The same record with no silence after it has it taken
      off as noise. A window has not, and holds a background where it was one.

    :param record: The record and the band.
    :param integration: The backward integral of the band.
    :param squared: The squared band signal.
    :return: Which; empty for a band whose line met none, for one shown to decay
        after it, and for a record that does not end over its background.
    """
    if not (
        integration.seen
        and math.isfinite(integration.decay_constant)
        and record.given.ends_over_its_background
    ):
        return ""
    q, span, reading = squared.q, squared.span, squared.verdict
    if _met_under_its_end(
        q, integration, max(span.start, span.record_start), span.stop
    ):
        return "under"
    if not _over_its_background(record, integration) and _keeps_its_level(
        q, integration, span.stop
    ):
        return "before"
    if reading.kind in {"decay", "arrivals"} and not _own_level(
        record, integration, reading, q, span.stop
    ):
        return "end"
    return ""


def _met_under_its_end(
    q: NDArray[np.float64], integration: Integration, first: int, last: int
) -> bool:
    """Whether the level a decay line met lies far under the one its band ends at.

    By :data:`TRUST_MARGIN_DB` or more: the band met a background inside its record
    (:func:`_background_after_decay`) and ends in something else.

    :param q: The squared band signal.
    :param integration: The backward integral of the band, truncated at that level.
    :param first: The first sample of the signal the band is read from.
    :param last: One past the last sample of it that is used.
    """
    tenth = samples_of_a_tenth(last - first)
    end = _mean_power(q, last - tenth, last)
    under_db = settled(_ratio_db(integration.noise, end))
    return bool(not holds_no_energy(end) and under_db <= -TRUST_MARGIN_DB)


def _lowest_stretch(
    q: NDArray[np.float64], first: int, last: int, tenth: int
) -> tuple[float, int]:
    """The lowest of the stretches of a band signal of one length.

    :param q: The squared band signal.
    :param first: The first sample of the signal the band is read from.
    :param last: One past the last sample of it that is used.
    :param tenth: Samples of a stretch, no more than those between the two.
    :return: Its mean power, and one past its last sample.
    """
    # Summed from the end, as the smoothed band is (_smoothed).
    left = np.concatenate((np.cumsum(q[first:last][::-1])[::-1], [0.0]))
    means = (left[:-tenth] - left[tenth:]) / tenth
    lowest = int(np.argmin(means))
    return float(means[lowest]), first + lowest + tenth


def _keeps_its_level(
    q: NDArray[np.float64], integration: Integration, stop: int
) -> bool:
    """Whether a band is shown to keep the level its decay line met.

    Over the second half of what it holds from t1 on, within
    :data:`_OWN_DECAY_FALL_DB`: the fall from t1, where the decay and the noise are
    equal, to that noise. Not told of a stretch too short to hold samples in each
    cell of its half.

    :param q: The squared band signal.
    :param integration: The backward integral of the band, truncated at that level.
    :param stop: One past the last sample of the signal that is used.
    """
    met = integration.stop
    return (stop - met) // (_MIN_BAND_SAMPLES * _LEVEL_CELLS) > 1 and _shown_level(
        q, met, stop
    ) < _OWN_DECAY_FALL_DB


def _still_decays(record: GivenRecord, verdict: Verdict, offset: float) -> bool:
    """Whether the broadband response of a record decays to its last sample.

    Asked of a record of one decay that ends over the background it holds before
    its direct sound. Read as a band is (:func:`_integrated_band`), its broadband
    response has no level taken off, and either follows a decay line to its last
    sample or, where it offers none, is shown to fall
    :data:`_OWN_DECAY_FALL_DB` or more over the second half of what the record
    holds after its direct sound. The record was then cut while the response
    decays, whatever a band with fewer degrees of freedom can show. Its line can
    have met a level on the way, itself shown to be its own decay
    (:func:`_own_level`), and it is then read past it as a band is.

    :param record: The record.
    :param verdict: What the broadband response says of it.
    :param offset: The offset of its background, taken off (:func:`record_verdict`).
    """
    if (
        verdict.kind != "decay"
        or record.ends_in_arrivals
        or not record.ends_over_its_background
    ):
        return False
    broadband = _BandRecord(record, record.centred(offset), None, 0)
    _, integration, _ = _integrated_band(
        broadband,
        verdict,
        time_reversed=False,
        early=False,
        arrivals=False,
        integration_limit=None,
    )
    if integration.seen or integration.whole:
        return False
    if integration.decay_constant > 0.0:
        return True
    size = record.x.size
    half = (record.onset.index + size) // 2
    if size - half < _MIN_BAND_SAMPLES * _LEVEL_CELLS:
        return False
    fall = _level_line(broadband.centred**2, half, size)
    return (
        fall is not None
        and fall[0] - _LEVEL_STANDARD_ERRORS * fall[1] >= _OWN_DECAY_FALL_DB
    )


def shown_over(
    power: float,
    dof: float,
    other: float,
    other_dof: float,
    *,
    times: float = _OWN_SOUND_OVER_BACKGROUND,
) -> bool:
    """Whether a mean power is shown to stand over so many times another.

    The mean power of a stretch of band noise scatters as a chi-squared
    variable of 2 B T degrees of freedom divided by them, for a band of
    bandwidth B read over T, and the ratio of two such powers of the same
    noise as the F distribution of their degrees of freedom. The power is
    shown to stand over ``times`` the other where their ratio exceeds that
    many times the :data:`_OWN_SOUND_CONFIDENCE` quantile of that
    distribution. For a sound to be told from its background, twice it
    (:data:`_OWN_SOUND_OVER_BACKGROUND`), the ratio is 3.2 for two stretches
    of 100 degrees of freedom, 9.7 for two of 10 and 198 for two of 2.

    :param power: The mean power asked.
    :param dof: Its degrees of freedom.
    :param other: The mean power it is compared with.
    :param other_dof: Its degrees of freedom.
    :param times: How many times the other the power is asked to exceed.
    :return: Whether it is; ``False`` where either power is not positive.
    """
    if not (power > 0.0 and other > 0.0):
        return False
    quantile = float(special.fdtri(dof, other_dof, _OWN_SOUND_CONFIDENCE))
    return bool(power > times * quantile * other)


def tail_dof(analysis: BandDecay, samples: int, fs: float, onset: Onset) -> float:
    """Degrees of freedom of the level a band ends at.

    2 B T for the last tenth of what the band holds from the start of its
    integrals to where it is read to end (:attr:`BandDecay.ends`), and at
    least those of one sample of its envelope.

    :param analysis: The analysis of the band.
    :param samples: Samples of the record, cut at its live length.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    """
    end = samples if analysis.ends is None else analysis.ends
    held = NOISE_TAIL_FRACTION * (end - onset.start) / fs
    return max(2.0 * analysis.bandwidth * held, _ONE_ENVELOPE_SAMPLE_DOF)


def _has_gone_flat(
    first: float, second: float, third: float, dof: float, end: float
) -> bool:
    """Whether a band is shown to have fallen to a steady power and stayed at it.

    The mean powers of an exponential decay over consecutive stretches of one
    length are in a constant ratio, so with a steady power n under it
    (second - n) / (first - n) = (third - n) / (second - n), which gives n.
    The band has gone flat where what it ends at does not stand over twice
    that power (:data:`_OWN_SOUND_OVER_BACKGROUND`), and where the bend is no
    chance: first * third / second**2 is 1 for a decay with nothing under it,
    and its logarithm scatters with six times the variance of the logarithm
    of one mean power, the trigamma function of half its degrees of freedom.

    :param first: Mean power of the first stretch.
    :param second: Mean power of the second.
    :param third: Mean power of the third.
    :param dof: Degrees of freedom of each.
    :param end: The power the band ends at.
    :return: Whether it has; ``False`` where a stretch holds no power.
    """
    largest = max(first, second, third)
    if min(first, second, third) <= 0.0 or not math.isfinite(largest):
        return False
    # From their logarithms, and as shares of the largest after that: the
    # products of powers as small as a record can hold would underflow.
    bend = math.log(first) + math.log(third) - 2.0 * math.log(second)
    first, second, third = first / largest, second / largest, third / largest
    scatter = math.sqrt(6.0 * float(special.polygamma(1, 0.5 * dof)))
    if settled(bend / scatter) <= float(special.ndtri(_GONE_FLAT_CONFIDENCE)):
        return False
    steady = (first * third - second**2) / (first - 2.0 * second + third)
    return bool(
        settled_ratio(_OWN_SOUND_OVER_BACKGROUND * steady, end / largest) >= 1.0
    )


def decays_to_its_end(
    increments: NDArray[np.float64], fs: float, onset: Onset, analysis: BandDecay
) -> bool:
    """Whether a band is shown to decay all the way to the level it ends at.

    A band can end over the background before the direct sound because that
    background is louder at the end, and it is then no sound of the band. A
    decay is told from it by falling, and by falling to the end. Past the
    first tenth of the record, which holds the direct sound, two things are
    asked of the band on the scatter of the stretches compared:

    - What it holds up to the middle of the record stands over what it holds
      of the second half. A background that is only louder than the one
      before the direct sound keeps one level instead.
    - It is not shown to have met a steady power on the way and stayed at it
      (:func:`_has_gone_flat`), or risen from there, as a decay does that
      meets a background louder than the one before the direct sound. One
      with no power at all in a stretch before its end has risen from it.

    :param increments: The increments of the early curve of the band, up to
        where it is read to end.
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param analysis: The analysis of the band (:func:`analyse_band`).
    :return: Whether it is; ``False`` for a record too short for its tenths.
    """
    held = increments[onset.start :]
    tenth = int(NOISE_TAIL_FRACTION * held.size)
    if tenth < 1:
        return False
    dof = tail_dof(analysis, onset.start + held.size, fs, onset)
    middle = held.size // 2
    if not shown_over(
        float(np.mean(held[tenth:middle])),
        dof * (middle - tenth) / tenth,
        float(np.mean(held[middle:])),
        dof * (held.size - middle) / tenth,
        times=1.0,
    ):
        return False
    end = analysis.integration.noise
    size = (held.size - tenth) // 3
    first, second, third = np.mean(
        held[tenth : tenth + 3 * size].reshape(3, size), axis=1
    ).tolist()
    if min(first, second, third) <= 0.0:
        return False
    return not _has_gone_flat(first, second, third, dof * size / tenth, end)


def stands_over_its_background(
    given: GivenRecord,
    bank: BandBank | None,
    index: int,
    *,
    offset: float,
    analysis: BandDecay,
) -> bool:
    """Whether the level a band ends at is shown to stand over its background.

    The background is what the band holds before the direct sound
    (:func:`_background_stretch`), and the level the band ends at, the noise
    5.3.3 reads on its last tenth, is asked to stand over twice that
    background, shown on the scatter of the two (:func:`shown_over`).
    ``False`` where the record cannot be asked: the broadband response,
    which :attr:`GivenRecord.ends_in_its_background` already compares, a band with no
    level at its end, and one that holds too little before the direct sound,
    under :data:`_MIN_BACKGROUND_DOF` degrees of freedom. A background that
    is louder at the end than before the direct sound stands over itself,
    which :func:`decays_to_its_end` tells from a sound that decays.

    :param given: The record as it was given.
    :param bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :param index: Which band.
    :param offset: The offset of the background of the record
        (:func:`background_offset`).
    :param analysis: The analysis of the band (:func:`analyse_band`).
    :raises TypeError: if the record is not an array of ``float64``.
    """
    if bank is None or analysis.integration.noise <= 0.0:
        return False
    record = _BandRecord(given, given.centred(offset), bank, index)
    stretch = _background_stretch(record)
    if stretch is None:
        return False
    background, seconds = stretch
    before_dof = 2.0 * analysis.bandwidth * seconds
    if settled(before_dof) < _MIN_BACKGROUND_DOF:
        return False
    return shown_over(
        analysis.integration.noise,
        tail_dof(analysis, given.x.size, given.fs, given.onset),
        background,
        before_dof,
    )


def _recorded_curve(
    increments: NDArray[np.float64],
    fs: float,
    onset: Onset,
    *,
    centre: NDArray[np.float64],
) -> EarlyCurve:
    """The early curve of the samples a record holds, with no noise and no tail.

    It is :func:`early_curve` of an integral that met no noise and has no
    tail: it runs to the last sample, and nothing is taken out or added.
    """
    energy = _backward_sum(increments[onset.start :], fs)
    if not energy.size:
        energy = np.zeros(1)
    return EarlyCurve(
        energy=energy,
        start=onset.start,
        stop=increments.size,
        onset=onset.index,
        noise_used=0.0,
        centre_time=_centre_time(centre, fs, onset, increments.size),
        truncation_level=-math.inf,
    )


def _buried_curve(
    increments: NDArray[np.float64],
    centre: NDArray[np.float64],
    fs: float,
    onset: Onset,
    noise: float,
    meeting: int,
) -> EarlyCurve:
    """The early curve of a band that lies in its noise, read to where it meets it.

    The integral from each sample to ``meeting`` of the increments less the
    noise power, with nothing added past it (:func:`_lies_in_its_noise`).
    Its centre time is read between the same two samples with the same noise
    taken off, and is NaN where the centre of gravity falls outside them: a
    centre outside the samples it comes from is none.

    :param increments: The increments of the early curve.
    :param centre: The increments of the centre time
        (:func:`centre_increments`).
    :param fs: Sample rate in Hz.
    :param onset: Where the direct sound starts.
    :param noise: The noise power of the band.
    :param meeting: The sample of the record at which it meets that noise.
    """
    energy = _backward_sum(increments[onset.start : meeting] - noise, fs)
    centre_time = _centre_time(centre, fs, onset, meeting, noise=noise)
    first = (onset.start - onset.index) / fs
    last = (meeting - onset.index) / fs
    if not first <= centre_time <= last:
        centre_time = _NAN
    return EarlyCurve(
        energy=energy if energy.size else np.zeros(1),
        start=onset.start,
        stop=meeting,
        onset=onset.index,
        noise_used=noise,
        centre_time=centre_time,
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
        centre_time=recorded.centre_time,
        truncation_level=level,
    )


def analyse_band(
    record: GivenRecord,
    bank: BandBank | None = None,
    index: int = 0,
    *,
    time_reversed: bool = True,
    early: bool = True,
    integration_limit: float | None = None,
    offset: float = 0.0,
    complete: bool = False,
    verdict: Verdict | None = None,
    stop: int | None = None,
    cut_from: CutFrom = "",
) -> BandDecay:
    """Backward integral and early curve of one band of a record.

    A band shown to hold a later sound of its record is read as the record
    cut at its first later sound reads it (:class:`LaterSound`): the level
    the whole record ends at, or what follows that sound, is not the
    background its decay meets, and ISO 3382-1:2009, 5.3.3 reads a band up
    to where its decay meets its background. A record that sounds again is
    cut where it does so first (:func:`first_later_sound`), the band is
    analysed on what comes before, and the two readings are compared
    (:meth:`_TwoReadings.witness`). Every measure reads the band from this
    analysis, so that its integrals, its decay curve and its noise are those
    of one reading. Its decay times keep 10 dB clear of what the band holds
    after the cut as well: the record cannot tell whether that sound belongs
    to the response. The broadband response is not asked. A band not shown to
    hold the later sound is read on the whole record, as is one whose record
    holds less at its end than before that sound. Whether the band holds it is
    asked with no integration limit, so that a caller who gives one reads the
    same bands on the cut record, up to that limit, and so is what a band met
    (:class:`_IntegralOfBand`). Nor do the zeros put after
    a record change the answer, but where the cut record does not end in the
    background of the band either (:func:`_meets_its_background`), as one
    computed with no background does not: every sample then counts.

    A record that ends over the background it holds before its direct sound
    (:attr:`GivenRecord.ends_over_its_background`) does not show "the final background level
    following the decay" that 4.2.2.3 asks of it, and a band of it takes the level
    it ends at for its background only where nothing shows otherwise. A band that
    rises to that level from a stretch it holds lower is read as the record cut
    there reads it (:func:`_before_it_rises`), as a decay does not rise, and
    carries what was left out as a later sound does (``"rises"``). A band whose
    decay line met that level, where the level is shown to be the band's own
    decay, is read to its last sample with nothing taken off
    (:func:`_own_level`), its line continued from there.

    Digital silence after such a record says that it was recorded whole, and a
    window laid over a measured decay is one: each band holds the energy of its
    samples, nothing taken off and nothing added. That is not so of a band that
    rises where the record cut before it does ends in the background held before
    the direct sound, nor of one whose decay met a background inside the record or
    the one it held before the direct sound (:func:`_level_before_silence`); all
    three are read as if no silence followed.
    What such a record cannot tell of a band is carried with it
    (:attr:`BandDecay.silence`), and the early decay time of a band read as
    recorded keeps clear of the level it ends at, both whatever the integration
    limit.

    :param record: The record as it was given: where it ends and whether a
        stretch of it is digital silence are read from it, once for every band
        it is given for.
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
        (:func:`_meets_its_background`) or met one (:func:`_level_before_silence`),
        its energies are those of its samples.
    :param verdict: What the broadband response says of the record
        (:func:`record_verdict`), read once for all its bands; ``None``
        reads it as one decay.
    :param stop: For a band of a response deconvolved from a recording, one
        past the last sample the recording holds enough of the band at
        (:func:`recorded_stops`); ``None`` reads the band to the end of the
        record. The band is filtered from the whole record and read up to
        it, its early curve as well, and every question asked of the record
        itself is asked of the samples before it: nothing is filtered across
        a cut, whose step would ring in the low bands.
    :param cut_from: For a record that was itself cut where a band of it is read
        to end (:attr:`LaterSound.cut`), or where it sounds again, ``"silence"``
        where digital silence followed the record it was cut from and
        ``"record"`` where none did. It is not cut again before a rise, and what
        silence says of the level a band ends at holds for the cut record too.
        Empty for a record as it was given.
    :return: The analysis of the band. Its integral is taken whole
        (:func:`integrate`) where the record ends in separate arrivals
        (:func:`ends_in_arrivals`), and where what follows the point at
        which the band is said to meet its noise is mostly digital silence,
        which no noise floor is: there the line was fitted to the ringing of
        the filter, and stopping at it would drop the arrivals after it.
        Where the record holds no decay to read, its decay times keep 10 dB
        clear of the level its verdict sets, and where it sounds again
        after its decay, of the energy the band holds over the later sounds
        as well, less what its own decay, continued, holds there
        (:func:`_continued_decay`), on both curves. Where the band itself sounds again before
        it meets its background (:func:`_band_sounds_again`), they keep
        10 dB clear of what each curve holds from where it falls lowest
        before that sound. A band shown to hold a later sound carries it
        (:attr:`BandDecay.later`), and ends where the record was cut.
    :raises TypeError: if the record is not an array of ``float64``.
    """
    reader = _BandReader(
        record=record,
        bank=bank,
        index=index,
        time_reversed=time_reversed,
        early=early,
        offset=offset,
        silence=complete or cut_from == "silence",
    )
    limit = integration_limit
    whole = reader.read(record, verdict, complete=complete, stop=stop, limit=limit)
    before = _before_a_later_sound(
        reader, whole, verdict, complete=complete, stop=stop, limit=limit
    )
    if before is not None:
        return before
    if stop is not None or cut_from or not record.ends_over_its_background:
        return whole
    unlimited = whole
    if limit is not None:
        unlimited = reader.read(record, verdict, complete=complete)
    rise = _before_it_rises(reader, unlimited, verdict, complete=complete, limit=limit)
    if rise.before is not None:
        return rise.before
    if not complete:
        return whole
    return whole.before_silence(
        unlimited,
        rise.kept if unlimited.recorded else None,
        reader.past_its_background(unlimited, verdict),
    )


def another_sound_from(
    record: GivenRecord,
    bank: BandBank | None,
    index: int,
    *,
    offset: float,
    analysis: BandDecay,
) -> int | None:
    """The sample from which a band holds a sound that is not shown to be its decay.

    What :func:`analyse_band` reads the band without, asked by a window that closes
    past it and reads the samples of the record whatever they are. For a band read
    as the record cut before a sound, where that record was cut
    (:attr:`LaterSound.cut`). For one read on the whole record, where that record
    ends over the background it holds before its direct sound and the decay line of
    the band met a background :data:`TRUST_MARGIN_DB` or more under the level the
    band ends at (:func:`_met_under_its_end`), the end of the lowest tenth-long
    stretch of the band (:func:`_lowest_stretch`). A band with no decay line whose
    noise is known has the level it ends at for it, and holds none.

    :param record: The record as it was given.
    :param bank: The bands of the analysis, or ``None`` for the broadband response,
        which is not asked.
    :param index: Which band.
    :param offset: The offset of the background of the record.
    :param analysis: The analysis of the band, filtered with the time-reversal
        technique and with no integration limit.
    :return: The sample; ``None`` for a band that holds no such sound.
    """
    if bank is None:
        return None
    if analysis.later is not None:
        return analysis.later.cut
    integration = analysis.integration
    if not (integration.seen and record.ends_over_its_background):
        return None
    setup, q = _band_energy(
        record.centred(offset).x,
        record.fs,
        record.onset,
        bank,
        index,
        time_reversed=True,
        arrivals=False,
    )
    first = max(setup.start, setup.lead)
    last = setup.lead + record.x.size - setup.guard
    if not _met_under_its_end(q, integration, first, last):
        return None
    tenth = samples_of_a_tenth(last - first)
    return _lowest_stretch(q, first, last, tenth)[1] - setup.lead


class _CutReading(NamedTuple):
    """One band on the record cut before a sound it is read without.

    :ivar cut: The sample the record is cut at.
    :ivar live: Samples of the cut record up to its last one that is not zero.
    :ivar verdict: What the broadband response says of the cut record.
    :ivar analysis: The analysis of the band on it, with no integration limit.
    """

    cut: int
    live: int
    verdict: Verdict
    analysis: BandDecay


@dataclass(frozen=True)
class _BandReader:
    """One band as :func:`analyse_band` reads it, on whatever part of its record.

    Every field but ``silence``, which is that of :func:`_integrated_band`, is a
    parameter of :func:`analyse_band`. The record is the one all its bands are
    read from: what is asked of it, and of a part of it several bands are cut at,
    is answered once for them all (:class:`GivenRecord`).
    """

    record: GivenRecord
    bank: BandBank | None
    index: int
    time_reversed: bool
    early: bool
    offset: float
    silence: bool

    def read(
        self,
        part: GivenRecord,
        verdict: Verdict | None,
        *,
        complete: bool = False,
        stop: int | None = None,
        limit: float | None = None,
    ) -> BandDecay:
        """The analysis of the band on a part of its record, or on all of it.

        :param part: That part (:meth:`GivenRecord.cut_at`).
        :param verdict: What its broadband response says of it.
        :param complete: As for :func:`analyse_band`, and so are the other two.
        """
        return _band_as_recorded(
            part,
            self.bank,
            self.index,
            time_reversed=self.time_reversed,
            early=self.early,
            integration_limit=limit,
            offset=self.offset,
            complete=complete,
            silence=self.silence,
            verdict=verdict,
            stop=stop,
        )

    def rises_from(self, whole: BandDecay) -> list[int]:
        """Where a band can be cut before it rises to the level it was read against.

        That level is the noise its decay line met or, where it has no line or one
        that meets nothing, the level it ends at. The lowest of the stretches a
        tenth of the band long, from the start of its integrals to its end, is
        compared with it: the band rises where the level is shown to stand over
        twice that stretch, with 99 % confidence (:func:`shown_over`).

        :param whole: The analysis of the band on its record, with no integration
            limit.
        :return: The samples of the record at the end of that stretch and at its
            middle, in the order they are to be tried: a filter that delays the
            band puts the end of the stretch past the rise. None for a band that
            does not rise.
        """
        x, fs, onset = self.record.x, self.record.fs, self.record.onset
        setup, q = _band_energy(
            self.record.centred(self.offset).x,
            fs,
            onset,
            self.bank,
            self.index,
            time_reversed=self.time_reversed,
            arrivals=False,
        )
        first = max(setup.start, setup.lead)
        last = setup.lead + x.size - setup.guard
        tenth = samples_of_a_tenth(last - first)
        if last - first < _MIN_TENTHS_OF_A_RISE * tenth:
            return []
        integration = whole.integration
        level = _mean_power(q, last - tenth, last)
        if not (level > 0.0 and integration.noise > 0.0):
            return []
        if integration.seen and math.isfinite(integration.decay_constant):
            level = integration.noise
        lowest, low_end = _lowest_stretch(q, first, last, tenth)
        dof = max(2.0 * setup.bandwidth * tenth / fs, _ONE_ENVELOPE_SAMPLE_DOF)
        if not shown_over(level, dof, lowest, dof):
            return []
        end = low_end - setup.lead
        return [cut for cut in (end, end - tenth // 2) if onset.start < cut < x.size]

    def on_the_record_cut_at(self, cut: int) -> _CutReading | None:
        """The band on the record cut at a sample, where that gives it a decay.

        The cut record is one no digital silence follows, whatever follows the
        whole one.

        :param cut: The sample.
        :return: The reading, with its early curves; ``None`` where the band shows
            no decay line there, or one truncated less than
            :data:`_TAIL_READ_BELOW_DB` under its whole energy.
        """
        live = live_length(self.record.x[:cut])
        if live <= self.record.onset.start:
            return None
        part = self.record.cut_at(live, of_one_band=True)
        # The part has transforms of its own, of about the same size, and the cut is
        # of this band alone: both held at once are where the analysis takes most.
        self.record.centred(self.offset).without_its_transforms()
        verdict = record_verdict(part, self.offset)
        analysis = replace(self.with_curves(), silence=False).read(part, verdict)
        part.centred(self.offset).without_its_transforms()
        integration = analysis.integration
        if (
            integration.whole
            or not math.isfinite(integration.decay_constant)
            or settled(integration.truncation_level) > -_TAIL_READ_BELOW_DB
        ):
            return None
        return _CutReading(cut, live, verdict, analysis)

    def before_it_rises(
        self,
        whole: BandDecay,
        verdict: Verdict | None,
        *,
        complete: bool,
    ) -> Iterator[_CutReading]:
        """The band on the record cut before it rises, where that is a reading of it.

        Of the cuts of :meth:`rises_from`, the ones that give the band a decay line
        truncated :data:`_TAIL_READ_BELOW_DB` or more under its whole energy
        (:meth:`on_the_record_cut_at`) and that move it (:meth:`reads_apart`).

        :param whole: The analysis of the band on its record, with no integration
            limit.
        :param verdict: What the broadband response of the record says of it.
        :param complete: Whether digital silence follows it.
        """
        cuts = self.rises_from(whole)
        if cuts and whole.early is None:
            whole = self.with_curves().read(self.record, verdict, complete=complete)
        for cut in cuts:
            short = self.on_the_record_cut_at(cut)
            if short is not None and self.reads_apart(whole, short.analysis):
                yield short

    def past_its_background(
        self, whole: BandDecay, verdict: Verdict | None
    ) -> PastItsBackground | None:
        """What the band holds after a background it met inside its record.

        Asked of a record that digital silence follows.

        :param whole: The analysis of the band on it, with no integration limit.
        :param verdict: What its broadband response says of it.
        :return: What it is; ``None`` for a band that met none, or none that lies
            under the level it ends at.
        """
        integration, given = whole.integration, self.record
        if integration.silenced != "under":
            return None
        read = whole.energies
        if read is None:
            read = self.with_curves().read(given, verdict, complete=True).energies
        record = _BandRecord(given, given.centred(self.offset), self.bank, self.index)
        samples = record.every_sample()
        held = samples.energy.size
        ends_at = _last_tenth_energy(samples.energy, held) * given.fs
        ends_at /= samples_of_a_tenth(held)
        met = integration.stop - integration.record_start - given.onset.index
        return PastItsBackground(
            time=met / given.fs,
            rise=_ratio_db(ends_at, integration.noise),
            moves=self._moved(read, samples),
        )

    def up_to_the_limit(self, short: _CutReading, limit: float | None) -> BandDecay:
        """The analysis of the band on a cut record, as the caller asked for it.

        :param short: The reading.
        :param limit: The integration limit of the caller.
        """
        if limit is not None:
            part = self.record.cut_at(short.live, of_one_band=True)
            return self.read(part, short.verdict, limit=limit)
        return short.analysis if self.early else short.analysis.without_early_curves()

    def with_curves(self) -> Self:
        """The same band, read with its early curves whatever the caller asked."""
        return replace(self, early=True)

    def reads_apart(self, whole: BandDecay, short: BandDecay) -> bool:
        """Whether the cut record reads the band otherwise, and as a band of its own.

        The cut record has to give the band a C80 and a centre time: cut in the
        gap between the direct sound and the first reflections it holds nothing
        after 80 ms, and is no reading of the band. Either of them has then to
        move by more than its just noticeable difference (ISO 3382-1:2009, Table
        A.1), or to be one the whole record does not give. Both readings have
        their early curves (:meth:`with_curves`), whatever the caller asked for,
        so that every measure cuts the same bands.

        :param whole: The analysis of the band on the whole record, with no
            integration limit.
        :param short: Its analysis on the cut record.
        """
        if not all(map(math.isfinite, self._clarity_and_centre(short.energies))):
            return False
        return self._moved(whole.energies, short.energies)

    def _moved(self, was: EarlyCurve | None, now: EarlyCurve | None) -> bool:
        """Whether C80 or the centre time is another on a second curve of the band.

        By more than its just noticeable difference (ISO 3382-1:2009, Table A.1),
        or because the first curve gives none.

        :param was: The first curve.
        :param now: The second.
        """
        jnds = (_just_noticeable("C80"), _just_noticeable("Ts"))
        return any(
            math.isfinite(new)
            and (not math.isfinite(old) or settled(abs(old - new)) > jnd)
            for old, new, jnd in zip(
                self._clarity_and_centre(was),
                self._clarity_and_centre(now),
                jnds,
                strict=True,
            )
        )

    def _clarity_and_centre(self, curve: EarlyCurve | None) -> tuple[float, float]:
        """C80 and the centre time of a curve the energies of the band are read from.

        :param curve: The curve; ``None`` where none was asked for.
        :return: Both, NaN where the curve gives none.
        """
        if curve is None:
            return _NAN, _NAN
        clarity = _NAN
        limit = self.record.onset.index - curve.start
        limit += round(_C80_LIMIT_S * self.record.fs)
        if 0 < limit < curve.energy.size:
            total, late = float(curve.energy[0]), float(curve.energy[limit])
            if total > late > 0.0:
                clarity = 10.0 * math.log10((total - late) / late)
        return clarity, curve.centre_time


def _before_a_later_sound(
    reader: _BandReader,
    whole: BandDecay,
    verdict: Verdict | None,
    *,
    complete: bool,
    stop: int | None,
    limit: float | None,
) -> BandDecay | None:
    """A band shown to hold a later sound, as the record cut before it reads it.

    :param reader: The band.
    :param whole: The analysis of the band on its record, up to the integration
        limit.
    :param verdict: What the broadband response of the record says of it.
    :param complete: As for :func:`analyse_band`, and so are the other two.
    :return: The analysis; ``None`` for a band to be read on the whole record.
    """
    record, bank = reader.record, reader.bank
    x, fs, onset = record.x, record.fs, record.onset
    later = first_later_sound(verdict)
    if later is None or later.before is None or bank is None:
        return None
    size = x.size if stop is None else min(stop, x.size)
    cut = onset.index + round(later.time * fs)
    if not _can_be_cut(whole, size, onset, cut):
        return None
    live = live_length(x[:cut])
    if live <= onset.start:
        return None
    # Both readings the band is asked on have no limit: with one, the cut
    # record ends at it and not where the decay of the band meets its noise.
    unlimited = whole
    if limit is not None:
        unlimited = reader.read(record, verdict, complete=complete, stop=stop)
    part = record.cut_at(live)
    before = reader.read(part, later.before, complete=complete)
    if before.integration.whole or (unlimited.recorded and before.recorded):
        return None
    readings = _TwoReadings(
        source=record.centred(reader.offset),
        size=size,
        fs=fs,
        onset=onset,
        bank=bank,
        index=reader.index,
        time_reversed=reader.time_reversed,
        whole=unlimited,
        before=before,
        live=live,
        cut=cut,
    )
    witness = readings.witness()
    if witness is None:
        return None
    if limit is not None:
        before = reader.read(part, later.before, limit=limit)
    return readings.as_the_cut_record(before, witness, later.time, later.before)


class _Rise(NamedTuple):
    """What is read of a band that rises to the level it ends at.

    Nothing of either for a band that does not, or that the record cut before it
    does gives no other reading of.

    :ivar before: Its analysis on that cut record, where it is read so.
    :ivar kept: Seconds from the direct sound to that cut, where it is not because
        the cut record ends over the background before the direct sound too.
    """

    before: BandDecay | None = None
    kept: float | None = None


def _before_it_rises(
    reader: _BandReader,
    unlimited: BandDecay,
    verdict: Verdict | None,
    *,
    complete: bool,
    limit: float | None,
) -> _Rise:
    """A band that rises to the level it ends at, as the record cut before reads it.

    Asked of a filtered band of one decay, or of separate arrivals, that holds no
    later sound of its record, in a record that ends over the background it holds
    before its direct sound. A decay does not rise, so a level shown to stand over
    twice what the band holds over an earlier tenth of its length is no part of
    the decay before it, and no background it meets: ISO 3382-1:2009, 5.3.3 reads
    the band up to its own t1. The record is cut at the end of the lowest such
    stretch, or at its middle, and the band is read as the first of the two cut
    records that gives it a decay of its own and moves it
    (:meth:`_BandReader.before_it_rises`). What it holds after the cut is left out
    as a later sound is: the record cannot tell whether it belongs to the response.

    A record that digital silence follows was recorded whole, and can be a window
    laid over a decay: a band of it holds what its samples hold, unless it ends in
    the background that was there before the direct sound. The cut record is asked
    the same: where it ends over that background as the whole one does, the band
    is left as recorded and carries where it would have been cut
    (:attr:`BeforeSilence.rises`).

    :param reader: The band, of a record that ends over its background.
    :param unlimited: The analysis of the band on that record, with no integration
        limit.
    :param verdict: What the broadband response of the record says of it.
    :param complete: Whether digital silence follows the record.
    :param limit: The integration limit of the caller.
    :return: The analysis on the cut record, or where it would have been cut.
    """
    record, bank = reader.record, reader.bank
    if (
        bank is None
        or (verdict is not None and verdict.kind not in {"decay", "arrivals"})
        or unlimited.integration.whole
        or unlimited.ends is not None
    ):
        return _Rise()
    kept: float | None = None
    for short in reader.before_it_rises(unlimited, verdict, complete=complete):
        seconds = (short.cut - record.onset.index) / record.fs
        part = record.cut_at(short.live, of_one_band=True)
        if complete and part.ends_over_its_background:
            kept = seconds if kept is None else kept
            continue
        read = reader.up_to_the_limit(short, limit)
        readings = _TwoReadings(
            source=record.centred(reader.offset),
            size=record.x.size,
            fs=record.fs,
            onset=record.onset,
            bank=bank,
            index=reader.index,
            time_reversed=reader.time_reversed,
            whole=unlimited,
            before=short.analysis,
            live=short.live,
            cut=short.cut,
        )
        return _Rise(readings.as_the_cut_record(read, "rises", seconds, short.verdict))
    return _Rise(kept=kept)


def _can_be_cut(whole: BandDecay, size: int, onset: Onset, cut: int) -> bool:
    """Whether a band of a record can be read as the record cut at a later sound.

    :param whole: Its analysis on the whole record.
    :param size: Samples of the record, up to the last one the band is read to.
    :param onset: Where the direct sound starts.
    :param cut: The sample its first later sound starts at.
    :return: ``False`` where the cut leaves nothing on one side, where the
        band is read to end before it, and where it is integrated whole, as in
        a record that ends in separate arrivals.
    """
    if whole.integration.whole or not onset.start < cut < size:
        return False
    return whole.ends is None or whole.ends > cut


def _mean_power(q: NDArray[np.float64], first: int, last: int) -> float:
    """Mean of a squared band signal from one sample to another; NaN for none."""
    stretch = q[max(first, 0) : max(last, 0)]
    return float(np.mean(stretch)) if stretch.size else _NAN


@dataclass(frozen=True)
class _TwoReadings:
    """One band of a record that sounds again, read whole and cut before it does.

    Neither reading has an integration limit.

    :ivar source: The record with its background offset taken off, which the band is
        filtered from.
    :ivar size: One past the last of its samples the band is read to.
    :ivar fs: Sample rate in Hz.
    :ivar onset: Where the direct sound starts.
    :ivar bank: The bands of the analysis.
    :ivar index: Which band.
    :ivar time_reversed: Whether the band is filtered with the time-reversal
        technique.
    :ivar whole: The analysis of the band on the whole record.
    :ivar before: Its analysis on the record cut at its first later sound.
    :ivar live: Samples of the cut record up to its last one that is not zero.
    :ivar cut: The sample the record is cut at.
    """

    source: CentredRecord
    size: int
    fs: float
    onset: Onset
    bank: BandBank
    index: int
    time_reversed: bool
    whole: BandDecay
    before: BandDecay
    live: int
    cut: int

    @property
    def end(self) -> int:
        """One past the last sample the band is read to on the whole record."""
        ends = self.whole.ends
        return self.size if ends is None else min(ends, self.size)

    def witness(self) -> LaterWitness | None:
        """What shows that the band holds the later sound, if anything does.

        ISO 3382-1:2009, 5.3.3 takes t1 where the decay meets a horizontal
        line through the background noise. The cut record is where a band
        whose record sounds again has that background, and the band is shown
        to hold the later sound (:func:`shown_over`, twice the power with
        99 % confidence) by either of two:

        - ``"ends"``: the level the whole record ends at stands over the
          level the cut one ends at, and over all the cut one holds after its
          decay (:attr:`held_after_decay`). The second is asked because the
          last tenth of the cut record can be a dip of its background, or a
          decay that has not ended.
        - ``"holds"``: the whole record gives the band no decay line, the cut
          one gives it a line that meets its background, and what the band
          holds after the cut stands over that background.

        :return: The witness; ``None`` for a band to be read on the whole
            record.
        """
        ends_at = (
            self.whole.integration.ends_at,
            tail_dof(self.whole, self.size, self.fs, self.onset),
        )
        cut_ends_at = (
            self.before.integration.ends_at,
            tail_dof(self.before, self.live, self.fs, self.onset),
        )
        over_its_end = shown_over(*ends_at, *cut_ends_at)
        lineless = not math.isfinite(self.whole.integration.decay_constant)
        if not (over_its_end or lineless):
            return None
        held, met = self.held_after_decay
        if over_its_end and shown_over(*ends_at, *held):
            return "ends"
        if lineless and met and shown_over(*self.held_after_cut(), *held):
            return "holds"
        return None

    @cached_property
    def held_after_decay(self) -> tuple[tuple[float, float], bool]:
        """The mean power the band holds after its decay on the cut record.

        From where its decay line meets its background, the t1 of 5.3.3, to
        the end of the cut record, or over its last fifth where it has none.
        A band read to an earlier end (:attr:`BandDecay.ends`), as one whose
        background falls before the later sound, ends there.

        :return: That power with its degrees of freedom, and whether the band
            has its t1.
        """
        setup, q = self._squared(self.live, arrivals=False)
        first = max(setup.start, setup.lead)
        last = setup.lead + self.live - setup.guard
        if self.before.ends is not None:
            last = min(last, setup.lead + self.before.ends)
        integration = self.before.integration
        if (
            integration.seen
            and math.isfinite(integration.decay_constant)
            and integration.stop < last
        ):
            stop = integration.stop
            return (_mean_power(q, stop, last), self._dof(last - stop)), True
        tenth = samples_of_a_tenth(last - first)
        dof = 2.0 * tail_dof(self.before, self.live, self.fs, self.onset)
        return (_mean_power(q, last - 2 * tenth, last), dof), False

    def held_after_cut(self) -> tuple[float, float]:
        """The mean power the band holds after the cut, and its degrees of freedom."""
        setup, q = self._squared(self.end, arrivals=True)
        first = setup.lead + self.cut
        last = setup.lead + self.end - setup.guard
        return _mean_power(q, first, last), self._dof(last - first)

    def _squared(
        self, stop: int, *, arrivals: bool
    ) -> tuple[_BandSetup, NDArray[np.float64]]:
        """The squared band signal of the record up to a sample (:func:`_band_energy`)."""
        return _band_energy(
            self.source.x[:stop],
            self.fs,
            self.onset,
            self.bank,
            self.index,
            time_reversed=self.time_reversed,
            arrivals=arrivals,
        )

    def _dof(self, samples: int) -> float:
        """Degrees of freedom of a mean power of the band, 2 B T, at least one sample's."""
        return max(
            2.0 * self.whole.bandwidth * samples / self.fs, _ONE_ENVELOPE_SAMPLE_DOF
        )

    def left_out(self) -> float:
        """Energy the band holds from the cut on, which the cut record leaves out.

        Less the noise taken off the cut record and less what its decay,
        continued, holds there (:func:`_later_energy`).
        """
        integration = self.before.integration
        constant, power = integration.decay_constant, 0.0
        if math.isfinite(constant) and constant > 0.0:
            stop = integration.stop - integration.record_start
            power = integration.line_power * math.exp(
                -constant * max(self.cut - stop, 0) / self.fs
            )
        kernel, end = band_kernel(self.bank, self.index), self.end
        if end == self.source.x.size:
            increments = self.source.band(kernel).early
        else:
            increments = early_increments(self.source.x[:end], kernel)
        return _later_energy(
            increments,
            self.fs,
            ((self.cut, end),),
            integration.noise_used,
            continued=(power, constant, self.cut),
        )

    def as_the_cut_record(
        self, read: BandDecay, witness: LaterWitness, time: float, verdict: Verdict
    ) -> BandDecay:
        """The analysis of the band on the cut record, with what it leaves out.

        :param read: That analysis, up to the integration limit of the caller;
            ``before`` where there is none.
        :param witness: What shows the later sound in the band.
        :param time: Seconds from the direct sound at which it starts.
        :param verdict: What the broadband response says of the cut record.
        """
        left = self.left_out()
        later = LaterSound(
            witness=witness,
            met=self.held_after_decay[1],
            cut=self.cut,
            time=time,
            level=_ratio_db(left, float(read.integration.energy[0])),
            verdict=verdict,
        )
        return read.clear_of(left, later)


def _band_as_recorded(
    given: GivenRecord,
    bank: BandBank | None,
    index: int,
    *,
    time_reversed: bool,
    early: bool,
    integration_limit: float | None,
    offset: float,
    complete: bool,
    silence: bool,
    verdict: Verdict | None,
    stop: int | None,
) -> BandDecay:
    """The analysis of one band on the whole record (see :func:`analyse_band`).

    ``silence`` is that of :func:`_integrated_band`.
    """
    source = given.centred(offset)
    if stop is not None:
        given = given.cut_at(stop)
    arrivals = given.ends_in_arrivals
    reading = Verdict() if verdict is None or arrivals else verdict
    record = _BandRecord(given, source, bank, index)
    setup, integration, reading = _integrated_band(
        record,
        reading,
        time_reversed=time_reversed,
        early=early,
        arrivals=arrivals,
        integration_limit=integration_limit,
        silence=silence,
    )
    recorded = (
        complete
        and integration_limit is None
        and not integration.whole
        and setup.ends is None
        and not (integration.seen and _meets_its_background(record, integration))
        and not integration.met_a_background
    )
    curves = _band_curves(
        record, setup, integration, reading, early=early, recorded=recorded
    )
    return BandDecay(
        bandwidth=setup.bandwidth,
        integration=curves.integration,
        early=curves.early,
        energies=curves.energies,
        recorded=recorded,
        ends=given.x.size
        if setup.ends is None and record.stopped_short
        else setup.ends,
        buried=curves.meeting is not None,
        less_noise=curves.less_noise,
        kind=reading.kind,
    )


def _holds_its_own_sound(
    record: _BandRecord, integration: Integration, reading: Verdict
) -> bool:
    """Whether a band integrated to its last sample ends in a sound of its own.

    Asked of a band of a record with no single decay that had the noise of
    its last tenth taken off every recorded sample (:func:`_held_integration`)
    because the record ends in its background: a steady sound, a record that
    sounds again, or separate arrivals, with no decay line. The record ending
    in its background does not say that the band does: its last tenth can be
    a later sound of its own, more than :data:`_BACKGROUND_OVER_TAIL_DB` over
    what the band holds before the direct sound
    (:func:`_meets_its_background`), and taking that off every sample takes
    the band's own sound out of its early energies.

    :param record: The record and the band.
    :param integration: The integral with the noise of the last tenth taken
        off.
    :param reading: What the broadband response says of the record.
    :return: Whether the band ends in a sound of its own.
    """
    return (
        reading.kind in {"steady", "resounds", "arrivals"}
        and not math.isfinite(integration.decay_constant)
        and not _meets_its_background(record, integration)
    )


@dataclass(frozen=True)
class _BandRecord:
    """A record and the band of it that is analysed.

    :ivar given: The record as it was given, shared by its bands.
    :ivar source: What the band is filtered from: the record with its background
        offset taken off, and for a band read to a stop short of it
        (:func:`recorded_stops`) the whole of it, ``given`` ending at the stop.
    :ivar bank: The bands of the analysis, or ``None`` for the broadband
        response.
    :ivar index: Which band.
    """

    given: GivenRecord
    source: CentredRecord
    bank: BandBank | None
    index: int

    @property
    def x(self) -> NDArray[np.float64]:
        """The samples of the record, as they were given."""
        return self.given.x

    @property
    def fs(self) -> float:
        """Sample rate in Hz."""
        return self.given.fs

    @property
    def onset(self) -> Onset:
        """Where the direct sound starts."""
        return self.given.onset

    @property
    def centred(self) -> NDArray[np.float64]:
        """The samples of the record with its background offset taken off."""
        return self.source.x[: self.x.size]

    @property
    def stopped_short(self) -> bool:
        """Whether the band is read to a stop short of what it is filtered from."""
        return self.x.size < self.source.x.size

    def read(self, q: NDArray[np.float64], lead: int) -> NDArray[np.float64]:
        """A squared band signal, ``lead`` samples of lead first, read to the stop."""
        return q[: lead + self.x.size] if self.stopped_short else q

    def squared(
        self, reading: Verdict, *, time_reversed: bool, arrivals: bool = False
    ) -> tuple[_BandSetup, SquaredBand]:
        """The band filtered and squared, read to the stop.

        :param reading: What the broadband response says of the record.
        :param time_reversed: Filter with the time-reversal technique.
        :param arrivals: Whether the record ends in separate arrivals.
        :return: Where its integral starts, and the squared band signal.
        """
        setup, q = _band_energy(
            self.source.x,
            self.fs,
            self.onset,
            self.bank,
            self.index,
            time_reversed=time_reversed,
            arrivals=arrivals or reading.kind != "decay",
        )
        q = self.read(q, setup.lead)
        record_stop = setup.lead + self.x.size
        span = BandSpan(
            start=setup.start,
            record_start=setup.lead,
            record_stop=record_stop,
            guard=setup.guard,
            smooth=setup.smooth,
            origin=setup.lead + self.onset.index,
            ringing=q.size - record_stop,
        )
        return setup, SquaredBand(q, self.fs, span, reading)

    def rung_out(self, q: NDArray[np.float64]) -> NDArray[np.float64]:
        """The squared band signal of the forward filter with all its ringing.

        A band integrated whole counts the filter's ringing after the last
        sample too, as it does for a record that ends in arrivals.

        :param q: The squared band signal as it was filtered; it is what the
            broadband response, which no filter rings in, is given back.
        """
        if self.bank is None:
            return q
        band = self.bank.filter(
            self.index, self.source.x, trail=ring_down(self.bank, self.index)
        )
        return self.read(band * band, 0)

    def last_arrival(self) -> float:
        """Energy the band holds of the last sample of the record alone."""
        return _last_arrival(self.centred, self.fs, self.bank, self.index)

    def kernel(self, setup: _BandSetup) -> NDArray[np.float64] | None:
        """The band kernel of the early curve, or ``None`` for the broadband one."""
        if setup.kernel is None and self.bank is not None:
            return band_kernel(self.bank, self.index)
        return setup.kernel

    def increments(
        self, setup: _BandSetup, *, centred: bool
    ) -> tuple[NDArray[np.float64], NDArray[np.float64] | None]:
        """The increments of the early curve of the band, read to the stop.

        :param setup: Where its integral starts, with its kernel if read.
        :param centred: Whether the increments of the centre time
            (:func:`centre_increments`) are asked for as well.
        :return: Both increments, the second ``None`` where not asked for.
        """
        band, stop = self.source.band(self.kernel(setup)), self.x.size
        return band.early[:stop], band.centre[:stop] if centred else None

    def every_sample(self) -> EarlyCurve:
        """The early curve of the energy its samples hold, nothing off or added."""
        kernel = None if self.bank is None else band_kernel(self.bank, self.index)
        band, stop = self.source.band(kernel), self.x.size
        return _recorded_curve(
            band.early[:stop], self.fs, self.onset, centre=band.centre[:stop]
        )

    def later_energy(
        self,
        increments: NDArray[np.float64],
        integration: Integration,
        reading: Verdict,
    ) -> float:
        """Energy the band holds of the later sounds of a record that sounds again.

        Less what its own decay, continued, holds there
        (:func:`_later_energy`).

        :param increments: The increments of the early curve of the band.
        :param integration: The backward integral of the band.
        :param reading: What the broadband response says of the record.
        """
        return _later_energy(
            increments,
            self.fs,
            reading.spans,
            integration.floor_noise
            if integration.floor_noise > 0.0
            else integration.noise_used,
            continued=(
                integration.continued_power,
                integration.continued_constant,
                self.onset.index + round(reading.time * self.fs),
            ),
        )


def _integrated_band(
    record: _BandRecord,
    reading: Verdict,
    *,
    time_reversed: bool,
    early: bool,
    arrivals: bool,
    integration_limit: float | None,
    silence: bool = False,
) -> tuple[_BandSetup, Integration, Verdict]:
    """Filter one band of a record and integrate it as its record says.

    The band is integrated again where the noise it was truncated at turns
    out to be none: where the record stops over its background and the band
    does not end in its own (:func:`_meets_its_background`); where a record
    with no single decay ends in its background and the band, which has no
    decay line, ends in a sound of its own (:func:`_holds_its_own_sound`),
    with nothing taken off and the later floor kept (:meth:`Integration.with_floor_of`);
    where a band read to a stop its reference sets ends there over its
    background, in its own decay (:func:`_over_its_background`), or where one of a
    record that ends over its background is shown to (:func:`_own_level`), with
    its line fitted down to its last sample (:func:`integrate`); and where what follows
    the point at which it is said to meet its noise is mostly digital
    silence (:func:`digital_silence`), that point being where the line fitted
    from 5 dB under its maximum meets the noise, also in a band cut with a
    line drawn again (:attr:`Integration.first_crossing`).

    A record that ends under the background its decay met, faded out or
    gated (:attr:`Verdict.faded`), is read in every band as the record that
    ends where its verdict reads it to, whatever the verdict says of the
    rest, and earlier in a band whose own end lies under the level it held
    (:func:`_ends_where_the_record_does`): the noise of 5.3.3 is then read on
    the background before the edit (4.2.2.3). :attr:`_BandSetup.ends` carries
    that end to the early curve, which stops there too.

    :param record: The record and the band.
    :param reading: What the broadband response says of the record.
    :param time_reversed: Filter with the time-reversal technique.
    :param early: Whether the early curve is asked for as well.
    :param arrivals: Whether the record ends in separate arrivals.
    :param integration_limit: Passed to :func:`integrate` once what the band met
        is known: all of the above is asked with no limit
        (:class:`_IntegralOfBand`). A band integrated whole has none.
    :param silence: Whether digital silence follows the record, or the one it was
        cut from: the level the line of a band met is then left as it is and
        noted (:attr:`Integration.silenced`).
    :return: Where the integral starts, the integral, and what the band was read as:
        *reading*, or one decay (:attr:`BandDecay.kind`).
    """
    if arrivals:
        setup, recorded = record.squared(
            reading, time_reversed=time_reversed, arrivals=True
        )
        squared = _ends_where_the_record_does(recorded)
    else:
        how = _HowRead(
            record.bank,
            time_reversed=time_reversed,
            verdict=reading,
            offset=record.source.offset,
        )
        ended = record.given.bands(how).read(record)
        setup, recorded, squared = ended.setup, ended.recorded, ended.squared
    if early:
        setup = replace(setup, kernel=record.kernel(setup))
    whole = setup
    if squared is not recorded:
        setup = replace(setup, ends=squared.span.stop - setup.lead)
        reading = squared.verdict
    last_arrival = record.last_arrival() if arrivals else 0.0
    read = _IntegralOfBand.taken(
        _HowIntegrated(
            squared,
            whole=arrivals,
            last_arrival=last_arrival,
            background=record.given.ends_in_its_background,
            stopped_short=record.stopped_short,
        )
    )
    if setup.ends is None and not arrivals:
        read = _past_its_own_level(record, read, squared, silence=silence)
    if not read.integration.seen:
        return setup, read.up_to(integration_limit), reading
    without_noise_off = _HowIntegrated(squared)
    if reading.kind == "stopped" and not _meets_its_background(
        record, read.integration
    ):
        # The record ends in its background and this band does not: what its
        # last tenth holds is its own sound, not noise to take off.
        read = _IntegralOfBand.taken(without_noise_off)
    if _holds_its_own_sound(record, read.integration, reading):
        # The record ends in its background and this band in a sound of
        # its own: nothing is taken off its integral. What its decay times
        # keep clear of is still read with that sound taken off. It has no line
        # for an integration limit to be reached on.
        own = without_noise_off.up_to(None)
        return setup, own.with_floor_of(read.integration), reading
    if not _ends_in_digital_silence(record, read.integration, recorded.verdict, setup):
        return setup, read.up_to(integration_limit), reading
    q = recorded.q
    if not time_reversed and not arrivals:
        q = record.rung_out(q)
    integration = integrate(
        SquaredBand(q, record.fs, recorded.span),
        whole=True,
        last_arrival=record.last_arrival(),
    )
    return whole, integration, Verdict()


class _HowIntegrated(NamedTuple):
    """What :func:`integrate` is asked of a band, but for an integration limit.

    Every field is a parameter of it. Asked again of the same signal, it takes
    another integral of the same reading (:attr:`SquaredBand.band`).
    """

    squared: SquaredBand
    whole: bool = False
    last_arrival: float = 0.0
    background: bool = False
    stopped_short: bool = False
    unmet: bool = False

    def up_to(self, integration_limit: float | None) -> Integration:
        """The integral, stopped at a limit where one is given."""
        return integrate(
            self.squared,
            integration_limit=integration_limit,
            whole=self.whole,
            last_arrival=self.last_arrival,
            background=self.background,
            stopped_short=self.stopped_short,
            unmet=self.unmet,
        )


class _IntegralOfBand(NamedTuple):
    """The integral of a band up to what it met, and how it is taken again.

    What a band met is asked of its integral with no integration limit: with one
    the integral stops where the caller says, and what the band holds from there
    on is still its decay. The limit is applied to the reading chosen
    (:meth:`up_to`).

    :ivar integration: The integral, with no integration limit.
    :ivar how: What it was taken with.
    """

    integration: Integration
    how: _HowIntegrated

    @classmethod
    def taken(cls, how: _HowIntegrated) -> Self:
        """The integral of a band with no limit."""
        return cls(how.up_to(None), how)

    def up_to(self, integration_limit: float | None) -> Integration:
        """The same reading of the band, stopped at the limit of the caller.

        :param integration_limit: Passed to :func:`integrate`; ``None`` for the
            integral as it is.
        """
        if integration_limit is None:
            return self.integration
        return self.how.up_to(integration_limit).met_as(self.integration)


def _ends_in_digital_silence(
    record: _BandRecord, integration: Integration, reading: Verdict, setup: _BandSetup
) -> bool:
    """Whether what follows the point a band met its noise at is digital silence.

    Mostly (:func:`digital_silence`), in a record that holds one decay or
    separate arrivals: no noise floor is that.

    :param record: The record and the band.
    :param integration: Its integral, truncated at that point, with no
        integration limit.
    :param reading: What the broadband response says of the record.
    :param setup: Where the integral starts.
    """
    if reading.kind not in {"decay", "arrivals"}:
        return False
    # A line drawn again through a slower part of the decay says nothing of
    # arrivals: the question is asked where the first line meets the noise.
    met = (
        integration.stop
        if integration.first_crossing is None
        else integration.first_crossing
    )
    return digital_silence(
        record.x, record.x[max(met - setup.lead, record.onset.start) :]
    )


def _past_its_own_level(
    record: _BandRecord,
    read: _IntegralOfBand,
    squared: SquaredBand,
    *,
    silence: bool,
) -> _IntegralOfBand:
    """The integral of a band whose line met its own decay and not a noise.

    Integrated again to its last sample with nothing taken off, and the line
    drawn down to there (:func:`integrate`). A band read to a stop its reference
    sets can end in its own decay, which the noise read on its last tenth is
    then (:func:`_over_its_background`); one of a record that ends over its
    background has to be shown to (:func:`_own_level`). Where digital silence
    follows the record its band is read as recorded, and the level its line met is
    noted instead (:func:`_level_before_silence`).

    :param record: The record and the band.
    :param read: Its integral, truncated at the noise of its last tenth.
    :param squared: The squared band signal.
    :param silence: As for :func:`_integrated_band`.
    :return: That integral, or ``read`` where the band met its noise,
        offers no line down to its last sample, or is of a record that digital
        silence follows, with what its line met noted, or what it can have
        (:attr:`Integration.can_be_own`).
    """
    own: OwnLevel = ""
    integration, reading = read.integration, squared.verdict
    if record.stopped_short:
        can_be_own = (
            reading.kind in {"decay", "arrivals"}
            and integration.seen
            and _over_its_background(record, integration)
        )
        read = read._replace(integration=replace(integration, can_be_own=can_be_own))
        unmet = can_be_own and reading.kind == "decay"
    elif silence:
        met = _level_before_silence(record, integration, squared)
        return read._replace(integration=integration.before_silence(met))
    else:
        if _can_be_its_own(record, integration, reading):
            own = _own_level(record, integration, reading, squared.q, squared.span.stop)
            read = read._replace(integration=replace(integration, can_be_own=True))
        unmet = own != ""
    if not unmet:
        return read
    drawn = _IntegralOfBand.taken(_HowIntegrated(squared, unmet=True))
    if drawn.integration.seen:
        return read
    return drawn._replace(integration=replace(drawn.integration, unmet=own))


@dataclass(frozen=True)
class _BandCurves:
    """What is read of a band sample by sample, beside its backward integral.

    :ivar integration: The backward integral, its truncation level raised to
        what the band holds of the later sounds of a record that sounds again.
    :ivar early: The curve the early decay time reads; ``None`` where the
        early curves are not asked for.
    :ivar energies: The curve the energy ratios read; ``None`` where they are
        not asked for.
    :ivar meeting: The sample at which a band with no decay line is shown to
        lie in its noise (:func:`_lies_in_its_noise`), or ``None``.
    :ivar less_noise: ``energies`` less the noise that was not taken off them
        (:attr:`BandDecay.less_noise`), or ``None``.
    """

    integration: Integration
    early: EarlyCurve | None = None
    energies: EarlyCurve | None = None
    meeting: int | None = None
    less_noise: EarlyCurve | None = None


def _band_curves(
    record: _BandRecord,
    setup: _BandSetup,
    integration: Integration,
    reading: Verdict,
    *,
    early: bool,
    recorded: bool,
) -> _BandCurves:
    """The early curves of a band, and what its own samples say of its noise.

    :param record: The record and the band.
    :param setup: Where its integral starts and where it is read to end.
    :param integration: The backward integral of the band.
    :param reading: What the broadband response says of the record; one decay
        for a band integrated whole.
    :param early: Whether the early curves are asked for.
    :param recorded: Whether its energies are those of the samples it holds
        (:attr:`BandDecay.recorded`).
    """
    candidate = (
        reading.kind == "decay"
        and not integration.whole
        and not recorded
        and integration.meeting is not None
    )
    if not (early or reading.kind == "resounds" or candidate):
        return _BandCurves(integration)
    increments, centre = record.increments(setup, centred=early)
    # Up to where the record is read to end: past it lies the edit.
    read = increments[: setup.ends]
    meeting = _lies_in_its_noise(record, integration, read) if candidate else None
    later = 0.0
    if reading.kind == "resounds":
        later = record.later_energy(increments, integration, reading)
        held = _ratio_db(later, float(integration.energy[0]))
        integration = replace(
            integration, truncation_level=max(integration.truncation_level, held)
        )
    if centre is None:
        return _BandCurves(integration, meeting=meeting)
    curve, energies, less_noise = _early_curves(
        record,
        read,
        centre[: setup.ends],
        integration,
        recorded=recorded,
        kind=reading.kind,
    )
    floor = _early_floor(curve, integration, record, reading, later)
    if recorded and record.given.ends_over_its_background:
        # What a window ends at over the background before the direct sound can
        # be a later sound: its early decay keeps clear of it as that of a band
        # with no decay line does.
        floor = max(floor, curve.last_tenth_level)
    if meeting is not None:
        energies = _buried_curve(
            increments, centre, record.fs, record.onset, integration.noise, meeting
        )
    kernel = record.kernel(setup)
    cuts = None
    if kernel is not None:
        cuts = record.source.band(kernel).cuts(read.size)
    return _BandCurves(
        integration,
        replace(curve, floor=floor, cuts=cuts),
        energies,
        meeting,
        less_noise,
    )


def tail_outweighs(
    curve: EarlyCurve,
    integration: Integration,
    kind: VerdictKind,
    *,
    stopped_short: bool,
) -> bool:
    """Whether the tail a band is given outweighs what the band holds.

    Asked of the early curve with its tail, truncated less than
    :data:`_TAIL_READ_BELOW_DB` under its energy, in a band of a record that holds
    one decay (:attr:`BandDecay.kind`): its line was fitted 10 dB over a noise it
    met or over the level of the last tenth of the record. A band read to a stop its
    reference sets with no noise met has its line drawn down to that stop
    (:func:`integrate`): its tail continues the whole decay it holds, and is kept.

    :param curve: That curve.
    :param integration: The backward integral of the band.
    :param kind: What the integral was read as.
    :param stopped_short: Whether the band is read to a stop its reference sets.
    :return: Whether its energies are to be read without that tail.
    """
    if kind != "decay" or (stopped_short and not integration.seen):
        return False
    return bool(settled(curve.truncation_level) > -_TAIL_READ_BELOW_DB)


def _early_curves(
    record: _BandRecord,
    increments: NDArray[np.float64],
    centre: NDArray[np.float64],
    integration: Integration,
    *,
    recorded: bool,
    kind: VerdictKind,
) -> tuple[EarlyCurve, EarlyCurve, EarlyCurve | None]:
    """The early curve the early decay time reads, and the one the energies read.

    A band whose tail outweighs what it holds (:func:`tail_outweighs`) has its
    energies read from the same curve without that tail. Where its line had not met
    the noise either, nothing was taken off them, and a third curve says what they would
    be if the level of the last tenth of the band were its noise: that power
    taken off every sample up to the same end (:func:`_buried_curve`). No
    measure reads it.

    :param record: The record and the band.
    :param increments: The increments of the early curve.
    :param centre: The increments of the centre time
        (:func:`centre_increments`).
    :param integration: The backward integral of the band.
    :param recorded: Whether its energies are those of the samples it holds
        (:attr:`BandDecay.recorded`).
    :param kind: What the integral of the band was read as (:attr:`Verdict.kind`).
    :return: Both curves, and the third or ``None``.
    """
    fs, onset = record.fs, record.onset
    curve = early_curve(increments, fs, onset, integration, centre=centre)
    if integration.whole:
        curve = _whole_early_curve(curve, record.centred, fs, record.bank, record.index)
        return curve, curve, None
    if not recorded:
        if not tail_outweighs(
            curve, integration, kind, stopped_short=record.stopped_short
        ):
            return curve, curve, None
        # Under 15 dB of decay the tail would outweigh what was measured.
        energies = early_curve(
            increments, fs, onset, integration, centre=centre, tail=False
        )
        noise = integration.ends_at
        if integration.seen or math.isnan(noise) or noise <= 0.0:
            return curve, energies, None
        return (
            curve,
            energies,
            _buried_curve(increments, centre, fs, onset, noise, energies.stop),
        )
    energies = _recorded_curve(increments, fs, onset, centre=centre)
    if integration.seen:
        # Truncated at the end of a window the curve falls too soon;
        # the early decay time reads the samples instead, kept as far
        # from their end as from the tail the line would have added.
        curve = _kept_clear_of_tail(energies, curve)
    return curve, energies, None


def _early_floor(
    curve: EarlyCurve,
    integration: Integration,
    record: _BandRecord,
    reading: Verdict,
    later: float,
) -> float:
    """The level under its whole energy an early curve is kept clear of, in dB.

    :param curve: The early curve.
    :param integration: The backward integral of the band.
    :param record: The record and the band.
    :param reading: What the broadband response says of the record; one decay
        for a band integrated whole.
    :param later: Energy the band holds of the later sounds of the record
        (:func:`_later_energy`).
    :return: The :attr:`EarlyCurve.floor`.
    """
    floor, kind = curve.floor, reading.kind
    total = float(curve.energy[0])
    # Stopped at an integration limit, a sound that stops
    # later lacks nothing of the curve.
    if kind != "decay" and not (kind == "stopped" and integration.limited):
        floor = max(floor, reading.level)
    if kind == "resounds":
        floor = max(floor, _ratio_db(later, total), _level_on_curve(integration, curve))
    if math.isnan(integration.sounds_again):
        return floor
    again = record.onset.index + round(integration.sounds_again * record.fs)
    again -= curve.start
    if 0 <= again < curve.energy.size:
        floor = max(floor, _ratio_db(float(curve.energy[again]), total))
    return floor


def _level_on_curve(integration: Integration, curve: EarlyCurve) -> float:
    """The truncation level of a band, under the whole energy of its early curve.

    :attr:`Integration.truncation_level` is under the energy of the backward
    integral, which starts before the early curve where a filter rings ahead
    of the direct sound and holds that ringing. The early decay time is read
    from levels under the energy of its own curve, and what it keeps clear
    of is taken there too.

    :param integration: The backward integral of the band.
    :param curve: The early curve of the same band.
    :return: The level in dB; an infinite one as it is.
    """
    level = integration.truncation_level
    total = float(curve.energy[0])
    if not math.isfinite(level) or holds_no_energy(total):
        return level
    return level + 10.0 * math.log10(float(integration.energy[0]) / total)


def _later_energy(
    increments: NDArray[np.float64],
    fs: float,
    spans: tuple[tuple[int, int], ...],
    noise: float,
    *,
    continued: tuple[float, float, int] = (0.0, _NAN, 0),
) -> float:
    """Energy one band holds of the sounds that follow the decay of a record.

    The sum of the increments of the early curve over the samples of the
    later sounds (:attr:`Verdict.spans`), each sample counted once where two
    of them lie less than a smoothing window apart, less the noise power
    taken off them and less what the band's own decay, continued, holds
    there (:func:`_continued_decay`): a decay time that keeps 10 dB clear of
    it reads a curve that is the same whether the later sounds belong to the
    response or not.

    ISO 3382-1:2009, 5.3.3 gives that level for an integral that adds
    nothing for what follows its starting point: "For a maximum
    underestimation of 5 %, the level of the background noise must be at
    least the evaluation range plus 15 dB below the maximum of the impulse
    response. For instance, for the determination of T30, the level of the
    background noise must be at least 45 dB below the maximum." Holding the
    later sounds of a band to the level the standard gives for a background
    is this library's reading: they are what the integral lacks if they
    belong to the response. The 35 dB of T20 and the 45 dB of T30 are also
    the levels 5.3.2 asks of the source.

    :param increments: The increments of the early curve of the band, one
        per sample of the record, up to its stop where its reference sets one
        (:func:`recorded_stops`).
    :param fs: Sample rate in Hz.
    :param spans: ``(first, last)`` samples of each later sound. One that
        starts past the stop of the band holds nothing of it. For a band read
        as the record cut at its first later sound, one span from the cut to
        where the band ends.
    :param noise: Noise power taken off each sample.
    :param continued: The power of the band's own decay where the later
        sound starts, its rate in 1/s and the sample of the record it starts
        at (:attr:`Integration.continued_power`); a power of zero leaves
        nothing to take off.
    :return: The energy, zero where the noise and the band's own decay are
        more than they hold.
    """
    power, constant, resume = continued
    after = _backward_sum(np.concatenate((increments, [0.0])), fs)
    held = 0.0
    end = 0
    for begins, last in spans:
        first = min(max(begins, end), increments.size)
        end = min(max(last, first), increments.size)
        held += float(after[first] - after[end]) - noise * (end - first) / fs
        if power > 0.0:
            held -= (
                power
                / constant
                * (
                    math.exp(-constant * max(first - resume, 0) / fs)
                    - math.exp(-constant * max(end - resume, 0) / fs)
                )
            )
    return max(held, 0.0)
