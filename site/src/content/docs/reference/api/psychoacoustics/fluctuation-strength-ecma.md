---
title: "psychoacoustics: fluctuation strength (Sottek model)"
description: "Psychoacoustic fluctuation strength per ECMA-418-2:2025 (4th ed., Clause 9)."
sidebar:
  label: "fluctuation_strength_ecma"
---

Every name on this page is published by `phonometry.psychoacoustics`: `from phonometry import psychoacoustics`, then `psychoacoustics.<name>`.

Psychoacoustic fluctuation strength per ECMA-418-2:2025 (4th ed., Clause 9).

Clean-room implementation of the fluctuation-strength signal chain of
ECMA-418-2:2025 (Clause 9, Sottek Hearing Model). The shared auditory
front-end (Clause 5: outer/middle-ear filter, 53-band auditory filter bank,
compressive nonlinearity of Formulae 23-25) is reused from
[`phonometry.psychoacoustics.loudness.ecma`](/reference/api/psychoacoustics/ecma/); this module adds the
fluctuation-strength chain, which mirrors the roughness chain of Clause 7 but
replaces the DFT-based envelope analysis with High-resolution Spectral
Analysis (HSA):

* fluctuation-strength zero-padding (Clause 5.1.2.2) and segmentation
  (Clause 5.1.5.2) with the fixed block/hop $s_\mathrm{b} = 65536$ /
  $s_\mathrm{h} = 16384$
  (Clause 9.1.1);
* the Hilbert envelope of each critical-band block and a factor-32
  downsampling to 1500 Hz (Clause 9.1.2, Formula 119);
* the envelope-dependent analysis windows with quieter-period detection
  (Clause 9.1.3, Formula 120);
* the HSA of the windowed envelopes: a least-squares fit of window-kernel
  spectral line pairs to the k = 0..48 DFT bins (Clause 9.1.4,
  Formulae 121-142);
* the identification of prominent spectral line pairs from the local maxima
  of the power spectrum and the local minima of the HSA error over a
  logarithmic modulation-rate grid (Clause 9.1.5, Formulae 143-146);
* the band-pass modulation-rate weighting (Clause 9.1.6, Formulae 147-148),
  the damped-Newton fine tuning of the dominant modulation rate
  (Clause 9.1.7, Formulae 149-152), the harmonic analysis (Clause 9.1.8,
  Formulae 153-156) and the centre-of-gravity weighting (Clause 9.1.9,
  Formulae 157-158);
* the scaling with the HSA-based specific loudness (Clause 9.1.10,
  Formulae 159-161); and
* the interpolation to 50 Hz, the distribution-dependent nonlinear transform
  with the calibration constant `c_F`, the first-order smoothing
  (Clause 9.1.11, Formulae 162-168) and the aggregation into the average
  specific fluctuation strength F'(z) (Clause 9.1.12), the time-dependent
  fluctuation strength F(l50) (Clause 9.1.13, Formula 169) and the
  representative 90th-percentile single value F (Clause 9.1.14).

A recording of two channels is combined by the quadratic mean of
Formula (170) (Clause 9.1.15), taken on the time-dependent specific
fluctuation strength F'(l50, z) of each channel before the aggregation.

The calibration constant `c_F` of Formula (163) is the standard's tabulated
value (not reverse-fit). Clause 9 defines its reference sound, a 1 kHz
carrier 100 %-amplitude-modulated at 4 Hz with an overall sound pressure
level of 60 dB SPL, as 1 vacil_HMS; the chain gives it 0.99579 vacil_HMS in
the steady state, 0.42 % low. The single value is the 90th percentile of
F(l50) after the smoothing of Formula (168), whose time constant is 0.75 s,
so a short signal reads less while that percentile still sits on the rise:
0.9931 for 5 s, 0.99572 for 8 s, and 0.99579 from 12 s on. Footnote 47
allows a +/-0.25 % adjustment of c_F, which is not used; it moves F by
about as much, so it would bring the steady state only to 0.99828, and the
calibration is not met within that allowance. The errata registry records
the miss as a defect of the text.

