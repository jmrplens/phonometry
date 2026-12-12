---
title: "psychoacoustics.loudness.moore_glasberg"
description: "Stationary loudness per ISO 532-2:2017 (Moore-Glasberg method)."
sidebar:
  label: "moore_glasberg"
---

Stationary loudness per ISO 532-2:2017 (Moore-Glasberg method).

Clean-room implementation of the spectral loudness model of ISO 532-2:2017,
which is neither the Zwicker method of ISO 532-1 nor the Sottek model of
ECMA-418-2.  The procedure of
Clause 7 (Figure 1) transforms a stationary sound spectrum into a loudness
value through five stages:

* the fixed outer-ear and middle-ear transfer functions that map the recorded
  spectrum to the spectrum at the cochlea (clauses 7.2, 7.3, Table 1);
* the level-dependent rounded-exponential (roex) auditory filter bank that
  turns that spectrum into an excitation pattern along the ERB-number scale
  (clause 7.4, Formulae 1-6), sampled at ERB-number `i` from 1.8 Cam to
  38.9 Cam in 0.1 Cam steps;
* the compressive transformation of excitation into specific loudness
  `N'(i)` in sone/Cam (clause 7.5, Formulae 7-9, Tables 2-4);
* the binaural inhibition model that combines the two ears (clause 8.1,
  Formulae 10-13); and
* the integration of specific loudness over the ERB-number scale to the total
  loudness `N` in sone, with the loudness level `L_N` in phon obtained by
  inverting the loudness/loudness-level relationship of Table 5 (clause 8.2).

The specific-loudness calibration constant `C` of Formula (7) is the value
tabulated by the standard (0.0617 sone/Cam); a 1 kHz tone at 40 dB SPL
presented binaurally in a free field yields 1.000 sone by definition of the
sone (clause 3.17), which this implementation reproduces without tuning.

The stationary method is spectrum-based.  [`loudness_moore_glasberg_from_spectrum`](/reference/api/psychoacoustics/moore-glasberg/#loudness_moore_glasberg_from_spectrum)
takes the exact sinusoidal-component representation of clauses 5.2/5.4,
[`loudness_moore_glasberg_from_third_octave`](/reference/api/psychoacoustics/moore-glasberg/#loudness_moore_glasberg_from_third_octave) takes the 29 one-third-octave
band levels of clause 5.5, and [`loudness_moore_glasberg`](/reference/api/psychoacoustics/moore-glasberg/#loudness_moore_glasberg) forms the
narrowband (FFT) line spectrum of a calibrated pressure signal and feeds it to
the exact sinusoidal-component method.

Each of the three takes the sound at one ear, or a different one at each ear.
The two spectra meet only in the binaural inhibition of clause 8.1, where the
sound at one ear makes the other a little less loud.  Annex A asks for caution
with monaural sounds and with sounds that differ at the two ears.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## loudness_moore_glasberg

```python
loudness_moore_glasberg(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    field: Literal['free', 'diffuse', 'eardrum'] = 'free',
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Literal['binaural', 'diotic', 'monaural'] = 'binaural',
) -> MooreGlasbergLoudness
```

Moore-Glasberg loudness of a calibrated stationary pressure signal.

Convenience wrapper around
[`loudness_moore_glasberg_from_spectrum`](/reference/api/psychoacoustics/moore-glasberg/#loudness_moore_glasberg_from_spectrum): the signal's narrowband
(FFT) line spectrum is formed and each bin is passed to the exact
sinusoidal-component method of ISO 532-2:2017 (clauses 5.2/5.4).  Because
the model computes the excitation pattern per spectral component
(Formula 5), a pure tone enters as a single line, so a calibrated 1 kHz
tone at 40 dB SPL yields 1.000 sone / 40 phon (the definitional anchor),
matching [`loudness_moore_glasberg_from_spectrum`](/reference/api/psychoacoustics/moore-glasberg/#loudness_moore_glasberg_from_spectrum).  The signal must be
calibrated so that `x` is the instantaneous sound pressure in pascals.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Calibrated pressure signal in pascals.  A 1-D signal is one sound, and `presentation` says which ears hear it; a recording of two channels, of shape `(2, samples)`, is the sound at the left ear and the sound at the right ear (a bare array of shape `(samples, 2)` is taken too).  Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), which is where "calibrated" comes from without arithmetic: this model reads absolute levels, so an uncalibrated record is taken as if one digital unit were one pascal and the answer is wrong by however far that is from true. |
| `fs` | Sampling rate in Hz (positive). Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `field` | `"free"` (default), `"diffuse"` or `"eardrum"`.  The first two add the outer ear to a recording made without the listener; for one made in the ear canals close to the eardrum, or with a head and torso simulator with ear canals, use `"eardrum"`, or the outer ear is counted twice. |
| `eardrum_transfer_function` | The difference in dB between the level at the tympanic membrane and the level given, as `(frequency_Hz, difference_dB)` pairs in ascending order of frequency, with `field="eardrum"`: the response of an earphone that is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a head and torso simulator from the field to its microphone (clause 7.2.5). A recording made with a simulator holds that response already, and needs at most the correction from its microphone to the eardrum of an average adult.  It acts at both ears, interpolated linearly over frequency and held beyond the ends (clause 7.2.6).  `None` (default) is a difference of zero. |
| `presentation` | `"binaural"` (default: both ears hear the sound, each its own channel when there are two), `"diotic"` (the same sound at both ears) or `"monaural"` (one ear only).  The last two take one channel. |

**Returns:** A [`MooreGlasbergLoudness`](/reference/api/psychoacoustics/moore-glasberg/#mooreglasbergloudness).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if `x` has neither one channel nor two, is empty or holds a value that is not finite, if two channels come with a `presentation` other than `"binaural"`, if `eardrum_transfer_function` comes with a `field` other than `"eardrum"`, or if `fs` is not positive. |
| TypeError | if `fs` is not a single number, `field` or `presentation` is not a text, or `x` is a list of [`Signal`](/reference/api/io/io/#signal) or `x` or `eardrum_transfer_function` holds a text or a value that is not a real number. |

## loudness_moore_glasberg_from_spectrum

```python
loudness_moore_glasberg_from_spectrum(
    components: NumericArrayLike,
    *,
    components_right: NumericArrayLike | None = None,
    field: Literal['free', 'diffuse', 'eardrum'] = 'free',
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Literal['binaural', 'diotic', 'monaural'] = 'binaural',
) -> MooreGlasbergLoudness
```

Moore-Glasberg loudness from a sinusoidal-component spectrum.

Implements the exact spectral input of ISO 532-2:2017 clauses 5.2/5.4:
the sound is specified as a set of discrete sinusoidal components, each a
`(frequency_Hz, level_dB_SPL)` pair (levels re 20 uPa in the stated
sound field).  Bands of noise can be represented by the equivalent set of
closely spaced components of clause 5.3.

**Parameters**

| Name | Description |
| :--- | :--- |
| `components` | `(frequency_Hz, level_dB)` pairs, as a sequence of pairs or an `(n, 2)` array.  An empty spectrum yields zero loudness. |
| `components_right` | The spectrum at the right ear, in the same form, when the two ears hear different sounds; `components` is then the left ear's.  The two need not share frequencies or length, and an empty one is a silent ear.  `None` (default) leaves it to `presentation` whether the right ear hears `components` too. |
| `field` | Listening condition setting the outer-ear transfer: `"free"` (frontal free field, default), `"diffuse"` (diffuse field) or `"eardrum"` (levels already specified at the tympanic membrane, e.g. a flat earphone, or a microphone in the ear canal close to it). |
| `eardrum_transfer_function` | The difference in dB between the level at the tympanic membrane and the level given, as `(frequency_Hz, difference_dB)` pairs in ascending order of frequency, with `field="eardrum"`: the response of an earphone that is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a head and torso simulator from the field to its microphone (clause 7.2.5). A recording made with a simulator holds that response already, and needs at most the correction from its microphone to the eardrum of an average adult.  It acts at both ears, interpolated linearly over frequency and held beyond the ends (clause 7.2.6).  `None` (default) is a difference of zero. |
| `presentation` | `"binaural"` (default: both ears hear the sound, each its own with `components_right`), `"diotic"` (the same sound at both ears) or `"monaural"` (one ear only). |

**Returns:** A [`MooreGlasbergLoudness`](/reference/api/psychoacoustics/moore-glasberg/#mooreglasbergloudness).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if a spectrum is not a list of pairs of finite numbers with positive frequencies, `components_right` comes with a `presentation` other than `"binaural"`, or `eardrum_transfer_function` with a `field` other than `"eardrum"`. |
| TypeError | if `field` or `presentation` is not a text, or `components`, `components_right` or `eardrum_transfer_function` holds a text or a value that is not a real number. |

A 1 kHz tone at 40 dB SPL in a free field presented binaurally yields
1.000 sone / 40 phon by definition of the sone.

## loudness_moore_glasberg_from_third_octave

```python
loudness_moore_glasberg_from_third_octave(
    band_levels: NumericArrayLike,
    *,
    band_levels_right: NumericArrayLike | None = None,
    field: Literal['free', 'diffuse', 'eardrum'] = 'free',
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Literal['binaural', 'diotic', 'monaural'] = 'binaural',
) -> MooreGlasbergLoudness
```

Moore-Glasberg loudness from 29 one-third-octave band levels.

Implements the practical spectral input of ISO 532-2:2017 clause 5.5: the
sound is specified by the sound pressure levels in the 29 adjacent
one-third-octave bands with nominal centre frequencies 25 Hz to 16 kHz
(IEC 61260-1).  Each band is expanded into the equivalent set of
sinusoidal components and the exact method is applied.

**Parameters**

| Name | Description |
| :--- | :--- |
| `band_levels` | 29 band levels in dB SPL (re 20 uPa), 25 Hz..16 kHz. |
| `band_levels_right` | The 29 band levels at the right ear, when the two ears hear different sounds; `band_levels` is then the left ear's. `None` (default) leaves it to `presentation` whether the right ear hears `band_levels` too.  A sound at one ear alone needs no second list: it is the `"monaural"` presentation. |
| `field` | `"free"` (default), `"diffuse"` or `"eardrum"`; levels measured in the ear canals close to the eardrum are `"eardrum"`. |
| `eardrum_transfer_function` | The difference in dB between the level at the tympanic membrane and the level given, as `(frequency_Hz, difference_dB)` pairs in ascending order of frequency, with `field="eardrum"`: the response of an earphone that is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a head and torso simulator from the field to its microphone (clause 7.2.5). A recording made with a simulator holds that response already, and needs at most the correction from its microphone to the eardrum of an average adult.  It acts at both ears, interpolated linearly over frequency and held beyond the ends (clause 7.2.6).  `None` (default) is a difference of zero. |
| `presentation` | `"binaural"` (default: both ears hear the sound, each its own with `band_levels_right`), `"diotic"` (the same sound at both ears) or `"monaural"` (one ear only). |

**Returns:** A [`MooreGlasbergLoudness`](/reference/api/psychoacoustics/moore-glasberg/#mooreglasbergloudness).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if a list does not hold 29 finite levels, `band_levels_right` comes with a `presentation` other than `"binaural"`, or `eardrum_transfer_function` with a `field` other than `"eardrum"`. |
| TypeError | if `field` or `presentation` is not a text, or `band_levels`, `band_levels_right` or `eardrum_transfer_function` holds a text or a value that is not a real number. |

## MooreGlasbergLoudness

```python
MooreGlasbergLoudness(
    loudness: float,
    loudness_level: float,
    specific: NDArray[np.float64],
    erb_number: NDArray[np.float64],
    frequencies: NDArray[np.float64],
    field: Literal['free', 'diffuse', 'eardrum'],
    presentation: Literal['binaural', 'diotic', 'monaural'],
    *,
    specific_right: NDArray[np.float64] | None = None,
    eardrum_transfer_function: NDArray[np.float64] | None = None,
)
```

Result of an ISO 532-2:2017 Moore-Glasberg loudness calculation.

`loudness` is the total loudness N in sone; `loudness_level` is the
loudness level L_N in phon (obtained by inverting the loudness/loudness-
level relationship of Table 5).  `specific` holds the specific loudness
N'(i) in sone/Cam sampled at the ERB-number grid `erb_number` (Cam),
i.e. i from 1.8 Cam to 38.9 Cam in 0.1 Cam steps (372 values), and
`frequencies` the corresponding auditory-filter centre
frequencies in Hz.  `field` and `presentation` echo the listening
conditions.

The pattern is that of one ear before binaural inhibition, and the total
`loudness` is taken after it, over the two ears: the area under
`specific` is the total only for a monaural presentation.
`specific_right` is the pattern of the right ear when the two ears heard
different sounds, and `specific` is then the left ear's; it is `None`
when one sound was given, which the right ear heard as the left one did
(`"binaural"` and `"diotic"`) or not at all (`"monaural"`).
`loudness_left` and `loudness_right` are the two parts of
`loudness`.

`eardrum_transfer_function` is the transfer function the caller gave, as
rows of frequency in Hz and the difference in dB between the level at the
tympanic membrane and the level given, which clause 10 e) asks to report
with the loudness; it is `None` when none was used.

**Attributes**

| Name | Description |
| :--- | :--- |
| `presentation` | One of `"binaural"`, `"diotic"` or `"monaural"`. |

### MooreGlasbergLoudness.loudness_left

*property*

Loudness of the sound at the left ear, in sone (clause 8.1).

It is taken after the inhibition by the sound at the right ear, so it
and `loudness_right` add up to `loudness`.  A monaural sound
is at the left ear, whichever ear heard it: the model does not tell
them apart.

### MooreGlasbergLoudness.loudness_right

*property*

Loudness of the sound at the right ear, in sone (clause 8.1).

See `loudness_left`; it is 0 for a monaural sound.

### MooreGlasbergLoudness.plot()

```python
MooreGlasbergLoudness.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the specific loudness N'(i) over the ERB-number scale.

A result with a pattern per ear draws the two, with a legend.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.  See `phonometry._plot.psychoacoustics`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |
