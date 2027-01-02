---
title: "room.auditorium"
description: "Auditorium measures derived from impulse responses (ISO 3382-1:2009, Annex A)."
sidebar:
  label: "auditorium"
---

Auditorium measures derived from impulse responses (ISO 3382-1:2009, Annex A).

Annex A is **informative**. Nothing about the sound strength is normative in
ISO 3382-1:2009: not Equations (A.1) to (A.9), not the 1 dB just-noticeable
difference of Table A.1, not the typical range. What the annex fixes is the
definition everyone quotes, and that is what this module implements.

Reverberation time says what the room does to energy over time and nothing
about how loud the room is. Sound strength, G, is the quantity that does:
the energy of the measured impulse response against the energy the same
source puts out at 10 m in a free field (A.2.1, Equation (A.1)). It is one
of the two measures in Table A.1 that need a calibrated source, the other
being the late lateral sound level of A.2.5, which is referred to the same
place; and it is the reason the annex spends four equations on how to obtain
that free-field reference when there is no anechoic room 10 m across to
measure it in.

The three printed routes to the reference are all here, and they are
routes to the same number:

- measure at a distance `d >= 3 m` and correct by the inverse square law,
  Equations (A.4) and (A.8);
- measure the source in a reverberation room of known absorption area,
  Equation (A.5);
- take the source's sound power level and subtract the free-field spread,
  Equation (A.9).

The last two carry printed integers, 37 dB and 31 dB, and both are the
correctly rounded value of a closed form: $10\lg(1600\pi)$ is
37.0127 dB and $10\lg(400\pi)$ is 30.9921 dB. Rounded to whole
decibels they land 6 dB apart, where the exact offsets are
$10\lg 4 = 6.0206$ dB apart, so the reverberation-room route and
the sound-power route cannot agree to better than 0.0206 dB. That is
2 % of the 1 dB just-noticeable difference Table A.1 prints for G, and
this module reproduces the standard's integers rather than the closed
forms: a library that quietly used 30.9921 dB would disagree with every
hand calculation done from the printed page.

Both closed forms hold at a characteristic impedance of exactly
$400~\text{N s/m}^3$, which is the value that makes the three reference
quantities consistent: $p_0^2 S_0 / \rho c = (20\ \mu\mathrm{Pa})^2 / 400 = 1$ pW, the reference sound power. Neither equation prints that
caveat. Air at 20 degrees and 101.325 kPa is nearer $413~\text{N s/m}^3$,
worth 0.14 dB, an order of magnitude more than either rounding: the offsets
are a convention of the decibel scales, not a property of the air in the
hall, and this module does not make them follow the weather.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## assess_perceptible_difference

```python
assess_perceptible_difference(
    symbol: Literal['G', 'EDT', 'C80', 'D50', 'Ts', 'J_LF', 'J_LFC', 'L_J'],
    first: NumericArrayLike,
    second: NumericArrayLike,
) -> PerceptibleDifference
```

Would a listener hear the difference between two values? (Table A.1).

The late lateral sound level has no JND at all, printed as "Not known",
and this function refuses to invent one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `symbol` | The quantity, as [`TABLE_A1`](/reference/api/rooms/auditorium/#table_a1) keys it. `"J_LFC"` is taken too: Table A.1 prints the early lateral energy fraction as one row, "J_LF or J_LFC", so both weightings of [`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction) share its four bands, its just-noticeable difference and its typical range. One of `"G"`, `"EDT"`, `"C80"`, `"D50"`, `"Ts"`, `"J_LF"`, `"J_LFC"` or `"L_J"`. |
| `first` | One value, in the quantity's unit. |
| `second` | The other, of the same shape. |

**Returns:** The answer, as a [`PerceptibleDifference`](/reference/api/rooms/auditorium/#perceptibledifference); its [`different`](/reference/api/rooms/auditorium/#perceptibledifferencedifferent) is true when the two differ by at least the just-noticeable difference.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the symbol is not one Table A.1 prints, if the table prints no just-noticeable difference for it, or if the two values do not have the same shape. |
| TypeError | if `symbol` is not a text, or `first` or `second` holds a text or a value that is not a real number. |

## AuditoriumQuantity

```python
AuditoriumQuantity(
    symbol: Literal['G', 'EDT', 'C80', 'D50', 'Ts', 'J_LF', 'L_J'],
    aspect: str,
    averaging_bands_hz: tuple[float, ...],
    just_noticeable_difference: float | None,
    *,
    relative_jnd: bool,
    typical_range: tuple[float, float],
    energy_averaged: bool,
    unit: str,
)
```

One row of ISO 3382-1:2009, Table A.1.

`symbol` is the quantity as the table prints it, `aspect` the
subjective listener aspect it is grouped under, and
`averaging_bands_hz` the octave bands its single number is the average
over, which is **not** the same set for every row: five quantities
average two bands and two average four.

`just_noticeable_difference` is `None` for the late lateral sound
level, whose JND the table prints as "Not known"; it is a fraction
rather than an absolute difference when `relative_jnd` is True, which
is only the early decay time's "Rel. 5 %". `energy_averaged` is True
only for the late lateral level, which footnote a sends to
Equation (A.17) while every other row is averaged arithmetically.

`typical_range` is the pair the table prints, and footnote b conditions
it: frequency-averaged values at single positions in unoccupied concert
and multi-purpose halls up to 25 000 m³. It is not a range for one band,
for an occupied hall, or for a spatial average.

**Attributes**

| Name | Description |
| :--- | :--- |
| `symbol` | One of `"G"`, `"EDT"`, `"C80"`, `"D50"`, `"Ts"`, `"J_LF"` or `"L_J"`. |

## AuditoriumWarning

A measurement outside the conditions ISO 3382-1:2009 prints for it.

## DIFFUSE_FIELD_REFERENCE_OFFSET_DB

*Constant* (`float`).

```python
DIFFUSE_FIELD_REFERENCE_OFFSET_DB = 37.0
```

## DIRECTIVITY_ARC_DEG

*Constant* (`float`).

```python
DIRECTIVITY_ARC_DEG = 30.0
```

## directivity_energy_average

```python
directivity_energy_average(
    levels: NumericArrayLike,
    *,
    axis: int | np.integer[Any] = -1,
) -> float | NDArray[np.float64]
```

Average a free-field measurement over bearings around the source.

The note under ISO 3382-1:2009, Equation (A.4) asks for the free-field
reference to be measured all the way round the source and combined as
an energy mean, so that the source's own directivity does not decide
the reference level:

$$
\overline{L} = 10 \lg \left( \frac{1}{N} \sum_{i=1}^{N} 10^{L_i/10} \right)\ \mathrm{dB}
$$

An arithmetic mean of the decibel values is a different number, and a
lower one, for any source that is not omnidirectional.

The note asks for the measurement "at every 12,5 degrees", and 12.5
degrees does not divide 360: 28 steps stop at 350 degrees and 29
overshoot to 362.5. There is no set of bearings that follows the
printed instruction literally, so what this function checks is what
the instruction can mean, a uniform sampling of the full turn no
coarser than the printed step: `N >= 29` bearings, 360/N degrees
apart. The 5 degree survey of 4.2.1, which the same standard uses for
the source directivity of Table 1, does divide 360 exactly, into 72.

The mean itself is the one
[`phonometry.building.energy_average_level`](/reference/api/building/insulation/#energy_average_level) computes; this
function adds the bearing count the note constrains, and averages one
band per row when it is handed a two-dimensional survey.

**Parameters**

| Name | Description |
| :--- | :--- |
| `levels` | The levels measured at the bearings, in dB, one per bearing, evenly spaced around the source. A two-dimensional array averages one band per row (or per column, see `axis`), which is the shape the rest of this module works in. |
| `axis` | Axis the bearings run along; the last by default. |

**Returns:** Their energy mean, in dB: a `float` for a single turn, an array with `axis` removed for several.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If fewer than `ceil(360 / 12.5) = 29` bearings lie along `axis`, or the levels are empty or non-finite. |
| TypeError | if `levels` holds a text or a value that is not a real number, or `axis` is not a single number. |

## DIRECTIVITY_STEP_DEG

*Constant* (`float`).

```python
DIRECTIVITY_STEP_DEG = 5.0
```

## DIRECTIVITY_SURVEY_DISTANCE_M

*Constant* (`float`).

```python
DIRECTIVITY_SURVEY_DISTANCE_M = 1.5
```

## EARLY_ENERGY_LIMIT_S

*Constant* (`float`).

```python
EARLY_ENERGY_LIMIT_S = 0.08
```

## early_lateral_energy_fraction

```python
early_lateral_energy_fraction(
    ir: Signal | NumericArrayLike,
    lateral_ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    weighting: Literal['squared', 'cosine'] = 'squared',
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> LateralEnergyResult
```

Early lateral energy fraction of a pair of responses, per band.

ISO 3382-1:2009, Equation (A.14), the share of the first 80 ms that
arrives from the side:

$$
J_\mathrm{LF} = \frac{\int_{0.005}^{0.080} p_\mathrm{L}^2(t)\ \mathrm{d}t} {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}
$$

and Equation (A.15), the cosine-weighted variant that A.2.4 calls
subjectively more accurate:

$$
J_\mathrm{LFC} = \frac{\int_{0.005}^{0.080} \left| p_\mathrm{L}(t) \cdot p(t) \right|\ \mathrm{d}t} {\int_{0}^{0.080} p^2(t)\ \mathrm{d}t}
$$

The modulus in (A.15) is printed and it matters: the figure-of-eight
response changes sign with the side a reflection comes from, so without
it two mirror-image reflections cancel to zero instead of adding.

The two lower limits differ. The numerator starts at 5 ms because the
null of the figure-of-eight microphone is pointed at the source and the
5 ms keeps whatever leaks through it out of the lateral share; the
denominator starts at 0 because the direct sound belongs to the total.

**Time zero comes from the omnidirectional response.** A figure-of-eight
microphone aimed as A.2.4 asks has no direct sound to trigger on, so its
own onset would land on the first strong reflection and shift both
limits by that much. Both integrals here are timed from the direct sound
of `ir`, found once on the broadband response (A.3.4) for every band or
given as `onset_time_s`: the same start
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) takes of `ir`, and one start for
both records. Give it where the first arrival is screened and lies more
than 20 dB under a later one: the search, which takes the first sample
within 20 dB of the maximum, then lands later than the first arrival.

**Each window is cut before it is filtered** (A.3.4). A band filter
delays and spreads what it is given, by more than the 5 ms of the lower
limit in the low bands, so a window laid over a filtered response holds
energy that arrived outside it. Here the 5 ms to 80 ms of the lateral
response and the first 80 ms of the omnidirectional one are cut from the
broadband responses, each is filtered alone, and the whole of what the
filter gives back is integrated. The window of the denominator opens
1 ms before the direct sound, so that the direct sound falls inside it
whole. For Equation (A.15) the omnidirectional response is cut to the
5 ms to 80 ms of the numerator as well, and the product is taken between
the two filtered windows.

**A cut delivers something of itself.** It puts a step into every band, and
in a band that holds little beside the rest of the response that step is
most of what the filter delivers. The fraction is NaN where the cuts of
either window, those at 5 ms and 80 ms of the lateral response or those at
the start and at 80 ms of the omnidirectional one, deliver more than half of
what the band holds of that response, as
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) withholds its readings; Equation
(A.15) also asks it of the 5 ms to 80 ms of the omnidirectional one, although
its denominator runs from 0 to 80 ms: the product of its numerator,
$|p_\mathrm{L}(t) \cdot p(t)|$, is taken between two responses cut to that
window. A pair of responses of T = 1.8 s whose fraction is 0.25 at 500 Hz,
low-passed at 250 Hz, would read 1.15 there and 14.8 at 1 kHz. Of 31 readings
of measured pairs withheld for the cuts of that third window alone, 13 were
over 1; of the 11 of the 31 read again with the band filtered whole and the
windows cut after, 10 moved by more than the 0.05 of Table A.1.

**The noise of each window is taken out of Equation (A.14)**, as it is
out of the early window of the clarity: where a band of both responses
meets its background noise inside the record, the noise power of that
band times the length of the window is subtracted from the energy of
the window, the lateral response with its own noise and the
omnidirectional one with its own. Where only one of the two is seen to
meet its noise nothing is subtracted from either, since the noise left
in one window alone would tilt the ratio. A band that shows no decay
line has its noise known where its record shows it lies in it, as
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads it. A band left with
nothing is NaN. The product of Equation (A.15) is not a sum of energies,
so the noise cannot be taken out of it: the cosine-weighted fraction is
not compensated for noise. How far the noise moves it is estimated for
the warning alone, from the two energies and the signed product as if the
two pressures were normal and the noises of the two records independent.

**A sound that comes in within the 80 ms is read as the response**, and
nothing is said of it. No band is shown to hold one that early: in 2268
readings of synthetic pairs of T = 0.05 s to 0.15 s whose decay is followed by
another sound, none was found before the 80 ms. A decay of T = 0.1 s with a
sound under 400 Hz held from 50 ms on, as loud in both responses, reads
$J_\mathrm{LF}$ 0.68 in the 125 Hz octave, for the 0.04 of the decay.
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads its 50 ms and 80 ms limits the
same way.

**The two lobes of a real figure-of-eight microphone can differ**, and a
reflection is then weighted by the side it comes from. With gains of
$1 + \delta$ and $1 - \delta$ on its two lobes, a second
response measured with the microphone turned through 180 degrees, its null
still on the source, swaps them. Where no sound of one side overlaps in
time with one of the other, the mean of the two fractions returned holds
the lateral energy times $1 + \delta^2$ in Equation (A.14) and as it
is in Equation (A.15). With lobes 3.5 dB apart, $\delta = 0.2$, and
all the lateral energy on one side, $J_\mathrm{LF}$ reads 44 % high
in one orientation, 36 % low in the other and 4 % high in the mean, and
$J_\mathrm{LFC}$ 20 % high, 20 % low and right. Where sounds of the
two sides overlap, they can cancel in the figure-of-eight, and what the
unequal lobes add does not cancel with them: the mean of
$J_\mathrm{LF}$ keeps, on top of the lateral energy, $\delta^2$
times the energy the two sides would give if they added, and the mean of
$J_\mathrm{LFC}$ is its value or more. For two reflections that
arrive together, one from each side on the axis of its lobe, at 0.50 and
0.45 of the direct sound, the mean of $J_\mathrm{LFC}$ is 0.095 where
equal lobes read 0.025, and that of $J_\mathrm{LF}$ 0.020 where they
read 0.001. A band filter lengthens every reflection, so in a low band
those that arrive close together overlap. The mean also leaves in what the
two lobes share: the gain of the figure-of-eight against the
omnidirectional microphone, which A.3.2 has calibrated in a free sound
field, has to be the mean of its two lobes. ISO 3382-1 prints no such mean,
and nothing here measures the lobes. Turning a response already recorded
only changes its sign, which neither equation sees.

**A first-order Ambisonic (B-format) recording** holds both responses,
at the gains of its convention. This function takes the pressure at
unit gain and a figure-of-eight of unit gain on its axis, the
sensitivities A.3.2 calibrates, and the channels are brought to them
before they are passed:

- FuMa (Furse-Malham, the `.amb` format): W is recorded 3 dB down, at
  $1/\sqrt{2}$ of the pressure, and X, Y and Z at unit gain. The
  pressure is $\sqrt{2}\,W$.
- SN3D (AmbiX, whose channels come in the order W, Y, Z, X): every
  channel is at unit gain and goes in as it is.
- N3D: W is at unit gain and X, Y and Z at $\sqrt{3}$, which each
  is divided by.

A gain common to the four channels, a calibration of the whole record,
leaves these ratios as they are. The lateral response is the
figure-of-eight in the horizontal plane whose null points at the
source: with the source at azimuth $\theta$, counted from X
towards Y, it is $-\sin\theta\,X + \cos\theta\,Y$, which is Y
alone for a source on the X axis. Y alone picks up the direct sound of
a source off that axis, with a gain of $\sin\theta$. The
azimuth can be read from the direct sound itself, as the direction its
first millisecond arrives from, read from the products of W with X and
Y, $\theta = \operatorname{atan2}(\sum W Y, \sum W X)$ (the
acoustic intensity points the other way). That millisecond is counted
from the same start as the windows, the one given as `onset_time_s`
when one is given. Passed as they are recorded, W and the lateral
channel read $J_\mathrm{LF}$ twice its value and
$J_\mathrm{LFC}$ $\sqrt{2}$ times it in FuMa, three times
and $\sqrt{3}$ times it in N3D, and right in SN3D.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Impulse response measured with the omnidirectional microphone at the measurement point (1D). |
| `lateral_ir` | Impulse response measured at the same point with a figure-of-eight microphone whose null points at the source (1D). It shares the time axis of `ir`: the two are channels of one recording, or a second pass aligned to the first before it is passed. Either may be an [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference, read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5). |
| `fs` | Sample rate in Hz. Required for bare arrays; a [`Signal`](/reference/api/io/io/#signal) brings its own. |
| `weighting` | `"squared"` for $J_\mathrm{LF}$, Equation (A.14), whose contributions vary as the square of the cosine of the angle of incidence; `"cosine"` for $J_\mathrm{LFC}$, Equation (A.15), whose contributions vary as the cosine itself. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the octave bands 125 Hz to 4 kHz. Table A.1 averages this quantity over 125 Hz to 1 kHz. `None` measures the broadband responses. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of `ir`: the time zero of both records, the one [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) takes of `ir`. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. |

**Returns:** A [`LateralEnergyResult`](/reference/api/rooms/auditorium/#lateralenergyresult) with one entry per band.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `weighting` is not one of [`LATERAL_WEIGHTINGS`](/reference/api/rooms/auditorium/#lateral_weightings), if a response is not one-dimensional or is silent, if the two responses do not split into the same number of bands or are of different lengths, if they are too short for the 80 ms window, or if `onset_time_s` falls outside the record. |
| TypeError | if `weighting` is not a text, or `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when the start of the direct sound was searched for and the maximum of `ir` is less than 35 dB above the noise before it, so that the start, which the 5 ms and the 80 ms are counted from, cannot be told from the background; when either record holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; with the squared weighting, when `ir` or `lateral_ir` ends under the background its decay met, faded out or gated, so that its noise is read where it is read to end (ISO 3382-1:2009, 4.2.2.3); when the 80 ms window runs past the lag up to which the recording either response was deconvolved from holds what its reference played in a band, which leaves that band unread (NaN) (ISO 18233:2006, B.2); when the noise of a band moves the fraction by more than 0.05, the just noticeable difference of ISO 3382-1:2009, Table A.1 (with the cosine weighting, either J_LFC or the J_LF of the same two windows), with whether it was taken out of both windows, could be told in one record only, or, with the cosine weighting, could not be taken out; and when a band shows no decay line, its record cannot tell the level it ends at from background noise, and that level would move the fraction that much were it noise; when digital silence follows a record that ends over its background, and a band of either response keeps a sound it rises to within the 80 ms or the level its decay line met (ISO 3382-1:2009, 4.2.2.3); and when the fraction of a band is withheld (NaN) because the cuts of a window deliver more than half of what the band holds of the response it is cut from (A.3.4). Each of these is said apart, of the lowest band it holds for. |

## EARLY_LATERAL_WINDOW_S

*Constant* (`tuple`).

```python
EARLY_LATERAL_WINDOW_S = (0.005, 0.08)
```

## EARLY_SUPPORT_WINDOW_S

*Constant* (`tuple`).

```python
EARLY_SUPPORT_WINDOW_S = (0.02, 0.1)
```

## free_field_reference_level

```python
free_field_reference_level(
    level: float | np.floating[Any] | np.integer[Any],
    distance: float,
) -> float

free_field_reference_level(
    level: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    distance: float,
) -> NDArray[np.float64]

free_field_reference_level(
    level: NumericArrayLike,
    distance: float,
) -> float | NDArray[np.float64]
```

Free-field level at 10 m from one measured at another distance.

ISO 3382-1:2009, Equations (A.4) and (A.8), which are the same
inverse-square correction written once for the exposure level and once
for the stationary-source pressure level:

$$
L_{pE,10} = L_{pE,d} + 20 \lg (d/10)\ \mathrm{dB}
$$

Both are printed for a point "d (>= 3 m) from the source", far enough
for the free field to have taken over; a shorter distance raises
[`AuditoriumWarning`](/reference/api/rooms/auditorium/#auditoriumwarning).

The note under (A.4) adds that the measurement is to be repeated around
the source and energy-averaged, "at every 12,5 degrees", to average out
the source's own directivity. Feed this function the averaged level,
not one bearing; [`directivity_energy_average`](/reference/api/rooms/auditorium/#directivity_energy_average) is that mean, and
its docstring says what the printed step does and does not determine.

**Parameters**

| Name | Description |
| :--- | :--- |
| `level` | The level measured at `distance`, in dB. Any shape. |
| `distance` | Source-to-microphone distance of that measurement, in metres. |

**Returns:** The level referred to 10 m, in dB, in the shape of `level`; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `distance` is not a positive, finite length. |
| TypeError | if `distance` is not a single number, or `level` holds a text or a value that is not a real number. |

## gliding_directivity_deviation

```python
gliding_directivity_deviation(
    levels: NumericArrayLike,
) -> NDArray[np.float64]
```

Deviation of each gliding arc from the whole-turn reference (4.2.1).

ISO 3382-1:2009, 4.2.1 qualifies a source by averaging its free-field
output over "gliding" 30 degree arcs and comparing each of them with the
reference, which is "a 360 degree energetic average in the measurement
plane". Where no turntable is available it asks for measurements every
5 degrees, and for gliding averages "each covering six neighbouring
points", which is 30 degrees of a 72-point survey.

Both averages here are energetic, which is what the printed word makes
of the reference and what the arcs must therefore be for the comparison
to mean anything. The standard does not say so of the arcs, and it does
not say whether the six points of a window lead, trail or straddle their
arc either; the window here starts at each measured bearing and runs
forwards, and it wraps, so a survey of `N` bearings gives `N`
deviations.

**Parameters**

| Name | Description |
| :--- | :--- |
| `levels` | Sound pressure levels around the source, in dB, one per bearing, evenly spaced over a full turn. |

**Returns:** One deviation per bearing, in dB, of the arc that starts there against the whole-turn reference.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the bearings do not divide the arc a whole number of times, or there are too few of them to make one. |
| TypeError | if `levels` holds a text or a value that is not a real number. |

## IACC_EARLY_WINDOW_S

*Constant* (`tuple`).

```python
IACC_EARLY_WINDOW_S = (0.0, 0.08)
```

## IACC_JND

*Constant* (`float`).

```python
IACC_JND = 0.075
```

## IACC_LATE_START_S

*Constant* (`float`).

```python
IACC_LATE_START_S = 0.08
```

## IACC_SEARCH_S

*Constant* (`float`).

```python
IACC_SEARCH_S = 0.001
```

## interaural_cross_correlation

```python
interaural_cross_correlation(
    left: Signal | NumericArrayLike,
    right: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    window: tuple[float, float | None] = (0.0, None),
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> InterauralCorrelationResult
```

Interaural cross correlation of a binaural response, per band.

ISO 3382-1:2009, Equation (B.1) defines the normalised function

$$
\mathrm{IACF}_{t_1,t_2}(\tau) = \frac{\int_{t_1}^{t_2} p_\mathrm{l}(t)\, p_\mathrm{r}(t + \tau)\ \mathrm{d}t} {\sqrt{\int_{t_1}^{t_2} p_\mathrm{l}^2(t)\ \mathrm{d}t \int_{t_1}^{t_2} p_\mathrm{r}^2(t)\ \mathrm{d}t}}
$$

and Equation (B.2) takes the coefficient from it:

$$
\mathrm{IACC}_{t_1,t_2} = \max \left| \mathrm{IACF}_{t_1,t_2} \right| \quad \text{for } -1\ \mathrm{ms} < \tau < +1\ \mathrm{ms}
$$

Both the square root and the modulus are printed, and both matter. The
root is what bounds the function by one; a text layer that drops it
leaves a quantity that is not a correlation at all. The modulus is what
makes two anti-phase ears give 1 rather than 0, which is the answer that
matches what they describe, two signals as dissimilar as they can be
only in sign.

B.4 puts three windows to it. The general form runs from the direct
sound to a time of the order of the reverberation time, which is the
default here; [`IACC_EARLY_WINDOW_S`](/reference/api/rooms/auditorium/#iacc_early_window_s) is the early coefficient and
[`IACC_LATE_START_S`](/reference/api/rooms/auditorium/#iacc_late_start_s) starts the reverberant one. Time zero is the
direct sound, found on the broadband response of each ear (A.3.4) and
taken from the ear it reaches first, so that a listener turned away from
the source does not move it, or given as `onset_time_s` for both. A
window from zero opens 1 ms before it.

**The window is cut before the responses are filtered** (A.3.4): the two
ears are cut to the window on the broadband responses, each cut is
filtered alone, and the correlation is taken over the whole of what the
band filter gives back. A window laid over filtered responses instead
holds what the filter delayed into it from before, which in the 125 Hz
octave band is most of an 80 ms window.

Each of those cuts puts a step into every band, and in a band that holds
little beside the rest of the response it is most of what the filter
delivers. The coefficient is NaN where, in either ear, the cuts at the
limits of the window deliver more than half of what the band holds of that
ear, as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) withholds its readings. An
open window is asked its lower limit alone. Under that level the
coefficient is given and can be off: two ears of T = 1.8 s low-passed at
250 Hz read 0.12 at 500 Hz, where they hold 0.08.

**An open window stops at the background noise.** B.4 prints its upper
limit as infinity and reads it as "a time of the order of the
reverberation time"; here it is the point at which the fitted decay of
the band meets the noise (5.3.3) in the ear that reaches it first, past
which the two ears hold their own noise and nothing of the room. A band
that never reaches its noise is correlated to the end of the record.

**So is a band whose line met its own decay.** In a record cut some tenths of a
second after the direct sound the line can be that of the direct sound, and the
level it meets a few milliseconds later the decay itself. A level met in the first
80 ms is taken for that unless the response is shown to keep a level by then; one
no more than 10 dB over what the band holds before its direct sound, or met in a
record that holds nothing there to compare with, only where the response is shown
to fall over the second half of the record. A level met later is taken for it
where it stands those 10 dB over and nothing shows that the response has stopped
falling. Either ear closes the window for both: it runs to the end where neither has
met its background before.

A response falls on by its slowest bands, and a band that decays much faster can have
met its noise by then. Its window closes there where, from the level it met to its last
sample, it falls less than half as fast as the response and no decay is seen in it.
Few samples past that level can mislead this either way, with no warning that says so:

- A band that met its noise can be correlated into it. In 18 synthetic pairs of T = 2 s
  or 3 s under 350 Hz and 0.15 s to 0.4 s from 700 Hz up, cut 0.15 s to 1 s after the
  direct sound over a noise 10 dB to 40 dB under their reverberation, that takes 34 of
  5184 octaves from 1 kHz up more than 0.075 off the pair without noise, by up to
  0.20. From 80 ms on it takes 59, by up to 0.40, and 178 more, by up to 0.81, of
  windows that would be NaN closed at the level.
- A band that decays more than about twice as slowly as the response can be closed at
  the level it met while it decays, and holds then little but the direct sound. In 160
  synthetic pairs of five rooms whose T is four to seven times as long in one octave
  as in another from 63 Hz to 8 kHz, cut 0.12 s to 0.6 s after the direct sound over a
  noise 50 dB down, that takes 8 of 6720 octaves more than 0.075 off the pair without
  noise, by up to 0.23, and leaves 11 as NaN from 80 ms on.

A short record is seldom shown to fall: with nothing before its direct
sound, or cut where its decay stands within those 10 dB, its window can still close
on the direct sound, with a coefficient near 1, and with no warning unless the
other ear is shown to decay on.

The coefficient of a record cut while it decays is that of the samples it holds.
From the direct sound on it comes out high, for the direct sound and the first
reflections weigh more in it than in that of the whole response: two ears of
T = 4 s cut after 0.15 s read about 0.2 over it. From 80 ms on it can come out
either way. A warning names the bands where the decay that is missing, counted from
the rate the two ears fall at, can move the coefficient by more than 0.075. It says
what can be missing and not what is: of the octaves that lie within 0.075 of the
whole response it names about half in records cut 0.15 s after the direct sound,
about one in ten in those cut after 0.3 s and few from 0.5 s on. It can also miss
a band, where strong reflections that come in after the first 40 ms make the
response fall faster than its decay does: of 73 measured pairs of ears cut from
0.15 s to 1 s, it names 72 of the 86 octaves that are off from the direct sound on,
and 81 of the 115 that are off from 80 ms on.

A band shown to hold a later sound in an ear is read there as the record cut before
that sound, as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads it, so an open
window closes before it, with a warning.

**A window that closes is correlated whole**, with any later sound inside it:
the record cannot tell whether that sound belongs to the response (4.2.2.3).
Where a band holds such a sound inside the window, as
[`phonometry.room.stage_support`](/reference/api/rooms/auditorium/#stage_support) finds it, and the coefficient is more than
0.075 away from that of the window closed before it, the just noticeable
difference B.4 assumes, a warning names the band, however little the sound adds to
the level of an ear. A window that opens after the sound comes in holds nothing to
compare with, and its band is named where the sound moves its level in an ear by
more than 1 dB. The coefficient is given, since most of what such a window holds
can still be the response: two ears of T = 0.4 s, each with a sound of its own
under 400 Hz from 0.8 s on, read 0.57 up to 1 s in the 250 Hz octave, for the
0.76 of the two decays. A later sound of a record that goes back to its
background after it is not told, nor is one inside the 80 ms of the early window,
nor one so loud that the band shows no decay to fit beside it: 6 dB over the
first 50 ms of the decay, such sounds leave 0.13 in the 125 Hz octave up to 1 s,
for the 0.73 of the two decays.

**Parameters**

| Name | Description |
| :--- | :--- |
| `left` | Impulse response at the entrance to the left ear canal (1D). |
| `right` | Impulse response at the entrance to the right ear canal (1D), of the same length. Either ear may be an [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference, read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5). |
| `fs` | Sample rate in Hz. Required for bare arrays; a [`Signal`](/reference/api/io/io/#signal) brings its own. |
| `window` | `(t_1, t_2)` in seconds from the direct sound, with `t_2` `None` for the open end: the point at which the band meets its background noise, or the end of the response where it never does or the record ends before it has. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the octave bands 125 Hz to 4 kHz, which is the range B.4 names. `None` correlates the broadband responses. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of both records. `None` finds it in each ear, the first sample of its squared broadband response within 20 dB of its maximum, and takes the earlier of the two. |

**Returns:** An [`InterauralCorrelationResult`](/reference/api/rooms/auditorium/#interauralcorrelationresult) with one entry per band. A band that meets its noise before an open window starts has nothing to correlate, and its coefficient, delay and function are NaN.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a response is not one-dimensional or is silent, if the two channels are of different lengths, if the window starts before the direct sound or is empty or reversed, if the record ends before the window starts, if a band has no energy inside it, or if `onset_time_s` falls outside either record. |
| TypeError | if `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when the start of the direct sound was searched for and the maximum of the ear it is taken from is less than 35 dB above the noise before it, so that the start the window is counted from cannot be told from the background; when an ear holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; when the window runs to the end and either ear ends under the background its decay met, faded out or gated, so that every band is correlated up to where it is read to end (ISO 3382-1:2009, 4.2.2.3); when the window runs to the end and a band is shown to hold a later sound in either ear, or to rise to the level the record ends at over its background, so that the window closes before it; when the window runs to the end of a record cut while a band decays in either ear, and the decay it lacks can move the coefficient of that band by more than 0.075, said once, of every such band; when digital silence follows a record that ends over its background, and a band of either ear keeps, within the window, a sound it rises to or the level its decay line met, or an open window leaves out what the band holds after a background it met before its end; when a window that closes runs past the lag up to which the recording either ear was deconvolved from holds what its reference played in a band, or one that runs to the end opens past it, which leaves that band unread (NaN) (ISO 18233:2006, B.2); when a window that closes holds, in either ear, a sound that is not the decay of the response and moves the coefficient of a band by more than 0.075, or the level of a window that opens after it by more than 1 dB, said once, of every such band; and when the coefficient of a band is withheld (NaN) because the cuts of the window deliver more than half of what the band holds of an ear (A.3.4), said of the lowest such band. |

## InterauralCorrelationResult

```python
InterauralCorrelationResult(
    frequencies: NDArray[np.float64] | None,
    coefficient: NDArray[np.float64],
    delay: NDArray[np.float64],
    lag: NDArray[np.float64],
    correlation: NDArray[np.float64],
)
```

Per-band interaural cross correlation (ISO 3382-1:2009, Annex B).

`frequencies` holds the exact band centre frequencies in Hz, or is
`None` for a broadband measurement. `coefficient` is the IACC of
Equation (B.2), the largest magnitude the normalised correlation
function reaches inside the +/-1 ms search window, and `delay` the lag
in seconds at which it reaches it: positive when the right ear is the
later of the two, because (B.1) evaluates the right channel at
$t + \tau$.

`lag` and `correlation` carry the function itself over the search
window, one row per band, so it can be drawn rather than summarised.
B.4 assumes a just-noticeable difference of 0.075.

### InterauralCorrelationResult.plot()

```python
InterauralCorrelationResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the correlation function over the search window, per band.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## late_lateral_average

```python
late_lateral_average(levels: NumericArrayLike) -> float
```

Frequency-average the late lateral level over its four octave bands.

ISO 3382-1:2009, Equation (A.17):

$$
L_{J,\mathrm{avg}} = 10 \lg \left[ 0.25 \sum_{i=1}^{4} 10^{L_{J_i}/10} \right] \ \mathrm{dB}
$$

The 0.25 is one quarter, so this is an energy **mean** and four equal
band values return that value unchanged. It is the one exception
footnote a of Table A.1 makes: every other quantity in that table is
averaged arithmetically over its bands, and only $L_J$ is averaged
over energy. The four bands are the 125 Hz, 250 Hz, 500 Hz and 1 kHz
octaves, in that order.

**Parameters**

| Name | Description |
| :--- | :--- |
| `levels` | The four octave-band values of $L_J$, in dB, in the order of [`LATE_LATERAL_AVERAGE_BANDS_HZ`](/reference/api/rooms/auditorium/#late_lateral_average_bands_hz). |

**Returns:** $L_{J,\mathrm{avg}}$ in dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If four values are not given, or they are not finite. |
| TypeError | if `levels` holds a text or a value that is not a real number. |

## LATE_LATERAL_AVERAGE_BANDS_HZ

*Constant* (`tuple`).

```python
LATE_LATERAL_AVERAGE_BANDS_HZ = (125.0, 250.0, 500.0, 1000.0)
```

## late_lateral_sound_level

```python
late_lateral_sound_level(
    ir: Signal | NumericArrayLike,
    lateral_ir: Signal | NumericArrayLike,
    reference_ir: Signal | NumericArrayLike | None = None,
    fs: float | None = None,
    *,
    reference_level: NumericArrayLike | None = None,
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> LateLateralResult
```

Late lateral sound level of a measured response, per band.

ISO 3382-1:2009, Equation (A.16), the level of the lateral energy that
arrives after the early window, against the same free-field reference
the sound strength uses:

$$
L_J = 10 \lg \frac{\int_{0.080}^{\infty} p_\mathrm{L}^2(t)\ \mathrm{d}t} {\int_{0}^{\infty} p_{10}^2(t)\ \mathrm{d}t} \ \mathrm{dB}
$$

Where $J_\mathrm{LF}$ is a fraction and cancels its own
calibration, $L_J$ is a level and does not: it needs the
calibrated omnidirectional source of A.2.1 and a free-field reference,
which reaches this function the same two ways it reaches
[`sound_strength`](/reference/api/rooms/auditorium/#sound_strength). It also needs the relative sensitivity of the
two microphones to have been calibrated in a free field (A.3.2).
Where the two lobes of the figure-of-eight differ, the energies of two
orientations of it are averaged, not the levels, as
[`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction) says of the fractions:
$10 \lg$ of the mean of $10^{L_J / 10}$.

**Time zero comes from the omnidirectional response**, for the reason
given under [`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction): a figure-of-eight
microphone aimed as A.2.5 asks has no direct sound to trigger on, and an
80 ms boundary placed on its first reflection is not the printed one.
`ir` supplies that time zero, found on its broadband response (A.3.4)
or given as `onset_time_s`, and nothing else.

**The lateral response is cut at 80 ms before it is filtered** (A.3.4,
A.3.5): each band holds the energy its filter delivers when it is fed
the broadband lateral response from 80 ms on. The integral is open, so it
is closed the way the sound strength closes its own: it stops where the
fitted decay of the band meets the background noise, the noise power is
subtracted up to there, and the tail cut off is added back with the
fitted rate (5.3.3, Equation (3)), but for a band read as one decay and
truncated less than 15 dB under its energy, which is given none. A band that shows no decay is asked
what it ends at as [`sound_pressure_exposure_level`](/reference/api/rooms/auditorium/#sound_pressure_exposure_level) asks it, once
for the whole response. A band whose lateral response meets
its noise before the 80 ms boundary has nothing left to measure and
comes back NaN. A band whose lateral response holds nothing after 80 ms
has the level of no energy, minus infinity, unless the recording it was
deconvolved from stops holding that band before then: what the room gave
after 80 ms was not recorded, and the level is NaN with an advisory. So it
is in a band where the cut at 80 ms delivers of itself more than half of
what the band holds of the lateral response, or where the cut that opens
the reference does of the reference
([`sound_pressure_exposure_level`](/reference/api/rooms/auditorium/#sound_pressure_exposure_level)).

Equation (A.16) is read to the end of what the band holds: A.2.5 asks no
decay range of the lateral response, as A.2.1 asks 30 dB of that of the
sound strength, so a lateral response cut short is not said to be.

**From a first-order Ambisonic (B-format) recording**, the lateral
response is the figure-of-eight steered as
[`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction) says, with its null at the source
and unit gain on its axis. `ir` gives the time zero alone, so the gain
of W does not matter here. The lateral channel does: FuMa and SN3D
record X, Y and Z at unit gain, and N3D at $\sqrt{3}$, which
passed as it is reads $L_J$ 4.77 dB high, $10 \lg 3$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Impulse response measured with the omnidirectional microphone at the measurement point (1D), for its direct sound. |
| `lateral_ir` | Impulse response measured at the same point with a figure-of-eight microphone whose null points at the source (1D). An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference is read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5); an array is read as any measured response. |
| `reference_ir` | Impulse response of the same source at 10 m in a free field (1D). Mutually exclusive with `reference_level`. |
| `fs` | Sample rate in Hz. Required for bare arrays; a [`Signal`](/reference/api/io/io/#signal) brings its own. |
| `reference_level` | The free-field reference exposure level $L_{pE,10}$ in dB, as a scalar or one value per band. Mutually exclusive with `reference_ir`. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the octave bands 125 Hz to 4 kHz. Equation (A.17) averages this quantity over 125 Hz to 1 kHz. `None` measures the broadband responses. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of `ir`: the time zero of both hall records, the one [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) takes of `ir`. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. It does not time `reference_ir`, whose start is always the one found on it: for a free-field response whose start has to be given, pass `sound_pressure_exposure_level(reference_ir, fs, limits=..., fraction=..., onset_time_s=...)` as `reference_level`, with the `limits` and the `fraction` of this call: levels of other bands are refused only where their number differs. The noise of the free-field response is looked at only where it is passed as `reference_ir`, so check there that no band is named for it. |

**Returns:** A [`LateLateralResult`](/reference/api/rooms/auditorium/#latelateralresult) with one entry per band.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If neither or both reference forms are given, if a response is not one-dimensional or is silent, if the two hall responses are of different lengths, if they are too short to reach the 80 ms boundary, or if `onset_time_s` falls outside the record. |
| TypeError | if `reference_level` holds a text or a value that is not a real number, or `fraction` or `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when a band of `reference_ir` stands less than 30 dB above its background noise, so that its level rests on the estimate of that noise; when the start of the direct sound of `ir` or of `reference_ir` was searched for and the maximum of that response is less than 35 dB above the noise before it, so that the start, which the 80 ms are counted from, cannot be told from the background; when `lateral_ir` or `reference_ir` holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; when `lateral_ir` or `reference_ir` ends under the background its decay met, faded out or gated, so that every band is integrated to where it is read to end (ISO 3382-1:2009, 4.2.2.3); in either of those two, when a band is read up to a later sound, or before it rises to the level its record ends at over its background (4.2.2.3), or keeps the level it ends at as a sound of its own, or when a band is integrated past a later sound, and that moves its level by more than the 1 dB of the just noticeable difference of G (Table A.1); in either, when a band with no decay to fit ends over the background its record holds before the direct sound, and the level it ends at would move it by as much (4.2.2.3); when digital silence follows a record that ends over its background, and a band keeps a sound it rises to or the level its decay line met, or leaves out what it holds after a background it met before its end, each said once of the lowest such band; when `lateral_ir` was deconvolved from a recording that stops holding a band before the 80 ms, so that its level is NaN; when a level is withheld (NaN) because the cut at 80 ms of `lateral_ir`, or the one that opens `reference_ir`, delivers more than half of what the band holds of that response (A.3.4), said of the lowest such band of each. |

## LATE_LATERAL_START_S

*Constant* (`float`).

```python
LATE_LATERAL_START_S = 0.08
```

## LATE_SUPPORT_WINDOW_S

*Constant* (`tuple`).

```python
LATE_SUPPORT_WINDOW_S = (0.1, 1.0)
```

## LateLateralResult

```python
LateLateralResult(
    frequencies: NDArray[np.float64] | None,
    levels: NDArray[np.float64],
    reference_level: NDArray[np.float64],
)
```

Per-band late lateral sound level (ISO 3382-1:2009, A.2.5).

`frequencies` holds the exact band centre frequencies in Hz, or is
`None` for a broadband measurement. `levels` is
$L_J$ in dB (Equation (A.16)) and `reference_level` the sound
pressure exposure level of the free-field response at 10 m it is
referred to, however that was obtained. Table A.1 gives
$L_J$ a typical range of -14 dB to +1 dB over the 125 Hz to 1 kHz
octave bands and no just-noticeable difference at all: "Not known".

### LateLateralResult.plot()

```python
LateLateralResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the per-band late lateral level against the Table A.1 range.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## LATERAL_WEIGHTINGS

*Constant* (`tuple`).

```python
LATERAL_WEIGHTINGS = ('squared', 'cosine')
```

## LateralEnergyResult

```python
LateralEnergyResult(
    frequencies: NDArray[np.float64] | None,
    energy_fraction: NDArray[np.float64],
    weighting: Literal['squared', 'cosine'],
)
```

Per-band early lateral energy fraction (ISO 3382-1:2009, A.2.4).

`frequencies` holds the exact band centre frequencies in Hz, or is
`None` for a broadband measurement. `energy_fraction` is
$J_\mathrm{LF}$ or $J_\mathrm{LFC}$ depending on
`weighting`, which is `"squared"` for Equation (A.14) and
`"cosine"` for Equation (A.15). Both are dimensionless and Table A.1
gives them a just-noticeable difference of 0.05 and a typical range of
0.05 to 0.35 over the 125 Hz to 1 kHz octave bands.

**Attributes**

| Name | Description |
| :--- | :--- |
| `weighting` | One of `"squared"` or `"cosine"`. |

### LateralEnergyResult.plot()

```python
LateralEnergyResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the per-band lateral fraction against the Table A.1 range.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## MAX_DIRECTIVITY_STEP_DEG

*Constant* (`float`).

```python
MAX_DIRECTIVITY_STEP_DEG = 12.5
```

## MAX_SOURCE_DIRECTIVITY_DEVIATION_DB

*Constant* (`mapping`).

```python
MAX_SOURCE_DIRECTIVITY_DEVIATION_DB = {125.0: 1.0, 250.0: 1.0, 500.0: 1.0, 1000.0: 3.0, 2000.0: 5.0, 4000.0: 6.0}
```

## MID_FREQUENCY_OCTAVES_HZ

*Constant* (`tuple`).

```python
MID_FREQUENCY_OCTAVES_HZ = (500.0, 1000.0)
```

## MID_FREQUENCY_THIRD_OCTAVES_HZ

*Constant* (`tuple`).

```python
MID_FREQUENCY_THIRD_OCTAVES_HZ = (400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0)
```

## min_receiver_positions

```python
min_receiver_positions(
    seats: float | np.floating[Any] | np.integer[Any],
) -> float

min_receiver_positions(
    seats: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

min_receiver_positions(
    seats: NumericArrayLike,
) -> float | NDArray[np.float64]
```

Fewest microphone positions a hall of a given size wants (Table A.2).

ISO 3382-1:2009, Table A.2 prints three pairs, 500 seats to 6 positions,
1 000 to 8 and 2 000 to 10. They lie exactly on a straight line in the
logarithm of the seat count, two positions per doubling:

$$
N_\mathrm{min} = 6 + 2 \lg_2 (S / 500)
$$

which reproduces all three printed integers to the last bit. A.4 caps
what that line may be used for: it asks for "a minimum of between 6 and
10 representative microphone positions", so the result is clamped to the
range the table covers, and this function will not extrapolate a
5 000-seat arena to thirteen positions on the strength of three rows.

A.4 also says the positions are to be evenly distributed over all
audience seating areas, and that a hall broken into separate areas such
as balconies and under-balcony areas will need more than this.

**Parameters**

| Name | Description |
| :--- | :--- |
| `seats` | The number of seats in the hall. |

**Returns:** The minimum number of positions, not rounded, clamped to the 6 to 10 the table and A.4 between them authorise; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a seat count is not a positive, finite number. |
| TypeError | if `seats` holds a text or a value that is not a real number. |

## MIN_REFERENCE_DISTANCE_M

*Constant* (`float`).

```python
MIN_REFERENCE_DISTANCE_M = 3.0
```

## octave_pair_averages

```python
octave_pair_averages(
    values: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
) -> dict[str, float]
```

The low, mid and high pair averages of ISO 3382-1:2009, A.5.

A more concise presentation than a full band table: the 125 Hz and
250 Hz results averaged into a low-frequency one, 500 Hz and 1 kHz into
a mid-frequency one, and 2 kHz and 4 kHz into a high-frequency one, all
arithmetically.

This is a different product from the single number of
[`single_number_average`](/reference/api/rooms/auditorium/#single_number_average), and the two must not be confused. They
coincide for the five quantities Table A.1 averages over 500 Hz and
1 kHz, and they do not for the lateral ones, whose single number spans
four bands. A.5 also warns that lateral energy fractions in the 4 kHz
octave are not usually thought to be subjectively important, so the high
pair means little for them.

**Parameters**

| Name | Description |
| :--- | :--- |
| `values` | Per-band values, one per entry of `frequencies`. |
| `frequencies` | The band centre frequencies in Hz. |

**Returns:** `{"low": ..., "mid": ..., "high": ...}` in the values' unit.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the two arrays disagree in length, or if the band axis does not carry all six octaves from 125 Hz to 4 kHz. |
| TypeError | if `frequencies` or `values` holds a text or a value that is not a real number. |

## OCTAVE_PAIRS_HZ

*Constant* (`mapping`).

```python
OCTAVE_PAIRS_HZ = {'low': (125.0, 250.0), 'mid': (500.0, 1000.0), 'high': (2000.0, 4000.0)}
```

## PerceptibleDifference

```python
PerceptibleDifference(
    symbol: Literal['G', 'EDT', 'C80', 'D50', 'Ts', 'J_LF', 'J_LFC', 'L_J'],
    first: NDArray[np.float64],
    second: NDArray[np.float64],
)
```

Two values of a quantity against its just-noticeable difference (Table A.1).

The comparison is absolute for every quantity but the early decay time,
whose JND the table prints as "Rel. 5 %", a fraction of the value rather
than a difference in seconds. The JND and the answer are read from the
symbol and the two values, so they are not fields: a record cannot be
built against another JND.

**Attributes**

| Name | Description |
| :--- | :--- |
| `symbol` | The quantity, as [`TABLE_A1`](/reference/api/rooms/auditorium/#table_a1) keys it, or `"J_LFC"`. One of `"G"`, `"EDT"`, `"C80"`, `"D50"`, `"Ts"`, `"J_LF"`, `"J_LFC"` or `"L_J"`. |
| `first` | One value, in the quantity's unit. |
| `second` | The other, of the same shape. |

### PerceptibleDifference.different

*property*

Whether the two differ by at least the JND, everywhere they are given.

A listener could then be expected to hear it. A relative JND is a
fraction of the mean of the two, the reading that does not depend on
which one is called the reference. Judged settled: 1.95 and 2.05 s
differ by the 0.1 s of a JND in decimal whichever side of it the
subtraction lands.

### PerceptibleDifference.just_noticeable_difference

*property*

The JND Table A.1 prints, a fraction of the value when it is relative.

### PerceptibleDifference.relative

*property*

Whether the JND is a fraction of the value (only EDT, "Rel. 5 %").

## REFERENCE_DISTANCE_M

*Constant* (`float`).

```python
REFERENCE_DISTANCE_M = 10.0
```

## reverberation_room_reference_level

```python
reverberation_room_reference_level(
    reverberation_room_level: float | np.floating[Any] | np.integer[Any],
    absorption_area: float | np.floating[Any] | np.integer[Any],
) -> float

reverberation_room_reference_level(
    reverberation_room_level: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    absorption_area: NumericArrayLike,
) -> NDArray[np.float64]

reverberation_room_reference_level(
    reverberation_room_level: float | np.floating[Any] | np.integer[Any],
    absorption_area: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

reverberation_room_reference_level(
    reverberation_room_level: NumericArrayLike,
    absorption_area: NumericArrayLike,
) -> float | NDArray[np.float64]
```

Free-field reference level at 10 m from a reverberation-room measurement.

ISO 3382-1:2009, Equation (A.5):

$$
L_{pE,10} = L_{pE} + 10 \lg (A/S_0) - 37\ \mathrm{dB}
$$

with $S_0 = 1$ m². The route exists because a room 10 m across
and anechoic is rarer than a reverberation room: the source is measured
in the diffuse field instead, and the absorption area converts that
reading into the free-field one. `A` follows from the room's
reverberation time through Sabine's formula, Equation (A.6), which the
library publishes as
[`phonometry.room.sabine_absorption_area`](/reference/api/rooms/steady-field/#sabine_absorption_area). Watch the constant when
reproducing a hand calculation: (A.6) prints $A = 0.16\,V/T$,
which is $24 \ln 10 / c_0$ at $c_0 = 345.4$ m/s, while
that function defaults to 343 m/s and so to 0.1611. The difference moves
$10\lg(A/S_0)$ by 0.030 dB; pass `speed_of_sound=345.39` to get
the printed constant back.

The printed 37 dB is $10\lg(1600\pi) = 37.0127$ dB rounded;
see the module docstring for what that rounding costs.

(A.5) also carries no Waterhouse correction, unlike the reverberation-room
sound power method of ISO 3741 that it otherwise mirrors. The omitted
$10\lg(1 + S\lambda/8V)$ is worth over a decibel in the 125 Hz
band of a small room, above the 1 dB just-noticeable difference Table A.1
gives G. That is a property of the printed method, and this function
reproduces the method rather than quietly improving it.

**Parameters**

| Name | Description |
| :--- | :--- |
| `reverberation_room_level` | Spatial-average sound pressure exposure level measured in the reverberation room, in dB. The standard calls this $L_{pE}$ too, which is the same symbol it gave the level measured in the hall under test a page earlier; substituting (A.5) into (A.1) as printed would cancel the hall out of G altogether. The two roles get different names here, and `docs/ERRATA.md` carries the rest. |
| `absorption_area` | Equivalent sound absorption area of that room, in m², broadcast against `reverberation_room_level`. |

**Returns:** The reference exposure level at 10 m, in dB; a `float` when the level and the absorption area are both numbers; an array of their broadcast shape when one is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the absorption area is not a positive, finite area. |
| TypeError | if `absorption_area` or `reverberation_room_level` holds a text or a value that is not a real number. |

## single_number_average

```python
single_number_average(
    symbol: Literal['G', 'EDT', 'C80', 'D50', 'Ts', 'J_LF', 'J_LFC', 'L_J'],
    values: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
) -> float
```

The Table A.1 single number of one auditorium quantity.

Footnote a of ISO 3382-1:2009, Table A.1 makes this the arithmetical
average over the octave bands the table names for that quantity, with
one exception: the late lateral sound level, which
[`late_lateral_average`](/reference/api/rooms/auditorium/#late_lateral_average) energy-averages through Equation (A.17).
A.5 asks for the index "m" to be applied to the symbol of the result.

The band set is per quantity and is not always the mid pair. The sound
strength, early decay time, clarity, definition and centre time average
the 500 Hz and 1 kHz octaves; the lateral quantities average 125 Hz to
1 kHz, four bands. A.5 prints both cases as examples for exactly that
reason, $G_\mathrm{m}$ over two bands and $J_\mathrm{LFm}$ over
four, and an accessor that hard-codes the mid pair is wrong for half the
table.

**Parameters**

| Name | Description |
| :--- | :--- |
| `symbol` | The quantity, as [`TABLE_A1`](/reference/api/rooms/auditorium/#table_a1) keys it. `"J_LFC"` is taken too: Table A.1 prints the early lateral energy fraction as one row, "J_LF or J_LFC", so both weightings of [`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction) share its four bands, its just-noticeable difference and its typical range. One of `"G"`, `"EDT"`, `"C80"`, `"D50"`, `"Ts"`, `"J_LF"`, `"J_LFC"` or `"L_J"`. |
| `values` | Its per-band values, one per entry of `frequencies`. |
| `frequencies` | The band centre frequencies in Hz, as a result carries them. |

**Returns:** The single number, in the quantity's own unit.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the symbol is not one Table A.1 prints, if the two arrays disagree in length, or if the band axis does not carry every band the quantity averages. |
| TypeError | if `symbol` is not a text, or `frequencies` or `values` holds a text or a value that is not a real number. |

## sound_pressure_exposure_level

```python
sound_pressure_exposure_level(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: None,
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> float

sound_pressure_exposure_level(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: tuple[float, float] = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> NDArray[np.float64]
```

Sound pressure exposure level of an impulse response, per band.

ISO 3382-1:2009, Equation (A.2):

$$
L_{pE} = 10 \lg \left[ \frac{1}{T_0} \int_0^{\infty} \frac{p^2(t)}{p_0^2} \mathrm{d}t \right] \ \mathrm{dB}
$$

with $T_0 = 1$ s and $p_0 = 20$ uPa. Time zero is the start
of the direct sound (A.2.1), found once on the broadband response
(A.3.4) or given as `onset_time_s`, and shared by every band, and the
integral opens 1 ms before it, so that its edge falls in the background
and not inside the rise of the direct sound.

The response is windowed before it is filtered (A.3.4, A.3.5): each band
holds the energy its filter delivers when it is fed the broadband
response from that point on, the ringing of the filter included, so a
record that stops a few milliseconds after its direct sound still gives
the whole energy of its lowest band. The integral stops where the fitted
decay of the band meets its background noise, the noise power is
subtracted up to there, and the tail cut off is added back with the
fitted rate (5.3.3, Equation (3)). A record that ends on its last sample
while the band still decays is continued along the fitted decay from
there. A band read as one decay and truncated less than 15 dB under its
energy is given no tail, as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) gives none
to its C50, C80, D50 and Ts: a line drawn through so little of a decay is not a
rate to continue it at. The level is then that of the samples of the band, low
by what the record does not hold. A band not read as one decay, as of a record
whose sound stops, keeps the tail its line gives it. So does one of a response
deconvolved from a sweep, stopped where the recording stops holding it, and one
that holds few decibels of its decay before that stop is uncertain by it: with sweeps of 1.5 s to
6 s stopped 0.05 s to 0.2 s after their end, in rooms of 1.2 s to 5 s, such levels
lay up to 1.8 dB over the room in octaves and up to 4.7 dB in one-third octaves,
and nearer to it in the mean than with no tail.

The cut that opens the window puts a step into every band. In a band that
holds little beside the rest of the response, as above a source that plays
no high frequencies, that step is most of what the filter delivers: the
level is NaN where the cut delivers more than half of what the band holds,
as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) withholds its readings, and an
`AuditoriumWarning` names the band.

A record tells by its exact zeros when there is nothing to subtract or
to continue. One that 16 zeros or more follow was recorded whole: where
its band meets no noise floor, or meets the level a window laid over its
decay ended at and not a background that was there before its direct
sound too, the integral is the energy of its samples and nothing is
taken out or added. One made of separate arrivals with digital silence
between them has no background noise and no decay to fit: it is
integrated whole as well, whether it ends in silence or on its last
arrival. A record stored on integers whose background noise lies under
half a step also rounds most of its noise to zero; the rest, a dense
scatter one step high, is taken for the noise it is.

A band that shows no decay to fit, in a record that ends at the level of
the noise before its direct sound, is buried in its background, as the
low bands of a free-field arrival are when the noise lies 45 dB under
the peak of the record. Nothing can be truncated there, so the noise
power is subtracted from every sample to the end of the record and
nothing is added. A band truncated less than 15 dB under its energy whose line
met no noise within such a record is read as one that shows no decay, here and
below. The level is then right in the mean, and one record scatters about it with a
standard deviation of up to 2 dB and by up to 4 dB, where integrated whole it grew
with the length of the record. A band left with no energy is NaN.

A band of a record that sounds again after its decay is read as the record
cut where it first does so reads it where it is shown to hold that later
sound, as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads it, with a decay
line or without one: 5.3.3 reads a band up to its t1, and the later sound
is left out.

Any other band is asked first whether what it ends at is its background,
and in two cases keeps what that would take from it. In a record that
sounds again after its decay, a band with no decay to fit that is shown to
end over the background before the direct sound is read up to where the
record sounds again as well. One that the record cut there finds buried in
its noise is not shortened: that background is louder after the direct
sound than before it, and the level is taken from every sample up to its
end. In a record of one
decay, a band shown to end over what it holds before the direct sound, and
to decay all the way to that end, ends in a sound of its own, and nothing
is taken from it or added. One that holds no more than that level, or keeps
it, goes flat at it or comes up to it, ends in a background louder than the
one before the direct sound, and has it taken out. Shown to end over its
background means over twice it, with 99 % confidence on the scatter of two
mean powers read over stretches of those lengths. A record with nothing
before its direct sound cannot be asked for the second, nor can the
broadband response for either. A recording of the background made with the
same microphone, gain and sample rate, and deconvolved as the response was,
put in front of it gives it that background:
`np.concatenate([background, ir])`, half a second of it. It does not give
back what the cut took: in a measured chapel cut 0.51 s after its direct
sound it takes the 125 Hz octave from 2.1 dB to 2.4 dB low to 0.4 dB to
0.6 dB, and leaves that of 500 Hz 4.0 dB to 4.5 dB low, with nothing said
of it. That is for an array. An
[`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) joined so becomes one, and is
read on past what its recording holds of each band: in rooms of 5 s whose
direct sound holds a tenth of the energy of the decay, recorded until 0.05 s
after a sweep of 3 s, the 4 kHz octave is then 0.8 dB low, with nothing said,
where the result reads it within 0.3 dB of the room. For a result, start
recording half a second before the sweep does and join nothing.

A.2.1 asks the upper limit to lie at or beyond the point where the decay curve has
fallen 30 dB, and [`sound_strength`](/reference/api/rooms/auditorium/#sound_strength) raises [`AuditoriumWarning`](/reference/api/rooms/auditorium/#auditoriumwarning) with the
bands of a room response that do not reach it, or when a band of its free-field
reference stands less than 30 dB over its noise. A `truncation_level` of
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) above -30 dB shows such a band, but one
under it does not show 30 dB of decay where the direct sound stands that far over a
decay the record cuts sooner. [`sound_strength`](/reference/api/rooms/auditorium/#sound_strength) counts that band too where what
the record holds past the direct sound is more of the decay, worth more than 1 dB of
its level: with nothing before the direct sound, where it is shown to go on falling.
This function says nothing of either and evaluates whatever it is given, because the
same equation is (A.3) applied to a free-field response, which has no reverberant
decay to reach 30 dB of. The response of a chapel cut 0.51 s after its direct sound,
over noise 46 dB under it, reads 1.4 dB to 4.5 dB low in the octaves 125 Hz to 1 kHz
with nothing before the direct sound, and 0.4 dB to 4.1 dB low with 0.5 s of the
noise before it; [`sound_strength`](/reference/api/rooms/auditorium/#sound_strength) of the same record warns and names the band.

A record that holds a background before its direct sound and ends over it
does not show the final background level that ISO 3382-1:2009, 4.2.2.3
asks of it. A band of it that rises to that level is read as the record cut
before reads it, and one whose decay line met its own decay has nothing
taken off, as in [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters). An
`AuditoriumWarning` names the lowest band cut where what was left out
would add more than 1 dB to its level; one cut for its C80 or Ts alone is
read so with nothing said here, and
[`room_parameters`](/reference/api/rooms/acoustics/#room_parameters) warns of it. Any other band that
shows no decay to fit has nothing taken off and nothing added, and an
`AuditoriumWarning` names the lowest where the level it ends at, taken
from every sample, would move it by more than 1 dB.
Where digital silence follows the record it can be a window laid over a
decay, and its bands are read as [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters)
reads them: one that rises is cut only where that leaves a record that ends
in the background held before the direct sound, and one read as recorded holds
what it ends at. An `AuditoriumWarning` names the lowest band that rises and
was not cut, another the lowest whose decay line met the level it ends at, and
a third the lowest read up to a background it met before, where what it holds
after that would move its level by more than 1 dB.

This is the quantity Equations (A.3) to (A.5) also operate on: the same
function applied to the free-field response at 10 m gives
$L_{pE,10}$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Measured impulse response (1D). A [`phonometry.io.Signal`](/reference/api/io/io/#signal) brings its calibration, which is applied; a bare array is read as pascals, so its exposure level is only referenced to 20 uPa if the samples already are. An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference is read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5); an array is read as any measured response. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). `None` integrates the broadband response as a single band. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of `ir`. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. |

**Returns:** The exposure level in dB, one entry per band, or a `float` for a broadband response.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the response is not one-dimensional or is silent, if `limits` is malformed, if a band has no energy, or if `onset_time_s` falls outside the record. |
| TypeError | if `fraction` or `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when the start of the direct sound was searched for and the maximum of the response is less than 35 dB above the noise before it, so that the start of the direct sound cannot be told from the background; when the response holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; when the response ends under the background its decay met, faded out or gated, so that every band is integrated to where it is read to end (ISO 3382-1:2009, 4.2.2.3); when a band is read up to a later sound, or before it rises to the level its record ends at over its background (4.2.2.3), or keeps the level it ends at as a sound of its own, or when a band is integrated past a later sound, and that moves its level by more than the 1 dB of the just noticeable difference of G (Table A.1); when a band with no decay to fit ends over the background the record holds before its direct sound, and the level it ends at would move it by as much (4.2.2.3); when digital silence follows a record that ends over its background, and a band keeps a sound it rises to or the level its decay line met, or leaves out what it holds after a background it met before its end, each said once of the lowest such band; when the level of a band is withheld (NaN) because the cut that opens the window delivers more than half of what the band holds of the response (A.3.4), said of the lowest such band. |

## sound_strength

```python
sound_strength(
    ir: Signal | NumericArrayLike,
    reference_ir: Signal | NumericArrayLike | None = None,
    fs: float | None = None,
    *,
    reference_level: NumericArrayLike | None = None,
    limits: tuple[float, float] | None = (125.0, 4000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> SoundStrengthResult
```

Sound strength G of a measured impulse response, per band.

ISO 3382-1:2009, Equation (A.1):

$$
G = 10 \lg \frac{\int_0^{\infty} p^2(t) \mathrm{d}t} {\int_0^{\infty} p_{10}^2(t) \mathrm{d}t} = L_{pE} - L_{pE,10}\ \mathrm{dB}
$$

Equation (A.7) is the same difference between stationary-source levels
rather than exposure levels, which is why this function accepts the
reference either as a second impulse response or as a level already in
hand: exactly one of `reference_ir` and `reference_level` is
required. A level obtained from
[`free_field_reference_level`](/reference/api/rooms/auditorium/#free_field_reference_level),
[`reverberation_room_reference_level`](/reference/api/rooms/auditorium/#reverberation_room_reference_level) or, through
[`sound_strength_from_power`](/reference/api/rooms/auditorium/#sound_strength_from_power), from the source's power level, goes
in the second slot.

Both responses are read in the same bands and each is integrated from
its own direct sound, as [`sound_pressure_exposure_level`](/reference/api/rooms/auditorium/#sound_pressure_exposure_level) does it,
so a common gain on the pair cancels exactly. `onset_time_s` gives
that of `ir`; the free-field response is always timed from the start
found on it. A gain applied to only one of them does not: the two
recordings must share a calibration, which is the whole reason G needs a
calibrated source where every other measure in Table A.1 does not.

**From a first-order Ambisonic (B-format) recording**, the response is
the pressure, W at unit gain. SN3D and N3D record W at unit gain, and it
goes in as it is. FuMa records it 3 dB down, at $1/\sqrt{2}$ of
the pressure, and passed as it is W reads G 3.01 dB low, unless the
reference was taken through the same channel of the same microphone:
the pressure is $\sqrt{2}\,W$
([`early_lateral_energy_fraction`](/reference/api/rooms/auditorium/#early_lateral_energy_fraction) gives every convention).

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Impulse response measured in the room under test (1D). An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference is read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5); an array is read as any measured response. |
| `reference_ir` | Impulse response of the same source at 10 m in a free field (1D). Mutually exclusive with `reference_level`. |
| `fs` | Sample rate in Hz. Required for bare arrays; a [`Signal`](/reference/api/io/io/#signal) brings its own. |
| `reference_level` | The free-field reference exposure level $L_{pE,10}$ in dB, as a scalar or one value per band. Mutually exclusive with `reference_ir`. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the octave bands 125 Hz to 4 kHz (ISO 3382-1:2009, 5.1). `None` measures the broadband response as a single band. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of `ir`. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. It does not time `reference_ir`, whose start is always the one found on it: for a free-field response whose start has to be given, pass `sound_pressure_exposure_level(reference_ir, fs, limits=..., fraction=..., onset_time_s=...)` as `reference_level`, with the `limits` and the `fraction` of this call: levels of other bands are refused only where their number differs. The noise of the free-field response is looked at only where it is passed as `reference_ir`, so check there that no band is named for it. |

**Returns:** A [`SoundStrengthResult`](/reference/api/rooms/auditorium/#soundstrengthresult) with one entry per band.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If neither or both reference forms are given, if a response is not one-dimensional or is silent, if `reference_level` does not broadcast onto the band axis, or if `onset_time_s` falls outside the record. |
| TypeError | if `reference_level` holds a text or a value that is not a real number, or `fraction` or `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when a band of `ir` decays less than 30 dB before it meets its noise floor or the record ends (ISO 3382-1:2009, A.2.1), with the lowest such band and how many there are; when a band of `reference_ir` stands less than 30 dB above its background noise, so that its level rests on the estimate of that noise; when the start of the direct sound of either response was searched for and the maximum of that response is less than 35 dB above the noise before it, so that the start cannot be told from the background; when either response holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; when either response ends under the background its decay met, faded out or gated, so that every band is integrated to where it is read to end (ISO 3382-1:2009, 4.2.2.3); in either response, when a band is read up to a later sound, or before it rises to the level its record ends at over its background (4.2.2.3), or keeps the level it ends at as a sound of its own, or when a band is integrated past a later sound, and that moves its level by more than the 1 dB of the just noticeable difference of G (Table A.1); when a band with no decay to fit ends over the background its record holds before the direct sound, and the level it ends at would move it by as much (4.2.2.3); when digital silence follows a record that ends over its background, and a band keeps a sound it rises to or the level its decay line met, or leaves out what it holds after a background it met before its end, each said once of the lowest such band; and when a band is withheld (NaN) because the cut that opens the window of either response delivers more than half of what the band holds of it (A.3.4), as [`sound_pressure_exposure_level`](/reference/api/rooms/auditorium/#sound_pressure_exposure_level) says, of the lowest such band. |

## sound_strength_from_power

```python
sound_strength_from_power(
    pressure_level: float | np.floating[Any] | np.integer[Any],
    power_level: float | np.floating[Any] | np.integer[Any],
) -> float

sound_strength_from_power(
    pressure_level: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    power_level: NumericArrayLike,
) -> NDArray[np.float64]

sound_strength_from_power(
    pressure_level: float | np.floating[Any] | np.integer[Any],
    power_level: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

sound_strength_from_power(
    pressure_level: NumericArrayLike,
    power_level: NumericArrayLike,
) -> float | NDArray[np.float64]
```

Sound strength from the source's sound power level.

ISO 3382-1:2009, Equation (A.9):

$$
G = L_p - L_W + 31\ \mathrm{dB}
$$

The third route to G, and the only one that needs no free-field
measurement at all: the 31 dB is the spread of a point source over the
sphere of radius 10 m, $10\lg(4\pi \cdot 100) = 30.9921$ dB,
rounded. A.2.1 asks for the source's power level to be measured to
ISO 3741, which the library implements in
[`phonometry.emission.sound_power`](/reference/api/power/sound-power/).

**Parameters**

| Name | Description |
| :--- | :--- |
| `pressure_level` | Sound pressure level at the measurement point in the room under test, in dB. |
| `power_level` | Sound power level of the source, in dB, broadcast against `pressure_level`. |

**Returns:** The sound strength G, in dB; a `float` when the two levels are numbers; an array of their broadcast shape when one is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `power_level` or `pressure_level` holds a text or a value that is not a real number. |

## SOUND_STRENGTH_POWER_OFFSET_DB

*Constant* (`float`).

```python
SOUND_STRENGTH_POWER_OFFSET_DB = 31.0
```

## SoundStrengthResult

```python
SoundStrengthResult(
    frequencies: NDArray[np.float64] | None,
    strength: NDArray[np.float64],
    exposure_level: NDArray[np.float64],
    reference_level: NDArray[np.float64],
)
```

Per-band sound strength G and the two levels it is the difference of.

`frequencies` holds the exact band centre frequencies in Hz, or is
`None` for a broadband measurement, in which case every array has
length 1. `strength` is G in dB (ISO 3382-1:2009, Equation (A.1)),
`exposure_level` the sound pressure exposure level of the response
measured in the room (Equation (A.2)) and `reference_level` that of
the free-field response at 10 m (Equation (A.3)), however it was
obtained. All three are in decibels and `strength` is exactly
`exposure_level - reference_level`.

### SoundStrengthResult.plot()

```python
SoundStrengthResult.plot(
    ax: None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

SoundStrengthResult.plot(
    ax: Axes,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the per-band sound strength against the Table A.1 range.

With `ax` given, only the strength panel is drawn on it; otherwise a
second panel shows the two levels G is the difference of. Requires
matplotlib (the `[plot]` extra); returns the
`Axes` it drew on, or the tuple of two without `ax`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## source_directivity_limit

```python
source_directivity_limit(center: float) -> float
```

The Table 1 limit for one octave band, in dB.

**Parameters**

| Name | Description |
| :--- | :--- |
| `center` | Nominal octave band centre frequency in Hz. |

**Returns:** The maximum deviation from omnidirectionality the table prints.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If Table 1 has no row for that band. It prints six, 125 Hz to 4 kHz, and a survey in the 63 Hz or 8 kHz octave has no printed limit to be held to rather than the nearest one. |
| TypeError | if `center` is not a single number. |

## STAGE_DIRECT_WINDOW_S

*Constant* (`tuple`).

```python
STAGE_DIRECT_WINDOW_S = (0.0, 0.01)
```

## stage_support

```python
stage_support(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    limits: tuple[float, float] | None = (250.0, 2000.0),
    fraction: int | np.integer[Any] = 1,
    onset_time_s: float | None = None,
) -> StageSupportResult
```

Early and late stage support of a platform response, per band.

ISO 3382-1:2009, Equations (C.1) and (C.2), the reflected energy a
musician hears from the platform against the direct sound of their own
instrument:

$$
\mathrm{ST}_\mathrm{Early} = 10 \lg \frac{\int_{0.020}^{0.100} p^2(t)\ \mathrm{d}t} {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t}\ \mathrm{dB}, \qquad \mathrm{ST}_\mathrm{Late} = 10 \lg \frac{\int_{0.100}^{1.000} p^2(t)\ \mathrm{d}t} {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t}\ \mathrm{dB}
$$

Both are measured with the source and the microphone 1.0 m apart on the
platform, at the same height, with nothing reflecting within 2 m
(C.2.1 and C.2.3). Because they share a denominator, their difference is
a property of the hall alone and does not depend on how loud the direct
sound was.

**Two limits are in the equations and not in the prose.** C.2.1
describes the early support as "the reflected energy within the first
0,1 s", but (C.1) starts at 20 ms, discarding the 10 ms to 20 ms
interval; C.2.2 describes the late support as "the reflected energy
after the first 0,1 s" with no upper bound, but (C.2) stops at one
second, which matters in any hall whose reverberation time is longer
than that. The equations govern, and `docs/ERRATA.md` records the rest.

**Each window is cut before it is filtered** (A.3.4). The direct window
is 10 ms long, and an octave filter at 250 Hz rings for longer than
that: laid over a filtered response, the window loses part of the direct
sound to the gap after it and the early window gains it, which raises
both supports. Here the three windows are cut from the broadband
response, timed from its direct sound as it is found or given as
`onset_time_s`, each is filtered alone, and the whole of what the
filter gives back is integrated. The direct window opens 1 ms before the
direct sound, so that it falls inside whole.

Each cut puts a step into every band, and in a band that holds little
beside the rest of the response it is most of what the filter delivers. A
support is NaN where the cuts of its own window or of the direct one
deliver more than half of what the band holds of the response, as
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) withholds its readings. Under that
level it is given and can be decibels off: a response of T = 1.8 s
low-passed at 1 kHz reads an early support of 4.4 dB in the 2 kHz octave,
8.5 dB before the filter.

The withholding takes some values that lie near those of another analysis.
In the 63 Hz one-third-octave band of two positions of a chapel, 12.90 m and
6.85 m from the source, the window from 20 ms to 100 ms, filtered alone, holds
1.02 and 1.33 times what the band holds of the whole response, and its cuts
0.63 and 0.61 times: ST_Early is NaN in both, where it would read 12.71 dB and
9.99 dB. The sheet published with the recordings prints 14.04 dB and 10.48 dB,
and it too cuts its windows before it filters them: over the 1104
one-third-octave rows of the 46 positions the two readings lie a median 0.26 dB
apart. C.2 defines the support in octaves from 250 Hz to 2 kHz at 1 m; these are
one-third octaves at 12.90 m and 6.85 m.

**The noise of each window is taken out**, as it is out of the early
window of the clarity: where a band meets its background noise inside
the record, the noise power of that band times the length of the window
is subtracted from the energy of each of the three. The late window is
0.9 s long and holds the most: with the noise 50 dB under the direct
sound of a platform response, ST_Late reads 0.8 dB to 1.0 dB high in the
250 Hz to 2 kHz octaves with the noise left in, and within 0.02 dB in
the mean of 12 records from 500 Hz with it out. A band whose decay is
not seen to meet the noise keeps it: the 250 Hz octave of 8 of those 12
records, 0.6 dB high in the mean. A window left with nothing is NaN.

**The windows are closed, and hold what the record holds.** The record
cannot tell whether a sound that comes in after the decay belongs to the
response (4.2.2.3), and a window cut short before it would not be the printed
quantity. So a support is NaN, with a warning, where the band holds inside its
window a sound that is not shown to be its decay, and that sound moves the level
of the window by more than 1 dB. The band holds it from the sample its record is
cut at, where [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters) reads the band as the
record cut before a later sound; and in a record that ends over the background
it held before its direct sound, in a band whose decay met a background 10 dB or
more under the level the band ends at, from the end of the lowest stretch of the
band, a tenth of the record long. What the band held just before is taken for
its background there. A decay of T = 0.4 s with a sound under 400 Hz held from
0.8 s after its direct sound on would read ST_Late 7 dB to 17 dB high in the
125 Hz, 250 Hz and 500 Hz octaves, and reads none there; its 1 kHz octave, and
the early support of every octave, are read.

**A band that shows no decay to fit** cannot say where such a sound starts, and a
low sound louder than the decay leaves none to fit. Its late support is given
whole, with a warning, where the record ends over the background it held before
its direct sound and the level the band ends at, over the length of the window,
would move it by more than 1 dB. That level can be the response still decaying or
a louder background as well. A decay of the same T, with such a sound 6 dB over
its first 50 ms instead of 10 dB under them, reads ST_Late 11.3 dB, 12.0 dB and
3.9 dB in the three octaves, for about -20 dB.

Not every other sound is told. Nothing is said, and the sound is in the support:
in a record that goes back to its background after it, for a band read up to where
it met that background; in a record that ends less than 10 dB over the background
it held before its direct sound, a comparison made on the broadband response,
though the sound stands higher in its own band, or that holds nothing before it,
unless the band is read as a cut record; in the early support of a band that shows
no decay to fit; and in a band whose decay line met no level that was taken off
it. A sound that comes in before the decay of a band has met a background can be
taken for that background and off the whole window: with a sound under 400 Hz from
0.4 s on, 20 dB down a decay of T = 1.2 s, the late support of the 125 Hz octave
reads -20.8 dB for -11.8 dB, or is NaN with nothing said. The broadband
response is asked only the level it ends at.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Impulse response measured on the platform (1D), 1.0 m from the acoustic centre of an omnidirectional source. An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) that carries its reference is read band by band only as far as its recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5); an array is read as any measured response. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own. |
| `limits` | `(f_min, f_max)` band-centre limits in Hz; default the 250 Hz to 2 kHz octave bands C.2.4 averages over. `None` measures the broadband response. |
| `fraction` | Bandwidth fraction (1 = octave, 3 = one-third octave). C.2.4 asks for octave bands. |
| `onset_time_s` | Start of the direct sound, in seconds from the first sample of `ir`. `None` finds it: the first sample of the squared broadband response within 20 dB of its maximum. |

**Returns:** A [`StageSupportResult`](/reference/api/rooms/auditorium/#stagesupportresult) with one entry per band, NaN for a support that is not read.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the response is not one-dimensional or is silent, if a band has no energy, if the response is shorter than the one second Equation (C.2) integrates to, or if `onset_time_s` falls outside the record. |
| TypeError | if `onset_time_s` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AuditoriumWarning | when the start of the direct sound was searched for and the maximum of the response is less than 35 dB above the noise before it, so that the start, which the 10 ms, 20 ms and 100 ms are counted from, cannot be told from the background; when the response holds no background before its direct sound and an offset was taken off it that would move a band by more than 0.5 dB; when the response ends under the background its decay met, faded out or gated, so that its noise is read where it is read to end (ISO 3382-1:2009, 4.2.2.3); when the 100 ms or the 1 s window runs past the lag up to which the recording the response was deconvolved from holds what its reference played in a band, which leaves that support unread (NaN) there (ISO 18233:2006, B.2); when digital silence follows a record that ends over its background, and a band keeps a sound it rises to or the level its decay line met (ISO 3382-1:2009, 4.2.2.3), each said of the lowest such band; when a support of a band is withheld (NaN) because the cuts of its windows deliver more than half of what the band holds of the response (A.3.4), said of the lowest such band; when a support is not read (NaN) in the bands that hold inside its window a sound that is not the decay of the response, said once a support, of every such band; and when the late support is read whole in bands that show no decay to fit, in a record that ends over its background, and the level they end at would move it by more than 1 dB, said once, of every such band. |

## STAGE_SUPPORT_BANDS_HZ

*Constant* (`tuple`).

```python
STAGE_SUPPORT_BANDS_HZ = (250.0, 500.0, 1000.0, 2000.0)
```

## STAGE_SUPPORT_DISTANCE_M

*Constant* (`float`).

```python
STAGE_SUPPORT_DISTANCE_M = 1.0
```

## STAGE_SUPPORT_HEIGHTS_M

*Constant* (`tuple`).

```python
STAGE_SUPPORT_HEIGHTS_M = (1.0, 1.5)
```

## STAGE_SUPPORT_POSITIONS

*Constant* (`int`).

```python
STAGE_SUPPORT_POSITIONS = 3
```

## STAGE_SUPPORT_SINGLE_NUMBER_STANDARD_DEVIATION_DB

*Constant* (`float`).

```python
STAGE_SUPPORT_SINGLE_NUMBER_STANDARD_DEVIATION_DB = 0.3
```

## STAGE_SUPPORT_STANDARD_DEVIATION_DB

*Constant* (`float`).

```python
STAGE_SUPPORT_STANDARD_DEVIATION_DB = 1.0
```

## StageSupportResult

```python
StageSupportResult(
    frequencies: NDArray[np.float64] | None,
    early: NDArray[np.float64],
    late: NDArray[np.float64],
)
```

Per-band stage support (ISO 3382-1:2009, Annex C).

`frequencies` holds the exact band centre frequencies in Hz, or is
`None` for a broadband measurement. `early` is
$\mathrm{ST}_\mathrm{Early}$ in dB (Equation (C.1)) and `late`
$\mathrm{ST}_\mathrm{Late}$ in dB (Equation (C.2)), both referred to the
same direct sound. Table C.1 gives their typical ranges as -24 dB to
-8 dB and -24 dB to -10 dB and prints "Not known" for both
just-noticeable differences, so this module has none.

### StageSupportResult.plot()

```python
StageSupportResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot both supports per band against the Table C.1 ranges.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## TABLE_A1

*Constant* (`mapping`).

## TEST_REPORT_ITEMS

*Constant* (`tuple`).

```python
TEST_REPORT_ITEMS = ('a statement that the measurements were made in conformity with ISO 3382-1', 'name and place of the room tested', 'sketch plan of the room, with an indication of the scale', 'volume of the room, with an explanation of how it is defined if the room is not completely enclosed', 'for rooms for speech and music, the number and type of seats, their upholstery and covering, and which parts of the seat are covered', 'a description of the shape and material of the walls and the ceiling', 'state or states of occupancy during measurements, and the number of occupants', 'condition of any variable equipment, such as curtains, public-address or electronic reverberation enhancement systems', 'for theatres, whether the safety curtain or decorative curtains were up or down', 'description, where appropriate, of the stage furnishing, including any concert enclosure', 'temperature and relative humidity in the room during the measurement', 'description of measuring apparatus, source and microphones, and whether tape recorders were employed', 'description of the sound signal used', 'coverage chosen, including the source and microphone positions and their heights, preferably shown on a plan', 'date of measurement and name of the measuring organization')
```
