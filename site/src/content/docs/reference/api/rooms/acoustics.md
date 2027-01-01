---
title: "room.acoustics"
description: "Room acoustic parameters from impulse responses per ISO 3382-1:2009 (performance spaces) and ISO 3382-2:2008 (ordinary rooms)."
sidebar:
  label: "acoustics"
---

Room acoustic parameters from impulse responses per ISO 3382-1:2009
(performance spaces) and ISO 3382-2:2008 (ordinary rooms).

The measured impulse response (acquired e.g. with the swept-sine or MLS
front end of [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response), ISO 18233) is analysed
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
analysis stays available (`decay_filtering="forward"`). A response that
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
$\xi = 1000\,(1 - r^2)$ its Equation (B.3); values above 10 % and 10 ‰
flag a decay curve that is far from a straight line. A decay time is not flagged
valid on a line that leaves more than 300 ‰, a level of this library: T20 and T30
wherever it does, EDT where it is over twice the T20 of its band as well. Nor
are the times of one band that no decay can have together: an EDT over three
times its T20, and a T20 over 1.25 times its T30 by more than the scatter of
the two.

Neither standard prints a worked example of the analysis. It is anchored in
closed form (a damped mode at the centre of a band, a pair of impulses, an
exponential decay) and on a measured response with published results.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## decay_curve

```python
decay_curve(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    band: float | None = None,
    fraction: int | np.integer[Any] = 1,
    *,
    quantity: Literal['reverberation', 'early_decay'] = 'reverberation',
    decay_filtering: Literal['time_reversed', 'forward'] = 'time_reversed',
    onset_time_s: float | None = None,
    zero_phase: bool | None = None,
) -> DecayCurve
```

Decay curve of an impulse response.

The curve a decay time of [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) is read from, so that
what is drawn and what is reported agree. They part in one case: a band whose
background falls at once while the record runs and that does not show it is read
there to the fall the other bands show, and this function reads one band alone.

`quantity="reverberation"` is the backward integral of the squared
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

`quantity="early_decay"` is the curve of the response windowed before
it is filtered (A.3.4, A.3.5): at each time, the energy the band filter
delivers when it is fed the broadband response from that time on, with
the same truncation and tail. Where at least 16 zeros follow the record,
a band truncated at a level that is not its background
([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)), such as the end of a window laid over its
decay, is the energy of the samples it holds instead: the curve runs to
the last sample, nothing taken out and nothing added, and its
`truncation_level` is that of the tail the early curve would have been
given, re the energy of the samples it holds, which the early decay time
is read clear of. In a record that ends over the background it holds before
its direct sound it is the higher of that and of what the band holds from the
start of its last tenth on. It starts 1 ms before the direct sound.

