<!-- Written by `make llms` from site/src/content/docs/buildings/rooms/sound-strength.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/rooms/sound-strength/

# Sound strength G (ISO 3382-1)

Reverberation time says what a hall does to energy over time. It says
nothing about how **loud** the hall is: two rooms with the same T30 can sit
20 dB apart at the same seat. Sound strength, $G$, is the quantity that
closes that gap, and it is one of only two measures in ISO 3382-1 Table A.1
that a calibrated source is needed for, the other being the late lateral
sound level, which is referred to the same free field. Everything else on
the
[room acoustic parameters page](room-acoustics.md)
(EDT, T20, T30, C50, C80, D50, $T_\mathrm{S}$) is a decay time, a ratio of
energies or a centre time read from one recording alone, and survives any
gain you put in front of it. $G$ does not.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_room_second_microphone.svg" alt="Four panels, one per measure. G, sound strength: an omnidirectional source with concentric dashed rings around it and a microphone 10 m away in a free field, with the note that a distance d of at least 3 m may be used instead and corrected by twenty times the logarithm of d over ten, and that the free-field measurement is averaged around the source every 12.5 degrees. J LF and L J, lateral energy: the source at the left, the direct sound dashed across to a microphone position, and beside the omnidirectional capsule a figure-of-eight pattern drawn as two lobes with its null pointing back along the direct sound. IACC, interaural correlation: a head seen from above on a stand over hatched floor with a microphone at each ear canal, dimensioned 1.2 m above the floor. ST, support on the platform: a stage platform with an omnidirectional source and a microphone 1.0 m apart, an arrow saying that anything else reflecting must be more than 2 m away, and the two integration windows, the direct sound from 0 to 10 ms with the floor reflection included and the reflected sound from 20 to 100 ms for early support and from 100 ms on for late. Underneath, a note that one impulse response gives the reverberation time while these four give what the room does to a listener, each with its own setup." width="100%"></picture>

*Only the first cell is this page: $G$ is the measure that needs a reference,
and the reference is the same source at 10 m with no room around it.*

## 1. What G is

ISO 3382-1:2009, Equation (A.1) defines it as the energy of the measured
impulse response against the energy the **same source** produces at 10 m in
a free field:

$$
G = 10 \lg \frac{\int_0^{\infty} p^2(t)\ \mathrm{d}t}{\int_0^{\infty} p_{10}^2(t)\ \mathrm{d}t}
  = L_{pE} - L_{pE,10}\ \text{dB}.
$$

Both integrals are sound pressure exposure levels, Equations (A.2) and
(A.3), referred to $T_0 = 1$ s and $p_0 = 20$ µPa:

$$
L_{pE} = 10 \lg \left[ \frac{1}{T_0} \int_0^{\infty} \frac{p^2(t)}{p_0^2}\ \mathrm{d}t \right] \text{dB}.
$$

The reference quantities cancel in the ratio. They are there so that each
half is a level in its own right, which is what makes the three routes of
section 2 possible: you can obtain $L_{pE,10}$ without ever measuring
$p_{10}(t)$, and subtract it from a level you did measure.

All of this is Annex A, and Annex A is informative: it fixes the definition
everyone quotes, and nothing about $G$ is normative in ISO 3382-1.

```python
import numpy as np
from phonometry import room

fs = 48000
rng = np.random.default_rng(3382)

# The source at 10 m in a free field: one arrival, taken as the unit.
reference = np.zeros(int(0.2 * fs))
reference[480] = 1.0

# The same source heard at 20 m in the hall: half the direct pressure, and a
# reverberant tail carrying 2.8 times the free-field energy.
t = np.arange(int(2.0 * fs)) / fs
ir = rng.standard_normal(t.size) * np.exp(-3.0 * np.log(10.0) * t / 1.8)
ir *= np.sqrt(2.8 / np.sum(ir**2))
ir[480] += 0.5

res = room.sound_strength(ir, reference, fs)
print(res.frequencies.round(0))              # [ 126.  251.  501. 1000. 1995. 3981.]
print(res.strength.round(1))               # [5.9 4.  4.  4.8 4.7 4.9]  dB

res.plot()      # G against the Table A.1 typical range (needs matplotlib)
```

