---
title: "speech.objective_intelligibility"
description: "Short-Time Objective Intelligibility (STOI and ESTOI)."
sidebar:
  label: "objective_intelligibility"
---

Short-Time Objective Intelligibility (STOI and ESTOI).

Implements the two correlation-based objective intelligibility measures that
predict the intelligibility of time-frequency weighted noisy speech, where the
speech-transmission index ([`phonometry.speech.sti`](/reference/api/speech/sti/)) and the speech
intelligibility index ([`phonometry.speech.sii`](/reference/api/speech/sii/)) are less appropriate:

* **STOI** (Taal, Hendriks, Heusdens and Jensen 2011, *An Algorithm for
  Intelligibility Prediction of Time-Frequency Weighted Noisy Speech*, IEEE
  TASLP 19(7); short version Taal et al. 2010, ICASSP): the average, over
  short-time segments and one-third-octave bands, of the correlation between
  the clean and degraded short-time temporal envelopes, after a per-segment
  normalisation and a signal-to-distortion clipping.
* **ESTOI** (Jensen and Taal 2016, *An Algorithm for Predicting the
  Intelligibility of Speech Masked by Modulated Noise Maskers*, IEEE/ACM TASLP
  24(11)): the extended measure that mean- and variance-normalises the
  short-time band-by-frame spectrogram over both rows (band envelopes) and
  columns (spectra), so the intermediate index is a spectral correlation. It
  tracks intelligibility better under modulated maskers and competing talkers,
  where STOI's band-independent correlation overestimates.

Both measures share the same front end: resampling to 10 kHz, a 256-sample
(25.6 ms) Hann-windowed, 50 %-overlapping short-time Fourier transform
zero-padded to 512 points, removal of the clean-speech frames more than 40 dB
below the loudest clean frame, a 15-band one-third-octave grouping of the DFT
magnitudes from a lowest centre of 150 Hz, and 30-frame (384 ms) analysis
segments. The output is a scalar in roughly `[0, 1]` with a monotonic
relation to the fraction of correctly understood words: 1 for a degraded
signal identical to the clean one, and near 0 for uncorrelated noise.

The band grouping snaps each one-third-octave edge to the nearest DFT bin and
the analysis window is MATLAB's `hanning` (`numpy.hanning` of length
`N+2` with its zero end-points dropped), matching the reference MATLAB
implementation of the authors; `pystoi` reproduces the same conventions and
is used as an external cross-check in the test suite (it is not a runtime
dependency).

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## stoi

```python
stoi(
    clean: Signal | NumericArrayLike,
    degraded: Signal | NumericArrayLike,
    fs: int | np.integer[Any] | None = None,
    *,
    extended: bool = False,
) -> STOIResult
```

Short-time objective intelligibility of degraded speech.

Computes STOI (Taal et al. 2011) or, with `extended=True`, ESTOI (Jensen
& Taal 2016): a scalar with a monotonic relation to the intelligibility of
`degraded` relative to the clean reference `clean`. Both signals are
resampled internally to 10 kHz, split into one-third-octave short-time
envelopes, and compared over 384 ms segments.

The two signals must be aligned in time, and the function does not align
them: it compares the envelopes sample by sample, so a delay alone reads
as degradation. On noise modulated at 4 Hz, a copy delayed by 10 ms and
otherwise untouched scores 0.78 instead of 1.0. Speech played through a
room or a device arrives late; speech convolved with an impulse response
arrives by the delay of its direct sound. Take that delay off `degraded`
first, and trim both to the stretch they share.

**Parameters**

| Name | Description |
| :--- | :--- |
| `clean` | The clean reference speech (1-D). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal); STOI normalises every band of every segment before correlating them, so a calibration factor on either record cancels and the score does not move. The factor is applied anyway, so that the samples entering the computation are the same ones every other surface on this contract would see. |
| `degraded` | The degraded/processed speech (1-D, same length as `clean`, same sample rate, aligned in time with it). |
| `fs` | Sample rate of both signals, in hertz. Required when both records are bare arrays; either may be a [`Signal`](/reference/api/io/io/#signal) and supply it, and two Signals recorded at different rates are refused rather than arbitrated. |
| `extended` | Use ESTOI (spectral correlation, robust to modulated maskers) instead of STOI. |

**Returns:** A [`STOIResult`](/reference/api/speech/objective-intelligibility/#stoiresult) with the index `.value` and its `.plot()`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if the signals are not equal-length finite 1-D arrays, `fs` is not positive, or fewer than 30 short-time frames survive the silent-frame removal (too little speech to score). |
| TypeError | if `fs` is a flag, a text or an array where a count goes, or `clean` or `degraded` holds a text or a value that is not a real number. |

## STOIResult

```python
STOIResult(
    value: float,
    *,
    extended: bool,
    segment_scores: NDArray[np.float64],
    band_scores: NDArray[np.float64] | None,
    frequencies: NDArray[np.float64],
    fs: int,
)
```

Result of a STOI or ESTOI intelligibility computation.

**Attributes**

| Name | Description |
| :--- | :--- |
| `value` | The overall intelligibility index (a scalar with a monotonic relation to the fraction of correctly understood words; 1 when the degraded signal equals the clean one). |
| `extended` | `True` for ESTOI (Jensen & Taal 2016), `False` for STOI (Taal et al. 2011). |
| `segment_scores` | Per-segment intermediate intelligibility (averaged over bands for STOI, the spectral correlation `d_m` for ESTOI). |
| `band_scores` | Per-band mean intermediate correlation over the segments (STOI only; `None` for ESTOI, whose index mixes the bands). |
| `frequencies` | The 15 one-third-octave band centre frequencies, in hertz. |
| `fs` | The internal sample rate the measure runs at (10 kHz). |

### STOIResult.plot()

```python
STOIResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the intermediate intelligibility that averages to the index.

For STOI this is the mean correlation per one-third-octave band; for
ESTOI, whose index mixes the bands, it is the spectral correlation per
analysis segment. Requires matplotlib (the `[plot]` extra);
returns the `Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |
