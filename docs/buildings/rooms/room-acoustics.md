<!-- Written by `make llms` from site/src/content/docs/buildings/rooms/room-acoustics.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/buildings/rooms/room-acoustics/

# Room acoustic parameters (ISO 3382-1/2)

Room acoustics starts from one measurement: the **impulse response** (IR)
between a source and a receiver. Filter it into bands and integrate it, and
it yields reverberation time, clarity and centre time: everything
ISO 3382-1/2 asks about the sound field inside a single room. This page
turns a measured IR into those parameters: the Schroeder decay curve, the
evaluation windows, the validity flags and the accredited fiche. Acquiring
the IR itself (sweeps, MLS, where to measure) lives in
[Measuring the Room Impulse Response](room-impulse-response.md),
and the open-plan speech metrics of ISO 3382-3 in
[Open-Plan Office Acoustics](open-plan-acoustics.md). Two
separate decay measurements in a reverberation room, one with the room empty
and one with the specimen installed, yield a material's sound absorption;
that method (ISO 354) lives in
[Sound Absorption Measurement and Rating](../../materials/absorbers/absorption-measurement.md).
For sound insulation *between* spaces (the same IR measured either side of a
partition) see the companion
[Field Insulation Measurement (ISO 16283) guide](../insulation/insulation-field.md).

## How do I compute EDT, T20 and T30 from an impulse response in Python?

Pass the impulse response and its sample rate to
`room.room_parameters(ir, fs)`. It splits the response into octave bands
(`fraction=3` gives one-third octaves), integrates each band backwards into its
Schroeder decay curve and fits the evaluation range of each parameter, so
`res.edt`, `res.t20` and `res.t30` hold one decay time in seconds per band,
with the clarity `c50` and `c80`, the definition `d50` and the centre time `ts`
beside them. `res.t30_valid` says, band by band, whether the noise floor left
the fit enough decay range and the band is wide enough to resolve the decay.
On the stand-in response below, the octave values of `res.t30` average to
`1.21` s. What it means when EDT, T20 and T30
disagree is in
[Reading EDT, T20 and T30 against each other](#reading-edt-t20-and-t30-against-each-other).

```python
import numpy as np
from phonometry import room

# ir: your measured impulse response, sampled at fs hertz. Two seconds of noise
# decaying with a reverberation time of 1.2 s stand in for it here.
fs = 48000
t = np.arange(2 * fs) / fs
ir = np.random.default_rng(1).standard_normal(t.size) * np.exp(-3 * np.log(10) / 1.2 * t)

res = room.room_parameters(ir, fs)
print(res.frequencies.round())        # [ 126.  251.  501. 1000. 1995. 3981.]
print(res.edt.round(2))               # [1.17 1.28 1.15 1.12 1.19 1.17] s
print(res.t20.round(2))               # [1.17 1.24 1.2  1.25 1.24 1.2 ] s
print(res.t30.round(2))               # [1.2  1.18 1.23 1.21 1.21 1.21] s
print(res.t30_valid.all())            # True
print(round(float(res.t30.mean()), 2))  # 1.21 s
```

## Decay analysis and room parameters (ISO 3382-1/2)

The IR is filtered into octave (or one-third-octave) bands and each band is
turned into a **decay curve** by Schroeder backward integration of the
squared IR:

$$
E(t) = \int_t^{\infty} p^2(\tau)\ d\tau, \qquad
L(t) = 10 \log_{10} \frac{E(t)}{E(0)}\ \text{dB}.
$$

Integrating *backwards* removes the fluctuation that plagues a raw squared
IR and yields a smooth curve whose slope is the decay rate. Reverberation
times come from a least-squares line fit over an evaluation range,
extrapolated to a full 60 dB drop, $T = -60/\text{slope}$: **T20** over −5 to
−25 dB and **T30** over −5 to −35 dB, with **EDT** over the first 10 dB
(perceived reverberance). Energy splits at an early/late boundary give
**clarity** and **definition**,

$$
C_{te} = 10 \log_{10} \frac{\int_0^{te} p^2\ dt}{\int_{te}^{\infty} p^2\ dt}\ \text{dB}, \qquad
D_{50} = \frac{\int_0^{0.05} p^2\ dt}{\int_0^{\infty} p^2\ dt},
$$

with $te = 50$ ms → C50 (speech) and $te = 80$ ms → C80 (music), plus the
**centre time** $T_\mathrm{S} = \int t\ p^2\ dt / \int p^2\ dt$. Each parameter has a
**just-noticeable difference** (ISO 3382-1 Table A.1: EDT 5 %, C80 1 dB,
D50 0.05, Ts 10 ms) that sets how precisely it is worth reporting.

### How the decay is analysed

Between the recorded response and those formulas stand four choices, each
taken from a clause of the standard.

**The start of the direct sound is found once, on the broadband response.**
ISO 3382-1 A.3.4 places it "where the signal first rises significantly above
the background but is more than 20 dB below the maximum". `room_parameters`
takes the first sample of the squared broadband response within 20 dB of its
maximum, and every band counts its time from that sample: $t = 0$ is the same
instant at 125 Hz and at 4 kHz. Any propagation or system delay the recording
carries is removed, so a measured IR needs no manual trimming. Each integral
that starts at $t = 0$ opens 1 ms earlier, so that its edge falls in the
background and not inside the rise of the direct sound. What the record holds
before that 1 ms is left out of those integrals: in the thirty dodecahedron
responses of three rooms of the BRAS benchmark it is 0.009 % of the energy of
a one-third octave from 50 Hz to 10 kHz in the median, and 9.5 % at most.

**Each band is filtered with the time-reversal technique.** A band filter
rings after whatever it is fed, for a time of the order of the reciprocal of
its bandwidth, and a decay shorter than that ringing is the filter's and not
the room's. ISO 3382-1 4.2.2.3 and the NOTE of ISO 3382-2 7.3 answer with one
pass of the filter over the response reversed in time: the ringing then falls
*before* each sound and no longer inside its decay. That ringing is energy of
the band, so the backward integral starts before the direct sound, six
reciprocal bandwidths ahead of it, and 0 dB is the whole energy of the band.
The reverberation curve of a band therefore starts at a negative time and is
already a little under 0 dB at $t = 0$.

**The noise is subtracted and the integration is truncated.** Background
noise would make $E(t)$ level off. The noise power is taken from the last
tenth of the record; a line is fitted to the squared band response, the
integration stops where that line crosses the noise, and the part cut off is
added back as an exponential tail with the rate of the last 10 dB above the
noise (ISO 3382-1 5.3.3, Equation (3)). The noise power is also subtracted
from each sample before that point; 5.3.3 does not prescribe the subtraction
and Clause 6 admits it ("Other algorithms that provide similar results may be
used"). `truncation_level` says, per band, how far under 0 dB that tail
starts, and a decay time whose range reaches within 10 dB of it is NaN, not
a fit run into the tail.

**On a decay of two slopes the line is drawn again.** A line fitted from
5 dB under the peak follows the first slope, and where a slower part takes
over, as in coupled spaces, it meets the noise while the band still stands
over it. 5.3.3 asks for a line "through a representative part of the squared
impulse response", so the line is checked from 10 dB over the noise to 10 dB
under it. Where the band holds there more than twice the energy of the line,
and all it holds over the noise falls along a line that meets the noise
before the last tenth of the record, the line is drawn again through the
response less the noise: first between the two points where it stands 10 dB
over the noise and where it meets it, or through all the band holds over the
noise, whichever line meets the noise sooner, and then between those two
points of each line drawn, until two successive lines agree within 1 dB, as
Lundeby et al. (1995) iterate the point where the decay meets the noise. That
line gives the truncation point and the rate of the tail when it is 10 dB
under the noise before the last tenth begins. A decay of $T$ = 1 s and, from
25 dB down, of $T$ = 4 s reads T30 1.94 s in the 1 kHz octave without noise;
over a steady noise 50 dB under its start it reads 1.89 s, where 4.1.0,
truncated on the first slope, read 1.73 s, flagged valid.

A background that stands and then steps down, as when a machine stops while the
record runs, falls at once where a slower part falls all the way. The last
tenth of the record then holds a level the decay never met. Where a filtered
band shows the fall, the band is read to it, and the level it held is its
background, the one 5.3.3 has the decay line meet and the validity flags count
from. The band is read in up to 64 cells, and shows a fall in one of two ways:

- from where the line of its decay stands 10 dB over the noise the record ends
  in, a level of at least four cells that falls by 5 dB or more;
- from the maximum of the band, a steady level of at least eight cells that
  falls by 10 dB or more. The decay has to lie 10 dB or more under it at the
  fall, and the level 35 dB or more under the maximum, or 15 dB and scattered
  no more than noise. In a band that goes on to 140 dB or more under its maximum,
  15 dB are enough for a level that scatters more, unless it can be the slower part
  of the decay.

A decay of 0.5 s in a record of 4 s, over a noise 60 dB under it that is 10 dB
louder until 3.4 s, read a T30 of 10.6 s in the 500 Hz octave in 4.1.0, flagged
valid; it reads 0.51 s. A fall that no band shows so is drawn as a slower
part: with noise that steps down by 6 dB near the end of the record, the 125 Hz
octave of a decay of 1 s, analysed alone and filtered forward, reads T30 1.15 s
where its first line gave 1.07 s.

A machine that stops falls silent in every band at once, but a low or a narrow
band can hold too few cells of its noise to show it, or decay on a line that the
noise bends. The other bands say when. Where a third of the bands analysed
together, and two at least, show a fall, each within 40 ms of the middle one of
them, each of the rest is read to that time too, if its level falls there by 3 dB
or more over what its decay was losing just before, and that decay lies 10 dB or
more under the level it held. Where machines stop one after another, each such fall
is looked for in the band in turn, and what other bands show at other times does not
count. A low octave in the slower part of a decay of two slopes goes on falling
as it did, and is left as it is; in 2 of 80 synthetic records it still lost its T30, and
its T20 read 6 % and 7 % short. A
decay of 1 s over a noise 50 dB under it, 10 dB louder until 1.6 s of a record of
3.55 s, read a T30 of 2.8 s in the 125 Hz octave in 4.2.0, flagged valid, for the
1.0 s of the same decay without the noise. It reads none now, for that noise leaves
the band too little range for one.
What a deconvolution leaves in each band ends in one after another: further apart
than those 40 ms after a sweep of some seconds, so that it is asked of no other band.
After a sweep of 0.5 s or less the ends can be taken for one fall. A band analysed
alone can ask no other: `decay_curve(ir, fs,
band=125.0)`, or `room_parameters` with limits that hold one band, still reads the
2.8 s. Analyse the bands of such a record together.

**The early measures are windowed before they are filtered.** EDT, clarity
and definition depend on *when* energy arrives, and the delay of
a band filter moves energy across any boundary drawn after it. A.3.4 asks to
"time-window the broadband impulse response before any filtering". The centre
time draws no boundary, and that delay would stay in it: it is read as the
centre of gravity of the band with the delay of the filter taken out.
[The section on the energy ratios](#clarity-definition-and-centre-time-the-window-comes-before-the-filter)
shows what both change.

```python
# `np`, `fs`, `ir`, `res` and `room` come from the block above.
curve = room.decay_curve(ir, fs, band=125.0)     # the reverberation curve of one band
print(curve.quantity, round(float(curve.times[0]), 3))
# reverberation -0.067: six reciprocal bandwidths before the direct sound
print(round(float(np.interp(0.0, curve.times, curve.levels)), 2))   # -1.65 dB at t = 0

early = room.decay_curve(ir, fs, band=125.0, quantity="early_decay")  # the curve EDT is read from
print(early.quantity, res.decay_filtering)       # early_decay time_reversed
```

**When the start cannot be found.** The rule of A.3.4 needs a background to
rise from. When the maximum of the response is less than 35 dB above the
noise recorded before it, the start cannot be told from that noise;
`room_parameters` says so with a `RoomAcousticsWarning`, and the early
measures of that result are not to be used. On a response with 29 dB there
and 250 ms of pre-delay, the centre time of the 500 Hz octave read 322 ms
where it is 71 ms. Record more cleanly, or give the start yourself with
`onset_time_s`, in seconds from the first sample of the record. The error is
asymmetric: the reverberation times use only the *slope* of the decay and
barely notice where it starts, while C50, C80 and $T_\mathrm{S}$ integrate
*from* $t = 0$, so a wrong start is invisible in the number everyone checks.
One working rule follows: never trim an IR by hand to remove its pre-delay,
because the background before the direct sound is what the rule reads. A
record cut at the arrival raises no warning, whether the cut fell in the
right place or 50 ms late; `onset_time_s` gives the same start and leaves
the record whole.

**Video:** [Schroeder backward integration of the squared impulse response](https://raw.githubusercontent.com/jmrplens/phonometry-assets/9f0f4c16ee89cf45d9a3186e06b265358690345e/images/anim_schroeder.webm): The tail energy of the squared impulse response fills from the end while the backward integral advances toward t = 0, and the Schroeder decay curve emerges on a companion axis, ending with the T20 and T30 regression lines.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/schroeder_decay_dark.webp"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/schroeder_decay.webp" alt="Squared impulse response with its Schroeder backward-integrated decay curve, and the EDT, T20 and T30 regression windows marked" width="80%"></picture>

*The jagged squared IR (grey) integrates to the smooth Schroeder curve
(blue), which ends where the integration was truncated at the noise; the
T20 and T30 ranges are fitted on that curve, EDT on its first 10 dB, and
each is extrapolated to a 60 dB decay.*

```python
import numpy as np
from phonometry import room

fs = 48000
# Single-slope decay with T = 1 s: p^2 = exp(-13.8155 t)  (60/ln(10)/13.8155 = 1)
t = np.arange(fs) / fs
# ir: measured room impulse response; a synthetic single-slope decay stands in here.
ir = np.concatenate([np.zeros(10), np.exp(-13.8155 * t / 2.0)])

decay = room.decay_curve(ir, fs)          # Schroeder curve (0 dB at t = 0)
time, level = decay.times, decay.levels

res = room.room_parameters(ir, fs, limits=None)           # broadband single band
print(round(float(res.t30[0]), 2))                   # 1.0  s
print(round(float(res.c80[0]), 2))                   # 3.05 dB
print(round(float(res.d50[0]), 3))                   # 0.499
print(round(float(res.ts[0]) * 1000, 0))             # 72 ms

# Octave bands 125 Hz - 4 kHz (ISO 3382-1 default); use fraction=3 for thirds.
# A smooth exponential holds no decay inside a band, only the answer of the
# filter to its first sample, so noise under the same envelope stands in.
noisy = np.random.default_rng(3382).standard_normal(t.size) * np.exp(-13.8155 * t / 2.0)
octaves = room.room_parameters(noisy, fs)
print(octaves.frequencies.round())                   # [ 126.  251.  501. 1000. 1995. 3981.]
print(octaves.t30.round(2))                          # [1.02 1.   1.04 1.   1.03 1.  ] s
print(octaves.t30_valid.all())                       # True

octaves.plot()               # per-band EDT/T20/T30 + C50/C80 bars (needs matplotlib)
room.decay_curve(ir, fs).plot()   # Schroeder decay with EDT/T20/T30 fit overlays
```

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import room

fs = 48000
# Single-slope decay with T = 1 s: p^2 = exp(-13.8155 t)  (60/ln(10)/13.8155 = 1)
t = np.arange(fs) / fs
# ir: measured room impulse response; a synthetic single-slope decay stands in here.
ir = np.concatenate([np.zeros(10), np.exp(-13.8155 * t / 2.0)])
decay = room.decay_curve(ir, fs)          # Schroeder curve (0 dB at t = 0)
time, level = decay.times, decay.levels

# One line — Schroeder decay with the EDT/T20/T30 straight-line fits:
decay = room.decay_curve(ir, fs)          # a DecayCurve: read decay.times and decay.levels
decay.plot()
plt.show()

# By hand, the decay is just the Schroeder curve; mark the evaluation levels:
fig, ax = plt.subplots()
ax.plot(time, level, color="#1f77b4", label="Schroeder decay")
for db in (-5.0, -25.0, -35.0):      # T20 / T30 evaluation-window edges
    ax.axhline(db, ls=":", alpha=0.4)
ax.set_xlabel("Time [s]")
ax.set_ylabel("Level re steady state [dB]")
ax.set_ylim(top=3.0)
ax.legend()
plt.show()
```

</details>

For this single-slope decay EDT, T20 and T30 all return ≈ 1.0 s, and the
energy parameters match their closed forms (C80 = 3.05 dB, D50 = 0.499,
Ts = 72 ms). A real room has a steeper early slope, so EDT < T30.

**What the energy parameters mean.** C50 and D50 are the same measurement in two
units, tied by $C_{50} = 10\lg[D_{50}/(1-D_{50})]$; the printed pair above
satisfies it, since $D_{50}$ = 0.499 gives $C_{50}$ = −0.02 dB, so a speech
space aiming at $D_{50} > 0.5$ is aiming at $C_{50} > 0$ dB, and there is no
point quoting both as if they were independent evidence. For music, C80 in
unoccupied concert and multi-purpose halls up to 25 000 m³ typically runs
between −5 dB and +5 dB (the "typical range" column of ISO 3382-1 Table A.1),
with negative values reading as blended or reverberant and values above about
+3 dB as dry; $T_\mathrm{S}$ in the same halls runs between 60 ms and 260 ms and moves
inversely with clarity, and $D_{50}$ between 0.3 and 0.7. Two cautions go with
those ranges. They are single-position values in *unoccupied* halls, and an
audience shortens the decay and raises clarity, so an occupied hall is not
described by them. And unlike T30, the energy parameters are early-energy
quantities that vary strongly from seat to seat, so a single-position value
means little: report the spatial mean with its spread (below). The JND column
sets the reporting resolution in the other direction: a 0.5 dB difference in
C80 between two designs is not a difference at all.

On a real, frequency-dependent decay the per-band `.plot()` is the working
summary of the whole measurement: the decay times as grouped bars per octave
(invalid bands hatched) over a second panel with C50 and C80.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/room_parameters_bands_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/room_parameters_bands.svg" alt="ISO 3382 per-band parameters of a synthetic room impulse response: grouped EDT, T20 and T30 bars per octave band falling from about 1.4 s at 125 Hz to 0.7 s at 4 kHz, over a second panel where C50 and C80 rise with frequency" width="92%"></picture>

*A room whose reverberation time falls from 1.4 s at 125 Hz to 0.7 s at
4 kHz, the typical signature of a furnished room whose absorption grows with
frequency; clarity rises as the decay shortens.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal
from phonometry import room

# A synthetic room IR with a frequency-dependent decay: octave-band noise
# carriers whose T60 falls from 1.4 s at 125 Hz to 0.7 s at 4 kHz.
fs = 48000
rng = np.random.default_rng(3382)
t = np.arange(int(1.6 * fs)) / fs
ir = np.zeros_like(t)
for fc, t60 in [(125.0, 1.4), (250.0, 1.25), (500.0, 1.1),
                (1000.0, 1.0), (2000.0, 0.85), (4000.0, 0.7)]:
    sos = signal.butter(4, [fc / np.sqrt(2), fc * np.sqrt(2)],
                        btype="bandpass", fs=fs, output="sos")
    carrier = signal.sosfilt(sos, rng.standard_normal(t.size))
    ir += carrier * np.exp(-3.0 * np.log(10.0) / t60 * t)

# One line: per-band EDT/T20/T30 bars + C50/C80 (needs matplotlib).
octaves = room.room_parameters(ir, fs)
octaves.plot()
plt.show()

# By hand: the T30 spectrum from the result's fields.
fig, ax = plt.subplots()
ax.bar(np.arange(octaves.t30.size), octaves.t30)
ax.set_xticks(np.arange(octaves.t30.size))
ax.set_xticklabels([f"{f:g}" for f in octaves.frequencies])
ax.set_xlabel("Octave-band centre frequency [Hz]")
ax.set_ylabel("T30 [s]")
plt.show()
```

</details>

### Clarity, definition and centre time: the window comes before the filter

C50, C80 and D50 ask how much energy arrives before an
instant. A band filter delays what it passes, and the narrower the band the
longer the delay: the one-third-octave filter at 100 Hz is 23 Hz wide, and
its answer to a click reaches 20 dB under its peak 24.5 ms after the click.
Filter first and split afterwards, and energy that arrived early is counted
late. ISO 3382-1 A.3.4 names the remedy, "time-window the broadband impulse
response before any filtering", and its price: "The early and late
components of the impulse response are filtered separately, and the
integration periods in the equations of A.2 are increased to include the
energy delayed by the filters." `room_parameters` does that. The early part
is cut from the broadband response, filtered alone and integrated with all of
its ring-down; the late energy is what the band delivers when it is fed the
response from the boundary on.

The centre time draws no such boundary: it is the centre of gravity of the
energy of the whole band, and what the filter does to it is move it later by
its own delay. A single click, all of whose sound is at $t = 0$, would read
64 ms in that one-third octave. `room_parameters` takes the delay out and
keeps the band: its $T_\mathrm{S}$ is the centre of gravity of the squared
response filtered with the modulus of the filter's response and no phase,
which is also the mean of the centres of the filter run forward and run
backward. A click reads 0 ms in every band. A weak band whose arrivals cancel
one another in part, or whose noise was about all it held, can have its centre
of gravity before the start: of the 56 304 one-third octaves from 50 Hz to
10 kHz of 2346 measured responses, 176 read under zero and 26 under −2 ms. The
integral opens 1 ms before the direct sound, and a centre earlier than that lies
before every arrival counted in it: the filter spreads each arrival to both
sides of its instant, and what is left where arrivals cancel, or where noise is
taken off, can have its centre there. A `RoomAcousticsWarning` names the
lowest band under that −1 ms, as in 42 of those responses, and says how many
more there are. The value is kept: the noise taken off a band puts one early and
another late, and a mean that leaves the early ones out is too long. Do not read
one of them by itself.

Two impulses make the case in closed form. A direct sound and one reflection
of half its pressure 100 ms later hold four fifths of their energy before
50 ms and before 80 ms, in every band and whatever the filter:
$D_{50}$ = 0.8 and $C_{50} = C_{80} = 10\lg 4$ = 6.02 dB.

```python
# `np`, `fs` and `room` are the imports of the first block.
pair = np.zeros(int(1.5 * fs))
pair[2400] = 1.0                          # the direct sound, after 50 ms of silence
pair[2400 + int(0.1 * fs)] = 0.5          # one reflection 100 ms later, half the pressure

two = room.room_parameters(pair, fs, limits=(100.0, 101.0), fraction=3)   # the 100 Hz third
print(two.c50.round(2), two.c80.round(2), two.d50.round(3))   # [6.02] [6.02] [0.8]
print(round(10 * np.log10(1.0 / 0.25), 2))                    # 6.02 dB, the closed form
print((1000 * two.ts).round(1))                               # [21.3] ms, against 20 ms broadband
```

The centre of gravity of the two impulses is 20 ms after the first, and that
of their 100 Hz one-third octave is 21.3 ms. No delay is left in that figure:
the answers of so narrow a filter to two impulses 100 ms apart still overlap,
and the product of the two puts energy midway between them. It is a closed
form too, the one the conformance report holds that band to. In the 125 Hz
octave, whose wider filter has fallen silent by then, the same pair reads
20.0 ms.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/window_before_filtering_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/window_before_filtering.svg" alt="Two panels over the same time axis from 30 milliseconds before a direct sound to 300 milliseconds after it, in the 100 hertz one-third-octave band, with the direct sound at zero and a reflection of half the pressure at 100 milliseconds marked. Top: the band signal of the whole response, split 50 milliseconds after its own start into a part counted as early and a part counted as late, where the ringing of the direct sound runs well into the late part and the clarity reads 2.03 decibels. Bottom: the early and the late part cut from the broadband response at 50 milliseconds and each filtered alone, the ringing of the direct sound all counted as early, and the clarity reads 6.02 decibels" width="88%"></picture>

*The same two impulses in the 100 Hz one-third octave. Top, the band signal
of the whole response, split 50 ms after its own start (the first sample
within 20 dB of its peak, which is where an analysis that looks for the
start band by band finds it): the ringing of the direct sound is still
arriving when the boundary falls, part of it is counted late, and
$C_{50}$ reads 2.03 dB. Bottom, the response cut at 50 ms before any filter
and each part filtered alone: all of the direct sound stays early and
$C_{50}$ is the 6.02 dB of the closed form, as `room_parameters` returns
it.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry.filters import OctaveFilterBank
# `np`, `fs`, `room`, `pair` and `two` come from the snippet above.

bank = OctaveFilterBank(fs, fraction=3, order=6, limits=[95.0, 105.0])   # the 100 Hz third
cut = 2400 + int(0.05 * fs)                    # 50 ms after the direct sound
early = np.where(np.arange(pair.size) < cut, pair, 0.0)
whole = bank.filter(pair, sigbands=True).bands[0]
parts = [bank.filter(part, sigbands=True).bands[0] for part in (early, pair - early)]
ms = 1000.0 * (np.arange(pair.size) - 2400) / fs

# Filtered whole, the 50 ms counted from the band signal's own start.
start = int(np.argmax(whole ** 2 >= 0.01 * np.max(whole ** 2)))
split = start + int(0.05 * fs)
by_band = 10 * np.log10(np.sum(whole[start:split] ** 2) / np.sum(whole[split:] ** 2))
print(round(float(by_band), 2), two.c50.round(2))    # 2.03 [6.02]

fig, (top, bottom) = plt.subplots(2, 1, sharex=True)
top.plot(ms[start:split], whole[start:split], label="counted as early")
top.plot(ms[split:], whole[split:], label="counted as late")
top.set_title(f"Filtered whole, then split: C50 = {by_band:.2f} dB")
bottom.plot(ms, parts[0], label="early part, filtered alone")
bottom.plot(ms, parts[1], label="late part, filtered alone")
bottom.set_title(f"Cut at 50 ms, each part filtered alone: C50 = {two.c50[0]:.2f} dB")
bottom.set_xlim(-30.0, 300.0)
bottom.set_xlabel("Time after the direct sound [ms]")
top.legend()
bottom.legend()
plt.show()
```

</details>

The size of the effect follows the bandwidth. On decaying noise with a
reverberation time of 1 s, with the start looked for band by band and the
split made after the filter (what phonometry did up to 4.1.0), the mean of
10 000 records, taken in decibels, sat 3.7 dB under the closed-form C80 in the
100 Hz one-third octave and 1.9 dB under it in the 63 Hz octave, with the
centre time 35 ms and 19 ms long. Windowed before filtering, the same
records read 0.4 dB and 0.2 dB under it in the mean, and with the delay taken
out their centre time is 6 ms and 4 ms long; the standard error of those means
is under 0.04 dB and 0.3 ms. One record scatters about its mean by about 4 dB
and 3 dB, and by about 23 ms and 18 ms, in either analysis. From 1 kHz up the
two analyses agree within 0.1 dB in the octaves and within 0.4 dB in the
one-third octaves.

**A band that holds little beside the rest.** A cut puts a step into every
band. The two sides of it, filtered apart, hold more energy than they hold
together, and half of that excess is what the cut delivers of itself. In a band
that holds its part of the response nobody would notice. Where a band holds
little, as above a source that plays no high frequencies or under the lowest
frequency of a sweep, that step is most of what the filter delivers, and the
ratio read there is a ratio of two steps. `room_parameters` measures it, and a
reading is NaN where the cuts it rests on deliver more than half of what the
band holds of the response. An early decay time is held against its curve as
well: it is NaN where, over more than half of its span, the cut at each sample
delivers more than half of what the band holds from there on. One
`RoomAcousticsWarning` names the band, the readings and the cuts, and says which
decay times a band left with no C50, C80 or D50 lacks:

| Reading | Cuts it rests on | Field with the share |
| :--- | :--- | :--- |
| EDT | the start of the integrals, and those over the span of its first 10 dB | `edt_cut_share` |
| C50 and D50 | the start and 50 ms after the direct sound | `c50_cut_share` |
| C80 | the start and 80 ms | `c80_cut_share` |
| $T_\mathrm{S}$ | the start alone in a band that shows a decay line, where neither that cut nor the end of the record delivers more than a tenth; elsewhere the start and the larger of 50 ms and 80 ms | `ts_cut_share` |

$T_\mathrm{S}$ has no early or late part. It is read from the band filtered
whole from the start of the integrals on, and what the cuts at 50 ms and 80 ms
deliver cancels in it. What its two ends deliver does not: the cut at the start,
and the step a record ends on when it stops while the room still sounds. The
sample after the last one is not there to read, so that step is read from the
cuts in the last tenth of the record, the largest of them. The cuts at 50 ms and
80 ms are still asked where the band shows no decay line, because $T_\mathrm{S}$
then holds the noise of the whole record, or little but the steps of those cuts
where the sound of the record stops, and where either end delivers over a tenth,
because what is read is then partly that step. Take a decay of 0.4 s stopped 30
dB down, 0.2 s after its start, from a source that plays nothing above 250 Hz.
Filtered forward, its one-third octave at 630 Hz would read 0.186 s, where the
same decay from a source that plays every band reads 0.044 s.

```python
import warnings

from scipy import signal

# One decay of 1.8 s, and the same one from a source that plays nothing above 250 Hz.
rng, t = np.random.default_rng(1), np.arange(4 * fs) / fs
fall = rng.standard_normal(t.size) * np.exp(-3 * np.log(10) / 1.8 * t)
played = np.concatenate([np.zeros(fs // 10), fall / np.max(np.abs(fall))])
played += 1e-3 * rng.standard_normal(played.size)
dull = signal.sosfilt(signal.butter(8, 250.0, "low", fs=fs, output="sos"), played)

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    full, low = (room.room_parameters(x, fs, limits=(125.0, 2000.0)) for x in (played, dull))
print(full.c80.round(1))                  # [ 1.6 -0.7 -1.1 -0.5 -0.8] dB
print(low.c80.round(1))                   # [ 1.7  1.2 -0.3  nan  nan] dB
print(low.c80_cut_share[:3].round(1))     # [0.  0.  0.3]
print(low.c80_cut_share[3:].round())      # [118. 232.]
print(low.ts.round(3))                    # [0.106 0.126 0.141   nan   nan] s
print(low.edt.round(2))                   # [1.67 2.02 1.93  nan  nan] s
print(str(caught[0].message)[:56])        # The 500 Hz band holds too little beside the rest of the
```

The 500 Hz octave keeps its C80 (a share of 0.3) and loses C50 and D50 (3.4). It
keeps its $T_\mathrm{S}$ too, 0.141 s where the room gives 0.134 s, for the cut
at the start delivers next to nothing there. T20 and T30 are read from the band
filtered whole, with no cut, and are not touched. The level of one half is this
library's, and it is no test of accuracy. On three sets of synthetic records of
sources that roll off, 324, 648 and 720 of them, each band set against the same
record not rolled off, 86 to 89 in 100 of the C80 kept lie within 1 dB: 94 or
95 in 100 with a share under 0.02, 47 to 68 from 0.02 to 0.1, 22 to 44 from 0.1
to 0.2 and 17 to 33 from 0.2 to 0.5. The same share is worth more or less by the
record: in the last set, from 0.1 to 0.2, 27 in 100 where the decay holds as
much energy as the direct sound and 58 where there is no direct sound. No
warning says so of a value that is given. Read the share beside it. A cut that
takes energy out of the band counts as a share of zero. In the first set, 71 of
the 304 C50 withheld were right, and 8 of the 215 $T_\mathrm{S}$.

A computed response can hold as little. The arrivals of
[`image_source_rir`](room-image-sources.md) all have one sign, so
it holds most of its energy under the lowest octaves, where a loudspeaker plays
nothing. Of 34 such rooms of 5 m to 14 m, 23 read no EDT at 63 Hz and 15 no C80,
and three no EDT at 125 Hz. All of them read $T_\mathrm{S}$. With the default
`max_order` of 20 or more, and at least twice the longest side of the room over
the shortest, a high-pass filter at 20 Hz before the analysis [gives the C80
back, and the EDT where the orders cover its
decay](room-image-sources.md#a-high-pass-filter-before-reading-the-low-bands).
With fewer orders the same filter spoils $C_{50}$ and $C_{80}$ up to 8 kHz: read
the response as it is, from the 500 Hz octave up.

### Reading EDT, T20 and T30 against each other

The three times extrapolate the same 60 dB decay from different windows, so
their disagreement carries information:

- **T20 ≈ T30** (curvature below 10 %): the decay is close to a single
  straight slope over both evaluation windows, which is consistent with
  (though not proof of) a diffuse field, and either time can stand for
  "the" reverberation time of the band.
- **T30 > T20** (curvature above 10 %): the decay sags, with late energy
  decaying more slowly than early energy. The usual causes are coupled
  volumes (an open door to a corridor or stairwell, a deep balcony or a
  stage house feeding energy back) and strongly uneven absorption that
  leaves one room axis reverberant. No single number describes such a
  decay: report both windows together with the curvature, and treat the
  [statistical predictions](reverberation-prediction.md)
  with suspicion, because their diffuse-field assumption has visibly
  failed.
- **EDT far from T20/T30**: EDT is fitted where the direct sound and the
  first reflections still dominate, so it varies from seat to seat while
  T30 barely moves. EDT below T30 means the position receives strong early
  energy (close to the source, under a reflector): the room sounds drier
  there than its T30 suggests, because perceived reverberance follows EDT.
  EDT above T30 at one seat points to an echo or a focusing surface
  concentrating late energy there.

The three cases are three shapes, and they are worth seeing side by side before
you have to diagnose one.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_signatures_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_signatures.svg" alt="Three panels sharing a level axis, each a Schroeder decay curve of a synthetic impulse response with its EDT, T20, T30 and curvature printed: a straight single-slope decay with curvature near zero, a sagging two-exponential decay with a visible knee and curvature well above ten per cent, and a decay preceded by a strong direct sound and one early reflection whose early decay time falls far below the T30" width="92%"></picture>

*Three decays, one axis, all read by `room_parameters`. Left, a single
exponential at $T$ = 1.0 s: EDT, T20 and T30 all return 1.00 s and the curvature
is −0.1 %. Middle, a coupled volume: 98 % of the energy decaying at 0.6 s over
a 2.5 s tail, which puts a visible knee in the Schroeder curve and returns
EDT 0.72 s, T20 1.78 s, T30 2.18 s and a curvature of **23 %**: no single number
describes it. Right, the same 1.0 s tail preceded by a cluster of strong early
reflections in the first 25 ms: T20 and T30 are untouched at 0.99 s and 1.00 s,
the curvature stays at 0.5 %, and **EDT collapses to 0.58 s**: the seat sounds
drier than its reverberation time says, and only EDT knows.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
# `np`, `fs` and `room` are the imports of the decay block above.

rng = np.random.default_rng(3382)
span = np.arange(int(4.0 * fs)) / fs


def energy(t60):                       # the p^2 envelope of a T60 = t60 decay
    return np.exp(-6.0 * np.log(10.0) / t60 * span)


noise = rng.standard_normal(span.size)
tail = noise * np.sqrt(energy(1.0))

early = tail.copy()                    # a cluster of strong early reflections
amplitude = np.sqrt(6.0 * float(np.sum(tail ** 2)) / 8.0)
for k, i in enumerate(np.linspace(0, int(0.025 * fs), 8).astype(int)):
    early[i] += amplitude * 0.85 ** k * (1.0 if k % 2 == 0 else -1.0)

cases = {
    "single slope": tail,
    "coupled volume": noise * np.sqrt(0.98 * energy(0.6) + 0.02 * energy(2.5)),
    "strong early energy": early,
}
fig, axes = plt.subplots(1, 3, sharey=True, figsize=(13.0, 4.4))
for ax, (name, signal) in zip(axes, cases.items()):
    res = room.room_parameters(signal, fs, limits=None)
    room.decay_curve(signal, fs).plot(ax=ax)
    ax.set_title(f"{name}\nEDT {res.edt[0]:.2f}  T20 {res.t20[0]:.2f}  "
                 f"T30 {res.t30[0]:.2f}  C {res.curvature[0]:.0f} %")
plt.show()
```

</details>

### How far to trust a decay time

Three things make a decay time wrong without making it look wrong: a band too
narrow for the decay, a noise floor too close under it, and a decay that is
not one straight line. `room_parameters` measures each and reports it.

**The band.** A filter of bandwidth $B$ cannot follow a decay much faster
than its own response, and ISO 3382-2 7.3 draws the line with the
**bandwidth-time product**: $B\,T > 16$ for the traditional forward analysis
and, in its NOTE, $B\,T > 4$ with the time-reversal technique. $B$ is the
bandwidth of the band in hertz, which the result carries as `bandwidth`
(0.71 of the centre frequency for an octave and 0.23 for a one-third octave,
ISO 3382-1 7.1), and $T$ the reverberation time read in that band. The 125 Hz
octave is 89 Hz wide, so the forward analysis needs $T$ > 0.18 s there and the
time-reversed one 0.045 s; the 100 Hz one-third octave, 23 Hz wide, needs
0.70 s and 0.17 s. `room.min_reliable_reverberation_time(B)` returns the
first of each pair and `time_reversed=True` the second.

```python
import warnings
# `np`, `fs` and `room` are the imports of the first block.

# One room mode at 125 Hz whose energy falls 60 dB in 0.1 s, after 50 ms of
# silence: B T = 9, a decay the default resolves and the forward analysis
# does not.
grid = np.arange(fs) / fs
mode = np.concatenate([np.zeros(2400),
                       np.sin(2 * np.pi * 125.0 * grid) * 10.0 ** (-3.0 * grid / 0.1)])

default = room.room_parameters(mode, fs, limits=(125.0, 126.0))
print(default.decay_filtering, default.bandwidth.round(1))     # time_reversed [89.4]
print(default.t20.round(3), default.t20_valid)                 # [0.1] [ True]

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    forward = room.room_parameters(mode, fs, limits=(125.0, 126.0), decay_filtering="forward")
print(forward.t20.round(3), forward.t20_valid)                 # [0.112] [False]
print(caught[0].category.__name__)                             # RoomAcousticsWarning
# T20 in the 125 Hz band is 0.11 s, so B T = 10.0: not above the 16 that
#   ISO 3382-2:2008, 7.3 asks of forward analysis.
#   decay_filtering='time_reversed' is reliable from B T > 4.

width = float(room.filter_bandwidth(125.0, 1))                 # 88.75 Hz for the nominal 125 Hz
print(round(room.min_reliable_reverberation_time(width), 3))                      # 0.18 s
print(round(room.min_reliable_reverberation_time(width, time_reversed=True), 3))  # 0.045 s
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_filter_limits_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_filter_limits.svg" alt="Error of T20 in per cent on a logarithmic axis against the bandwidth-time product from 2 to 32, for a damped mode at the centre of the 125 hertz octave and of the 100 hertz one-third octave, analysed forward and with the time-reversal technique: the two forward curves fall from several hundred per cent at a product of 2 and cross the shaded five per cent band between 8 and 11, the two time-reversed curves start near thirty per cent and are inside the band from a product of 4, with vertical dotted lines at 4 and 16" width="88%"></picture>

*The error of T20 on a decay known in closed form, one damped mode at the
centre of the band, against $B\,T$: at each point the largest of sixteen
phases the mode can start with. Analysed forward (red), the filter's own
ringing is read as reverberation: T20 is twice too long at $B\,T$ = 4 in the
octave and still 17 % long at 8. Time-reversed (blue), the same band reads
within 4 % at $B\,T$ = 4 and within 1.2 % from 5. The dotted lines are the two
limits of ISO 3382-2 7.3, each where its curve has come inside the 5 % just
noticeable difference with margin to spare.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
# `np`, `fs`, `room` and `warnings` come from the snippet above.


def worst_error(centre, fraction, product, filtering):
    """Largest error of T20, in percent, of a damped mode over 16 starting phases."""
    t60 = product / float(room.filter_bandwidth(centre, fraction))
    span = np.arange(round(max(3.0 * t60, 0.5) * fs)) / fs
    errors = []
    for phase in np.arange(16) * np.pi / 16:
        tone = np.sin(2.0 * np.pi * centre * span + phase) * 10.0 ** (-3.0 * span / t60)
        record = np.concatenate([np.zeros(round(0.05 * fs)), tone])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", room.RoomAcousticsWarning)   # below the limit on purpose
            res = room.room_parameters(record, fs, limits=(0.9 * centre, 1.1 * centre),
                                       fraction=fraction, decay_filtering=filtering)
        errors.append(100.0 * abs(float(res.t20[0]) / t60 - 1.0))
    return max(errors)


products = (2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 11.0, 16.0, 23.0, 32.0)
cases = ((125.0, 1, "-o"), (100.0, 3, "--s"))
fig, ax = plt.subplots()
for filtering in ("forward", "time_reversed"):
    for centre, fraction, style in cases:
        ax.loglog(products, [worst_error(centre, fraction, each, filtering) for each in products],
                  style, label=f"{filtering}, {centre:g} Hz, 1/{fraction} octave")
ax.axhspan(1e-4, 5.0, alpha=0.15)          # the 5 % just noticeable difference
for limit in (4.0, 16.0):                   # the two limits of ISO 3382-2 7.3
    ax.axvline(limit, ls=":")
ax.set_xlabel("Bandwidth times reverberation time  B T")
ax.set_ylabel("Error of T20, either sign [%]")
ax.legend()
plt.show()

# The rows of the table below: forward octave, forward third, reversed octave, reversed third.
for product in (4.0, 5.0, 8.0, 16.0):
    print(product, [round(worst_error(centre, fraction, product, filtering), 2)
                    for filtering in ("forward", "time_reversed")
                    for centre, fraction, _ in cases])
# 4.0 [117.71, 55.62, 3.69, 1.62]
# 5.0 [62.78, 29.6, 1.11, 0.51]
# 8.0 [17.08, 9.16, 0.38, 0.05]
# 16.0 [1.2, 0.51, 0.13, 0.01]
```

</details>

| $B\,T$ | Forward, 125 Hz octave | Forward, 100 Hz one-third octave | Time-reversed, 125 Hz octave | Time-reversed, 100 Hz one-third octave |
| :--- | ---: | ---: | ---: | ---: |
| 4 | +118 % | +56 % | +3.7 % | +1.6 % |
| 5 | +63 % | +30 % | +1.1 % | +0.5 % |
| 8 | +17 % | +9.2 % | +0.4 % | +0.05 % |
| 16 | +1.2 % | +0.5 % | +0.13 % | +0.01 % |

**The flags.** `t20_valid` and `t30_valid` are true when four tests pass:
the time could be evaluated, the decay curve starts 35 dB (T20) or 45 dB
(T30) over the background noise, or more in a narrow band
([below](#how-much-decay-range-the-noise-floor-allows)), `bandwidth` times
the decay time exceeds the limit of the
analysis used, 4 by default and 16 with `decay_filtering="forward"`, and the
line fitted to the curve leaves no more than 300 ‰ of non-linearity.
`edt_valid` asks for 35 dB and takes the product with six times
`early_decay_span`, the time the first 10 dB took: the decay time of a
straight line that falls as fast, which must exceed 16 because the curve EDT
is read from is windowed, not time-reversed. An EDT over twice a T20 of its band that
is valid by itself, whatever its T30 says of it, is also asked for a line that leaves no more than 300 ‰. The times of a
band are held to each other as well: an EDT over three times its T20 is not valid,
and a T20 over 1.25 times its T30, beyond the scatter of the two, takes the flag of
both ([below](#times-that-no-decay-has)). A band that
fails the test of 7.3 also raises a `RoomAcousticsWarning` that names the lowest band that
fails, its decay time and its $B\,T$, as above; the `t20_valid` and
`t30_valid` flags tell the others.

**The shape.** A reverberation time stands for a whole decay only if the
decay is a straight line. ISO 3382-2 Annex B gives two indicators and the
result carries both. `nonlinearity_t20` and `nonlinearity_t30` are
$\xi = 1000\,(1 - r^2)$, in per mille, with $r$ the correlation coefficient
of the fitted line over its range (Equation (B.3)): typical values are 0 ‰
to 5 ‰, and above 10 ‰ the curve is far from a straight line.
`nonlinearity_edt` is that of the line of EDT, which runs over the direct sound
and leaves more: those levels are of a reverberation time. `curvature`
is $C = 100\,(T_{30}/T_{20} - 1)$, in per cent: 0 % to 5 % is typical, above
10 % is not a single slope.

```python
# The stand-in response of the first block again: noise that decays in 1.2 s.
span = np.arange(2 * fs) / fs
measured = np.random.default_rng(1).standard_normal(span.size) * np.exp(-3 * np.log(10) / 1.2 * span)
per_band = room.room_parameters(measured, fs)

print((per_band.bandwidth * per_band.t20).round())   # [ 105.  221.  428.  888. 1751. 3397.]  B T
print(per_band.nonlinearity_t20.round(1))            # [ 3.1 16.5  3.1  2.1  0.8  0.3] per mille
print(per_band.curvature.round(1))                   # [ 2.2 -4.8  2.1 -2.9 -2.4  0.9] %
print(per_band.t20_valid.all(), per_band.edt_valid.all())   # True True
```

The 250 Hz octave of that record reads $\xi$ = 16.5 ‰ over its T20 range: one
draw of noise in a band 178 Hz wide wanders that far from a line, and T20
(1.24 s) and T30 (1.18 s) of that band disagree by 5 %. A measured room does
the same in its low bands, which is why a reported reverberation time is a
mean over positions and why the indicator travels with it.

Those levels of Annex B are a reason to look at the curve, not a limit of
validity: a measured room passes them often. Clause 6 of ISO 3382-1 and of
ISO 3382-2 asks for more, that a reverberation time be specified from a curve
that follows approximately a straight line, and `t20_valid` and `t30_valid` are
false where the line leaves more than 300 ‰. That level is this library's,
measured and not printed. A second decay up to 15 times longer than the first
stays under it. Over it lie a background read as a second decay, and the knee of
a direct sound 20 dB or more over the reverberation: a decay of 0.5 s over a
background that fades by 12 dB between 3.0 s and 3.6 s of a record of 4 s reads
T30 of 3.0 s to 8.9 s in the octaves from 125 Hz to 4 kHz, its lines leaving
439 ‰ to 568 ‰. The value
is kept as it was fitted, no warning is given, and the fiche marks it with the
letter "c". Some values that are right by chance lose their flag too: of 32 T30
between 300 ‰ and 400 ‰ read under a direct sound 20 dB to 30 dB over the
reverberation, 5 lay within 5 % of the true time. And a slope that is not that
of the room can pass: measured in the Whispering Gallery of St Paul's Cathedral,
the 63 Hz octave reads T30 16.2 s, flagged valid at 46 ‰, where a single
resonance at 60.7 Hz with a decay time of about 35 s goes on under a band that
decays in 8.9 s. Its `curvature` of 49 % is what shows it. In one-third octaves
the same resonance is the reading of two bands. It lies inside the 63 Hz one, which
reads T20 of 18.8 s to 18.9 s in the three responses the deposit names "Facing" and, in
the three it names "Away", T20 of 11.6 s to 12.1 s and, in two of them, T30 of 18.1 s to
18.7 s. It lies outside the 50 Hz one, which reads T20 of 24.2 s to 25.0 s in the three
"Facing" and T30 of 24.1 s to 24.7 s in the three "Away". All of these are flagged
valid. Along the decay of the 50 Hz band 78 % to 98 % of what the filter delivers lies
between 59.7 Hz and 61.7 Hz and 0.6 % to 10.6 % inside the edges of the band, because
in the response before the filter the line stands 36.2 dB to 48.0 dB over all that lies
inside them. It comes in through the skirt of the filter, and any band filter of that
order reads it. The flags say nothing of it. What shows it is that the same band reads
no EDT, $C_{50}$, $D_{50}$ or $T_\mathrm{S}$ in any of the six, with the warning that it
holds too little beside the rest of the response, and, where T30 is given, a `curvature`
of 142 % to 183 %.

An early decay time is asked for the same level only beside its T20. A direct
sound that falls shortens the EDT and bends its line: 1 m to 2 m from a source
that is what A.2.2 defines, and no reason to refuse it. An EDT over twice the T20
of its band on a line that is not straight is something else, a regression over a
shelf and a step: after the direct sound too little follows for the curve to fall,
until more sound comes and goes. `edt_valid` is false where the EDT is over twice
a T20 that has its own range, resolution and line, whatever its T30 says of it, and
`nonlinearity_edt` is over 300 ‰, both levels of this
library, and over three times any T20, whatever its line. In the Whispering
Gallery of St Paul's Cathedral seven one-third octaves of three responses, between
1.25 kHz and 4 kHz, read EDT of 15.3 s to 16.8 s where T20 is 2.2 s to 4.5 s, on
lines of 753 ‰ to 826 ‰. The value is kept, no warning is given, and the fiche
marks it with the same "c". Of the measured EDT within one just noticeable
difference of a published value, the highest is 1.95 times its T20, on a line of
61 ‰.

What that leaves flagged is to be found by comparing the EDT with the T20 of its
band. An EDT of two to three times its T20 on a straighter line stays: in a low
band it can be sound that builds up slowly. So does the EDT of a shelf that stays
under twice T20. And between two and three times a T20 that is not valid by itself
the line of the EDT is not asked: of 2346 measured responses, 1 octave band and 6
one-third-octave bands keep the flag of such an EDT on a line over 300 ‰, one of
3.62 s where T20 is 1.72 s, on a line of 416 ‰. An EDT with no T20 is compared with
nothing. Compare those with T30.

### Times that no decay has

Two times of one band can each pass its own tests and not be the times of one decay.

An EDT over three times the T20 of its band is not flagged valid, on any line and
beside any T20, valid or not. A shelf that is level over its whole first 10 dB gives a
straight line: a direct sound 9 dB over the rest of a decay of 2 s, most of which
comes 0.3 s later, reads 26.8 s in the 500 Hz octave where T20 is 2.59 s, on a line
of 251 ‰. Of 61 919 EDT that the other tests leave valid in the measured responses,
32 are over three times their T20. None of those 32 has a published value in its band
to be held against.

A T20 over 1.25 times its T30 is not flagged valid, and neither is that T30, whatever
the flag of the other. The level of a sum of decays that start together is a convex
curve, however many they are, and a line fitted further down a convex curve is no
steeper: T30 is no shorter than T20. A room fed by another one bends the curve the other
way, by 3.1 % at most. Past 25 % the range of T20 holds something that is not that
decay, as the gap after a direct sound or a click far stronger than what follows it, a
sound held or repeated that then stops, or a simulation that runs out of reflections.
The excess must also be over four standard deviations of the ratio of the two times,
those of ISO 3382-1:2009, 7.1 for a single decay of interrupted noise ($n$ = 1), which
are 1.5 times those that 7.2 gives an integrated response: in a narrow band or a short
decay the two times scatter, and there the flag stays. The 25 % and the four are of this
library. Of the 2346 measured responses, 42 (1.8 %) have such a band in one of the two
filterings or fractions.

A broadband response is given no scatter, and there the 25 % decides alone. A response
that you filtered to one band yourself scatters as that band does, and read with
`limits=None` it can lose the flags of a straight decay: of 488 such decays of noise in
bands from 63 Hz to 160 Hz whose T20 was valid, 19 did, and none when they were read
with that band as `limits`.

The flag says that the two times disagree, not which of them is wrong. The T30 can be the
right one: in a library and two halls with 169 to 221 measured responses each, the 11
values of T30 that lose their flag, time-reversed, lie within 10 % of the median T30 of
the band in the room, and the T20 beside them 15 % to 121 % over it. The value is kept,
so hold it against the record cut as below, or against other positions.

Both rules take a flag and leave the value. The second gives a `RoomAcousticsWarning`
with the T20 and T30 of the lowest such band, and the fiche marks both with the letter
"c". Look at the decay curve and at where the response begins. If a click or a strong
direct sound comes well before the response you want, cut the record at the arrival of
the second sound, `ir[start:]`, and read it again: a hall of 1 s that starts 0.2 s after
a click reads T30 of 1.27 s to 1.67 s in the octaves from 125 Hz to 1 kHz, none of them
flagged valid, and T30 within 6 % of 1 s in every octave once cut.

Two kinds of wrong time keep their flags. A gap can bend the curve by less than the rule
asks: that same record read broadband gives T20 1.47 s and T30 1.20 s, a ratio of 1.22,
both flagged valid with no warning, and its one-third octave at 1.6 kHz 1.41 s and 1.21 s.
The `curvature` of -18 % is the sign to look for: but for the scatter of a narrow band, a
sum of decays gives none under zero, and a room fed by another one none under -3 %. And a
T20 far *shorter* than its T30 stays, because a small room or a place near the source does
the same: `curvature`, far over 10 %, shows that too.

### How much decay range the noise floor allows

A fit window is only as good as the decay range underneath it. ISO 3382-1
5.3.2 asks the source to produce "a decay curve starting at least 35 dB above
the background noise in the corresponding frequency band", and "a level at
least 45 dB above the background level" if T30 is to be measured.
`room_parameters` measures that level on the response itself. The tail it adds
past the truncation, the constant C of 5.3.3, is the energy a decay at the
rate of the band has left once it has fallen to the noise, so the start of the
decay curve stands over C by exactly what the decay stands over the noise.
`decay_range` is that level for the curve T20 and T30 are read from, and
`early_decay_range` for the one EDT is, in dB per band. It is not
`dynamic_range`, the level of the peak of the band over its noise floor (the
**peak-to-noise ratio**, PNR, of Hak, Wenmaekers, & van Luxemburg, 2012): a
strong direct sound lifts the peak and adds next to nothing to the decay. What
those authors call the **impulse response to noise ratio**, INR, takes the
energy of the whole response normalised to its decay time over the noise, and
is the decay range.

The flags ask those two levels, **35 dB for T20 and EDT and 45 dB for T30**,
which are also the 10 dB the analysis keeps between the end of a fit and the
truncation (25 + 10 and 35 + 10). In a band of low $B\,T$ the noise a decay ends
in moves the line further, and the level asked grows by
$10\lg(P / (B\,T))$ where $B\,T$ is under $P$: 250 for T20, 100 for T30 and
1200 for the 10 dB of EDT, whose 35 dB already stand 15 dB over the sum of its
range and that margin (10 + 10), so it only grows under $B\,T$ = 38. In the
100 Hz one-third octave and a decay of 1 s, $B\,T$ = 23, T20 is asked for
45.4 dB, T30 for 51.4 dB and EDT for 37.2 dB. The products are measured on
this analysis, not printed in the standard: at them the noise keeps 95 of 100
straight decays within the 5 % just noticeable difference, and they grow with
the range as the variance of a decay time does in ISO 3382-2, Equation (A.4).
A value under its flag may still be returned; one whose fit ends within 10 dB
of the compensated tail is NaN.

```python
# `np`, `fs` and `room` come from the first block. A decay of 1 s cut 0.8 s
# after its start, before any background, and the same decay over a noise.
fade = np.arange(2 * fs) / fs
whole = np.random.default_rng(1).standard_normal(fade.size) * np.exp(-3 * np.log(10) * fade)
cut = room.room_parameters(whole[: round(0.8 * fs)], fs)
print(cut.decay_range.round(1))            # [45.7 44.1 43.5 46.1 44.8 45.6] dB
print(cut.decay_range_is_lower_bound.all(), cut.t20_valid.all())      # True True
print(cut.t30_valid)                       # [ True False False  True False  True]

noisy = np.concatenate([np.zeros(fs // 20), whole])
noisy += 1e-2 * np.random.default_rng(2).standard_normal(noisy.size)
over_noise = room.room_parameters(noisy, fs)
print(over_noise.decay_range.round(1))     # [38.3 39.7 39.2 40.  40.4 39.9] dB
print(over_noise.dynamic_range.round(1))   # [44.7 45.4 49.5 49.8 47.6 49.8] dB
print(over_noise.t20_valid)                # [False  True  True  True  True  True]
```

The 125 Hz octave of the second record holds 38.3 dB, over the 35 dB of the
clause, and is asked for 39.3 dB because its $B\,T$ is 92.

**When the record ends before the band is seen to meet its noise**, it shows
only that the background is no higher than all the band holds over the last
tenth of the record, its own decay included. `decay_range` is then the range
over that level, `decay_range_is_lower_bound` is true, and the fiche prints it
with a ≥ sign. That is less than the record decays, by about 2 dB for a decay of
35 dB and 3 dB for one of 60 dB, and it is a bound in the sense a measured level can be: the
mean of a last tenth that lasts a few periods of the band scatters.

A record that ends within the decay shows no more range than the same signal
recorded on, as long as what follows is the decay and a steady background: not
0.1 dB more in 5547 bands of synthetic decays of 0.5 s to 2 s, nor in 2125
bands of 22 measured responses cut 20 dB to 45 dB into their decay. It can
show more where the longer record goes on to a level over the one the cut
record ended at. Of 723 bands of four other responses cut that way, from two
halls of the C4DM set, 13 showed over 0.1 dB more, and five, all in
the one-third octave at 160 Hz, 9.5 dB to 12.3 dB more. A record that ends after the band has met
its noise is another matter. The mean of its last tenth is then an estimate of
the noise from $2B\tau$ independent values, $\tau$ the length of that tenth,
and the band is still read this way only where the estimate came out low, so
the range given can stand over the true one. How often grows with how far the
decay line has fallen under the noise by the end of the record, and falls with
the number of values. In one-third octaves from 100 Hz to 5 kHz of decays of
0.5 s to 4 s over noise 33 dB to 48 dB down, against the same signal recorded
on: with the line 2 dB under the noise, two bands in three are still read this
way and 3 of 14 754 gave over 3 dB more; 5 dB under, 18 to 52 in 100 are, by
decay time, and 1 to 7 in 1000 of them gave over 3 dB more; 10 dB under, 3 to
34 in 100 and 2 to 5 in 100; 15 dB under, at most 23 in 100 and 6 to 30 in
100, by up to 9.4 dB; a decay of 0.5 s recorded 0.5 s past its noise gave 11.8
dB more in one of the 21 bands, 2 in 100, still read this way. With 32 values
or more in the last tenth, 3 of 22 735 bands gave over 3 dB more, 3.4 dB the
most seen. The flags hold such a band to the same levels, and the values they
pass stay at the accuracy those levels were set for: of the T20 flagged there,
1.0 to 2.6 in 100 by decay time were more than 5 % off the decay without
noise, with a 95th percentile of 3.6 % to 4.1 %, against 0.4 in 100 in bands
seen to meet their noise; within 3 dB over their level, 3 to 8 in 100. A range
seen to meet its noise is an estimate too: against the noise actually added it
read over 3 dB high in 4 of 100 bands, and the bound in 2 of 100.

**What a flag says, and what it does not.** It bounds the error that noise and
truncation leave on a decay that is a straight line. It does not bound a decay
bent by a strong direct sound or by a second slope: `nonlinearity_edt`,
`nonlinearity_t20`, `nonlinearity_t30` and `curvature` (ISO 3382-2, Annex B, above) tell those.
And one record of a narrow band is still one draw. With noise of their own
spectrum added to 66 measured responses at nine levels, four draws of each, 5
in 100 of the 1722 T20 flagged valid within 2 dB over their level are more than
5 % off the response without the noise, 2 in 100 from 2 dB to 4 dB over it, and
none of 3139 from 10 dB. Two things make them so. In a narrow band it is the
draw: where the decay is straight, with a `curvature` of 10 % or less without
the noise, 9 in 100 are as far off under a $B\,T$ of 100, 7 in 100 from 100 to
250 and 3 in 1000 over that, by up to 11 %. And where its `curvature` is over
10 %, 36 in 100 are, most of them short, by up to 24 % and one by 68 %, because
the noise hides the slower part of a decay of two slopes. In synthetic one-third octaves
whose record ends within 0.2 s past where they
meet their noise, 2 in 100 for a decay of 2 s, 5 in 100 for one of 1 s and 7
in 100 for one of 0.5 s. A band the analysis reads with no tail of its own
(separate arrivals, a second sound later in the record, a decay gated above
its background) has no decay range to measure, `decay_range` is NaN, and its
flags ask 35 dB (EDT), 46 dB (T20) or 54 dB (T30) of `dynamic_range` instead.
Nor is a value without its flag, or one that is not given, shown to be wrong:
the 5 kHz one-third octave of a lecture room of the ACE set, whose authors read
a T30 of 1.125 s, gives none for want of half a decibel of range. The levels are
not moved for it, because what they keep out elsewhere has no published value to
be checked against.

**What an EDT without its flag is worth.** ISO 3382-1 gives the EDT no level
of its own: A.2.2 reads it from the same integrated curve as the reverberation
time, and 5.3.2 asks that curve to start 35 dB over the background noise.
`edt_valid` asks those 35 dB of `early_decay_range`, and an EDT given without
its flag is of three kinds. Where it is over three times the T20 of its band, or
over twice one valid by itself and `nonlinearity_edt` is over 300 ‰, no straight line stands
for the first 10 dB,
and the value is no decay time of the room ([above](#how-far-to-trust-a-decay-time)).
The product `bandwidth * 6 * early_decay_span > 16` tells the other two apart.
Where that product is not exceeded, the first 10 dB fell faster than
the band filter can follow: the value is the filter's and not the room's,
whatever its range, and is not to be reported. Where it is exceeded and only
the range is short, the value is that of a curve the standard does not accept,
and how right it is depends on the band. Twenty-two measured responses,
analysed with stationary noise of their own spectrum added at eight levels,
gave an EDT within 5 % of that of the response without the noise (the just
noticeable difference of Table A.1) with an `early_decay_range` of 30 dB to
35 dB in 99 of 100 bands whose $B\,\mathrm{EDT}$ is 120 or more, in 92 of 100
from 38 to 120 and in 82 of 100 under 38; with 25 dB to 30 dB in 94, 77 and 60
of 100; with 20 dB to 25 dB in 75, 44 and 33 of 100. In a wide band the fit of
the first 10 dB therefore holds from about 30 dB, 5 dB under the level of the
standard; in a narrow one it needs that level, and from 35 dB to 40 dB 3 in
100 with a product of 38 to 120 are still further off. Synthetic decays say
the same of a wide band, 98 of 100 at 30 dB to 35 dB, unless the direct sound
stands 10 dB over the reverberation: then 39 of 100, and 63 of 100 with the
flag at 35 dB to 40 dB, because the range bounds what noise leaves in a
straight decay and that one is not. Hak, Wenmaekers, & van Luxemburg (2012,
Table III) find 95 of 100 octave values within one just noticeable difference
from a decay range of 31 dB for EDT, 37 dB for T20 and 43 dB for T30; their
measure of it, the INR, is the level `decay_range` and `early_decay_range`
give, not the peak over the noise. Report an EDT of the second kind with its
`early_decay_range`, and not as a value measured to ISO 3382-1.

When a band fails its flag, the order of remedies is: use T20 instead of T30
(it needs 10 dB less in a band of $B\,T$ over 250, 6 dB less under 100, where
both are asked for more, and 8 dB less of `dynamic_range` in a band with no
decay range); raise the level at acquisition, since doubling the sweep
length or the number of synchronous averages buys 3 dB each time; and only
then fall back to EDT, never to a fit stretched into the noise. EDT is asked
the same 35 dB as T20, of the curve that starts at the direct sound, so beside
a T20 that lost its flag for want of range it keeps its own only where T20 was
asked for more, in a band of $B\,T$ under 250: over octaves with each
filtering, and broadband once, of 2346 measured responses, in 633 of 1130 such
bands, and in none of 747 wider ones. Elsewhere the EDT comes without its
flag, to be reported with its range as said above. Hak, Wenmaekers, &
van Luxemburg (2012) study what the decay range does to each derived
parameter.

**Where the noise floor comes from.** The noise power is the mean of the last
tenth of the record, so the recording should hold the room's steady
background *after* the decay has finished; ISO 3382-1 4.2.2.3 recommends five
seconds plus the expected reverberation time as a minimum. A record cut
during the decay has no floor to read, because its last tenth is still
decaying sound. The analysis then integrates to the end of the record and
continues the fitted line beyond it, and `decay_range` says what range the
record shows, as a lower bound. The 1 s decay above, cut after 0.8 s,
shows at least 43 dB to 46 dB and keeps every T20, within 0.1 % of that of the
whole decay; cut after 0.6 s it shows 29 dB to 35 dB, and no T20 is valid; cut
after 0.4 s the energy ratios rest on an extrapolated tail, and a
`RoomAcousticsWarning` says so. Digital silence appended to a record is not
a background: the zeros are left out and the range is that of the record.

**When a window cuts the record before its background.** Zeros after a record
say that it was recorded whole, and a record cut by a window during its decay
and followed by zeros ends on its own decay: its last tenth holds the level the
decay had at the window, which a line fitted to the first slope of a two-slope
decay meets as it would meet a noise. That level is not the background 5.3.3
truncates at. Where at least 16 zeros follow the record, a band is taken to end
in its background only when the record holds one before its direct sound, ends
no more than 10 dB above it, and the band does too, its noise no more than 10 dB
above the power the band holds of the samples before the direct sound, read
through a Hann window so that their square ends add no rumble from outside the
band: a rumble can stand over the end of the broadband record and nowhere near
that of a band at 2 kHz. A record that holds nothing before its direct sound has
nothing to compare with, and its noise is believed only when the tail cut off
there lies more than 30 dB under the whole energy of the band. Any other band
holds the energy of its samples, nothing taken out and nothing added, in C50,
C80, D50 and $T_\mathrm{S}$ and in every auditorium measure; T20 and T30 keep
the truncation, and EDT the tail of a band that met no level. A record that ends
over the background it holds before its direct sound has three exceptions, and
three things to say, told below under *When digital silence follows such a
record*. A decay of $T$ = 0.1 s over a tail of $T$ = 4.6 s 15 dB under it, cut
0.5 s after its direct sound and followed by zeros, reads $C_{80}$ = 1.70 dB in
the 2 kHz octave, the ratio its samples hold; read as noise, the end of the
window took the late part with it and $C_{80}$ was NaN. The price is a record
trimmed at its direct sound, padded with zeros and ending in noise less than 30
dB under its decay: the noise of the whole record stays in. With the noise 20 dB
under the direct sound it adds about 1 dB of exposure level to 3 s of a 1.5 s
decay, 2 dB to 6 s, and 2 dB to 5 dB to 2 s to 6 s of a 0.5 s decay.

**When the background carries an offset.** A microphone or an interface can
add a constant offset to every sample. The time-reversed filter starts from
rest on the last sample of the record, where that offset is a step, and the
response of the band filter to the step stands over the noise the truncation
reads from the last tenth: on a 1 s decay with an offset 40 dB under its peak
and noise 80 dB under it, the 100 Hz one-third octave read with the offset
left in would give a centre time of 0.158 s where the record without it gives
0.033 s, and the broadband response one of 0.882 s for 0.066 s and no EDT. A record that
ends in its background, its last tenth within 10 dB of the noise before the
direct sound, has the mean of that last tenth taken from every sample before
its energy is measured, in each band, broadband and in the auditorium
measures, and reads as it would without the offset. The offset counts on both
sides of that comparison, so the last tenth must also hold nothing of its own
over the offset: its power about the offset measured before the direct sound
lies within 10 dB of the noise there, or at least 10 dB under the power of the
offset. On a record stored on a grid, as a 16-bit file is, that noise is read
no lower than one step rms, the step being the smallest distance between the
values before the direct sound when the whole record lies on a grid of that
step, however few steps the peak stands over it: up to that noise more than
half of the samples before the direct sound can sit on an offset of one step,
and their median alone would read no noise at all. A stretch that holds the
offset alone shows no step, and its noise is read as zero. Exact zeros put
before the record are no value of its background and are left out. A tone still
decaying on the offset, 13 dB over it in the last tenth, has a mean of its own
and not the offset's, and nothing is taken. A lateral record, and each ear of a
binaural one, reads its background up to the direct sound of the
omnidirectional record, or of the ear that hears it first: the peak a
figure-of-eight microphone finds on its own record can be a late reflection
with sound before it. A record that ends in sound is read as it was given,
because the mean of its end is sound and not an offset. An offset within
about 20 dB of the peak can be taken for the direct sound and stays: on that decay
with noise 45 dB under its peak, an offset 20 dB under it stays, and one 26 dB
under it is taken off.

A record that starts on its sound, or on digital silence, has no background to
compare its end with, and what it stands on is read from its end alone: the mean of
its last tenth, or of its last 0.1 s if that is longer. That is an offset where the
means of ten parts of it, and of every earlier part that is as quiet, scatter by
less than a tenth of it. The noise of wind between 1 Hz and 10 Hz does not pass for
one, and neither does a response as image sources give it, which holds exact zeros
between its first arrivals. An offset taken off so is told in a
`RoomAcousticsWarning`, or an `AuditoriumWarning`, where it would move the energy
of a band by more than 0.5 dB.

Four things are left. A record of less than 0.2 s keeps its offset. So does one
whose noise hides it. A white noise at 48 kHz hides an offset some 7 dB or more
under it in a record of 1 s or less, which can move the 63 Hz octave by up to
2.5 dB with that noise 45 dB under the peak. A noise of low frequencies hides
more: a pink one, or a hum of 50 Hz, can hide an offset up to some 15 dB over
it. With either of them 45 dB to 60 dB under the peak of a loudspeaker, an
offset left in so moved the 63 Hz octave by up to 9 dB with the pink noise and
the 125 Hz octave by up to 11 dB with the hum, with nothing said. A drift slower
than about 0.5 Hz can pass for an offset in a record of 1 s or less, mostly of
half a second or less. And so can the end of a computed response that was cut at
its first arrival and again before it died away, once noise, a filter or a
change of sample rate has filled the zeros between its arrivals: its clarity
then moves, and with noise mostly with nothing said, because the energy of the
band hardly does. Keep 20 ms or more of the background before the direct sound
and none of this is asked.

```python
# `np`, `fs` and `room` come from the first block. A decay of 1 s with 50 ms
# of background before it, the background running on to the end of the record.
generator = np.random.default_rng(2)
fade = np.arange(int(2.5 * fs)) / fs
faded = generator.standard_normal(fade.size) * np.exp(-3 * np.log(10) * fade)
recorded = np.concatenate([np.zeros(fs // 20), faded / np.abs(faded).max()])
recorded += 1e-4 * generator.standard_normal(recorded.size)   # 80 dB under the peak

plain = room.room_parameters(recorded, fs, limits=(50.0, 5000.0), fraction=3)
shifted = room.room_parameters(recorded + 0.01, fs, limits=(50.0, 5000.0), fraction=3)
print((1000 * shifted.ts[3]).round(1), (1000 * plain.ts[3]).round(1))  # 100.0 100.0 ms at 100 Hz
print(np.allclose(shifted.t20, plain.t20))                              # True
```

**When the noise buries a band.** The truncation rests on a line fitted to
the response from 5 dB under its smoothed peak to 10 dB over the noise. A
band with so little room that the response falls less than 0.5 dB over that
part gives no line: T20 and T30 are NaN, `truncation_level` is `inf`, nothing
is truncated or added, and EDT, C50, C80, D50 and $T_\mathrm{S}$ are those of
the whole record, noise included. When the record holds its background
before the direct sound and ends in it, a `RoomAcousticsWarning` names the
lowest such band; `truncation_level` is `inf` in each of them. On the chapel measured below, with white noise 45 dB under the peak of
the record, the 250 Hz one-third octave keeps 27 dB of dynamic range and its
centre time reads 2.55 s where the room's is 0.26 s: a value to discard, as
the warning says.

Where the record itself shows that such a band lies in its noise, the noise is
taken out instead. Four things show it, two of them held to the 1 dB just
noticeable difference of $C_{80}$ (ISO 3382-1:2009, Table A.1): the band meets
the level the record ends at within the first half of what is read of it; what
it holds after that meeting, less the power of that level, would change its
energy by less than 1 dB, up or down; its second half keeps that level within 1 dB, falling
or rising, a line through twenty cells of it at two standard errors; and its
maximum stands 15 dB or more over that level. A record that holds its
background before the direct sound must end in it as well. C50, C80, D50 and
$T_\mathrm{S}$ are then read up to where the band meets its noise, less the
noise power, with nothing added, and a warning says so of the lowest such band,
apart from the one that names the lowest other band with no line. The test asks
a product of bandwidth and record length of some 1500, so it reaches the wide
or high bands of long records. With white noise 30 dB under the peak of that
chapel, the 4 kHz octave of two seeds in four passes it and reads $C_{80}$ 6.04
dB and 5.24 dB, $D_{50}$ 0.709 and 0.719 and $T_\mathrm{S}$ 42 ms, where the
noise of the whole record gave −12.8 dB and −13.1 dB, 0.04 and 4.72 s, and the
record without the noise gives 4.25 dB, 0.650 and 67 ms. A record cut in its
decay, or one that ends near its noise, ends at a level that is still its own
decay and fails the test: taken off, that level would lose the $C_{80}$ the
record reads right.

A record that holds nothing before its direct sound cannot tell the level it
ends at from a background. A band that passes the four premises above is read
less its noise there too; nothing is taken off the others, and the warning
names the lowest of them where that level, were it noise, would move $C_{80}$
by more than 1 dB, and by how much. With noise 7 dB under the start
of a 1 s decay and the record starting at its direct sound, the four lowest
octaves read $C_{80}$ some 13 dB low and the warning names the 125 Hz one;
with the noise 25 dB under, every band has its line and nothing is said.

A record can also hold a background before its direct sound and end over it. It
does not show "the final background level following the decay" that ISO
3382-1:2009, 4.2.2.3 asks of it: what it ends at is the response still
decaying, a later sound or a louder background, and nothing in the record tells
which. Each band is then asked what that level is before it is taken for its
background. The standard says nothing of how to read a record without that
level, so these readings, and the levels they are held to, are this library's:

- **A band that rises to its end is read before it rises.** A decay does not
  rise, so what the band holds after the lowest stretch it passes through is
  not shown to be its decay. It is read as the record cut there reads it, where
  that moves $C_{80}$ or $T_s$ by more than a just noticeable difference (Table
  A.1) and the cut leaves the band a decay of 15 dB or more; the warning says
  where the record was cut. A decay of $T$ = 0.8 s followed, 1.15 s after its
  direct sound, by a low-frequency sound 10 dB under its start that lasts to
  the end of the record reads $C_{80}$ 10.15 dB in the 125 Hz octave, for 10.14
  dB without that sound; 4.1.0 read none. No decay time is given
  within 10 dB of what was left out, so that octave reads none. A late sound of
  the response itself is left out in the same way, a strong reflection from a
  far wall or the late energy of a coupled space, where the record is cut soon
  after it: a decay of 1.4 s with a second one 1 dB under it 0.45 s later, cut
  80 ms after the second starts, reads $C_{80}$ 9 dB to 13 dB in its octaves
  for the 0.0 dB to 0.4 dB of the response not cut. The warning says that the
  record cannot tell.
- **A band that was still decaying is read to its last sample.** A line drawn
  through a direct sound crosses the level the band ends at long before the
  end, and that level is not noise where the band goes on falling 3 dB or more
  after the crossing, or where the record holds separate arrivals and no decay.
  Nothing is then taken off. Cut 0.5 s after a direct sound 10 dB stronger than
  it, a decay of $T$ = 2 s reads $C_{80}$ 12.4 dB in the 250 Hz octave, for
  12.5 dB in the record not cut; 4.1.0, which took that level for noise, read
  14.4 dB. The warning of the lowest band that falls less than 30 dB says that the
  level was read as the decay of the band. How far the band falls is then known
  only from below (`decay_range_is_lower_bound`), and an EDT with an
  `early_decay_range` under 35 dB loses its flag and keeps its value. It
  happens in decays of two slopes cut short.
- **Any other band says that its record does not show the level.** Nothing is
  taken off one with no decay line, and nothing is added; the warning names the
  lowest where that level would move $C_{80}$ by more than 1 dB. One with a
  line takes the level it meets for its noise, and the warning of the lowest
  band that falls less than 30 dB says that the level is not shown to be that.

[`sound_strength`](sound-strength.md),
`sound_pressure_exposure_level`, `late_lateral_sound_level`, `decay_curve` and
`decay_time` read the bands the same way. `decay_curve` and `decay_time` always
say that a band was read before it rises, as `room_parameters` does. The three
levels say it where what was left out would add more than 1 dB to the level: a
band cut because its $C_{80}$ or its $T_s$ moves can keep its level, and nothing
is said of it then. Of one read to its last sample they say nothing, and their
values move with it: $L_J$ of the 250 Hz octave of the second record above, with
half its pressure as the lateral response, goes from 1.1 dB to 17.3 dB, for 17.1
dB in the record not cut. `early_lateral_energy_fraction` says nothing of
either. [`stage_support`](stage-and-uncertainty.md) reads no
support whose window holds the sound a band is read without, where it moves that
window by more than 1 dB, and warns of it. It says nothing of a sound that moves
the window by less, nor of a band read to its last sample as its own decay. Four
things stay as the record leaves them. A record cut while it decays over a
steady sound louder than what precedes its direct sound can have that sound read
as its decay: in 16 synthetic records of that kind the worst $C_{80}$ of an
octave is 3.8 dB off (22.7 dB if the level is taken for noise), but 2 of the 167
octave readings that were within 1 dB no longer are. A narrow band can be read
as still decaying by its own scatter: one-third octaves at low frequencies are
the ones to look at twice. The two filterings can answer differently for one
band, whose lowest stretch they deliver differently. Where every band falls 30
dB or more and none rises nothing is said, though a band can still be read as
its own decay. And nothing is asked where the record ends within 10 dB of what
it holds before its direct sound. The two levels compared are those of the
broadband response, so a sound over the end of one band alone is not asked for
where the rest of the record drowns it. Nor is anything asked of a record that
starts at its direct sound, which holds no level to compare: the second record
above, read from half a millisecond before that sound, gives $C_{80}$ 15.9 dB and
27.8 dB in its 125 Hz and 250 Hz octaves, for the 13.8 dB and 12.5 dB of the
record not cut, and its warnings speak only of how far the bands decay. A
recording of the background put in front of such a record gives it that level
([below](#what-one-record-cannot-tell)).

What a record lost when it was cut does not come back either. Of 6144 octave and
one-third-octave bands of synthetic decays of 1 s to 4 s cut 0.25 s to 1.6 s after
their direct sound, 5488 read $C_{80}$ within 1 dB of the record not cut. Of the
656 others 8 read none and 16 lie more than 3 dB off, 12.6 dB the worst; and 2052
$T_\mathrm{S}$ lie more than 10 ms off, all in results that carry a warning. Of a
measured record there is no truth to set the reading against. The four 125 Hz octaves
of the C4DM Great Hall that are read before they rise come nearer to those of the
same hall that show a decay line, which speaks for the cut and does not prove it.
Record on until the level stays where it was before the source sounded.

**When digital silence follows such a record.** The zeros say that it was
recorded whole, and a window laid over a measured decay is such a record: it
holds the background before the direct sound and ends over it. Each band holds
the energy of its samples, and three kinds of band are still read as if no
silence followed. One rises to the level it ends at, where the record cut before
it rises ends in the background held before the direct sound: with half a second
of zeros after the first record above, its 125 Hz octave reads $C_{80}$ 10.15 dB
as without them. Another met a background inside the record, 10 dB or more under
the level it ends at, and is read up to there. The third ends in the background
it held before the direct sound, whatever another band ends the record in: its
line met a level within 10 dB of that background and the band is shown to keep
it, within 3 dB. With a noise 28 dB under a decay of 0.5 s, before the direct
sound and after it, and a sound under 250 Hz over the last 0.8 s, the 1 kHz
octave reads $C_{80}$ 15.90 dB as with no zeros, for the 16.02 dB of the decay;
with the noise left in it read 12.81 dB. No EDT is read within 10 dB of what the
band holds over its last tenth: the 4 kHz octave of a decay of 2 s cut 0.3 s
after its direct sound, with zeros after it, read 1.51 s flagged valid, and
reads none.

Three things such a record cannot tell are said, each once a call, of the lowest
band it applies to:

- **A band that rises and has no such cut keeps the sound it ends in.** With a
  decay of 0.4 s and a low-frequency sound that comes in 0.2 s after the direct
  sound, before the decay has met its background, the 125 Hz octave reads
  $C_{80}$ −0.34 dB with zeros after the record. Without them it is cut before
  that sound and reads 19.98 dB, for the 19.99 dB of the decay.
- **A band whose decay line met the level it ends at keeps that level.** In a
  window that level is the decay, and in another record it can be a background
  louder than the one before the direct sound: with a decay of 0.6 s over a
  noise 35 dB under it that grows 14 dB louder at the direct sound, the octaves
  read $C_{80}$ 0.22 dB to 0.51 dB low. Windows laid on purpose carry this
  warning too, 30 of 229 laid over 59 measured responses, from 50 ms to 500 ms
  long, and it moves none of their values.
- **A band read up to a background it met leaves out what it holds after it.** It
  can be a later sound, and it can be an echo of the room that the window closed
  into. A room with $T$ = 0.2 s and an echo 12 dB down, 0.15 s after the direct
  sound, reads $C_{80}$ 12.2 dB in the 1 kHz octave; a window that closes 40 ms
  into the echo reads 28.4 dB. The warning gives the time and the level, where
  what is left out would move $C_{80}$ by more than 1 dB or $T_\mathrm{S}$ by
  more than 10 ms. Close such a window after the echo has decayed. A window can
  also lose the echo to the first rule above, whose warning is the one of a band
  that rises.

The broadband response is not asked whether it rises. With no decay line it has
the warning of the record that no silence follows. A filtered band with no decay
line that does not rise is read from its samples, and nothing is said of it when
zeros follow: a decay of 2 s cut 0.3 s in, with its direct sound 5 dB under it,
reads $C_{80}$ up to 1.7 dB off in the 125 Hz octave.

`decay_curve` and `decay_time` say it as well, and so do the levels, the lateral
fraction, the stage supports and the interaural correlation, of the bands their
windows hold it in.

**When the response is a set of separate arrivals.** A response computed from
image sources, or a direct sound and a few reflections, holds digital silence
between its arrivals and after the last one: most of its last tenth is exact
zeros. There is no background noise in it to estimate and no decay for the
line to follow, and what a band filter shows in that last tenth is its own
ringing around the last arrivals. A line through that ringing would continue
past the record a decay that is not there, or meet the ringing of the direct
sound and cut the later arrivals off. Each band of such a response is
integrated whole instead, nothing taken out and nothing added, and C50, C80,
D50 and $T_\mathrm{S}$ are those of the record, in every band and with
either `decay_filtering`, whether the record ends on its last arrival or
zeros follow it. No decay time, EDT included, is read within 10 dB of the
energy of the last arrival or of the decay the record lacks, so a pair gives
no T20 or T30, and no EDT while its reflection lies within 20 dB of the
whole energy, while the long train of an image-source response keeps its
T30. A band that shows a line of its own in a record with a background is the
exception: it is read up to where that line meets the level the band ends at,
less that level, and the warning names the lowest. When
the last arrival comes before 50 ms or 80 ms and the record runs on past
that limit in zeros, the late part there is none: $D_{50}$ is 1, and
$C_{50}$ or $C_{80}$, the ratio of the early part to nothing, is NaN; zeros
after a later arrival leave it in the late part. A record that ends on its last arrival before 50 ms or
80 ms says nothing of what follows, and $D_{50}$ and $C_{50}$, or $C_{80}$,
are NaN. A measured response stored on integers, whose background noise lies
under half a step, rounds most of its last tenth to zero too; the one-step
scatter left there is read as the noise it is, subtracted and truncated at.

```python
# `np`, `fs` and `room` are the imports of the first block.
arrivals = np.zeros(int(0.25 * fs))
arrivals[100] = 1.0                       # the direct sound
arrivals[100 + int(0.2 * fs)] = 0.5       # one reflection 200 ms later, then 48 ms of zeros

sparse = room.room_parameters(arrivals, fs, limits=(500.0, 2000.0))
print((1000 * sparse.ts).round(1))        # [40. 40. 40.] ms: 0.25 x 0.2 s / 1.25
print(sparse.d50.round(3))                # [0.8 0.8 0.8]
print(sparse.t20)                         # [nan nan nan]: two impulses are no decay
```

**When the response holds no decay.** A decay curve is the decay of the
level "after the sound source has stopped" (ISO 3382-1:2009, 3.1), and the
record runs on into "the final background level following the decay"
(4.2.2.3). A record of bursts, of a steady sound, of a decay with a second
sound after it, or of a decay gated before it reaches its background holds
no such decay, or not only one, and a line fitted to it is no decay time:
in 4.1.0 a 1 kHz tone of 1 s stopped into its background read EDT 6.34 s,
T20 1.56 s and T30 1.47 s broadband, flagged valid, which is the curve of
any steady sound that stops, 6.34, 1.56 and 1.47 times its length. The
broadband response is read once for the whole record, from the direct sound
on, smoothed over the 10 ms of a broadband line and against the noise of
its last tenth, and a `RoomAcousticsWarning` names what it finds:

- **A steady sound that stops.** Its curve from the direct sound to 10 dB
  down is better described by the curve of a constant power that stops,
  $10\lg((\tau - t)/(\tau - t_0))$, than by a line. No decay time is read
  in any band. T20 and T30 go with the EDT: they start 5 dB down, inside the
  fall of that sound, and read with only the EDT withheld, noise of 3 s
  heard in a room of $T$ = 2 s gave T20 85 % long, flagged valid. A direct
  sound held flat for 12 ms reads as one too. A curve that falls those
  10 dB within the window does not: it is one arrival with what leads it,
  as where a record starts a few milliseconds before its direct sound, and
  a response of $T$ = 0.5 s led by 3 ms of sound 20 dB under its direct
  sound reads its T20 and T30. So does a start found at the
  first sample because the broadband response stands less than 35 dB over
  its noise, as a decay in a narrow band heard in broadband noise does;
  with `onset_time_s` it reads its decay. A gap is no sound that holds its
  level: where the record falls silent inside those 10 dB, a 10 ms window
  that stands 10 dB or more under their mean power, the curve keeps its
  level because nothing sounds, and the question is asked again of the
  sound that follows the silence, from its own start. The direct sound of
  a hall, the gap before its first reflections and a reverberation that
  holds ten or a hundred times the energy of the direct sound read as one
  decay; a click, 0.2 s of background and a tone of 1 s that stops read as
  the steady sound the tone is. A start found on an artefact 200 ms before
  the direct sound of a response of $T$ = 1.2 s is read as the direct sound
  of a hall with that gap, which the record cannot tell it from: T20 and
  T30, which start 5 dB down, are those of the true start, and the EDT and
  the clarity are those of the gap; pass `onset_time_s` then. Further
  before the direct sound than the reverberation time of the response, the
  artefact is an earlier sound, and the record sounds again (below). A train of
  separate arrivals that
  goes on to decay is no steady sound: the reflections of a response
  computed from image sources hold their level for a while, as a steady
  sound does, but leave the record at its background between them, where a
  steady sound fills every sample. Twelve orders of image sources over a
  background 80 dB down read EDT 0.552 s, T20 0.286 s and T30 0.275 s
  broadband, as without the background. A train that holds its level and
  stops within the 10 ms window, a buzz, stays a steady sound, however
  uneven its clicks: clicks of heights 0.5 to 1.5 every 1 ms to 7 ms, held
  for 0.3 s, read no decay time.
  Bursts set apart by digital silence are each read the same way. The curve
  is not asked where the record ends in a background that holds more than
  1 % of it, as a decay in a narrow band of white noise does: there the
  curve is the background's.
- **Separate arrivals.** The response stands 25 dB or more over its
  background, room for a 5.3.3 line, no part of it falls for longer than
  the 10 ms window it is smoothed over, and it is not one decay. No decay
  time is read, and no tail is added. Where nothing falls at all, each
  arrival is one sample and offers no line; two sounds or more with the
  background between them hold no decay from one to the next, whatever
  each of them is. One sound alone that falls within the window is asked
  whether it keeps its rate. The window averages the samples ahead of it,
  and the mean of an exponential over a window is the same exponential: a
  decay falls under it at its own rate however short, and the line fitted
  to its fall has the rate of its first 5 dB, within a factor of two. It is
  read: $T$ = 10 ms over a background 60 dB down gives EDT 0.0103 s, T20
  0.0102 s and T30 0.0101 s broadband, and a damped mode with $B\,T$ = 4.2
  in the 1 kHz octave, $T$ = 5.9 ms, reads T20 6.0 ms there. A sound that
  keeps its level and stops falls its first 5 dB late and the rest at
  once, and an arrival with what rings after it falls them in a sample and
  the rest many times slower: neither keeps a rate, and neither is read.
  One record of noise falling 60 dB in 5 ms can fall its first 5 dB more
  than twice as fast as the rest by chance: of 400 such records 6 to 8
  read as arrivals, of $T$ = 12 ms one, and from 20 ms none. Two arrivals
  of like height inside one window that ring as one sound are not told
  from a decay of that length. A train is separate arrivals too where the
  part of it that holds the most energy stands 25 dB or more over the
  background and shows no fall a 5.3.3 line can be fitted to: a decay that
  stands that far over its noise has room for the 5 dB start, the 10 dB of
  fall and the 10 dB of clearance of a line, and always offers one. Clicks
  of heights 0.5 to 1.5 every 7 ms or 10 ms, held for 50 ms or 100 ms, keep
  their level after their tallest click and stop, and fall 5 dB at their
  first low click long before they stop: they read no decay time, where
  4.1.0 read broadband EDT 0.29 s to 0.79 s, flagged valid. A record is
  not separate arrivals where a part of it too low to show a fall, under
  15 dB over the background, holds more than the one window an arrival
  fills: the reverberation of a hall heard 10 dB to 15 dB over its
  background, after a direct sound that holds ten times its energy, lasts
  hundreds of windows, and the record reads its early decay time as it
  did. Under 10 dB over the background the reverberation is no part of
  the broadband response, and such a record still reads as separate
  arrivals, with no decay time.
- **A sound after the decay.** A sound, of more than one sample, that starts
  after the decay's 5.3.3 line has met the background, or after digital
  silence that the record resumes from 10 dB higher. The record cannot tell
  whether it belongs to the response, so no decay time is read within 10 dB
  of the energy it holds. In a band that energy is all the band holds from
  where the record sounds again, with a sound of that band alone under the
  background of the broadband response, unless the band meets its own
  background before that point: it then has the point $t_1$ where 5.3.3 has
  its decay meet the background, and is integrated up to $t_1$ as 5.3.3
  reads a decay, and what it holds after $t_1$ enters neither its integral
  nor its clarity; its decay times still keep 10 dB clear of the energy it
  holds of the record's later sounds, on both curves. A band that still
  follows its own decay line when the record sounds again keeps clear of
  what it holds from there less what that decay, continued, holds, and every
  band keeps clear of the tail C it has read as one decay of the whole
  record, so that a plateau held until the later sound is not read as its
  decay. A decay of
  $T$ = 1 s that sounds again 3 s on, with half a second of the 1 kHz octave
  at its end, read T30 12.4 s to 12.8 s in the octaves from 500 Hz to 4 kHz
  in 4.1.0, flagged valid, and reads none now; its 1 kHz octave meets its
  background before the record sounds again and reads T20 1.015 s, flagged
  valid, and no T30: the share of the burst at 3 s in that octave holds its
  curve 35.6 dB under its start. Its clarity is read up to $t_1$ too,
  which leaves out of it a sound that comes later, and an echo of the
  response that comes back after the band has met its background as well:
  the one-third octaves from 315 Hz to 500 Hz of a corridor of image
  sources 50 dB over its background read C50 4 dB to 24 dB over what the
  corridor reads without the background, and 12 of their 16 values of C50,
  C80, D50 and $T_\mathrm{S}$ lie beyond one just noticeable difference of it. A click of one sample is one arrival
  and moves nothing. The echoes of a long room are read the same way where the
  record meets its background between them: the image-source response of
  a corridor of 20 m by 2.5 m by 3 m, whose end walls send the sound back
  every 117 ms, reads no T20 and no T30 over a background 50 dB, 70 dB or 90 dB
  down. Nine image-source records whose echo, or whose next cluster of images,
  comes back after the background, that corridor with 7 and 11 orders over
  those three backgrounds and with 20 over the last two, and a hall of 30 m by
  20 m by 12 m with 2 orders over one 50 dB down, read 84 early decay times
  and no T20 or T30 in octaves, one-third octaves and broadband, where read as
  one decay they gave 424 EDT, 317 T20 and 281 T30, flagged valid; without
  their background they give 473, 74 and none. The
  decay is the sound that holds the most energy, and that sound is itself
  a later sound when it starts after an earlier sound, falling for longer
  than the window, has decayed along its own line into the background: the
  record cannot tell which of the two is the response, whichever is
  louder. A response that stands 50 dB or more over its background,
  followed 0.3 s to 1.2 s later, once it has met that background, by a
  burst as loud as it or up to 15 dB louder, reads no decay time, where
  4.1.0 read broadband EDT 10 s to 400 s, flagged valid; followed by a
  burst 20 dB under it, a response of $T$ = 0.3 s still reads its EDT,
  0.32 s broadband. A burst 20 dB or more louder can be taken for the
  direct sound, the first sample within 20 dB of the maximum, and the
  response before it for the background: the burst's own decay is read
  then. The decay is a later sound too when it starts later than its own
  reverberation time after an earlier arrival or sound, whatever that is.
  The first reflection of a room reaches the receiver within twice its
  distance to the nearest surface, which is 1.5 mean free times at the
  most in a convex room, where the inscribed sphere has a radius of
  $3V/S$ or less and the mean free path is $4V/S$; and Sabine's formula,
  $T = 24\ln 10\,V/(cA)$, makes the reverberation time 13.8 mean free
  times over the mean absorption coefficient. The gap after the direct
  sound of a room is therefore a ninth of its reverberation time or less,
  and a decay that starts a whole reverberation time after an arrival is
  no reverberation of it, in a room of any size. The time is that of the
  decay's own 5.3.3 line, 60 dB over its slope, and the gap is read from
  the maximum of the earlier stretch to that of the decay, where its line
  starts: the stretch a decay lies in may start long before the decay
  does, with what an earlier arrival still rings. A click of one sample or
  of 1 ms, followed 0.3 s or 1.2 s later by a burst that falls 60 dB in
  42 ms, as loud as the click or 15 dB louder, reads no decay time,
  through a measuring chain or not, where 4.1.0 read broadband EDT 28 s to
  660 s, flagged valid, with T20 0.042 s or 0.043 s in 15 of those 16
  records. It reads none either through the high-pass filter of an
  interface, of the second order at 5 Hz or the eighth at 20 Hz, where
  over a background 90 dB under the click the burst starts 0.3 s later
  inside what the click still rings, in one stretch of the response with
  it: the click is set aside as a direct sound and asked the same, where
  4.1.0 read EDT 28 s to 42 s and T20 0.042 s to 0.044 s. Nor need a
  response have met the background: one of $T$ = 0.6 s and, 0.1 s after
  it has fallen 60 dB, that burst as loud or 10 dB louder, over a
  background 90 dB down, are one stretch of the response too, and what
  the stretch holds before it rises 10 dB or more over a level it has
  fallen to, ahead of its maximum, is an earlier stretch of the burst:
  the record sounds again, where 4.1.0 read EDT 135 s and 146 s and T20
  0.042 s. Neither does a
  response too weak over its background to offer a line of its own, 8
  orders of image sources 35 dB over it, followed 0.3 s to 1.2 s later by
  that burst 15 dB louder, where 4.1.0 read EDT 23 s to 278 s and T20
  5.2 s to 10.9 s; nor a click 10 dB under the direct sound of a hall of
  $T$ = 1 s, 1.5 s before it, where 4.1.0 read EDT 37 s and T20 1.00 s.
  Within its reverberation time
  the decay is taken for the reverberation of the arrival, as that of a
  hall is: a click and, 0.9 s later, a decay of $T$ = 1 s read T20 1.00 s,
  and an EDT of 15.5 s through the gap. The direct sound of a hall is no
  such earlier sound, nor a decay
  that its reverberation sounds again after. An impulse response starts
  with one arrival, and the chain that measured it leaves it ringing at
  the edges of the band it passes: the 40 Hz edge of a band-pass of the
  fourth order rings 60 dB down in 72 ms,
  $3\ln 10 / (2\pi f \sin(\pi/2n))$, and the high-pass filter of an
  interface, of the eighth order at 20 Hz, the fourth at 10 Hz or the
  second at 5 Hz, in 0.28 s to 0.31 s. Over a background 70 dB or more
  under the response that ring outlasts the 10 ms window, and it meets
  the background before the first reflections arrive, 80 ms later where
  they travel 27 m further, or lasts up to them. Two things tell it from
  a decay, and both must hold: its 5.3.3 line passes 10 dB or more under
  its maximum, where a decay falls along its line from its maximum; and
  in the octave at 1 kHz it is an arrival alone, which stops within the
  window and leaves the background of that octave after it. A chain that
  measures a room passes the six octaves of 5.1, from 125 Hz to 4 kHz,
  and rings at the edges of its band, far from the one at 1 kHz; that
  octave is read with its filter run backwards (4.2.2.3), which rings
  before an arrival and not after it. Where a source or a microphone
  rings at 1 kHz for longer than the window, as a resonance of quality
  $Q$ = 12 does for 26 ms, the direct sound is no arrival in that octave,
  and the ones at 500 Hz, 2 kHz and 4 kHz are asked: it is a direct sound
  where it falls at 1 kHz no slower than a resonance of $Q$ = 24 rings, 60 dB
  in 53 ms, and within the window in all three. Only the fall to 10 dB over
  the background is asked of those, for what the resonance leaves in them can
  ring on under that. The reverberation of a room falls in every band, and one that lives under 250 Hz shows at 500 Hz. The rate of
  the ring says nothing: that of an interface falls as slowly as a small room
  decays, and the bound of ISO 3382-1:2009, 7.3, $T > 2\,T_\mathrm{det}$, is
  on the detector of the band that is analysed, not on what rings outside it.
  Where the ring lasts up to the
  first reflections, the direct sound, its ring and the reverberation are
  one stretch of the response: the stretch is divided where it rises
  10 dB or more over a level it has fallen to, and the line is that of
  the reverberation alone. A response of $T$ = 1 s through that
  band-pass, with 80 ms of silence after its direct sound, over a
  background 80 dB down, reads T20 1.02 s broadband, as in 4.1.0, and one
  of $T$ = 0.5 s through the eighth order at 20 Hz, 150 ms after its
  direct sound and over a background 90 dB down, T20 0.491 s and T30
  0.497 s. A response close to its source is no such direct sound,
  however strong: its direct sound holds 4 to 100 times what its
  reverberation does and stands 10 dB or more over its line, but the
  reverberation falls in the octave at 1 kHz, and $T$ = 0.4 s with its
  direct sound 6 dB over its reverberation, followed 0.3 s after it has
  met its background by a decay of $T$ = 1 s as loud, sounds again,
  through the same band-pass too. So do a response that has met its
  background and the sound that follows it in the same room, and a
  response followed by a burst. Arrivals that only follow one another
  through a chain, each with what it rings, are no direct sound and its
  decay but separate arrivals: three clicks 60 ms apart through that
  band-pass, over a background 80 dB down, read no decay time. Where the
  record does not hold the octave at 1 kHz, sampled under 2825 Hz or
  measured through a chain that does not pass it, or that octave stands
  less than 25 dB over its own noise, no part of the response is taken
  for a direct sound. Nor is one heard through a resonance there where the
  record does not hold the octave at 4 kHz, sampled under 11.25 kHz. Where the
  sound that holds the most energy is such a direct sound, as it is 3 m from
  the
  source in a large hall, the decay is the sound after it that holds the
  most energy among those that start within their own reverberation time
  of it, and where none does the direct sound is a sound of its own; and a direct
  sound with a few reflections long after it that offers no line at all,
  as in a room of 80 m by 50 m by 25 m, is read the same way where it
  falls for longer than the window after its top, which a train of clicks
  held and stopped does not.
- **A decay that stops above its background.** Its sound stops while its
  line still stands 10 dB or more over the background: a gate or an
  interruption. Nothing sounds between the stop and where the line meets
  the background: a gate leaves the background alone there, where the
  reflections of a response that goes on, too few in one window to stand
  10 dB over it, still add their energy. The record is read as one that
  ends there: the integral of
  each band runs to the stop, less the noise in a band that ends in its
  background as the record does, and the tail of 5.3.3
  continues the band's own line from the stop. Background after the stop
  then changes nothing. No decay time is read within 10 dB of the decay
  the record lacks after the stop, so T20 needs 35 dB above it and T30
  45 dB to 50 dB; a decay of $T$ = 1 s gated 20 dB down into a floor 70 dB
  down read T20 24 % and T30 31 % short in 4.1.0, and reads neither now.
  The warning comes only where that holds a decay time back or a band
  rests on an extrapolated tail. A band that shows no decay line before
  the stop is integrated to the stop with nothing added, and can read
  decay times far too short, flagged invalid. A band whose own decay lies
  10 dB or more under the level it holds, where that level falls, has met its
  background, whatever stops in the broadband response: it is read to that
  fall as a record of one decay, and lacks nothing. A noise held after the
  decay is such a level. Entering 50 dB down 0.48 s into a decay of
  $T$ = 0.6 s, 1.0 s before it stops, it made the octaves from 125 Hz to 8 kHz
  read a T30 10 % to 44 % long in 4.2.0, flagged valid with no warning. Each reads
  now within 2 % of the same record without it, and is flagged valid from 500 Hz up:
  the two octaves below have too little range over that noise. One too loud for the
  decay to pass under it leaves the band no decay time within 10 dB of all it holds
  from where it falls lowest before that noise, and the warning names the band.
  Twelve orders of image
  sources gated 120 ms after the direct sound, over a background 70 dB or
  90 dB down, read no T20 and no T30, where read as one decay they gave
  T20 0.193 s and T30 0.174 s broadband for the 0.286 s and 0.275 s of the
  response never gated. A response of 3 orders ends on its last reflection
  far over its background, and stops there too: over a background 60 dB
  to 100 dB down it reads its early decay time and no T20 or T30
  broadband, as it does without the background, where 4.1.0 read T20
  0.110 s to 0.112 s and T30 0.108 s to 0.111 s over it, flagged valid.
- **A record that ends under the background its decay met.** A record
  faded out or gated at its end holds in its last tenth what the edit
  leaves, 10 dB or more under the level it held before, and that tenth is
  not the final background level following the decay that 4.2.2.3 asks the
  record to end in. The broadband response is searched for that fall, in
  half tenths from the end. Where the decay of the record cut before it
  meets its background before the level the record held starts, the record
  is read to where that level falls, followed in 10 ms windows, on the
  offset of the record read to there: a decay that ends on its own slope,
  or a second, slower slope under a fade, is read whole. Every band ends
  where the record is read to, and earlier where its own level falls the
  same way, and the warning of every measure that reads the bands says how
  long after the direct sound that is. A
  decay of $T$ = 1 s over a background 55 dB down, gated 40 dB at 6.5 s,
  faded over its last 15 % or 40 %, or gated and followed by digital
  silence, reads in every octave as the same record never edited, its
  125 Hz T30 1.051 s to 1.053 s against 1.052 s, where 4.1.0 read the gated
  one 3.91 s at 125 Hz and 14 % to 40 % long in the other octaves, flagged
  valid. The response of Terry's Factory Warehouse committed with this
  library holds its background for 11 s and then falls 40 dB under it: read
  before that fall, it reads what its own first 11.8 s read, the W channel
  of the B-format response of the space, within 0.5 % from 250 Hz to 2 kHz,
  where 4.1.0 read its T30 5 % to 11 % over it and a 125 Hz T20 of 101 s,
  flagged valid. A band still decaying where the record is read to end
  reads what its decay holds up to there: problem C-12 of the benchmark of
  the Architectural Institute of Japan, measured on an offset of -130 and
  gated with it 9.6 s on, is read to 9.533 s, and reads its T30 within one
  just noticeable difference of the median of its implementers in every
  octave, the 125 Hz one truncated 51.0 dB under its start.

C50, C80, D50 and $T_\mathrm{S}$ are the record's own integrals in each
case, Equations (A.10), (A.11) and (A.13), which need no decay, with the
noise taken off where the record and the band both end in their background
(a band that ends in a sound of its own keeps every sample). Two bands of a
record that sounds again leave the later sound out: one that meets its
background before that sound, which is read up to its $t_1$ as 5.3.3 reads a
decay, and one shown to hold that sound, which is read as the record cut
before it (below). A steady sound of a second reads $C_{80}$ = −10.6 dB. Each
band also asks whether its own T20
or T30 range is better described by a steady sound that stops than by a
line, and reads no decay time there; and the tail C is added only where a
band still follows its line where the record ends, not where its last
window lies 10 dB or more under it, which has stopped decaying along it.
There the tail it would have added is the decay the record lacks, and no
decay time is read within 10 dB of it: a decay of $T$ = 1 s over a floor
90 dB down, its last 30 % faded out, reads T20 and T30 within 1 % of 1 s
broadband. A band can meet its background and sound again where the
broadband response does not: its 5.3.3 line ends where it meets its
background, once the decay of the record has met its own noise, before it
rises 10 dB over that background again, however briefly. A click is no part
of the decay, nor are the distortion products of a swept sine, which
ISO 18233:2006, B.5 places in the noise of the response, "where they can be
safely discarded by windowing". Only a rise no longer than the window of the
band that starts less than half that window before the end of the record is
read through, where a filter run backwards starts on the last sample. A
decay of $T$ = 1 s followed by two clicks reads in every octave the T20 it
reads without them, 1.093 s at 250 Hz, where 4.1.0 read 1.191 s. The stage of
a concert hall measured with a sweep, read whole with the images of its
distortion in the last second, reads, time-reversed, every T20 and T30 of
its six capsules in the one-third octaves from 100 Hz to 5 kHz within 0.5 %
of what its first 4 s read, where 4.1.0 read no T30 in six of those bands of
each. Where the images make the record
sound again, every decay time keeps 10 dB clear of what its band holds of
them, and some lose their range: the 1.6 kHz one-third octave of another of
those stages holds them 43.5 dB under its start and reads no T30, where the
record cut before them reads 0.94 s and its authors 0.95 s. Cut a swept-sine
response before the images of its distortion to read such a band: the warning
gives the instant, counted from the direct sound, and what holds for those
images holds for any later sound that is not part of the response, such as a
second shot.

A band shown to hold the later sound needs no such cut to leave it out. It holds
it where it ends in it, at a level over twice the one that the record cut where
it first sounds again ends at, and over twice all that this record holds after
its decay (over its last fifth, where its decay meets no background there), or
where it shows no decay over the whole record and holds from that instant on
over twice the background its decay meets before it, each shown with 99 %
confidence. Every measure then reads the band as that cut
record reads it: C80 and D50, $T_\mathrm{S}$, the decay curve,
[`sound_strength`](sound-strength.md) and
`late_lateral_sound_level`; the closed windows of `stage_support` and of the
lateral fraction take from it the noise they leave out, a support is not read where
that sound moves its window by more than 1 dB, and an open window of
`interaural_cross_correlation` closes where that record meets its background.
Digital silence put after the record does not change the answer, unless the cut
record holds no background either, as a computed response does not: such a
record, followed by zeros, keeps every sample. The 125 Hz octave of a decay of
$T$ = 1 s that sounds again 2 s on, and ends in a noise of that octave 12 dB
under its start, reads $C_{80}$ 6.68 dB and $T_\mathrm{S}$ 52 ms, where 4.1.0
read −26.1 dB and 47.2 s. Its decay times keep 10 dB clear of what it holds
after the cut, since the record cannot tell whether that sound belongs to the
response, and a `RoomAcousticsWarning` names the lowest such band and that
level. The cut record can show no decay to fit in the band, or less than 30 dB
of it: C80, D50 and $T_\mathrm{S}$ then hold its noise or rest on an
extrapolated tail, and the warning says so. A band not shown to hold the later
sound is read whole, and the cut record can read it differently.

A cut is no remedy in general, and the warning promises none. A
band still decaying at the cut is read only down to there. A band already on its
background there can lose its flag too: a record that sounds again has no decay
range and its bands are judged on their dynamic range, and the cut record has one,
which can fall short of what a short decay in a narrow band asks. And a fainter
sound before the cut can come out from under the later one. Of 74 measured records
that sound again, each cut 50 ms before the instant its warning gives, 32 gain
valid decay times in the octaves from 63 Hz to 8 kHz, 75 in all, 50 of them in
thirteen records of stages measured with a sweep; 12 lose 55, 49 of them in
seven records of two halls whose octaves still decay when the later sound comes
in; and six of the 74 sound again after the cut. In one-third octaves the same
cuts give 136 valid decay times and take 258. A band that sounds again on
its own (below) is no case for a cut: over the 38 records with such a band in
octaves, one-third octaves or broadband, one before it gives 11 valid decay
times in the octaves from 63 Hz to 8 kHz and takes 194. In the
measured records the tests hold, 22 T20 and 33 T30 of 19 records, 44 of them
on twelve such stages, lose their range to a later sound; cut before it, the
records read 53 of them. Two T20 and five T30 more, of two records of one such
stage, are lost in bands read as the cut record, which reads all seven. A record too short before its later sound for the
range it lost still reads none.
A record of a chapel whose treble sounds again after its
decay has met its background read T30 15.06 s at 4 kHz and 19.90 s at
5 kHz in 4.1.0, flagged valid, where its authors read 1.99 s and 1.59 s; it now
reads every EDT, T20 and T30 from 100 Hz to 5 kHz within 1.1 just
noticeable differences of theirs. The background is the noise before the
direct sound, whether the analysis finds where that starts or
`onset_time_s` gives it: from a start its authors gave, a gallery position
of the same chapel, which read no valid T30 at 500 Hz to 800 Hz, where
they read 4.48 s, 4.45 s and 4.41 s, now reads 4.61 s, 4.67 s and 4.58 s,
all valid. A band that sounds again before it meets its
background has no such point: it falls, rises 10 dB or more over the lowest
level it has fallen to and over the line it followed, for longer than the
window, and goes on, and 5.3.3 says nothing of where its decay would have
met the noise. No decay time is read within 10 dB of all it holds from
where it falls lowest, on either curve, and a `RoomAcousticsWarning` names
the band, that time and the level there. Three bands of the gallery of the
same chapel do so 3.3 s to 3.5 s after the direct sound, rising 12.7 dB to
15.4 dB: their T30 read 6.99 s, 8.60 s and 8.14 s in 4.1.0, flagged valid, where its
authors read 4.48 s, 4.47 s and 4.36 s, and they read none now, nor T20.
The rule asks for a band that still follows its line where it falls lowest,
within 10 dB of it and less than 10 dB under its background, and that
falls lowest later than a ninth of its reverberation time: a dropout falls further under the line and comes back
to it, the echoes of a corridor and two clicks after the gap of a response
never stand 10 dB over it for longer than the window, and none of them
sounds again. The record cannot tell such a sound from a slower second
decay that takes over from the first a few decibels over a dip of the
band, and the rule withholds both: the 2 kHz octave of a room of OpenAIR's
P/L/001, which falls 53 dB and then holds a slower decay, read T30 1.27 s,
curvature 173 %, where the page prints 1.23 s for the space, and reads
none now. And where the last tenth of a band stands 10 dB or more over the
background its decay meets, as where the images of the harmonic distortion
of a swept sine fall at the end of the record, its noise is that
background: the line and the mean of the tenth after it are read in turn
until the noise stops falling, as Lundeby et al. (1995) do, for the point
where ISO 18233:2006, 6.3.5.2 asks the integral to end. A decay of
$T$ = 0.8 s whose last 15 % holds noise 15 dB or 25 dB over its background
read no T30 in any octave and now reads 0.79 s to 0.87 s from 125 Hz to
4 kHz and 0.80 s broadband.
Sound decays read as they did: a dropout of exact zeros that the record
resumes from within 10 dB, gaps between early reflections, clicks of one
sample, a decay shorter than the window and the reflections of an
image-source response that come closer than the window, 2 and 4 to 20
orders of a room of 7 m by 5 m by 3 m heard over a background or without
one, leave every decay time in place. So does the initial time delay gap
of a hall: of 960 responses of $T$ = 0.5 s to 3 s with 10 ms to 200 ms
between the direct sound and a tail that holds a tenth to a hundred times
its energy, through a 40 Hz to 16 kHz band-pass or not, over a background
50 dB to 90 dB down, each reads every decay time as without this reading
of its broadband response, in octaves, one-third octaves and broadband.
Each of 270 more, of $T$ = 0.5 s to 2 s through the three filters of an
interface, 20 ms to 300 ms after the direct sound and over a background
70 dB or 90 dB down, is read as one decay.

```python
import warnings
# `np`, `fs` and `room` are the imports of the first block.
t = np.arange(int(0.030 * fs)) / fs
burst = np.sin(2 * np.pi * 1000.0 * t)          # 30 ms of a 1 kHz tone
record = np.zeros(2 * fs)
for start, height in ((0.05, 1.0), (0.25, 0.5), (0.55, 0.25)):
    record[int(start * fs) : int(start * fs) + burst.size] += height * burst

with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    bursts = room.room_parameters(record, fs, limits=(500.0, 2000.0))
print(bursts.edt, bursts.t30)             # [nan nan nan] [nan nan nan]
print(bursts.d50.round(3))                # [0.762 0.762 0.762]: 1 / (1 + 0.25 + 0.0625)
print(bursts.c80.round(2))                # [5.05 5.05 5.05] dB
print(str(caught[0].message)[:27])        # The response holds no decay
```

A computed response goes on falling where a recording stops. What lies 140 dB or
more under its peak is taken for what the arithmetic left: the 24 bits of a converter
span 138.5 dB from one step to full scale, and a filtered band of a 24-bit file can end
a few decibels lower. Such a response is asked again what it holds over a
background 130 dB under its peak. Three impulses deconvolved from a sweep with no noise
at all are then read as separate arrivals, and four up to 0.41 s apart as a record that
sounds again, with no decay time. What the deconvolution leaves after the last of them,
150 dB and more under their peak and some 96 dB over where the record ends, falls like a
decay: 4.2.0 read from it a broadband T20 of 0.96 s in the three and of 3.85 s in the
four, flagged valid. C80, D50 and Ts are those of the impulses, as they were, and a
decay computed without noise reads as it did, however far it falls.

Some records are still read wrong. A single
arrival seen through a band filter reads as a decay: a direct sound held flat for up to 11 ms before a decay of
$T$ = 1 s reads T20 and T30 as short as 0.02 s and 0.05 s in the 125 Hz
and 250 Hz octaves, flagged valid where their line leaves 300 ‰ or less, and in
such a record the EDT of the 125 Hz octave can be of 32 s or 339 s, not flagged
valid. An
arrival, or a response that stands
too little over its background to fall through the part a 5.3.3 line is
fitted to, is not told from the early part of a louder sound that starts
within its own reverberation time of it, as the direct sound and the
first reflections of a hall are the early part of its reverberation: 8
orders of image sources followed 0.3 s or 0.8 s later by a decay of
$T$ = 1 s 15 dB louder, over a background 50 dB under that decay and 35 dB
under the response's peak, read broadband EDT 3.5 s and 12.9 s and T20 1.00 s,
of which only T20 is flagged valid (the lines of EDT leave 368 ‰ and 655 ‰).
That T20 is right, and it is that of the later decay. An EDT with no flag and
over three times a T20 that has one is a reason to look at the record: it can
hold two sounds, or one with a gap after its direct sound, as a hall of 1 s with
200 ms there reads EDT 3.3 s beside T20 1.00 s. An EDT without its flag says
nothing of the kind by itself
([above](#how-much-decay-range-the-noise-floor-allows)): of the 18 768 octaves
of 2346 measured responses, 1108 have one beside a T20 flagged valid, and it is
over three times the T20 in 13. Of 216 records of a click followed within that
time by a decay of $T$ = 0.3 s or 1 s, 210 read as one response, with a
broadband EDT of 3.5 s to 8.8 s. Where the arrival holds more energy than
the response that follows it, the first 5 dB of the decay curve end in the
gap, and T20 is that of the gap too: a click of 1 ms and, 0.3 s or 0.6 s
later, the response of a hall of $T$ = 1 s whose direct sound is as loud
read broadband T20 2.1 s to 5.0 s in 6 of 8 records, with an EDT of 0.03 s
or of 180 s to 740 s, as in 4.1.0. T20, T30 and the long EDT are given and not
flagged valid: 0.3 s apart EDT is 182 s, T20 2.0 s and T30 1.47 s, and 0.6 s apart
727 s, 4.4 s and 2.54 s ([above](#times-that-no-decay-has)). The EDT of 0.03 s is that
of the click through the chain of a measurement, and keeps its flag. Closer, 0.2 s
apart, T20 1.47 s and T30 1.20 s keep theirs. Cut the record at the arrival of the hall
to read it. A response
whose reverberation does not reach the octave at 1 kHz over the noise of
that octave is not told from a direct sound with what a chain rings at its
low edge, which is the same record: a direct sound, a reverberation of
$T$ = 0.4 s under 250 Hz that holds a tenth of its energy and, 0.3 s after
that has fallen 60 dB, a decay of $T$ = 1 s as loud, over a background
70 dB down, read broadband EDT 10.3 s, T20 1.00 s and T30 1.00 s, of which
EDT is not flagged valid (611 ‰). Of 216 such records, with $T$ = 0.2 s to 0.6 s under 250 Hz, the
direct sound as strong as that reverberation or 10 dB or 20 dB over it,
and the same response, a burst or a decay of $T$ = 1 s after it, 19 read
decay times flagged valid, 16 of them over a background 70 dB down and 18
with the decay of $T$ = 1 s, which starts within its own reverberation
time of the direct sound; their broadband EDT runs from 3.5 s to 15.7 s.
Over a background 90 dB down the octave holds
the skirt of that reverberation. Clicks
heard through a measuring chain are told from a decay only where the
octave at 1 kHz, or all of those at 500 Hz, 2 kHz and 4 kHz, return to their
background between them: 30 ms apart or closer, over a background 80 dB or
more under them, the ringing of the octave filter fills that time. Of 240
trains of uneven clicks every 7 ms
to 60 ms, held 50 ms to 300 ms, through four chains over backgrounds 60 dB
to 90 dB down, 32 read decay times flagged valid, none of those 60 ms
apart and one over the background 60 dB down; four clicks 15 ms apart
through the 40 Hz to 16 kHz band-pass, over a background 90 dB down,
read broadband EDT 0.78 s, flagged valid, and T20 1.29 s and T30 0.089 s,
which are not (952 ‰ and 710 ‰). A hall measured
through a chain that does not pass the octave at 1 kHz reads as a sound
after the decay where its direct sound has met the background before the
reverberation arrives: of 36 responses through a 20 Hz to 250 Hz
band-pass one, with 200 ms between its direct sound and a reverberation
ten times stronger, over a background 60 dB down, reads no decay time.
What a source or a microphone rings at 1 kHz is told from a decay by the
octaves at 500 Hz, 2 kHz and 4 kHz, and where it reaches one of them for
longer than the 10 ms window it is not: the direct sound of a hall heard
through it is a decay of its own, and its reverberation a sound after it. A
resonance of quality $Q$ at 1 kHz rings 60 dB down in
$3\ln 10\,Q/(1000\pi)$ s, 26 ms for $Q$ = 12. Of 24 responses of $T$ = 1 s
with 80 ms or 150 ms after the direct sound, heard through resonances of
$Q$ = 3, 6 and 12 with and without a 40 Hz to 16 kHz band-pass, over
backgrounds 80 dB and 90 dB down, each over 20 draws of its background, 62 of
480 read no decay time, all of $Q$ = 12 over the background 90 dB down, where
4.2.0 read none in 230; the others read T20 0.98 s to 1.00 s. Of 160 of
$Q$ = 24, 76 read none, 74 of them over the background 90 dB down. A narrower
one is not told from a louder background on: of ten such responses each,
$Q$ = 30 takes the decay times of none over backgrounds 70 dB and 80 dB down,
and $Q$ = 36 those of two and of all ten. Nor is a resonance told that lies near
the edge of the octave, as one of $Q$ = 12 at 800 Hz over a background 80 dB
down, one of $Q$ = 12 at 500 Hz beside one at 1 kHz, or two at 1 kHz and 2 kHz,
of $Q$ = 24 over a background 70 dB down or of $Q$ = 16 over one 80 dB down;
those of $Q$ = 12 are. A reverberation of a third of an octave around 1 kHz, in
turn, can be taken for a resonance where the background covers its skirts, and a
decay that follows it is then read as the reverberation of the whole, its T20
flagged valid: of 12 such records each, with that reverberation 0 dB to 20 dB
under the direct sound over backgrounds 60 dB to 90 dB down, two where it falls
60 dB in 0.05 s to 0.07 s. One of the two, the weakest over the loudest
background, reads so at every length tried up to 0.5 s, and did in 4.2.0, which
asked nothing of a resonance.

The harmonic distortion of a sweep leaves a copy of the response ahead of it,
whose tail runs on under the direct sound: where it fills the gap after the
direct sound without meeting the background, the direct sound, the gap and the
reverberation are one stretch of the response, read as a decay that stops. Of 32
responses of $T$ = 1 s and 2 s with 80 ms or 200 ms after the direct sound,
whose second harmonic lies 20 dB or 30 dB under the sweep, deconvolved by hand
over backgrounds 60 dB to 90 dB down, 16 read a T30 after a sweep of 8 s or 12 s
and only 12 of them after one of 4 s; the other four, with 200 ms over the two
lowest backgrounds, read T20 and no T30, with nothing said, and with another
draw of the hall two of the four read no T20 either. The longer sweep
puts the copy further ahead. The result of
[`impulse_response`](room-impulse-response.md) does not need it
where the recording starts with the sweep, for the function leaves out what
comes back before the first sample of the recording: of 32 such takes of 4 s,
four halls with their noise 50 dB under the sweep, all read that T30. A
recording that starts 0.1 s to 1 s before the sweep lets the copy or its tail
back in: the eight of $T$ = 1 s with 200 ms read no T30 after 4 s, with nothing
said, and all 32 read it after 8 s and after 12 s. What neither cures is a
harmonic made in the samples, as by a digital
overload: it folds back into the range of the sweep and has no copy of its own.
One 20 dB under the sweep, computed at the 48 kHz of the record and deconvolved
by `impulse_response`, gave a hall of 1 s a broadband T30 of 1.03 s after 4 s,
1.16 s after 8 s and 1.56 s after 12 s, all flagged valid, with a `curvature` of
2 %, 12 % and 50 %.
Two more classes of record, not single records, are read as a decay, or as
a decay that stops. A response of separate impulses repeated and stopped is one: 18 of 24 responses of 3, 4
and 6 orders of image sources, repeated every 3 ms or 5 ms for 0.1 s or
0.3 s over a background 60 dB or 80 dB down, read decay times flagged valid.
Their first 10 dB are a plateau at the background between the impulses, as
those of an image-source response that goes on to decay are, and nothing
measured tells the two apart without a threshold fitted to them; a sound
that fills its samples reads as the steady sound it is. Four orders repeated
every 3 ms for 0.3 s, over a background 60 dB down, read EDT 1.98 s, T20
0.370 s and T30 0.277 s broadband, none of them flagged valid since the curve falls
faster further down, and T20 0.379 s and T30 0.297 s in the octave at 1 kHz, flagged
valid because the two scatter by as much there. Short decays that follow one another
closer than a window are the other: four decays of noise of $T$ = 15 ms to
40 ms, 20 ms to 50 ms apart, read as one decay, or as a decay that stops,
because less than one 10 ms window of background separates them, and 22 of
40 such records read decay times flagged valid. Four of $T$ = 40 ms, 20 ms
apart, over a background 80 dB down read EDT 0.392 s, T20 0.109 s and T30
0.079 s broadband, not flagged valid, and a valid T20 of 0.10 s to 0.21 s in the
octaves.

The whole budget fits in one drawing, and what the noise still moves in a second.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_decay_range_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_decay_range.svg" alt="Level against time for one band-filtered impulse response: the start of the decay curve at 0 dB, the decay falling as a straight line, a horizontal background-noise plateau at minus 55 decibels, a vertical bracket between the two labelled 55 dB decay range, the crossing of the decay with the noise estimate marked as the truncation point with the region beyond shaded as the compensated tail, and on the right a stacked ruler of the EDT, T20 and T30 evaluation windows each with a hatched 10 decibel extension, those of T20 and T30 ending on the 35 and 45 decibel thresholds drawn across them" width="92%"></picture>

*The level budget of one band. The decay range is the whole vertical space you
have. The hatched extensions are the 10 dB kept between each window and the
truncation; under the windows of T20 and T30 they end at the 35 dB and 45 dB
ISO 3382-1 clause 5.3.2 asks, the green lines. The integration stops where the
decay meets the background estimate, and the tail beyond is replaced by the
exponential continuation of the decay.*

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_range_bias_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/decay_range_bias.svg" alt="Two panels sharing a percentage axis, the 1 kilohertz octave and the 100 hertz one-third octave, each plotting against the returned decay range from 35 to 64 decibels how far a noise floor moves the T20 and the T30 of 24 synthetic one second decays, with the level each flag asks as a vertical rule: 35 and 45 decibels in the octave, 45.4 and 51.4 decibels in the one-third octave. The mean lines stay within half a per cent of zero in the octave and within one per cent in the one-third octave, while the band that holds all the flagged records stays within three per cent of zero in the octave and reaches ten per cent for T20 and six per cent for T30 in the one-third octave, narrowing as the range grows" width="92%"></picture>

*Twenty-four records of decaying noise with $T$ = 1.0 s, each analysed with
and without a noise floor: the vertical axis is what the noise alone moved.
In the 1 kHz octave a flagged T20 moved by +0.4 % in the mean and by 2.0 %
at most at 35.5 dB, and T30 by −0.1 % and 1.0 % at 45.3 dB. In the 100 Hz
one-third octave the flags start 10 dB and 6 dB higher, and there the means
are 1.0 % (T20) and 0.0 % (T30) with single records up to 6.4 % and 3.6 % off;
one record of 24 is 9.5 % off at 49 dB. One record of so narrow a band stays
inside the 5 % just noticeable difference from about 52 dB (T20) and 57 dB
(T30).*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
# `np`, `room` and `warnings` come from the snippets above.

fs_low = 16000                 # enough for both bands, and four times quicker
draws = 24
samples = round(3.0 * fs_low)
envelope = 10.0 ** (-3.0 * np.arange(samples) / fs_low)        # T = 1.0 s
targets = np.arange(35.5, 64.0, 2.0)


def analysed(record, limits, fraction):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", room.RoomAcousticsWarning)
        return room.room_parameters(record, fs_low, limits=limits, fraction=fraction)


def shifts(centre, fraction):
    """Mean decay range per noise level, and the shift of T20 and T30 per record."""
    limits = (0.9 * centre, 1.1 * centre)
    ranges = np.empty((targets.size, draws))
    t20 = np.full((targets.size, draws), np.nan)
    t30 = np.full((targets.size, draws), np.nan)
    for draw in range(draws):
        rng = np.random.default_rng(3382 + draw)
        clean = np.concatenate([np.zeros(round(0.05 * fs_low)),
                                rng.standard_normal(samples) * envelope])
        noise = rng.standard_normal(clean.size)
        peak = float(np.max(np.abs(clean)))
        quiet = analysed(clean, limits, fraction)
        # One run with the noise 60 dB under the peak of the record says how
        # far the decay range of the band sits from that figure.
        probe = analysed(clean + 1e-3 * peak * noise, limits, fraction)
        offset = float(probe.decay_range[0]) - 60.0
        for row, target in enumerate(targets):
            res = analysed(clean + peak * 10.0 ** (-(target - offset) / 20.0) * noise,
                           limits, fraction)
            ranges[row, draw] = res.decay_range[0]
            if res.t20_valid[0]:
                t20[row, draw] = 100.0 * (res.t20[0] / quiet.t20[0] - 1.0)
            if res.t30_valid[0]:
                t30[row, draw] = 100.0 * (res.t30[0] / quiet.t30[0] - 1.0)
    return ranges.mean(axis=1), t20, t30


fig, axes = plt.subplots(1, 2, sharey=True, figsize=(12.5, 5.6))
for ax, (centre, fraction, title, needed) in zip(
        axes, ((1000.0, 1, "1 kHz octave", (35.0, 45.0)),
               (100.0, 3, "100 Hz one-third octave", (45.4, 51.4)))):
    ranges, t20, t30 = shifts(centre, fraction)
    for values, name in ((t20, "T20"), (t30, "T30")):
        flagged = np.sum(np.isfinite(values), axis=1) >= draws // 2
        ax.fill_between(ranges[flagged], np.nanmin(values[flagged], axis=1),
                        np.nanmax(values[flagged], axis=1), alpha=0.2)
        ax.plot(ranges[flagged], np.nanmean(values[flagged], axis=1), "-o", label=name)
        first = int(np.argmax(flagged))
        print(title, name, round(float(ranges[first]), 1),
              round(float(np.nanmean(values[first])), 1),
              round(float(np.nanmax(np.abs(values[first]))), 1))
    for limit in needed:                     # the flags of T20 and T30
        ax.axvline(limit, ls="--")
    for jnd in (-5.0, 5.0):
        ax.axhline(jnd, ls="-.")
    ax.set_title(title)
    ax.set_xlabel("decay_range [dB]")
axes[0].set_ylabel("Shift of the decay time by the noise [%]")
axes[1].legend()
plt.show()
# 1 kHz octave T20 35.5 0.4 2.0
# 1 kHz octave T30 45.3 -0.1 1.0
# 100 Hz one-third octave T20 45.0 1.0 6.4
# 100 Hz one-third octave T30 51.6 0.0 3.6
```

</details>

### Other evaluation ranges: `decay_time`

T20, T30 and EDT are the ranges of ISO 3382. Other standards read the same
decay curve over other ranges, and `room.decay_time` takes the range as an
argument: the two levels the fit starts and ends at, the higher one first.
It returns a `DecayTimeResult` with one `times` entry per band, the
`decay_range`, `dynamic_range`, `bandwidth`, `truncation_level` and
`nonlinearity` of each,
and one `valid` flag that applies the tests of the previous sections. The
decay range it asks for is 10 dB more than the lower level, plus
$10 \lg(P/(B\,T))$ dB in a band whose product is under $P$ (250 for the 20 dB
of T20, 480 for a fit over 15 dB, 1200 for one over 10 dB), and never less than
35 dB. A fit from −5 dB to −15 dB is so asked for more than 35 dB under a
product of 120, one from −5 dB to −20 dB under 150, and the EDT range, 0 dB to
−10 dB, under 38.

| Standard | What it asks | Call |
| :--- | :--- | :--- |
| ISO 10848-1:2017, 7.3.4 | structural reverberation time: "The evaluation range shall be between 5 dB and 15 dB" | `evaluation_range=(-5.0, -15.0)` |
| ISO 17497-1:2004, 7.5 | scattering coefficient: "Set the integration limit at −30 dB and evaluate the reverberation time in the range between −5 dB and −20 dB" | `evaluation_range=(-5.0, -20.0), integration_limit=-30.0` |
| ISO 3741:2010, 8.7 | sound power in a reverberation room: "only the first 10 dB or 15 dB decay", without saying where they start | `evaluation_range=(0.0, -10.0)` or `(0.0, -15.0)` from the initial level; `(-5.0, -15.0)` or `(-5.0, -20.0)` with the start of ISO 3382-2, 5 dB below it |

A range that starts below 0 dB is fitted on the reverberation curve, as T20
is; a range that starts at 0 dB is fitted from the start of the direct
sound on the curve of the windowed response, as EDT is. With
`integration_limit` the backward integration stops at that level under the
fitted decay line at the direct sound and no tail is added, when that comes
before the noise. On a decay of two slopes the level is still counted from the
first line at the direct sound, and the integration stops where the later of
the two lines falls to it.

The $B\,T > 4$ of the time-reversed analysis is stated for T20 and T30 (the
NOTE to ISO 3382-2:2008, 7.3) and, in one-third-octave bands, for the
structural reverberation time (ISO 10848-1:2017, 7.3.5). `valid` and the
warning take it only where it was measured to hold: for a range that starts
5 dB down or lower and spans 20 dB or more, in any band, or 10 dB or more in
a one-third-octave band or a narrower one. Every other range keeps the
$B\,T > 16$ of forward analysis, whichever analysis is used. On a damped mode
with $B\,T$ just over 4, over eight phases it can start with, T20 reads at
most 3.7 % long in an octave band and the 5 dB to 15 dB range 5.2 % long in a
one-third-octave band, but 10.7 % long in an octave band. A range that starts
3 dB down, which the NOTE to ISO 10848-1:2017, 7.3.4 calls feasible at low and
middle frequencies, reads up to 18 % long there, and one that starts 1 dB down
up to 46 %. From $B\,T$ = 16 every one of them is within 1 %.

```python
# `measured` and `per_band` are the stand-in response and its result, from the
# section on how far to trust a decay time.
structural = room.decay_time(measured, fs, limits=(100.0, 3150.0), fraction=3,
                             evaluation_range=(-5.0, -15.0))
print(type(structural).__name__, structural.times.size)     # DecayTimeResult 16
print(structural.evaluation_range, structural.valid.all())  # (-5.0, -15.0) True

scattering = room.decay_time(measured, fs, limits=(100.0, 5000.0), fraction=3,
                             evaluation_range=(-5.0, -20.0), integration_limit=-30.0)
first_15 = room.decay_time(measured, fs, evaluation_range=(0.0, -15.0))
print(first_15.times.round(2))                              # [1.13 1.39 1.2  1.17 1.18 1.18] s

# The default range is that of T20, and returns what room_parameters does.
print(np.array_equal(room.decay_time(measured, fs).times, per_band.t20))   # True
```

### What the analysis does not fix

- **Less than 30 dB of decay.** The energy ratios and the centre time
  integrate to the end of the decay, and a band that falls less than 30 dB
  before its noise floor or the end of the record leaves more of that
  integral to an extrapolated tail than the ratio can bear. The warning
  names the lowest such band, and a `truncation_level` above −30 dB marks
  every one of them; there is no number to rescue. A level under −30 dB is not
  proof of the opposite: a direct sound 30 dB over a decay that the record cuts
  sooner falls that far by itself, and `sound_strength` counts such bands. Under 15 dB no tail is
  added at all: a line through less than that, from 5 dB under the peak, is
  too short to carry a tail that holds a tenth or more of the energy, and
  C, D and $T_\mathrm{S}$ are read from the samples up to the noise floor or
  the end of the record, as 5.3.3 reads a decay up to its point $t_1$. The
  levels $G$, $L_{pE}$ and $L_J$ are read the same way.
  A band whose line met the noise is read to there, less that noise. One
  whose line had not met it where the record ends is read to the end with
  nothing taken off, and can lack the rest of its decay or hold its noise.
  Each of the two has a warning of its own, beside that of a lower band that
  keeps its tail, and it says what the readings not given would move $C_{80}$
  and $T_\mathrm{S}$ by: with the tail and, for the second, with the power of
  its last tenth taken off every sample. Those figures are no bounds: a tail
  fitted to so short a decay is too long more often than not, and the truth can
  lie outside both. The $T_\mathrm{S}$ of a long decay just under the 15 dB
  reads low without the tail. A
  1 s decay cut 0.3 s after its direct sound falls 8 dB in the 1 kHz octave:
  with the tail it would read $C_{80}$ 1.26 dB and $T_\mathrm{S}$ 138 ms for the
  3.28 dB and 71 ms of the whole record, and without it it reads 3.49 dB
  and 66 ms. The warning gives both ways: 2.2 dB lower and 72 ms higher with
  the tail, 0.5 dB higher and 5 ms lower less the noise.
- **EDT in narrow bands.** The first 10 dB of a decay are over before a
  narrow filter has much to say about them. On single records of decaying
  noise with $T$ = 1 s (60 records, 70 dB of range), EDT in the 100 Hz
  one-third octave read 10 % long in the mean with a standard deviation of
  34 %, where T20 scattered by 16 % and T30 by 11 %; in the 1 kHz octave the
  three scatter by 5 %, 3 % and 2 %. `edt_valid` tells the bands the filter
  cannot resolve; the scatter it cannot remove.
- **The scatter of one record.** Those standard deviations are a property of
  noise in a band of that width, not of the analysis: the analysis of 4.1.0
  gave the same ones (16 % and 11 % for T20 and T30 in that one-third
  octave). Only more records bring them down, which is what
  [averaging over positions](#averaging-over-positions) is for.

- **An edited end the record does not show.** A record whose bands are
  gated one after another, and a response deconvolved linearly from a sweep
  and handed over as a bare array (ISO 18233:2006, B.5), end in a tail that
  falls band after band, and the broadband response never falls under a level
  it held. A band of either is read to where the level it holds after its
  decay falls at once, if it holds one, also where the end of the tail is taken
  for a later sound or for the stop of the decay. A bare array whose noise was
  enhanced under its sweep, by `edge_fraction=0` or a plain division made
  elsewhere, sounds again so: after a sweep of 30 s with 2 s of silence and noise
  30 dB under it, the 4 kHz octave of three such arrays in four read a T30 23 % to
  73 % long in 4.2.0, flagged valid, and every octave from 63 Hz to 8 kHz of the
  four reads within 2 % now. After a long sweep with loud noise that level can stand
  only 15 dB to 35 dB under the peak of the band and already be on its way down, as a
  slow decay is. Where the array goes on to 140 dB or more under that peak it is a
  background, unless it can be the slower part of the decay, and the band is read,
  integrals included, to where it falls. After sweeps of 12 s, 20 s and 30 s, with
  2 s of silence and noise from 20 dB under the sweep to as loud as it, 55 T20 and T30
  of 30 such arrays read 5 % to 69 times too long in 4.2.0, flagged valid; two do now,
  both at 250 Hz, by 5 % and 7 %. What stays wrong is the broadband response, which is
  read to the end of the record, and a band that does not show the fall: one whose
  level fades slowly or falls by more than 3 dB before it, a low or narrow band that
  held it for too few cells, one whose noise stands less than 15 dB under its peak, one
  that held it for less time than its decay takes to fall 60 dB, as the 8 kHz octave of
  a room of 2 s after 12 s of sweep with noise as loud as it (4 to 6 times too long), or
  one of an array rounded to 24 bits or fewer, which seldom goes down that far. Of the
  same takes with only 1 s of silence, 39 T20 and T30
  are still more than 5 % off and flagged valid, for 143 in 4.2.0: 36 at 8 kHz after
  the sweeps of 20 s and 30 s, up to 24 times the room's. A 24-bit array of a 30 s
  sweep with noise 5 dB under it reads T20 up to 58 times too long, as in 4.2.0. Hand
  over the result of `impulse_response()`
  itself, or [build it again from its file](room-impulse-response.md#what-the-room-functions-read-of-a-deconvolved-sweep),
  or cut such a record by hand where its edit begins.
- **A noise held after the decay, in the low bands and broadband.** In 216 synthetic
  decays of 0.6 s and 2 s, with a noise that enters 40 dB, 50 dB or 60 dB down,
  keeps its level and stops, 2 of the 2223 T20 and T30 flagged valid in the octaves
  from 125 Hz to 8 kHz are more than 5 % off: a T20 at 125 Hz 17 % and 6 % long, in
  records whose other octaves are named. Another such record gave one 25 % long. In
  the 63 Hz octave 7 of 307 are, up to 30 %, and one of them comes with no warning. In
  the one-third octaves up to 250 Hz of 48 of those decays 64 of 529 are, up to 3.6
  times the room's. The broadband response of 72 of them, which is read to the stop
  unless it is shown to sound again, reads 8 of 101 long with no warning, T20 by up
  to 27 % and T30 by up to 13 %. Record again without the noise, or cut the record
  before it.
- **A background that falls and that its band does not show.** In 252 synthetic decays
  of 0.6 s, 1 s and 2 s over a noise 50 dB down, 8 dB to 28 dB louder for the first 40 % to
  45 % of the record, 12 of the 512 T20 and T30 flagged valid in the octaves from 125 Hz to
  4 kHz are more than 5 % off, where 4.2.0 gave 192 of 657, up to 6.7 times the room's:
  nine T20 by 5 % to 12 %, and at 125 Hz a T20 5.9 times the room's, a T30 2.2 times and
  another 7 % long. A short decay under a far louder noise can leave the 125 Hz octave no
  decay line: in 7 of 96 more decays of 0.6 s, with the noise 20 dB to 28 dB louder, one
  octave reads a T20 4.1 to 5.7 times the room's, flagged valid, with no warning that names it. In
  the one-third octaves from 100 Hz to 5 kHz of 63 decays 57 of 325 are off, up to 4.2
  times the room's, 39 of them in the decays of 0.6 s, and in 4.2.0 295 of 554 were. A
  fall of 6 dB is shown by fewer bands: 72 of 386 are off in the octaves, up to 1.3 times
  the room's, for 80 of 395 in 4.2.0.
- **A machine that stops soon after the decay meets its noise.** No band is read to the
  fall of a noise its decay does not yet lie some 10 dB to 15 dB under, however many bands
  show it. Over a decay of 1 s and a noise 50 dB down, 8 dB or 10 dB louder at first, 110 of
  the 141 valid T30 are more than 5 % long, up to 29 %, where it stops at 0.8 s or 0.9 s;
  27 of 28 are where it stops at 1.0 s, 11 of 11 at 1.1 s and 3 of 4 at 1.2 s, up to 1.8
  times the room's. A noise 40 dB down that starts where such a decay meets it and stops
  after 0.4 s or 0.5 s, while the decay goes on, leaves every octave from 63 Hz to 8 kHz a
  T30 1.3 to 2.4 times the room's. All are flagged valid with no warning, as in 4.2.0. Cut
  the record where the machine stops, or record again without it.
- **A slower part the record does not follow into its noise.** The line of a
  decay of two slopes is drawn again only where the record shows the slower
  part 10 dB under the noise before its last tenth begins. The decay above,
  over noise 3 dB weaker and recorded for 2 s after its direct sound, reads
  T30 1.64 s, flagged valid, for its 1.94 s; recorded for 3 s it reads
  1.90 s. A `curvature` above 10 % says the decay has two slopes, 37 % in
  that record; record on until the band has stayed at its noise for a while.
- **A slower part that barely shows.** A slower part that holds, where the
  first slope meets the noise, less than twice what the line of that slope
  holds there is not told from the scatter of one decay: with the slower part
  from 30 dB down, 8 of 96 synthetic records read a valid T30 6 % to 13 %
  short, some with a `curvature` under 10 %.
- **A noise louder while the band decays than where the record ends.** 5.3.3
  takes the background as steady. A noise that falls steadily in decibels
  before the last tenth passes for a slower part. Over one 6 dB louder during
  the decay the 125 Hz octave of a 1 s decay, filtered forward, reads T30
  1.15 s, flagged valid,
  for 1.04 s; over one 10 dB louder that fades for 3 s the 4 kHz octave of a
  0.5 s decay reads 0.67 s for 0.49 s, and a louder or longer fade reads
  longer still
  ([what to do](#what-one-record-cannot-tell)). A noise seen to step down is the background up to the step:
  in the Ely Lady Chapel, whose noise at 8 kHz falls 2.5 s after the direct
  sound, five positions read a T30 of 1.60 s to 1.64 s in that one-third
  octave, two whose decay starts less than 45 dB over that noise read none,
  and one, whose step measures 4.8 dB, still reads 1.77 s. Also read as if the
  background were steady are the broadband response, a noise that falls in two
  steps or inside the last tenth of the record, one that held for fewer
  than four cells or was not steady, and one that fades slowly beside the
  cells: 10 dB lost over 0.4 s of a record of 4 s are read as a fall in the
  octaves from 250 Hz to 4 kHz, and over 0.6 s in two of the five, and the other
  octaves of the same analysis are read to the time those show. Two signs that
  something is wrong are
  `nonlinearity_t30` over 10 permille and a `curvature` over 10 %. Look at the
  record, or record the background alone, and cut where it changes.

### What one record cannot tell

In the cases below the values are wrong, or missing, for what the record holds.
In some no analysis could tell: a room, and the same room with something that is
not it, leave the same samples. In others the record shows it, as a run of zeros
does, and this analysis does not ask. The table says what gives each case away
and what to do about it. The figures were measured
on synthetic records, or on a measured chapel cut with noise added, against the
same record without the fault.

| The record | What is read | What shows it | What to do |
| --- | --- | --- | --- |
| A weak response, or one whose reverberation lies under 250 Hz, and a louder decay that starts within its own reverberation time of it | T20 of the later decay, and its T30 where the range allows, right and flagged valid; $C_{80}$ and $T_\mathrm{S}$ counted from the first sound | An EDT with no flag, 3.5 to 13 times a T20 that has one. A hall with a gap after its direct sound can show it too | Cut the record at the arrival of the sound you want |
| A click 0.2 s before a hall of 1 s | T20 1.47 s and T30 1.20 s, flagged valid | An EDT of 81 s with no flag, and a `curvature` of −18 % in the broadband response, where a decay bends the other way | The same |
| Cut while it decays, with nothing before its direct sound | In the chapel, $L_{pE}$ 2.1 dB to 2.4 dB low at 125 Hz and 4.0 dB to 4.5 dB at 500 Hz; $C_{80}$ up to 18 dB off in the synthetic halls below, or not given | The record starts at its direct sound | Record until the decay has met its background. A recording of the background in front, as below, gives part of it back: 125 Hz and 250 Hz in the chapel, and not 500 Hz |
| Cut where its bands still stand 5 dB to 18 dB over their background | $C_{80}$ of the 1 kHz octave 4.8 dB to 7.7 dB, where the whole response reads 1.2 dB and what is left of it holds 2.3 dB | A warning that the band decays less than 15 dB. The level can be the decay going on or a louder background | Record until the decay has met its background |
| A noise that fades for seconds after the decay | T30 of a decay of 0.5 s up to 1.5 s, flagged valid, with nothing said, over a noise 60 dB under the start of the decay, 10 dB louder at first and fading over 3 s; up to 2.3 s with that noise 5 dB higher, and 4 s to 6 s where it starts 20 dB louder, with a T20 of up to 1.1 s | As a rule T30 over T20 by more than 10 %, the `curvature` ISO 3382-2:2008, B.3 calls unreliable; of the T30 more than 10 % long, a few in 100 had less | Cut where the fade starts: every T30 flagged then lies within 5 %. Or take it again, or record longer |
| A sound that comes in after the decay and lasts to the end | $C_{80}$ up to 19 dB low with the sound 10 dB under the start of the decay; no T20 or T30 that is flagged valid lies more than 10 % off | A warning in every record whose $C_{80}$ moves by more than 0.5 dB | Cut where the sound comes in, with some background left before the direct sound: $C_{80}$ is then within about 0.2 dB. With none, a decay of 2 s cut at 0.6 s is a record of the third row, up to 4.7 dB off |
| Cut soon after a strong late reflection, or after the late energy of a coupled space | $C_{80}$ 9 dB to 13 dB for 0.0 dB to 0.4 dB | The warning that the band was read as the record cut before that sound | Record longer |
| An echo of a long room that returns after the decay has met its background | No T20 and no T30; C50 4 dB to 24 dB high | The warning that the response sounds again | Nothing in the record says whose the echo is: judge it by the plan of the room |
| A later sound after which the record is quieter than before it | Each band up to the background it met before that sound | The same warning | Cut before the sound and compare: the two can differ by more than a just noticeable difference, and which is right is not known |
| A hall with a gap after its direct sound, measured with a sweep that distorts and deconvolved by hand | T20 and no T30, or neither, with nothing said | T30 missing with range to spare | A sweep of 8 s or more, or `impulse_response` on a recording that starts with the sweep |
| Cut less than about 35 dB into its decay, with zeros after it and one sample at their end | At 18 dB, broadband T20 9 % to 34 % and T30 20 % to 38 % short, and an octave up to 47 % and 61 %; at 30 dB, broadband T20 1 % to 6 % and T30 3 % to 14 % short. All flagged valid, with nothing said | The run of zeros before the last sample | Take off what was added after the cut |

**Put the background in front.** ISO 3382-1:2009, 5.3.3 starts from a background
that is known. A record that starts at its direct sound holds none, and a
recording of the background made apart supplies it: same microphone, gain and
sample rate, and taken through the same deconvolution if the response was. Use
half a second: 20 ms were not enough in the chapel.

```python
# `np`, `fs` and `room` are the imports of the first block.
rng = np.random.default_rng(1)
hall = rng.standard_normal(3 * fs) * 10 ** (-3 * np.arange(3 * fs) / fs / 2.0)  # T = 2 s
hall[0] = np.sqrt(10 * np.sum(hall**2))                # a direct sound 10 dB over the rest
hall /= hall[0]
cut = hall[: fs // 2] + 1e-4 * rng.standard_normal(fs // 2)   # its first 0.5 s, over noise
background = 1e-4 * rng.standard_normal(fs // 2)       # the noise alone, recorded apart

three = {"limits": (125.0, 500.0)}                     # octaves at 125, 250 and 500 Hz
whole = room.room_parameters(np.concatenate([np.zeros(fs // 10), hall]), fs, **three)
with warnings.catch_warnings():
    warnings.simplefilter("ignore", room.RoomAcousticsWarning)   # both decay under 30 dB
    alone = room.room_parameters(cut, fs, **three)
    joined = room.room_parameters(np.concatenate([background, cut]), fs, **three)
print(whole.c80.round(1))                              # [14.1 13.3 12.8] dB
print(alone.c80.round(1))                              # [16.4 16.7 12.2] dB
print(joined.c80.round(1))                             # [14.2 13.1 12.1] dB
```

It returns what the record lost by holding no background, not what the cut took
away. Over 128 draws of that hall, in the 768 octaves from 125 Hz to 4 kHz,
$C_{80}$ alone is not given in 45 and lies more than 1 dB off in 203, by up to
17.7 dB in the 125 Hz and 250 Hz octaves. With the background in front it is
given in all, and 120 are still more than 1 dB off, all but three of them by less
than 3 dB and one by 17.4 dB: of the 248 wrong or missing alone, 133 come within
1 dB. `sound_strength` and `sound_pressure_exposure_level` take a record joined
so too. In the cut chapel the 125 Hz and 250 Hz octaves then lie within 0.6 dB
of the whole response; that of 500 Hz stays 4.0 dB to 4.5 dB low and that of
1 kHz 1.4 dB to 1.6 dB, and no warning names them. Only a longer record gives
those back.

The result of `impulse_response` cannot be joined: it carries its recording, and
an array made of it is read as any array. For it, start recording half a second
before the sweep does, and the response starts that much before its direct
sound. Use a sweep of 8 s or more then, because what a chain that distorts
leaves ahead of the response comes back with that half second.

### Below the Schroeder frequency: modes, not decay

Below the **Schroeder frequency**
$f_\mathrm{s} \approx 2000\sqrt{T/V}$ ($V$ in m³, $T$ in s) these
decay statistics stop telling the whole story: the field is ruled by
discrete **room modes**. The constant is not a physical one. Each mode damped to
a reverberation time $T$ has a half-power bandwidth of about $2.2/T$ hertz, the
modal density grows as $4\pi Vf^2/c_0^3$, and requiring roughly three modes
inside one bandwidth gives $2000\sqrt{T/V}$: a *choice* of how much overlap
counts as diffuse, which is why stricter texts quote 4000 for the same physics.
The transition is soft, so a band straddling $f_\mathrm{s}$ should be checked position by
position rather than trusted, and the
[mode ladder](room-image-sources.md#3-modes-of-a-rectangular-room)
of the image-sources guide enumerates what is actually down there. The
simulation below drives the same rigid
5 m by 3.5 m room at its (2,1) mode and then between two modes; on
resonance a standing-wave pattern with fixed nodal lines grows until it
dominates the RMS pressure map, off resonance the room still responds,
but the forced field stays weak and never organises into that (2,1)
nodal pattern.

**Video:** [On-mode versus off-mode drive in a rigid room (2D FDTD)](https://raw.githubusercontent.com/jmrplens/phonometry-assets/9f0f4c16ee89cf45d9a3186e06b265358690345e/images/anim_fdtd_room_modes.webm): A 2D FDTD simulation of a rigid 5 by 3.5 metre room driven at the 84 Hz (2,1) mode and at an off-mode frequency side by side. On resonance a standing-wave pattern with fixed nodal lines grows until it dominates the RMS pressure map; off resonance the forced response stays weak and never organises into that nodal structure.

### `room_parameters()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `ir` | 1D array | any | non-silent | Measured impulse response |
| `fs` | int | Hz | > 0 | Sample rate |
| `limits` | (float, float) or `None` | Hz | default `(125.0, 4000.0)` | Band-centre limits; `None` = broadband single band |
| `fraction` | int | — | `1` (octave, default) / `3` (third) | Bandwidth fraction |
| `decay_filtering` | str | — | `"time_reversed"` (default) / `"forward"` | How each band is filtered for the decay times: one pass over the response reversed in time (ISO 3382-1 4.2.2.3; ISO 3382-2 7.3 NOTE), reliable for $B\,T > 4$, or the traditional forward pass, reliable for $B\,T > 16$. `room.DECAY_FILTERINGS` holds the two values |
| `onset_time_s` | float or `None` | s | default `None` | Start of the direct sound, from the first sample of the record. `None` finds it by the rule of ISO 3382-1 A.3.4 on the broadband response |
| `zero_phase` | bool or `None` | — | default `None` | Deprecated since 4.2.0 and removed in 5.0.0. It no longer has an effect: any value raises a `DeprecationWarning` and the analysis is the one `decay_filtering` names |

`decay_curve` and `decay_time` take the same `decay_filtering` and
`onset_time_s`. `decay_curve(ir, fs, band=None, fraction=1,
quantity="reverberation")` returns the decay curve of one band or of the
broadband response, a `DecayCurve` read by name as `.times` and `.levels`,
with the `truncation_level` it was compensated at;
`quantity="early_decay"` returns the curve of the windowed response that
EDT is read from (`room.DECAY_CURVE_QUANTITIES` holds the two values). It is the
curve `room_parameters` reads the same band from, unless that band is read there to
a [fall of the background](#how-the-decay-is-analysed) that only the
other bands show.

**About `zero_phase`.** Up to 4.1.0, `zero_phase=True` filtered each band
forward and backward, and this page presented it as the technique of the
ISO 3382-2 7.3 NOTE. It is not: the NOTE's technique is one pass of the
filter over the time-reversed response, and two passes are a different
filter, 6 dB down at the band edges where the standard filter is 3 dB down,
which rings on both sides of every sound. On a damped mode at $B\,T$ = 4 in
a one-third-octave band it read T20 31 % to 32 % short and T30 42 % to 46 %
long, depending on the phase the mode starts with. The default analysis now
is the technique of the NOTE, so the keyword has nothing left to select;
remove it, or pass `decay_filtering="forward"` if the forward analysis is
what you want.

Returns a `RoomAcousticsResult`: `frequencies` (band centres, or `None`
broadband), `edt`/`t20`/`t30` (s), `c50`/`c80` (dB), `d50`, `ts` (s),
`dynamic_range` (dB, the per-band peak-to-noise ratio: peak of the squared band signal over
its noise floor), `decay_range` and `early_decay_range` (dB, how far the decay
curve of T20 and T30, and that of EDT, start over the background noise) with
`decay_range_is_lower_bound`, true where the record ends before the band is seen
to meet that noise, `curvature` (%), `nonlinearity_edt`, `nonlinearity_t20`
and `nonlinearity_t30` (‰), `truncation_level` (dB, the level of the compensated tail on the
reverberation curve), `bandwidth` (Hz), `early_decay_span` (s, the time the
first 10 dB took), `decay_filtering`, `edt_cut_share`, `c50_cut_share` (C50 and
D50), `c80_cut_share` and `ts_cut_share` (the part of what the band holds that
the cuts of the window deliver or, for EDT, the part of its span over which the
cut at each sample delivers more than half of what the band holds from there on,
if that is larger; over 0.5 the reading is NaN), and the
`edt_valid`/`t20_valid`/`t30_valid` flags described in
[How far to trust a decay time](#how-far-to-trust-a-decay-time).

### Averaging over positions

Everything above analyses one impulse response; a reported room parameter is
never one impulse response. ISO 3382-2 clause 8 gives two admissible procedures,
and the one this API supports is the first: the **arithmetic mean of the
individual reverberation times over all independent source-microphone
combinations** (the alternative, ensemble-averaging the decay curves themselves
with their beginnings synchronised, is a different operation and is not what
averaging `t30` does). Four rules travel with it. The standard deviation across
positions is part of the answer, not a diagnostic afterthought, and should be
quoted whenever it exceeds the parameter's JND. $T_\text{mid}$, the customary
single-number room descriptor, is the mean of the 500 Hz and 1 kHz octaves. The
energy parameters vary far more between seats than T30 does, so their spread is
the interesting number rather than a nuisance. And a band that fails its
validity flag at some positions must not be quietly averaged in: mask it, and
say how many positions survived.

```python
# `np`, `fs` and `room` are the imports of the decay block above.

# measured: one impulse response per source-microphone combination. Three
# synthetic decays of 0.95, 1.00 and 1.08 s stand in for three positions.
rng = np.random.default_rng(3382)
grid = np.arange(int(3.0 * fs)) / fs
responses = [rng.standard_normal(grid.size) * np.exp(-3.0 * np.log(10.0) / t60 * grid)
             for t60 in (0.95, 1.00, 1.08)]

results = [room.room_parameters(each, fs) for each in responses]
t30 = np.array([res.t30 for res in results])
valid = np.array([res.t30_valid for res in results])

mean = np.nanmean(np.where(valid, t30, np.nan), axis=0)
spread = np.nanstd(np.where(valid, t30, np.nan), axis=0)
print(np.round(mean, 2))                  # [0.99 1.   1.02 1.02 1.03 1.01] s
print(np.round(100.0 * spread / mean, 1))  # [5.  4.3 4.8 5.1 4.9 4.8] %
print(int(valid.sum(axis=0).min()))        # 3 positions survived the flag
```

Here the spread runs 4 to 5 %, right at the JND, so it belongs in the report
beside the mean: three positions that agree to 5 % are three positions that
disagree audibly. Note also what the mask is for: `np.nanmean` over the masked
array is the arithmetic mean clause 8 a) prescribes, but only over the
combinations whose band actually passed, and the surviving count is part of the
result.

### A measured chapel against its published parameters

Everything above runs on synthetic decays. The repository also keeps a real
one: the impulse response of the St. Nicholas Chapel of Aachen Cathedral, a
coupled Gothic chapel of about 3050 m³ that FH Aachen measured to
ISO 3382-1 with a dodecahedral source and an exponential sweep, source 1 and
receiver 1 standing 2.56 m apart. The deposit publishes the room parameters
its authors computed with their own software, per one-third-octave band, so
the same response can be run through `room_parameters` and set against them.
The yardstick is the one ISO 3382-1 gives for whether two values of a
parameter differ audibly: the just noticeable differences (JND) of Table A.1,
5 % of the value for EDT, 1 dB for C80, 0.05 for D50 and 10 ms for the
centre time Ts, which `room.TABLE_A1` holds.

**The data.** Omnidirectional channel of the S1-Do_R1 impulse response from
M. Zerwas and S. Kayku, 'Room acoustic measurement and decay analysis data of
the St. Nicholas Chapel, Aachen Cathedral', Zenodo, 2026, DOI
[10.5281/zenodo.20428705](https://doi.org/10.5281/zenodo.20428705), licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Change: one channel
of four extracted and repackaged.

The file is read from a checkout of the repository, where the oracle test
reads it too; a wheel does not install the test data.

```python
import pathlib

import numpy as np
import phonometry
from phonometry import room

# The committed response lives in the repository, so this runs from a checkout
#   (or an editable install); with your own measured response, load that instead.
repo = pathlib.Path(phonometry.__file__).resolve().parents[2]
with np.load(repo / "tests/data/audio/nikolauskapelle/s1_do_r1_w.npz") as npz:
    chapel_ir, chapel_fs = npz["w"].astype(np.float64), int(npz["fs"])

chapel = room.room_parameters(chapel_ir, chapel_fs, limits=(100.0, 5000.0), fraction=3)
bands = [100, 125, 160, 200, 250, 315, 400, 500, 630, 800,
         1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000]

# The deposit's workbook, row S1-Do_R1, one value per band from 100 Hz to 5 kHz.
published = {
    "EDT": [3.3121, 3.4835, 4.6281, 4.2371, 4.3389, 3.8817, 3.6988, 3.8547, 4.4786,
            4.9678, 3.8599, 3.4878, 2.5415, 2.6911, 2.2371, 1.7814, 1.4736, 1.198],
    "T20": [4.3325, 4.4211, 4.2996, 4.7631, 4.944, 4.9925, 4.7133, 4.7381, 4.649,
            4.5321, 4.533, 4.1439, 3.8006, 3.3868, 2.8327, 2.4767, 1.9659, 1.5017],
    "T30": [4.7058, 4.7348, 4.4475, 4.6511, 4.6734, 4.8526, 4.7217, 4.8584, 4.7744,
            4.6152, 4.4409, 4.1049, 3.8218, 3.3945, 2.9959, 2.4781, 2.0283, 1.5823],
    "C50": [-0.8857, -1.6775, -1.1019, -0.8407, -2.4858, -1.0162, 0.0553, -0.7639,
            -2.097, 0.0628, -1.4394, 0.3681, 1.4292, 1.7993, 1.1941, 1.1194, 2.5834, 4.6042],
    "C80": [-0.36, -0.8159, -1.2315, -0.1926, -1.8477, 0.7525, 0.9272, -0.171, -1.5149,
            0.9836, 0.023, 1.7805, 2.8353, 3.2893, 3.2199, 2.5758, 4.344, 6.177],
    "D50": [0.4552, 0.4075, 0.4352, 0.4514, 0.3617, 0.4439, 0.5076, 0.4519, 0.3836,
            0.5026, 0.4179, 0.5206, 0.5817, 0.602, 0.5684, 0.564, 0.6443, 0.743],
    # Ts in milliseconds, as the workbook gives it, turned into seconds.
    "Ts": [ms / 1000 for ms in (226.79, 220.39, 232.98, 189.96, 260.19, 182.72, 162.69, 202.2,
                                242.02, 213.45, 195.51, 153.0, 114.73, 104.2, 100.94, 90.64,
                                64.43, 44.36)],
}
computed = {"EDT": chapel.edt, "T20": chapel.t20, "T30": chapel.t30,
            "C50": chapel.c50, "C80": chapel.c80, "D50": chapel.d50, "Ts": chapel.ts}
print(f"T30 at 1 kHz: {chapel.t30[10]:.2f} s, published {published['T30'][10]:.2f} s")
# T30 at 1 kHz: 4.45 s, published 4.44 s

# ISO 3382-1 Table A.1 gives the just noticeable difference (JND) of EDT, C80,
#   D50 and Ts; T20, T30 and C50 have no row of their own, and the test holds
#   them to the JND of EDT (5 %) and of C80 (1 dB).
jnd_row = {"EDT": "EDT", "T20": "EDT", "T30": "EDT",
           "C50": "C80", "C80": "C80", "D50": "D50", "Ts": "Ts"}
for name, values in published.items():
    row = room.TABLE_A1[jnd_row[name]]
    gap = computed[name] - np.asarray(values)
    if row.relative_jnd:
        gap = gap / np.asarray(values)
    in_jnds = gap / row.just_noticeable_difference
    worst = int(np.argmax(np.abs(in_jnds)))
    print(f"{np.sum(np.abs(in_jnds) <= 1)} of {len(bands)} bands within one JND for {name}, "
          f"worst {in_jnds[worst]:+.1f} JND at {bands[worst]} Hz")
# 15 of 18 bands within one JND for EDT, worst +1.4 JND at 5000 Hz
# 18 of 18 bands within one JND for T20, worst +0.4 JND at 250 Hz
# 18 of 18 bands within one JND for T30, worst +0.3 JND at 5000 Hz
# 18 of 18 bands within one JND for C50, worst -0.6 JND at 630 Hz
# 18 of 18 bands within one JND for C80, worst -0.5 JND at 630 Hz
# 18 of 18 bands within one JND for D50, worst -0.7 JND at 630 Hz
# 13 of 18 bands within one JND for Ts, worst -2.9 JND at 100 Hz
```

T20, T30, C50, C80 and D50 land on the published value within one just
noticeable difference in all 18 bands, EDT in 15 of them and the centre time
in 13, and T30 at 1 kHz reads 4.45 s against the published 4.44 s. The eight
misses are the two families
[the test](https://github.com/jmrplens/phonometry/blob/main/tests/room/test_room_nikolauskapelle_oracle.py)
documents and holds at three JNDs instead of one.

The centre time reads *shorter* than the workbook by 29 ms, 24 ms, 18 ms and
16 ms in the four bands from 100 Hz to 200 Hz and by 13 ms at 315 Hz, and
within 10 ms at 250 Hz and from 400 Hz up. Equation (A.13) of ISO 3382-1 asks
for the centre of gravity of the squared response, and the standard prints no
correction of it for the delay of a filter. The two figures differ in two
things, both in the band filter and neither in the room.

The first is the delay. The workbook was computed with IRIS, and its centre
times are those of a band filter of six poles run forward over the response
and timed from the broadband start: that chain gives every one of them within
0.7 JND in the 18 bands of seven positions of the chapel. Through it a single
click reads 31.0 ms, 24.7 ms, 19.6 ms, 15.6 ms, 12.4 ms and 9.8 ms in the
bands from 100 Hz to 315 Hz and 3.1 ms at 1 kHz, where `room_parameters`
reads 0 ms. In the mean of the six bands from 400 Hz to 1250 Hz, the single
number of ISO 3382-1, Table A.1, it comes to 4.7 ms.

The second is the band. Six poles let through more of the neighbouring bands
than the twelve of `room_parameters`, and where a neighbour decays otherwise,
or holds far more energy, the centre of gravity of one band and that of the
other, neither with any delay, stand apart by up to 2.04 JND in a single band.
So the delay is what separates the two figures over many positions and bands,
and no correction to add to one band of one position. With both taken into
account the two agree within one JND in those 126 values, which
[a second test](https://github.com/jmrplens/phonometry/blob/main/tests/room/test_rir_stnicholas_oracle.py)
holds.

A sheet from the ITA-Toolbox differs in another way. Its chain moves the
start of the response to $t = 0$ and then filters with a modulus and no phase,
so the ringing of every sound falls half before it and half after it, and
what falls before $t = 0$ is dropped. The sheet of the stage of the Detmold
Konzerthaus, with the receiver 62 cm from the source, is the mean of six
capsules read that way, which leaves out between 10 % and 39 % of the energy
of each band, most of it direct sound: the clarity reads lower and the centre
time longer. At 100 Hz the sheet gives $C_{80}$ = 12.5 dB and
$T_\mathrm{S}$ = 21.9 ms; the same chain with that energy kept gives 14.4 dB
and 11.2 ms, and `room_parameters` 14.2 dB and 11.2 ms over the same six
capsules. The order moves the EDT of that sheet too: the same chain with its
windows cut first lies up to 18 JND from it. In the lowest bands the ring of
the filter is the least the chain can read, 2.93 over the width of the band for
a lone impulse, 0.128 s at 100 Hz, where the sheet gives 0.184 s; in the front
capsule, whose direct sound falls 10 dB faster than the band filter can follow,
`room_parameters` reads 0.037 s there and does not flag it valid.

Run on the ten responses of each of three rooms of the BRAS benchmark, the
same chain gives the published EDT, T20, C80 and D50, the mean of the ten,
within 0.003 JND. ISO 3382-1, A.3.4 calls cutting the windows before the
filter the best approach for the measures with a short early part; A.2.2 asks
for the EDT the regression line of the first 10 dB and names no order. With
its windows cut first, and its filter, background and tail left as they are,
the chain reads what `room_parameters` reads, within 0.13 dB of C80 and
0.28 JND of EDT in the mean of a room, but for one EDT, 0.72 JND at 100 Hz in
the chamber music hall. A figure printed for a room is the value of none of
its responses: read one at a time by the toolbox's own chain, the thirty give
an EDT within one JND of the mean of their room in 231 of 540 bands
([the test](https://github.com/jmrplens/phonometry/blob/main/tests/room/test_rir_bras_oracle.py)).

OpenAIR prints one table for each space and names neither the response nor the
method. In 39 of its 57 spaces one response at hand gives the $C_{80}$ of the
table within 0.25 dB in every octave from 500 Hz to 8 kHz, through four, six
or eight poles run forward over the whole of it and cut afterwards at the
broadband start; the other 18 tables are tied to no response. From there the
tables part. In 26 the EDT is counted in blocks: six times the time from the
onset to the end of a block of 10.67 ms, the blocks counted from the first
sample of the record and not from that onset, and in 205 of their 208 octaves
the block is the one in which the chain's curve crosses -10 dB or the next. No
chain tried gives the table's block in every octave, and six times a time is
not the slope of a line. In four tables the EDT is the least-squares line of
the first 10 dB, the regression line of A.2.2, and there `room_parameters`
reads it within one JND, flagged valid, in 28 of the 32 octaves and in all 20
from 500 Hz up. The other nine follow neither. Of $T_{30}$, part of the tables
take the mean power of the last tenth of the band off before the line is drawn,
and part leave the background in.

Four spaces are held closer: R1 Nuclear Reactor Hall, All Saints North Street,
St. Patrick's Church and York Minster. Their chain has six poles, was chosen
on $C_{80}$ from 500 Hz to 8 kHz alone, and reads the octaves from 62.5 Hz to
250 Hz too, which took no part in the choice, within 0.17 dB of $C_{80}$ and
$C_{50}$. Its $T_{30}$, with the background left in, is the table's within
2.5 % in every octave but those of 62.5 Hz and 125 Hz of All Saints, where the
table reads 30.04 s and 18.76 s and the chain more than 60 s: that record
holds no decay that either reads. In the 8 kHz octave the six poles let in the
longer decay of the frequencies below and read $T_{30}$ 5 % to 25 % over
twelve: at York Minster 2.02 s, 2.00 s in the table, against 1.61 s through
twelve and 1.60 s by `room_parameters`. In the 62.5 Hz octave
`room_parameters` reads $C_{80}$ 0.6 dB to 1.9 dB over the table, which is the
order of that chain and the width of its band
([the test](https://github.com/jmrplens/phonometry/blob/main/tests/room/test_rir_openair_tables.py),
where the responses are at hand).

EDT is over the published value by 6.7 % at 160 Hz, 5.04 % at 200 Hz and
7.1 % at 5 kHz, against a JND of 5 %, and the same two things account for it.
IRIS reads the early decay through the same six poles run forward, with a
line from $t = 0$ to the first sample 10 dB down: that chain gives the
workbook's EDT within 0.18 JND in the 126 values of seven positions, and within
a quarter of one JND in all but two of the 1104 of the 46 positions of the
deposit. `room_parameters` reads the EDT of its own band of twelve poles,
windowed before it is filtered. At 200 Hz what separates the two is the delay
of the filter of IRIS, at 5 kHz the width of its band, and at 160 Hz both;
[the St. Nicholas test](https://github.com/jmrplens/phonometry/blob/main/tests/room/test_rir_stnicholas_oracle.py)
names the cause of each value of the seven positions that lies beyond one
JND. Two independent implementations agreeing on every energy
ratio and every reverberation time of decays this long, and differing in the
centre time and the early decay by what their band filters are, is as strong
a statement as the parameters' definitions allow. The
[conformance report](../../CONFORMANCE.md) holds these comparisons under
"Measured room impulse responses", for the chapel, BRAS, the ACE corpus and
the Detmold stage: how many cells each compares, how many lie within one JND,
and which do not. The three positions of the gallery of the chapel, whose direct
sound the balustrade screens, are compared from the start IRIS took, up to 19 ms
after the one `room_parameters` finds: passed as `onset_time_s`, it gives $C_{80}$
within one JND in the 126 cells of the seven positions, and from its own start
the library gives it in 106.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/room_parameters_chapel_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/room_parameters_chapel.svg" alt="ISO 3382 per-band parameters of the St. Nicholas Chapel in one-third octaves from 100 Hz to 5 kHz: EDT, T20 and T30 bars falling from about 4.7 s to 1.5 s, each topped by an open marker at the value the deposit publishes, over a second panel where the computed C50 and C80 curves follow the published values within a decibel in every band" width="92%"></picture>

*The chapel through the result's own `.plot()`, with the deposit's published
row drawn over it as open markers. The bars and the curves are what
`room_parameters` computes from the impulse response alone; the markers are
the authors' numbers, within one just noticeable difference of the lines in
every band and of the bars in every band but the three EDT ones the text
above names.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np

# `chapel`, `published` and `bands` come from the snippet above.
# One line: the result draws its own bars and curves; the published row goes on top.
ax_times, ax_clarity = chapel.plot()
x = np.arange(len(bands))
for offset, name in [(-0.27, "EDT"), (0.0, "T20"), (0.27, "T30")]:
    ax_times.plot(x + offset, published[name], "o", mfc="none", color="k",
                  label="Published" if name == "EDT" else None)
for name in ["C50", "C80"]:
    ax_clarity.plot(x, published[name], "o", mfc="none", label=f"{name} published")
ax_times.legend()
ax_clarity.legend()
plt.show()

# By hand: the decay times as bars and the clarities as lines, the published
# row as open markers over them, from the result's fields.
fig, (top, bottom) = plt.subplots(2, 1, sharex=True)
for offset, name, values in [(-0.27, "EDT", chapel.edt), (0.0, "T20", chapel.t20),
                             (0.27, "T30", chapel.t30)]:
    top.bar(x + offset, values, width=0.27, label=name)
    top.plot(x + offset, published[name], "o", mfc="none", color="k")
for name, values in [("C50", chapel.c50), ("C80", chapel.c80)]:
    line, = bottom.plot(x, values, "o-", label=name)
    bottom.plot(x, published[name], "o", mfc="none", color=line.get_color())
bottom.set_xticks(x, [str(band) for band in bands], rotation=45)
bottom.set_xlabel("Frequency [Hz]")
top.set_ylabel("Decay time [s]")
bottom.set_ylabel("Clarity [dB]")
top.legend()
bottom.legend()
plt.show()
```

</details>

### ISO 3382 report (`.report()`)

`RoomAcousticsResult.report(path)` renders a one-page PDF fiche laid out like a
room-acoustics measurement report (a performance space per ISO 3382-1:2009 or
an ordinary room per ISO 3382-2:2008, both evaluated by the integrated
impulse-response method): a standard-basis line that states the evaluation
method ISO 3382-2 clause 9.2 k) asks for (the analysis technique with its
$B\,T$ limit and the least-squares fit), an optional metadata header
block, the full-width per-band parameter table ($T_{20}$, $T_{30}$, EDT,
$C_{50}$, $C_{80}$, $D_{50}$, $T_\mathrm{S}$, and the non-linearity $\xi$ of
$T_{20}$ and $T_{30}$), where a value that fails its flag carries a letter
that a footnote explains (a: not enough decay range; b: band too narrow
for the decay) and the last column, R, gives the decay range of the band, with
a ≥ sign where the record ends before the band is seen to meet its noise, above the result's own
per-band decay-time plot (`.plot()`), the boxed mid-frequency reverberation time
$T_\text{mid}$ (the mean of the 500 Hz and 1000 Hz octave $T_{30}$, the
customary room descriptor) with the mid-frequency EDT alongside, and a footer
with the fixed disclaimer. ISO 3382-1/-2 are **characterisation** standards
with no intrinsic pass/fail, so a verdict row appears only when a target
reverberation time is supplied through the metadata's `requirement` field
(`ReportMetadata(requirement=...)`, read as the maximum acceptable value of
whichever descriptor the box carries, the usual form of a classroom or
open-plan limit). A broadband result has no 500 Hz / 1000 Hz octaves to
average, so its box and verdict fall back to the plain broadband $T_{30}$ with
no "500-1000 Hz" claim, and so do a band range that misses those two octaves
and one that reaches them with a non-evaluable $T_{30}$ in either, which fall
back to the first band whose $T_{30}$ could be evaluated. It uses the same
`ReportMetadata` container and rendering engine as the [ISO 11654 absorption
fiche](../../materials/absorbers/absorption-measurement.md#iso-11654-report-report);
the room-specific fields `room_volume`, `n_source_positions` and
`n_receiver_positions` populate the header (ISO 3382 requires the room volume and
the number of source and microphone positions to be reported), alongside
`test_room` (the room name), `specimen` (the room description and occupancy
state), `area`, `instrumentation`, `temperature_c`,
`relative_humidity_percent`, `static_pressure_kpa`, `measurement_standard`,
`test_date`, `laboratory`, `operator`, `report_id` and `notes`. Passing
`metadata=None` produces a bare characterisation fiche. Rendering needs
reportlab and, for the figure the fiche embeds, matplotlib (`pip install
"phonometry[report,plot]"`); only `engine="reportlab"` is supported. The fiche
renders in English by default; pass `language="es"` for a Spanish fiche
(translated fixed strings and a comma decimal separator).

```python
from phonometry import room, ReportMetadata

result = room.room_parameters(ir, fs)   # octave bands 125 Hz - 4 kHz
result.report(
    "room_fiche.pdf",
    metadata=ReportMetadata(
        # The room condition clause 9.2 e) asks for: furnishing state and the
        # number of persons present (clause 4.1 allows at most two to stand in
        # for the unoccupied state).
        specimen="Small auditorium, fully furnished, unoccupied (1 operator present)",
        test_room="Auditorium A",
        room_volume=2830.0, area=340.0,
        n_source_positions=2, n_receiver_positions=8,
        # Clause 9.2 i) requires the accuracy grade to be stated.
        measurement_standard="ISO 3382-2 (engineering grade)",
        temperature_c=21.0, relative_humidity_percent=45.0,
        laboratory="Phonometry Reference Laboratory",
        notes="16 source-microphone combinations, 2 decays each; "
              "positions and heights on the attached scaled plan",
        requirement=1.3,           # adds a verdict against a target T_mid
    ),
)                                  # T_mid + the per-band parameter table
```

Three of those entries are there because ISO 3382-2 clause 9.2 asks for them and
the fiche has no dedicated field for any of them. Clause 9.2 i) requires the
**degree of precision** (survey, engineering or precision), so it belongs in
`measurement_standard` rather than being left implied. Clause 9.2 e) requires
the **condition of the room**, furnishing and the number of persons present, and
clause 4.1 fixes what "unoccupied" may mean: no people, or at most two allowed
to stand in for the unoccupied state unless otherwise specified; that goes in
`specimen`. And clause 9.2 c) and i) together require a **scaled sketch plan**
carrying the source and microphone positions with their heights, which the fiche
does not draw: produce it alongside and reference it, as `notes` does here.
Clause 9.2 f) adds the temperature and relative humidity for the precision
method only, which the climate fields already carry.

The example fiche is regenerated with `make reports` and kept rendered in the
repository; click the preview to open the PDF.

[![ISO 3382 room acoustic parameters example report (PDF): One-page room-acoustics fiche: a metadata header (client, room, description, room volume, floor area, source and microphone positions, instrumentation, temperature, humidity and pressure), the octave-band parameter table (T20 and T30, each beside the non-linearity ξ of its fit in parts per thousand, then EDT, C50, C80, D50 and Ts, from 125 Hz to 4 kHz) above the per-band decay-time bar plot, the boxed mid-frequency reverberation time T_mid = 1.15 s with the mid-frequency EDT alongside, a PASS verdict against the 1.3 s target, and a note of the method: the time-reversal technique, the evaluation ranges, the start of the direct sound and the windows cut before filtering.](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso3382_room_acoustics_example.webp)](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iso3382_room_acoustics_example.pdf)

Room acoustic parameters fiche (RoomAcousticsResult.report), T_mid and the per-band table.

With the parameters in hand, the two neighbouring links in the chain are the
acquisition that produced the impulse response
([Measuring the Room Impulse Response](room-impulse-response.md))
and, for an open-plan floor rather than a closed room, the ISO 3382-3 line of
workstations
([Open-Plan Office Acoustics](open-plan-acoustics.md)).

## What this guide covers

- **Covered.** ISO 3382-1:2009 (clause 5.3.3 backward integration, the time-windowing of
  A.3.4 and the Annex A parameter formulae) and ISO 3382-2:2008 (Clause 6, the
  limits of clause 7.3 and the indicators of Annex B), computed by
  `room.room_parameters`/`room.decay_curve`: EDT, T20, T30, C50, C80, D50, Ts,
  the per-band validity flags, the curvature and the non-linearity, with the
  time-reversal technique of the ISO 3382-2 §7.3 NOTE by default; any other
  evaluation range through `room.decay_time`; and the one-page ISO 3382 fiche
  through `.report()`.

- **Not covered.** ISO 3382-1 Annex A also defines the sound strength $G$, the lateral
  fractions and the interaural cross-correlation, and Annex C the stage
  support; this guide covers only the reverberance and clarity family named
  above (EDT, T20, T30, C50, C80, D50, Ts), and those have guides of their own,
  [Sound Strength G](sound-strength.md),
  [Spatial Impression](spatial-impression.md) and
  [Stage Support and Uncertainty](stage-and-uncertainty.md). The acquisition
  of the impulse response (ISO 18233) and the open-plan quantities (ISO 3382-3)
  have guides of their own, [Measuring the Room Impulse
  Response](room-impulse-response.md) and [Open-Plan
  Office Acoustics](open-plan-acoustics.md). The ISO
  354 reverberation-room absorption that consumes the measured $T_1$/$T_2$ pair
  lives in [Sound Absorption Measurement and
  Rating](../../materials/absorbers/absorption-measurement.md).

## See also

- [Measuring the Room Impulse Response](room-impulse-response.md):
  the ISO 18233 acquisition of the IR this page analyses.
- [Open-Plan Office Acoustics (ISO 3382-3)](open-plan-acoustics.md):
  the speech-privacy quantities of open-plan offices.
- [Sound Absorption Measurement and Rating](../../materials/absorbers/absorption-measurement.md):
  the ISO 354 reverberation-room absorption measurement that consumes the
  reverberation times `room_parameters` returns, and its ISO 11654 rating.
- [Field](../insulation/insulation-field.md),
  [laboratory](../insulation/insulation-lab.md) and
  [predicted](../design/insulation-prediction.md) sound insulation: field,
  laboratory and predicted sound insulation between spaces, and its measurement uncertainty.
- [Sound Power](../../devices/emission/sound-power.md): the $L_W$ methods that consume the
  ISO 354 absorption area (the ISO 3744 $K_2$ and the ISO 3741 absorption term).
- [Loudness](../../perception/psychoacoustics/loudness.md) and
  [Sound Quality Metrics](../../perception/psychoacoustics/sound-quality.md): loudness, sharpness and the other
  perception metrics of what the room delivers.
- [Filter Banks](../../signals/filters/filter-banks.md): the IEC 61260 fractional-octave filters
  used for band decay curves and insulation spectra.
- [Theory](../../reference/theory/rooms-buildings.md): Schroeder integration, regression windows and the
  reference-curve derivation.
- [Conformance report](../../CONFORMANCE.md): the closed-form decays and parameter
  definitions the ISO 3382 implementations are validated against.
- API reference: [`room.acoustics`](https://phonometry.dev/reference/api/rooms/acoustics/).
- Theory: [Impulse response and room-acoustic parameters](../../reference/theory/rooms-buildings.md#impulse-response-and-room-acoustic-parameters-iso-18233-iso-3382-1-2-3): the decay model behind T20, T30 and EDT and the energy ratios the clarity and definition parameters are built from.

## Quick answers

### How are EDT, T20 and T30 defined?

Each band of the impulse response is turned into a decay curve by Schroeder backward integration of the squared IR, and a least-squares line fitted over an evaluation range is extrapolated to a full 60 dB drop, $T = -60/\text{slope}$ (ISO 3382-1/2): EDT over 0 to −10 dB (perceived reverberance), T20 over −5 to −25 dB and T30 over −5 to −35 dB. `room.room_parameters` filters each band with the time-reversal technique of ISO 3382-2 7.3, reliable down to $B\,T > 4$.

### How much decay range do I need for a valid T20 or T30?

The decay curve must start 35 dB over the background noise of its band for T20 and 45 dB for T30 (ISO 3382-1 5.3.2), and `res.decay_range` is that level, measured on the response. `room_parameters` flags T20 and EDT valid from 35 dB and T30 from 45 dB, and asks more where the product of bandwidth and decay time is low: 45.4 dB, 37.2 dB and 51.4 dB in the 100 Hz one-third octave with a decay of 1 s. Where the record ends before the band is seen to meet its noise, the range is a lower bound and `res.decay_range_is_lower_bound` is true: a bound where the record ends within the decay, and an estimate of few values, which can read high, where it ends just past the point at which the band meets its noise. The noise floor is estimated from the last tenth of the record, so the recording should contain the background after the decay.

### Is an EDT that is not flagged valid wrong?

It depends on why. Besides the value, `edt_valid` asks that the decay curve start 35 dB over the background noise, the level ISO 3382-1 5.3.2 asks of a decay curve, and that the bandwidth times six times `res.early_decay_span` exceed 16. Where that product is not exceeded the band filter cannot follow the first 10 dB and the value is not the room's. Where it is over three times the `res.t20` of its band, or over twice one valid by itself and `res.nonlinearity_edt` is over 300 ‰, no straight line stands for the first 10 dB and the value is no decay time of the room either. Where only `res.early_decay_range` is short the value is often right: with 30 dB to 35 dB, 99 of 100 EDT of measured responses with noise added were within 5 % of the value without the noise in bands whose product of bandwidth and EDT is 120 or more, and 89 of 100 under that product; with 25 dB to 30 dB, 94 and 72 of 100. Report such a value with its range, and not as measured to ISO 3382-1.

### How short a reverberation time can a band resolve?

ISO 3382-2 7.3 bounds it with the product of the bandwidth $B$ and the reverberation time $T$: $B\,T > 16$ for the forward analysis and $B\,T > 4$ with the time-reversal technique, which `room_parameters` uses by default. The 125 Hz octave (89 Hz wide) resolves decays from 0.045 s and the 100 Hz one-third octave (23 Hz) from 0.17 s; on a damped mode at $B\,T$ = 4 the time-reversed T20 reads within 4 %, where the forward analysis reads it up to twice too long. The `t20_valid` and `t30_valid` flags apply the limit per band; `edt_valid` asks 16 of the bandwidth times six times the time the first 10 dB took.

## References

- **Hak, C. C. J. M., Wenmaekers, R. H. C., & van Luxemburg, L. C. J. (2012).** Measuring room impulse responses: Impact of the decay range on derived room acoustic parameters. *Acta Acustica united with Acustica*, *98*(6), 907-915. <https://doi.org/10.3813/aaa.918574>
  The study of how the decay range limits each derived parameter, behind the dynamic-range discussion of this page.
- **International Organization for Standardization. (2008).** [*Acoustics — Measurement of room acoustic parameters — Part 2: Reverberation time in ordinary rooms*](https://www.iso.org/standard/36201.html) (ISO 3382-2:2008).
  The accuracy grades, the limits of clause 7.3 on what a band can resolve and the non-linearity indicators of Annex B; its position rules are applied in the room-impulse-response guide.
- **International Organization for Standardization. (2009).** [*Acoustics — Measurement of room acoustic parameters — Part 1: Performance spaces*](https://www.iso.org/standard/40979.html) (ISO 3382-1:2009).
  The parameter definitions and just-noticeable differences behind the decay analysis.
- **Kuttruff, H. (2016).** *Room acoustics* (6th ed.). CRC Press. <https://doi.org/10.1201/9781315372150>
  The reference monograph behind this page: the statistical theory of decaying sound fields, the Schroeder frequency and the perceptual room parameters of this page.
- **Lundeby, A., Vigran, T. E., Bietz, H., & Vorländer, M. (1995).** Uncertainties of measurements in room acoustics. *Acta Acustica united with Acustica*, *81*(4), 344-355.
  The iteration of the point where a decay meets its noise that this page follows, for the background a decay meets and for the line of a decay of two slopes.
- **Schroeder, M. R. (1965).** New method of measuring reverberation time. *The Journal of the Acoustical Society of America*, *37*(3), 409-412. <https://doi.org/10.1121/1.1909343>
  The backward-integration method that turns the squared impulse response into the smooth decay curve of this page.
- **Zerwas, M., & Kayku, S. (2026).** [*Room acoustic measurement and decay analysis data of the St. Nicholas Chapel, Aachen Cathedral*](https://zenodo.org/records/20428705) \[Data set\]. Zenodo. <https://doi.org/10.5281/zenodo.20428705>
  The measured chapel of the worked case: the impulse response of source 1 and receiver 1, whose omnidirectional channel the repository keeps, and the per-band parameters its authors published.