A band that shows no decay line is returned whole. What
[`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) says of such a band is not repeated here, but for
one in a record that ends over the background it holds before its direct
sound: its curve holds the level the record ends at, and a warning says so.
Where digital silence follows the record, that warning is given of the
broadband response alone, and the filtered bands told of are one that rises to
the level it ends at and is kept as recorded, one whose decay line met that
level, and one read up to a background it met inside the record. Its
`truncation_level` is plus infinity on the reverberation curve, and on
the early curve too for a steady sound that stops. On any other early
curve it is the level under which that curve holds what the record ends
on: that of what the band holds from the start of its last tenth on, and
that of the last arrival alone, 0 dB for a single impulse, in a response
that ends in separate arrivals ([`DecayCurve`](/reference/api/rooms/acoustics/#decaycurve)).

A band shown to hold a later sound of its record is read as the record
cut before that sound reads it ([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)): its curve ends
no later than that sound starts, and its `truncation_level` is at least
the level of what the band holds from there on. So is one that rises to the
level it ends at in a record that ends over its background, at the lowest
stretch it holds before. A warning says what was left out.

Time zero is the start of the direct sound (A.2.1), found on the
broadband response (A.3.4).

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Measured impulse response (1D), e.g. from [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) (ISO 18233). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples and then cancels: the curve is normalised to 0 dB at its start, so a factor on the record moves neither the levels nor the decay times read off them. An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference, as [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) returns it, is read band by band only as far as its recording holds what the reference played in that band, and its broadband response only as far as the recording runs after the reference (ISO 18233:2006, B.2 and B.5); hand the result itself. An array, a slice or a file is read as any measured response, on into the tail of the deconvolution where no band shows its noise fall at once: a cut at `len(recorded) - len(reference) + 1` is right only where the silence after the sweep holds the whole decay. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `band` | Optional band centre frequency in Hz. When given, the curve is that of the matching IEC 61260 fractional-octave band; when None the broadband response is integrated directly. |
| `fraction` | Bandwidth fraction of the band filter (1 = octave, 3 = one-third octave). Only used when `band` is not None. |
| `quantity` | Which curve: `"reverberation"`, the backward integral T20 and T30 are read from, or `"early_decay"`, the curve the early decay time is read from. |
| `decay_filtering` | How the band is filtered for the reverberation curve: `"time_reversed"`, one pass of the filter over the response reversed in time (ISO 3382-1:2009, 4.2.2.3; ISO 3382-2:2008, 7.3 NOTE), or `"forward"`, the traditional analysis. The early curve takes from it only where it is truncated. Only used when `band` is not None. |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of the record. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. |
| `zero_phase` | Deprecated since 4.2.0 and removed in 5.0.0. It no longer has an effect: any value given raises a `DeprecationWarning` and the analysis is the one `decay_filtering` names. Up to 4.1.0, True filtered each band forward and backward, which is not the time-reversed filtering of ISO 3382-2:2008, 7.3 NOTE (one pass over the time-inverted response) and does not earn its B T > 4. `phonometry.filters.OctaveFilterBank.filter` still filters forward and backward with `zero_phase=True`. |

**Returns:** A [`DecayCurve`](/reference/api/rooms/acoustics/#decaycurve) with `times` in seconds from the direct sound and `levels` in dB (0 dB at the first sample), up to the noise truncation point, read by name, with [`DecayCurve.plot`](/reference/api/rooms/acoustics/#decaycurveplot).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `band`, `fraction` or `onset_time_s` is not a single number, or `quantity` or `decay_filtering` is not a text. |
| ValueError | if the response is not one-dimensional or is silent, `band` or `fraction` is not positive, the band has no filter below the Nyquist frequency, `quantity` or `decay_filtering` is not one of its options, or `onset_time_s` falls outside the record. |

**Warns**

| Warning | When |
| :--- | :--- |
| RoomAcousticsWarning | when the start of the direct sound was searched for and the maximum of the response is less than 35 dB above the noise before it; when the record holds no background before its direct sound and an offset was taken off it that would move the energy of a band by more than 0.5 dB; when the record ends under the background its decay met, faded out or gated, with where the band is read to end (ISO 3382-1:2009, 4.2.2.3); when the band is read as the record cut before a later sound, or before it rises to the level it ends at, with what was left out; when it shows no decay line in a record that ends over the background it holds before its direct sound (4.2.2.3), or, with digital silence after that record, rises to the level it ends at, has a decay line that met it or is read up to a background it met before; when the early decay curve is more of the cuts of the window than of the response, so that [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads no early decay time from it (A.3.4): the curve is returned as it is. |
| DeprecationWarning | when `zero_phase` is given. |

## DECAY_CURVE_QUANTITIES

*Constant* (`tuple`).

```python
DECAY_CURVE_QUANTITIES = ('reverberation', 'early_decay')
```

## DECAY_FILTERINGS

*Constant* (`tuple`).

```python
DECAY_FILTERINGS = ('time_reversed', 'forward')
```

## decay_time

```python
decay_time(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    *,
    evaluation_range: tuple[float, float] = (-5.0, -25.0),
    integration_limit: float | None = None,
    decay_filtering: Literal['time_reversed', 'forward'] = 'time_reversed',
    onset_time_s: float | None = None,
) -> DecayTimeResult
```

Decay time of an impulse response over any evaluation range.

The reverberation time of [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) for the ranges other
standards evaluate: the 5 dB to 15 dB of a structural reverberation time
(ISO 10848-1:2017, 7.3.4), the -5 dB to -20 dB of a scattering
measurement (ISO 17497-1:2004, 7.5), the first 10 dB or 15 dB of a decay.
`(-5.0, -25.0)` is T20, `(-5.0, -35.0)` T30 and `(0.0, -10.0)` the
early decay time, and each returns what [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) does.

A range that starts below 0 dB is fitted on the backward integral of the
squared band signal (ISO 3382-1:2009, 5.3.3), from the first sample at or
below its upper level to the first at or below its lower level. A range
that starts at 0 dB is fitted on the curve of the response windowed
before it is filtered (A.3.5), from the start of the direct sound to the
first sample at or below its lower level, as the early decay time is
(A.2.2). The time is extrapolated to a 60 dB decay in both cases. A
response that holds no decay to read is read as [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)
reads it: no decay time where it holds none, and none within 10 dB of
what a later sound holds or of the decay a record that stops lacks. A
band shown to hold a later sound, or to rise to the level its record ends at
over its background, is read as the record cut before it, up to
`integration_limit` where one is given.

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

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Measured impulse response (1D). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples and then cancels. An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference, as [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) returns it, is read band by band only as far as its recording holds what the reference played in that band, and its broadband response only as far as the recording runs after the reference (ISO 18233:2006, B.2 and B.5); hand the result itself. An array, a slice or a file is read as any measured response, on into the tail of the deconvolution where no band shows its noise fall at once: a cut at `len(recorded) - len(reference) + 1` is right only where the silence after the sweep holds the whole decay. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default octave bands 125 Hz to 4 kHz. `None` analyses the broadband response as a single band (`frequencies` is then `None`). |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). Default 1. |
| `evaluation_range` | The two levels the fit starts and ends at, in dB re the start of the decay curve, the higher one first as the standards print a range: `(-5.0, -25.0)` by default. The first is 0 dB or below and the second below the first. |
| `integration_limit` | Level, in dB below the fitted decay line at the start of the direct sound, at which the backward integration stops with no tail added; negative and below the lower level of `evaluation_range`. On a decay of two slopes the level is counted from the line of the first slope at the direct sound, and the integration stops where the later of the two lines falls to it; a limit the band reaches only under its noise leaves the truncation to the noise. What the band met, a noise or its own decay, is told with no limit, and the limit then stops that reading of it. `None` (default) truncates at the noise and compensates the tail (ISO 3382-1:2009, 5.3.3). A response that ends in separate arrivals is integrated whole with or without it, as [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) says: there is no decay line to stop under. |
| `decay_filtering` | How each band is filtered: `"time_reversed"` (default), one pass of the filter over the response reversed in time (ISO 3382-1:2009, 4.2.2.3; ISO 10848-1:2017, 7.3.5), or `"forward"`, the traditional analysis, reliable for B T > 16. The time-reversed analysis is reliable for B T > 4 over a range that starts at -5 dB or below and spans 20 dB or more, and in bands no wider than a one-third octave over one that starts at -5 dB or below and spans 10 dB or more; over any other range it needs B T > 16 as well (see [`DecayTimeResult.valid`](/reference/api/rooms/acoustics/#decaytimeresultvalid)). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of the record. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. |

**Returns:** [`DecayTimeResult`](/reference/api/rooms/acoustics/#decaytimeresult) with one entry per band; its `early_decay_span` is set for a range that starts at 0 dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `integration_limit` or `onset_time_s` is not a single number, `evaluation_range` is not a pair of numbers, or `decay_filtering` is not a text. |
| ValueError | if the response is not one-dimensional or is silent, `limits` leaves no band below the Nyquist frequency, `evaluation_range` does not run downwards from 0 dB or below, `integration_limit` is not below it, `decay_filtering` is not one of its options, or `onset_time_s` falls outside the record. |

**Warns**

| Warning | When |
| :--- | :--- |
| RoomAcousticsWarning | when the start of the direct sound was searched for and the maximum of the response is less than 35 dB above the noise before it; when the record holds no background before its direct sound and an offset was taken off it that would move the energy of a band by more than 0.5 dB; when a band cannot resolve its decay time over a range that starts below 0 dB (ISO 3382-2:2008, 7.3); when the response holds no decay to read, with the cause, or a band's own range, or the T20 and T30 ranges, holds a steady sound that stops, as [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads them; when a band is shown to hold a later sound, or to rise to the level its record ends at over its background, and is read as the record cut before it reads it; when digital silence follows a record that ends over its background, and a band rises to the level it ends at, has a decay line that met it or is read up to a background it met before, with an integration limit or none; when the record ends under the background its decay met, with where every band is read to end; for a response deconvolved from a recording, when its broadband decay time or every band's is not read, as [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) warns; when the time over a range that starts at 0 dB is withheld (NaN) because the cut at the start of the window delivers more than half of what the band holds of the response, or the cut at each sample of most of its span more than half of what the band holds from there on (ISO 3382-1:2009, A.3.4). |

## DECAY_UNCERTAINTY_COEFFICIENTS

*Constant* (`mapping`).

```python
DECAY_UNCERTAINTY_COEFFICIENTS = {20.0: (0.88, 1.9), 30.0: (0.55, 1.52)}
```

## DecayCurve

```python
DecayCurve(
    times: NDArray[np.float64],
    levels: NDArray[np.float64],
    band: float | None = None,
    *,
    quantity: Literal['reverberation', 'early_decay'] = 'reverberation',
    truncation_level: float = -inf,
)
```

Decay curve of an impulse response, from one of its two integrals.

`times` holds the sample times in seconds from the start of the direct
sound and `levels` the decay levels in dB, 0 dB at the first sample, up
to the noise truncation point (ISO 3382-1:2009, 5.3.3). `band` is the
octave/third-octave band centre in Hz, or `None` for a broadband decay.
The curve is read by name, `curve.times` and `curve.levels`, like every
other record: it does not unpack as the `(time, level)` pair
[`decay_curve`](/reference/api/rooms/acoustics/#decay_curve) returned before it.

`quantity` says which curve it is. `"reverberation"` is the backward
integral of the squared band signal, which T20 and T30 are read from. For
a band analysed with the time-reversal technique it starts before the
direct sound, at a negative time, because the filter rings before the
sound there, and its 0 dB is the whole energy of the band (Clause 6: "the
steady state level is the total level of the integrated impulse
response"). `"early_decay"` is the curve of the response windowed
before it is filtered (A.3.5), which the early decay time is read from;
it starts 1 ms before the direct sound.

`truncation_level` is the level, in dB re the first sample, of the tail
the integration was compensated with (5.3.3, the C of Equation (3)). A
decay range that reaches within 10 dB of it is extrapolation and is not
evaluated. `-inf`, the default, says nothing was added. The early curve
of a band that a window cut before its background ([`decay_curve`](/reference/api/rooms/acoustics/#decay_curve))
adds nothing either, and holds the level of the tail it would otherwise
have been given, re the energy of the samples it holds, under which no
range is read; where its record ends over the background it holds before the
direct sound, the level of what the curve holds from the start of its last
tenth on if that is higher. On the
reverberation curve `+inf` says no decay line could be fitted, so no
range is evaluated; the early curve of such a response, unless it ends
in separate arrivals, is the whole of what was recorded, with nothing
added, and holds the level of what it holds from the start of the last
tenth of the record on, where the library measures the noise of 5.3.3:
nothing told a decay from what the record ends on. Where the response holds no decay to
read ([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)), the level is the one its verdict sets on
both curves: `+inf` for a steady sound that stops or separate
arrivals, and for a sound that stops above its background or sounds
again after its decay, the higher of the tail and the level of the decay
it lacks or of the energy the later sound holds, and `+inf` in a band
that shows no decay line before the later sound; in a band read as the
record cut before a later sound, the higher of the level that record gives
and of what the band holds after the cut. A response
that ends in separate arrivals, with digital silence between them, is
integrated whole and nothing is added to it; on its reverberation curve
the level is `+inf` where no decay line could be fitted, as for a
single impulse, and where one could, the higher of that of the last
arrival alone and, if the line stays above the noise of the last tenth
to the end, that of the tail it would add past the end of the record,
or, if it meets that noise inside the record, that of what the band
holds from the start of its last tenth on; on its early curve it is that of the last arrival
alone, 0 dB for a single impulse, so that no range is read under the
point where the arrivals stop.

**Attributes**

| Name | Description |
| :--- | :--- |
| `quantity` | Which curve it is: `"reverberation"`, the backward integral of the squared band signal, or `"early_decay"`, the curve of the response windowed before it is filtered. |

### DecayCurve.plot()

```python
DecayCurve.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the decay curve with optional straight T-fit overlays.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`. Pass `fits=False` to omit the
EDT/T20/T30 fit lines.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## DecayTimeResult

```python
DecayTimeResult(
    frequencies: NDArray[np.float64] | None,
    times: NDArray[np.float64],
    *,
    evaluation_range: tuple[float, float],
    dynamic_range: NDArray[np.float64],
    truncation_level: NDArray[np.float64],
    bandwidth: NDArray[np.float64],
    nonlinearity: NDArray[np.float64],
    decay_filtering: Literal['time_reversed', 'forward'] = 'time_reversed',
    early_decay_span: NDArray[np.float64] | None = None,
    decay_range: NDArray[np.float64] | None = None,
    decay_range_is_lower_bound: NDArray[np.bool_] | None = None,
)
```

Per-band decay times over one evaluation range of the decay curve.

All arrays have one entry per analysis band (`frequencies` holds the
exact band centre frequencies; it is `None` for a broadband analysis,
in which case the arrays have length 1). `times` are the decay times in
seconds, extrapolated to a 60 dB decay, of the least-squares line over
`evaluation_range`, the two levels in dB the fit starts and ends at, the
higher one first as the standards print a range, `(-5.0, -25.0)`; NaN
where the range could not be evaluated.

`dynamic_range` is the peak-to-noise-floor distance of the squared band
impulse response in dB, `decay_range` how far the curve the range was
read from starts over the background noise of the band, in dB, as
[`RoomAcousticsResult`](/reference/api/rooms/acoustics/#roomacousticsresult) gives it for the two curves, NaN where the
curve carries no tail, and `decay_range_is_lower_bound` whether the record
ends before the band is seen to meet that noise, so that the range is at
least the one given where the record ends within the decay, and an estimate
of few values where it ends just past the point at which the band meets its
noise ([`RoomAcousticsResult`](/reference/api/rooms/acoustics/#roomacousticsresult)).
`truncation_level` is the level in dB re the start
of the decay curve of the tail the integration was compensated with,
`bandwidth` the bandwidth of each band in Hz (`inf` for a broadband
analysis) and `nonlinearity` the parameter 1000 (1 - r²) of
ISO 3382-2:2008, Equation (B.3), in permille. `truncation_level` is
`-inf` where nothing was added: the integration stopped at an
integration limit, or the range starts at 0 dB and no decay line could
be fitted, the early curve being then the whole of what was recorded.
For a range that starts below 0 dB it is `+inf` where no decay line
could be fitted. A response that ends in separate arrivals is integrated
whole, as [`RoomAcousticsResult`](/reference/api/rooms/acoustics/#roomacousticsresult) says, and its level is the one
under which its curve holds no more decay; for a range that starts at
0 dB, the level of its last arrival alone, 0 dB for a single impulse.

`early_decay_span` is the time, in seconds from the start of the direct
sound, the early curve takes to fall to the lower level of a range that
starts at 0 dB, which `valid` judges such a range on; it is `None`
for a range that starts below 0 dB.

**Attributes**

| Name | Description |
| :--- | :--- |
| `decay_filtering` | The analysis the times come from: `"time_reversed"`, one pass of the filter over the response reversed in time, or `"forward"`, the traditional analysis. |

### DecayTimeResult.valid

*property*

Per band, whether the decay time can be relied on.

The value could be evaluated, the range suffices and the band
can resolve the decay (ISO 3382-2:2008, 7.3). For a range that starts
below 0 dB, `bandwidth` times the decay time exceeds 16 for the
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
decay time of [`RoomAcousticsResult`](/reference/api/rooms/acoustics/#roomacousticsresult) is: the product is taken
with the decay time of a straight decay that falls to the lower level
in `early_decay_span`, which is the span times 60 dB over the depth
of that level, and must exceed 16, so that `(0.0, -10.0)` carries
the verdict of `edt_valid` but for its comparison with T20, which a
result of one range cannot make. A result built without
`early_decay_span` is judged there on the decay time itself.

The decay range asked for is the larger of 35 dB and
10 dB + L + max(0, 10 lg(P/(B T))) dB, with L the depth of the lower
level of the range and B T the product of bandwidth and decay time:
10 dB + L is the 35 dB of T20 and the 45 dB of T30 of
ISO 3382-1:2009, 5.3.2, and 20 dB for the early decay time.
P = 100 (30/D)^2.26 for a range of D dB: 100 for the 30 dB of T30,
250 for the 20 dB of T20, 479 for 15 dB and 1197 for 10 dB, the first
two measured ([`RoomAcousticsResult.t20_valid`](/reference/api/rooms/acoustics/#roomacousticsresultt20_valid)). A shallow range
is so asked for more than 35 dB only at a product well under its P:
`(-5.0, -15.0)` under 120 and `(0.0, -10.0)` under 38. A band whose `decay_range`
is NaN, or a result built without it, is judged on its dynamic range:
46 dB for the range of T20, 54 dB for that of T30 and 35 dB for that
of the early decay time, and for another range the depth of its lower
level plus the 21 dB that T20 has, or plus the 25 dB of the early
decay time when it starts at 0 dB.

The ranges of T20 and T30 are also asked for a line that leaves no more
than 300 permille of `nonlinearity`, as `t20_valid` and
`t30_valid` do; no other range is. Those two and `edt_valid` also
hold the decay times of a band to each other, and a result of one range
has nothing to compare it with: a time that is valid here may not be
there.

## filter_bandwidth

```python
filter_bandwidth(
    center: float | np.floating[Any] | np.integer[Any],
    fraction: int | np.integer[Any] = 1,
) -> float

filter_bandwidth(
    center: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    fraction: int | np.integer[Any] = 1,
) -> NDArray[np.float64]

filter_bandwidth(
    center: NumericArrayLike,
    fraction: int | np.integer[Any] = 1,
) -> float | NDArray[np.float64]
```

Bandwidth of a fractional-octave filter (ISO 3382-1:2009, 7.1).

The `B` of Equations (4) to (6), as the clause prints it: 0.71 times
the mid-band frequency for an octave filter and 0.23 times it for a
one-third-octave one. See [`FILTER_BANDWIDTH_FRACTION`](/reference/api/rooms/acoustics/#filter_bandwidth_fraction) for how
those two figures sit against the exact IEC 61260 band edges.

**Parameters**

| Name | Description |
| :--- | :--- |
| `center` | Mid-band frequency, in Hz. |
| `fraction` | Bandwidth fraction: 1 for an octave filter, 3 for a one-third-octave one. |

**Returns:** The bandwidth in Hz, in the shape of `center`; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `fraction` is not one the clause prints a coefficient for, or a centre frequency is not positive and finite. |
| TypeError | if `center` holds a text or a value that is not a real number, or `fraction` is not a single number. |

## FILTER_BANDWIDTH_FRACTION

*Constant* (`mapping`).

```python
FILTER_BANDWIDTH_FRACTION = {1: 0.71, 3: 0.23}
```

## INTEGRATED_RESPONSE_DECAYS

*Constant* (`int`).

```python
INTEGRATED_RESPONSE_DECAYS = 10
```

## MIN_BANDWIDTH_TIME_PRODUCT

*Constant* (`float`).

```python
MIN_BANDWIDTH_TIME_PRODUCT = 16.0
```

## MIN_DETECTOR_MULTIPLE

*Constant* (`float`).

```python
MIN_DETECTOR_MULTIPLE = 2.0
```

## min_reliable_reverberation_time

```python
min_reliable_reverberation_time(
    bandwidth: float | np.floating[Any] | np.integer[Any],
    detector_time: float = 0.0,
    *,
    time_reversed: bool = False,
) -> float

min_reliable_reverberation_time(
    bandwidth: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    detector_time: float = 0.0,
    *,
    time_reversed: bool = False,
) -> NDArray[np.float64]

min_reliable_reverberation_time(
    bandwidth: NumericArrayLike,
    detector_time: float = 0.0,
    *,
    time_reversed: bool = False,
) -> float | NDArray[np.float64]
```

Shortest decay time an analysis can be trusted with (7.3).

ISO 3382-1:2009, Equations (6) and (7) put two lower limits on a
reverberation time measured by traditional forward analysis, and both
are normative:

$$
B T > 16, \qquad T > 2\, T_\mathrm{det}
$$

The first is the filter's: a band of width `B` cannot resolve a decay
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

$$
B T > 4, \qquad T > T_\mathrm{det} / 4
$$

`time_reversed=True` returns that bound, which is the one that holds
for the decay times of [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) with its
default `decay_filtering="time_reversed"`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `bandwidth` | Bandwidth of the analysis filter, in Hz; [`filter_bandwidth`](/reference/api/rooms/acoustics/#filter_bandwidth) gives the clause's own figure for it. |
| `detector_time` | Reverberation time of the averaging detector, in seconds. Zero, the default, for an analysis with no detector. |
| `time_reversed` | Return the limit of the time-reversal technique (ISO 3382-2:2008, 7.3 NOTE) and not that of the traditional forward analysis. |

**Returns:** The exclusive lower bound on a reliable reverberation time, in seconds, of the shape of `bandwidth`; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a bandwidth is not positive and finite, or the detector time is not a finite time of zero seconds or more. |
| TypeError | if `detector_time` is not a single number, or `bandwidth` holds a text or a value that is not a real number. |

## reverberation_time_standard_deviation

```python
reverberation_time_standard_deviation(
    reverberation_time: NumericArrayLike,
    bandwidth: NumericArrayLike,
    *,
    evaluation_range: float = 30.0,
    decays: NumericArrayLike = 10,
    positions: NumericArrayLike = 1,
) -> float | NDArray[np.float64]
```

Standard deviation of a measured reverberation time (7.1).

ISO 3382-1:2009, Equations (4) and (5):

$$
\sigma(T_{20}) = 0.88\, T_{20} \sqrt{\frac{1 + 1.90/n}{N B T_{20}}}, \qquad \sigma(T_{30}) = 0.55\, T_{30} \sqrt{\frac{1 + 1.52/n}{N B T_{30}}}
$$

The uncertainty is a property of the *excitation*, not of the room: the
interrupted-noise method restarts a random process for every decay, and
the clause quantifies how much of the answer that randomness owns. The
integrated impulse response method is deterministic, and 7.2 values it at
ten interrupted-noise decays per position rather than at the infinity the
theory gives, which is what `decays` defaults to.

Note that $\sigma$ grows as $\sqrt{T}$, not as $T$: the
prefactor's $T$ and the $T$ under the radical leave one half
power between them, so a long reverberation time is measured with a
larger absolute uncertainty and a smaller relative one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `reverberation_time` | The measured decay time, in seconds. |
| `bandwidth` | Bandwidth of the analysis filter, in Hz; [`filter_bandwidth`](/reference/api/rooms/acoustics/#filter_bandwidth) gives the clause's own figure for it. |
| `evaluation_range` | The range the decay time was fitted over, in dB: 20 for $T_{20}$ or 30 for $T_{30}$, the two the clause prints coefficients for. |
| `decays` | Decays measured in each position, the `n` of the equations. Broadcast against the rest. |
| `positions` | Independent measurement positions, the `N`: source and receiver combinations, not receivers alone. Broadcast against the rest, so a sweep over survey sizes is one call. |

**Returns:** The standard deviation in seconds; a `float` when the four arguments that broadcast are all numbers; an array of their broadcast shape when one is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `evaluation_range` is not one the clause prints coefficients for, if `decays` or `positions` is below one, or if a reverberation time or bandwidth is not positive and finite. An infinite `decays` is taken: it is the limit 7.2 declines to use. |
| TypeError | if `evaluation_range` is not a single number, or `bandwidth`, `decays`, `positions` or `reverberation_time` holds a text or a value that is not a real number. |

## room_parameters

```python
room_parameters(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    *,
    decay_filtering: Literal['time_reversed', 'forward'] = 'time_reversed',
    onset_time_s: float | None = None,
    zero_phase: bool | None = None,
) -> RoomAcousticsResult
```

Room acoustic parameters per ISO 3382-1:2009 / ISO 3382-2:2008.

The impulse response (e.g. acquired with the ISO 18233 swept-sine or
MLS methods of [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response)) is analysed in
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
those two are asked together. A `RoomAcousticsWarning` names the band. T20
and T30, read from the band filtered whole, are not touched. The levels are
this library's, and `edt_cut_share`, `c50_cut_share`,
`c80_cut_share` and `ts_cut_share` give the share of each reading. A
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
([`RoomAcousticsResult.t20_valid`](/reference/api/rooms/acoustics/#roomacousticsresultt20_valid)); the values stay.
`decay_range` and `early_decay_range` give the range per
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
band analysed alone, as [`decay_curve`](/reference/api/rooms/acoustics/#decay_curve) does, has no other to ask: over a noise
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
reads T30 1.15 s with `decay_filtering="forward"`, flagged valid, for
1.04 s, and over one 10 dB louder that fades for 3 s the 4 kHz octave of
a decay of T = 0.5 s reads 0.67 s for 0.49 s. A louder or a longer fade
reads longer still.

A band of a record that holds one decay and falls less than 15 dB
before its noise or the end of the record has C50, C80, D50 and Ts read
from its samples up to there, with no tail added: the line of 5.3.3
starts 5 dB under the smoothed peak and the rate of its tail is read
over the 10 dB above t1, too little to extrapolate a decay from. EDT,
T20 and T30 keep the line. A `RoomAcousticsWarning` of its own, one for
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
  decay ranges are then lower bounds (`decay_range_is_lower_bound`), so an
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
`RoomAcousticsWarning` names the cause where it does not:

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
  pass `onset_time_s`. A train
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
[`decay_time`](/reference/api/rooms/acoustics/#decay_time), [`decay_curve`](/reference/api/rooms/acoustics/#decay_curve) and the measures of Annexes A, B and
C read the same band the same way, except that a window with a closing time
keeps every sample up to it, a later sound inside it included, and takes from
the cut record only the noise it leaves out. Zeros put after the record do
not change that, unless the cut record does not end in a background either,
as one computed without noise does not: every sample of it then counts. Any
other band is read on the whole record. The broadband response is not asked, and
each `decay_filtering` asks its own band signal, so that a band near the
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
[`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) after 4 s where the recording starts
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
small room does: `curvature` shows it. A click closer to the hall is not
told: 0.2 s before it the broadband T20 is 1.47 s and T30 1.20 s, both flagged
valid with no warning, because the first is under 1.25 times the second, and
`curvature` is -18 %.