No departure from the text causes the residual. Two open implementations
of Clause 9, the `sottek_hearing_model` package of Lotinga and another
port, read 0.99369 and 0.99376 on the same signal, and differ from this one
in a single place: the centre of gravity of Formula (158) divides by the
summed amplitudes plus 1e-12, where the text prints epsilon_0, the machine
epsilon. At the Pa^2 scale of those amplitudes 1e-12 pulls the centre of
gravity off the dominant rate in the weak bands, the bandwidth weighting
w_bw rises (to 1.026 in the bands at the edges of the excitation) and F
falls by 0.2 %. Run with the machine epsilon, the second agrees with this
chain stage by stage (band powers, line-pair amplitudes and the HSA-based
specific loudness of every band) to about 2e-6 relative and gives the same
0.99579; with 1e-12 in that one place, this chain reads 0.99376 too.

Formula (158) is why so little matters so much. It takes the distance between
the centre of gravity and the dominant rate to the power 0.43461, and for a
sound modulated at a single rate that distance is zero but for epsilon_0:
there the power has an infinite slope. Without the epsilon the signal reads
0.99585, so the miss is the text's. Moving that distance by 2e-6 Hz, 1e-5 Hz
or 2e-5 Hz in every band and block gives 0.99806, 1.00030 or 1.00186, so a
program that holds the centre of gravity to no better than a
hundred-thousandth of a hertz can read 1 without being any closer to the text,
and one that takes the epsilon of single precision, 1.19e-7, reads 0.85354.

The level convention follows Clause 7/9 as established for the roughness
metric: the stated 60 dB is the overall RMS level of the modulated signal,
not the carrier level.

Clause 9 interpretation notes (all resolved by internal consistency and
pinned by the calibration signal; the confirmed defects are recorded in
`docs/ERRATA.md`):

* Formula (127) prints the phase factor
  $\exp(-j 2\pi f_n (\tilde{s}_\mathrm{b} - n_\mathrm{ze} + n_\mathrm{zb} - 1))$; the DFT of
  the rectangular analysis window requires $\pi$
  in place of $2\pi$ (with $2\pi$ the HSA cannot reproduce the
  very
  spectra it fits, breaking the exact-recovery property claimed for it).
* Formula (144) subtracts 1 from the three-bin centroid before scaling by
  `delta_f`; with the 0-based bin convention stated below Formula (122)
  (bin k maps to $k \tilde{r}_\mathrm{s} / \tilde{s}_\mathrm{b}$) that offset shifts
  every modulation
  rate one bin low, so the centroid is used without the offset.
* Clause 9.1.7 states the Newton constants (differential step 1e-5, damped
  step cap 2e-4, stop tolerance 1e-7) without units; read in Hz they cap the
  total displacement at 2e-3 Hz, which makes the fine tuning inert and the
  failure check against 1.25 * delta_f (~0.92 Hz) unreachable. They are
  self-consistent as normalized frequencies (f / r~_s), which is how this
  module applies them.
* The amplitude of a spectral line pair (Formulae 146-147, 155, 157-160) is
  taken as the squared magnitude of the half-line solution components of
  Formula (123), $x_{2m}^2 + x_{2m+1}^2 = |\hat{p}_m|^2 / 4$: with
  that reading
  Formula (160) is exactly the RMS of the modelled band signal (the loudness
  chain of Formulae 22-23 applied to the harmonic complex) and the tabulated
  c_F reproduces the calibration signal.
* The \< 0.125 Hz discard of Clause 9.1.7 names `f_c,1,opt`; it is applied
  here to the rate that survives the failure check (the original
  `f~_c,imax` when the fine tuning was cancelled), since discarding a
  block on a diverged optimizer output would drop healthy modulation.
* For signals shorter than the ~0.74 s transient (fewer than 37 frames at
  50 Hz), the Clause 9.1.12/9.1.14 discard of l50 = 0..35 would leave no
  frames; the aggregation then falls back to all frames instead of
  reporting an empty (zero) result.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## EcmaFluctuationStrength

```python
EcmaFluctuationStrength(
    fluctuation_strength: float,
    specific_fluctuation_strength: NDArray[np.float64],
    bark: NDArray[np.float64],
    frequencies: NDArray[np.float64],
    times: NDArray[np.float64],
    fluctuation_strength_vs_time: NDArray[np.float64],
    specific_fluctuation_strength_vs_time: NDArray[np.float64],
    field: Literal['free', 'diffuse'],
    *,
    left_ear: EcmaFluctuationStrength | None = None,
    right_ear: EcmaFluctuationStrength | None = None,
)
```

Result of an ECMA-418-2:2025 (Sottek) fluctuation-strength calculation.

`fluctuation_strength` is the single representative fluctuation
strength F in vacil_HMS (the 90th percentile of F(l50), Clause 9.1.14).
`specific_fluctuation_strength` is the average specific fluctuation
strength F'(z) in vacil_HMS/Bark_HMS over the 53 auditory bands
(Clause 9.1.12), with `bark` the critical-band-rate scale z
(0.5..26.5 Bark_HMS) and `frequencies` the band centre
frequencies F(z). `times` and `fluctuation_strength_vs_time` hold the
time-dependent fluctuation strength F(l50) at 50 Hz (Formula 169);
`specific_fluctuation_strength_vs_time` is the time-dependent specific
fluctuation strength F'(l50, z) (Formula 168) of shape
`(n_times, 53)`. `field` records the assumed sound field.

`left_ear` and `right_ear` are `None` unless the recording had two
channels. They are then the results of each channel heard at both ears,
and the fluctuation strength of the whole comes from the quadratic mean of their
time-dependent specific values (Formula 170, Clause 9.1.15).

### EcmaFluctuationStrength.plot()

```python
EcmaFluctuationStrength.plot(
    ax: None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

EcmaFluctuationStrength.plot(
    ax: Axes,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the fluctuation-strength result (see `phonometry._plot.psychoacoustics`).

Draws the time-dependent fluctuation strength F(l50) and a
specific-fluctuation-strength heatmap. Requires matplotlib
(the `[plot]` extra).

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## fluctuation_strength_ecma

```python
fluctuation_strength_ecma(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    field: Literal['free', 'diffuse'] = 'free',
) -> EcmaFluctuationStrength
```

Psychoacoustic fluctuation strength per ECMA-418-2:2025 (Clause 9).

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Calibrated sound pressure signal in pascals. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), which is where "calibrated" comes from without arithmetic: this model reads absolute levels, so an uncalibrated record is taken as if one digital unit were one pascal and the answer is wrong by however far that is from true. One channel is the same sound at both ears; two, of shape `(2, samples)` or, in a bare array, `(samples, 2)`, are the left and the right ear of a binaural recording, which must come equalized to the free or to the diffuse field, whichever `field` names (Clause 5.1.3): as recorded it has passed an outer ear already. |
| `fs` | Sampling rate in Hz. Signals not at 48 kHz are resampled (Clause 5.1.1). Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `field` | `"free"` (default) or `"diffuse"` sound field, selecting the outer/middle-ear filter of Clause 5.1.3. |

**Returns:** An [`EcmaFluctuationStrength`](/reference/api/psychoacoustics/fluctuation-strength-ecma/#ecmafluctuationstrength) with the single value F (Clause 9.1.14), the average specific fluctuation strength F'(z) (Clause 9.1.12) and the time-dependent fluctuation strength F(l50) (Formula 169).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for a signal that has neither one channel nor two, is empty or not finite, a non-finite or non-positive `fs`, or an unknown `field`. |
| TypeError | if `fs` is not a single number, `field` is not a text, or `x` is a list of [`Signal`](/reference/api/io/io/#signal) or holds a text or a value that is not a real number. |

A 1 kHz carrier 100 %-amplitude-modulated at 4 Hz with an overall level
of 60 dB SPL is 1 vacil_HMS by definition (Clause 9 calibration). With
the tabulated c_F of Formula (163) it reads 0.99579 vacil_HMS once the
90th percentile settles, by a 12 s signal: 0.42 % low, outside the
0.25 % footnote 47 allows the constant, as the text prints the chain.
The value hangs on the distance between two modulation rates that are
the same here, which Formula (158) takes to the power 0.43461: an error
of 1e-5 Hz in it gives 1.00030, so a program that reads 1 is no
closer to the text for it.

## PROMINENT_FLUCTUATION_STRENGTH_VACIL_HMS

*Constant* (`float`).

```python
PROMINENT_FLUCTUATION_STRENGTH_VACIL_HMS = 0.2
```
