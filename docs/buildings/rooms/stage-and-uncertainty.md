<!-- Written by `make llms` from site/src/content/docs/buildings/rooms/stage-and-uncertainty.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/rooms/stage-and-uncertainty/

# Stage support and uncertainty (ISO 3382-1)

Every other page about ISO 3382-1 measures what a listener hears. This one
covers the two things the standard says about the measurement itself: what a
musician on the platform hears of their own instrument, and how much of a
measured reverberation time belongs to the room rather than to the noise the
room was excited with.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone.svg" alt="Four panels, one per measure. G, sound strength: an omnidirectional source with concentric dashed rings around it and a microphone 10 m away in a free field, with the note that a distance d of at least 3 m may be used instead and corrected by twenty times the logarithm of d over ten, and that the free-field measurement is averaged around the source every 12.5 degrees. J LF and L J, lateral energy: the source at the left, the direct sound dashed across to a microphone position, and beside the omnidirectional capsule a figure-of-eight pattern drawn as two lobes with its null pointing back along the direct sound. IACC, interaural correlation: a head seen from above on a stand over hatched floor with a microphone at each ear canal, dimensioned 1.2 m above the floor. ST, support on the platform: a stage platform with an omnidirectional source and a microphone 1.0 m apart, an arrow saying that anything else reflecting must be more than 2 m away, and the two integration windows, the direct sound from 0 to 10 ms with the floor reflection included and the reflected sound from 20 to 100 ms for early support and from 100 ms on for late. Underneath, a note that one impulse response gives the reverberation time while these four give what the room does to a listener, each with its own setup." width="100%"></picture>

*The fourth cell is this page: on the platform the microphone sits a metre from
the source, and everything else reflecting has to be further than two.*

## 1. Support: the hall answering the player

A musician a metre from their own instrument hears the direct sound and,
some milliseconds later, whatever the platform and the enclosure send back.
Annex C makes that a ratio, measured with the source and the microphone
1.0 m apart at the same height, with nothing reflecting within 2 m:

$$
\mathrm{ST}_\mathrm{Early} = 10 \lg \left[
    \frac{\int_{0.020}^{0.100} p^2(t)\ \mathrm{d}t}
         {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t} \right] \text{dB},
\qquad
\mathrm{ST}_\mathrm{Late} = 10 \lg \left[
    \frac{\int_{0.100}^{1.000} p^2(t)\ \mathrm{d}t}
         {\int_{0}^{0.010} p^2(t)\ \mathrm{d}t} \right] \text{dB}.
$$

Early support relates to ensemble, the ease of hearing the other players;
late support to how much of the hall comes back. Both divide by the same
direct sound, so their difference is a property of the hall and does not
move with how loudly the instrument was played.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/stage_support_windows_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/stage_support_windows.svg" alt="Three panels. Left: the energy envelope of a platform impulse response on a logarithmic time axis, with the direct window from 0 to 10 ms, the early window from 20 to 100 ms and the late window from 100 to 1 000 ms shaded, leaving visible gaps between 10 and 20 ms and after one second. Middle: both stage supports band by band for a platform with 1.9 seconds of decay, over the shaded typical ranges of Table C.1. Right: the standard deviation of a two-second reverberation time as a percentage of it, falling with the number of independent positions, for the 125 Hz and 1 kHz octave bands, against the 5 per cent just-noticeable difference" width="100%"></picture>

*The three windows, the two supports, and what the excitation costs.*

```python
import numpy as np
from phonometry import room

fs = 48000
# A unit direct arrival, one reflection in the early window and one in the
# late one: each support is then 20 lg of that reflection's amplitude.
response = np.zeros(round(2.0 * fs))
response[100] = 1.0
response[100 + round(0.050 * fs)] = 0.2
response[100 + round(0.400 * fs)] = 0.1

result = room.stage_support(response, fs, limits=None)
print(result.early.round(4))       # [-13.9794]  = 20 lg 0.2
print(result.late.round(4))        # [-20.]      = 20 lg 0.1

result.plot()   # both supports against the Table C.1 ranges
```

Table C.1 gives the typical ranges as −24 dB to −8 dB for the early support
and −24 dB to −10 dB for the late one, and prints "Not known" for both
just-noticeable differences, so this module has none. C.2.4 asks for the
250 Hz to 2 kHz octave bands, which is what `limits` defaults to, and puts
the standard deviation of one band in one position at 1 dB and of the
frequency- and position-averaged single number at 0.3 dB. That pair closes:
1 dB over the root of four bands in three positions is 0.2887 dB, which
rounds to the printed figure, and it holds for exactly those twelve readings.

**In bands.** The three windows are cut from the broadband response, counted
from the start of its direct sound, and each is filtered alone and integrated
with all of its ring-down, which is the time-windowing ISO 3382-1 A.3.4 asks
for. A 10 ms window filtered into the 250 Hz octave rings for far longer than
10 ms, and cutting after the filter instead hands part of the direct sound to
the early window. On 20 synthetic platform responses whose supports are
−12.00 dB and −12.37 dB in closed form (a direct sound and a decay of 1.5 s
that starts 12 ms after it), the octave means read −12.5 dB and −12.6 dB at
250 Hz, −12.9 dB and −12.4 dB at 125 Hz and −12.6 dB and −12.8 dB at 63 Hz.
Split after the filter, as phonometry did up to 4.1.0, the same responses
read −11.2 dB and −12.1 dB at 250 Hz, −4.1 dB and −7.6 dB at 125 Hz and
+9.5 dB and −0.8 dB at 63 Hz: under the 250 Hz that C.2.4 asks for, the
number was the filter's and not the stage's. Where a band holds so little beside
the rest of the response that the cuts of a window deliver more than half of what
it holds, the support that needs that window is NaN and an `AuditoriumWarning`
names the band. That takes values which would have been near those of another analysis:
in the 63 Hz one-third octave of two positions of a chapel, 12.90 m and 6.85 m from the
source, the window from 20 ms to 100 ms holds 1.02 and 1.33 times what the band holds of
the whole response, its cuts 0.63 and 0.61 times, and $ST_\mathrm{Early}$ is NaN where
it would read 12.7 dB and 10.0 dB and the sheet published with the recordings prints
14.0 dB and 10.5 dB. Those are neither the octaves nor the 1 m of Annex C.

**In noise.** The late window is 900 ms long and the direct one 10 ms, so
stationary noise that the direct sound hides fills the late support: 50 dB
under the direct sound it raised $ST_\mathrm{Late}$ by 0.9 dB to 1.1 dB from
500 Hz to 2 kHz. In a band that is seen to meet its noise, the mean noise
power is taken out of the three windows, as it is out of C80, and the same
records read within 0.02 dB in the mean of 12 and within 0.8 dB one by one.
So is it in a band with no decay line whose record shows it lies in its
noise, as `room_parameters` reads it. At 250 Hz only 4 of those 12 records let the
noise be seen, and their mean stays 0.6 dB high. An `AuditoriumWarning` says when
the start of the direct sound, from which the three windows are counted, could not
be told from the background. `onset_time_s` gives that start, in seconds from the
first sample of the response, and nothing is searched for or warned about.

**With another sound in the window.** The windows close at 0.1 s and 1 s
whatever the record holds. Where a band holds inside one of them a sound that is
not shown to be its decay, and that sound moves the level of the window by more
than 1 dB, the support is NaN and an `AuditoriumWarning` names the bands. The
record cannot tell whether such a sound belongs to the response, and a window cut
short would not be the printed quantity. A decay of $T$ = 0.4 s with a sound under
400 Hz held from 0.8 s after the direct sound on read in 4.1.0
$ST_\mathrm{Late}$ −0.4 dB to −11.2 dB in the octaves from 125 Hz to 500 Hz, for the −18.6 dB to −20.6 dB of
the decay, and reads none; the 1 kHz octave reads −20.1 dB, and the early support
is read in every octave. Each support is asked apart: a sound that comes in before
0.1 s can take both of a band.

A sound loud enough to hide the decay leaves no such point to find: with such a sound
6 dB over the first 50 ms of the decay, $ST_\mathrm{Late}$ reads 11.3 dB, 12.0 dB and
3.9 dB in those three octaves. The value is given, and an `AuditoriumWarning` names
the bands that show no decay to fit where the record ends over the background it held
before its direct sound and the level the band ends at would move the late support by
more than 1 dB. That level can also be the response still decaying, or a louder
background.

Not every sound beside the decay is told. It counts as support with nothing said in a
record that goes back to its background after it, as a door that slams inside the late
window does; where it leaves the broadband level at the end of the record less than
10 dB over the one before the direct sound, however high it stands in its own band, or
where nothing was recorded before that sound; and in the early support of a band that
shows no decay to fit. One that comes in before the decay of the band has met a
background can be taken for that background and off the whole window: with a sound under
400 Hz from 0.4 s on, in a decay of $T$ = 1.2 s that is 20 dB down there, the late
support of the 125 Hz octave reads −20.8 dB for −11.8 dB in one realisation, and in
another is NaN with nothing said. Listen to the first second of the response before
trusting a late support that stands out from its neighbours.

## 2. Two integration limits that are in the equations and not in the prose

The left-hand panel above shows two gaps, and neither is described by the
sentence beside the equation that makes it.

C.2.1 calls the early support "the reflected energy within the first 0,1 s",
but Equation (C.1) starts at 20 ms, not at the 10 ms where the direct window
ends. The interval between them counts for nothing, and taking the prose at
its word instead adds 17 % more energy in a 2 s hall, worth 0.68 dB against
the 1 dB standard deviation C.2.4 estimates for a single reading.

C.2.2 calls the late support "the reflected energy after the first 0,1 s"
with no upper bound at all, but Equation (C.2) stops at one second. That one
costs 0.01 dB at $T = 2$ s, where the decay is already 30 dB down by then,
and grows to 1.0 dB at $T = 8$ s: it separates cathedrals, not concert
halls.

The equations govern, and
[the errata register](https://phonometry.dev/reference/errata/iso-3382/#iso-3382-12009-c21-and-c22-the-prose-of-both-stage-supports-leaves-out-an-integration-limit) records both.

```python
import numpy as np
from phonometry import room

fs = 48000
response = np.zeros(round(2.0 * fs))
response[100] = 1.0
response[100 + round(0.050 * fs)] = 0.2
response[100 + round(0.400 * fs)] = 0.1

# An arrival in the 10 ms to 20 ms gap, and one past the one-second ceiling.
neither = response.copy()
neither[100 + round(0.015 * fs)] = 5.0
neither[100 + round(1.500 * fs)] = 5.0

plain = room.stage_support(response, fs, limits=None)
loud = room.stage_support(neither, fs, limits=None)
print(np.allclose(plain.early, loud.early))    # True
print(np.allclose(plain.late, loud.late))      # True
```

## 3. What the excitation costs

A reverberation time measured with interrupted noise is a measurement of a
random process, and Clause 7.1 says how much of the answer that randomness
owns:

$$
\sigma(T_{20}) = 0.88\, T_{20}
    \sqrt{\frac{1 + 1.90/n}{N B T_{20}}},
\qquad
\sigma(T_{30}) = 0.55\, T_{30}
    \sqrt{\frac{1 + 1.52/n}{N B T_{30}}},
$$

with $B$ the filter bandwidth, $n$ the decays measured in each position and
$N$ the independent positions, meaning source and receiver combinations
rather than receivers alone.

```python
from phonometry import room

# The 1 kHz octave: the clause puts B at 0.71 times the mid-band frequency.
print(room.filter_bandwidth(1000.0))                       # 710.0  Hz
print(room.filter_bandwidth(1000.0, 3))                    # 230.0  Hz

sigma = room.reverberation_time_standard_deviation(2.0, 710.0, positions=12)
print(round(float(sigma), 6))                              # 0.009044  s
print(round(100.0 * float(sigma) / 2.0, 3))                # 0.452  %
```

Two things fall out of the printed form that are worth knowing before
planning a survey.

**It grows as the square root of the decay time.** The $T$ in the prefactor
and the $T$ under the radical leave half a power between them, so a long
reverberation time carries a larger absolute uncertainty and a smaller
relative one. Four times the decay time is twice the standard deviation, not
four times it.

**The integrated impulse response is not free of it.** Clause 7.2 says the
method behaves like an average of ten interrupted-noise decays per position,
not like the infinity the theory gives, and that is what `decays` defaults
to. The difference is 7 % on $\sigma(T_{30})$ and 9 % on $\sigma(T_{20})$,
which is not a rounding.

```python
from phonometry import room

ten = room.reverberation_time_standard_deviation(2.0, 710.0, decays=10)
many = room.reverberation_time_standard_deviation(2.0, 710.0, decays=10**9)
print(round(float(ten) / float(many), 4))                  # 1.0733
```

The two coefficient pairs are not arbitrary. ISO 3382-2:2008 prints the same
result in general form, $\sigma(T)/T = G \sqrt{(1 + H/n)/(N B T)}$, with a
table of $G$ and $H$ against the evaluation range and against
$\gamma = T/T_\mathrm{det}$. The 88 % with $H = 1.90$ and the 55 % with
$H = 1.52$ are its 20 dB and 30 dB rows in the $\gamma = 5$ column, an
assumption ISO 3382-1 does not print.

## 4. Where a short decay stops being measurable

Clause 7.3 puts two lower limits on a decay time measured by traditional
forward analysis, and both are normative:

$$
B\,T > 16, \qquad T > 2\, T_\mathrm{det}.
$$

The first is the filter's own: a band of width $B$ cannot resolve a decay
faster than its impulse response. The second is the averaging detector's,
and it drops out when there is no detector, which is the case for the
backward integration of 5.3.3.

```python
from phonometry import room

print(round(float(room.min_reliable_reverberation_time(88.75)), 4))   # 0.1803  s
print(round(float(room.min_reliable_reverberation_time(2840.0)), 4))  # 0.0056  s
print(room.min_reliable_reverberation_time(710.0, 0.05))              # 0.1  s
print(round(float(room.min_reliable_reverberation_time(88.75, time_reversed=True)), 4))  # 0.0451  s
```

The 125 Hz octave binds hardest, because it is the narrowest: 16 over
88.75 Hz is 180 ms, and that is a bound the decay has to clear rather than
one it may equal, so a room at or below 180 ms cannot have its 125 Hz
reverberation time measured by forward analysis at all. ISO 3382-2:2008,
7.3 NOTE relaxes the product to $B\,T > 4$ "using the time-reversal
technique described in ISO 3382-1": one pass of the filter over the response
reversed in time, so that the filter rings before each sound and not into
its decay. That is the analysis
[`room_parameters`](room-acoustics.md#how-far-to-trust-a-decay-time)
applies by default, and `time_reversed=True` returns its bound: 45 ms in the
125 Hz octave. Filtering each band forward and backward, which this page
named here up to 4.1.0, is not that technique: two passes are a different
filter, and they do not earn the relaxed bound.

## What this guide covers

- **Covered.** The stage support of ISO 3382-1:2009, Annex C: Equations (C.1) and (C.2) with
  their printed integration limits, the Table C.1 typical ranges, and the two
  standard deviations C.2.4 estimates. And Clause 7: the standard deviation of a
  measured reverberation time from Equations (4) and (5), the two printed filter
  bandwidths, the ten decays Clause 7.2 values an integrated impulse response
  at, and the lower limits of Equations (6) and (7).

- **Not covered yet.** The measurement plan itself: the source directivity limits of Table 1 with the
  gliding average that qualifies a source against them, the minimum receiver
  counts of Table A.2, and the reporting contract of Clause 9.2.

## See also

- [Room Acoustic Parameters](room-acoustics.md): the
  decay times this page puts an uncertainty on.
- [Sound Strength G](sound-strength.md): how loud the
  hall is, against the same source at 10 m in a free field.
- [Spatial Impression](spatial-impression.md): where
  the sound comes from, measured with a second microphone.
- [Measuring the Room Impulse Response](room-impulse-response.md):
  the ISO 18233 acquisition of the responses this page measures.
- [Conformance report](../../CONFORMANCE.md):
  the closed-form window geometries and the printed coefficients the stage
  support and the Clause 7 uncertainty are validated against.
- API reference: [`room.auditorium`](https://phonometry.dev/reference/api/rooms/auditorium/)
  and [`room.acoustics`](https://phonometry.dev/reference/api/rooms/acoustics/).

## References

- **Davy, J. L. (1980).** The variance of impulse decays. *Acustica*, *44*(1), 51-56.
  One of the two references Clause 7.1 derives its coefficients from.
- **Gade, A. C. (1989).** Investigations of musicians' room acoustic conditions in concert halls. II: Field experiments and synthesis of results. *Acustica*, *69*(6), 249-262.
  The field work the stage support of Annex C comes from, and the source-receiver geometry it fixes.
- **International Organization for Standardization. (2008).** [*Acoustics — Measurement of room acoustic parameters — Part 2: Reverberation time in ordinary rooms*](https://www.iso.org/standard/36201.html) (ISO 3382-2:2008).
  Its Equation (A.4) and Table A.1 are the general form the two coefficients of ISO 3382-1 Clause 7 are one column of.
- **International Organization for Standardization. (2009).** [*Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*](https://www.iso.org/standard/40979.html) (ISO 3382-1:2009).
  Clause 7 and Annex C: the uncertainty of a measured reverberation time and the two stage supports.
