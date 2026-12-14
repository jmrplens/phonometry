<!-- Written by `make llms` from site/src/content/docs/environment/propagation/barrier-reflection.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/environment/propagation/barrier-reflection/

# Sound reflection of a noise barrier in situ

A road noise barrier is declared by its absorption, and EN 1793-1 measures that
in a reverberation room: a sample lying on the floor, sound arriving from every
direction, and a product that is not the one standing beside the road. EN
1793-5 measures the same property where the barrier stands, in the direct
sound field of a loudspeaker in front of it, and calls it the **sound
reflection index** $RI$: in each one-third octave band, the energy the device
sends back as a fraction of what reaches it. This page covers
`phonometry.environment.propagation.barrier_reflection`, which takes the
impulse responses of the measurement to the index, the single number
$DL_{RI}$ and the limits the size of the sample puts on both.

## 1. The set-up

The loudspeaker faces the device at half its height, its front panel
$d_S$ = 1.50 m from the **reference plane**, the plane that touches the most
protruding parts of the device. Between them stands a vertical grid of nine
microphones, 3 by 3 and 0.40 m apart, its centre (microphone 5) 0.25 m from the
plane and so 1.25 m from the loudspeaker. The microphones are numbered as the
loudspeaker sees them: 1 to 3 along the top row, 7 to 9 along the bottom.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_barrier_reflection_setup_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_barrier_reflection_setup.svg" alt="Three views of the EN 1793-5 set-up and a list of what it records. First, a side view to scale of a 4 m device: the loudspeaker on a stand at half the height of the device, its front panel 1.50 m from the reference plane, the measurement grid 0.25 m from the plane with one microphone of each row drawn, the direct sound running 1.25 m to microphone 5, the reflection running 1.75 m, and two dashed unwanted arrivals, one diffracted over the top edge down to the top row and one reflected by the ground up to the bottom row. Second, the 4 m by 4 m sample as the loudspeaker sees it: nine microphones 0.40 m apart, numbered 1 to 3 on the top row and 7 to 9 on the bottom, microphones 1 to 6 marked as used in every band and 7 to 9 only from the 200 Hz band up, all inside the dashed circle of the sampled area of microphone 5, 1.96 m in radius. Third, the free-field record: the same loudspeaker and grid, still 1.25 m apart, turned away from every object and from the ground. The list names five records with their clauses: the directivity of the loudspeaker, nine impulse responses in front of the device for each grid position, nine more in the free field, the check with a reflecting plate and the gain check." width="100%"></picture>

*Half the height puts the loudspeaker as far from the ground as from the top
edge, and the two dashed arrivals are what the rest of the page keeps coming
back to: they are why the bottom row is left out below 200 Hz (section 4) and
why a lower device cannot be measured as far down (section 5).*

Each microphone hears the direct sound and, a little over a millisecond later,
the reflection. The reflection has travelled further, 1.75 m against 1.25 m at
microphone 5, and has spread over a larger sphere; Formula (2) puts that back
with $C_{\mathrm{geo},k} = (d_{\mathrm{r},k}/d_{\mathrm{i},k})^2$, which Table 2 prints for every
microphone:

```python
from phonometry import environment

paths = environment.reflection_grid_paths_m()
print(paths[4])        # [1.25 1.75]: direct and specular path at microphone 5, m
print(environment.geometric_divergence_corrections().round(2))
# [1.8  1.87 1.8  1.87 1.96 1.87 1.8  1.87 1.8 ]
```

Whether the grid really stands where it should is checked with a reflecting
plate on the reference plane (5.6.2.6): the delay between the direct and the
reflected sound at each microphone, times the speed of sound, has to be within
25 mm of the path difference of Table 3. The same check against a plate 0.25 m
behind microphone 5 (`check="relative"`, 5.6.2.5) compares the direct arrivals
at the eight outer microphones with the one at the centre.

```python
import numpy as np

c = 343.2                                         # m/s at 20 degC
# Direct-to-reflected delays read at the nine microphones, in seconds.
delays = np.array([0.467, 0.483, 0.470, 0.483, 0.502,
                   0.483, 0.440, 0.483, 0.467]) / c
check = environment.check_reflection_grid_position(delays, speed_of_sound=c)
print(check.passes)                               # False
print((check.deviations_m * 1e3).round())         # microphone 7 is 27 mm short
```

The verdict is `passes`; the object refuses to stand in for it in an `if`, so a
check is never read as a pass by accident.

### The order of the work (5.10)

The standard lists the measurement step by step, and its steps a to j are the
ones made in the field. In the same order:

1. **The conditions (5.7).** The surface of the sample is dry, and its pores
   are verified dry if it has a significant void content; its temperature is
   between 0 °C and 70 °C, the air between 0 °C and 40 °C, and the wind at the
   microphones does not exceed 5 m/s. Outside them the measurement is not
   made.
2. **The equipment in place (5.6).** The loudspeaker has a single driver, no
   port and no crossover (5.4.2), and the microphones are at least type 2 of
   EN 61672-1 and no larger than half an inch (5.4.1). Loudspeaker and grid
   take the reference positions of the diagram, with microphone 5 at the same
   distance from the posts on either side (5.6.2.2). A device that is not flat
   is measured at three positions, A, B and C, with microphone 5 in front of
   its most protruding part, midway, and in front of its least protruding
   part; one that is flat but not homogeneous at two positions or more, with
   microphone 5 in front of a different material at each; either way within
   one period of its pattern (5.6.2.3), and at four positions or more when the
   pattern runs in two directions (5.6.2.4). The loudspeaker and the grid move
   together.
3. **The positions checked (5.6.2.5, 5.6.2.6).** These are the two checks of
   the snippet above, with a flat reflecting plate of at least 1.60 m by
   1.60 m. The second one takes time on site, and 5.6.2.6 lets a rig built to
   guarantee the positions do without it; the report shows pictures of the
   set-up.
4. **The sampled area clear (5.6.1, 5.6.3).** The radius of Formula (8) is
   computed, and nothing else that reflects stands inside it or nearer the
   microphone than that radius: safety rails, fences, rocks, parked cars. If
   something does, the measurement is not made.
5. **The test signal (5.4.3, 5.5.2).** It is deterministic and exactly
   repeatable, and the microphones are sampled at 44 kHz or more.
6. **The records in front of the device.** Nine impulse responses for each
   grid position, averaged further or taken again while the background noise
   leaves the effective signal-to-noise ratio at 10 dB or less (5.5.3).
7. **The free-field records.** One for each microphone position, with the rig
   turned towards free space and its geometry kept (3.16, 5.6.2.2).

Steps k to r are the processing of sections 2 to 6. Two records stand outside
the list: the directivity of the loudspeaker, measured once per loudspeaker
(5.2), and the gain check of section 4, made at least once for each grid
position (5.5.1). NOTE 2 of 5.6.2.3 gives the reason to be quick: with
multichannel equipment the nine records of a grid and their free-field
counterparts are typically taken within 20 minutes, so the temperature, and
with it the time of flight, has no time to drift between the two.

## 2. Taking the direct sound out

In front of the device the direct sound and the reflection overlap: a
loudspeaker's impulse response lasts up to 3 ms (5.4.2) and the reflection
arrives about 1.5 ms after the direct sound. The free-field record, taken with
the loudspeaker and the grid turned away from everything, the ground included,
*is* the direct sound. **Signal subtraction** (5.5.4) removes it: the
free-field record is shifted in steps of a fiftieth of a sample, within two
samples either way, by a phase ramp over its own transform; the shift that
best fits the 50 samples around the main peak is kept; the record is scaled so
the two peaks are equal and subtracted. What is left is the reflection, and the
**reduction factor** $R_\mathrm{sub}$ of Formula (6) measures how much of the direct
sound went with it: the energy within 0.5 ms of the peak before, over the
energy there after. Below 10 dB the standard reads the subtraction as
imperfect, and so does `subtract_direct_sound`, with a
`BarrierReflectionWarning`.

The records below stand in for a measurement at 48 kHz: a loudspeaker pulse at
2.5 kHz, a reflection of 0.35 of the incident amplitude with its top end
smoothed, and free-field records taken with the grid 3 µs further away, which
is what moving the equipment does.

```python
fs = 48000.0
t = np.arange(4800) / fs                          # 100 ms records

def pulse(delay_s):
    """A loudspeaker's short impulse response, arriving after delay_s."""
    tau = t - delay_s
    return np.exp(-0.5 * (tau / 60e-6) ** 2) * np.cos(2 * np.pi * 2500.0 * tau)

smooth = np.hanning(9) / np.hanning(9).sum()
free = np.empty((9, t.size))
front = np.empty((9, t.size))
for k, (direct_m, reflected_m) in enumerate(environment.reflection_grid_paths_m()):
    free[k] = pulse(0.01 + direct_m / c + 3e-6) / direct_m
    reflection = np.convolve(pulse(0.01 + reflected_m / c), smooth, mode="same")
    front[k] = pulse(0.01 + direct_m / c) / direct_m + 0.35 * reflection / reflected_m

sub = environment.subtract_direct_sound(front[4], free[4], fs)
print(round(sub.shift_samples, 2), round(sub.reduction))   # -0.14 57
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_direct_sound_subtraction_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_direct_sound_subtraction.svg" alt="The impulse response at microphone 5 from one millisecond before to three milliseconds after the direct sound: the record in front of the device as a wide grey line with the direct peak at zero and the reflection at about 1.45 ms, the free-field record aligned onto it and scaled as a dashed orange line lying on the direct peak, and what is left after the subtraction as a blue line, flat around zero where the direct sound was and carrying the whole reflection. A green band marks the interval from minus 0.5 to plus 0.5 ms where the reduction factor is measured, and the title gives R sub of 56.6 dB." width="92%"></picture>

*The direct sound goes and the reflection stays: the subtraction found the
0.14 sample shift and left 57 dB less of the direct sound behind.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt

sub.plot()
plt.show()
```

</details>

NOTE 1 of 5.5.4 matters here: the shifted and scaled free-field record serves
the subtraction and nothing else. The index is computed from the original one,
which the result keeps apart as `aligned_free_field` only so it can be drawn.

## 3. The Adrienne window

Each component is cut out with the **Adrienne temporal window** of 5.5.5: a
0.5 ms left half of a four-term Blackman-Harris window, a flat part, and a right
half whose length is 3/7 of the flat part. The standard window is 7.9 ms long
(0.5 + 5.18 + 2.22 ms); the one that processes all nine microphones from
200 Hz upward is 6.0 ms (0.5 + 3.85 + 1.65 ms); the gain check of 5.5.1 uses
1.3 ms (0.5 + 0.56 + 0.24 ms), short enough to end before the reflection
reaches the corner microphones. The **marker point** where the flat part
begins sits 0.2 ms before the peak of the component (5.5.6); for the reflection
the peak is placed by geometry, the direct peak plus $(d_{\mathrm{r},k} - d_{\mathrm{i},k})/c$,
which is what makes the reference plane the conventional reflection plane of a
device that is not flat.

```python
window = environment.adrienne_reflection_window(fs, window_length_s=environment.ADRIENNE_SHORT_LENGTH_S)
print(window.size)                                        # 288 samples at 48 kHz
print(round(environment.adrienne_low_frequency_limit(7.9e-3), 1))   # 162.5 Hz
```

The edges are Formula (7) sampled as printed, each a half of a full
Blackman-Harris window twice its own length. Table 1 calls $T_\mathrm{W,BH}$ the length
of the trailing edge, which read into Formula (7) would draw a whole bell
where the edge should fall; the [errata
registry](https://phonometry.dev/reference/errata/en-1793/#en-1793-52016-table-1-against-formula-7-what-twbh-is-the-length-of) records it. The second line is the
window's low frequency limit, the subject of section 5.

## 4. The index, band by band

Formula (1) averages, over the microphones, the ratio of the reflected to the
incident energy in each band, with three corrections; the gain factor divides
here, as the library computes it (see below):

$$
RI_j = \frac{1}{n_j} \sum_{k=1}^{n_j}
\frac{\int_{\Delta f_j} |F[h_{\mathrm{r},k}(t)\, w_{\mathrm{r},k}(t)]|^2\, df}
     {\int_{\Delta f_j} |F[h_{\mathrm{i},k}(t)\, w_{\mathrm{i},k}(t)]|^2\, df}
\; \frac{C_{\mathrm{geo},k}\, C_{\mathrm{dir},k}(\Delta f_j)}{C_{\mathrm{gain},k}(\Delta f_g)}
$$

- $C_{\mathrm{geo},k}$ is the divergence of section 1.
- $C_{\mathrm{dir},k}$ puts back the **directivity of the loudspeaker**: the reflection
  left it towards the specular point, at another angle than the direct sound.
  It is measured once per loudspeaker (Formula (3)), in free field, at the
  microphone position and on the specular path at the same distance, and
  `source_directivity_corrections` turns the two sets of records into the
  `(9, 18)` array `reflection_index` takes. A report without it states "none",
  and so does leaving it out.
- $C_{\mathrm{gain},k}$ takes out a **change of gain** between the free-field and the
  in-front configurations. Formula (4) measures it as the in-front incident
  energy over the free-field one, with the 1.3 ms window over the bands of
  500 Hz to 2 kHz. The library **divides** by it. Formula (1) prints it as a
  multiplier, and since Formula (4) makes it the gain change itself, a
  multiplier would square the change instead of removing it; the [errata
  registry](https://phonometry.dev/reference/errata/en-1793/#en-1793-52016-formula-1-against-formula-4-a-gain-factor-that-multiplies) records the case. Above 20 % the
  standard reads the change as a sign the settings moved, and the function
  warns.

In the bands of 100 Hz, 125 Hz and 160 Hz the average is over microphones 1 to
6 with the 7.9 ms window, because the bottom row meets the ground reflection
first; from 200 Hz it is over all nine with the 6.0 ms window.

```python
result = environment.reflection_index(front, free, fs, speed_of_sound=c)
print(result.reflection_index.round(2))
# [0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.12 0.11 0.11
#  0.1  0.08 0.07 0.05]
print(result.rating.reported)                  # 9 dB from the 200 Hz band
print(result.gain_corrections[0, 4].round(3))  # 1.0: no gain changed

on_axis, specular = free, 0.95 * free          # a loudspeaker 5 % weaker off axis
directivity = environment.source_directivity_corrections(on_axis, specular, fs)
print(directivity[4, 10].round(3))             # 1.108 at 1 kHz
```

A reflection of 0.35 of the amplitude comes back as 0.12, its square, and
falls where the smoothing took the top end off. The result keeps
every microphone's index (`microphone_values`, `nan` where 5.5.5 leaves a
microphone out), every gain factor and every reduction factor, so a report can
state them. Several grid positions, those of 5.6.2.3 and 5.6.2.4 for a device
that is not flat or not homogeneous, go in as a `(positions, 9, N)` array and are
averaged over every microphone of every position. The records can also
arrive as the nine-channel `Signal` objects the reader returns, one per grid
position: the rate and the calibration come with them, and `fs` is left out.
The speed of sound has no default, because 5.5.6 and 5.7.3 ask for its value at
the temperature of the test.

## 5. How low a sample can be measured

The reflected window has to end before two unwanted arrivals reach the
microphone: the sound reflected by the **ground** in front of the device, and
the sound **diffracted by its edges** (5.5.7). A lower device brings both
earlier, allows a shorter window, and a shorter window reaches less far down.
The standard gives the result for a device longer than it is high only as the
three curves of Figure 14, without the formula behind them.
`reflection_low_frequency_limit` computes it by the construction of the
method's authors (Garai and Guidorzi, 2000): the window's flat part and
trailing edge last exactly the delay between the reflection and the first
unwanted component, and its limit is the first notch in the spectrum of that
window, 162.5 Hz for the 7.9 ms one, which the paper gives as about 160 Hz.

The whole chain can be watched. Below, a vertical section through the
loudspeaker and microphone 5, in front of a 4 m sample and of a 2.5 m one: the
pulse leaves the loudspeaker, comes back from the face of the sample and is
followed by what the window has to shut out. Beside each section the record at
the microphone fills in as the field advances, with the free-field record
subtracted from it and the window `reflection_low_frequency_limit` gives that
sample laid over what is left.

**Video:** [The EN 1793-5 pulse in front of a 4 m and a 2.5 m sample (2D FDTD)](https://raw.githubusercontent.com/jmrplens/phonometry-assets/a6e56d3504d9485e4e0402fa87ad71260ed8d924/images/anim_fdtd_barrier_reflection.webm): A 2D FDTD simulation of the EN 1793-5 measurement in a vertical section through the loudspeaker and microphone 5, in front of a rigid sample 4 metres high and of one 2.5 metres high, both on rigid ground. A short pulse leaves the loudspeaker, passes the microphone, comes back from the face of the sample and is followed by the reflection from the ground and the diffraction by the top edge. Beside each section, the record at the microphone fills in, the free-field record is subtracted from it, and the Adrienne window is drawn over the reflection. In front of the 4 metre sample the window is 7.7 milliseconds long and closes before the ground reflection, which arrives 12.3 milliseconds after the pulse left; its low frequency limit is 167 hertz. In front of the 2.5 metre sample the ground reflection arrives at 8.2 milliseconds, the window is 3.6 milliseconds long and the limit is 376 hertz.

*What the window keeps and what it shuts out. Each record holds the direct
sound, the reflection 1.5 ms behind it and then, after a silence that only the
height of the sample sets, the unwanted arrivals: the reflection from the
ground, the same path bounced once more off the sample, and the diffraction by
the top edge, which reaches microphone 5 at about a twentieth of the direct
peak. With the free-field record subtracted (5.5.4) nothing is left ahead of
the reflection; the window opens with its marker point 0.2 ms before the
geometric peak (5.5.6) and closes before the ground reflection arrives. It is
7.7 ms long in front of the 4 m sample and 3.6 ms in front of the 2.5 m one,
and that takes the low frequency limit of microphone 5 from 167 Hz to 376 Hz
(at 340 m/s). Three limits of the picture: it is a section, so it has the
ground and the top edge but no side edges, which only arrive first at a sample
narrower than it is high (`device_length_m`), and its fronts spread as
cylinders, so the arrival times are those of the set-up but the amplitudes are
not; the ground and the sample are rigid, so the face sends back everything,
where a real device sends back the fraction the index measures; and the pulse
lasts under a millisecond, so the arrivals stand apart, where a loudspeaker's
3 ms would overlap. The subtraction is exact here because the two runs are the
same pulse on the same grid; in the field it takes the alignment of section 2.*

```python
limit = environment.reflection_low_frequency_limit(3.5, speed_of_sound=c)
print(limit.low_frequency_limit_hz.round())
# [220. 217. 220. 211. 208. 211. 265. 262. 265.]
print(limit.limiting_component[1], limit.limiting_component[7])   # top edge ground
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_limit_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_limit.svg" alt="Bars of the low frequency limit at each of the nine microphones of the grid in front of a 3.5 m barrier: about 220 Hz for microphones 1 to 3, coloured as limited by the top edge, about 210 Hz for microphones 4 to 6 and about 265 Hz for microphones 7 to 9, both coloured as limited by the ground reflection." width="92%"></picture>

*In this construction the top edge cuts the top row short and the ground the
bottom row, so the middle row reaches lowest; Figure 14 of the standard gives
microphone 2 the lowest limit (compared below).*

<details>
<summary>Show the code for this figure</summary>

```python
limit.plot()
plt.show()
```

</details>

Against what the standard prints, the construction agrees at the centre of
the grid and not at its top and bottom rows:

| 4 m sample, 340 m/s | 5.5.7 text | Figure 14 | This construction |
| :--- | ---: | ---: | ---: |
| Microphone 2 | about 160 Hz | 160 Hz | 176 Hz (top edge) |
| Microphone 5 | about 170 Hz | 170 Hz | 167 Hz (ground) |
| Microphone 8 | about 220 Hz | 220 Hz | 201 Hz (ground) |

The Figure 14 column is read off the printed curves, to about 1 %.
Microphone 5 follows its curve within 5 % from 2.75 m up, and is 5.5 % below it
at 2.5 m. At microphone 2 the top edge, which 5.5.7 names as a component to
keep out, arrives before the ground reflection and puts the limit about 3 % to
10 % above the curve at every height; at microphone 8 the limit is a third
below the curve at 2.5 m, 6 % below at 4.5 m and 3 % or less from 6 m up,
below it throughout. Neither outer curve comes out of the ground reflection, the top
edge or any mix of them at the heights of the grid, so the figure could not be
rebuilt. For the 3.5 m barrier of 5.8 the highest limit comes out at 265 Hz
where the standard states 300 Hz. The limit is therefore reported, not
used to pick a band: **the lowest reliable band** $m$ of the single number
is the caller's, and the two examples the standard gives for choosing it read
a limit against the bands in opposite directions (the 4 m sample keeps its
200 Hz band with a limit of 220 Hz, the 3.5 m barrier loses its 315 Hz band
with a limit of 300 Hz), which the errata registry also records.

The side edges come in with `device_length_m`, for a sample narrower than it
is high. `reflection_sampled_area_radius_m` gives the other size that matters,
the radius around the point of incidence that must stay free of reflecting
objects (Formula (8)): 1.96 m for the 7.9 ms window at 340 m/s, the value of
NOTE 1 of 5.6.1.

## 6. The single number, and Annex B

The index is weighted by the normalised traffic noise spectrum of EN 1793-3,
from the lowest reliable band $m$ up (Formula (12)):

$$
DL_{RI} = -10 \lg\left[
\frac{\sum_{i=m}^{18} RI_i\, 10^{0.1 L_i}}
     {\sum_{i=m}^{18} 10^{0.1 L_i}} \right]
$$

It is reported to the nearest integer and carries no category ladder. For the
qualification sample of 4 m by 4 m the lowest band is 200 Hz, the default; a
smaller device reports its range with the number, `DL_RI (400 - 5 000 Hz)` for
the 3.5 m barrier of 5.8. The clause copies the 0.99 limit on the ratio from EN
1793-1, where it keeps a logarithm defined; here a device reflecting more than
it receives would simply rate below zero, but the limit is applied as printed,
with a warning.

Annex B reports a 4 m absorptive barrier measured at twelve grid positions,
each position one column of "particular values", and the declared index as their
mean. `reflection_index_from_positions` recomputes it:

```python
table_b1 = [   # EN 1793-5 Table B.1: twelve grid positions per band
    [0.59, 0.62, 0.57, 0.55, 0.58, 0.59, 0.57, 0.57, 0.51, 0.61, 0.61, 0.62],
    [0.60, 0.62, 0.58, 0.54, 0.57, 0.58, 0.58, 0.58, 0.51, 0.60, 0.59, 0.61],
    [0.63, 0.65, 0.60, 0.55, 0.57, 0.59, 0.60, 0.60, 0.53, 0.60, 0.57, 0.60],
    [0.38, 0.42, 0.31, 0.37, 0.37, 0.35, 0.37, 0.39, 0.31, 0.36, 0.31, 0.32],
    [0.43, 0.47, 0.35, 0.39, 0.39, 0.36, 0.42, 0.43, 0.35, 0.38, 0.34, 0.36],
    [0.43, 0.45, 0.34, 0.37, 0.37, 0.34, 0.37, 0.37, 0.33, 0.33, 0.33, 0.33],
    [0.34, 0.33, 0.26, 0.28, 0.30, 0.27, 0.22, 0.24, 0.22, 0.21, 0.25, 0.23],
    [0.15, 0.15, 0.12, 0.13, 0.15, 0.15, 0.07, 0.08, 0.08, 0.11, 0.12, 0.12],
    [0.05, 0.04, 0.04, 0.07, 0.05, 0.06, 0.06, 0.04, 0.04, 0.09, 0.05, 0.06],
    [0.07, 0.07, 0.06, 0.13, 0.08, 0.07, 0.17, 0.11, 0.09, 0.11, 0.09, 0.07],
    [0.11, 0.10, 0.09, 0.13, 0.11, 0.08, 0.17, 0.16, 0.10, 0.08, 0.07, 0.04],
    [0.11, 0.13, 0.10, 0.07, 0.11, 0.08, 0.10, 0.13, 0.09, 0.10, 0.09, 0.07],
    [0.39, 0.53, 0.16, 0.37, 0.28, 0.21, 0.30, 0.23, 0.18, 0.30, 0.35, 0.29],
    [0.19, 0.28, 0.10, 0.20, 0.15, 0.12, 0.16, 0.15, 0.08, 0.13, 0.17, 0.22],
    [0.15, 0.23, 0.21, 0.14, 0.13, 0.17, 0.15, 0.15, 0.16, 0.12, 0.15, 0.10],
    [0.31, 0.33, 0.27, 0.26, 0.23, 0.19, 0.18, 0.25, 0.18, 0.16, 0.23, 0.21],
    [0.39, 0.27, 0.22, 0.23, 0.26, 0.21, 0.28, 0.22, 0.18, 0.28, 0.21, 0.24],
    [0.55, 0.43, 0.25, 0.52, 0.53, 0.53, 0.40, 0.43, 0.23, 0.46, 0.36, 0.45],
]
annex_b = environment.reflection_index_from_positions(np.array(table_b1).T)
print(annex_b.reflection_index.round(2)[4:10])  # [0.39 0.36 0.26 0.12 0.05 0.09]
print(annex_b.rating.reported)                 # 8 dB, as printed under the table
print(round(annex_b.rating.rating, 2))         # 7.65 dB before rounding, see below

u = environment.reflection_index_expanded_uncertainty()  # Table A.1, high column, k = 1.96
print(round(u.rating_expanded_uncertainty_db, 2))                             # 1.59 dB, Table B.2
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_index_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_index.svg" alt="The sound reflection index of the Annex B barrier over the eighteen one-third octave bands from 100 Hz to 5 kHz: twelve light points per band for the twelve grid positions and a line through their average, near 0.58 in the three hatched bands below 200 Hz, falling from 0.39 at 250 Hz to 0.05 at 630 Hz, around 0.1 up to 1.25 kHz, a peak of 0.30 at 1.6 kHz and a rise to 0.43 at 5 kHz. The title gives DL RI of 8 dB from 200 Hz to 5 kHz." width="92%"></picture>

*Twelve positions along an absorptive barrier: little comes back between
500 Hz and 1.25 kHz, where the traffic spectrum weighs most, and the posts and
the perforated face show above.*

<details>
<summary>Show the code for this figure</summary>

```python
annex_b.plot()
plt.show()
```

</details>

Every one of the eighteen averages of Table B.1 comes out of its twelve
particular values: sixteen to the hundredth, and two, at 200 Hz and 2.5 kHz,
fall exactly on a half and are printed one down and one up, which is what
averages of unrounded particular values would give. Formula (12) on the
printed averages gives the 7.68 dB of Table B.2 before rounding. On the
particular values themselves, which is what `annex_b.rating.rating` holds, it
gives 7.65 dB: the 7.68 dB is Formula (12) on averages rounded to two
decimals, the resolution 5.11 reports the index to. Both round to the 8 dB
printed. The expanded uncertainty is the reproducibility of the
inter-laboratory test in Table A.1 times the coverage factor, 1.59 dB for the
single number; in seven bands Table B.2 prints a hundredth less than 1.96
times the $s_\mathrm{R}$ of Table A.1, as unrounded standard deviations would give. The
print does not say which values the example multiplied, and the library
multiplies the printed ones.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_uncertainty_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/barrier_reflection_uncertainty.svg" alt="Bars of the expanded uncertainty U j of the sound reflection index in each of the eighteen one-third octave bands from 100 Hz to 5 kHz, from the high column of Table A.1 with a coverage factor of 1.96: 0.63 at 100 Hz, 0.35 at 125 Hz, between 0.24 and 0.31 from 160 Hz to 2.5 kHz, then 0.33, 0.39 and 0.45 at 3.15, 4 and 5 kHz. The legend states the expanded uncertainty of DL RI, 1.59 dB." width="92%"></picture>

*The high column of Table A.1 times 1.96, band by band: the inter-laboratory
test agreed least at 100 Hz. The $U_j$ are in units of the index, which is a
ratio, and the 1.59 dB of $DL_{RI}$ is a level, so the legend states it rather
than the axis.*

<details>
<summary>Show the code for this figure</summary>

```python
u.plot()
plt.show()
```

</details>

## Relation to the other parts of EN 1793

The declaration of a road device ([Spherical ground effect and advanced
barriers](ground-barriers.md#3-what-the-product-declaration-says-en-1793))
carries $DL_\alpha$ from EN 1793-1 and $DL_R$ from EN 1793-2, both from a
laboratory. $DL_{RI}$ answers the question of $DL_\alpha$ again, in the direct
field beside the road rather than the diffuse field of a reverberation room,
on the product as built; the two do not convert into each other, and a
declaration that states both is stating two things. The three single numbers
share one function family and one result, `RoadDeviceRating`, whose `quantity`
says which it is.

## What this guide covers

- **Covered.** EN 1793-5:2016 from the impulse responses on: the geometry of the grid and
  Formula (2) (Table 2), the signal subtraction with its sub-sample alignment and
  the reduction factor of Formula (6) (5.5.4), the Adrienne window of 5.5.5 with
  Formula (7) and its placement (5.5.6), the sound reflection index of Formula
  (1) with the directivity correction of Formula (3) and the gain factor of
  Formula (4), the averages of 5.5.5 and 5.6.2.3 over microphones and grid
  positions, the single number $DL_{RI}$ of 5.8 with the EN 1793-3 spectrum, the
  sampled area of Formula (8), the two position checks of 5.6.2.5 and 5.6.2.6
  against Table 3, the expanded uncertainty from Table A.1, and the low
  frequency limit of 5.5.7 by the construction of Garai and Guidorzi. Tables 2
  and 3, NOTE 1 of 5.6.1, the three windows and the example of Annex B (Tables
  B.1 and B.2) are conformance checks.

- **Not covered.** Obtaining the impulse responses, by MLS or sweep and deconvolution (5.4.3),
  which is the [room impulse response](../../buildings/rooms/room-impulse-response.md)
  machinery; the anti-aliasing filter of 5.5.2 and the signal-to-noise ratio of
  5.5.3, which a laboratory states rather than computes; the meteorological and
  surface conditions of 5.7 and the order of the work of 5.10, which section 1
  lists and no function checks; and the far-field indicators of Annex C, which
  the standard leaves to the QUIESST reports. The low frequency limit follows Figure
  14 at microphone 5 and not at microphones 2 and 8, so it does not choose the
  lowest reliable band: that stays with the report.

## See also

- [Spherical ground effect and advanced barriers](ground-barriers.md): the declaration of a road device, $DL_\alpha$ and $DL_R$ over the same spectrum, and what a barrier does to a receiver behind it.
- [In-situ Road-Surface Absorption](../../materials/surfaces/road-absorption.md): ISO 13472-1, the same subtraction and Adrienne window pointed at a road surface.
- [Errata in EN 1793](https://phonometry.dev/reference/errata/en-1793/): the gain factor of Formula (1), Table B.2 and the other defects of EN 1793-5.
- API reference: [`environment.propagation.barrier_reflection`](https://phonometry.dev/reference/api/environment/barrier-reflection/).

## References

- **European Committee for Standardization. (1997).** *Road traffic noise reducing devices — Test method for determining the acoustic performance — Part 3: Normalized traffic noise spectrum* (EN 1793-3:1997).
  Table 1, the eighteen relative A-weighted one-third octave band levels DL_RI is weighted by. Read from the BS EN 1793-3:1998 edition.
- **European Committee for Standardization. (2016).** *Road traffic noise reducing devices — Test method for determining the acoustic performance — Part 5: Intrinsic characteristics — In situ values of sound reflection under direct sound field conditions* (EN 1793-5:2016).
  The implemented edition: the grid and its geometry (3.10 to 3.15, Tables 2 and 3), Formula (1) with the corrections of Formulas (2) to (4), the subtraction and Formula (6) of 5.5.4, the Adrienne window of 5.5.5 and Formula (7), its placement (5.5.6), the low frequency limit (5.5.7), the sampled area of Formula (8), the position checks of 5.6.2.5 and 5.6.2.6, DL_RI (5.8), Table A.1 and the example of Annex B. Read from BS EN 1793-5:2016.
- **Garai, M., & Guidorzi, P. (2000).** European methodology for testing the airborne sound insulation characteristics of noise barriers in situ: experimental verification and comparison with laboratory data. *The Journal of the Acoustical Society of America*, *108*(3), 1054-1067. <https://doi.org/10.1121/1.1286811>
  Section III.D: the window that ends where the first unwanted component arrives, and the first notch of its spectrum as the low frequency limit, about 160 Hz for the 7.9 ms window. The construction behind the low frequency limit here.
- **Guidorzi, P., & Garai, M. (2013).** Advancements in sound reflection and airborne sound insulation measurement on noise barriers. *Open Journal of Acoustics*, *3*(2A), 25-38. <https://doi.org/10.4236/oja.2013.32A004>
  The QUIESST revision the 2016 standard adopted: the nine-microphone grid, the sub-sample alignment and the directivity correction.