ISO 3382-1:2009, A.2.1 asks the integrals of the sound strength to run
"greater than or equal to the point at which the decay curve has
decreased by 30 dB"; A.2.3 prints no such bound for C, D and Ts, and this
function holds them to the same one, with a warning.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Measured impulse response (1D). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples and then cancels: every parameter here is a decay time, a ratio of energies or a centre time, and none of them moves with a factor on the record. An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference, as [`phonometry.room.impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) returns it, is read band by band only as far as its recording holds what the reference played in that band, and its broadband response only as far as the recording runs after the reference (ISO 18233:2006, B.2 and B.5); hand the result itself. An array, a slice or a file is read as any measured response, on into the tail of the deconvolution where no band shows its noise fall at once: a cut at `len(recorded) - len(reference) + 1` is right only where the silence after the sweep holds the whole decay. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). Use `(100.0, 5000.0)` with `fraction=3` for the one-third-octave engineering/precision range. `None` analyses the broadband response as a single band (`frequencies` is then `None`). |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). Default 1. |
| `decay_filtering` | How each band is filtered for T20 and T30: `"time_reversed"` (default), one pass of the filter over the response reversed in time (ISO 3382-1:2009, 4.2.2.3), reliable for B T > 4, or `"forward"`, the traditional analysis, reliable for B T > 16. EDT, C50, C80, D50 and Ts take from it only the noise estimate, the truncation point and the tail they share with the decay times: with the noise 46 dB under the peak of the band the two choices differ by about 5 ms in EDT, 0.003 dB in C80 and 0.2 ms in Ts in the 100 Hz one-third-octave band of a 1 s decay, and by less at 60 dB. |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of the record. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum, which needs the maximum 35 dB above the noise before it. |
| `zero_phase` | Deprecated since 4.2.0 and removed in 5.0.0. It no longer has an effect: any value given raises a `DeprecationWarning` and the analysis is the one `decay_filtering` names. Up to 4.1.0, True filtered each band forward and backward, which is not the time-reversed filtering of ISO 3382-2:2008, 7.3 NOTE (one pass over the time-inverted response) and does not earn its B T > 4. `phonometry.filters.OctaveFilterBank.filter` still filters forward and backward with `zero_phase=True`. |

**Returns:** [`RoomAcousticsResult`](/reference/api/rooms/acoustics/#roomacousticsresult) with one entry per band.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `onset_time_s` is not a single number, or `decay_filtering` is not a text. |
| ValueError | if the response is not one-dimensional or is silent, `limits` leaves no band below the Nyquist frequency, `decay_filtering` is not one of its options, or `onset_time_s` falls outside the record. |

**Warns**

| Warning | When |
| :--- | :--- |
| RoomAcousticsWarning | when the start of the direct sound was searched for and the maximum of the response is less than 35 dB above the noise before it; when the record holds no background before its direct sound and an offset was taken off it that would move the energy of a band by more than 0.5 dB; when a band cannot resolve its T20 or T30 (ISO 3382-2:2008, 7.3); when a band decays less than 30 dB before its noise, so that C, D and Ts rest on an extrapolated tail; when a band decays less than 15 dB, so that C, D and Ts are read with no tail added, said apart for the bands whose decay line met the noise and for those read to the end with nothing taken off, each with what the other reading would move C80 and Ts by; when no decay can be told from the background noise of a band, so that nothing is truncated or added there and EDT, C, D and Ts hold the noise of the whole record, so that its noise was taken from every sample, or so that C, D and Ts are read up to where the band meets the noise its record shows it lies in, this last said apart of the lowest band read so; when a band shows no decay line in a record that holds nothing before its direct sound, or ends over the background it holds there (ISO 3382-1:2009, 4.2.2.3), and the level it ends at would move C80 by more than 1 dB were it background noise; when a band of a record that ends over that background rises to the level it ends at and is read as the record cut before reads it, or, where digital silence follows the record, is kept as recorded; when the decay line of a band met the level it ends at in such a record, and the level was kept because digital silence follows; when a band of it is read up to a background it met far under its end, and what it holds after that would move C80 or Ts by more than their just noticeable differences (Table A.1); when the cuts of the window deliver more than half of what a band holds of the response, or those over most of the span of its early decay more than half of what it holds from there on, so that the readings that rest on them are withheld (NaN; ISO 3382-1:2009, A.3.4), with the readings and the cuts of the lowest such band, how many more there are, and which decay times the lowest of them with no T20 and no T30 lacks; when the response holds no decay to read, with the cause; when a band's own T20 or T30 range holds a steady sound that stops; when T20 or T30 loses its flag to the other, the first over 1.25 times the second beyond their scatter, with the two times of the lowest such band and what to do; when Ts lies more than 1 ms before the direct sound, where its integral opens, with the lowest such band and its value, which is kept; when a band is shown to hold a later sound and is read as the record cut before it reads it, with what was left out and what C, D and Ts rest on where that record shows no decay to fit in the band, or under 30 dB of it; when the record ends under the background its decay met, faded out or gated, with where every band is read to end (ISO 3382-1:2009, 4.2.2.3); for a response deconvolved from a recording, when its broadband response, read as far as the recording runs after the reference, leaves T20 or T30 not valid without ending in its background there; when no band reads a valid T20 or T30 and the record could not be judged as a whole, with how long the recording runs after the reference (ISO 18233:2006, B.2); and when a band read as far as the recording holds it falls less than 30 dB there with no line to continue past it, so that C, D and Ts leave out all it holds after that point. |
| DeprecationWarning | when `zero_phase` is given. |

## RoomAcousticsResult

```python
RoomAcousticsResult(
    frequencies: NDArray[np.float64] | None,
    edt: NDArray[np.float64],
    t20: NDArray[np.float64],
    t30: NDArray[np.float64],
    c50: NDArray[np.float64],
    c80: NDArray[np.float64],
    d50: NDArray[np.float64],
    ts: NDArray[np.float64],
    dynamic_range: NDArray[np.float64],
    curvature: NDArray[np.float64],
    *,
    truncation_level: NDArray[np.float64] | None = None,
    bandwidth: NDArray[np.float64] | None = None,
    early_decay_span: NDArray[np.float64] | None = None,
    nonlinearity_edt: NDArray[np.float64] | None = None,
    nonlinearity_t20: NDArray[np.float64] | None = None,
    nonlinearity_t30: NDArray[np.float64] | None = None,
    decay_range: NDArray[np.float64] | None = None,
    early_decay_range: NDArray[np.float64] | None = None,
    decay_range_is_lower_bound: NDArray[np.bool_] | None = None,
    edt_cut_share: NDArray[np.float64] | None = None,
    c50_cut_share: NDArray[np.float64] | None = None,
    c80_cut_share: NDArray[np.float64] | None = None,
    ts_cut_share: NDArray[np.float64] | None = None,
    decay_filtering: Literal['time_reversed', 'forward'] = 'time_reversed',
)
```

Per-band room acoustic parameters from one impulse response.

All arrays have one entry per analysis band (`frequencies` holds the
exact band centre frequencies; it is `None` for a broadband
analysis, in which case the arrays have length 1). `edt`, `t20`
and `t30` are decay times in seconds extrapolated to 60 dB
(ISO 3382-1:2009, A.2.2; ISO 3382-2:2008, Clause 6); `c50`/`c80`
are early-to-late indices in dB (Equation (A.10)), `d50` the
definition ratio (Equation (A.11)) and `ts` the centre time in
seconds (Equation (A.13); the Table A.1 JND is 10 ms). `ts` is the
centre of gravity of the squared band response from the start of the
direct sound, with no filter delay in it; an analyser that filters
forward and times each band from the broadband start reads it longer by
the delay of its filter, about 31 ms in the 100 Hz one-third octave and
3 ms at 1 kHz for a filter of six poles, and apart by what a filter of
another shape lets through beside the band. A weak band whose arrivals nearly
cancel, or whose noise was about all it held, can have its centre of gravity
before the direct sound, and its `ts` is then negative: of 56 304 one-third
octaves of 2346 measured responses, 176 are, and 59 lie more than the 1 ms
before it at which the integral opens. [`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) names the lowest
of those in a warning and keeps its value.

`dynamic_range` is the peak-to-noise-floor distance of the squared
band impulse response in dB. `decay_range` is how far the decay curve
of the band starts over its background noise, in dB, the level
ISO 3382-1:2009, 5.3.2 asks the excitation for: the level of the start of
the curve T20 and T30 are read from over the tail C it was compensated
with (5.3.3, Equation (3)). `early_decay_range` is that of the curve
EDT is read from, which starts at the direct sound; C50, C80, D50 and Ts
are read with no tail in a band whose tail lies less than 15 dB under it,
unless the band is read to where a recording stops holding it.
`decay_range_is_lower_bound` is true where the band is read to the end of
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
response that holds no single decay ([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)), where the
tail is not the noise of the record.

`edt_valid`, `t20_valid` and
`t30_valid` are read from the fields, so they are not fields
themselves. Each is true where the value could be evaluated, the range
suffices and the band can resolve the decay, and where a straight line
stands for the curve, which EDT is asked only where it is over twice the T20
of its band. The range asked is 35 dB of
`early_decay_range` for EDT, 35 dB of `decay_range` for T20 and 45 dB
for T30 (5.3.2), and in a narrow band or a short decay 10 lg(P/(B T)) dB
more, B T the product of `bandwidth` and the decay time: P is 250 for
T20 and 100 for T30, from which product up nothing is added, and EDT asks
for more under a product of 38. The 35 dB of EDT are those of the curve it
is read from: 95 of 100 values of its fit hold within 5 % from about 30 dB
where the product of bandwidth and EDT is 120 or more, and not before
32 dB, or the level asked under a product of 38, where it is less
(`edt_valid`). The products P and 38 were measured on this analysis
and are not the standard's
(`t20_valid`). A band whose range is NaN, and a
result built without the ranges, is judged on `dynamic_range` instead,
from 35 dB (EDT), 46 dB (T20) and 54 dB (T30). The range bounds what
noise and the end of the record leave in a straight decay; it says
nothing of a decay that is not straight, as one a strong direct sound
bends, which `nonlinearity_edt`, `nonlinearity_t20`,
`nonlinearity_t30` and `curvature` show. A reverberation time is specified from a curve that follows
approximately a straight line (ISO 3382-1:2009, Clause 6;
ISO 3382-2:2008, Clause 6), and T20 or T30 is not valid where its line
leaves more than 300 permille. That level is this library's, measured, and
not the standard's, whose Annex B calls more than 10 permille suspicious: a
second decay up to 15 times longer than the first stays under it, and above
it lie a background read as a second decay and the knee of a direct sound
20 dB or more over the reverberation. An EDT is not valid where its line
leaves more than those 300 permille and it is over twice a T20 of its band
that is valid by itself as well (`edt_valid`); the first alone is what
a direct sound does to it near the source.

The decay times of a band are held to each other as well. An EDT over three
times its T20 is not valid, whatever its line and whether that T20 is itself
valid; and where T20 is over 1.25 times T30, by more than four standard
deviations of the two, neither is (`t20_valid`), with a warning of
[`room_parameters`](/reference/api/rooms/acoustics/#room_parameters). A flag that is taken off moves no value: each is
kept as it was fitted.
The band resolves the decay with
`bandwidth` times the decay time above 4 for the
time-reversed analysis and above 16 for the forward one
(ISO 3382-2:2008, 7.3 and its NOTE). For the early decay time the product
is taken with six times `early_decay_span`, the decay time of a
straight decay that falls its first 10 dB in that span, and must exceed
16: that is this library's reading, the clause states its limit for a
reverberation time. A result built without `bandwidth` or
`early_decay_span` is judged on the range alone.

`curvature` is C = 100*(T30/T20 - 1) in percent (ISO 3382-2:2008, B.3);
values above 10 % indicate an unreliable, non-straight decay.
`nonlinearity_t20` and `nonlinearity_t30` are the parameter
1000 (1 - r²) of ISO 3382-2:2008, Equation (B.3), in permille, of the two
fits: 0 ‰ to 5 ‰ is typical and more than 10 ‰ a curve far from a
straight line. `nonlinearity_edt` is that of the fit of EDT, whose line runs
over the direct sound and leaves more: the levels of Annex B are of a
reverberation time. `truncation_level` is the level, in dB re the start of
the decay curve, of the tail the integration was compensated with
(ISO 3382-1:2009, 5.3.3, the C of Equation (3)); a decay time whose range
reaches within 10 dB of it is NaN, and it is `+inf` where no decay line
could be fitted. Where the response holds no decay to read
([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)), it is the level the reading of its broadband
response sets: `+inf` for a steady sound or separate arrivals, and the
level of the decay a record that stops lacks, or of the energy a later
sound holds, where that lies above the tail, and `+inf` in a band that
shows no decay line before the later sound. In a band read as the record
cut before a later sound, it is the higher of the level that record gives
and of what the band holds after the cut. A response that ends in
separate arrivals, with digital silence between them (one computed from
image sources), holds no noise
and no tail: it is integrated whole, its `dynamic_range` is `inf`,
and `truncation_level` is the level under which its curve holds no
more decay: `+inf` where no decay line could be fitted, as for a single
impulse; where one could, the higher of the level of its last arrival
alone and, if the line stays above the noise of the last tenth to the
end, the level of the tail it would add past the end, or, if it meets
that noise inside the record, the level of what the band holds from the
start of its last tenth on.
`bandwidth` is the bandwidth of each band in Hz, `inf` for a
broadband analysis: the value ISO 3382-1:2009, 7.1 prints for the octave
and one-third-octave filters, the width of the band for another
fraction. `early_decay_span` is the time, in seconds from the
start of the direct sound, the early curve takes to fall its first 10 dB.

`edt_cut_share`, `c50_cut_share`, `c80_cut_share` and `ts_cut_share`
say how much of what a band holds of the response the cuts of the window a
reading rests on deliver by themselves, 0 to 1 and more
([`room_parameters`](/reference/api/rooms/acoustics/#room_parameters)). That of C50, and of D50, is the share of the cut
at the start of the integrals and of the one at 50 ms, added; that of C80
takes the one at 80 ms instead. That of Ts is the share of the cut at the
start alone where the band shows a decay line and neither that share nor that
of the step the record ends on is over 0.1; elsewhere it is that share and the
larger of the two inner ones, added. A finite `truncation_level` does not
say that a band has such a line: where the sound of a record stops, or sounds
again, it is the level the band has there, with a line or without.
That of EDT is the larger of the share of the cut at the start and of the part
of `early_decay_span` over which the cut at each sample delivers more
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
that of `decay_filtering`, so the two filterings can disagree on whether
a band has one. No range of decay is asked of Ts: in a band whose line stops
a few decibels under its start it holds the noise of the band, and where that
band is read without its tail the warning says what that can be.

**Attributes**

| Name | Description |
| :--- | :--- |
| `decay_filtering` | The analysis `t20` and `t30` come from: `"time_reversed"`, one pass of the filter over the response reversed in time, or `"forward"`, the traditional analysis. |

### RoomAcousticsResult.edt_valid

*property*

Per band, whether the EDT can be relied on.

The value could be evaluated, `early_decay_range` reaches 35 dB
(ISO 3382-1:2009, 5.3.2), or 20 dB + 10 lg(1197/(B EDT)) dB where
that is more, at a product of `bandwidth` and EDT under 38, and
`bandwidth` times six times `early_decay_span` exceeds 16
(ISO 3382-2:2008, 7.3, read for a decay that is a straight line over
its first 10 dB). A band with no early decay range is judged on a
`dynamic_range` of 35 dB instead.

The 35 dB are the level 5.3.2 asks of a decay curve, and A.2.2 reads
the EDT from that curve ("as the conventional reverberation time")
without a level of its own: they say that the curve meets the standard,
not where an EDT turns wrong. An EDT that is given and not flagged for
its range or its bandwidth is of two kinds. Where `bandwidth` times
six times `early_decay_span` does not exceed 16, the band filter
cannot follow the fall of the first 10 dB and the value is not the
room's, whatever its range. Where that product is exceeded and only
`early_decay_range` is short, the value is that of a curve the
standard does not accept, to be reported with its range and not as
measured to ISO 3382-1.

Of 22 measured responses with stationary noise added, an EDT of that
second kind with 30 dB to 35 dB of range lay within 5 %, the just
noticeable difference of Table A.1, of that of the response without the
noise in 99 of 100 bands with a product of `bandwidth` and EDT from
120, in 92 of 100 from 38 to 120 and in 82 of 100 under 38; with 25 dB
to 30 dB in 94, 77 and 60 of 100; with 20 dB to 25 dB in 75, 44 and 33
of 100. Synthetic decays agree from a product of 120, 98 of 100 at
30 dB to 35 dB, unless the direct sound stands 10 dB over the
reverberation: then 39 of 100, and 63 of 100 with the flag at 35 dB to
40 dB, a decay that is not straight, of which the range says nothing.

Where the result carries `nonlinearity_edt`, an EDT over twice a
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

### RoomAcousticsResult.plot()

```python
RoomAcousticsResult.plot(
    ax: None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

RoomAcousticsResult.plot(
    ax: Axes,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot per-band decay times (EDT/T20/T30) and clarity (C50/C80).

Invalid bands are hatched and greyed. With `ax` given, only the
decay-times panel is drawn on it. Requires matplotlib
(the `[plot]` extra); returns the
`Axes` it drew on, or the tuple of two without `ax`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

### RoomAcousticsResult.report()

```python
RoomAcousticsResult.report(
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    engine: Literal['reportlab'] = 'reportlab',
    verbose: bool = False,
    language: Literal['en', 'es'] = 'en',
) -> str
```

Render a room acoustic parameters fiche to a PDF (ISO 3382-1/-2).

Writes a one-page report laid out like a room-acoustics measurement
report: the standard-basis line, an optional metadata header block
(room, volume, source/receiver positions, climate ...), the full-width
per-band parameter table (T20/T30/EDT and C50/C80/D50/Ts) above the
result's own per-band decay-time plot (`plot`), the boxed
mid-frequency reverberation time T_mid (the mean of the 500 Hz and
1000 Hz band T30; a one-third-octave analysis averages the 500 Hz and
1 kHz one-third-octave bands and labels them as such), an optional
verdict row and a footer with the fixed disclaimer. ISO 3382-1/-2 are
characterisation standards with no intrinsic pass/fail, so the verdict
row appears only when a target T is supplied through
`metadata.requirement` (read as the maximum acceptable value of
whichever descriptor the box carries). A broadband result
(`frequencies` is `None`) has no 500 Hz and 1000 Hz bands to average,
so the box and the verdict fall back to the plain broadband T30 instead
of a mid-frequency average, with no "500-1000 Hz" label; so does a
banded result that does not span both mid bands, or that spans them
with a NaN T30 in either, which box and compare the first finite T30
band (the box names that band, the verdict line does not).

**Parameters**

| Name | Description |
| :--- | :--- |
| `path` | Destination path of the PDF file. |
| `metadata` | Optional [`ReportMetadata`](/reference/api/building/insulation/#reportmetadata); `None` produces a bare characterisation fiche (body, result and disclaimer only). The room-specific fields `room_volume`, `n_source_positions` and `n_receiver_positions` populate the header; `requirement` is read as the maximum acceptable reverberation time, compared with the descriptor the result box shows (the mid-frequency T where both mid bands carry a finite T30, otherwise a single band's T30). |
| `engine` | Rendering back end; only `"reportlab"` is supported. |
| `verbose` | Accepted for parity with the other fiches; the room table already shows every computed parameter, so it has no effect. |
| `language` | Fiche language: `"en"` (default, English) or `"es"` (Spanish, with a comma decimal separator). |

**Returns:** The written `path` as a `str`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `engine` is not `"reportlab"`, or the table and its footnotes are longer than the page, as those of a one-third-octave range under a full header can be. |
| ImportError | If reportlab is not installed (the `[report]` extra), or matplotlib is missing for the embedded figure (the `[plot]` extra). |

### RoomAcousticsResult.t20_valid

*property*

Per band, whether T20 can be relied on.

The value could be evaluated, `decay_range` reaches the 35 dB of
ISO 3382-1:2009, 5.3.2, and 10 lg(250/(B T20)) dB more where the
product of `bandwidth` and T20 is under 250, and that product
exceeds the limit of ISO 3382-2:2008, 7.3 for `decay_filtering`. A
band with no decay range is judged on a `dynamic_range` of 46 dB
instead. Its line leaves no more than 300 permille of
`nonlinearity_t20`, where the result carries it: past that no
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
`bandwidth` is not given the two are not compared. Of 2346 measured
responses 42 have a band that loses a flag so.

A broadband response is given no scatter. One that was filtered to a band
before it was read scatters as that band does, and can lose the two flags
of a straight decay: read it with that band as `limits`.

The flag says that the two disagree, not which of them is wrong, and the
T30 can be the right one. In a library and two halls with 169 to 221
measured responses each, the 11 values of T30 that lose their flag,
time-reversed, lie within 10 % of the median T30 of the band in the room,
and the T20 beside them 15 % to 121 % over it.

Under 1.25 times, or within the scatter of a narrow band, both keep their
flags over the same gap. A hall of T = 1 s that starts 0.2 s after a click
reads T20 1.47 s and T30 1.20 s broadband, both flagged valid. Its
`curvature` of -18 % is what shows it: but for the scatter of a narrow
band, that of a sum of decays is not under zero, nor that of a room fed by
another one under -3 %.

### RoomAcousticsResult.t30_valid

*property*

Per band, whether T30 can be relied on.

The value could be evaluated, `decay_range` reaches the 45 dB of
ISO 3382-1:2009, 5.3.2, and 10 lg(100/(B T30)) dB more where the
product of `bandwidth` and T30 is under 100, and that product
exceeds the limit of ISO 3382-2:2008, 7.3 for `decay_filtering`. A
band with no decay range is judged on a `dynamic_range` of 54 dB
instead. Its line leaves no more than 300 permille of
`nonlinearity_t30`, where the result carries it, as that of T20.
It is not flagged beside a T20 over 1.25 times as long, beyond the
scatter of the two (`t20_valid`).

## RoomAcousticsWarning

A decay analysis outside the conditions ISO 3382 states for it.
