---
title: "speech.sti"
description: "Speech Transmission Index (STI) per IEC 60268-16:2020 (Edition 5)."
sidebar:
  label: "sti"
---

Speech Transmission Index (STI) per IEC 60268-16:2020 (Edition 5).

Implements the full-STI indirect method from impulse responses (Schroeder
modulation transfer function), the direct STIPA method on recorded signals
(Annex B), an Ed.5-conformant STIPA test-signal generator (Ed.5 clauses
A.5 and A.6.1, Ed.4 clause A.4) and the Annex M adjustment of a measured
result to other speech and occupancy-noise levels. Only the male speech
option exists: Edition 5 removed the female spectrum and weighting factors
(foreword, item d).

The computation chain (octave-band MTF -> auditory masking and reception
threshold correction -> effective SNR clipped to +/-15 dB -> transmission
indices -> band MTI -> weighted STI) is numerically identical between
Ed.4 (2011) clauses A.5.2-A.5.6 and Ed.5, which moves them to A.2 and A.3;
the only Ed.5 numeric change is the male test-signal spectrum (A.6.1).

The level adjustment of [`sti_adjusted_for_levels`](/reference/api/speech/sti/#sti_adjusted_for_levels) is the four-step
procedure of Ed.4 (2011) Annex M, verified against the printed
intermediates of its Table M.1. The Ed.5 foreword (item g) says greater
information is given in Annex M about these adjustments, and its table of
contents grows the annex from three printed pages to ten and adds a flow
chart of the steps; the body of the Ed.5 annex could not be obtained, so
what those pages add beside this procedure is unknown here.

The index models one ear. Ed.4 (2011) clause 7.10 says the STI model "is
essentially based on monaural listening" and that no clear measurement method
exists for the binaural advantage it leaves out; with an artificial head it
recommends using "the STI results for the best ear". Each ear is therefore a
call of its own here, and the higher of the two STI is the one to keep. In
Ed.5 the subject is clause 8.11, known here by its title alone, "Binaural STI
measurements": its text could not be obtained.

The length an impulse response needs is cited from Ed.4 (2011) for the same
reason. Its clause 6.2 b) says that it "shall be at least 1,6 s and not less
than half of the reverberation time of the room", and clause 8.3 a) asks the
same of a simulated response. Ed.5 keeps both clauses in its table of
contents, as 6.2 "Application" and 9.3 "Prediction from simulated impulse
response", and their text could not be obtained. Hak, King and Vertegaal
(STIPA: a comparison between direct and indirect measuring methods, DAGA
2024), who work from the 2020 edition, give the same two lengths for the
indirect method.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## sti_adjusted_for_levels

```python
sti_adjusted_for_levels(
    mtf: NumericArrayLike,
    *,
    measured_levels: NumericArrayLike,
    measured_ambient: NumericArrayLike | None = None,
    operational_levels: NumericArrayLike,
    operational_ambient: NumericArrayLike | None = None,
) -> STIResult
```

STI of a measured MTF matrix moved to other speech and noise levels.

A room is measured empty, at whatever level the test signal ran; the
question is what the STI would be with the room occupied and the talker
at the operational level. The four steps of IEC 60268-16 Annex M answer
it without measuring again:

1. acquire the modulation transfer matrix together with the speech and
   background-noise octave-band levels that were present during the
   measurement (`mtf`, `measured_levels`, `measured_ambient`);
2. divide out the correction those levels produced, which removes the
   background noise, the auditory masking and the reception threshold
   and leaves the matrix of the transmission channel alone;
3. multiply by the correction the operational levels produce, putting
   the occupancy noise, masking and threshold of the simulated
   condition back in;
4. process the resulting matrix into the index by the usual Ed.4 A.5.4
   to A.5.6 chain.

Steps 2 and 3 run the one level-dependent correction of Ed.4 clause A.5.3
that the forward chain applies, once inverted and once as it stands, so
the adjustment cannot drift from the masking and threshold model the
rest of the module uses.

What is implemented is the Ed.4 (2011) Annex M procedure, verified
against the printed intermediates of its Table M.1 worked example. The
Ed.5 foreword (item g) says greater information is given in Annex M
about these adjustments, and its table of contents grows the annex from
three printed pages to ten; the body of the Ed.5 annex could not be
obtained, so what those pages add beside this procedure is unknown
here.

:::note
`mtf` is the matrix *as measured*, with the noise, masking
and threshold of the measurement still in it, which is what
[`STIResult.mtf`](/reference/api/speech/sti/#stiresult) holds after a measurement run
with `levels` and `ambient`. Feeding a matrix that never had them
applied removes what was never added and lowers the result.
[`STIResult.adjusted_for_levels`](/reference/api/speech/sti/#stiresultadjusted_for_levels) takes the measurement levels
from the result itself and is the safe route.
:::

**Parameters**

| Name | Description |
| :--- | :--- |
| `mtf` | Measured modulation transfer matrix, shape (7, n_modulation_frequencies). |
| `measured_levels` | Speech octave-band levels during the measurement, dB SPL (7 values). |
| `measured_ambient` | Background-noise octave-band levels during the measurement, dB SPL (7 values); `None` for a measurement whose matrix carries masking and threshold but no noise. |
| `operational_levels` | Speech octave-band levels of the condition being simulated, dB SPL (7 values). |
| `operational_ambient` | Occupancy-noise octave-band levels of that condition, dB SPL (7 values); `None` simulates a silent room. |

**Returns:** [`STIResult`](/reference/api/speech/sti/#stiresult) at the operational levels, carrying them in `band_levels` and `ambient_levels`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if a level vector is not 7 finite values, or `mtf` is not a (7, n) matrix of finite non-negative values. |
| TypeError | if `measured_ambient`, `measured_levels`, `mtf`, `operational_ambient` or `operational_levels` holds a text or a value that is not a real number. |

## sti_from_impulse_response

```python
sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None,
    snr: None,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult

sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None = ...,
    snr: None = ...,
    *,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult

sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None = ...,
    snr: NumericArrayLike | None = ...,
    levels: NumericArrayLike | None = ...,
) -> STIResult
```

Full STI from a room/system impulse response (indirect method).

The impulse response is filtered into the seven octave bands 125 Hz to
8 kHz and the modulation transfer function is obtained from the Schroeder
integral (IEC 60268-16, indirect method):

$$
m_k(f_m) = \left| \int h_k^2(t)\, \mathrm{e}^{-j 2\pi f_m t}\, dt \right| \Big/ \int h_k^2(t)\, dt
$$

at the 14 modulation frequencies 0.63-12.5 Hz
(Ed.4 A.2.2, Ed.5 A.1.4). The result then follows the standard chain: optional noise
degradation, optional auditory masking and absolute reception
threshold correction, effective SNR clipped to +/-15 dB, transmission
indices, band MTIs and the male-weighted STI (Ed.5 Table A.1).

When neither `levels` nor `ambient` is given the level-dependent
auditory masking and the absolute reception threshold corrections are
skipped (they require absolute band levels), matching the common
"noise-free indirect measurement" use of the standard.

Each band is filtered forward and backward by a Butterworth band-pass
whose pair of passes is 3.01 dB down at the band edges, at least 42 dB
down at the centre of each adjacent band and inside the limits of IEC
61260-1:2014 class 1, which is what IEC 60268-16:2020, A.3.2 (printed
p. 51) asks of the analysis filters. The record is taken as silent before
its first sample and after its last, and what a band rings there is part
of $h_k$.

The response has to be long enough. IEC 60268-16:2011 (Edition 4),
6.2 b) says that it "shall be at least 1,6 s and not less than half of the
reverberation time of the room", and 8.3 a) asks the same of a simulated
one; Edition 5 keeps both clauses (6.2 and 9.3), but their text could not
be obtained. A response cut while it still decays reads high: decaying
noise with $T$ = 2 s reads 0.437 whole and 0.502 cut at 0.3 s. A
record under 1.6 s is given an [`STIWarning`](/reference/api/speech/sti/#stiwarning), which does not matter
if the response had already died out before the end of the record. Two
things are left to the caller. The half of the reverberation time is not
checked, because the function does not know it: with a decay longer than
3.2 s, 1.6 s is not enough for the clause. And a response that was cut and
then filled with zeros has the length without the decay, so no warning
tells it.

The result also gives the STIPA(IR), the STIPA the response predicts, as
[`STIResult.stipa_ir`](/reference/api/speech/sti/#stiresultstipa_ir).

:::note
Measured on 1000 decaying Gaussian noise responses per
reverberation time $T$ at 48 kHz, against the closed form of an
exponential decay, $m = 1/\sqrt{1 + (2\pi f_m T/\ln 10^6)^2}$:

- The STI reads 0.001 low at $T$ = 0.1 s, within 0.0005 from
  0.2 s to 0.5 s, and 0.002, 0.003, 0.006 and 0.011 high at 1 s, 2 s,
  4 s and 8 s. For scale, IEC 60268-16:2020, C.3.3 allows a
  systematic error of 0.01 STI. One response scatters around those
  means with a standard deviation of 0.004 to 0.007.
- With a long decay the single values of a noise response read high,
  most in the narrowest band. At 12.5 Hz the mean value is 0.06 to
  0.085 high in the 125 Hz band from 1 s to 8 s, 0.04 to 0.05 in the
  250 Hz band and at most 0.014 from 1 kHz up. It comes from taking
  the modulus of the transform of one finite noise record, not from
  the integration: the transfer function of the mean intensity of
  the 1000 responses is within 0.005 of the closed form from 2 s up.
- With a short decay the analysis pair, whose own response lasts
  about the reciprocal of its bandwidth, lowers the highest
  modulation frequencies of the lowest bands. The 12.5 Hz value of
  the 125 Hz band reads 0.06 low at 0.1 s and 0.125 s, 0.045 at 0.2 s
  and 0.03 at 0.25 s; that of the 250 Hz band 0.02 low up to 0.125 s;
  from 500 Hz up no value moves by more than 0.005.
- One value of one response scatters with a standard deviation of up
  to 0.16, in the 125 Hz band.
:::

**Parameters**

| Name | Description |
| :--- | :--- |
| `ir` | Impulse response (1D), at least 1.6 s and half of the reverberation time long. An artificial head gives one per ear: rate each and keep the higher STI, the best ear that IEC 60268-16:2011 clause 7.10 recommends using. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples and then cancels: every modulation index is normalised by the total intensity of its own band, so a factor on the record moves neither the transfer values nor the STI. The absolute levels the noise corrections need arrive through `levels` and `ambient`, in dB, not from the samples. |
| `fs` | Sample rate in Hz (>= 22.5 kHz so the 8 kHz band fits). Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `snr` | Optional signal-to-noise ratio in dB, scalar or one value per octave band. Degrades m by 1/(1 + 10^(-SNR/10)); combined with `levels` it is interpreted as ambient levels `levels - snr` so noise is not applied twice. Mutually exclusive with `ambient`. |
| `levels` | Optional speech octave-band levels in dB SPL (7 values) at the listener position; enables the auditory masking (Ed.5 Table A.2) and reception threshold (Ed.5 Table A.3) corrections. |
| `ambient` | Optional ambient noise octave-band levels in dB SPL (7 values); requires `levels`. |

**Returns:** [`STIResult`](/reference/api/speech/sti/#stiresult) with `mtf` of shape (7, 14).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for an `ir` that is not 1D, is silent or has an octave band that holds no energy, a rate below 22.5 kHz, `snr` and `ambient` together, `ambient` without `levels`, or a band vector of the wrong length. |
| TypeError | if `fs` is not a single number, or `ambient`, `levels` or `snr` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| STIWarning | when `ir` is shorter than 1.6 s. |

## stipa

```python
stipa(
    x: Signal | NumericArrayLike,
    fs: float | None,
    reference: Signal | NumericArrayLike | None,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult

stipa(
    x: Signal | NumericArrayLike,
    fs: float | None = ...,
    reference: Signal | NumericArrayLike | None = ...,
    *,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult

stipa(
    x: Signal | NumericArrayLike,
    fs: float | None = ...,
    reference: Signal | NumericArrayLike | None = ...,
    levels: NumericArrayLike | None = ...,
) -> STIResult
```

STIPA on a recorded test signal (direct method, Annex B).

The recording is filtered into the seven octave bands, squared and
low-passed (~100 Hz) into intensity envelopes, and the modulation
depths at the two Table B.1 modulation frequencies of each band are
measured with the sine/cosine correlation over an integer number of
periods (Ed.4 A.5.2; the same in Ed.5). The modulation transfer values are the
measured depths normalized by the source modulation index 0.55
(Annex B), or by the depths measured on `reference` when the
actually emitted signal is supplied, and feed the same masking /
threshold / TI / STI chain as the full method.

Physical background noise is already contained in the recording; use
`levels` (and optionally `ambient`) only to enable the absolute
level-dependent corrections, which are otherwise skipped.

This is the STIPA, measured with its test signal. What an impulse
response predicts for it is the STIPA(IR),
[`STIResult.stipa_ir`](/reference/api/speech/sti/#stiresultstipa_ir), and the two need not agree in one room. The
carriers of the signal are half an octave wide, with half an octave of
silence between one and the next (IEC 60268-16:2020, A.5.2, printed
p. 54), and the indirect method analyses whole octaves, so the direct
method reads the decay of the middle half of each octave alone. On
synthetic responses with a single decay of 1.5 s they read 0.504 and
0.498; where the middle half octave of every band decays in 0.6 s and the
rest in 3 s, STIPA reads 0.65 and STIPA(IR) 0.40. Annex B (B.1, printed
p. 57) gives the STIPA(IR) that use alone: it "is only useful to predict
the deviation between STIPA and Full STI measurement results".

An [`STIWarning`](/reference/api/speech/sti/#stiwarning) is emitted when the recording is shorter than
the recommended 15 s (IEC 60268-16 STIPA practice, 15 s to 25 s),
because the slow modulation components are then averaged over too few
periods and the recovered modulation depths, and hence the STI, are
biased low (an ideal loopback of one test signal gives STI 0.952 at 5 s
and 0.998 at 18 s; over the 40 test signals of seeds 0 to 39, 0.92 to
0.99 and 0.97 to 1.00).

A recording is a stretch of a signal that does not stop at its ends, and
where it is cut each analysis filter sees the tones outside its band
switched. The time a band takes to ring out, 30 times the reciprocal of
its bandwidth (0.34 s in the 125 Hz band, 5 ms in the 8 kHz band), is
left off both ends of the band before its envelope is smoothed, so the
cuts are not read as modulation. The shortest recording accepted is 1.76 s: the 500 Hz band
must hold one period of its 0.63 Hz modulation between its two ends.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Recorded STIPA signal (1D), 15 s to 25 s recommended. An artificial head gives one per ear: rate each and keep the higher STI, the best ear that IEC 60268-16:2011 clause 7.10 recommends using. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal), whose calibration is applied to the samples and then cancels: every modulation index is normalised by the total intensity of its own band, so a factor on the record moves neither the transfer values nor the STI. The absolute levels the noise corrections need arrive through `levels` and `ambient`, in dB, not from the samples. |
| `fs` | Sample rate in Hz (>= 22.5 kHz). Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises instead of silently winning. |
| `reference` | Optional reference recording of the undistorted test signal; its measured modulation depths replace the nominal 0.55 as normalization (useful for non-conformant sources). Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal). It is a second recording of the same test signal, so it has to share the rate: two Signals that disagree are refused rather than arbitrated, and measuring the reference on a rate that is not its own would return a perfect STI for a mismatch. Its calibration is applied like any other record's, and then cancels, because what is taken from it is a modulation depth and those are normalised. |
| `levels` | Optional speech octave-band levels in dB SPL (7 values) enabling auditory masking and reception threshold corrections. |
| `ambient` | Optional ambient noise octave-band levels in dB SPL (7 values); requires `levels`. |

**Returns:** [`STIResult`](/reference/api/speech/sti/#stiresult) with `mtf` of shape (7, 2).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for an `x` or a `reference` that is not 1D or is too short to hold one period of every modulation between the ends left out (1.76 s), a rate below 22.5 kHz, a `reference` with no modulation in a band, `ambient` without `levels`, or a band vector of the wrong length. |
| TypeError | if `fs` is not a single number, or `ambient` or `levels` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| STIWarning | when `x` is shorter than 15 s, when an octave band of it holds no energy, or when a modulation transfer value is above 1.3. |

## stipa_signal

```python
stipa_signal(
    fs: float,
    *,
    duration_s: float = 18.0,
    level: float | None = None,
    seed: int | None = None,
) -> NDArray[np.float64]
```

Generate an IEC 60268-16:2020 conformant STIPA test signal.

Pink-noise carriers are band-limited to half-octave bands centred on
the seven octave-band frequencies (Ed.5 clause A.5, Ed.4 A.4), set to the
Ed.5 male speech spectrum of clause A.6.1 (`-2,5; 0,5; 0; -6; -12; -18; -24`
dB re the 500 Hz band) and intensity-modulated with
`0.5 (1 + 0.55 (sin 2 pi f1 t - sin 2 pi f2 t))`: the Table B.1
frequency pair of each band, 180 degrees between components, applied
in amplitude through its square root (Annex B).

**Parameters**

| Name | Description |
| :--- | :--- |
| `fs` | Sample rate in Hz (>= 22.5 kHz). |
| `duration_s` | Duration in seconds (the standard recommends 15 s to 25 s; default 18 s). |
| `level` | Optional overall level in dB SPL: the output is scaled so its RMS, taken as pascals, sits at `level` re 20 uPa. Default (None) normalizes the RMS to 0.1 (digital full scale headroom for the 12-14 dB crest factor). |
| `seed` | Seed for the pink-noise generator (None: random). |

**Returns:** Test signal, 1D array of `round(duration_s * fs)` samples.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `duration_s` or `fs` is not a single number. |

## STIResult

```python
STIResult(
    sti: float,
    mti: NDArray[np.float64],
    mtf: NDArray[np.float64],
    band_levels: NDArray[np.float64] | None,
    rating: Literal['U', 'J', 'I', 'H', 'G', 'F', 'E', 'D', 'C', 'B', 'A', 'A+'],
    ambient_levels: NDArray[np.float64] | None = None,
)
```

Result of a Speech Transmission Index computation.

`mtf` holds the modulation transfer values actually used for the
transmission indices, i.e. after the optional SNR / masking /
reception-threshold corrections and after clipping to [0, 1]; its
shape is (7, 14) for full STI and (7, 2) for STIPA. `mti` is the
per-band modulation transfer index (7,), `band_levels` and
`ambient_levels` echo the speech and background-noise octave-band
levels used for the level-dependent corrections (None when they were
skipped) and `rating` is the Annex F qualification letter
(`A+` .. `U`).

The two level spectra are what `adjusted_for_levels` reads to
undo the corrections they produced, so a result that carries them can
be moved to another speech and occupancy-noise condition.

**Attributes**

| Name | Description |
| :--- | :--- |
| `rating` | One of `"U"`, `"J"`, `"I"`, `"H"`, `"G"`, `"F"`, `"E"`, `"D"`, `"C"`, `"B"`, `"A"` or `"A+"`. |

### STIResult.adjusted_for_levels()

```python
STIResult.adjusted_for_levels(
    *,
    operational_levels: NumericArrayLike,
    operational_ambient: NumericArrayLike | None = None,
) -> STIResult
```

This result moved to another speech and noise condition (Annex M).

The measurement condition is the one this result already carries in
`band_levels` and `ambient_levels`, so only the target condition
is passed: what the room would have scored occupied, or with the
talker raised to the operational level. See
[`sti_adjusted_for_levels`](/reference/api/speech/sti/#sti_adjusted_for_levels), which does the work and states the
edition the procedure comes from.

**Parameters**

| Name | Description |
| :--- | :--- |
| `operational_levels` | Speech octave-band levels of the condition being simulated, in dB SPL (7 values). |
| `operational_ambient` | Occupancy-noise octave-band levels of that condition, in dB SPL (7 values); `None` simulates a silent room. |

**Returns:** A new [`STIResult`](/reference/api/speech/sti/#stiresult) at the operational levels.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | if this result carries no speech band levels, i.e. it was computed without the level-dependent corrections and its modulation transfer matrix holds nothing to undo, or if `operational_levels` or `operational_ambient` is not 7 finite values. |
| TypeError | if `operational_levels` or `operational_ambient` holds a text or a value that is not a real number. |

### STIResult.plot()

```python
STIResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the per-band MTI bars with the STI and rating letter.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

### STIResult.report()

```python
STIResult.report(
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    engine: Literal['reportlab'] = 'reportlab',
    verbose: bool = False,
    language: Literal['en', 'es'] = 'en',
) -> str
```

Render an IEC 60268-16 speech-transmission-index fiche to a PDF.

Writes a one-page voice-alarm / public-address intelligibility
verification report: a standard-basis line stating the measurement
method (the full STI indirect method from an impulse response, or the
direct STIPA method on a recorded signal), an optional metadata header
block, a per-octave-band modulation transfer index table beside the
per-band MTI bars (the result's own `plot`), the boxed
`STI = X` single number with the Annex F qualification band, an
optional verdict row and a footer with the fixed disclaimer.

**Parameters**

| Name | Description |
| :--- | :--- |
| `path` | Destination path of the PDF file. |
| `metadata` | Optional [`ReportMetadata`](/reference/api/building/insulation/#reportmetadata); `None` produces a bare fiche (body, result and disclaimer only). A supplied `requirement` is read as the minimum required STI (a higher STI passes). |
| `engine` | Rendering back end; only `"reportlab"` is supported. |
| `verbose` | Accepted for a uniform signature; it has no effect on the single-layout STI fiche. |
| `language` | Fiche language: `"en"` (default, English) or `"es"` (Spanish, with a comma decimal separator). |

**Returns:** The written `path` as a `str`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `engine` is not `"reportlab"` or `language` is not a supported language. |
| ImportError | If reportlab is not installed (the `[report]` extra), or matplotlib is missing for the embedded figure (the `[plot]` extra). |

### STIResult.stipa_ir

*property*

STIPA(IR): the STIPA an impulse response predicts.

The two modulation frequencies per octave band of the STIPA method
(Table B.1) are read from the impulse response, with the corrections
`mtf` carries, and taken to an index as `sti` is.
IEC 60268-16:2020, B.1 (printed p. 57) names the value: "If the
indirect method is used to derive a STIPA result, it shall be referred
to as STIPA(IR)" (Ed.4 6.1 says the same), so report it under that
name and never as a STIPA. The same page gives its use: it "is only
useful to predict the deviation between STIPA and Full STI measurement
results", which is `stipa_ir - sti`. The index to rate a room by
from its impulse response is `sti`.

Thirteen of them are columns of `mtf`; the 6.25 Hz of the 2 kHz
band is not among the fourteen, and a result read from an impulse
response holds it apart. A matrix passed by hand to
[`sti_adjusted_for_levels`](/reference/api/speech/sti/#sti_adjusted_for_levels) does not, and its value reads that
frequency at the 6.3 Hz of the full method, which moves it by 0.0012
or less on decaying noise with reverberation times from 0.2 s to 8 s.

`None` when the matrix does not hold the fourteen frequencies of
the full method, as that of [`stipa`](/reference/api/speech/sti/#stipa) does not: that result is a
STIPA, measured with the signal. The name holds for a matrix read
from an impulse response; a result moved to other levels keeps it.

## STIWarning

Warns about suspect STI/STIPA measurements or inputs.
