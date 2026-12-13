<!-- Written by `make llms` from site/src/content/docs/devices/emission/intensity.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/devices/emission/intensity/

# Sound Intensity (p-p)

Sound *pressure* tells you how loud a point is; sound **intensity** tells
you where the energy is *going*. It is the acoustic power flux (W/m²), a
signed vector quantity, which is why intensity probes can localize sources,
separate them from background noise and measure sound power in situ
(ISO 9614) where a pressure measurement alone cannot.

## The two-microphone principle (IEC 61043)

A p-p probe holds two matched microphones a small distance $\Delta r$ apart. The
pressure at the probe center is their mean, and the particle velocity comes
from the pressure *gradient* (Euler's equation, finite-difference form):

$$
p = \frac{p_1 + p_2}{2}, \qquad
u = -\frac{1}{\rho_0\,\Delta r}\int (p_2 - p_1)\ dt, \qquad
I = \overline{p\,u}
$$

In practice the estimator works in the frequency domain through the
cross-spectrum of the two channels (the standard's equivalent form):

$$
I(f) = -\,\frac{\mathrm{Im}\{G_{12}(f)\}}{2\pi f\,\rho_0\,\Delta r}
$$

Everything on this page is then read as a level. The **sound intensity level**
is $L_I = 10\log_{10}(\lvert I \rvert / I_0)$ with $I_0 = 1\ \text{pW/m}^2$: the
level is of the *magnitude*, and the direction is carried separately, which is
what `total_direction` reports as $\pm 1$. The two references were chosen to
line up: in a plane progressive wave, where $I = p^2/(\rho c)$, the pressure and
intensity levels agree to within $10\log_{10}(\rho c / 400) = 0.14$ dB at
ordinary air conditions (IEC 61043 clause 5). That is why the left panel of the
figure below shows two curves lying on top of each other, and why the
pressure-intensity index has a floor near 0.14 dB rather than 0. Everything a
field measurement shows above that floor is either a genuinely reactive or
noise-contaminated field, or the instrument's own phase error.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_pp_probe_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_pp_probe.svg" alt="Two-microphone p-p intensity probe with the spacer distance and the measurement axis" width="92%"></picture>

The probe itself is small enough to draw at true scale.
`plot_pp_probe_geometry` puts the classic 12 mm solid spacer between the two
face-to-face capsules, and a computed `IntensityResult` that retained its
`spacing_m` redraws its own probe with `res.plot_geometry()`.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/pp_probe_geometry_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/pp_probe_geometry.svg" alt="To-scale side view of the face-to-face p-p intensity probe: two blue half-inch microphone capsules on their grey cylindrical bodies facing each other across the light 12 mm solid spacer, the spacing dimensioned below and the intensity axis Ir drawn as a blue arrow to the right" width="92%"></picture>

*The finite difference at true scale: two half-inch capsules face to face
across 12 mm of solid spacer, and that $\Delta r$ is both the sensitivity of
the gradient estimate and the origin of the high-frequency error.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import emission

# The classic 12 mm solid spacer between two half-inch microphones.
emission.plot_pp_probe_geometry()
plt.show()

# A computed IntensityResult retains its spacing:
#   res = emission.sound_intensity(p1, p2, fs, spacing_m=0.012)
#   res.plot_geometry()
```

</details>

The measurement itself is two synchronous channels: `p1` and `p2` are the
calibrated pressures of the two capsules in pascals, `p1` the one nearer the
source, acquired on the same analyser at the same sampling rate with the probe
axis normal to the measurement surface.

```python
import numpy as np
from phonometry import emission

fs = 48000
rng = np.random.default_rng(0)
# The two probe-microphone pressures in Pa, p1 closest to the source.
#   In a real measurement these are your two calibrated probe recordings;
#   synthesized here (p2 = p1 delayed one sample) so the guide runs.
p1 = 0.02 * rng.standard_normal(fs)
p2 = np.concatenate(([0.0], p1[:-1]))   # p2 = p1 delayed one sample

res = emission.sound_intensity(p1, p2, fs, spacing_m=0.012, fraction=3,
                      limits=[100, 2500])
print(res.total_intensity_level, res.total_direction)      # LI [dB], ±1
print(res.frequencies, res.intensity_level)                  # per band
res.plot()   # Lp vs LI per band + the pressure-intensity index (needs matplotlib)
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/intensity_demo_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/intensity_demo.svg" alt="Third-octave pressure and intensity levels for a plane progressive wave versus a standing wave" width="92%"></picture>

*Left: in a plane progressive wave all pressure is transported, so
$L_I \approx L_p$. Right: a standing wave carries (almost) no net energy, so
the pressure is high but the intensity collapses. The gap $L_p - L_I$ is the
**pressure-intensity index**, the fundamental quality indicator of every
intensity measurement.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from scipy import signal
from phonometry import emission

fs, dr, c = 48000, 0.012, 343.0
n = int(fs * 4.0)

# Broadband noise, band-limited to 80 Hz - 6 kHz and scaled to about 70 dB SPL.
rng = np.random.default_rng(2026)
noise = signal.sosfilt(
    signal.butter(4, [80.0, 6000.0], btype="bandpass", fs=fs, output="sos"),
    rng.standard_normal(n),
)
noise *= 0.063 / np.std(noise)
spectrum = np.fft.rfft(noise)
freqs = np.fft.rfftfreq(n, 1 / fs)

# Left: a plane progressive wave. Microphone 2 sees the wave dr/c = 35 us later,
# applied as a phase shift rather than as a whole number of samples.
plane = emission.sound_intensity(
    noise, np.fft.irfft(spectrum * np.exp(-2j * np.pi * freqs * dr / c), n),
    fs, spacing_m=dr, fraction=3, limits=[100.0, 5000.0],
)

# Right: a standing wave, two equal counter-propagating waves, with the probe
# centred at x0 = 0.30 m from the rigid termination.
k, x0 = 2 * np.pi * freqs / c, 0.30
def at(pos):
    return np.fft.irfft(spectrum * 2.0 * np.cos(k * pos), n)
standing = emission.sound_intensity(at(x0 - dr / 2), at(x0 + dr / 2),
                                    fs, spacing_m=dr, fraction=3,
                                    limits=[100.0, 5000.0])

fig, (axl, axr) = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
plane.plot(ax=axl)
standing.plot(ax=axr)
plt.show()

# The right panel by hand, from the per-band fields the result carries:
# Lp and LI as curves, the pressure-intensity index as bars on a twin axis.
fig, ax = plt.subplots()
ax.semilogx(standing.frequencies, standing.pressure_level, "o-", label="Pressure level Lp")
ax.semilogx(standing.frequencies, standing.intensity_level, "s--", label="Intensity level LI")
ax.set_xlabel("Frequency [Hz]")
ax.set_ylabel("Level [dB]")
twin = ax.twinx()
twin.bar(standing.frequencies, standing.pressure_intensity_index,
         width=standing.frequencies * 0.2, color="#2ca02c", alpha=0.25,
         label="δpI = Lp − LI")
twin.set_ylabel("Pressure-intensity index δpI [dB]")
lines, labels = ax.get_legend_handles_labels()
tlines, tlabels = twin.get_legend_handles_labels()
ax.legend(lines + tlines, labels + tlabels)
ax.set_title(f"Lp vs LI  (total δpI = {standing.total_pressure_intensity_index:.1f} dB)")
plt.show()
```

</details>

The same contrast plays out dynamically below: the pressure and velocity
phasors of a progressive and a standing wave, with the instantaneous
intensity averaging to a net flow in one case and to zero in the other.

**Video:** [Instantaneous intensity phasors: progressive versus standing wave](https://raw.githubusercontent.com/jmrplens/phonometry-assets/a6e56d3504d9485e4e0402fa87ad71260ed8d924/images/anim_instantaneous_intensity.webm): A two-microphone p-p probe with rotating pressure and velocity phasors; the instantaneous intensity arrow flips while its running average settles to a net flow for the progressive wave and to zero for the standing wave.

## Knowing when to trust the number

Two physical limits bound every p-p measurement, and the result object
carries both:

- **High frequency**: the finite-difference gradient underestimates $I$ by
  $\sin(k\Delta r)/(k\Delta r)$, verified in CI against IEC 61043 Table 3.
  `IntensityResult.bias_correction` provides the factor and
  `max_valid_frequency` ($\approx 0.1\,c/\Delta r$; 2.9 kHz for a 12 mm
  spacer) the
  practical ceiling. Larger spacers reach lower frequencies, smaller ones
  higher.
- **Reactive fields**: when `pressure_intensity_index` ($F_2$ in ISO 9614-1)
  approaches the probe's residual index $\delta_{pI0}$, phase errors dominate.

Three symbols recur from here on, and they are derived in *The margin over the
residual index* below: $\delta_{pI0}$ is the **residual** pressure-intensity
index, the phase-error floor of the probe-spacer-analyser chain; $K$ is the bias
factor the grade allows (10 dB engineering, 7 dB survey); and
$L_\mathrm{d} = \delta_{pI0} - K$ is the **dynamic capability**, the largest field index
the instrument can afford at that grade.

Before any of that, ISO 9614-1 asks a question about the *field* rather than
the surface: is it steady enough to be scanned at all? In the initial test
(clause 8.2) one typical position is picked on an initial measurement surface
and the normal intensity is sampled there $M$ times with a short averaging
time (Note 9 suggests $M = 10$ and 8 s to 12 s per sample, or any whole
number of cycles for a periodic signal). **$F_1$**, the
temporal variability indicator, is the coefficient of variation of those
samples (equations (A.1)–(A.2)), so it is zero for a perfectly steady field
and grows as the extraneous intensity wanders. Table B.3 asks for action code
(e) when $F_1$ exceeds 0.6: reduce the variability, measure during quieter periods,
or lengthen the averaging time at each position. Annex B also has it evaluated
immediately before and after the measurement on any one surface (B.1.4).

```python
from phonometry import emission

# The M short-time samples of the normal intensity at one fixed position (W/m²).
samples = [1.20e-5, 0.94e-5, 1.51e-5, 1.08e-5, 1.33e-5,
           1.02e-5, 1.44e-5, 1.17e-5, 0.88e-5, 1.29e-5]

f1 = emission.temporal_variability_indicator(samples)
print(round(f1, 3))                          # 0.177, a steady field

# Or carried on the surface result alongside F2/F3/F4, by handing the same
# samples to field_indicators together with the per-position scan below:
fi = emission.field_indicators([74.1, 73.8, 74.5, 73.2],
                               [1.2e-5, 1.0e-5, 1.4e-5, 0.9e-5],
                               temporal_intensity=samples)
print(fi.check_field_stationarity().passes)  # True (Table B.3 limit 0.6)
```

Over a measurement surface, the remaining ISO 9614-1 Annex A field indicators
grade the scan itself. **$F_2$**, the surface pressure-intensity indicator, is the surface
pressure level minus the level of the mean *magnitude* of the normal
intensity: the larger it is, the closer the measurement sits to the probe's
phase-error floor. **$F_3$**, the negative partial power indicator, is the same
difference taken with the *signed* mean intensity: $F_3 - F_2 > 0$ reveals power
flowing inward through parts of the surface. **$F_4$**, the field non-uniformity
indicator, is the normalised spread of the per-position intensities: the
larger it is, the more measurement positions the surface needs.

$F_4$ is the one that turns into a number of positions, through criterion 2 of
Annex B, $N > C\,F_4^2$ (Eq. B.2). The factor $C$ is not a constant: Table B.2
makes it depend on the band **and** on the grade being claimed: about 11 at low
frequency rising to 29 in the mid band for engineering grade, and 19 rising to
57 for precision, with 8 for the A-weighted survey case. So the same field
non-uniformity asks for roughly twice as many positions at grade 1 as at
grade 2. Worked: $F_4 = 0.5$ in the 1 kHz band needs $N > 29 \times 0.25$, so at
least **8 positions** at engineering grade and at least **15** at precision; and
when one position count is used for every band, the standard applies the
criterion at the band with the largest $C F_4^2$.

$F_4$ is also directly reportable, which is what makes it worth computing even
when the count is already fixed: the 95 % confidence interval on a band level is
$10\log_{10}(1 \pm 2 F_4/\sqrt{N})$ (Eq. B.3), so $F_4 = 0.5$ over 10 positions
carries **+1.2 dB / −1.7 dB**. A band that fails criterion 2 may still be
recorded, but only accompanied by that interval.

Together with the dynamic-capability criterion the indicators are available
directly:

```python
import numpy as np
from phonometry import emission

# Per-position measurements over the ISO 9614-1 measurement surface
pressure_levels = np.array([74.1, 73.8, 74.5, 73.2])       # Lp per position (dB)
normal_intensity = np.array([1.2e-5, 1.0e-5, 1.4e-5, 0.9e-5])  # signed In per position (W/m²)

fi = emission.field_indicators(pressure_levels, normal_intensity)
print(round(fi.f2, 2), round(fi.f3, 2), round(fi.f4, 3))   # 3.41 3.41 0.197
ld = emission.dynamic_capability_index(18.0)   # δpI0 = 18 dB → Ld = δpI0 − K
print(ld, ld > fi.f2)                                      # 8.0 True (criterion 1)
```

With 2D `(positions, bands)` arrays and the band centres the indicators come
back **per band**, and the result is plottable in one line, the form in which
the criteria are actually checked (each band passes or fails on its own):

```python
# The scan the figure below is drawn from: ten positions over six octave
# bands, a nearly uniform surface pressure, and a normal intensity per band
# that turns the field reactive towards low frequency, with two inward-flowing
# positions in the 125 Hz band (rescaled so the band mean keeps its target).
freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
delta_pi = np.array([10.5, 8.5, 6.0, 4.5, 3.5, 3.0])   # target Lp − L|In|
rng = np.random.default_rng(9614)
lp_bands = 78.0 + rng.normal(0.0, 0.4, (10, freqs.size))
i_mean = 10.0 ** ((78.0 - delta_pi) / 10.0) * 1.0e-12
in_bands = i_mean[None, :] * (1.0 + rng.normal(0.0, 0.18, (10, freqs.size)))
in_bands[:2, 0] = -0.35 * i_mean[0]
in_bands[2:, 0] *= (10.0 * i_mean[0] - in_bands[:2, 0].sum()) / in_bands[2:, 0].sum()

fi = emission.field_indicators(lp_bands, in_bands, frequencies=freqs)   # (positions, bands)
fi.plot(dynamic_capability=ld)   # F2/F3 per band vs Ld, F4 on a twin axis (needs matplotlib)
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/field_indicators_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/field_indicators.svg" alt="ISO 9614-1 field indicators of a ten-position scan over six octave bands: F2 and F3 climb towards low frequency as the field turns reactive, crossing the dashed dynamic-capability line Ld at 125 Hz where F3 also rises above F2, with the field non-uniformity F4 drawn as bars on a twin axis" width="88%"></picture>

*$F_2$ climbs towards low frequency as the field turns reactive, and at 125 Hz
it crosses the instrument's dynamic capability $L_\mathrm{d} = \delta_{pI0} - K$: that
band fails criterion 1, and no averaging will fix it. It calls for a larger
spacer, a different surface or a quieter room. $F_3$ rising above $F_2$ in the
same band reveals inward-flowing (negative) partial intensity, and the $F_4$
bars set the number of positions the surface needs (criterion 2,
$N > C \cdot F_4^2$).*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import emission

# A 10-position discrete-point scan over six octave bands: the surface
# pressure is nearly uniform, and the normal intensity per band is set so the
# field turns reactive towards low frequency, with two inward-flowing
# positions in the 125 Hz band (rescaled so the band mean keeps its target).
freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
delta_pi = np.array([10.5, 8.5, 6.0, 4.5, 3.5, 3.0])   # target Lp − L|In|
rng = np.random.default_rng(9614)
lp_bands = 78.0 + rng.normal(0.0, 0.4, (10, freqs.size))
i_mean = 10.0 ** ((78.0 - delta_pi) / 10.0) * 1.0e-12
in_bands = i_mean[None, :] * (1.0 + rng.normal(0.0, 0.18, (10, freqs.size)))
in_bands[:2, 0] = -0.35 * i_mean[0]
in_bands[2:, 0] *= (10.0 * i_mean[0] - in_bands[:2, 0].sum()) / in_bands[2:, 0].sum()

fi = emission.field_indicators(lp_bands, in_bands, frequencies=freqs)
ld = emission.dynamic_capability_index(18.0)   # δpI0 = 18 dB, K = 10 dB

# One line — F2/F3 per band against Ld, with F4 on a twin axis:
fi.plot(dynamic_capability=ld)
plt.show()

# By hand, from the per-band fields the result carries — mirroring what
# FieldIndicators.plot() draws (Ld step line, merged twin-axis legend):
fig, ax = plt.subplots()
ax.plot(fi.frequencies, fi.f2, "o-", label="F2 (surface pressure-intensity)")
ax.plot(fi.frequencies, fi.f3, "s--", label="F3 (negative partial power)")
ax.plot(fi.frequencies, np.full(fi.frequencies.size, ld), ":",
        drawstyle="steps-mid", label="Dynamic capability Ld")
ax.set_xlabel("Frequency [Hz]")
ax.set_ylabel("Indicator [dB]")
twin = ax.twinx()
twin.bar(fi.frequencies, fi.f4, width=fi.frequencies * 0.2, alpha=0.25,
         color="#2ca02c", label="F4 (non-uniformity)")
twin.set_ylabel("Field non-uniformity F4")
lines, labels = ax.get_legend_handles_labels()
tlines, tlabels = twin.get_legend_handles_labels()
ax.legend(lines + tlines, labels + tlabels)
plt.show()
```

</details>

**Video:** [Intensity scanning over a measurement box](https://raw.githubusercontent.com/jmrplens/phonometry-assets/a6e56d3504d9485e4e0402fa87ad71260ed8d924/images/anim_intensity_scan_power.webm): A p-p probe traces the serpentine scan over the top face of the measurement box while the normal-intensity arrows appear behind it, and the partial powers of the five faces accumulate into the sound power level L_W.

### The margin over the residual index

The two channels of any real probe and analyzer are never perfectly phase
matched. Feed both channels the *same* signal (the residual-intensity test
of IEC 61043): the true intensity is exactly zero, yet the mismatch reports
a small false intensity. The gap between the pressure level and that false
intensity level is the **residual pressure-intensity index** $\delta_{pI0}$, the
instrument's phase-error floor expressed as an index; IEC 61043 grades
probes and processors (class 1 / class 2) chiefly by it.

In the field, the measured index $\delta_{pI} = L_p - L_I$ says how far the
pressure
level stands above the level of the net flow, and the systematic error of
the intensity estimate is bounded by the margin between the two indices:

$$
\varepsilon = 10 \log_{10}\!\left( 1 \pm 10^{(\delta_{pI} - \delta_{pI0})/10} \right)
$$

A 10 dB margin keeps the bias within about 0.5 dB and a 7 dB margin within
about 1 dB; these are precisely the bias factors $K$ of ISO 9614, and the
**dynamic capability** $L_\mathrm{d} = \delta_{pI0} - K$ is the largest field index the
instrument can afford at a given grade. Read it as a budget: every decibel
the field's $\delta_{pI}$ rises spends a decibel of margin, and when
$\delta_{pI}$ reaches $\delta_{pI0}$ the reading is pure phase error, of
either sign. This is why the
pressure-intensity index, not the microphone quality, gates the achievable
accuracy of every intensity measurement.

### Measuring the residual index, and checking the probe

$\delta_{pI0}$ is the number every criterion on this page and the whole
[scanning page](sound-power-intensity.md) rests on,
and the library does not compute it: it is measured, once per
probe-spacer-analyser chain, on a bench.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_residual_intensity_check_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_residual_intensity_check.svg" alt="Three panels. First, the IEC 61043 residual-intensity testing device: a small coupler driving pink or white noise onto both probe capsules at the same level within plus or minus 0.1 decibel, from which the residual index is read as the pressure level minus the indicated intensity level. Second, an IEC 60942 class 0 or class 1 sound calibrator applied to one microphone at a time, with the instrument adjusted to within plus or minus 0.1 decibel in both channels. Third, the in-situ probe-reversal test: the probe on the measurement surface reading a positive normal intensity, then rotated 180 degrees about its acoustic centre and reading a negative one, accepted when the two have opposite signs and differ by less than 1.5 decibel in the band of maximum level" width="92%"></picture>

**The residual-intensity test (IEC 61043 clause 10.2).** The testing device is a
small coupler that presents *the same* sound field to both capsules over the
whole or part of 45 Hz to 7.1 kHz, driven with pink or white noise, and applying
the pressure to the two microphones at the same level within **±0.1 dB** at least
from 45 Hz to 1 kHz, with a bounded inter-port phase difference. Because the true
intensity in that field is exactly zero, whatever the instrument indicates is its
own phase error, and $\delta_{pI0}$ is read band by band as the pressure level
minus that indicated intensity level. Two consequences follow from *what* is in
the coupler: the index belongs to the probe, the fitted spacer and the analyser
**together**, so it must be re-measured whenever the spacer changes; and it is a
property of the chain, not a specification of the microphones.

**Before every series (clause 14).** Let the instrument warm up as the
manufacturer says. In sound-pressure mode, apply a sound calibrator to the two
microphones, in turn or simultaneously, and adjust to the correct indication
within **±0.1 dB in both channels**: ISO 9614-2 clause 6.2.1 asks for a class 0
or class 1 IEC 60942 calibrator here. Then apply the residual-intensity device
again and confirm that $\delta_{pI0}$ still meets the class requirement over the
range the device covers, with the manufacturer's phase compensation applied and,
preferably, **at a level close to the level of use**.

**In situ (ISO 9614-2 clause 6.2.2): the probe-reversal test.** This is the one
check that needs no bench and catches the error no bench can see. Place the
probe on the measurement surface, axis normal, at a position where the intensity
exceeds the surface mean; record $I_\mathrm{n}$ in every band. Rotate the probe **180°
about an axis normal to the measurement axis**, keeping the acoustic centre in
the same place, which in practice means mounting it on a stand rather than
holding it, and measure again. For the measurement system to be acceptable, in
the band of maximum level **the two values of $I_\mathrm{n}$ must have opposite signs and
the two intensity levels must differ by less than 1.5 dB**. Read the two failure
modes as diagnoses: identical signs mean the channels are swapped or one is
inverted, and a difference above 1.5 dB means the probe is disturbing its own
field or the two channels are not matched. Clause 10.5 c) makes the result part
of the test report.

That sign is worth reading in normal use too, not only in the check. A negative
net intensity over part of an enclosing surface means more power entering that
patch than leaving it: entirely normal on the shadow side of a machine standing
beside a louder one, and completely meaningless if the channels are swapped.

### Grading the instrument: IEC 61043 Table 2

$\delta_{pI0}$ is not just a number to subtract $K$ from; it is what IEC 61043
grades the hardware by. Table 2 of the standard sets a **minimum**
$\delta_{pI0}$ in every
one-third-octave band from 50 Hz to 6.3 kHz, separately for a **probe**, a
**processor** and a **complete instrument**, in class 1 and class 2, printed
for the nominal 25 mm microphone separation. Note 1 rescales the whole table
for any other spacer by $+10\log_{10}(x/25)$ with $x$ in millimetres, which is the
same 3 dB per doubling the previous section arrived at from the physics.

`verify_intensity_class` compares a measured $\delta_{pI0}$ spectrum
against both
masks band by band and returns an `IntensityInstrumentComplianceResult` holding
the class the chain actually meets: the loosest class every band clears, or
`None` when some band clears neither.

```python
from phonometry import emission

# The band centres Table 2 is defined on, and the measured residual index of
# the chain: one value per band, taken with the spacer that will be fitted in
# the field. Replace the placeholder with your own residual-intensity test.
freqs = emission.residual_index_limits("instrument", spacing_m=0.012).frequencies
measured_delta_pi0 = [11.0, 11.9, 11.2, 10.0, 13.2, 15.9, 17.0, 18.0,
                      19.0, 20.0, 21.0, 22.0, 23.0, 24.0, 24.0, 24.0,
                      24.0, 24.0, 24.0, 24.0, 24.0, 24.0]   # dB, 22 bands

res = emission.verify_intensity_class(measured_delta_pi0, frequencies=freqs,
                                      device="instrument", spacing_m=0.012)
print(res.overall_class)          # 2: one band misses the class 1 minimum
print(res.binding_margin())       # smallest per-band margin to that class [dB]
print(res.failing_bands(1))       # the band centres that cost it class 1 [Hz]
res.plot()                        # measured δpI0 over the two Table 2 masks
res.report("verification.pdf")    # one-page verification fiche (PDF)
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/intensity_class_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/intensity_class.svg" alt="Measured pressure-residual intensity index of a complete intensity instrument with a 12 mm spacer, drawn as a step curve over the IEC 61043 Table 2 class 1 and class 2 minima; the shaded class 2 pass region lies above the dashed class 2 mask, and the 100 Hz band is ringed where the measured index dips below the solid class 1 mask" width="92%"></picture>

*Both Table 2 masks come down by $10\log_{10}(12/25) = -3.2\ \text{dB}$ for the 12 mm
spacer. The measured index climbs 10 dB per decade at low frequency, parallel
to the requirement, because a channel phase mismatch that is constant in
degrees buys exactly that slope; it flattens above 1 kHz where the mismatch of
a real chain starts growing with frequency instead. A vent resonance around
100 Hz costs 4 dB and drops that one band below the class 1 minimum, so the
whole chain is graded class 2.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import emission

# A complete instrument with the common 12 mm spacer. The measured index is
# modelled from the physics behind Table 2: a residual phase mismatch φs reads
# as δpI0 = 10 lg(kd/φs), so a mismatch that is constant in degrees already
# climbs 10 dB per decade, and above 1 kHz the mismatch of a real chain grows
# with frequency, so the index levels off.
spacing = 0.012
freqs = emission.residual_index_limits("instrument", spacing_m=spacing).frequencies
phase_mismatch = 0.05 * np.maximum(1.0, freqs / 1000.0)          # degrees
measured = emission.residual_index_from_phase_mismatch(phase_mismatch, spacing,
                                                        frequency=freqs)
measured = measured - 4.0 * np.exp(-((np.log(freqs / 100.0) / 0.25) ** 2))

res = emission.verify_intensity_class(measured, frequencies=freqs, spacing_m=spacing)
res.plot()
plt.show()
```

</details>

Two companion rules of the standard come with it. Clause 6.1 fixes the
frequency range a class attests: 45 Hz to 7.1 kHz in one-third octaves, which
class 1 requires and class 2 may also use, or 45 Hz to 5.6 kHz in octaves,
which is offered to class 2 as an alternative. A verdict computed over fewer
bands is flagged `range_limited` so it cannot be read as a full-range claim.
The Spanish translation UNE-EN 61043:1999 records only the octave alternative
for class 2 and drops the one-third-octave one; the library follows the
EN/IEC text (see the
[errata registry](https://phonometry.dev/reference/errata/en-61043/#une-en-610431999-clause-61-class-2-frequency-range-dropped-in-translation)). Clause 8 combines separately supplied components:
`instrument_class_from_components(probe_class, processor_class)` returns 1
only when both are class 1, and 2 for every other pairing.

The example fiche is regenerated with `make reports` and kept rendered in the
repository; click the preview to open the PDF.

[![IEC 61043 sound intensity instrument class verification example report (PDF): One-page instrument-class-verification fiche: a metadata header, a per-band table listing the class 1 and class 2 minima, the measured residual index, the margin and the class achieved in each one-third-octave band from 50 Hz to 6.3 kHz, the measured index drawn as a step curve over the two Table 2 masks with the 100 Hz band ringed below the class 1 minimum, the boxed Class 2 - COMPLIES (binding margin +4.20 dB) result, the microphone separation and equivalent phase mismatch, and a FAIL verdict against the required class 1.](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iec61043_intensity_example.webp)](https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/reports/iec61043_intensity_example.pdf)

Instrument class verification fiche (IntensityInstrumentComplianceResult.report), the achieved class with its binding margin and the measured δpI0 over the Table 2 minima rescaled to the 12 mm spacer.

### Reading `δpI0` as a phase error

The requirement is really a phase-matching requirement in disguise. In an
axially propagating plane wave the *true* phase difference across the spacer
is $kd$, so a residual intensity produced by a channel mismatch $\varphi_s$
gives

$$
\delta_{pI0} = 10 \log_{10}\!\left( \frac{k d}{\varphi_s} \right)
$$

and the two conversions run both ways:

```python
from phonometry import emission

# 20 dB of residual index at 1 kHz over a 25 mm spacer:
phi = emission.phase_mismatch_from_residual_index(20.0, 0.025, frequency=1000.0)
print(round(float(phi), 2))     # 0.26 degrees, a hundredth of kd

# And back, for a chain whose channels are matched to 0.05°:
print(round(float(emission.residual_index_from_phase_mismatch(
    0.05, 0.012, frequency=1000.0)), 1))  # 24.0 dB
```

That is why the low-frequency end of Table 2 rises 1 dB per third-octave band
and then flattens: below the knee the standard is asking for a *constant*
phase match, and above it for a constant index. The knee sits at 250 Hz for
the three class 1 columns and for the class 2 processor, and at 630 Hz for the
class 2 probe and the class 2 complete instrument, which is also where the
table stops stepping in whole decibels (the instrument goes 14 dB at 315 Hz,
14.5 dB at 400 Hz, 15 dB at 500 Hz). It is also why a
tenth of a degree of channel mismatch is a demanding specification, and why a
probe must be verified with the spacer it will actually be used with.

## Sound power at discrete points (ISO 9614-1)

Everything above qualifies a measurement. ISO 9614-1 is the part that turns it
into a sound power level, and it is the ordinary way of using a p-p probe:
hold it still at each of $N$ points, one per segment of a surface enclosing
the source, and read the signed normal intensity there. The partial power of a
segment and the sound power of the source are then (Formulae (11) and (12)):

$$
P_i = I_{\mathrm{n}i} \, S_i, \qquad
L_W = 10 \log_{10} \frac{\sum_{i=1}^{N} P_i}{P_0},
\qquad P_0 = 10^{-12}~\mathrm{W}
$$

Formula (12) prints without the absolute-value bars that the general
definition (Formula (8)) carries, because clause 9.2 disposes of the negative
case instead: **the method is not applicable to a band in which the sum is
negative**. One segment carrying inward flow is a different matter, and is
normal; it is what $F_3$ measures.

A.2.3 makes a second refusal, and on a different quantity: where
$\sum_i I_{\mathrm{n}i}$ is negative, "the test conditions do not satisfy the
requirements of this part of ISO 9614 in that frequency band". That sum is
unweighted over the $N$ positions, while clause 9.2 weights each segment by
its area, so equal segments make the two refusals agree and unequal ones let
them part company: a band clause 9.2 keeps, with a positive total power and a
finite level, can still be one A.2.3 refuses. Its Annex A indicators come back
`NaN` and the determination warns, because nothing else in the result flags
it.

Both refusals are on a sum that is **not positive**, which is wider than the
word the clauses use. A sum of exactly zero is not negative and is refused all
the same: clause 9.2's level would be $10 \lg 0$, and A.2.3's mean is the
denominator of equations (A.7) to (A.9), so neither has anything to report
there.

Clause 8.2 sizes the position set: at least one position per square metre and
at least ten in all, distributed as evenly as the segment areas allow. Both
relaxations the clause offers (one position per 2 m² where extraneous noise is
significant, fifty positions over a surface larger than 50 m²) end at fifty
positions, so a sparser set than that is worth saying so about, and the
determination warns.

```python
import numpy as np
from phonometry import emission

# Measurement surface: a 2.0 m x 1.8 m x 1.4 m box over a reflecting floor,
# five faces and 14.24 m2 in all, sampled at 16 positions.
segment_areas = np.array([0.9] * 4 + [0.9333] * 6 + [0.84] * 6)
frequencies = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])

# The field: nearly uniform pressure, a reactivity that grows towards low
# frequency, and two positions of the 125 Hz band through which power flows
# back in.
rng = np.random.default_rng(9614)
reactivity = np.array([9.5, 7.0, 5.0, 4.0, 3.2, 3.0])
pressure_levels = 82.0 + rng.normal(0.0, 0.6, (16, 6))
band_mean = 10.0 ** ((82.0 - reactivity) / 10.0) * 1e-12
normal_intensity = band_mean * (1.0 + rng.normal(0.0, 0.22, (16, 6)))
normal_intensity[:2, 0] = -0.4 * band_mean[0]

power = emission.sound_power_intensity_points(
    normal_intensity,
    segment_areas,
    pressure_levels=pressure_levels,
    pressure_residual_index=19.0,
    frequencies=frequencies,
    fraction=1,
)
print(np.round(power.sound_power_level, 1))  # [83.3 86.8 88.1 89.6 90.4 90.4]
print(round(power.sound_power_level_a, 1))   # 96.1 dB(A)
print(round(power.surface_area, 2), power.n_positions)   # 14.24 16
```

### How the measurement goes

The pieces above and below are one procedure, and clause 8 runs it in this
order. The plate shows the surface and the loop the steps walk.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_intensity_discrete_points_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_intensity_discrete_points.svg" alt="Two panels. Left, a dashed box drawn as the measurement surface on a hatched reflecting floor, with the source standing inside it, set back from the front face; the faces in view are cut into segments, two across and three up on the front, three up on the side and two on the top, with a ringed dot at the position held in each, none of them on the source, red arrows leaving the left-hand edge for the normal intensity, a p-p probe at the middle position of the side face with its two microphones either side of the position on the normal to that face and its handle outside, and a dimension of more than 0.5 m on the floor from the source's front face to the surface. Four notes under it: at least one position per square metre and at least ten in all, spread evenly by segment area; the probe held still at each one with its axis normal to the surface; a hard floor closes the surface, with no positions on it and its area left out; more than 0.5 m from the source on average. Right, the scheme of Figure B.1 as a column: a first box for the short-time normal intensity at one typical position on the surface, giving F1; the gate F1 at most 0.6; a box for the normal intensity and the sound pressure level at the N positions; then three gates in order, Ld greater than F2 as criterion 1, F3 minus F2 at most 3 dB, and N greater than C times F4 squared as criterion 2. Each gate has a red no exit to its action codes, e, a or b, a or b, c or d, and all four return up the right-hand side to the first box. The last yes reaches a green box, grade reached and stated, with F1 evaluated again before and after. A legend lists what each Table B.3 action changes: a moves the surface closer, to 0.25 m at the least, or out to 1 m; b shields the surface or cuts the reflections; c adds positions spread evenly; d moves the surface farther out or adds positions on it; e asks for a steadier field or longer at each position" width="92%"></picture>

*The surface clause 8.2 asks for, and the loop Annex B closes around it. An
action never leads to the gate below it: it changes the surface, the positions
or the field, and the measurement starts again.*

1. **Check the instrument on the day.** The residual index of the probe with the
   spacer about to be used, both channels calibrated, and the reversal check on
   the surface itself (clause 6.2.2) are the three panels of *Measuring the
   residual index, and checking the probe* above.
2. **Lay out the surface (clause 8.2).** Enclose the source in a simple shape
   (Note 7 prefers a parallelepiped, a hemisphere, a cylinder or a half
   cylinder) whose average distance from the source is more than 0.5 m. A hard
   floor or wall may close it: no intensity is measured there and its area
   stays out of the sum. Cut the rest into segments, with at least one
   position per square metre and at least ten in all, spread as evenly as the
   segment areas allow.
3. **Run the initial test at one typical position on that surface (clause
   8.2).** Sample the normal intensity there $M$ times with a short averaging
   time and form $F_1$. Note 9 recommends $M = 10$ and 8 s to 12 s per sample,
   or a whole number of cycles when the signal is periodic. Above 0.6, Table
   B.3 asks for action (e) before the surface is measured.
4. **Measure at every position.** Hold the probe still on the surface with its
   axis normal to it, and read the normal intensity level and the sound
   pressure level in every band. Clause 8.1 sets how long: for white noise
   through a filter of bandwidth $B$, an averaging time $T$ with $BT \ge 400$
   keeps the error in the intensity within 5 % at 95 % confidence, which is
   about 17 s in the 100 Hz one-third-octave band and under 2 s at 1 kHz, and a
   cyclic signal needs more care than that. Stay off the probe axis while it
   averages (clause 5.4).
5. **Compute $F_2$, $F_3$ and $F_4$ and walk the gates of Figure B.1,** in the
   order of the table in *Which grade the determination reaches* below. Act on
   the first one that fails, with the action Table B.3 prints for it, and
   measure again. Action (a) moves the surface: in to an average of 0.25 m at
   the least where extraneous noise or reverberation is the trouble, out to
   1 m where neither is.
6. **Evaluate $F_1$ again immediately before and after each surface** (B.1.4):
   the field has to hold steady for as long as the surface takes.
7. **State the grade reached (clause 10.6) and the bands left out.** A band
   that fails criterion 1 or criterion 2 drops out of the A-weighted
   determination, and the report says so (clause 10.5 b). Where repeated
   action cannot satisfy the criteria, clause 8.4 has the test recorded as a
   null result, with the reasons.

### The sign is in the print, not in the number

ISO 9614-1 never prints a signed level. A normal intensity level is written
`XX dB` when the flow through the segment is outward and `(-) XX dB` when it is
inward, with `XX` a positive number in both cases (clause 3.5, and the two
unnumbered equations of clauses 9.1 and A.2.3):

$$
I_{\mathrm{n}i} = I_0 \times 10^{XX/10}, \qquad
I_{\mathrm{n}i} = -I_0 \times 10^{XX/10}, \qquad
I_0 = 10^{-12}~\mathrm{W/m^2}
$$

So a caller reading a printed table has to carry the sign separately, which is
what the `negative` argument is for. It broadcasts, so one position of a
surface can flow inward while the rest flow outward:

```python
inward = emission.normal_intensity_from_levels(66.0, negative=True)
print(f"{inward:.3e}")                       # -3.981e-06 W/m2, flowing in
```

### Which grade the determination reaches

Annex B numbers **two** criteria, not three. Figure B.1 gates the
determination on four questions, in this order, and Table B.3 says what to
change when each one fails:

| Gate | Where | Action when it fails |
| --- | --- | --- |
| $F_1 \le 0.6$ | Table B.3 | (e) |
| $L_\mathrm{d} > F_2$ (criterion 1) | Formula (B.1) | (a) or (b) |
| $F_3 - F_2 \le 3$ dB | Figure B.1 | (a) or (b) |
| $N > C F_4^2$ (criterion 2) | Formula (B.2) | (c) or (d) |

Only the first failing gate is acted on: every action box in Figure B.1
returns to the next measurement rather than to the gate below it, so
`required_actions()` reports one action set per band and stops there. Two
codes mean the standard offers a choice, which is how Table B.3 prints them
("a **or** b").

```python
print(power.dynamic_capability_index[0])     # 9.0 dB (Ld = 19 - 10)
print(np.round(power.f2, 1))                 # [9.6 6.8 5.3 3.9 3.1 3.3]
print(power.criterion_1)      # [False  True  True  True  True  True]
print(list(power.achieved_grade))
# ['none', 'precision', 'precision', 'precision', 'precision', 'precision']
codes = ["".join(a.value for a in band) for band in power.required_actions()]
print(codes)                                 # ['ab', '', '', '', '', '']
print(power.required_actions()[0][0].criterion)  # F2 > Ld or (F3 - F2) > 3 dB
```

The 125 Hz band is the interesting one. Its $F_2$ of 9.6 dB sits just above the
instrument's dynamic capability of 9 dB, so criterion 1 fails there and no
amount of averaging will fix it: Table B.3 offers moving the surface (a) or
shielding it (b). Clause 10.5 b) then omits that band from the A-weighted
determination and asks for the omission to be stated, which
`a_weighting_omitted_bands` is:

```python
print(power.a_weighting_omitted_bands)  # [ True False False False False False]
```

### Grade 3 is an A-weighted determination

Table B.2 tabulates the criterion-2 factor $C$ band by band for grades 1 and 2
and gives grade 3 one A-weighted value, 8, and no band column at all. Table
B.1 does the same with the error factor $\Delta$ (0.20 and 0.29 for all bands,
0.60 A-weighted) and Table 2 with the standard deviation $s$ of the
determination. Three tables agree, so this is the standard's design rather
than a gap in it: **a per-band determination reaches grade 1 or grade 2, and
grade 3 is reached, if at all, by the A-weighted sum**. Asking for a per-band
grade-3 figure raises rather than returning a plausible number.

```python
print(emission.position_count_factor("engineering", 1000.0,
                                     fraction=1))   # 29.0
print(emission.position_count_factor("survey"))             # 8.0 (A-weighted)
print(power.achieved_grade_a, round(power.field_nonuniformity_a, 2))
# precision 0.13
```

The A-weighted determination has a field non-uniformity of its own: B.1.2 sums
the A-weighted band intensities of each position into one intensity per
position and applies Formulae (A.8) and (A.9) to those, which is
`field_nonuniformity_a`.

The uncertainty of the result is Table 2's $s$, with footnote 1 placing the
true level within $\pm 2s$ of the measured one at 95 % confidence. Clause 10.6
says which row of the table to read it in: **the grade achieved** in the final
test, not the grade the determination set out for, so `expanded_uncertainty`
follows `achieved_grade` band by band. Five bands here reached grade 1 and
carry its figures; 125 Hz reached no grade, Table 2 prints no $s$ for that, and
what clause 10.5 c) offers such a band instead is the 95 % confidence interval
of Formula (B.3), which is also what accompanies a band recorded after failing
criterion 2:

```python
print(power.expanded_uncertainty)          # [nan  3.  3.  2.  2.  2.] dB
print(np.round(power.confidence_interval[0], 1))     # [-1.7  1.2] dB
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/discrete_point_qualification_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/discrete_point_qualification.svg" alt="Two stacked panels over six octave bands from 125 Hz to 4 kHz for a sixteen-position survey. Above, the positions criterion 2 requires, C times F4 squared, as a pair of bars per band for grade 1 and grade 2, against a dashed line at the sixteen positions measured: the requirement grows with frequency, the grade-1 bar passes the line at 2 kHz and reaches 30 at 4 kHz, the grade-2 bar stays under it in every band, and the 125 Hz pair is greyed out because criterion 1 already failed there. A chip over each band names the grade reached: no grade, grade 1, grade 1, grade 1, grade 2, grade 2. Below, the 95 per cent confidence interval of Formula B.3 band by band, widening from about plus or minus half a decibel at 125 Hz to plus 1.3 and minus 1.9 decibels at 4 kHz" width="92%"></picture>

*The grade is a position budget, and it is spent band by band. The survey
drawn here is a second one, of a machine that radiates unevenly, and one
quantity sets both of its panels: the field non-uniformity $F_4$ decides how
many positions criterion 2 asks for, and how wide Formula (B.3) opens the
interval. Its field grows less uniform with frequency, as a source whose
radiation turns directional will, so the top two bands ask more than the
sixteen positions measured at grade 1 and settle for grade 2, while 125 Hz
never reaches criterion 2 at all: its $F_2$ is already above the instrument's
$L_\mathrm{d}$, and Figure B.1 sends it to an action box instead. Grade 3 is on
neither panel, because Table B.2 gives it no per-band $C$ to draw.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import emission

# The figure's own survey, which is not the example above: sixteen positions
# over a 1.2 m x 0.8 m x 1.0 m machine on a reflecting floor, measured at the
# 0.5 m the standard asks for, so the box is 2.2 m x 1.8 m x 1.5 m and
# 15.96 m2. The field is written from its two indicators rather than drawn at
# random. F2 widens towards low frequency as the field turns reactive; F4
# widens towards high frequency as the radiation grows directional and the
# flow concentrates on part of the surface, which is the growth criterion 2 is
# about.
freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
areas = np.concatenate([np.full(4, 3.96 / 4),    # top, 2.2 m x 1.8 m
                        np.full(6, 3.3 / 3),     # the two long sides
                        np.full(6, 2.7 / 3)])    # the two ends
surface_pressure = 84.0
nonuniformity = np.array([0.25, 0.30, 0.38, 0.45, 0.58, 0.72])   # target F4
pressure_intensity = np.array([11.5, 8.0, 6.0, 4.5, 3.5, 3.0])   # target F2
rng = np.random.default_rng(9614)
spread = rng.normal(0.0, 1.0, (areas.size, freqs.size))
spread = (spread - spread.mean(axis=0)) / spread.std(axis=0, ddof=1)
mean_intensity = 10.0 ** ((surface_pressure - pressure_intensity) / 10.0) * 1e-12
normal_intensity = mean_intensity * (1.0 + nonuniformity * spread)

survey = emission.sound_power_intensity_points(
    normal_intensity, areas,
    pressure_levels=np.full((areas.size, freqs.size), surface_pressure),
    pressure_residual_index=20.0,    # Ld = 20 - 10 = 10 dB (Table 1, octaves)
    frequencies=freqs, fraction=1,
)

# One line — the band sound power spectrum, with the bands outside the method
# hatched and the A-weighted total in the title:
survey.plot()
plt.show()

# The qualification figure above, by hand, from the fields the result carries
# and the Table B.2 factor the module exposes.
bands = np.arange(freqs.size)
required = {
    grade: np.array([emission.position_count_factor(grade, float(f),
                                                    fraction=1)
                     for f in freqs]) * survey.f4 ** 2
    for grade in ("precision", "engineering")
}
fig, (axt, axb) = plt.subplots(2, 1, sharex=True)
for offset, grade, color in ((-0.18, "precision", "#1f77b4"),
                             (+0.18, "engineering", "#2ca02c")):
    axt.bar(bands + offset, required[grade], width=0.36, color=color)
axt.axhline(survey.n_positions, color="#d62728", linestyle="--")
axt.set_ylabel("Positions required, $C F_4^2$")
interval = survey.confidence_interval
axb.errorbar(bands, np.zeros_like(bands, dtype=float),
             yerr=np.vstack([-interval[:, 0], interval[:, 1]]), fmt="o", capsize=6)
axb.set_ylabel("95 % interval [dB]")
axb.set_xticks(bands)
axb.set_xticklabels([f"{f:g}" for f in freqs])
axb.set_xlabel("Frequency [Hz]")
plt.show()
```

</details>

### Spending fewer new positions when the power is concentrated

Where criterion 1 holds, criterion 2 does not and $F_3 - F_2 \le 1$ dB, little
power is flowing inward, so most of it may be leaving through a minority of
the segments. Clause 8.3.2 and B.1.3 make that testable: rank the positive
partial powers, take the top segments until more than half the total power is
accounted for, and require that subset to be fewer than half the segments.
Then evaluate the field non-uniformity separately over the subset and over the
remainder and size the new positions with Formula (B.4):

$$
N^* \ge 4 \left[ \frac{F_4(\alpha)}{\Delta_\alpha} \right]^2, \qquad
\Delta_\alpha = \frac{1}{\alpha} \left[ \Delta - (1 - \alpha)
\frac{2}{\sqrt{N_{1-\alpha}}} F_4(1 - \alpha) \right]
$$

$\Delta_\alpha$ is the share of the Table B.1 error budget left for the subset
once the remainder, measured at its existing density, has taken its own, so a
remainder too non-uniform to leave anything over exhausts the budget and the
procedure cannot help. That case is refused, and so are three others: no
subset satisfying B.1.3's two conditions, a subset of a single segment (over
one position Formula (A.8) has no spread, so Formula (B.4) has no $F_4(\alpha)$
to square), and a remainder whose own algebraic mean is not positive. Each
refusal says which of the four it is. None of them names a row of Table B.3:
where the subset cannot be found, B.1.3 asks for "alternative appropriate
actions to increase the accuracy of sound power determination according to
table B.3", and where the selective modification cannot be implemented, clause
8.3.2 asks for "alternative appropriate action according to B.2 and table
B.3". Which row applies also turns on criterion 2 and on $F_3 - F_2$, and
`partial_power_concentration` is given neither.

```python
# One band, twelve segments, most of the power through the first four.
concentrated = np.array([3.0e-5, 2.4e-5, 1.8e-5, 1.4e-5] + [8.0e-6] * 8)
subset = emission.partial_power_concentration(concentrated, np.full(12, 1.0))
print(subset.n_subset_positions, round(subset.power_fraction, 2))   # 4 0.57
print(subset.n_additional_positions)                                # 2
```

## Choosing the probe

Two decisions are made before any data is taken: where the measurement surface
can be placed, and which spacer goes on the probe.

### Reactive fields near sources

Close to a source the field turns **reactive**: pressure and particle
velocity drift toward quadrature, so a large pressure carries little net
flow. For a small source the quadrature component grows as $1/(kr)$; at
100 Hz and 0.25 m from the source it is already about twice the active one,
and $\delta_{pI}$ climbs just as it does in the standing wave of the
two-panel figure at the top of this page.
The same happens between a machine and a hard reflecting surface, and in
reverberant rooms where the diffuse field raises pressure without
transporting energy outward. This is why ISO 9614-1 keeps the measurement
surface on average more than 0.5 m away from the source (clause 8.2), and
why, when a
scan fails the dynamic-capability criterion, moving the surface outward or
adding absorption to the room usually lowers $F_2$ below $L_\mathrm{d}$ more cheaply
than better hardware.

### Choosing the spacer

The spacer sets both ends of the usable band, in opposite directions:

- **The top end is geometry.** The finite difference underestimates the
  gradient by $\sin(k\Delta r)/(k\Delta r)$, so the ceiling scales as
  $1/\Delta r$: `max_valid_frequency` $\approx 0.1\,c/\Delta r$ keeps the
  bias within about 0.3 dB,
  giving roughly 5.7 kHz for a 6 mm spacer, 2.9 kHz for 12 mm and 690 Hz
  for 50 mm (`bias_correct=True` undoes the known bias somewhat beyond
  that).
- **The bottom end is phase.** A progressive wave puts only
  $360\,f\,\Delta r/c$ degrees of true phase across the spacer, 0.8° at 63 Hz
  over 12 mm, while the channel mismatch stays fixed. Lowering the frequency
  shrinks the signal, not the error, so the margin over $\delta_{pI0}$
  collapses at low frequency. A larger spacer buys back that margin: the
  IEC 61043 residual-index requirements scale as
  $10\log_{10}(\Delta r/25\ \text{mm})$, so doubling the spacer is worth 3 dB of
  low-frequency margin.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/spacer_bandwidth_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/spacer_bandwidth.svg" alt="Two stacked panels against frequency. Above, the finite-difference bias for 6, 12 and 50 mm spacers, each falling away from 0 dB and crossing the dashed minus 0.3 dB line exactly at its own maximum valid frequency of 5.72, 2.86 and 0.69 kHz. Below, the residual-index margin each spacer inherits relative to the 25 mm separation IEC 61043 Table 2 is written for: minus 6.2 dB for 6 mm, minus 3.2 dB for 12 mm and plus 3.0 dB for 50 mm" width="92%"></picture>

*The two limits close in from opposite sides. The upper panel is geometry: each
spacer's `max_valid_frequency` is exactly where its own bias curve crosses
−0.3 dB. The lower panel is the phase budget: the requirement moves with the
spacer by $10\log_{10}(\Delta r/25\ \text{mm})$, so a 50 mm probe starts 3 dB
better off than a 25 mm one and 9 dB better off than a 6 mm one. Where the two
panels leave a spacer usable is the band it may be trusted over.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np

# The bias comes out of sound_intensity itself: bias_correction is the
# compensating factor (k dr)/sin(k dr), so the bias is its reciprocal in dB.
fs, c = 48000, 343.0
rng = np.random.default_rng(61043)
x = rng.standard_normal(fs)
spectrum, bins = np.fft.rfft(x), np.fft.rfftfreq(fs, 1 / fs)

fig, (axt, axb) = plt.subplots(2, 1, sharex=True)
for dr in (0.006, 0.012, 0.050):
    p2 = np.fft.irfft(spectrum * np.exp(-2j * np.pi * bins * dr / c), fs)
    res = emission.sound_intensity(x, p2, fs, spacing_m=dr, fraction=3,
                                   limits=[20.0, 12500.0])
    usable = res.frequencies < c / (4.0 * dr)      # drop the clamped bands
    axt.semilogx(res.frequencies[usable],
                 -10.0 * np.log10(res.bias_correction[usable]),
                 label=f"{dr * 1000:.0f} mm")
    axt.axvline(res.max_valid_frequency, linestyle=":")
    axb.semilogx(res.frequencies,
                 np.full(res.frequencies.shape, 10.0 * np.log10(dr / 0.025)))
axt.axhline(-0.3, linestyle="--")
axt.set(ylabel="Bias [dB]", ylim=(-2.4, 0.35))
axb.set(xlabel="Frequency [Hz]", ylabel="δpI0 margin re 25 mm [dB]")
axt.legend()
plt.show()
```

</details>

No single spacer covers the full audio range: 6 mm suits high-frequency
work, 50 mm low-frequency work, and the common 12 mm covers the mid band.
Wide-band surveys are measured twice with two spacers and the band results
merged; whichever spacer is fitted, verify $\delta_{pI0}$ with that spacer in
place, since the index belongs to the probe-spacer-analyzer chain, not to
the microphones alone.

## `sound_intensity()` parameters

| Parameter | Type | Units | Range / default | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `p1`, `p2` | 1D arrays | Pa | equal length | Microphone closer to the source first; reversing them flips the sign |
| `fs` | int | Hz | > 0 | |
| `spacing_m` | float | m | > 0 | Microphone separation $\Delta r$ (typ. 6/12/50 mm) |
| `density` | float | kg/m³ | default `1.204` | Air density |
| `speed_of_sound` | float | m/s | default `343.0` | Speed of sound (bias/validity estimates) |
| `fraction` | int, optional | — | `1`, `3` or `None` (default) | Octave/third-octave band integration |
| `limits` | list, optional | Hz | default library band range | Band analysis limits |
| `bias_correct` | bool | — | default `False` | Apply the per-bin $(k\Delta r)/\sin(k\Delta r)$ correction (IEC 61043 §7.3) before summing, so band/broadband totals stop under-reading as $f \to$ `max_valid_frequency`; bins past the first null are left uncorrected. The per-band `bias_correction` factor is reported either way |

See [Theory](../../reference/theory/signal-analysis.md) for the derivations and [Calibration](../../signals/metrology/calibration.md)
for absolute scaling of the two channels.

## What this guide covers

- **Covered.** IEC 61043:1993 (EN 61043:1994) for the two-microphone cross-spectral intensity
  estimator of `sound_intensity`, the finite-difference bias correction and its
  usable-bandwidth bound (clause 7.3, Table 3), the residual pressure-intensity
  index $\delta_{pI0}$ as the instrument's phase-error floor, and the instrument
  grading built on it: the Table 2 minima per band for probes, processors and
  instruments with the Note 1 separation rule, the clause 6.1 frequency ranges
  and the clause 8 component-combination rule (`verify_intensity_class`,
  `residual_index_limits`, `instrument_class_from_components`), plus the
  $\delta_{pI0}$ to phase-mismatch conversion in both directions. ISO
  9614-1:1993 for the Annex A field indicators $F_1$ to $F_4$
  (`temporal_variability_indicator`, `field_indicators`) with the Table B.3
  limit on $F_1$, and the Annex B dynamic-capability criterion
  (`dynamic_capability_index`); and its own discrete-point sound-power
  determination, clauses 8 and 9, which sums the partial powers
  $I_{\mathrm{n}i} \cdot S_i$ into $L_W$ (Formulae (11) and (12)) and qualifies
  it against Annex B: criterion 1, the inward-flow gate of Figure B.1 and
  criterion 2 with the Table B.2 factor $C$, the Table B.3 actions, the Formula
  (B.3) confidence interval, the Table 2 uncertainty and the optional
  concentration procedure of clause 8.3.2 (`sound_power_intensity_points`,
  `position_count_factor`, `determination_standard_deviation`, `error_factor`,
  `normal_intensity_from_levels`, `partial_power_concentration`).

- **Not covered.** The residual-intensity *test* of IEC 61043 is not performed by the library:
  $\delta_{pI0}$ is a value the caller measures on their own probe-analyzer
  chain, with the spacer that will be fitted, and supplies: the procedure is in
  *Measuring the residual index* above, and what phonometry does with the number
  is grade it against Table 2. The before-use check of clause 14 and the ISO
  9614-2 probe-reversal test are likewise procedures, not functions.

## See also

- [Sound Power by Intensity Scanning](sound-power-intensity.md): the ISO 9614-2/-3 routes that consume $\delta_{pI}$, the field indicators and the dynamic capability.
- [Sound Power](sound-power.md): choosing between the intensity, pressure and reverberation-room routes.
- [Sound power from surface vibration](vibration-sound-power.md): the ISO/TS 7849-2 radiation factor needs an intensity-measured power.
- [Calibration](../../signals/metrology/calibration.md): the absolute scaling of the two channels the estimator assumes.
- [Theory: signal analysis](../../reference/theory/signal-analysis.md): the cross-spectral derivation behind $I(f) = -\mathrm{Im}\{G_{12}\}/(2\pi f \rho_0 \Delta r)$.
- API reference: [`emission.intensity`](https://phonometry.dev/reference/api/power/intensity/).
- Theory: [Sound intensity (IEC 61043)](../../reference/theory/signal-analysis.md#sound-intensity-iec-61043): the finite-difference approximation behind a p-p probe and the errors it commits.

## References

- **Asociación Española de Normalización y Certificación. (1999).** *Electroacústica — Instrumentos para la medida de la intensidad acústica — Medida por medio de un par de micrófonos de presión* (UNE-EN 61043:1999).
  The Spanish adoption of IEC 61043:1993, read beside it. Its clause 6.1 gives class 2 processors only the octave-band range, where the English text also allows one-third octave bands: a defect of the translation that the errata registry records. The library implements the English text.
- **Asociación Española de Normalización y Certificación. (2010).** *Acústica — Determinación de los niveles de potencia acústica de las fuentes de ruido a partir de la intensidad del sonido — Parte 1: Medición en puntos discretos* (UNE-EN ISO 9614-1:2010).
  The Spanish adoption of ISO 9614-1:1993, read beside it. The errata registry records four places where its text departs from the original (clauses 9.1, 10.5 c) and A.2.3, and Note 11 to B.1.3); the library implements the ISO text.
- **Fahy, F. J. (1995).** *Sound intensity* (2nd ed.). E&FN Spon. <https://doi.org/10.4324/9780203475386>
  ISBN 978-0-419-19810-9. The monograph on the subject: active and reactive intensity, the p-p estimator and the phase-mismatch error budget behind this page.
- **International Electrotechnical Commission. (1993).** [*Electroacoustics — Instruments for the measurement of sound intensity — Measurements with pairs of pressure sensing microphones*](https://webstore.iec.ch/en/publication/4353) (IEC 61043:1993).
  Adopted in Europe as EN 61043:1994. The instrument standard: the two-microphone cross-spectral estimator, the residual-intensity test behind δpI0, the Table 2 minimum residual index per band for probes, processors and instruments in class 1 and class 2 with its +10 lg(x/25) separation rule (Note 1), the processor frequency ranges (clause 6.1), the component-combination rule (clause 8), and the finite-difference bias correction with its usable-bandwidth bound (clause 7.3, Table 3).
- **International Organization for Standardization. (1993).** [*Acoustics — Determination of sound power levels of noise sources using sound intensity — Part 1: Measurement at discrete points*](https://www.iso.org/standard/17427.html) (ISO 9614-1:1993).
  The pressure-intensity index, the Annex A field indicators F1 to F4 (F1 from equations (A.1)-(A.2), evaluated in the initial test of clause 8.2 and again per B.1.4), the Table B.3 temporal-variability limit, the dynamic-capability criterion (Annex B) and the 0.5 m surface-distance rule.
