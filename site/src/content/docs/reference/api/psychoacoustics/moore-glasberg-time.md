---
title: "psychoacoustics.loudness.moore_glasberg_time"
description: "Time-varying loudness per ISO 532-3:2023 (Moore-Glasberg-Schlittenlacher)."
sidebar:
  label: "moore_glasberg_time"
---

Time-varying loudness per ISO 532-3:2023 (Moore-Glasberg-Schlittenlacher).

Clean-room implementation of the time-varying loudness model of ISO 532-3:2023,
the extension of the stationary Moore-Glasberg method of ISO 532-2:2017 to
sounds whose loudness changes over time.  The procedure of Clause 7 turns a
calibrated pressure waveform into two time histories:

* the **short-term loudness** `S'(t)` in sone (clause 7.8), the momentary
  loudness of a short segment such as a spoken word or a musical note; and
* the **long-term loudness** `S''(t)` in sone (clause 7.9), the loudness of a
  longer segment such as a whole sentence or musical phrase.

The signal chain is:

* an FIR filter with the response of the outer and middle ear together
  (clause 7.2, Table 1);
* a running short-term spectrum of its output, computed from six parallel
  Hann-windowed FFTs whose segment durations (2, 4, 8, 16, 32 and 64 ms) trade
  temporal against spectral resolution, each contributing only its own
  frequency range, updated every 1 ms (clause 7.3);
* the level-dependent rounded-exponential excitation pattern of ISO 532-2
  sampled on the ERB-number grid from 1.75 Cam to 39 Cam in 0.25 Cam steps
  (clause 7.4, Formulae 1-6);
* the compressive transformation of excitation into instantaneous specific
  loudness `N'(i)` in sone/Cam (clause 7.5, Formulae 7-9, Tables 2-4, with
  $C = 0.063$ sone/Cam);
* an attack/release temporal smoothing of the specific loudness at every centre
  frequency to the short-term specific loudness (clause 7.6, Formulae 10-13);
* the across-frequency smoothing and binaural inhibition of ISO 532-2
  (clause 7.7, Formulae 14-17), and integration over the ERB-number scale to
  the short-term loudness of each ear and their binaural sum (clause 7.8);
* a slower attack/release temporal smoothing of the short-term loudness to the
  long-term loudness (clause 7.9, Formulae 18-21).

The loudness of a sound lasting up to about 5 s is well predicted by the
maximum of the long-term loudness (clause 7.9); this `n_max` and the
corresponding loudness level in phon (Table 5) are the headline results the
standard asks to report (clause 9).  A steady 1 kHz tone at 40 dB SPL presented
binaurally in a free field yields a long-term loudness of 1.000 sone (40 phon)
by definition of the sone; the additive spectral calibration of clause 7.3
(nominally +3.32 dB per component) is set so this anchor holds exactly.

**Table 1 and Table 5 between their rows.**  ISO 532-3 gives no rule for
reading Table 1 between its rows.  Clauses 7.2.1 to 7.2.3 say each transfer
function is the same as for ISO 532-2:2017, 7.3, where clause 7.2.6 reads the
table linearly in decibels over linear frequency, and the library takes that
reading.  The program published with the standard, which Annex A calls its
reference implementation, reads the rows with a cubic spline over the
logarithm of frequency.  At the rows the two agree, steady tones from 50 Hz
to 10 kHz within 0.5 % in sone from 50 dB up and within about 1 % at 30 dB.
Between them a pure tone reads, library minus program, in the free field +0.78
phon at 7.1 kHz and 50 dB, -1.46 phon at 13.2 kHz and 30 dB and +1.09 phon at
15.5 kHz and 70 dB; at the eardrum +0.91 phon at 7.1 kHz and 50 dB; in the
diffuse field +0.61 phon at 6.9 kHz and 50 dB; and a band of noise from 6.3 kHz
to 8 kHz at 60 dB, in the free field, +0.45 phon.  Clause 8 states an
uncertainty of 2.8 phon.  Below 100 Hz, where the rows stand 5 to 20 Hz apart
and the corners of the straight lines between them are sharper than the 128 ms
of the filter follow, the filter is designed again until it passes through each
row.  A tone held at 20 Hz or 25 Hz then reads within 1 % of the program, but
the loudness of the program swells while such a tone fades, because its filter
falls steeply below 20 Hz: with rise and fall times of 100 ms, a tone of 1 s at
20 Hz and 100 dB peaks 5.2 % below it, 0.63 phon, and one at 25 Hz and 90 dB
0.31 % below it.  Table 5 is read between its rows by a monotone
cubic in phon over lg N, so that a 1 kHz tone reads its own level, as clause
7.10 defines the table: within 0.09 phon from 5 dB to 120 dB, where straight
lines between the rows missed it by up to 0.23 phon; a louder tone reads the
120 phon of the last row.  The program published with the standard converts
with a finer table of its own, so no level the standard prints was read on
straight lines through the rows.  `loudness_moore_glasberg` keeps straight
lines through Table 5 of ISO 532-2, whose Annex B, the worked example of that
standard, was computed on them.

**Conformance mode for the sampling rate.**  Clause 5 states that the input
is sampled at 32 kHz and allows higher rates only with the MATLAB code of the
standard, which converts them to 32 kHz; clause 7.3 uses 2048-point FFTs,
64 ms long.  This implementation extends clause 5: it processes at the
**native sampling rate** and keeps the 64 ms, so the spectral lines stand
every 15.625 Hz at any rate and the longest Hann window is never truncated
(see `test_low_freq_band_not_truncated_across_sample_rates`).  A tone of
60 dB from 63 Hz to 14 kHz reads within 0.05 % at 44.1 kHz and 0.12 % at
48 kHz of the same tone at 32 kHz.  The spectral calibration
`_SPECTRAL_CAL_DB` was fixed against the 32 kHz anchor; at other rates the
Annex C.1 anchor reproduces with a 0.02 % cross-rate spread (a 0.5 s tone
reads `n_max` = 0.9927 / 0.9926 / 0.9926 at 32 / 44.1 / 48 kHz; a settled
tone 1.0000 / 0.9998 / 0.9999), far inside the standard's 2.8 phon expanded
uncertainty.  These values are pinned by the test suite; resample to 32 kHz
first if letter-of-standard processing is required.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## loudness_moore_glasberg_time

```python
loudness_moore_glasberg_time(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    field: Literal['free', 'diffuse', 'eardrum'] = 'free',
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Literal['binaural', 'diotic', 'monaural'] = 'binaural',
    percentiles: Sequence[float] = (1.0, 5.0, 10.0, 50.0, 90.0, 95.0),
) -> MooreGlasbergTimeVaryingLoudness
```

Time-varying loudness of a calibrated pressure signal (ISO 532-3:2023).

Implements the Moore-Glasberg-Schlittenlacher method: a running short-term
spectrum (six parallel FFTs, clause 7.3) feeds the ISO 532-2 excitation and
specific-loudness model (clauses 7.4, 7.5), which is integrated over time to
the short-term loudness `S'(t)` (clauses 7.6-7.8) and long-term loudness
`S''(t)` (clause 7.9).  The signal must be calibrated so its samples are
the instantaneous sound pressure in pascals.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Calibrated pressure signal in pascals.  A 1-D signal is one sound, and `presentation` says which ears hear it; a recording of two channels, of shape `(2, samples)`, is the sound at the left ear and the sound at the right ear (a bare array of shape `(samples, 2)` is taken too).  Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), which is where "calibrated" comes from without arithmetic: this model reads absolute levels, so an uncalibrated record is taken as if one digital unit were one pascal and the answer is wrong by however far that is from true. |
| `fs` | Sampling rate in Hz (positive). Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `field` | Listening condition setting the outer-ear transfer: `"free"` (frontal free field, default), `"diffuse"` (diffuse field) or `"eardrum"` (levels already at the tympanic membrane, as in a recording made in the ear canals close to the eardrum, or with a simulator with ear canals). |
| `eardrum_transfer_function` | The difference in dB between the level at the tympanic membrane and the level given, as `(frequency_Hz, difference_dB)` pairs in ascending order of frequency, with `field="eardrum"`: the response of an earphone that is not flat (clause 7.2.5 e), or, for levels of the undisturbed field, that of a head and torso simulator from the field to its microphone (clause 7.2.4). A recording made with a simulator holds that response already, and needs at most the correction from its microphone to the eardrum of an average adult.  It acts at both ears, interpolated linearly over frequency and held beyond the ends, as ISO 532-2 does.  The filter lasts 128 ms, as the 4097 coefficients of clause 7.2.1 do, so a response that changes by more than about 0.5 dB per hertz is smoothed. `None` (default) is a difference of zero. |
| `presentation` | `"binaural"` (default: both ears hear the sound, each its own channel when there are two), `"diotic"` (the same sound at both ears) or `"monaural"` (one ear only).  The last two take one channel. |
| `percentiles` | Fractions (percent) for which the exceeded long-term loudness is reported. |

**Returns:** A [`MooreGlasbergTimeVaryingLoudness`](/reference/api/psychoacoustics/moore-glasberg-time/#mooreglasbergtimevaryingloudness).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if `x` has neither one channel nor two, is empty or holds a value that is not finite, if two channels come with a `presentation` other than `"binaural"`, if `eardrum_transfer_function` comes with a `field` other than `"eardrum"`, or if `fs` is not positive. |
| TypeError | if `fs` is not a single number, `field` or `presentation` is not a text, or `x` is a list of [`Signal`](/reference/api/io/io/#signal) or `x` or `eardrum_transfer_function` holds a text or a value that is not a real number. An element of `percentiles` is refused the same way when it is not one real number. |

A steady 1 kHz tone at 40 dB SPL, binaural, free field, yields a peak
long-term loudness of 1.000 sone (40 phon) by definition of the sone.

## MooreGlasbergTimeVaryingLoudness

```python
MooreGlasbergTimeVaryingLoudness(
    times: NDArray[np.float64],
    short_term_loudness: NDArray[np.float64],
    long_term_loudness: NDArray[np.float64],
    short_term_loudness_level: NDArray[np.float64],
    long_term_loudness_level: NDArray[np.float64],
    n_max: float,
    loudness_level_max: float,
    percentiles: Mapping[float, float],
    field: Literal['free', 'diffuse', 'eardrum'],
    presentation: Literal['binaural', 'diotic', 'monaural'],
    *,
    short_term_loudness_left: NDArray[np.float64] | None = None,
    short_term_loudness_right: NDArray[np.float64] | None = None,
    long_term_loudness_left: NDArray[np.float64] | None = None,
    long_term_loudness_right: NDArray[np.float64] | None = None,
    eardrum_transfer_function: NDArray[np.float64] | None = None,
)
```

Result of an ISO 532-3:2023 time-varying loudness calculation.

`times` is the frame time axis in seconds (1 ms spacing, clause 7.3).
`short_term_loudness` and `long_term_loudness` are the binaural
short-term `S'(t)` (clause 7.8) and long-term `S''(t)` (clause 7.9)
loudness traces in sone; `short_term_loudness_level` and
`long_term_loudness_level` are the corresponding loudness levels in phon
(Table 5).  `n_max` is the maximum of the long-term loudness (sone), the
predictor of the loudness of sounds up to about 5 s (clause 7.9), and
`loudness_level_max` the phon value it maps to.  `percentiles` gives the
long-term-loudness values (sone) exceeded for the stated fraction of the
whole trace, silence included (e.g. `percentiles[5]` is the loudness
exceeded 5 % of the time); the standard itself reports only the peak long-term loudness
(clause 9), the percentiles are provided as a convenience.  `field` and
`presentation` echo the listening conditions.

`short_term_loudness_left`, `short_term_loudness_right`,
`long_term_loudness_left` and `long_term_loudness_right` are the same
two traces for each ear, in sone, when the recording had two channels.
They are taken after binaural inhibition, so at every frame the two ears
add up to the trace of the sound.  Their maxima need not add up to
`n_max`: the two ears may peak at different times.  The standard states
a loudness level only for a sound heard with both ears, so there is none
per ear.  With one channel they are `None`: each ear has half of the
loudness of a binaural or diotic sound, and one ear all of a monaural one.

`eardrum_transfer_function` is the transfer function the caller gave, as
rows of frequency in Hz and the difference in dB between the level at the
tympanic membrane and the level given, or `None`.

**Attributes**

| Name | Description |
| :--- | :--- |
| `presentation` | One of `"binaural"`, `"diotic"` or `"monaural"`. |

### MooreGlasbergTimeVaryingLoudness.plot()

```python
MooreGlasbergTimeVaryingLoudness.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the short-term and long-term loudness against time.

A result with two ears adds the long-term loudness of each.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.  See `phonometry._plot.psychoacoustics`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |
