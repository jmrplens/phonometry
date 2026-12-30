<!-- Written by `make llms` from site/src/content/docs/perception/psychoacoustics/advanced-loudness.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/perception/psychoacoustics/advanced-loudness/

# Advanced Loudness (ISO 532-2/-3, ECMA-418-2)

The Zwicker method of ISO 532-1 is the reference route to loudness in sones
and lives in [Loudness](loudness.md), together with the
ISO 226 equal-loudness contours. This page covers the newer model families
phonometry ships beside it: the **Moore-Glasberg** loudness of
ISO 532-2/532-3 and the **Sottek Hearing Model** loudness of
ECMA-418-2:2025, whose shared auditory front-end also powers the tonality
and roughness metrics of
[Sound Quality Metrics](sound-quality.md).

Both families take **two ears that hear different sounds**. A binaural
recording goes in as two channels, the left ear first, and comes out as one
loudness beside the result of each ear: ISO 532-2 for a steady sound, ISO 532-3
for one that changes in time and ECMA-418-2 in its own unit. ISO 532-1 has no
model of two ears and rates one channel at a time.

The page opens with the choice: which model fits which measurement, and why
the sone values of the four methods agree at the 1 kHz / 40 dB anchor yet
are not interchangeable digit for digit. Each model then gets its own
section with a worked example, its figure and its parameter table.

## Choosing a loudness model

| Model | Standard | Stationary / time-varying | Output | When to use |
| :--- | :--- | :--- | :--- | :--- |
| [Zwicker](loudness.md) | ISO 532-1:2017 | both | sone | Reference method; one-third-octave input; fast and widely cited; one ear at a time |
| Moore-Glasberg | ISO 532-2:2017 | stationary | sone | roex excitation pattern; better for tones; takes a different sound at each ear and combines the two by binaural inhibition |
| Moore-Glasberg-Schlittenlacher | ISO 532-3:2023 | time-varying | sone (STL/LTL) | Time-varying loudness with short-/long-term traces and the peak $N_\text{max}$; takes a different sound at each ear, with the inhibition of ISO 532-2 |
| Sottek (Hearing Model) | ECMA-418-2:2025 | time-varying | sone_HMS | Shares one auditory front-end with the ECMA tonality and roughness metrics; takes a different sound at each ear, combined by the quadratic mean of their specific loudness |

All four methods are anchored so a **1 kHz tone at 40 dB SPL is ≈ 1 sone**; the values
are not interchangeable digit-for-digit because the models differ in their
auditory filters and their loudness summation.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/loudness_models_comparison_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/loudness_models_comparison.svg" alt="Loudness of a 1 kHz tone as a function of level for the Zwicker, Moore-Glasberg and Sottek models, all passing close to 1 sone at 40 dB SPL" width="80%"></picture>

*The three models pass through approximately 1 sone at the 40 dB anchor
(the Sottek front-end returns 1.0000 sone_HMS there) and diverge with level:
Zwicker doubles the sone value every +10 phon, while the Sottek model grows
more slowly (about 1.65× per 10 dB), an intrinsic difference between the
auditory summations, not a calibration error.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import psychoacoustics

# 1 kHz tone, 20..80 dB SPL: all three models pass close to 1 sone at 40 dB
fs = 48000
t = np.arange(fs) / fs
levels = np.arange(20.0, 81.0, 10.0)
zw, mg, ec = [], [], []
for spl in levels:
    x = np.sqrt(2) * 2e-5 * 10 ** (spl / 20) * np.sin(2 * np.pi * 1000 * t)
    zw.append(psychoacoustics.loudness_zwicker(x, fs, stationary=True).loudness)
    mg.append(
        psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, float(spl))]).loudness
    )
    ec.append(psychoacoustics.loudness_ecma(x, fs).loudness)

fig, ax = plt.subplots()
ax.plot(levels, zw, "o-", label="Zwicker (ISO 532-1)")
ax.plot(levels, mg, "s--", label="Moore-Glasberg (ISO 532-2)")
ax.plot(levels, ec, "^-.", label="Sottek (ECMA-418-2)")
ax.plot(40.0, 1.0, "o", color="k", markerfacecolor="none", markersize=10)   # the shared anchor
ax.set(xlabel="Sound pressure level [dB SPL]", ylabel="Total loudness N [sone]")
ax.legend()
plt.show()
```

</details>

## The ERB<sub>N</sub> scale and the Cam axis

Every model on this page except Zwicker's is written on the **ERB<sub>N</sub>
number** axis, so it is worth having the scale itself in hand. The cochlea
behaves as a bank of overlapping band-pass **auditory filters**; the width of
the one centred on a given frequency is summarised by its *equivalent
rectangular bandwidth*, the bandwidth of the rectangular filter that would pass
the same power with the same peak response. Fitting notched-noise data for
young listeners at moderate levels, Glasberg and Moore (1990) make it a
straight line in frequency (Moore, *An Introduction to the Psychology of
Hearing* 6e, p. 76):

$$
\mathrm{ERB}_N = 24.7\,(4.37\,F + 1)\ \text{Hz},\qquad F \text{ in kHz}.
$$

Integrating $df/\mathrm{ERB}_N(f)$ turns that into a frequency scale on which
one step is one auditory-filter width. The scale is the **ERB<sub>N</sub>
number** and its unit is the **Cam**, after Cambridge:

$$
\mathrm{ERB}_N\ \text{number} = 21.4 \log_{10}(4.37\,F + 1)\ \text{Cam}.
$$

```python
from phonometry import psychoacoustics

cam = psychoacoustics.cam_from_frequency(1000.0)
print(round(psychoacoustics.erb_bandwidth(1000.0), 1))       # 132.4 Hz
print(round(cam, 2))                                         # 15.59 Cam
print(round(psychoacoustics.frequency_from_cam(cam), 1))     # 1000.0 Hz
```

The library states the same fit with one more significant digit,
$\mathrm{ERB}_N = 24.673\,(0.004368 f + 1)$ and
$21.366 \log_{10}(0.004368 f + 1)$, the precision the ISO 532-2 implementation
uses; the two forms agree to better than 0.2 % over the audible range, and the
extra digits are what make `frequency_from_cam` an exact inverse. These are not
private helpers of the loudness model: `loudness_moore_glasberg` calls the same
three functions, so a `MooreGlasbergLoudness.erb_number` grid and a Cam axis
you build yourself cannot drift apart.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/erb_bandwidth_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/erb_bandwidth.svg" alt="Auditory-filter bandwidth against centre frequency on log-log axes: the ERB_N line of Glasberg and Moore rising from about 30 Hz at 50 Hz to above 1 kHz at 16 kHz, the constant-percentage one-third-octave bandwidth crossing it near 500 Hz, the 1 kHz point annotated at 15.59 Cam, and a second top axis giving the Cam scale" width="85%"></picture>

*The ear's filter is not a constant fraction of frequency. Below about 500 Hz
it is markedly narrower than a one-third octave, which is why the "old"
critical-band function, flat at low frequency, fits the direct measurements so
poorly there; above that it is wider. The top axis counts the same curve in
Cams, so equal steps along it are equal numbers of auditory filters.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import psychoacoustics

f = np.geomspace(50.0, 16000.0, 400)
erb = psychoacoustics.erb_bandwidth(f)
third_octave = f * (2 ** (1 / 6) - 2 ** (-1 / 6))     # 23 % of f, for scale

fig, ax = plt.subplots()
ax.loglog(f, erb, label="ERB$_N$ (Glasberg & Moore, 1990)")
ax.loglog(f, third_octave, "--", label="One-third octave (23 % of f)")
ax.set(xlabel="Centre frequency [Hz]",
       ylabel="Equivalent rectangular bandwidth ERB$_N$ [Hz]")
ax.legend()

# The Cam axis on top: tick where whole ERB_N numbers fall.
cam_ticks = np.arange(5.0, 40.0, 5.0)
ax2 = ax.twiny()
ax2.set_xscale("log")
ax2.set_xlim(ax.get_xlim())
ax2.set_xticks(psychoacoustics.frequency_from_cam(cam_ticks))
ax2.set_xticklabels([f"{c:.0f}" for c in cam_ticks])
ax2.set_xlabel("ERB$_N$ number [Cam]")
plt.show()
```

</details>

### `erb_bandwidth()`, `cam_from_frequency()`, `frequency_from_cam()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `frequency` | float or array | Hz | ≥ 0 | `erb_bandwidth`, `cam_from_frequency` |
| `cam` | float or array | Cam | ≥ 0 | `frequency_from_cam` |

Each returns a float for a number and an array for a sequence or an array,
a zero-dimensional one included. The three
constants are exported as `ERB_C1_HZ`, `ERB_C2_PER_HZ` and `CAM_C`.

## Moore-Glasberg loudness (ISO 532-2)

### Which recording maps to which arguments

`field` and `presentation` are not preferences: they are descriptions of how
the sound reached the listener, and getting them wrong costs more than any
difference between the models on this page. ISO 532-2 clause 7.2 lists the
listening situations and the transfer function each needs, and clause 8.1
fixes what the two ears do with the result.

| How the sound was captured | `field=` | Why |
| :--- | :--- | :--- |
| One microphone at the centre of the position the absent listener's head would occupy, one frontal source | `'free'` | Table 1 column 2, the free-field transfer to the tympanic membrane |
| The same microphone in a reverberant room or in situ | `'diffuse'` | Table 1 column 3, the diffuse-field transfer; also the right choice for diffuse-field earphones |
| A probe microphone within 10 mm of the eardrum (5 mm when there are strong components above 3 kHz) | `'eardrum'` | Clause 7.2.4: the spectrum is already at the membrane, so no transfer function is applied |
| A head-and-torso simulator | `'eardrum'` | Clause 7.2.5: a recording made with a simulator that is an accurate acoustical model of an average adult needs no transfer function. One made with any other needs the correction from its microphone to the eardrum of an average adult, given as `eardrum_transfer_function`, or an equalization to the free or diffuse field, with the matching option |
| No recording: the electrical signal sent to earphones | `'eardrum'` | Clause 7.2.3: give the response of the earphones at the tympanic membrane as `eardrum_transfer_function`; leave it out only when that response is flat |

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_mg_capture_routes_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_mg_capture_routes.svg" alt="Four capture routes and the arguments each implies: a single microphone where the listener's head would be with one frontal source giving field free, the same microphone in a reverberant field giving field diffuse, a probe microphone within 10 mm of the tympanic membrane giving field eardrum with no transfer function, and a head-and-torso simulator giving field eardrum, on its own when it is an accurate model of an average adult and with its correction to an average eardrum as eardrum_transfer_function otherwise; a footer states that a diotic sound is about 1.5 times as loud as the same sound at one ear" width="92%"></picture>

*The four recording situations of clause 7.2, with the geometry that decides them. The
distances in scene 3 are the standard's own: 10 mm from the tympanic membrane,
5 mm when the sound has strong components above 3 kHz.*

**The failure mode is silent and large.** Applying a free-field transfer to a
signal that already contains the ear-canal resonance double-counts a gain of
about 15 dB near 3 kHz: a 3 kHz tone at 70 dB reads 13.8 sone (78.0 phon) with
`field="free"` and 5.0 sone (62.7 phon) with `field="eardrum"`, and nothing in
the result says which of the two was appropriate. In the other direction, a
free-field recording analysed as `'eardrum'` under-reads by the same amount.

**Earphones and simulators bring their own response.**
`eardrum_transfer_function` is the "correction file" of clauses 7.2.3 and 7.2.5:
at each frequency, the level at the eardrum less the level you give, in
decibels. It acts at both ears, interpolated linearly over frequency and held
beyond its ends (clause 7.2.6), and the result keeps it, as the report of
clause 10 asks. What goes in it depends on the levels you give:

- **The level sent to the earphones:** the response of the earphones at the
  eardrum.
- **The level of the undisturbed field:** the response of the simulator from the
  field to its microphone, which is how clause 7.2.5 words it.
- **A recording made with the simulator:** that response is already in the
  recording, and giving it again counts the ear twice. Leave the argument out,
  or give only the correction from the simulator's microphone to the eardrum of
  an average adult. The standard does not spell this case out.

The earphones of example B.1.5 lose 13.8 dB at 100 Hz:

```python
from phonometry import psychoacoustics

# TDH-39 audiometric earphones, three points of their response at the eardrum.
tdh39 = [(80.0, -15.3), (100.0, -13.8), (200.0, -8.1)]
res = psychoacoustics.loudness_moore_glasberg_from_spectrum(
    [(100.0, 50.0)], field="eardrum", eardrum_transfer_function=tdh39)
print(f"{res.loudness:.3f} sone  ({res.loudness_level:.1f} phon)")   # 0.048 sone (12.5 phon)
```

**`presentation` is the other factor of two.** `monaural` computes one ear with
the other silent, `diotic` presents the identical signal to both ears (which
is what a single free-field microphone recording represents, since both ears
hear the same field), and `binaural` combines the sound at each ear through
the standard's inhibition stage. The definitional 1 kHz tone at 40 dB
is 1.000 sone diotically and 0.667 sone monaurally, the 1.5 ratio clause 8.1
states, and the inhibition is why two ears give about one and a half times one
ear rather than exactly twice. With one sound `binaural` and `diotic`
coincide. With a different sound at each ear only `binaural` describes it, and
the other two are refused: they would have to drop one ear or call two sounds
one. [Two ears that hear different sounds](#two-ears-that-hear-different-sounds)
shows that case. Note also that `loudness_ecma()` offers only
`'free'` and `'diffuse'`, so eardrum-referenced material has to be corrected
before it reaches the ECMA-418-2 model.

Where Zwicker uses fixed critical bands on the Bark scale, Moore-Glasberg builds
an **excitation pattern** with level-dependent rounded-exponential (roex)
auditory filters on the ERB-number ("Cam") scale, then applies a compressive
excitation → specific-loudness transform with $C = 0.0617\ \text{sone/Cam}$
(ISO 532-2:2017, Formula 7) and a binaural-inhibition stage. It reproduces the
tones, noises, complexes and one-third-octave spectra of Annex B to within one
unit of the last digit the annex prints, the one spectrum it calls inaudible
apart, and, unlike ISO 532-1, models binaural summation explicitly.

```python
import numpy as np
from phonometry import psychoacoustics

# The definitional anchor: one 1 kHz sinusoidal component at 40 dB SPL,
# free field, binaural -> 1 sone / 40 phon by construction of the sone.
res = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 40.0)], field="free")
print(f"N = {res.loudness:.3f} sone  ({res.loudness_level:.1f} phon)")   # 1.000 sone (40.0 phon)

# From a calibrated recording: the narrowband (FFT) line spectrum is formed
# (power-preserving normalization) and fed to the exact sinusoidal-component
# method (ISO 532-2 clauses 5.2/5.4).
fs = 48000
x = np.sqrt(2) * 2e-5 * 10 ** (40 / 20) * np.sin(2 * np.pi * 1000 * np.arange(fs) / fs)
res = psychoacoustics.loudness_moore_glasberg(x, fs, field="free", presentation="binaural")

res.plot()   # specific loudness N'(i) over the ERB-number (Cam) scale
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_specific_loudness_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_specific_loudness.svg" alt="ISO 532-2 specific loudness over the ERB-number scale for a 1 kHz tone at 40 dB SPL: a single rounded peak near 15 Cam whose area, 0.667 sone, is the loudness of one ear before binaural inhibition; the two ears together give 1 sone" width="80%"></picture>

*The ISO 532-2 pattern of the definitional 1 sone anchor. The peak is not a
spectral line but the excitation the roex filters produce around the tone, so
its width is the auditory filter, not the analysis resolution.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import psychoacoustics

# From a calibrated recording: the narrowband (FFT) line spectrum is formed
# (power-preserving normalization) and fed to the exact sinusoidal-component
# method (ISO 532-2 clauses 5.2/5.4).
fs = 48000
x = np.sqrt(2) * 2e-5 * 10 ** (40 / 20) * np.sin(2 * np.pi * 1000 * np.arange(fs) / fs)
res = psychoacoustics.loudness_moore_glasberg(x, fs, field="free", presentation="binaural")

# One line — the specific-loudness pattern N'(i) straight from the result:
res.plot()
plt.show()

# Or draw it by hand from the ERB-number grid the result already carries:
fig, ax = plt.subplots()
ax.fill_between(res.erb_number, res.specific, alpha=0.3)
ax.plot(res.erb_number, res.specific)
ax.set_xlabel("ERB number [Cam]")
ax.set_ylabel("Specific loudness N' [sone/Cam]")
plt.show()
```

</details>

> [!NOTE]
> **Corrected in 4.1.0, 12 December 2026**
>
> Recompute a loudness that `loudness_moore_glasberg()` or
> `loudness_moore_glasberg_from_spectrum()` gave in 4.0.1 or earlier for a loud
> sound of a few components close together. Those versions set the slope of each
> auditory filter from a rectangular band around the component, and clause 7.4
> asks for a rounded-exponential one. Two tones 0.45 ERB apart at 250 Hz and 95 dB
> read 3.7 % too loud, and five tones 0.6 ERB apart centred on 500 Hz, at 95 dB
> too, 4.3 % too soft, and 4.9 % at 100 dB. A single tone does not move, and a
> pink noise at 65 dB moves by 0.01 %.

### From a one-third-octave spectrum (clause 5.5)

The exact method wants sinusoidal components, but clause 5.5 defines the input
a meter actually delivers: the levels of the 29 adjacent one-third-octave bands
from 25 Hz to 16 kHz on the IEC 61260-1:2014 nominal centres. Each band is
assumed flat and expanded internally into an equivalent set of components,
which share the level of the band, before the exact method runs. The clause
does not say where a nominal band begins and ends. The bands here are the
base-two ones, $f_\mathrm{m} \, 2^{\pm 1/6}$ around $1000 \cdot 2^{x/3}$ Hz,
because those give the values Annex B.2.4 prints; the base-ten edges of
IEC 61260-1 lie within 1.4 % of them. Two constraints are worth stating plainly:
exactly 29 values and a fixed grid. A meter that logs 20 Hz to 20 kHz has to
be trimmed to it, and one that stops at 8 kHz cannot be used at all.

```python
# `psychoacoustics` is imported by the snippets above.
# A ventilation spectrum as a sound level meter logs it: 29 one-third-octave
# bands, 25 Hz to 16 kHz, in dB SPL.
band_levels = [42.0, 45.0, 48.0, 51.0, 54.0, 56.0, 57.0, 57.0, 56.0, 55.0,
               54.0, 53.0, 52.0, 51.0, 50.0, 49.0, 48.0, 47.0, 46.0, 45.0,
               43.0, 41.0, 39.0, 37.0, 34.0, 31.0, 28.0, 25.0, 22.0]

n_mg = psychoacoustics.loudness_moore_glasberg_from_third_octave(
    band_levels, field="diffuse")
print(f"{n_mg.loudness:.1f} sone  ({n_mg.loudness_level:.1f} phon)")  # 17.4 sone (81.4 phon)

# The same measurement through ISO 532-1, which stops one band earlier:
n_zw = psychoacoustics.loudness_zwicker_from_spectrum(
    band_levels[:28], field="diffuse")
print(f"{n_zw.loudness:.1f} sone  ({n_zw.loudness_level:.1f} phon)")  # 13.8 sone (77.9 phon)
```

The two standards do not even agree on where the spectrum ends: ISO 532-2 takes
29 bands to 16 kHz, ISO 532-1 takes 28 to 12.5 kHz, which is why the slice is
needed. The rest of the gap is the models: roex excitation and explicit
binaural summation against the ISO 532-1 core loudness. Use `field="diffuse"`
for a room measurement made with a free-field-corrected meter; the field
argument is where band-level users most often go wrong.

> [!NOTE]
> **Corrected in 4.1.0, 12 December 2026**
>
> Recompute a loudness that `loudness_moore_glasberg_from_third_octave()` gave in
> 4.0.1 or earlier for a sound with most of its energy in one band, above all a
> low one. The components that stood for a band did not keep its level: 80 dB in
> the 25 Hz band alone read 21 % too loud, and 60 dB in the 160 Hz band alone 6 %
> too soft. Between neighbouring bands the errors nearly cancel, so a smooth
> spectrum hardly moves: the ventilation noise above is 17.4 sone in both
> versions.

### Two ears that hear different sounds

A binaural recording rarely has the same level in both channels: the head
shadows the ear away from the source. All three functions, and
`loudness_moore_glasberg_time()`, take the sound at each ear: a recording as a
signal of two channels with the left ear first, a spectrum as
`components_right` beside `components`, and one-third-octave levels as
`band_levels_right` beside `band_levels`.

```python
# `psychoacoustics` is imported by the snippets above.
# 60 dB SPL at each ear, but 1 kHz at the left one and 3 kHz at the right one.
res = psychoacoustics.loudness_moore_glasberg_from_spectrum(
    [(1000.0, 60.0)], components_right=[(3000.0, 60.0)], field="free")
print(f"N = {res.loudness:.2f} sone")                        # 6.54 sone
print(f"left {res.loudness_left:.2f}, right {res.loudness_right:.2f} sone")   # 2.07, 4.47

res.plot()   # one pattern per ear
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_two_ears_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_two_ears.svg" alt="ISO 532-2 specific loudness over the ERB-number scale of a 1 kHz tone at 60 dB SPL in the left ear, a peak of 0.9 sone per Cam near 15.6 Cam, and a 3 kHz tone at the same level in the right ear, a dashed peak of 1.3 sone per Cam near 24.6 Cam; the total loudness is 6.54 sone" width="80%"></picture>

*Each curve is what one ear would hear alone, before the inhibition. The two
barely overlap, and the sound in one ear still makes the other softer: heard
alone, the two tones are 2.76 and 4.69 sone.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import psychoacoustics

res = psychoacoustics.loudness_moore_glasberg_from_spectrum(
    [(1000.0, 60.0)], components_right=[(3000.0, 60.0)], field="free")

# One line: the pattern of each ear straight from the result.
res.plot()
plt.show()

# Or draw them by hand; specific_right is there when the ears differ.
fig, ax = plt.subplots()
ax.plot(res.erb_number, res.specific, label="Left ear")
ax.plot(res.erb_number, res.specific_right, "--", label="Right ear")
ax.set_xlabel("ERB number [Cam]")
ax.set_ylabel("Specific loudness N' [sone/Cam]")
ax.legend()
plt.show()
```

</details>

`loudness_left` and `loudness_right` are the two ears after the inhibition, so
they add up to `loudness`. Two monaural calls do not give them: they leave the
inhibition out, and their sum is too loud. An empty `components_right` is a
silent ear and gives the monaural value.

A level difference costs less loudness than it seems. With a one-third-octave
band of noise at 2 kHz, 70 dB in one ear, the two ears give 1.50 times the
loudness of one when the other ear hears the same level, 1.34 times at 4 dB
less, 1.21 at 10 dB less and 1.11 at 20 dB less, the figures Moore and Glasberg
(2007) print in their Table I.

A recording needs three decisions before its number means anything:

- **The field.** A dummy head with ear canals, or microphones in the ear
  canals close to the eardrum, records a sound that has already passed the
  outer ear: use `field="eardrum"`. The default `'free'` adds the outer ear a
  second time. A microphone at the entrance of the canal is neither case: it
  misses the resonance of the canal.
- **The calibration of each channel.** A `Signal` carries one factor for all
  its channels. Two ear microphones with different sensitivities need one
  each, applied first: `np.stack([cal_left * left, cal_right * right])`.
- **The order.** The left ear is the first row of an array of shape
  `(2, samples)`. The `(samples, 2)` array an audio reader returns is read the
  same way. The total does not depend on the order; the value of each ear does.

> [!WARNING]
> Neither standard prints an example with a different sound at each ear.
> Annex A of ISO 532-2 says that no exact rule gives the loudness of two ears from
> that of each, and asks that predictions for monaural and dichotic sounds "be
> treated with caution". The
> values here are checked against the programs ISO publishes with ISO 532-2 and
> ISO 532-3, which do take two ears.

### `loudness_moore_glasberg()` and its `_from_spectrum` / `_from_third_octave` variants

The three entry points differ only in how the spectrum is supplied and share
`field` and `presentation`.

| Parameter | Applies to | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `x` | `loudness_moore_glasberg` | 1D or `(2, n)` array, or `Signal` | Pa | non-empty | Calibrated pressure signal; two channels = left and right ears, and `(n, 2)` is taken too |
| `fs` | `loudness_moore_glasberg` | int | Hz | > 0 | |
| `components` | `_from_spectrum` | list of `(f, L)` | Hz, dB SPL | — | Discrete sinusoidal components |
| `components_right` | `_from_spectrum` | list of `(f, L)` | Hz, dB SPL | `None` (default) | The right ear, when it hears another sound; an empty list is a silent ear |
| `band_levels` | `_from_third_octave` | 29-vector | dB SPL | 25 Hz .. 16 kHz | IEC 61260-1 nominal centres; exactly 29 |
| `band_levels_right` | `_from_third_octave` | 29-vector | dB SPL | `None` (default) | The right ear, when it hears another sound |
| `field` | all three | str | — | `'free'` (default) / `'diffuse'` / `'eardrum'` | Outer-ear transfer (clause 7.2) |
| `eardrum_transfer_function` | all three | list of `(f, dB)` | Hz, dB | `None` (default) | Level at the eardrum less the level given; needs `field='eardrum'` |
| `presentation` | all three | str | — | `'binaural'` (default) / `'diotic'` / `'monaural'` | Binaural summation (clause 8.1); a second ear needs `'binaural'` |

Returns a `MooreGlasbergLoudness`: `loudness` ($N$, sone), `loudness_level`
(phon), `specific` ($N'(i)$ of one ear before inhibition, 372 bins of 0.1 Cam),
`erb_number`, `frequencies`, `field`, `presentation`, `specific_right` (the
right ear's pattern, `None` when one sound was given),
`eardrum_transfer_function`, and the properties `loudness_left` and
`loudness_right` (sone).

## Time-varying loudness (ISO 532-3)

ISO 532-3 filters the waveform with the response of the outer and middle ear,
then wraps the same excitation / specific-loudness model in a running
multi-resolution spectral analysis (six parallel FFTs, updated every 1 ms) and
two cascaded temporal integrators: the fast **short-term loudness** $S'(t)$
and the slower **long-term loudness** $S''(t)$. The peak long-term loudness
$N_\text{max}$ predicts the loudness of sounds up to about 5 s.

```python
import numpy as np
from phonometry import psychoacoustics

fs = 32000
t = np.arange(int(1.3 * fs)) / fs
x = np.sqrt(2) * 2e-5 * 10 ** (40 / 20) * np.sin(2 * np.pi * 1000 * t)

res = psychoacoustics.loudness_moore_glasberg_time(x, fs, field="free")
print(f"N_max = {res.n_max:.3f} sone  ({res.loudness_level_max:.0f} phon)")   # 1.001 sone (40 phon), with the click of the abrupt end
print(f"long-term loudness exceeded 5% of the time: {res.percentiles[5.0]:.3f} sone")   # 1.000 sone

res.plot()   # short-term S'(t) and long-term S''(t) loudness vs time
```

The short-term loudness rises within a few tens of milliseconds and falls back
slowly, mimicking the ear's fast onset sensitivity and its slower recovery; the
long-term loudness integrates that trace again with a much longer time
constant, so it barely reacts to a single syllable and instead tracks the
overall level of an event. The peak of that slow trace, $N_\text{max}$, is the
standard's predictor of the loudness of a short sound, and its validity stops
at roughly 5 s because beyond that a listener stops judging the sound as one
event. That is also why the percentiles sit beside it: for a sound that
fluctuates without a clear event structure, a percentile of the long-term
loudness (typically the 5 % value) is the stable statistic, where
$N_\text{max}$ would be set by the single worst moment.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_time_loudness_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/moore_glasberg_time_loudness.svg" alt="Short-term and long-term Moore-Glasberg loudness traces for a 200 ms 1 kHz burst at 60 dB SPL inside an 0.8 s record: the short-term trace rises to a peak of 4.8 sone within the shaded burst window and releases quickly, while the long-term trace integrates to 3.6 sone and decays slowly after the burst ends" width="80%"></picture>

*A 200 ms 1 kHz burst at 60 dB SPL: the short-term loudness reaches 4.8 sone
within a few tens of milliseconds and releases quickly, while the long-term
loudness integrates to 3.6 sone and decays slowly after the burst ends, the
pair of time constants ISO 532-3 clauses 7.8/7.9 define.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import psychoacoustics

# The figure is a burst, not a steady tone: 1 kHz at 60 dB SPL, gated on
# between 200 and 400 ms of an 0.8 s record.
fs = 48000
t = np.arange(int(0.8 * fs)) / fs
sig = np.zeros_like(t)
on = (t >= 0.2) & (t < 0.4)
sig[on] = np.sqrt(2) * 2e-5 * 10 ** (60 / 20) * np.sin(2 * np.pi * 1000 * t[on])
burst = psychoacoustics.loudness_moore_glasberg_time(sig, fs)
print(round(float(burst.short_term_loudness.max()), 1),
      round(float(burst.long_term_loudness.max()), 1))   # 4.8  3.6

# The result carries both traces on a 1 ms time axis:
burst.plot()
plt.show()

# Or draw the fast short-term and the slow long-term trace by hand:
fig, ax = plt.subplots()
ax.plot(burst.times, burst.short_term_loudness, label="Short-term S'(t)")
ax.plot(burst.times, burst.long_term_loudness, label="Long-term S''(t)")
ax.set_xlabel("Time [s]")
ax.set_ylabel("Loudness [sone]")
ax.legend()
plt.show()
```

</details>

**Where the standard leaves the reading open.** ISO 532-3 gives no rule for
reading Table 1 between its rows. Clauses 7.2.1 to 7.2.3 say each transfer
function is the same as for ISO 532-2:2017, 7.3, where clause 7.2.6 reads the
table linearly in decibels over linear frequency, and the library takes that
reading, the one `loudness_moore_glasberg()` uses on the same table. The
program published with ISO 532-3, which Annex A calls its reference
implementation, reads the rows with a cubic spline over the logarithm of
frequency instead. At the rows the two agree, steady tones from 50 Hz to
10 kHz within 0.5 % in sone from 50 dB up and within about 1 % at 30 dB. Between
them a pure tone reads otherwise, library minus program. This table has the
tones where the two filters stand furthest apart above 100 Hz, each way, and one
more of each field, read every 10 dB:

| Field | Tone | Difference | From 30 dB to 90 dB |
| :--- | :--- | :--- | :--- |
| Free | 7.1 kHz at 50 dB | +0.78 phon | +0.66 to +0.78 phon |
| Free | 13.2 kHz at 30 dB | -1.46 phon | -1.46 to -1.12 phon |
| Free | 15.5 kHz at 70 dB | +1.09 phon | +1.06 to +1.09 phon, from 50 dB |
| Eardrum | 2.24 kHz at 50 dB | +0.70 phon | +0.67 to +0.70 phon |
| Eardrum | 7.1 kHz at 50 dB | +0.91 phon | +0.83 to +0.92 phon |
| Eardrum | 13.4 kHz at 30 dB | -0.45 phon | -0.45 to -0.38 phon |
| Diffuse | 1.79 kHz at 40 dB | +0.36 phon | +0.33 to +0.36 phon |
| Diffuse | 6.9 kHz at 50 dB | +0.61 phon | +0.50 to +0.61 phon |
| Diffuse | 13.4 kHz at 30 dB | -0.57 phon | -0.57 to -0.41 phon |

The tone of 15.5 kHz lies past the 15 kHz where the analysis of clause 7.3 ends,
so both read only what the window spreads below that limit. A band of noise from
6.3 kHz to 8 kHz at 60 dB reads +0.45 phon in a free field. Clause 8 states an
uncertainty of 2.8 phon.

Below 100 Hz the rows of Table 1 stand 5 to 20 Hz apart, and the corners of the
straight lines between them are sharper than the 128 ms of the filter follow:
a filter designed on those lines missed the row of 25 Hz by 0.27 dB. There the
filter is designed again until it passes through every row, and a tone held at
20 Hz or 25 Hz reads within 1 % of the program in sone. The end of the tone adds
to that. The program's filter falls steeply below 20 Hz, and its loudness swells
while so low a tone fades, which the peak of the long-term loudness keeps. In
tones of 1 s with rise and fall times of 100 ms, one of 25 Hz at 90 dB peaks
0.31 % below the program, where it peaked 3.7 % below it, and one of 20 Hz at
100 dB peaks 5.2 % below it, 0.63 phon; in tones of 2 s with times of 0.5 s they
peak 0.9 % above it and 0.7 % below it. Between those two rows the spline of the
program stands above the straight line, and a tone of 21 Hz at 90 dB peaks
1.0 phon below the program with the short times and 0.7 phon with the long ones.

Table 5 of ISO 532-3 prints rows too and no rule between them;
`loudness_moore_glasberg_time()` reads them with a monotone cubic in phon over
lg N, so that a 1 kHz tone reads its own level, as clause 7.10 defines the
table: within 0.09 phon from 5 dB to 120 dB, where a straight line between
the rows missed it by up to 0.23 phon. The table ends at 120 phon, and a louder
tone reads 120 phon too, 10 phon short of its level at 130 dB. The program
published with ISO 532-3 converts with a finer table of its own, so no level
that standard prints was read on straight lines.
`loudness_moore_glasberg()` keeps straight lines through Table 5 of ISO 532-2,
because the levels its Annex B prints, the worked example of that standard,
were computed on them: a cubic would take some of them off their last digit,
the 12.5 phon of B.1.5 to 12.4 among them. There a 1 kHz tone reads its level
within 0.194 phon from 5 dB to 120 dB.

> [!NOTE]
> **Corrected in 4.1.0, 12 December 2026**
>
> Recompute a loudness that `loudness_moore_glasberg_time()` gave in 4.0.1 or
> earlier for a sound with a strong tone or narrow band, above all a low one such
> as a hum, and for any tone sampled at a rate other than 32 kHz. Those versions
> applied the response of the ear to the lines of the spectrum, where clause 7.2.1
> filters the waveform first, and a low tone came out too loud. At 90 dB in a free
> field, $N_\text{max}$ of a steady tone was 10 % too high at 100 Hz, 24 % at
> 80 Hz, 22 % at 50 Hz and 48 % at 40 Hz, and at 25 Hz it was four times what it
> is now; at 60 dB it was 4 % too high at 6 kHz. The spectral lines also moved
> with the sample rate, even for a moderate tone: a 500 Hz tone at 60 dB read
> 3.57 sone at 32 kHz, 3.69 at 44.1 kHz and 3.67 at 48 kHz, and reads 3.54 at all
> three now. At 44.1, 22.05 and 11.025 kHz the frames were 0.9977 ms apart while
> `times` counted whole milliseconds, so a 2 s signal gave 2005 frames and ended
> at 2.004 s on its own axis; the frames are now 1 ms apart, and the same signal
> gives 2000, the last at 1.999 s. A pink noise at 65 dB moves by 0.02 % at
> 48 kHz and 0.08 % at 44.1 kHz.

### `loudness_moore_glasberg_time()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `x` | 1D or `(2, n)` array, or `Signal` | Pa | non-empty | One channel = the sound `presentation` describes; two = left and right ears, and `(n, 2)` is taken too |
| `fs` | int | Hz | > 0 | |
| `field` | str | — | `'free'` (default) / `'diffuse'` / `'eardrum'` | Outer-ear transfer |
| `eardrum_transfer_function` | list of `(f, dB)` | Hz, dB | `None` (default) | Level at the eardrum less the level given; needs `field='eardrum'` |
| `presentation` | str | — | `'binaural'` (default) / `'diotic'` / `'monaural'` | Binaural summation; two channels need `'binaural'` |
| `percentiles` | sequence | percent | default `(1, 5, 10, 50, 90, 95)` | Exceeded long-term loudness levels |

Returns a `MooreGlasbergTimeVaryingLoudness`: `times` (1 ms grid),
`short_term_loudness` / `long_term_loudness` (sone), their `_level` in phon,
`n_max`, `loudness_level_max`, a `percentiles` dict, `field`, `presentation`,
`eardrum_transfer_function`.
With two channels it also holds both traces of each ear,
`short_term_loudness_left`, `short_term_loudness_right`,
`long_term_loudness_left` and `long_term_loudness_right` (sone, `None` with
one channel). They add up to the binaural traces at every instant, while their
maxima need not add up to `n_max`, for the two ears may peak at different times.

## Sottek Hearing Model loudness (ECMA-418-2)

ECMA-418-2:2025 specifies a single auditory front-end (outer/middle-ear
filtering, a 53-band gammatone-like filter bank on the Bark_HMS scale
with $z = 0.5\ ..\ 26.5$, half-wave rectification, block RMS and a compressive
nonlinearity, Formula 23) that is **shared** by its loudness, tonality and
roughness metrics. The loudness $N$ is reported in **sone_HMS**, and the same
1 kHz/40 dB anchor calibrates the front-end: with the tabulated calibration
constant $c_\mathrm{N}$ the implementation returns 1.0000 sone_HMS for a 1.2 s
tone (0.99976 for 0.6 s), inside the 0.25 % by which footnote 9 lets an
implementation adjust $c_\mathrm{N}$. The
[`psychoacoustics.loudness.ecma` API reference](https://phonometry.dev/reference/api/psychoacoustics/ecma/)
carries the full account.

```python
import numpy as np
from phonometry import psychoacoustics

fs = 48000
t = np.arange(int(1.2 * fs)) / fs
x = np.sqrt(2) * 2e-5 * 10 ** (40 / 20) * np.sin(2 * np.pi * 1000 * t)

res = psychoacoustics.loudness_ecma(x, fs, field="free")
print(f"N = {res.loudness:.4f} sone_HMS")   # 1.0000 sone_HMS
print(res.specific_loudness.shape)          # (53,) average specific loudness N'(z)

res.plot()   # average specific loudness N'(z) + time-dependent N(l) at 187.5 Hz
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sottek_specific_loudness_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/sottek_specific_loudness.svg" alt="Sottek Hearing Model average specific loudness N'(z) over the 53 Bark_HMS bands for a 1 kHz tone at 60 dB SPL totalling 2.8 sone_HMS, peaking at the tone's critical band near 9 Bark_HMS and falling away on both sides" width="80%"></picture>

*The 1 kHz tone at 60 dB SPL, N = 2.8 sone_HMS, a louder tone than the 40 dB
anchor of the snippet above, which gives 1.00 sone_HMS. The loudness is the
area under $N'(z)$, so a broadband sound spreading a low pattern over many
bands can outweigh this single peak.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import psychoacoustics

# The figure is the 60 dB tone, not the 40 dB anchor of the snippet above.
fs = 48000
t = np.arange(int(1.2 * fs)) / fs
x = np.sqrt(2) * 2e-5 * 10 ** (60 / 20) * np.sin(2 * np.pi * 1000 * t)
res = psychoacoustics.loudness_ecma(x, fs, field="free")
print(f"N = {res.loudness:.1f} sone_HMS")   # 2.8 sone_HMS

# The result carries the average specific loudness over the 53 Bark_HMS bands:
res.plot()
plt.show()

# Or draw N'(z) by hand against the critical-band-rate scale:
fig, ax = plt.subplots()
ax.fill_between(res.bark, res.specific_loudness, alpha=0.3)
ax.plot(res.bark, res.specific_loudness)
ax.set_xlabel(r"Critical-band rate $z$ [$\mathrm{Bark}_\mathrm{HMS}$]")
ax.set_ylabel(r"Specific loudness $N'$ [$\mathrm{sone}_\mathrm{HMS}/\mathrm{Bark}_\mathrm{HMS}$]")
plt.show()
```

</details>

**Two ears.** A signal of one channel is the same sound at both ears. A
recording of two, the left ear first, is combined by Clause 8.1.5: each channel
is analysed as if both ears heard it, and the time-dependent specific loudness
of the pair is the quadratic mean of the two, band by band and block by block,

$$
N'_\mathrm{B}(l, z) = \sqrt{\frac{N'_\mathrm{L}(l, z)^2 + N'_\mathrm{R}(l, z)^2}{2}}
$$

from which $N'(z)$, $N(l)$ and $N$ follow as usual (Formula 118). Equal channels
give the value of one, and a silent channel leaves $\sqrt{0.5}$ of the other, the
only value the clause prints. The single values cannot be combined afterwards:
two sounds in different bands can be louder together than either alone, which no
mean of two numbers can say. A recording made at the ears has to be equalized to
the free or to the diffuse field first, whichever `field` names (Clause 5.1.3),
or the outer ear is counted twice.

```python
import numpy as np
from phonometry import psychoacoustics

fs = 48000
t = np.arange(int(1.2 * fs)) / fs
amplitude = np.sqrt(2) * 2e-5 * 10 ** (60 / 20)
left = amplitude * np.sin(2 * np.pi * 1000 * t)    # 60 dB SPL in the left ear
right = amplitude * np.sin(2 * np.pi * 3000 * t)   # 60 dB SPL in the right ear

res = psychoacoustics.loudness_ecma(np.stack([left, right]), fs)
print(f"N = {res.loudness:.2f} sone_HMS")                  # 4.24 sone_HMS
print(f"left ear {res.left_ear.loudness:.2f} sone_HMS")   # 2.79 sone_HMS
print(f"right ear {res.right_ear.loudness:.2f} sone_HMS")  # 3.41 sone_HMS
```

`left_ear` and `right_ear` hold the whole result of each channel, and `.plot()`
draws them next to the pair. ISO/TS 12913-3 asks for another number, the
higher of the two ears, and takes the ISO 532-1 loudness for it;
[`binaural_indicators`](../../environment/assessment/soundscape.md) reports that one.

### `loudness_ecma()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `x` | 1D array, or `(2, n)` | Pa | non-empty | Calibrated pressure signal; two channels are the left and the right ear (`(n, 2)` accepted) |
| `fs` | float | Hz | > 0 | Resampled to 48 kHz internally if needed (Clause 5.1.1) |
| `field` | str | — | `'free'` (default) / `'diffuse'` | Outer/middle-ear filter (Clause 5.1.3) |

Returns an `EcmaLoudness`: `loudness` ($N$, sone_HMS), `specific_loudness`
($N'(z)$, 53 bands), `bark`, `frequencies`, `times`, `loudness_vs_time`
($N(l)$ at 187.5 Hz), `basis_loudness_vs_time` ($N_\text{basis}(l)$,
sone_HMS, at the same `times`), `last_evaluated_block` ($l_\text{end}$ of
Formula 40), `field`, and `left_ear` and `right_ear` (the `EcmaLoudness` of each
channel, `None` for a signal of one). The standard gives no basis loudness of
two ears, so the one of the pair is the larger of the two at each block.

**Is the sound audible?** Clause 5.1.9 calls a signal audible when its total
basis loudness exceeds 0.01 sone_HMS, the
`psychoacoustics.AUDIBILITY_THRESHOLD_SONE_HMS` the package publishes. That
total, $N_\text{basis}$ of Formula (26), is the specific basis loudness
$N'_\text{basis}$ of Formula (25), the output of the front-end before any
tonal or noise split, summed over the 53 bands with $\Delta z = 0.5$.
`loudness_ecma()` returns it block by block as `basis_loudness_vs_time`, on
the 187.5 Hz grid of `times`: each band is computed at the block size Clause
5.1.5.1 gives it for loudness (Table 4) and resampled to that grid, as Clause
6.2.6 resamples the tonal and noise loudness. Clause 5.1.9 prints Formula (26)
without a time index and names no segmentation, so one value per block of
this segmentation is this library's reading; roughness and fluctuation
strength segment by Clause 5.1.5.2 instead, and for a sound that changes in
time they form a different total. No function applies the criterion. The
library compares it with every block up to `last_evaluated_block`, the
$l_\text{end}$ of Formula (40), and calls the sound audible when one of them
exceeds it, a reading of its own too, since Clause 5.1.9 says neither: the
blocks after $l_\text{end}$ hold the zero padding whose results Clause 6.2.6
removes, where a sound cut off abruptly leaves the auditory filters ringing.
Compare that total, not `loudness`, which is the $N$ of Formula (117),
assembled from the tonal and noise loudness of Clause 8. A tone at the edge of
hearing can put $N$ above the criterion while its basis loudness stays below it:

```python
# `np`, `fs`, `t` and `psychoacoustics` come from the snippet above.
# A 1 kHz tone at -1 dB SPL, at the edge of hearing.
quiet = np.sqrt(2) * 2e-5 * 10 ** (-1 / 20) * np.sin(2 * np.pi * 1000 * t)
faint = psychoacoustics.loudness_ecma(quiet, fs, field="free")

# N_basis(l) of the blocks that hold the signal, l = 0 to l_end (Formula 40).
n_basis = faint.basis_loudness_vs_time[: faint.last_evaluated_block + 1]
audible = n_basis > psychoacoustics.AUDIBILITY_THRESHOLD_SONE_HMS
print(f"N = {faint.loudness:.4f} sone_HMS")           # 0.0104 sone_HMS: N of Formula 117
print(f"max N_basis = {n_basis.max():.4f} sone_HMS")  # 0.0092 sone_HMS
print(audible.any())   # False: below the criterion in every block, the library's reading
```

## What this guide covers

- **Covered.** The Glasberg and Moore (1990) ERB<sub>N</sub> bandwidth and Cam scale of Moore
  6e pp. 76-77, via `erb_bandwidth()`, `cam_from_frequency()` and
  `frequency_from_cam()`. ISO 532-2:2017 (Moore-Glasberg): the roex excitation
  pattern of clause 7 and the binaural inhibition of clause 8, with the same
  sound or a different one at each ear, via `loudness_moore_glasberg()` and its
  `_from_spectrum`/`_from_third_octave` variants. ISO 532-3:2023 (Moore-Glasberg-Schlittenlacher): the short-term
  loudness of clause 7.8, the long-term loudness of clause 7.9 and its peak
  $N_\text{max}$, via `loudness_moore_glasberg_time()`. ECMA-418-2:2025 (Sottek
  Hearing Model): the loudness assembly of Clause 8 with the binaural combination
  of Formula 118, and the total basis
  loudness of Formula 26 that the audibility criterion of Clause 5.1.9 reads,
  via `loudness_ecma()`.

- **Not covered.** The audibility criterion of Clause 5.1.9 is published as a
  constant and applied by no function: compare the total basis loudness with
  it, block by block up to `last_evaluated_block`. ISO 532-3 Clause 5 states
  that the input is sampled at 32 kHz, and allows higher rates only with the
  MATLAB code of the standard, which converts them to 32 kHz. This implementation
  extends the clause and processes at the native sampling rate: a tone at 44.1 kHz
  reads within 0.05 % of the same tone at 32 kHz, and one at 48 kHz within
  0.12 %. Resample to 32 kHz first if strict clause-by-clause conformance
  matters.

## See also

- [Loudness](loudness.md): the Zwicker reference method
  (ISO 532-1), its accredited fiche and the ISO 226 equal-loudness contours.
- [Sound Quality Metrics](sound-quality.md): the tonality,
  roughness and fluctuation strength built on the same ECMA-418-2 front-end.
- [Theory](../../reference/theory/perception.md): the equations behind the loudness models.
- API reference: [`psychoacoustics.loudness.moore_glasberg`](https://phonometry.dev/reference/api/psychoacoustics/moore-glasberg/), [`psychoacoustics.loudness.moore_glasberg_time`](https://phonometry.dev/reference/api/psychoacoustics/moore-glasberg-time/) and [`psychoacoustics.loudness.ecma`](https://phonometry.dev/reference/api/psychoacoustics/ecma/).
- Theory: [Advanced loudness models and sound quality](../../reference/theory/perception.md#advanced-loudness-models--sound-quality): what the Moore-Glasberg and Sottek models change relative to Zwicker, and why the three disagree where they do.

## Quick answers

### Which loudness model should I choose: Zwicker, Moore-Glasberg or Sottek?

The Zwicker method (ISO 532-1:2017) is the reference: stationary and time-varying, one-third-octave input, fast and widely cited. Moore-Glasberg (ISO 532-2:2017) is stationary, builds roex excitation patterns and models binaural summation explicitly; ISO 532-3:2023 adds time-varying short- and long-term loudness with the peak $N_\text{max}$. The Sottek model (ECMA-418-2:2025) reports sone_HMS and shares its auditory front-end with the ECMA tonality and roughness metrics.

### How do I compute the loudness of a binaural recording in Python?

Put the two ears in one array of shape `(2, samples)`, in pascals and with the
left ear first, and pass it to the function of the standard you report. For a
steady sound, ISO 532-2:2017 is `psychoacoustics.loudness_moore_glasberg()`,
which returns the loudness of the two ears together and the part of each one
after the binaural inhibition. For a sound that changes in time, ISO 532-3:2023
is `loudness_moore_glasberg_time()`, whose result is the peak long-term loudness
$N_\text{max}$. ECMA-418-2:2025 is `loudness_ecma()`, which combines the two by
the quadratic mean of their specific loudness and answers in sone_HMS.

```python
import numpy as np
from phonometry import psychoacoustics

fs = 48000
t = np.arange(fs) / fs
# A 1 kHz tone, 70 dB SPL at the left ear and 10 dB less at the right one.
left = np.sqrt(2) * 2e-5 * 10 ** (70 / 20) * np.sin(2 * np.pi * 1000 * t)
right = left * 10 ** (-10 / 20)
ears = np.stack([left, right])     # (2, samples), the left ear first

steady = psychoacoustics.loudness_moore_glasberg(ears, fs, field="free")
print(f"ISO 532-2    {steady.loudness:.2f} sone")      # 6.43 sone
print(f"left {steady.loudness_left:.2f}, right {steady.loudness_right:.2f} sone")   # 4.86, 1.57

varying = psychoacoustics.loudness_moore_glasberg_time(ears, fs, field="free")
print(f"ISO 532-3    {varying.n_max:.2f} sone")        # 6.36 sone, the peak long-term loudness

hearing_model = psychoacoustics.loudness_ecma(ears, fs, field="free")
print(f"ECMA-418-2   {hearing_model.loudness:.2f} sone_HMS")   # 3.77 sone_HMS
```

The levels here are those of the free field. A recording made at the eardrums of
a dummy head takes `field="eardrum"` in the two Moore-Glasberg functions, and
has to be equalized to the free or the diffuse field before `loudness_ecma()`.
ISO 532-1:2017 has no model of two ears: `loudness_zwicker()` takes one channel
at a time, and Annex D of the standard quotes the higher of the two values or
their mean.

## References

- **Ecma International. (2025).** [*Psychoacoustic metrics for ITT equipment — Part 2 (methods for describing human perception based on the Sottek Hearing Model)*](https://ecma-international.org/publications-and-standards/standards/ecma-418/) (ECMA-418-2:2025).
  The Sottek Hearing Model loudness (sone_HMS), in the 4th edition of June 2025.
- **International Organization for Standardization. (2017).** [*Acoustics — Methods for calculating loudness — Part 2: Moore-Glasberg method*](https://www.iso.org/standard/63078.html) (ISO 532-2:2017).
  Stationary loudness from roex excitation patterns on the ERB-number scale, with explicit binaural summation.
- **International Organization for Standardization. (2023).** [*Acoustics — Methods for calculating loudness — Part 3: Moore-Glasberg-Schlittenlacher method*](https://www.iso.org/standard/69856.html) (ISO 532-3:2023).
  Time-varying short-term and long-term loudness and the peak N_max.
- **Moore, B. C. J. (2013).** *An introduction to the psychology of hearing* (6th ed.). Brill. <https://doi.org/10.1163/9789004252424>
  The ERB_N auditory-filter bandwidth and the Cam (ERB_N number) scale of Glasberg and Moore (1990), pp. 76-77.
- **Moore, B. C. J., & Glasberg, B. R. (2007).** Modeling binaural loudness. *The Journal of the Acoustical Society of America*, *121*(3), 1604-1612. <https://doi.org/10.1121/1.2431331>
  The binaural inhibition ISO 532-2 and ISO 532-3 adopt, and the loudness of a band of noise whose level differs between the ears (Table I).
