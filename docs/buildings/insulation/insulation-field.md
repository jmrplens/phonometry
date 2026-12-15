<!-- Written by `make llms` from site/src/content/docs/buildings/insulation/insulation-field.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/insulation/insulation-field/

# Field Insulation Measurement (ISO 16283)

This guide continues from the [Room Acoustics guide](../rooms/room-acoustics.md):
the same impulse response, measured either side of a partition, yields its
sound insulation. This page covers the engineering-grade measurement of
ISO 16283 in the finished building: the airborne level differences $D$,
$D_{\mathrm{n}T}$ and $R'$, the impact levels $L'_{\mathrm{n}T}$ and $L'_\mathrm{n}$, the field test
report, and the ISO 12999-1 uncertainty that qualifies every field value.
Three close relatives have guides of their own: the reference-curve engine
behind every single number in
[Insulation Ratings (ISO 717)](insulation-ratings.md), the
building envelope in
[Façade Sound Insulation](facade-insulation.md), and the
quick octave-band route in
[Sound Insulation Survey Method (ISO 10052)](insulation-survey.md).
The laboratory characterisation of an element lives in
[Laboratory Insulation Measurement](insulation-lab.md) and the
prediction of in-situ performance in
[Predicting Sound Insulation (EN 12354)](../design/insulation-prediction.md).

## How do I compute DnT and R' from a field measurement in Python?

Energy-average the source- and receiving-room levels per one-third-octave band
across the microphone positions of one loudspeaker position, correct the
receiving room for background noise, and pass them, with the receiving-room
reverberation time, to
`building.airborne_insulation(l1, l2, t2, area=S, volume=V)`. The result
carries the raw level difference `d`, the standardized `dnt` and, when `area`
and `volume` are given, the apparent `r_prime`. If a single loudspeaker was
moved between positions, repeat that for each position and combine the
*results* with Formula (6), not the levels; see
[Taking the measurement](#taking-the-measurement-iso-16283-1-clauses-7-and-9).
Impact measurements go through
`building.impact_insulation(li, t2, volume=V)`, and either spectrum is rated
with `building.weighted_rating` / `weighted_impact_rating`.

## Field airborne insulation (ISO 16283-1)

To rate a wall or floor, measure the energy-average level in the **source**
room ($L_1$) and the **receiving** room ($L_2$) per one-third-octave band
and form the level difference $D = L_1 - L_2$. Two normalisations make it
comparable between rooms. The **standardized level difference** references
the receiving-room reverberation time $T$ to $T_0 = 0.5$ s (so with
$T = 0.5$ s, $D_{\mathrm{n}T} = D$ exactly), and the **apparent sound reduction
index** normalises by the partition area $S$ and the Sabine absorption area
$A$:

$$
D_{\mathrm{n}T} = D + 10 \log_{10} \frac{T}{T_0}, \qquad
R' = D + 10 \log_{10} \frac{S}{A}, \qquad A = \frac{0.16\ V}{T}.
$$

Positions are energy-averaged with
$L = 10 \log_{10}\left( \frac{1}{n} \sum_j 10^{L_j/10} \right)$.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_insulation_setup_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_insulation_setup.svg" alt="Field airborne insulation setup: a loudspeaker in the source room, microphones energy-averaged in source and receiving rooms across the common partition" width="92%"></picture>

The prime on $R'$ is a convention, not decoration: primed quantities ($R'$,
$L'_\mathrm{n}$, $L'_{\mathrm{n}T}$) are measured **in the building** and include every
flanking path, while the unprimed $R$ and $L_\mathrm{n}$ are laboratory properties of
the element alone, measured with flanking suppressed. The full lab-to-field
map lives in
[Laboratory Insulation Measurement](insulation-lab.md); the
prediction that bridges the two is
[EN 12354](../design/insulation-prediction.md).

One measurement yields all three quantities, so **which one goes on the report
is a regulatory question, not a measurement one.** $D_{\mathrm{n}T}$ describes the room
pair as the occupants experience it, and that is what most national codes for
dwellings state their requirements in. $R'$ describes the partition, normalised
by its area, and is what a comparison against a laboratory $R_\mathrm{w}$ or an EN 12354
prediction needs. Measure once, then report the quantity the requirement is
written in and say which it is: an $R'_\mathrm{A}$ cannot be checked against a
$D_{\mathrm{n}T,\mathrm{A}}$ limit without converting through the room's $T$ and the partition
area first; see
[Spanish Building Code (CTE DB-HR)](spanish-building-code.md),
which states its between-rooms requirement in $D_{\mathrm{n}T,\mathrm{A}}$ and its
partition-wall requirement in $R_\mathrm{A}$.

```python
import numpy as np
from phonometry import building

# Energy-average several microphone positions in one room (dB)
print(round(float(building.energy_average_level([60.0, 66.0])), 1))   # 64.0

# Field insulation per band; area S and volume V add R'
l1 = np.full(16, 80.0)                                # source-room levels
l2 = np.full(16, 40.0)                                # receiving-room levels
t2 = np.full(16, 0.5)                                 # receiving-room T (s)
ins = building.airborne_insulation(l1, l2, t2, area=10.0, volume=50.0)
print(round(float(ins.dnt[0]), 1))                   # 40.0  (= D since T = T0)
print(round(float(ins.r_prime[0]), 1))               # 38.0

# The single number comes from the ISO 717-1 engine of the ratings guide
print(building.weighted_rating(ins.dnt).rating)      # 40  DnT,w
print(building.weighted_rating(ins.r_prime).rating)  # 38  R'w
```

Compute `l1`, `l2` and `t2` on the same 16 one-third-octave bands from
100 Hz to 3150 Hz (obtain `t2` from
`room_parameters(ir, fs, limits=(100, 3150), fraction=3).t20`, for example;
[The receiving-room reverberation time](#the-receiving-room-reverberation-time-clause-10)
says how the standard wants it measured) and
pass them to `airborne_insulation`. Feed that function's `dnt` (or `r_prime`)
spectrum to `weighted_rating`, so every band aligns index-by-index with the
ISO 717-1 reference curve.

The scale is worth carrying: for a separating wall or floor between dwellings,
national requirements typically sit around $D_{\mathrm{n}T,\mathrm{w}} = 50$ dB and rarely below
45 dB, so the 40 dB of this deliberately flat example would fail every one of
them. Higher is better for an airborne quantity, and 5 dB is roughly the step
between a construction that works and one that generates complaints.

### `airborne_insulation()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `l1` | 1D or 2D array | dB | one/band, or `(positions, bands)` | Source-room levels (2D is energy-averaged) |
| `l2` | 1D or 2D array | dB | same band count | Receiving-room levels |
| `t2` | 1D array | s | > 0, one per band | Receiving-room reverberation time |
| `area` | float, optional | m² | > 0, with `volume` | Partition area $S$ (enables $R'$) |
| `volume` | float, optional | m³ | > 0, with `area` | Receiving-room volume $V$ |
| `t0` | float | s | default `0.5` | Reference reverberation time $T_0$ |

`airborne_insulation()` returns an `AirborneInsulationResult` (`d`, `dnt`,
`r_prime` or `None`). The reference-curve engine that turns any of those
spectra into $R_\mathrm{w}$, $R'_\mathrm{w}$ or $D_{\mathrm{n}T,\mathrm{w}}$, its spectrum adaptation terms and its
enlarged-range variants are in
[Insulation Ratings (ISO 717)](insulation-ratings.md).

## Taking the measurement (ISO 16283-1 Clauses 7 and 9)

The functions consume band levels; the standard says where those levels come
from, and getting that wrong changes the answer more than any of the
arithmetic above.

**The instruments (Clause 4).** Everything that measures a sound pressure
level, the microphones with their cables, windscreens and recorders, meets
class 0 or 1 of IEC 61672-1 for random incidence; the filters are class 0 or 1
of IEC 61260, and the reverberation time equipment complies with ISO 3382-2.
Check the whole chain with a class 0 or 1 sound calibrator (IEC 60942) at the
beginning and at the end of every measurement session, and at least at the
beginning and the end of each measurement day, and note each reading in the
field record. If two consecutive checks differ by more than 0.5 dB, with no
adjustment in between, everything measured since the last satisfactory check
is discarded (Clause 4.2). Clause 4.3 recommends having the calibrator
calibrated every year at most, and the meter and the filter set verified every
two. Clause 4 of ISO 16283-2 and of ISO 16283-3 sets the same classes and the
same 0.5 dB rule.

**The source (Clause 7.1, 7.2).** Sound is generated with loudspeakers
operated simultaneously in at least two positions, or with a single
loudspeaker moved to at least two positions. Multiple loudspeakers must be of
the same type, driven at the same level by similar but uncorrelated signals,
and each must meet the Annex A directivity requirement. The signal is steady
with a continuous spectrum, and the energy-average source-room level must not
change by more than 8 dB between adjacent one-third-octave bands, at least
above 100 Hz: shape the spectrum (a graphic equaliser is usually needed) or
fall back to serial band-limited measurements. Loudspeakers stand at least
0.5 m from any boundary, preferably at least 1.0 m from the separating
partition, measured to the centre of the nearest speaker unit; different
positions must not lie in planes parallel to a boundary less than 0.7 m apart,
must be at least 0.7 m apart, and at least two of them at least 1.4 m apart.
When the floor is the test element and the loudspeaker is in the upper room,
its base sits at least 1.0 m above the floor.

**The microphones (Clause 7.3).** A minimum of **five** positions per room,
and, with a single loudspeaker moved between positions, five per room *per
loudspeaker position*. No two positions may lie in the same plane relative to
the room boundaries, and the set must not form a regular grid. A fixed
position is a microphone on a tripod with nobody in the room, or with an
operator present, holding it or not, whose trunk stays at least an arm's
length from the microphone (Clause 7.3.1). Clause 7.6 sets the minimum
distances, to be exceeded wherever possible: 0.7 m between fixed microphone
positions, 0.5 m from any microphone position to the room boundaries, and
1.0 m from any microphone position to the loudspeaker.

**A moving microphone instead (Clauses 7.4, 7.5).** The fixed positions may be
replaced by a mechanized continuously moving microphone: a circle, or a sweep
of 270° to 360° about a fixed axis, with a radius of at least 0.7 m, in a
plane inclined to cover a large part of the permitted space and at least 10°
away from every room surface, each traverse lasting at least 15 s
(Clause 7.4.1). Or by a manual scan along one of the four paths of Figure 1,
at about 20°/s at most: a circle of 270° to 360° at arm's length, a helix of
at least two turns that rises from 0.5 m above the floor, a cylindrical-type
path traced with a 0.3 m to 0.9 m extension rod, or, where the room leaves no
space for those, three semicircles about 45° to 60° apart (Clause 7.5; panel B
of the figure in
[Taking the impact measurement](#taking-the-impact-measurement-iso-16283-22020-clauses-4-7-9-and-10)
draws the four). With
loudspeakers operating simultaneously one traverse or scan is the minimum;
with a single loudspeaker it is one for each loudspeaker position, the
operator of a manual scan standing somewhere else for each (Clauses 7.4.2,
7.5.6). In case of dispute the result measured with nobody in either room is
the reference one (Clause 6).

**Averaging times (Clause 7.7).** At each fixed position, at least 6 s in the
bands from 100 Hz to 400 Hz, at least 4 s from 500 Hz to 5000 Hz, and at least
15 s from 50 Hz to 80 Hz. A moving microphone or a manual scan averages over a
whole number of complete traverses or paths, for at least 30 s from 100 Hz to
5000 Hz and at least 60 s from 50 Hz to 80 Hz.

### Correcting for background noise (Clause 9.2)

**Before the correction (Clause 9.1).** The background is everything that is
not the signal: sound from outside the room, electrical noise in the receiving
system, the drive of a moving microphone, and the operator. Whoever stays in
the receiving room, beside a fixed microphone, holding one or scanning, has to
look for their own noise (clothing, shoes, arm and knee joints) by at least
one of three means: the time history of the A-weighted level with Fast time
weighting, the difference between the Fast maximum and the equivalent
continuous level in each band, or listening, where no hearing protection is
worn. The operator's movement is to be the same during the background
measurement as during the signal one, and a manual scan follows the same type
of path for both. The averaging times are at least those of Clause 7.7, and
longer when the background is not steady and continuous. To check the
electrical noise, or the cross-talk between the source and the receiving
systems, replace the microphone by a dummy microphone or the loudspeaker by an
equivalent impedance.

Measure the receiving room again with the source off, at the same positions
and with the same averaging, and compare band by band with the combined
signal-plus-background level $L_\mathrm{sb}$:

- margin $\ge 10$ dB: use $L_\mathrm{sb}$ unchanged;
- $6 < \text{margin} < 10$ dB: subtract the background in energy,
  $L = 10\log_{10}(10^{L_\mathrm{sb}/10} - 10^{L_\mathrm{b}/10})$ (Formula 14), with both
  levels first reduced to one decimal place;
- margin $\le 6$ dB: apply the fixed 1.3 dB correction, and flag the band in
  the report as being at the limit of measurement.

```python
import numpy as np

l2_sb = np.array([44.0, 41.0, 39.5, 38.0])   # receiving room, source on
l2_bg = np.array([30.0, 33.0, 31.0, 34.0])   # receiving room, source off
margin = l2_sb - l2_bg                       # 14.0  8.0  8.5  4.0 dB

formula_14 = 10 * np.log10(10 ** (l2_sb / 10) - 10 ** (l2_bg / 10))
l2_corr = np.where(margin >= 10.0, l2_sb,
                   np.where(margin > 6.0, formula_14, l2_sb - 1.3))
print(np.round(l2_corr, 2))     # [44.   40.25 38.84 36.7 ]  <- last band flagged
```

`building.background_correction` exists, but it implements the **ISO 10140-4
laboratory** rule used on
[Laboratory Insulation Measurement](insulation-lab.md),
whose upper threshold is 15 dB rather than 10 dB. Applied to field data it
subtracts energy in the 10-15 dB margin band where ISO 16283-1 asks for
nothing (up to 0.458 dB at a 10 dB margin), and since it acts on the
receiving room that lands as over-reported insulation, band for band, in $D$.
Use the three-regime expression above for field levels.

### Averaging over loudspeaker positions (Formula 6)

With **multiple loudspeakers operating simultaneously** (Clause 7.3.3) there
is one measurement: energy-average the positions in each room, correct for
background noise, and form $D_{\mathrm{n}T}$ or $R'$ once. With a **single loudspeaker
moved between positions** (Clause 7.3.4) the standard does *not* average the
levels across loudspeaker positions. It forms the result for each position and
averages the *results* as transmission factors,

$$
D_{\mathrm{n}T} = -10\log_{10}\left[\frac{1}{m}\sum_{j=1}^{m} 10^{-D_{\mathrm{n}T,j}/10}\right],
$$

which weights the worst position most. The two routes are not the same number:

```python
import numpy as np
# `building` is the import of the airborne-insulation block above.

t2 = np.full(16, 0.5)
l1a, l2a = np.full(16, 80.0), np.full(16, 40.0)   # loudspeaker position 1
l1b, l2b = np.full(16, 83.0), np.full(16, 37.0)   # loudspeaker position 2

# Clause 7.3.4: one result per loudspeaker position, combined by Formula (6).
a = building.airborne_insulation(l1a, l2a, t2, area=10.0, volume=50.0)
b = building.airborne_insulation(l1b, l2b, t2, area=10.0, volume=50.0)
dnt = -10 * np.log10(np.mean(10.0 ** (-np.vstack([a.dnt, b.dnt]) / 10.0), axis=0))
print(round(float(dnt[0]), 1), building.weighted_rating(dnt).rating)        # 42.0 42

# Averaging the levels first instead: a different, more flattering number.
l1m = building.energy_average_level(np.vstack([l1a, l1b]), axis=0)
l2m = building.energy_average_level(np.vstack([l2a, l2b]), axis=0)
naive = building.airborne_insulation(l1m, l2m, t2, area=10.0, volume=50.0)
print(round(float(naive.dnt[0]), 1), building.weighted_rating(naive.dnt).rating)  # 43.0 43
```

### The receiving-room reverberation time (Clause 10)

Every normalisation on this page needs the reverberation time of the receiving
room in each band, and Clause 10 says how it is measured. ISO 16283-2 prints
the same clause for the impact measurement, so what follows holds for both.

Measure it by the interrupted noise method or by the integrated impulse
response method, as ISO 3382-2 and ISO 18233 describe them; the engineering
method is preferred and the precision method allowed (Clause 10.1). Evaluate
the decay from 5 dB below the initial level, over 20 dB by preference, which
makes $T_{20}$ the preferred quantity, and keep the bottom of the evaluation
range at least 10 dB above the overall background noise. The loudspeaker
stands at a fixed position, meets the directivity requirement of Annex A, and
radiates a steady signal with a continuous spectrum (Clause 10.2).

With **interrupted noise** each band needs at least six decays: one
loudspeaker position at least, with three fixed microphone positions and two
decays at each, or six fixed positions and one decay at each; a mechanized
moving microphone takes its six along the traverse (Clause 10.5). With the
**integrated impulse response** the microphones are fixed, never moving,
hand-held or scanned, and an impulse source needs at least one source position
and six fixed microphone positions; the decay is the reverse-time integral of
the squared impulse response (Clauses 6 and 10.6). Either way the six become
one value per band as Clause 8 of ISO 3382-2 allows, by taking the mean of the
individual reverberation times or by ensemble-averaging the decays.

An operator who was in the receiving room while the levels were measured is in
it for the reverberation time too, at least an arm's length from the
microphone (Clause 10.1).
`room_parameters(ir, fs, limits=(100, 3150), fraction=3).t20` evaluates that
20 dB range on one impulse response; the acquisition is in
[Measuring the Room Impulse Response](../rooms/room-impulse-response.md)
and the decay analysis in
[Room Acoustics](../rooms/room-acoustics.md). A receiving
room under 25 m³ changes the three lowest bands, as the next section says.

**A time the band filter cannot resolve.** A band filter rings on after its
input stops, the longer the narrower it is, and a reverberation time shorter
than that ringing is the filter's and not the room's. ISO 3382-2, 7.3 puts
the limit at $B\,T > 16$ for the traditional forward analysis and, in its
NOTE, at $B\,T > 4$ with the time-reversal technique, where $B = 0.23 f$ for a
one-third-octave filter: 0.70 s at 100 Hz and 1.39 s at 50 Hz forward, 0.17 s
and 0.35 s with the technique, which a furnished bedroom does not always
reach. `room_parameters` applies the technique and flags the bands that stay
under its limit. The functions of this page cannot know how a time was
measured, so they judge the lower limit alone: given the band centres in
`frequencies`, a time at or under $B\,T = 4$ brings a
`building.ReverberationTimeWarning` that names the band, and the result is
returned all the same.

### Small rooms: the low-frequency procedure (Clause 8)

This one is easy to miss and it is **mandatory**. When the source and/or
receiving room has a volume smaller than 25 m³ (calculated to the nearest
cubic metre, so a 25.4 m³ bedroom does not trigger it and a 24.4 m³ one does),
the 50 Hz, 63 Hz and 80 Hz one-third-octave bands must additionally be measured
in the corners of that room (Clause 6 and Clause 8.1). Most European bedrooms
and every bathroom fall under the threshold, so this is the normal case in
dwelling work, not an edge case. It is **in addition to** the default
procedure, not instead of it, and the same 25 m³ rule governs the
reverberation time.

The reason is stated in the standard's own NOTE 1: at those frequencies a small
room's field is modal, the spatial variation is large, and the central-zone
average is neither repeatable nor representative of what an occupant hears. A
modal pressure maximum always sits in a corner, so corner measurements bound
the field from above.

**How the corners enter the result (Clause 8.5).** For each of the three bands
independently, take the **highest** of the measured corners, which may be a
different corner in each band, as $L_\text{Corner}$; with several loudspeaker
positions, energy-average those per-position maxima (Formula (12)). Then
combine with the default-procedure average $L$ in a 1:2 weighting
(Formula (13)):

$$
L_\mathrm{LF} = 10\log_{10}\left[\frac{10^{0.1 L_\text{Corner}} + 2 \cdot 10^{0.1 L}}{3}\right].
$$

$L_\mathrm{LF}$ replaces $L$ in those three bands, and $D_{\mathrm{n}T}$ or $R'$ is then
formed exactly as before. Under the receiving room's own trigger, Clause 10.4
also stops the
50 Hz, 63 Hz and 80 Hz one-third-octave reverberation times being measured and
puts one **63 Hz octave band** value in their place.

```python
# `np` and `building` are the imports of the blocks above.

# 50, 63, 80 Hz. Four corners measured in a 22 m3 receiving room, one
# loudspeaker position; the default central-zone average alongside.
corners = np.array([                      # rows: corners, columns: the 3 bands
    [52.1, 55.4, 49.8],
    [54.6, 53.0, 51.2],
    [51.0, 56.9, 50.4],
    [53.3, 54.1, 52.7],
])
l_default = np.array([49.5, 51.2, 48.6])

# Clause 8.5: the loudest corner, band by band (Formula (12) at q = 1).
l_corner = building.corner_level(corners)
print(l_corner)                           # [54.6 56.9 52.7]  (three different corners)

l_lf = building.low_frequency_level(l_default, l_corner)   # Formula (13)
print(np.round(l_lf, 1))                  # [51.9 54.  50.4]
print(np.round(l_lf - l_default, 1))      # [2.4 2.8 1.8]  dB above the default

print(building.low_frequency_procedure_applies(22.0))   # True
print(building.low_frequency_procedure_applies(25.4))   # False, rounds to 25
```

In a whole measurement the two halves travel together in a
`LowFrequencyProcedure`, which `airborne_insulation()` applies to the band
vector for you, and `impact_insulation()` and `facade_insulation()` take the
same object under a `low_frequency=` keyword. The receiving room's Clause 10.4
octave reverberation time travels in the same object and stands in for its
50 Hz, 63 Hz and 80 Hz values, as `res.t2` shows:

```python
# `np` and `building` are the imports of the blocks above.

# The optional low range measured alongside the core bands, in an 18 m3
# receiving room. The four corners hold 50, 63 and 80 Hz only: no other band
# is measured there.
freqs = np.array([50.0, 63.0, 80.0, 100.0, 125.0, 160.0])
l1 = np.array([88.4, 90.1, 87.6, 85.2, 84.7, 84.1])   # source room, dB
l2 = np.array([50.3, 52.8, 49.1, 45.6, 43.2, 41.8])   # receiving room, dB
t2 = np.array([0.62, 0.58, 0.54, 0.49, 0.47, 0.45])   # receiving room, s
corners = np.array([[56.4, 58.1, 54.7],
                    [55.2, 60.3, 53.9],
                    [54.8, 57.6, 56.2],
                    [53.1, 56.9, 55.4]])

lf = building.LowFrequencyProcedure(
    volume=18.0,
    corner_levels=corners,
    reverberation_63_octave=0.72,      # Clause 10.4, receiving room
)
res = building.airborne_insulation(l1, l2, t2, frequencies=freqs,
                                   receiver_low_frequency=lf)

chain = res.receiver_low_frequency
print(np.round(chain.l_corner, 1))   # [56.4 60.3 56.2]  highest corner per band
print(np.round(chain.l_default, 1))  # [50.3 52.8 49.1]  default procedure
print(np.round(chain.l_lf, 1))       # [53.4 56.9 52.9]  Formula (13)
print(res.t2)                        # [0.72 0.72 0.72 0.49 0.47 0.45]
print(np.round(res.dnt, 1))          # [36.6 34.8 36.3 39.5 41.2 41.8]
```

They warn when you forget, everywhere the procedure is allowed: airborne,
impact, and the loudspeaker façade methods. A road-traffic façade stays silent
because Clause 6 of ISO 16283-3 gives it the default procedure and nothing
else, so there is nothing to have forgotten. A `volume` that rounds below
25 m³ beside a `frequencies` vector naming any of the three bands tells
the function
that Clause 8.1 (Clause 7.3.1 for the loudspeaker façade) is in force, and
with no procedure to run it says so with a
`LowFrequencyWarning` rather than returning a number that is not the ISO 16283
one. The corner geometry, the
sampling requirements, the differences between the three parts and a worked
measurement with its rating are all in a guide of their own:
[Small Rooms: the ISO 16283 Low-Frequency Procedure](low-frequency-procedure.md).

## Field impact insulation (ISO 16283-2)

Footstep noise is rated the other way round. Instead of how much a floor
*blocks*, impact insulation measures how much a standardized **tapping
machine** on the floor above puts into the room below, so a *higher* number
is *worse*. The energy-average impact sound pressure level $L_\mathrm{i}$ in the
receiving room is normalised like the airborne case, but with a sign flip on
the reverberation term:

$$
L'_{\mathrm{n}T} = L_\mathrm{i} - 10 \log_{10} \frac{T}{T_0}, \qquad
L'_\mathrm{n} = L_\mathrm{i} + 10 \log_{10} \frac{A}{A_0}, \quad
A_0 = 10\ \text{m}^2,\ A = \frac{0.16\ V}{T}.
$$

The **standardized** impact level $L'_{\mathrm{n}T}$ ($T_0 = 0.5$ s for dwellings)
needs only the receiving-room $T$, so with $T = 0.5$ s it equals $L_\mathrm{i}$; the
**normalized** level $L'_\mathrm{n}$ (referenced to a 10 m² absorption area) also needs
the receiving-room volume. Note the **minus** sign: more reverberation
*lowers* $L'_{\mathrm{n}T}$, opposite to the airborne $D_{\mathrm{n}T}$.

The tapping machine is not the only source ISO 16283-2 specifies. Its hammers
deliver a hard, quasi-stationary excitation whose energy sits above 100 Hz,
which says almost nothing about the slow low-frequency thumps occupants
actually complain about: a child jumping, an adult walking barefoot. For those,
the same standard specifies a **rubber ball** (Annex A), rated through a
different engine entirely: a Fast-weighted maximum level and the A-weighted sum
of ISO 717-2 Annex D, not a shifted reference curve. It has its own guide,
[Heavy and Soft Impact Sources](heavy-impact-sources.md).

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_impact_setup_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_impact_setup.svg" alt="Field impact insulation setup in section: a standardized tapping machine on the floor of the source room above, three microphone positions at different heights in the receiving room below with the minimum distances of Clause 7.6 (0.7 m between fixed positions, 0.5 m to the room boundaries, 1.0 m to the ceiling the machine excites), and the formulas that standardize or normalize the energy-averaged level" width="92%"></picture>

```python
import numpy as np
from phonometry import building

# 16 one-third-octave impact levels Li (100 Hz - 3150 Hz), dB, from the
# ISO 717-2 Annex C worked example, and the receiving-room T per band.
li = np.array([62.1, 63.2, 63.5, 66.2, 68.5, 70.0, 71.7, 73.1,
               73.8, 73.5, 73.8, 73.3, 73.1, 73.0, 72.4, 71.2])
t2 = np.full(16, 0.5)

imp = building.impact_insulation(li, t2, volume=50.0)
print(round(float(imp.l_n_t[0]), 1))          # 62.1  (= Li since T = T0)
print(round(float(imp.l_n[0]), 1))            # 64.1  normalized to A0 = 10 m^2

# Weighted impact rating + spectrum adaptation term CI (ISO 717-2)
res_imp = building.weighted_impact_rating(imp.l_n_t)
print(res_imp.rating, res_imp.ci, res_imp.unfavorable_sum)   # 79 -11 28.0  ->  L'nT,w(CI)=79(-11)

# Octave-band data carry the extra -5 dB reduction (Clause 4.3.2)
octave = np.array([65.3, 64.5, 58.0, 55.8, 43.0])
print(building.weighted_impact_rating(octave).rating)  # 54
```

Feed `impact_insulation`'s `l_n_t` (or `l_n`) straight into
`weighted_impact_rating`; the rating and $C_\mathrm{I}$ reproduce the ISO 717-2 Annex C
values (thirds $L'_{\mathrm{n}T,\mathrm{w}} = 79$, $C_\mathrm{I} = -11$; octave 54, $C_\mathrm{I} = 0$).

The sign of the scale reverses here: **lower is better** for an impact
quantity. National limits for dwellings sit in the 50 to 60 dB range, so
$L'_{\mathrm{n}T,\mathrm{w}} = 79$ dB is a bare structural floor with no covering and no floating
layer, failing by roughly 20 dB. The Annex C example is a worst case, not a
typical one. What it takes to close a gap of that size is a floating floor on a
resilient layer or a decoupled ceiling, not a carpet; see
[Predicting Sound Insulation (EN 12354)](../design/insulation-prediction.md)
and
[Predicting resilient-layer performance](../design/resilient-layers.md).

### Taking the impact measurement (ISO 16283-2:2020 Clauses 4, 7, 9 and 10)

`impact_insulation()` consumes $L_\mathrm{i}$ per band; as on the airborne
side, the standard says where those levels come from. The drawing in section
that opens the impact part of this guide carries the distances of the receiving
room; the plan below is the floor the machine stands on, and under it are the
four paths a hand-held microphone may follow in either part of the standard.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_tapping_positions_scan_paths_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_tapping_positions_scan_paths.svg" alt="Two panels. A: the floor under test seen from above, with four tapping machine positions scattered at random outside the 0.5 m band along its edges, each with its line of hammers at 45° to the beams. B: the four manual scanning paths of Figure 1, a circle, a helix, a cylindrical-type path and three semicircles, each drawn around a standing operator between the floor and the ceiling, with the clause that rules it in ISO 16283-1 and in ISO 16283-2" width="92%"></picture>

**The instruments (Clause 4).** The instrument classes, the calibrator check at
both ends of every session and the 0.5 dB rule are those of
[the airborne measurement](#taking-the-measurement-iso-16283-1-clauses-7-and-9),
sentence for sentence. The impact part adds that the tapping machine meets its
Annex A.

**The tapping machine (Clause 7.2.2).** At least **four** positions,
distributed at random over the floor under test, each at least 0.5 m from the
edges of the floor (panel A). An anisotropic floor, with beams or ribs, can need more
positions, and on it the line of the hammers should lie at 45° to the
direction of the beams or ribs. The level can drift after the machine starts,
as it does when a soft or fragile surface changes under the hammers: wait
until it is steady, and if it is not after 5 min, measure over a well-defined
period and report that period. On a soft floor covering the machine has to
meet the special requirements of Annex A, which also advises on how to mount
it.

**Fixed microphones (Clauses 7.3.1, 7.3.2, 7.6).** The rules are the ones the
rubber ball follows in
[Heavy and Soft Impact Sources](heavy-impact-sources.md#measuring-in-the-field-iso-16283-22020-clauses-6-to-9):
a tripod with nobody in the room, or an operator whose trunk stays at least an
arm's length from the microphone; positions spread through the permitted
space, no two in the same plane relative to the room boundaries and no regular
grid. The count follows the machine. The number of microphone positions equals
the number of machine positions or an integer multiple of it, and every
machine position gets the same number. With four or five machine positions,
at least two measurements for each, at two different microphone positions;
with six or more, one measurement for each is enough, at a different
microphone position each time. Four machine positions therefore mean at least
eight measurements, and six mean at least six. The minimum distances, to be
exceeded where possible, are 0.7 m between fixed microphone positions, 0.5 m
from any microphone position to the room boundaries, and 1.0 m to the
partition the machine is exciting, which for a floor measured from the room
below is the ceiling of the receiving room.

**Averaging times (Clause 7.7).** Those of the airborne part: at each fixed
position at least 6 s in the bands from 100 Hz to 400 Hz, at least 4 s from
500 Hz to 5000 Hz and at least 15 s from 50 Hz to 80 Hz; over a whole number
of complete traverses or paths, at least 30 s from 100 Hz to 5000 Hz and at
least 60 s from 50 Hz to 80 Hz.

**A moving microphone instead (Clauses 7.4, 7.5).** The tapping machine, unlike
the rubber ball, may be measured with a moving microphone. The mechanized
traverse is that of the airborne part: a circle or a sweep of 270° to 360°,
a radius of at least 0.7 m, a plane at least 10° away from every room surface,
at least 15 s per traverse (Clause 7.4.1). The manual scan follows the same
four paths, a circle, a helix, a cylindrical-type path or three semicircles,
at about 20°/s at most (Clause 7.5, panel B). Each machine position gets at least one
traverse or scan and all get the same number (Clauses 7.4.2, 7.5.2); with six
or more machine positions, the fixed point of the traverse or of the scan may
change between them. The two parts differ in one number. The helix of
ISO 16283-2:2020 finishes "at least 0,5 m from the ceiling" (Clause 7.5.5), a
change its foreword lists against the previous edition, while ISO 16283-1:2014
still prints "no more than 0,5 m from the ceiling" for the same path
(Clause 7.5.3), a maximum that its own Clause 7.6 answers with a minimum of
0.5 m to every room boundary; the comparison is in the
[errata registry](https://phonometry.dev/reference/errata/iso-16283/#iso-16283-12014-clause-753-a-helix-that-ends-no-more-than-05-m-from-the-ceiling). End the helix at least 0.5 m
below the ceiling in either part. In case of dispute the result measured with nobody in the
receiving room is the reference one (Clause 6).

**Combining the machine positions (Clause 7.3.3).** For each machine position
in turn, energy-average its microphone positions (Formula (11)), correct the
result for background noise and form $L'_{\mathrm{n}T,j}$, or $L'_{\mathrm{n},j}$.
Then combine the $m$ positions with Formula (7), or Formula (8) for $L'_\mathrm{n}$:

$$
L'_{\mathrm{n}T} = 10\log_{10}\left[\frac{1}{m}\sum_{j=1}^{m} 10^{L'_{\mathrm{n}T,j}/10}\right].
$$

This is an energy average of levels, with a **positive** exponent, not the
average of transmission factors with a negative exponent that
[Formula (6)](#averaging-over-loudspeaker-positions-formula-6) applies to the
airborne result. Both let the worst position weigh most; the sign differs
because a high impact level is the bad one and a high level difference the
good one. All the positions share the one receiving-room reverberation time,
so Formula (7) is the energy average of the corrected $L_{\mathrm{i},j}$ followed by a
single normalisation: pass `impact_insulation()` a 2D `li` whose rows are the
background-corrected levels of each machine position and it returns exactly
that.

**Background noise (Clauses 9.1, 9.2).** What
[Correcting for background noise](#correcting-for-background-noise-clause-92)
says of the airborne measurement holds here: the operator's check for
self-generated noise, the same type of path for the background as for the
signal, the averaging times of Clause 7.7 or longer, and a dummy microphone in
place of the microphone to check the electrical noise. Formula (17) is
Formula (14) under another number, with the same three regimes: nothing at a
margin of 10 dB or more, the energy subtraction between 6 dB and 10 dB, and
the fixed 1.3 dB correction, flagged in the report, at 6 dB or less. The
three-regime expression of that section is the one to apply; the warning there
about `building.background_correction` holds for impact levels as well.

**The reverberation time (Clause 10).** Measured as
[The receiving-room reverberation time](#the-receiving-room-reverberation-time-clause-10)
describes, with a loudspeaker that meets Annex B of this part.

### `impact_insulation()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `li` | 1D or 2D array | dB | one/band, or `(positions, bands)` | Energy-average impact SPL (2D is averaged over positions) |
| `t2` | 1D array | s | > 0, one per band | Receiving-room reverberation time |
| `volume` | float, optional | m³ | > 0 | Receiving-room $V$ (enables $L'_\mathrm{n}$) |
| `t0` | float | s | default `0.5` | Reference reverberation time $T_0$ |

`impact_insulation()` returns an `ImpactInsulationResult` (`l_n_t`, `l_n` or
`None`); the ISO 717-2 side of the chain is in
[Insulation Ratings (ISO 717)](insulation-ratings.md).

## ISO 16283 field test report (`.report()`)

The per-band field results write the test report of ISO 16283-1:2014 /
ISO 16283-2:2020 Clause 14 directly, laid out like the recommended results
forms (Annex B / Annex C) and the accredited field reports built on them.
`AirborneInsulationResult.report()` renders the standardized level difference
$D_{\mathrm{n}T}$ fiche (Figure B.1) or, with `quantity="r_prime"`, the apparent sound
reduction index $R'$ fiche (Figure B.2); `ImpactInsulationResult.report()`
renders the standardized $L'_{\mathrm{n}T}$ fiche (Figure C.1) or, with
`quantity="l_n"`, the normalized $L'_\mathrm{n}$ fiche (Figure C.2). Each fiche names
the field standard in its basis line, evaluates the ISO 717-1 / ISO 717-2
single-number rating over the 16 core one-third-octave bands (100–3150 Hz),
states the quantity to one decimal place both in tabular form and as a curve
against the shifted reference curve (Clause 12), boxes the field rating
(`DnT,w (C; Ctr)`, `R'w (C; Ctr)`, `L'nT,w (CI)` or `L'n,w (CI)`) and prints
the mandatory statement that the evaluation is based on field measurement
results obtained by an engineering method.

`verbose=True` swaps the two-column table for the per-band measurement chain
(the energy-average $L_1$ and $L_2$, or $L_\mathrm{i}$, and the reverberation time
$T$ beside the reported quantity), the content accredited field reports annex;
it needs a result built by `airborne_insulation()` / `impact_insulation()`,
which retain those inputs on the result (`l1`, `l2`/`li`, `t2`, `t0`).
Metadata, the requirement verdict (airborne passes at or above it, impact at
or below it), `language="es"` and the `phonometry[report]` extra behave
exactly as in the ISO 717 fiche above.

```python
import numpy as np
from phonometry import building, ReportMetadata

# Field airborne: source/receiving levels and T per one-third-octave band
l1 = np.array([92.3, 93.1, 94.0, 94.4, 94.8, 95.0, 95.2, 95.4,
               95.3, 95.1, 94.8, 94.4, 93.9, 93.3, 92.5, 91.6])
l2 = l1 - np.array([38.2, 40.1, 42.6, 45.2, 47.8, 50.1, 52.3, 54.0,
                    55.6, 57.1, 58.2, 59.0, 59.6, 60.1, 60.3, 59.8])
t2 = np.array([0.62, 0.58, 0.55, 0.53, 0.52, 0.50, 0.49, 0.48,
               0.47, 0.46, 0.45, 0.45, 0.44, 0.43, 0.43, 0.42])
field = building.airborne_insulation(l1, l2, t2, area=12.5, volume=30.4)
field.plot()   # per-band DnT (and R') of the measured chain (needs matplotlib)
metadata = ReportMetadata(
    specimen="Separating wall, 240 mm brick with independent lining",
    client="Example client",
    area=12.5, source_volume=32.1, receiving_volume=30.4,
    test_room="Dwelling A living room to dwelling B living room",
    test_date="2026-07-20",
    laboratory="Phonometry Reference Laboratory",
    report_id="PHN-2026-0143",
    requirement=50.0,               # DnT,w >= 50 dB -> PASS/FAIL row
)
field.report("DnTw_field.pdf", metadata=metadata)      # DnT,w (C; Ctr)
field.report("Rpw_field.pdf", quantity="r_prime",
             metadata=metadata)                        # R'w (C; Ctr)
field.report("DnTw_chain.pdf", metadata=metadata,
             verbose=True)                             # f | L1 | L2 | T | DnT

# Field impact: tapping-machine levels in the receiving room
li = np.array([58.0, 60.5, 62.0, 63.5, 65.0, 66.0, 66.5, 66.0,
               65.5, 65.0, 64.0, 62.0, 59.0, 56.0, 53.0, 50.0])
imp = building.impact_insulation(li, t2, volume=30.4)
imp.report("LnTw_field.pdf",
           metadata=ReportMetadata(requirement=58.0))  # L'nT,w (CI)
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/field_airborne_insulation_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/field_airborne_insulation.svg" alt="Field airborne measurement chain: the raw level difference D and the standardized DnT across the sixteen one-third-octave bands, with the reverberation correction shaded between them and the resulting DnT,w and R'w ratings annotated" width="80%"></picture>

*The receiving-room reverberation time turns the raw level difference $D$
into the standardized $D_{\mathrm{n}T}$ band by band; with $T$ above $T_0 = 0.5$ s
across the range, the correction lifts the curve slightly. The rating box
carries both single numbers of this measurement, $D_{\mathrm{n}T,\mathrm{w}}$ and $R'_\mathrm{w}$.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import building

# Field airborne: source/receiving levels and T per one-third-octave band
l1 = np.array([92.3, 93.1, 94.0, 94.4, 94.8, 95.0, 95.2, 95.4,
               95.3, 95.1, 94.8, 94.4, 93.9, 93.3, 92.5, 91.6])
l2 = l1 - np.array([38.2, 40.1, 42.6, 45.2, 47.8, 50.1, 52.3, 54.0,
                    55.6, 57.1, 58.2, 59.0, 59.6, 60.1, 60.3, 59.8])
t2 = np.array([0.62, 0.58, 0.55, 0.53, 0.52, 0.50, 0.49, 0.48,
               0.47, 0.46, 0.45, 0.45, 0.44, 0.43, 0.43, 0.42])
field = building.airborne_insulation(l1, l2, t2, area=12.5, volume=30.4)

# One line — the per-band DnT (and R') of the measured chain:
field.plot()
plt.show()

# By hand, from the result's fields:
bands = [100, 125, 160, 200, 250, 315, 400, 500,
         630, 800, 1000, 1250, 1600, 2000, 2500, 3150]
x = np.arange(len(bands))
w = building.weighted_rating(field.dnt)
fig, ax = plt.subplots()
ax.fill_between(x, field.d, field.dnt, alpha=0.2, label="10 log10(T/T0)")
ax.plot(x, field.d, "--o", label="D (level difference)")
ax.plot(x, field.dnt, "-s", label="DnT (standardized)")
ax.set_xticks(x, [str(b) for b in bands], rotation=45)
ax.set(xlabel="Frequency [Hz]", ylabel="Level difference [dB]",
       title=f"DnT,w = {w.rating} dB  (C={w.c:+d}; Ctr={w.ctr:+d})")
ax.legend()
plt.show()
```

</details>

Both example fiches are regenerated with `make reports` and kept rendered in
the repository; click either preview to open the PDF.

[![Field airborne ISO 16283-1 example report (PDF): One-page field airborne sound insulation test report between dwellings: the metadata header (client, construction description, partition area, room volumes, climate), the one-third-octave DnT table beside the measured-versus-shifted-reference curve, the boxed DnT,w (C; Ctr) field rating, the engineering-method statement and a PASS verdict against the 50 dB requirement.](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso16283_airborne_example.webp)](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso16283_airborne_example.pdf)

Field airborne fiche (AirborneInsulationResult.report), DnT,w (C; Ctr).

[![Field impact ISO 16283-2 example report (PDF): One-page field impact sound insulation test report for a floor under tapping-machine excitation: the metadata header, the one-third-octave L'nT table beside the measured-versus-shifted-reference curve with the 500 Hz read-off, the boxed L'nT,w (CI) field rating, the engineering-method statement and a FAIL verdict against the 58 dB requirement (a lower impact level is better).](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso16283_impact_example.webp)](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso16283_impact_example.pdf)

Field impact fiche (ImpactInsulationResult.report), L'nT,w (CI).

## Measurement uncertainty (ISO 12999-1)

A rating without an uncertainty is only half a result. ISO 12999-1 does not
re-measure anything; it tabulates the **standard uncertainty** $u$ of every
sound-insulation quantity, derived from inter-laboratory tests, and prescribes
how to expand and combine it. Which standard deviation is $u$ depends on the
**measurement situation** (Clause 5.2):

| Situation | Meaning | Standard uncertainty $u$ |
| :--- | :--- | :--- |
| **A** | laboratory characterisation (ISO 10140) | reproducibility $\sigma_\mathrm{R}$ |
| **B** | same location, different teams | in-situ $\sigma_\mathrm{situ}$ |
| **C** | same location, same operator repeated | repeatability $\sigma_\mathrm{r}$ |

The expanded uncertainty is $U = k\ u$ (Formula 2) with the coverage factor $k$
of Table 8. A two-sided interval $Y = y \pm U$ (Formula 3, $k = 1.96$ at 95 %)
*reports* a value; the **one-sided** factor ($k = 1.65$ at 95 %) *declares
conformity* with a requirement (Formulae 4/5).

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_iso12999_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_iso12999.svg" alt="ISO 12999-1 uncertainty flow: standard uncertainty from the tables, reduced by repeated measurements and combined in quadrature, then expanded by the Table 8 coverage factor into a two-sided report or a one-sided conformity decision" width="82%"></picture>

```python
from phonometry import building

# Situation B (same building, different teams) -> the in-situ standard deviation.
print(building.single_number_uncertainty("r_w", "B"))       # 0.9  dB  (Table 3)
u = building.band_uncertainty("airborne", "B")              # per-band u (Table 2)
# Look the band up; never index by position. The impact table has no 500 Hz
# band at all, so [10] would silently be 630 Hz there.
i = list(u.frequencies).index(500.0)
print(len(u.frequencies), u.uncertainties[i])      # 21 1.1  (the 500 Hz band)
u.plot()   # the per-band u(f) spectrum of Table 2 (needs matplotlib)

# Report R'w = 52 dB with a two-sided 95 % interval (k = 1.96, Table 8):
uv = building.uncertain_value(52.0, "rprime_w", "B")        # aliases resolve to r_w
print(uv.coverage_factor, round(uv.expanded_uncertainty, 1))    # 1.96 1.8
print(round(uv.lower, 1), round(uv.upper, 1))      # 50.2 53.8  ->  52 ± 1.8 dB

# Declaring conformity uses the ONE-sided factor (k = 1.65): does R'w provably
# clear a 50 dB requirement?
uc = building.uncertain_value(52.0, "rprime_w", "B", one_sided=True)
print(round(uc.expanded_uncertainty, 2))                # 1.48  = 1.65 x 0.9
print(round(52.0 - uc.expanded_uncertainty, 2))         # 50.52 = the lower bound
conformity = building.assess_requirement_conformity(
    52.0, uc.expanded_uncertainty, 50.0, bound="minimum"
)
print(conformity.passes)   # True
```

That is the whole content of `assess_requirement_conformity`: the measured 52.0
minus the one-sided expanded uncertainty 1.48 is 50.52, which still clears
50.0, so conformity can be *declared* rather than merely observed. The choice
of factor is the point. Reporting a value is a two-sided statement (the true
value lies somewhere in an interval) and takes `k = 1.96`. Declaring
conformity is a one-sided statement: only the lower end matters, because
nothing is at stake if the wall is better than claimed, so `k = 1.65` gives the
same 95 % confidence on the side that counts. Using the two-sided factor here
would demand 1.76 dB of margin instead of 1.48 dB and would fail results that
genuinely comply.

Impact quantities offer situations B/C only (Table 4, no 500 Hz band in the 2020
edition), and $\Delta L$ only situation A. Descriptors are written as listed,
lower case, with aliases (`rprime_w`/`dnt_w`→`r_w`, `lprime_n_w`→`ln_w`); combine independent
components in quadrature with `metrology.combined_standard_uncertainty`, and reduce by $m$
independent measurements with `reduce_by_independent_measurements` ($u/\sqrt{m}$).

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/insulation_uncertainty_demo_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/insulation_uncertainty_demo.svg" alt="A weighted rating reported with its two-sided 95 % expanded uncertainty in situations A, B and C, the reproducibility uncertainty widest and the repeatability uncertainty narrowest" width="80%"></picture>

*The same rating, reported three ways. Which interval applies is not a
property of the measurement but of the question: situation A is what a
laboratory quotes for a specimen, B what two teams measuring the same
installed partition should agree within, C what one team repeating itself
should. B is the widest of the three that a field report can honestly claim,
and it is the one that decides whether a result clears a requirement.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import building

# The same R'w = 52 dB reported in each situation with its two-sided 95 % U.
situations = ["A", "B", "C"]
vals = [building.uncertain_value(52.0, "r_w", s) for s in situations]

fig, ax = plt.subplots(figsize=(7, 4))
ax.errorbar(situations, [v.value for v in vals],
            yerr=[v.expanded_uncertainty for v in vals],
            fmt="o", capsize=8, color="tab:blue")
for s, v in zip(situations, vals):
    ax.annotate(f"±{v.expanded_uncertainty:.1f}", (s, v.upper),
                textcoords="offset points", xytext=(8, 4))
ax.set_ylabel("R'w [dB]"); ax.set_xlabel("Measurement situation")
ax.set_title("R'w = 52 dB with 95 % expanded uncertainty (ISO 12999-1)")
fig.tight_layout()
plt.show()
```

</details>

### `band_uncertainty()` / `single_number_uncertainty()` / `uncertain_value()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `measurand` | str | — | `'airborne'` / `'impact'` / `'impact_reduction'` | Selects Table 2 / 4 / 6 |
| `quantity` | str | — | `'r_w'`, `'ln_w'`, `'delta_lw'` (+ aliases, `+c`/`+ctr` variants) | Single-number descriptor |
| `situation` | str | — | `'A'` / `'B'` / `'C'` | Measurement situation (Clause 5.2) |
| `value` | float | dB | — | Best estimate $y$ to attach $U$ to |
| `coverage` | float | — | default `0.95` | Coverage probability (Table 8) |
| `one_sided` | bool | — | default `False` | One-sided factor for conformity checks |
| `upper_limit` | bool | — | default `False` | Select the $\sigma_\mathrm{R95}$ upper limit (airborne, situation A) |

`band_uncertainty()` returns a `BandUncertainty` (`frequencies`,
`uncertainties`); `single_number_uncertainty()` a float;
`uncertain_value()` an `UncertainValue` (`value`, `standard_uncertainty`,
`coverage_factor`, `expanded_uncertainty`, `coverage`, `.lower`, `.upper`). The read-only
`COVERAGE_FACTORS` mapping exposes Table 8 keyed by `(coverage, one_sided)`.

## Beyond the two-room measurement

Three neighbouring measurements have guides of their own,
and a fourth sits alongside them. The building envelope, measured against the
level 2 m in front of it and predicted from its elements, is
[Façade Sound Insulation](facade-insulation.md). When a full
engineering measurement is more than the question deserves, the octave-band
control method is
[Sound Insulation Survey Method (ISO 10052)](insulation-survey.md).
Every single number quoted above comes from the reference curves of
[Insulation Ratings (ISO 717)](insulation-ratings.md). And the
sound-intensity route to the same quantities, which reads the transmitted
power off the radiating face instead of the receiving-room level, is
[Sound Insulation by Intensity (ISO 15186)](insulation-intensity.md).

## What this guide covers

- **Covered.** ISO 16283-1:2014 (airborne field insulation: the level difference,
  standardized $D_{\mathrm{n}T}$ and apparent $R'$ of Clause 3.12-3.15 and the Clause 7.8
  position averaging) and ISO 16283-2:2020 (impact field insulation, the same
  normalisations with the sign flip) through `building.energy_average_level`,
  `building.airborne_insulation` and `building.impact_insulation`, each writing
  the Clause 14 test report with `.report()`; and ISO 12999-1:2020's tabulated
  standard uncertainties (the Clause 5.2 measurement situations A/B/C and the
  Table 8 coverage factors, one- and two-sided) via `building.band_uncertainty`,
  `building.single_number_uncertainty` and `building.uncertain_value`. The
  single-number ratings quoted here reuse the verified ISO 717-1/ISO 717-2
  engines.

- **Not covered.** Every field function here takes levels that the caller has already corrected
  for background noise (Clause 9.2 of ISO 16283-1). The *measurement* of the
  background level (source off, same positions, same averaging) is the
  operator's job, and nothing here verifies that the 6 dB floor was met; the
  correction itself is three lines of NumPy, written out under [Correcting for
  background noise](#correcting-for-background-noise-clause-92) above.
  (`building.background_correction` is the ISO 10140-4 *laboratory* variant and
  does not match the field thresholds.) ISO 16283-1/-2's own requirements on
  the measurement (the instrument classes and the calibrator check, the counts,
  distances, placements and averaging times of [Taking the
  measurement](#taking-the-measurement-iso-16283-1-clauses-7-and-9) and of
  [Taking the impact
  measurement](#taking-the-impact-measurement-iso-16283-22020-clauses-4-7-9-and-10),
  and the Clause 10 procedure for the reverberation time) are
  documented here and checked nowhere: energy-averaging happens once positions
  are supplied, but nothing verifies how many were taken, where or for how long,
  and the reverberation times are taken as given. The
  low-frequency procedure of [Small
  rooms](low-frequency-procedure.md) *is* implemented:
  the 25 m³ trigger, Formula (12), Formula (13) and the 63 Hz octave
  reverberation time of Clause 10.4, but it too is fed corner levels the
  operator measured, and the only sampling requirement it enforces is a warning
  below the four corners per source position Clause 8.3 asks for. The other members of the family are covered by their own guides: the
  façade part ISO 16283-3 ([Façade Sound
  Insulation](facade-insulation.md)), the survey
  method ISO 10052 ([Sound Insulation Survey
  Method](insulation-survey.md)), the rating
  engines ISO 717-1/-2 ([Insulation
  Ratings](insulation-ratings.md)) and the
  sound-intensity route ISO 15186-1/-2 ([Sound Insulation by
  Intensity](insulation-intensity.md)).

## See also

- [Insulation Ratings (ISO 717)](insulation-ratings.md): the
  reference-curve engine behind every weighted single number on this page.
- [Façade Sound Insulation](facade-insulation.md): the third
  part of ISO 16283, measured and predicted.
- [Sound Insulation Survey Method (ISO 10052)](insulation-survey.md):
  the octave-band control method these engineering methods are the reference for.
- [Heavy and Soft Impact Sources](heavy-impact-sources.md):
  the rubber ball and the bang machine, the other impact sources of ISO 16283-2,
  and the ISO 717-2 Annex D rating that goes with them.
- [Laboratory Insulation Measurement](insulation-lab.md): the
  ISO 10140 element characterisation these field quantities are compared against.
- [Sound Insulation by Intensity (ISO 15186)](insulation-intensity.md):
  the direct-power route to the same field and laboratory indices.
- [Predicting Sound Insulation (EN 12354)](../design/insulation-prediction.md):
  the in-situ performance predicted from laboratory element data.
- [Room Acoustics](../rooms/room-acoustics.md): the room parameters and
  reverberation times this guide's insulation chain builds on.
- [Levels](../../signals/levels/levels.md): energy averaging and the level metrics behind
  source/receiving-room levels.
- [Filter Banks](../../signals/filters/filter-banks.md): the IEC 61260 fractional-octave filters
  used for the insulation spectra.
- [Theory](../../reference/theory/rooms-buildings.md): the reference-curve derivation behind the
  weighted single-number ratings.
- API reference: [`building.measurement.insulation`](https://phonometry.dev/reference/api/building/insulation/) and [`building.measurement.uncertainty`](https://phonometry.dev/reference/api/building/uncertainty/).

## Quick answers

### What does DnT,w mean?

$D_{\mathrm{n}T,\mathrm{w}}$ is the weighted standardized level difference. Per
one-third-octave band, $D_{\mathrm{n}T} = D + 10 \log_{10}(T/T_0)$ references the
receiving-room reverberation time $T$ to $T_0 = 0.5$ s, with
$D = L_1 - L_2$ the source-to-receiving level difference (ISO 16283-1).
The ISO 717-1 reference-curve method then collapses the 16 bands from
100 Hz to 3150 Hz into the single number read at 500 Hz.

### What is the difference between R and R' in sound insulation?

The prime marks where the measurement was made: primed quantities ($R'$,
$L'_\mathrm{n}$, $L'_{\mathrm{n}T}$) are measured in the building and include every flanking
path, while the unprimed $R$ and $L_\mathrm{n}$ are laboratory properties of the
element alone, measured with flanking suppressed. In the field
(ISO 16283-1), $R' = D + 10 \log_{10}(S/A)$ with partition area $S$ and
Sabine absorption area $A = 0.16\ V/T$.

## References

- **Hopkins, C. (2007).** *Sound insulation*. Butterworth-Heinemann. <https://doi.org/10.4324/9780080550473>
  The comprehensive treatment of airborne and impact sound insulation: the measurement chains, the statistics of rooms behind the field quantities and the interpretation of the single-number ratings. ISBN 978-0-7506-6526-1.
- **International Organization for Standardization. (2014).** [*Acoustics — Field measurement of sound insulation in buildings and of building elements — Part 1: Airborne sound insulation*](https://www.iso.org/standard/55997.html) (ISO 16283-1:2014).
  The field airborne method this page implements: the level differences and normalisations.
- **International Organization for Standardization. (2020).** [*Acoustics — Determination and application of measurement uncertainties in building acoustics — Part 1: Sound insulation*](https://www.iso.org/standard/73930.html) (ISO 12999-1:2020).
  The standard uncertainties per measurement situation (Clause 5.2) and the Table 8 coverage factors; its precision framework builds on ISO 5725 (context, not implemented directly).
- **International Organization for Standardization. (2020).** [*Acoustics — Field measurement of sound insulation in buildings and of building elements — Part 2: Impact sound insulation*](https://www.iso.org/standard/77436.html) (ISO 16283-2:2020).
  The field impact method: the standardized and normalized impact levels, the Clause 14 test report and its Annex C results forms. The 2015 first edition is identical for the normalisations used here.
- **International Organization for Standardization. (2020).** [*Acoustics — Rating of sound insulation in buildings and of building elements — Part 1: Airborne sound insulation*](https://www.iso.org/standard/77435.html) (ISO 717-1:2020).
  The reference-curve rating and the spectrum adaptation terms C and Ctr interpreted above; also the single-number engine for the façade quantity (Annex F).
- **International Organization for Standardization. (2020).** [*Acoustics — Rating of sound insulation in buildings and of building elements — Part 2: Impact sound insulation*](https://www.iso.org/standard/69867.html) (ISO 717-2:2020).
  The impact reference-curve rating and the spectrum adaptation term CI, with the enlarged-range CI,50-2500 term.
- **Vigran, T. E. (2008).** *Building acoustics*. CRC Press. <https://doi.org/10.1201/9781482266016>
  A compact textbook companion for the sound-transmission physics behind these measurements. ISBN 978-0-415-42853-8.
