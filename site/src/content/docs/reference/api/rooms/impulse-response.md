---
title: "room: impulse response"
description: "Impulse-response acquisition per BS EN ISO 18233:2006."
sidebar:
  label: "impulse_response"
---

Every name on this page is published by `phonometry.room`: `from phonometry import room`, then `room.<name>`.

Impulse-response acquisition per BS EN ISO 18233:2006.

This module provides the deterministic-excitation front end for the "new
measurement methods" of ISO 18233: generate an excitation signal, play it
through the system under test, and recover the broadband impulse response
(IR) by deconvolution. Later processing (fractional-octave filtering,
Schroeder backward integration, reverberation time) consumes this IR.

Two excitation families are implemented:

* **Swept-sine (Annex B)**: an exponential sine sweep (ESS). The frequency
  rises exponentially with time, which mimics a pink-noise source
  (ISO 18233:2006, B.3.2) and is the recommended broadband excitation. The
  IR is recovered by linear (zero-padded, non-circular) spectral
  deconvolution (B.5, Figure B.3):
  $H = Y \overline{X} / (|X|^2 + \text{reg})$. A
  Farina inverse-filter variant (`method="farina"`) convolves the
  recording with the time-reversed, amplitude-compensated sweep (B.5,
  Figure B.2). Because a low-to-high sweep places distortion products at
  negative arrival times, harmonic distortion is separated from the linear
  IR and discarded by keeping only the causal part (B.5). To *analyse*
  those discarded products instead (per-order harmonic responses and
  THD(f) from the same recording), see
  [`phonometry.electroacoustics.swept_sine_distortion`](/reference/api/electroacoustics/swept-sine/#swept_sine_distortion).

* **Maximum-length sequence (Annex A)**: an order-`N` binary sequence of
  length $2^N - 1$ generated with a linear-feedback shift register
  (LFSR). Its circular autocorrelation is a near-perfect delta (A.1), so the
  IR of a periodically excited linear system is recovered by circular
  cross-correlation of the recorded period with the sequence
  (equivalent to the Hadamard-transform recovery of A.1).

Two further excitations from the transfer-function measurement literature
complete the family:

* **Complementary Golay pair**: two binary sequences of length
  $L = 2^n$ whose periodic autocorrelations sum to an *exact* delta of
  height $2L$ (Golay 1961; Havelock, Kuwano & Vorlaender (eds.), Handbook
  of Signal Processing in Acoustics, Springer 2008, Part I Ch. 6 by
  N. Xiang, Eq. (2)). Exciting the system with each code in turn and
  summing the two circular cross-correlations recovers the IR with zero
  correlation noise: the deterministic residue of each single-code
  correlation cancels identically, so only uncorrelated background noise
  remains (Xiang Eq. (4)). See [`golay_pair`](/reference/api/rooms/impulse-response/#golay_pair) and
  [`golay_impulse_response`](/reference/api/rooms/impulse-response/#golay_impulse_response).

* **Sweep with an arbitrary magnitude spectrum**: a swept sine synthesized
  in the frequency domain by shaping its group delay so the dwell time at
  each frequency is proportional to the desired spectral power
  (Mueller & Massarani, "Transfer-Function Measurement with Sweeps", JAES
  49(6), 2001, Secs. 4.2-4.3). The sweep keeps the near-ideal crest factor
  of a swept sine while following any prescribed emphasis (pink,
  noise-floor-matched, loudspeaker-equalizing, ...). See
  [`shaped_sweep_signal`](/reference/api/rooms/impulse-response/#shaped_sweep_signal); the recording is deconvolved with the
  ordinary spectral method of [`impulse_response`](/reference/api/rooms/impulse-response/#impulse_response), or post-equalized
  with [`phonometry.signals.regularized_inverse_filter`](/reference/api/signals/inversion/#regularized_inverse_filter).

The recovered IR is broadband; ISO 18233 6.3.2 requires subsequent
fractional-octave-band weighting (IEC 61260) before computing levels or
decay curves; that step belongs to downstream room-acoustics modules.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## golay_impulse_response

```python
golay_impulse_response(
    recorded_a: Signal | NumericArrayLike,
    recorded_b: Signal | NumericArrayLike,
    pair: tuple[NumericArrayLike, NumericArrayLike],
    *,
    length: int | None = None,
    fs: float | None = None,
) -> ImpulseResponseResult
```

Recover an impulse response from a complementary Golay-pair excitation.

Each code of the pair is emitted periodically (as with an MLS, record in
the steady state: at least one settling period before acquisition); the
recorded periods of each code are averaged and the IR is the sum of the
two circular cross-correlations, normalised by $2L$ (Havelock 2008,
Part I Ch. 6 (N. Xiang), Eq. (4) and the measurement procedure of
Fig. 2):

$$
h = \operatorname{IFFT}\!\left[ \overline{A}\, \operatorname{FFT}(y_a) + \overline{B}\, \operatorname{FFT}(y_b) \right] / (2L)
$$

Because the pair's autocorrelations are *exactly* complementary
(Xiang Eq. (2)), the recovery has no correlation noise: for a noiseless
linear time-invariant system the IR is exact to machine precision,
whereas an MLS leaves a small deterministic residue. Uncorrelated
background noise is only attenuated by the averaging, and the price is
a doubled excitation time and two steady states, which makes the pair
more exposed to time variance than a single sweep (Xiang, Sec. 2).

**Parameters**

| Name | Description |
| :--- | :--- |
| `recorded_a` | Recorded response to the periodic `a` code; its length must be a positive multiple of the code length `L`. |
| `recorded_b` | Recorded response to the periodic `b` code; its length must be a positive multiple of `L` (the period counts of the two recordings may differ). Both recordings accept a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples, so the recovered impulse response comes out in pascals per unit of excitation; two Signals recorded at different rates are refused rather than arbitrated. |
| `pair` | The complementary pair `(a, b)` from [`golay_pair`](/reference/api/rooms/impulse-response/#golay_pair), each code an array or a sequence of numbers. |
| `length` | Number of IR samples to return. Defaults to `L`; longer requests are periodic extensions. |
| `fs` | Optional sample rate in Hz, stored on the result so that [`ImpulseResponseResult.plot`](/reference/api/rooms/impulse-response/#impulseresponseresultplot) can label a time axis in seconds (the recovery itself is sample-rate agnostic). Default `None`. Either record may be a [`Signal`](/reference/api/io/io/#signal) and supply it instead; an explicit value that disagrees with one raises, and two Signals recorded at different rates are refused rather than arbitrated. |

**Returns:** An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) (`method="golay"`). It behaves like the raw IR array for every downstream consumer and adds [`ImpulseResponseResult.plot`](/reference/api/rooms/impulse-response/#impulseresponseresultplot).

:::note
As with any periodic (circular) recovery, a system IR longer than
one code period aliases back into the record; an
[`ImpulseResponseWarning`](/reference/api/rooms/impulse-response/#impulseresponsewarning) flags undecayed energy at the end
of the period (see the note in [`mls_impulse_response`](/reference/api/rooms/impulse-response/#mls_impulse_response) about
the heuristic's noise-floor false positives).
:::

## golay_pair

```python
golay_pair(
    order: int | np.integer[Any],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]
```

Generate a complementary Golay pair of length `2**order`.

Built with the append recursion of Golay (1961): starting from
`a1 = (+1, +1)`, `b1 = (+1, -1)`, each step appends `b` to `a`
and `-b` to `a` (Havelock, Handbook of Signal Processing in
Acoustics, Springer 2008, Part I Ch. 6 (N. Xiang), Eq. (1)). The pair is
*complementary*: the sum of the two periodic autocorrelations is exactly
$2L$ at zero lag and exactly zero everywhere else (Xiang Eq. (2)):
an algebraic identity, not an approximation, unlike the near-delta
autocorrelation of an MLS.

**Parameters**

| Name | Description |
| :--- | :--- |
| `order` | Number of recursion steps `n` (1 to 22). Each code has $L = 2^{\text{order}}$ samples. |

**Returns:** The pair `(a, b)` as bipolar float arrays (values `+1/-1`).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `order` is not a single number. |

## impulse_response

```python
impulse_response(
    recorded: Signal | NumericArrayLike,
    reference: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    method: Literal['farina'],
    f_range: tuple[float, float],
    regularization: float = ...,
    edge_fraction: float = ...,
    remove_dc: bool = ...,
    length: int | None = ...,
    return_full: bool = ...,
) -> ImpulseResponseResult

impulse_response(
    recorded: Signal | NumericArrayLike,
    reference: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    method: Literal['spectral', 'farina'] = ...,
    f_range: tuple[float, float] | None = ...,
    regularization: float = ...,
    edge_fraction: float = ...,
    remove_dc: bool = ...,
    length: int | None = ...,
    return_full: bool = ...,
) -> ImpulseResponseResult
```

Recover the broadband impulse response by sweep deconvolution.

Implements the linear (non-circular) deconvolution of ISO 18233:2006,
B.5. Both signals are zero-padded to `len(recorded)+len(reference)-1`
to avoid circular convolution (B.5). The causal IR occupies the start of
the result; distortion products from a low-to-high sweep fall at negative
arrival times (the wrapped tail) and are discarded by returning only the
causal part (B.5).

**Parameters**

| Name | Description |
| :--- | :--- |
| `recorded` | Recorded system response to the sweep. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples, so the recovered impulse response comes out in pascals per unit of excitation. |
| `reference` | The emitted sweep (excitation signal). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal) for the rate; it is the excitation rather than a measurement, so a calibration factor on it is not applied. |
| `fs` | Sampling frequency in Hz. Optional for the default spectral division, which is sample-rate agnostic and only stores the rate on the result so that a plot can label its time axis; **required** for `method="farina"`, which rebuilds the analytic inverse filter and so needs the rate to know what its band edges mean. Either record may be a [`Signal`](/reference/api/io/io/#signal) and supply it, an explicit value that disagrees with one raises, and two Signals recorded at different rates are refused rather than arbitrated. |
| `method` | `"spectral"` for spectral division $H = Y \overline{X} / (\max(\lvert X \rvert^2, m) + \text{reg})$ (Figure B.3, default), where $m$ is zero inside the reference's range and, outside it, the least the reference plays inside the range on that side, or more under the first frequency of an exponential sweep (`edge_fraction`); or `"farina"` for convolution with the analytic inverse filter (Figure B.2). The Farina method requires `f_range` and the **exact-length, unpadded** excitation sweep as `reference` (it rebuilds the inverse filter from `reference.size/fs` as the sweep duration); a reference zero-padded to the recording length, the correct input for the spectral method, is rejected with a `ValueError` because it would silently produce a wrong inverse filter. It also assumes the reference sweep was generated with the default `amplitude`/`fade` of [`sweep_signal`](/reference/api/rooms/impulse-response/#sweep_signal); a non-unit amplitude or custom fade yields a scaled IR, so use the spectral method in that case. |
| `f_range` | `(f1, f2)` of the sweep, required for `method="farina"` to rebuild the inverse filter; ignored for the spectral method. |
| `regularization` | Tikhonov term added to the denominator, expressed as a fraction of the peak spectral energy $\max(\lvert X \rvert^2)$ (spectral method only). Default 1e-6. It bounds the division where the reference plays nothing at all inside its range (a tone, a comb); what lies outside the range is `edge_fraction`'s. |
| `edge_fraction` | Where the reference's range ends (spectral method only): on each side, where what the reference plays beyond a frequency is less than this fraction of what it would play there had it gone on as it goes just inside, level or with the slope of the two octaves just inside, whichever leaves less. A fade and the skirt of a steep filter are edges; a slope is not, however steep. Outside the range the division never divides by less than the least the reference plays inside it on that side, so the noise of the recording there is not enhanced (ISO 18233:2006, B.5; after Farina 2007). Not a frequency changes inside the range: a noise reference, an MLS and a sweep that reaches 0 Hz or the Nyquist frequency with no fade have no edge there and are divided as before, but for the 0 Hz bin of an MLS, or of a noise draw that plays next to nothing there; a sweep with emphasis, however steep its slope, keeps its range, and the one-third octaves it covers move by 0.03 dB at most; a 6 s sweep of [`sweep_signal`](/reference/api/rooms/impulse-response/#sweep_signal) from 20 Hz to 20 kHz keeps every frequency from 20 Hz to 18.8 kHz. What lies outside comes back weighted by the reference's own spectrum and not equalised: a band inside a fade reads low (an exponential sweep that ends exactly on the upper edge of a one-third-octave band reads it 0.8 dB low), and a system of bare impulses comes back limited to the sweep's range, as `method="farina"` returns it. Sweep past the bands you read (B.3.1), or pass 0 for the plain division. A spectrum that bends as an edge does reads as one: a rise steeper than about 12 dB per octave that levels off inside the range, a fall steeper than about 18 dB per octave that starts inside it, or a step in level within a third of an octave, from about 13 dB, and from less when little of the range lies beyond it (7 dB with a third of an octave); 0.02 reads rises of 18 dB and falls of 24 dB per octave, and no longer finds the fade of a sweep into the Nyquist frequency. An exponential sweep, up or down, is held besides under the first frequency it plays, whatever fraction over 0 is given. That frequency is read from the time and not from the spectrum, where a short sweep falls away so slowly that no edge is seen. Silence before or after the sweep does not hide it, nor does the noise a captured reference holds in that silence while it stays 45 dB or more under the level of the sweep; trim one with more. What comes back from under it falls as through a high-pass of fourth order there, so noise that rises towards the low frequencies does not read as a decay: with a sweep of 1 s from 20 Hz and noise falling as 1/f^2 20 dB under it, a room of 1.00 s reads a broadband T20 of 1.00 s, and 3.50 s by the plain division. The end of the range rings, which moves EDT, C50, C80, D50 and Ts in the bands next to it: after a sweep of 1 s from 20 Hz, C80 in the 31.5 Hz octave lies 1.7 dB from the room's on average and up to 4 dB, and EDT 7 % and up to 16 %. Read those five in bands whose lower edge lies an octave above the first frequency or more; T20 and T30 stay within 2 % there. Not held so are a noise, an MLS, a linear sweep, two sweeps in a row, a sweep of an octave or less shorter than some 15 periods of its first frequency, and a shaped sweep that plays its first octaves lower than the rest of it asks. One of these last of 1 s or less may be too short to be told, and the lowest one-third octaves it plays then come back low: pass 0 for it. A linear sweep that fades in over several octaves (from 20 Hz, over its first 200 Hz) has no lower edge at all, for its fade is a slope. Default 0.05. |
| `remove_dc` | Subtract the mean of the recording before deconvolving, with either method. An offset does not deconvolve into an offset but into the offset through the inverse filter, a low-frequency artefact along the whole response (Novak et al. 2015, Sec. A.2.3). An exponential sweep is not divided by at 0 Hz (`edge_fraction`), so it is for the Farina filter and for the other references. A recording that ends on an offset over its noise is told of with those other references, and not with the Farina filter, where it costs the octaves from 63 Hz up less than 1 dB of range. The mean is taken off every sample, so leave out first any exact zeros put before the recording, which never stood on its offset. Default False: the mean of a recording is also what the system passes at 0 Hz, so taking it off a take with no offset changes it where the reference reaches 0 Hz and the system passes it. |
| `length` | Number of samples of the causal IR to return. Defaults to `len(recorded)`. Ignored when `return_full` is True. |
| `return_full` | If True, return the full deconvolution sequence (causal IR at index 0, negative-time distortion products in the tail) instead of the trimmed causal IR. Default False. |

**Returns:** An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) wrapping the recovered impulse response, with the reference and the length of the recording unless `return_full` is True. Hand the result itself to the room functions: they read each band of it only as far as the recording holds what the reference played in that band (ISO 18233:2006, B.2 and B.5). `np.asarray(result)`, `result.ir`, a slice or a file carry the samples alone, and are read as any measured response, on into the tail where no band shows its noise fall at once: a cut at `len(recorded) - len(reference) + 1` is right only where the silence after the sweep holds the whole decay.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `method` is not a text, or `regularization` or `edge_fraction` is not a single number. |
| ValueError | if `edge_fraction` is not in [0, 1), if a record is empty or not one-dimensional, or if `method="farina"` is not given `fs` and `f_range` or is given a zero-padded reference. |

**Warns**

| Warning | When |
| :--- | :--- |
| ImpulseResponseWarning | with `method="spectral"` and without `remove_dc`, when the recording ends on a constant offset over its noise and the reference is no exponential sweep, or `edge_fraction` is 0. |

## ImpulseResponseResult

```python
ImpulseResponseResult(
    ir: NumericArrayLike,
    fs: float | None,
    method: Literal['spectral', 'farina', 'mls', 'golay'],
    *,
    reference: NumericArrayLike | None = None,
    n_recorded_samples: int | None = None,
)
```

Recovered broadband impulse response with its acquisition metadata.

Returned by [`impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) and [`mls_impulse_response`](/reference/api/rooms/impulse-response/#mls_impulse_response).
The impulse response samples live in `ir`; `fs` is the sample rate in
Hz (or `None` when unknown, e.g. an MLS recovery called without one) and
`method` records how the IR was obtained (`"spectral"`, `"farina"`
or `"mls"`).

A sweep deconvolved by [`impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) also carries its
`reference` and the length of the recording, `n_recorded_samples`:
hand the result itself to [`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters),
[`phonometry.room.decay_curve`](/reference/api/rooms/acoustics/#decay_curve), [`phonometry.room.decay_time`](/reference/api/rooms/acoustics/#decay_time)
and the measures of ISO 3382-1:2009, Annex A, which read each band of it
only as far as the recording still holds what the reference played in
that band. Past the lag `len(recorded) - len(reference) + 1` a linear
deconvolution (ISO 18233:2006, B.5) returns the response to a part of
the sweep only, which fades, band after band, into a tail that reads as
a long decay. `np.asarray(result)`, `result.ir`, a slice of it or a
file written from it carry the samples alone, and are read as any
measured response: on into that tail, except in a filtered band whose
noise stands after the decay and falls at once. To read a file as the
result, build one of its samples with the `reference` that was played and,
as `n_recorded_samples`, how many samples were recorded.

The object implements `__array__`, so `np.asarray(result)`
yields the IR, and any array consumer, such as
[`phonometry.speech.sti_from_impulse_response`](/reference/api/speech/sti/#sti_from_impulse_response), takes it. Indexing,
`len(result)` and the `size`/`ndim`/`shape`/`dtype` attributes
forward to `ir`.

**Attributes**

| Name | Description |
| :--- | :--- |
| `method` | One of `"spectral"`, `"farina"`, `"mls"` or `"golay"`. |
| `reference` | The excitation the response was deconvolved with, held as a read-only `float64` array; `None` for a periodic excitation, a full deconvolution sequence and a record built by hand without it. |
| `n_recorded_samples` | Samples of the recording it was deconvolved from; `None` exactly where `reference` is. |

### ImpulseResponseResult.dtype

*property*

### ImpulseResponseResult.ndim

*property*

### ImpulseResponseResult.plot()

```python
ImpulseResponseResult.plot(
    ax: None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

ImpulseResponseResult.plot(
    ax: Axes,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the impulse response: waveform and log-magnitude decay.

Draws the (normalised) time-domain waveform and, below it, the
log-magnitude envelope in dB with a Schroeder energy-decay overlay.
With `ax` given, only the decay panel is drawn on it. Requires
matplotlib (the `[plot]` extra); returns the
`Axes` it drew on, or the tuple of two without `ax`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

### ImpulseResponseResult.shape

*property*

### ImpulseResponseResult.size

*property*

Number of samples in the impulse response.

## ImpulseResponseWarning

A suspect recovered impulse response, such as one aliased by an MLS.

## inverse_filter

```python
inverse_filter(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    amplitude: float = 1.0,
    fade: float = 0.01,
) -> NDArray[np.float64]
```

Build the Farina inverse filter for an exponential sine sweep.

The inverse filter is the time-reversed sweep multiplied by an amplitude
envelope that rises by 6 dB/octave (`prop. to the instantaneous
frequency`), which whitens the ESS's pink (-3 dB/octave) spectrum so
that convolving the sweep with its inverse yields an impulse
(ISO 18233:2006, B.5, Figure B.2; Farina 2000, Bibliography [14]). The
filter is scaled to unit in-band magnitude: it is normalised by the
median in-band magnitude of the compressed pulse `sweep * inverse` so
that the deconvolution reproduces a system's true in-band level, matching
the spectral-division convention (rather than a unit pulse peak).

**Parameters**

| Name | Description |
| :--- | :--- |
| `fs` | Sampling frequency in Hz. |
| `f1` | Sweep start frequency in Hz (same value used for the sweep). |
| `f2` | Sweep stop frequency in Hz. |
| `duration_s` | Sweep duration in seconds. |
| `amplitude` | Peak amplitude used for the source sweep. Default 1.0. |
| `fade` | Fade fraction used for the source sweep. Default 0.01. |

**Returns:** The inverse-filter samples (same length as the sweep).

## mls_impulse_response

```python
mls_impulse_response(
    recorded: Signal | NumericArrayLike,
    mls: Signal | NumericArrayLike,
    *,
    length: int | None = None,
    fs: float | None = None,
) -> ImpulseResponseResult
```

Recover an impulse response from a periodic MLS excitation.

The recording must span an integer number of MLS periods; the periods
are averaged (raising the effective signal-to-noise ratio by 3 dB per
doubling, ISO 18233:2006, 6.3.6) and the IR is obtained by circular
cross-correlation of the averaged period with the sequence, normalised by
`2**N` (A.1). Because the sequence is periodic, the recovery is a
circular deconvolution: a system IR longer than one period aliases back
into the record (A.1).

**Parameters**

| Name | Description |
| :--- | :--- |
| `recorded` | Recorded response, length a multiple of `2**N - 1`. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples, so the recovered impulse response comes out in pascals per unit of excitation. |
| `mls` | The excitation sequence returned by [`mls_signal`](/reference/api/rooms/impulse-response/#mls_signal). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal) for the rate; it is the excitation rather than a measurement, so a calibration factor on it is not applied. |
| `length` | Number of IR samples to return. Defaults to the sequence length `2**N - 1`. |
| `fs` | Optional sample rate in Hz, stored on the result so that [`ImpulseResponseResult.plot`](/reference/api/rooms/impulse-response/#impulseresponseresultplot) can label a time axis in seconds (the recovery itself is sample-rate agnostic). Default `None`. Either record may be a [`Signal`](/reference/api/io/io/#signal) and supply it instead; an explicit value that disagrees with one raises, and two Signals recorded at different rates are refused rather than arbitrated. |

**Returns:** An [`ImpulseResponseResult`](/reference/api/rooms/impulse-response/#impulseresponseresult) wrapping the recovered impulse response. It behaves like the raw IR array for every downstream consumer and adds [`ImpulseResponseResult.plot`](/reference/api/rooms/impulse-response/#impulseresponseresultplot).

:::note
An [`ImpulseResponseWarning`](/reference/api/rooms/impulse-response/#impulseresponsewarning) is emitted when the recovered IR retains significant
energy at the end of the period (a circular-aliasing symptom). The
tail-RMS heuristic is advisory: a high ambient noise floor in the
recording raises the tail RMS on its own and can trigger a
false positive even when the IR fits within one period, so treat the
warning as a prompt to check the noise floor and MLS order rather than
a definitive aliasing diagnosis.
:::

## mls_signal

```python
mls_signal(order: int | np.integer[Any]) -> NDArray[np.float64]
```

Generate a maximum-length sequence (MLS) of the given order.

A Fibonacci LFSR with primitive-polynomial feedback taps produces a
binary sequence of length `2**order - 1` whose circular
autocorrelation is a near-perfect periodic delta
(ISO 18233:2006, A.1). The binary values are mapped to `+1`/`-1`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `order` | Register length `N` (2 to 20). The sequence length is `2**order - 1`. |

**Returns:** The bipolar MLS samples (values in `{-1.0, +1.0}`).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if `order` is not a whole number from 2 to 20. |
| TypeError | if `order` is a flag, a text or an array where an order goes. |

## plot_excitation

```python
plot_excitation(
    x: NumericArrayLike,
    fs: float,
    *,
    kind: Literal['sweep', 'mls'] = 'sweep',
    ax: None = None,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

plot_excitation(
    x: NumericArrayLike,
    fs: float,
    *,
    kind: Literal['sweep', 'mls'] = 'sweep',
    ax: Axes,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot an ISO 18233 excitation signal (sweep or MLS).

A documented helper for the raw arrays returned by
[`sweep_signal`](/reference/api/rooms/impulse-response/#sweep_signal) and
[`mls_signal`](/reference/api/rooms/impulse-response/#mls_signal), which stay plain
`numpy.ndarray` (they are meant for playback). For a swept sine the
waveform and its spectrogram are drawn; for an MLS the first samples of the
bipolar sequence and its (flat) magnitude spectrum.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | The excitation samples (1D array-like). |
| `fs` | Sample rate in Hz (for the time and frequency axes). |
| `kind` | `"sweep"` (default) or `"mls"`. |
| `ax` | Existing axes for the top (time-domain) panel, or `None` for a fresh two-panel figure. |
| `language` | The language of the labels: `"en"` or `"es"`. |
| `kwargs` | Forwarded to the time-domain `plot` call. |

**Returns:** The time-domain axes (`ax` given) or the tuple of two axes.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for an unknown `kind`, or an empty signal. |
| TypeError | if `kind` is not a text, or `x` holds a text or a value that is not a real number, or `fs` is not a single number. |

## shaped_sweep_signal

```python
shaped_sweep_signal(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    target: Literal['white', 'pink'] | tuple[NumericArrayLike, NumericArrayLike] = 'pink',
    amplitude: float = 1.0,
    start_delay: float | None = None,
    fade: float = 0.01,
) -> ShapedSweepResult
```

Synthesize a sweep with an arbitrary target magnitude spectrum.

Implements the frequency-domain sweep construction of
Mueller & Massarani ("Transfer-Function Measurement with Sweeps", JAES
49(6), 2001, Secs. 4.2-4.3): the magnitude of the synthesis spectrum is
set to the band-limited target, and the group delay grows in proportion
to the target's spectral power (Eqs. (11)-(12)):

$$
\tau_\mathrm{G}(f) = \tau_\mathrm{G}(f - df) + C\, |H(f)|^2
$$

$$
C = \frac{\tau_\mathrm{G}(f_{\text{end}}) - \tau_\mathrm{G}(f_{\text{start}})} {\sum |H|^2}
$$

so the sweep dwells on each frequency for a time proportional to the
energy it must radiate there and its temporal envelope stays nearly
constant: the crest factor stays close to a swept sine's ideal
3.01 dB regardless of the spectral shape (Sec. 4.3). The phase is the
integral of the group delay, corrected to land on a real spectrum at
Nyquist (Eq. (10)), and the sweep is obtained by inverse FFT over a
block at least double the sweep length so the pre-ringing of the
band-limited spectrum cannot fold onto the sweep's tail (Sec. 4.2).

Deconvolve the recording with [`impulse_response`](/reference/api/rooms/impulse-response/#impulse_response)
(`method="spectral"`), passing `np.asarray(result)` zero-padded as
the reference, exactly as with [`sweep_signal`](/reference/api/rooms/impulse-response/#sweep_signal); the sweep's
coloration divides out, so the target emphasis only re-weights the
measurement's noise floor (that is its purpose: SNR shaping).

**Parameters**

| Name | Description |
| :--- | :--- |
| `fs` | Sampling frequency in Hz. |
| `f1` | Start frequency of the sweep band in Hz. Must be > 0. The magnitude rolls off over 1/6 octave *below* `f1` (clipped at the first FFT bin), so the full target level holds across `[f1, f2]`. |
| `f2` | Stop frequency in Hz. Must satisfy $f_1 < f_2 \le f_\mathrm{s}/2$; keep some margin below Nyquist so the upper roll-off has room. |
| `duration_s` | Sweep duration $\tau_\mathrm{G}(f_2) - \tau_\mathrm{G}(f_1)$ in seconds. The returned signal is slightly longer (lead-in plus tail margin, see `start_delay`). |
| `target` | The magnitude shape: `"pink"` (default; 3 dB per octave falling, the classical room-measurement emphasis), `"white"` (flat), or a `(frequencies, magnitude_db)` pair of arrays interpolated in dB over log-frequency (only the shape matters; any overall offset is normalised away). |
| `amplitude` | Peak amplitude of the returned sweep. Default 1.0. |
| `start_delay` | Group delay assigned to `f1`, in seconds; the same margin is left after `tau_G(f2)`, so the signal lasts `duration_s + 2*start_delay`. The sweep spreads slightly beyond its nominal start (Sec. 4.2: the group delay of the lowest bin "should not be set to zero"), so the default `0.05*duration_s` gives the first half-wave room to evolve. |
| `fade` | Half-Hann fade-in/out length as a fraction of the returned signal, applied to pin the ends to zero (Sec. 4.2). Default 0.01; 0.0 disables. |

**Returns:** A [`ShapedSweepResult`](/reference/api/rooms/impulse-response/#shapedsweepresult) wrapping the sweep samples and the synthesis metadata (grid, imposed magnitude, group delay, crest factor).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `amplitude`, `duration_s`, `f1`, `f2`, `fade` or `fs` is not a single number, or `target` is neither a text nor a pair of arrays of numbers (a `bytes`, `None`, a text among the numbers). `start_delay` is refused the same way when it is not one real number. |

## ShapedSweepResult

```python
ShapedSweepResult(
    signal: NDArray[np.float64],
    fs: float,
    frequencies: NDArray[np.float64],
    magnitude: NDArray[np.float64],
    group_delay: NDArray[np.float64],
    f_range: tuple[float, float],
    crest_factor_db: float,
)
```

A sweep synthesized to follow an arbitrary target magnitude spectrum.

Returned by [`shaped_sweep_signal`](/reference/api/rooms/impulse-response/#shaped_sweep_signal). The playable samples live in
`signal`; the object implements `__array__`, so it can be passed
straight to a sound-card writer or as the `reference` of
[`impulse_response`](/reference/api/rooms/impulse-response/#impulse_response) (spectral method). The synthesis metadata
(the frequency grid, the band-limited magnitude actually imposed on the
spectrum and the group delay that encodes the sweep's time-frequency
trajectory, Mueller & Massarani 2001, Secs. 4.2-4.3) travels with
the result, together with the achieved crest factor.

**Attributes**

| Name | Description |
| :--- | :--- |
| `signal` | The sweep samples (peak `amplitude`). |
| `fs` | Sample rate, in Hz. |
| `frequencies` | Frequency grid of the synthesis FFT, in Hz. |
| `magnitude` | Band-limited magnitude imposed on the synthesis spectrum, normalised to a peak of 1 (linear). |
| `group_delay` | Synthesized group delay `tau_G(f)` on `frequencies`, in seconds: the time at which each frequency is swept through. |
| `f_range` | `(f1, f2)` band covered by the sweep, in Hz. |
| `crest_factor_db` | Peak-to-RMS ratio over the sweep's central (constant-envelope) interval, in dB. A time-domain swept sine has the ideal 3.01 dB; the frequency-domain synthesis stays close to it (Mueller & Massarani 2001, Sec. 4.3: normally below 4 dB). Their figure assumes the slight magnitude smoothing the paper applies before synthesis, which this module does not implement: typical shaped sweeps here measure about 4.2-4.3 dB. |

### ShapedSweepResult.plot()

```python
ShapedSweepResult.plot(
    ax: None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> tuple[Axes, Axes]

ShapedSweepResult.plot(
    ax: Axes,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the sweep waveform and its spectrum against the target.

Two stacked panels: the time-domain waveform, and the sweep's Welch
magnitude spectrum overlaid on the synthesis target (both in dB re
their in-band maximum). With `ax` given, only the spectrum panel
is drawn on it. Requires matplotlib
(the `[plot]` extra).

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | Label language, `"en"` (default) or `"es"`. |

### ShapedSweepResult.size

*property*

Number of samples in the sweep.

## sweep_signal

```python
sweep_signal(
    fs: float,
    f1: float,
    f2: float,
    duration_s: float,
    *,
    amplitude: float = 1.0,
    fade: float = 0.01,
) -> NDArray[np.float64]
```

Generate an exponential sine sweep (ESS) with exact analytic phase.

The instantaneous frequency rises exponentially from `f1` to `f2`,
$f(t) = f_1 (f_2/f_1)^{t/T}$, so the time spent per octave is
constant and the sweep mimics a pink-noise excitation
(ISO 18233:2006, B.3.2). The phase is the closed-form integral of
$2 \pi f(t)$ (Farina, AES 108th Conv., 2000; ISO 18233 Bibliography
[14]), avoiding numerical phase accumulation.

**Parameters**

| Name | Description |
| :--- | :--- |
| `fs` | Sampling frequency in Hz. |
| `f1` | Start frequency in Hz (at or below the lowest band edge to be measured, ISO 18233 B.3.1). Must be > 0. |
| `f2` | Stop frequency in Hz (at or above the highest band edge). Must satisfy $f_1 < f_2 \le f_\mathrm{s}/2$. |
| `duration_s` | Sweep duration in seconds. Any duration may be used; a longer sweep raises the effective signal-to-noise ratio (B.2, B.6). |
| `amplitude` | Peak amplitude of the sweep. Default 1.0. |
| `fade` | Half-Hann fade-in/out length as a fraction of the sweep duration, applied to suppress start/stop transients (B.3.3). Default 0.01. Set to 0.0 to disable. Because the sweep frequency is logarithmic in time, the fades consume roughly `fade*log2(f2/f1)` octaves at each band edge (the fade-out lands on the highest frequencies): with the default 0.01 the top ~29 dB of the highest band is unusable, so choose `f1`/`f2` with margin beyond the analysis range (ISO 18233 B.3.1) rather than relying on a smaller fade. |

**Returns:** The sweep samples, length `round(duration_s*fs)`.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `f1`, `f2`, `fade` or `fs` is not a single number. |