**Time zero is the direct sound, not the start of the file.** The start of
the direct sound is found once on each broadband response, by the rule of
A.3.4, and every band counts from it, so any propagation and system delay in
the recording is removed on both sides and cancels. Each integral opens 1 ms
before that start, in the background, and is taken on the response windowed
before it is filtered, with the ring-down of the band filter inside it. In a
band that holds so little beside the rest of the response that this cut delivers
more than half of what it holds, $L_{pE}$ and $G$ are NaN and an
`AuditoriumWarning` says so: that number would be of the cut and not of the room.

The *upper* limit is the one to watch. A.2.1 asks the integral to reach at
least the point where the decay curve has fallen 30 dB, and puts no limit on
how much further it may go, so read literally it would let $G$ grow with the
length of the tape: everything past the decay is noise floor, and $G$ has no
compensating denominator to absorb it the way C80 and D50 do. The integral
is therefore truncated where the fitted decay meets the noise floor and the
missing tail compensated with the fitted rate, which is the treatment 5.3.3
Equation (3) prints for this same integral and which
[`decay_curve`](room-acoustics.md) already gives
the same response. A synthetic response with no measurable noise floor is
integrated whole, so nothing moves for one.

A tail is worth adding only where the line behind it has seen enough of the
decay. Under 15 dB of it none is added, as `room_parameters` adds none to C50,
C80, D50 and $T_\mathrm{S}$, and the level is that of the samples the band
holds. A lecture hall cut 0.6 s after its direct sound reads $L_{pE}$ within
0.2 dB of the whole recording in the octaves from 125 Hz to 4 kHz; with the tail
the 500 Hz octave read 5.6 dB high. Such a level lacks what the record does not
hold: a decay of 4 s cut at 0.3 s has fallen 4.5 dB and lacks a third of its
energy, 1.9 dB.

A band of a response that `impulse_response` deconvolved, which stops where the
recording stops holding the sweep in it, keeps its tail. One that holds few decibels
of its decay before that stop is uncertain by it. In 54 synthetic recordings, of
sweeps of 1.5 s to 6 s stopped 0.05 s to 0.2 s after their end in rooms of 1.2 s to
5 s, such octaves lay up to 1.8 dB over the room and such one-third octaves up to
4.7 dB. They are still nearer to it than with no tail: 0.4 dB off against 0.9 dB, in
the root mean square of the octaves. Go on recording after the sweep for as long as
the room rings, and no band is stopped short.

One thing still needs saying out loud, and `sound_strength` says it with an
`AuditoriumWarning`: a room response that decays less than 30 dB before it
meets its noise floor or the record ends, short of the point A.2.1 asks the
integral to reach. The warning names the lowest such band and says how many
there are. The direct sound can stand 30 dB over a decay that the record cuts
sooner, and such a band is counted too where what the record holds past the
direct sound is more of the decay and worth more than 1 dB. A record that starts
at its direct sound has no background to tell that from, and its band is counted
where it is shown to go on falling: of 345 octaves of decays of 1 s to 4 s that a
cut at 0.3 s to 1 s left more than 1 dB low, 20 were not counted, and with
half a second of background before the direct sound none was missed. The warning does
not reach `sound_pressure_exposure_level`, which reads a free-field response too: a chapel cut 0.51 s after its direct sound reads
$L_{pE}$ 1.4 dB to 4.5 dB low in the octaves from 125 Hz to 1 kHz with no word
of it. A reference cut close after its arrival is not a problem
of its own: every record is filtered with silence after it, so the band
filter rings down inside the integral whatever the length of the file. A
free-field window that ends 5 ms after the arrival of a click gives the same
$G$ as one of 300 ms, to 0.01 dB in every octave from 63 Hz, where up to
4.1.0 a window of 20 ms read 0.7 dB light at 125 Hz and one of 10 ms 11 dB
light. What the window still has to hold is the response of the source
itself.

A constant offset, from a microphone or an interface, goes with every sample of
the reference. One 40 dB under the peak of a loudspeaker's response cut at its
direct sound adds 4 dB to its 63 Hz octave, or 9 dB if its sign is not that of
the direct sound, and takes them off $G$ there. It is read from the end of the
reference and taken off, and an `AuditoriumWarning` names the reference and the
band. That asks 0.2 s of record, and a noise that does not hide the offset: a
hum of 50 Hz, or a noise that rises towards low frequencies, can hide one up to
some 15 dB over it. Keep 20 ms or more of background before the direct sound
when you cut the reference, and its offset is read against that, however short
it is and whatever its noise.

A reference that does not stand clear of its noise is another matter. In a
band where the free-field record stands less than 30 dB above its
background, no decay can be fitted to say where the arrival ends, and
integrated whole the band grows with the length of the record: a short pulse
with white noise 45 dB under its peak read 1.7 dB high at 125 Hz from a
record of 0.5 s and 4.9 dB high from one of 2 s. The mean noise power of the
band is therefore taken out of the whole integral. That removes the growth
in the mean, which lands within 0.3 dB of the clean pulse at either length
over 16 records, but each record keeps its own scatter, decibels either way,
and `sound_strength` and `late_lateral_sound_level` name the reference in an
`AuditoriumWarning`. From 55 dB the two lengths agree within 0.02 dB record
by record and nothing is said. The same class of warning says when the start
of the direct sound of a response could not be told from the background, the
peak standing less than 35 dB above what precedes it: every integration
limit is counted from that start.

**What a band ends at is not always its background.** A record can end in its
background and one of its bands not: that band ends in a later sound, or still
in its own decay, and taking that level from every sample would take the sound
out with it.

A band of a record that sounds again after its decay is asked first whether it
holds that later sound, with a decay line or without one. Shown to hold it, the
band is read as the record cut before it reads it, by every measure of the room
([room acoustics](room-acoustics.md)), and the later sound is left
out. The 125 Hz octave of a 1 s decay with a noise in that octave alone from 2 s
on reads $L_{pE}$ 30.54 dB, what the record cut before that noise reads. With the
noise in it the band would read 32.60 dB, and 4.1.0, which added a tail to it,
read 55.41 dB.

A band can hold such a sound with no later sound of the whole record to name. In
a record that ends over the background it holds before its direct sound, a band
that rises to that end is read as the record cut at the lowest stretch the band
passes through, where that moves its $C_{80}$ or $T_s$ by more than a just
noticeable difference. The 125 Hz octave of a 0.8 s decay with a low-frequency
sound from 1.15 s to the end of the record reads $L_{pE}$ 33.12 dB, for 33.10 dB
without that sound; with the sound in it, it held 35.83 dB. A warning names the
band where what was left out would add more than 1 dB to its level, as here. One
cut for its $C_{80}$ or $T_s$ alone is named by `room_parameters`, and the
levels say nothing of it. Where digital silence follows the record, as it
follows a window laid over a decay, the band is cut only if the cut record ends
in the background held before the direct sound. Otherwise its level holds the
sound, and an `AuditoriumWarning` says so.

Any other band with no decay to fit is then asked what it ends at, and so is one
that fell less than 15 dB along a line that met no noise in a record that ends in
its background: a line so flat is no decay. The level it
ends at is told from its background where it stands over twice the level the
band holds before the direct sound, shown with 99 % confidence on how much two
levels read over stretches that short scatter. Three things can follow:

- In a record that sounds again after its decay, a band shown to end over the
  background before the direct sound is read by the levels up to where the record
  sounds again, though `room_parameters` reads it whole. One that the record cut
  there finds buried in its noise is not shortened: its background is louder after
  the direct sound than before it, and is taken out as below.
- In a record of one decay, a band shown to end over the background before its
  direct sound, and to decay all the way to that end, keeps every sample. The
  St. Nicholas Chapel with half a second of noise before it, cut half a second
  after its direct sound, reads its 125 Hz octave 0.4 dB to 0.5 dB under the
  whole response, where the mean taken out left it 1.9 dB to 2.3 dB low.
- Everything else has its mean noise power taken out as above. So does a band
  that holds no more than the level it ends at, which has none of its own left
  and reads NaN. And so does one that keeps its level from the direct sound on,
  goes flat before its end or comes up to it: a decay falls all the way, so that
  band ends in a background louder than the one before the direct sound. A record
  whose first part was cleaned or gated has one, and so does one whose noise
  starts with the source.

An `AuditoriumWarning` names the band wherever the later sound left out, or the
level kept, is worth more than 1 dB, the just noticeable difference of $G$, and
says when a band kept a later sound because it could not be shown to hold it. A
record with nothing before its direct sound gives the band no background to be
asked against: the same chapel cut the same way with nothing before it still
reads 125 Hz 2.1 dB to 2.4 dB low, and nothing is said. Leave some background
before the direct sound, and leave it as it was recorded. Where the response
has none, a recording of the background made with the same gain, put in front
of it with `np.concatenate([background, ir])`, serves as well for that band:
over four draws of that noise, half a second of it leaves it 0.4 dB to 0.6 dB
low. It does not give back what the cut took: the 500 Hz octave is 4.0 dB to
4.5 dB low with it and without it, and no warning names it
([what one record cannot tell](room-acoustics.md#what-one-record-cannot-tell)).

Join an array so, and not the result of `impulse_response`. Joined, that result is
an array too, and is read on past what its recording holds of each band: in rooms
of 5 s whose direct sound holds a tenth of the energy of the decay, recorded until
0.05 s after a sweep of 3 s, the 4 kHz octave is then 0.8 dB low, with nothing
said, where the result itself reads it within 0.3 dB of the room. With a direct
sound as strong as the decay it is 0.4 dB low. For a result, start recording half
a second before the sweep does, and give it as it comes.

A decay that meets a background louder than the one before the direct sound can
still pass for a decay to the end of the record, and leave its band a few
decibels high.

`onset_time_s` gives the start of the room response, in seconds from its first
sample, and that start is then neither searched for nor warned about. It does
not time the free-field reference, which keeps the start found on it. When the
reference is the record that needs a start, measure its level with
`sound_pressure_exposure_level(reference, fs, limits=..., fraction=...,
onset_time_s=...)` and pass it as `reference_level`: it is the same calculation,
with its own start. Give it the `limits` and the `fraction` of the call it goes
into. Six levels from 125 Hz passed to a call of six octaves from 63 Hz fit its
shape, and with the click above every $G$ comes out 3 dB low with nothing said.
A level also carries no noise to look at: the warning for a reference less than
30 dB above its background is raised only for a record passed as
`reference_ir`, so pass the record once and see whether a band is named before
using its level.

## 2. Three printed routes to the reference

An anechoic room 10 m across is rare, so A.2.1 prints three ways to obtain
$L_{pE,10}$ without one.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sound_strength_routes_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sound_strength_routes.svg" alt="Left: three printed routes to the free-field reference level at 10 m, plotted on a decibel axis 0.030 dB wide, landing 0.0206 dB apart around the exact value. Right: sound strength against source-receiver distance in a 15 000 cubic metre hall, with the direct-sound contribution alone and the Table A.1 typical range shaded" width="100%"></picture>

*The same source, measured three ways. The spread on the left is 0.0206 dB
and it is not a rounding error in the library: see section 3. The shaded
band on the right is what Table A.1 gives for the single number, the mean of
the 500 Hz and 1 kHz octaves, not for one band at a time.*

**Measure closer and correct.** Equations (A.4) and (A.8) apply the
inverse-square law from a distance $d \geq 3$ m:

$$
L_{pE,10} = L_{pE,d} + 20 \lg (d/10)\ \text{dB}.
$$

```python
from phonometry import room

print(round(room.free_field_reference_level(75.03, 5.0), 4))   # 69.0094
print(round(room.free_field_reference_level(83.4, 10.0), 4))   # 83.4  (the identity)
```

The note under (A.4) adds that the measurement is repeated around the
source and **energy**-averaged, so that the source's own directivity does
not decide the reference. `directivity_energy_average` is that mean:

```python
import numpy as np
from phonometry import room

bearings = np.arange(29) * 2.0 * np.pi / 29.0
levels = 80.0 + 20.0 * np.log10(np.abs(np.cos(bearings)) + 1e-12)
# The energy mean of a cosine pattern is exactly 10 lg(1/2) below its peak,
# whatever the bearing count; the arithmetic mean of the same decibels is not.
print(round(room.directivity_energy_average(levels), 4))   # 76.9897
print(round(float(np.mean(levels)), 1))                    # 74.2  (wrong: arithmetic)
```

**Measure in a reverberation room.** Equation (A.5) converts a diffuse-field
reading into the free-field one through the room's absorption area, with
$S_0 = 1$ m²:

$$
L_{pE,10} = L_{pE} + 10 \lg (A/S_0) - 37\ \text{dB}.
$$

```python
from phonometry import room

# A = 0.16 V / T (Equation (A.6)): 200 m3 at 3.2 s gives exactly 10 m2.
print(round(room.reverberation_room_reference_level(80.0, 10.0), 4))   # 53.0
```

Watch the constant if you are reproducing a hand calculation. (A.6) prints
$A = 0.16\ V/T$, which is $24 \ln 10 / c_0$ at $c_0 = 345.4$ m/s, while
`room.sabine_absorption_area` defaults to 343 m/s and so to 0.1611. The
difference moves $10 \lg(A/S_0)$ by 0.030 dB; pass
`speed_of_sound=345.39` to get the printed constant back.

(A.5) also carries **no Waterhouse correction**, unlike the
reverberation-room sound power method of ISO 3741 that it otherwise
mirrors. The omitted $10 \lg(1 + S\lambda/8V)$ is worth over a decibel in
the 125 Hz band of a small room, above the 1 dB just-noticeable difference
Table A.1 gives $G$. That is a property of the printed method, and the
library reproduces the method rather than quietly improving it.

**Use the source's sound power level.** Equation (A.9) needs no free-field
measurement at all:

$$
G = L_p - L_W + 31\ \text{dB}.
$$

```python
from phonometry import room

print(round(room.sound_strength_from_power(80.0, 100.0), 4))   # 11.0
```

A.2.1 asks for $L_W$ to be measured to ISO 3741, which lives in
[Sound Power](../../devices/emission/sound-power.md).

The printed A.2.1 carries two defects, both in
the [errata registry](https://phonometry.dev/reference/errata/iso-3382/). The same symbol
$L_{pE}$ names the hall's exposure level under (A.2) and the
reverberation-room level under (A.5), so substituting one into the other as
printed makes the hall vanish from $G$; the library keeps the two apart, the
hall's level coming from the `ir` that `sound_strength` measures and the
laboratory's as the `reverberation_room_level` of
`reverberation_room_reference_level`. And the note under (A.4) asks for a
measurement "at every 12,5°", a step that does not go into a full turn a whole
number of times, so `directivity_energy_average` takes at least 29 bearings
spread over the full turn and refuses fewer.

## 3. Why the routes cannot agree exactly

The 31 dB of (A.9) is the spread of a point source over the sphere of
radius 10 m and the 37 dB of (A.5) is the diffuse-to-free-field ratio at
the same radius. Both are printed as whole decibels, and both roundings are
correct:

$$
10 \lg (4\pi \cdot 10^2) = 30.9921\ \text{dB}, \qquad
10 \lg (16\pi \cdot 10^2) = 37.0127\ \text{dB}.
$$

The printed integers differ by exactly 6 dB. The closed forms differ by
$10 \lg 4 = 6.0206$ dB. So the reverberation-room route and the
sound-power route describe the same physical situation and **cannot** agree
to better than 0.0206 dB, whatever a library does. That is 2 % of the 1 dB
just-noticeable difference of Table A.1, so it never matters in a hall; it
matters when a test suite compares the two routes, which is why the
[conformance report](../../CONFORMANCE.md) pins the gap
rather than tolerating it.

The library prints what the standard prints. A version that quietly used
30.9921 dB would disagree with every hand calculation done from the page.

Both closed forms also hold at a characteristic impedance of exactly
400 N·s·m⁻³, which is the value that makes the reference quantities
consistent: $p_0^2 S_0 / \rho c = (20\ \mu\text{Pa})^2 / 400 = 1$ pW, the
reference sound power. Neither equation prints that caveat. Air at 20 °C
and 101.325 kPa is nearer 413 N·s·m⁻³, worth 0.14 dB, an order of
magnitude more than either rounding. The offsets are a convention of the
decibel scales, not a property of the air in the hall, and the library does
not make them follow the weather.

## 4. What G does in a hall

The right-hand panel above is the plot A.5 itself suggests drawing: "some
measures such as sound strength, G, tend to vary with the distance, and a
graphical plot of G as a function of source-receiver distance can be
useful". Near the source the direct field dominates and $G$ falls 6 dB per
doubling; past the critical distance the reverberant field takes over and
the curve flattens, at a level set by the room's absorption alone. Table A.1
gives −2 dB to +10 dB as the typical range in unoccupied halls up to
25 000 m³ (for the **single number**, the arithmetic mean of the 500 Hz and
1 kHz octave bands), which is what the "m" of $G_\mathrm{m}$ marks and what
`res.plot()` draws across the shaded band.

```python
import numpy as np
from phonometry import room

volume, surface, reverberation = 15000.0, 3800.0, 2.0
area = float(room.sabine_absorption_area(volume, reverberation))
constant = float(room.room_constant(surface, area / surface))
level = room.steady_state_spl(100.0, [10.0, 20.0, 40.0], constant)
print(np.round(room.sound_strength_from_power(level, 100.0), 1))   # [5.8 4.9 4.6]
print(round(float(room.critical_distance(constant)), 1))           # 5.9  m
```

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import room

power_level = 100.0
absorption_area = 0.16 * 200.0 / 2.0
diffuse_level = power_level + 10.0 * np.log10(4.0 / absorption_area)
level_at_5m = power_level - 10.0 * np.log10(4.0 * np.pi * 25.0)

routes = [
    ("anechoic room, 5 m", float(room.free_field_reference_level(level_at_5m, 5.0))),
    (
        "reverberation room",
        float(room.reverberation_room_reference_level(diffuse_level, absorption_area)),
    ),
    ("sound power level", power_level - room.SOUND_STRENGTH_POWER_OFFSET_DB),
]
exact = power_level - 10.0 * np.log10(4.0 * np.pi * 100.0)

fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 5.2))
for position, (label, value) in enumerate(routes[::-1]):
    left.plot([exact, value], [position, position], color="grey", lw=1.2)
    left.plot([value], [position], "o", markersize=11)
    left.annotate(f"{value:.4f} dB", (value, position), textcoords="offset points",
                  xytext=(0, 13), ha="center")
left.axvline(exact, color="black", ls=":", lw=1.3)
left.set_yticks(range(len(routes)))
left.set_yticklabels([label for label, _ in routes[::-1]])
left.set_xlabel("Reference level at 10 m, $L_{pE,10}$ (dB)")
left.set_title("Three printed routes, one reference")

volume, surface, reverberation = 15000.0, 3800.0, 2.0
area = float(room.sabine_absorption_area(volume, reverberation))
constant = float(room.room_constant(surface, area / surface))
distance = np.linspace(3.0, 45.0, 400)
strength = room.sound_strength_from_power(
    room.steady_state_spl(power_level, distance, constant), power_level
)
direct = room.sound_strength_from_power(
    power_level + 10.0 * np.log10(1.0 / (4.0 * np.pi * distance**2)), power_level
)
right.axhspan(-2.0, 10.0, color="#2ca02c", alpha=0.15)
right.plot(distance, strength, lw=2.2, label="$G$")
right.plot(distance, direct, ls="--", lw=1.5, label="direct sound alone")
right.axvline(float(room.critical_distance(constant)), color="grey", ls=":", lw=1.4)
right.set_xlim(3.0, 45.0)
right.set_ylim(-4.0, 14.0)
right.set_xlabel("Source-receiver distance (m)")
right.set_ylabel("Sound strength $G$ (dB)")
right.legend()
plt.tight_layout()
plt.show()
```

</details>

Classical theory flattens the curve completely. Real halls do not: Barron
and Lee measured a reverberant level that keeps falling with distance,
because the sound arriving at a far seat has taken longer to get there and
has been absorbed on the way. The curve above is the classical one, and it
reads as the optimistic bound on a real measurement.

## 5. The calibration that has to be shared

$G$ is a difference of two absolute levels, so it only survives a gain that
is applied to **both** recordings. `sound_strength` computes both exposure
levels from the responses it is given, so:

- a common calibration factor on the pair cancels exactly, and the
  [conformance report](../../CONFORMANCE.md) has a row holding
  it to that;
- a factor on one of them does not cancel, and shows up as a straight
  offset in every band of $G$;
- when the reference arrives as a *level* rather than as a response, the
  hall recording carries the calibration alone and must be an absolute one.

A bare NumPy array is read as pascals. A
[`Signal`](../../io/audio-files.md) brings its own calibration factor and
it is applied before the integral.

## 6. Where this sits

$G$ belongs to the group of Table A.1 quantities the library measures from
an impulse response. The decay times and energy ratios are in
[Room Acoustic Parameters](room-acoustics.md);
acquiring the response itself, with the source and microphone positions
ISO 3382-1 asks for, is in
[Measuring the Room Impulse Response](room-impulse-response.md).

## What this guide covers

- **Covered.** The sound strength of ISO 3382-1:2009, A.2.1: the energy ratio of
  Equation (A.1) measured from a pair of impulse responses, the sound pressure
  exposure level of Equations (A.2) and (A.3), the inverse-square correction of
  Equations (A.4) and (A.8) with the printed 3 m minimum, the reverberation-room
  route of Equation (A.5), the sound-power route of Equation (A.9), and the
  energy mean over bearings the note under (A.4) asks for.

- **Not covered yet.** The rest of Annex A and its neighbours: the stage support of Annex C, the
  measurement uncertainty of Clause 7, and the source directivity qualification
  of Table 1. The lateral energy measures of A.2.4 and A.2.5 and the interaural
  cross correlation of Annex B have a guide of their own,
  [Spatial impression](spatial-impression.md).

## See also

- [Room Acoustic Parameters](room-acoustics.md): the
  decay times and energy ratios read from the same impulse response.
- [Measuring the Room Impulse Response](room-impulse-response.md):
  the ISO 18233 acquisition of the responses this page compares.
- [Sound Power](../../devices/emission/sound-power.md): the $L_W$ that
  Equation (A.9) subtracts, measured to ISO 3741.
- [Absorption and Reverberation Time](enclosed-space-absorption.md):
  the absorption area Equation (A.5) converts a diffuse-field reading through.
- API reference: [`room.auditorium`](https://phonometry.dev/reference/api/rooms/auditorium/).

## References

- **Barron, M. (2009).** *Auditorium acoustics and architectural design* (2nd ed.). Spon Press.
  Where the sound strength came from as a design quantity, and how it behaves with distance in a real hall.
- **Barron, M., & Lee, L.-J. (1988).** Energy relations in concert auditoriums. I. *The Journal of the Acoustical Society of America*, *84*(2), 618-628. <https://doi.org/10.1121/1.396840>
  The measured departure from classical theory that explains why G keeps falling past the critical distance in a real hall.
- **International Organization for Standardization. (2009).** [*Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*](https://www.iso.org/standard/40979.html) (ISO 3382-1:2009).
  Annex A.2.1 and Equations (A.1) to (A.9): the definition of the sound strength and every printed route to its free-field reference.
- **Lundeby, A., Vigran, T. E., Bietz, H., & Vorländer, M. (1995).** Uncertainties of measurements in room acoustics. *Acta Acustica united with Acustica*, *81*(4), 344-355.
  The measurement uncertainties behind the integration-limit and calibration cautions of this page.
