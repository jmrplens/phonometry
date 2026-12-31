---
title: "psychoacoustics.quality.sharpness"
description: "Sharpness per DIN 45692:2009-08."
sidebar:
  label: "sharpness"
---

Sharpness per DIN 45692:2009-08.

Sharpness rates the high-frequency emphasis of a sound in acum, computed
as the g(z)-weighted first moment of the specific loudness pattern
(DIN 45692 Equation 1) over the 24 Bark critical-band scale, normalized so
the reference sound, critical-band-wide narrowband noise at 1 kHz
(920 Hz to 1080 Hz) at 60 dB overall level, yields exactly 1.00 acum
(clause 6). The informative Annex B variants of Aures and von Bismarck are
provided as alternative methods with the literal factor 0.11 printed in
Formulas (B.1)/(B.2); with it the reference sound lands near, not exactly
at, 1.00 acum (~0.96 Aures / ~1.02 von Bismarck through this front-end).

**The test noises read 2.4 % low.**  Tables A.2 and A.3 give the target
sharpness of 41 noises of 4 sone, and one of them is the reference sound.  The
other 40 read 0.5 % to 3.5 % under their targets, 2.4 % on average, all within
the 5 % or 0.05 acum of clause 6.  The cause is the unit and not the pattern of
loudness.  Clause 5.2 has the constant `k` bring the reference sound to
1 acum, which takes 0.1079 here, and the other 40 targets, set in listening
tests (clause 6), ask for 0.1106 on average: the 1.00 acum of the 1 kHz band
stands 3 % under the middle of its two neighbours in Table A.2, 0.93 and 1.13.
It does not follow the frequency, for the critical band at 570 Hz reads 2.4 %
low and the one at 8.5 kHz 2.2 %.  With 0.1106 the reference sound would read
1.025 acum, so the library keeps the constant the clause defines.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## sharpness_din

```python
sharpness_din(
    x: Signal | NumericArrayLike,
    fs: int | np.integer[Any] | None = None,
    field: Literal['free', 'diffuse'] = 'free',
    method: Literal['din', 'aures', 'bismarck'] = 'din',
    *,
    calibration_factor: float | None = None,
) -> float
```

Sharpness of a signal per DIN 45692:2009-08 (stationary analysis).

The specific loudness comes from the ISO 532-1 Zwicker stationary
method (the DIN 45631 basis named by DIN 45692); the sharpness is its
g(z)-weighted first moment, normalized so the reference sound of
clause 6 (critical-band-wide noise, 1 kHz, 60 dB) gives 1.00 acum.
Verification tolerance per clause 6: 5 % or 0.05 acum against the
target values of Tables A.2 and A.3, which all 41 noises hold. The 40
besides the reference read 0.5 % to 3.5 % low, 2.4 % on average
(-0.03 acum at 2.5 kHz, -0.15 acum at 8.5 kHz), because clause 5.2 fixes
the unit on the reference sound alone: it takes a constant of 0.1079,
where the other targets, set in listening tests, ask for 0.1106 on
average.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Input signal (1D), in Pa after `calibration_factor`. Accepts a [`phonometry.io.Signal`](/reference/api/io/io/#signal); the rate and the factor are resolved by [`loudness_zwicker`](/reference/api/psychoacoustics/zwicker/#loudness_zwicker), which this is a weighted moment of, so both arrive here on exactly the terms they have there. |
| `fs` | Sample rate in Hz. Required for a bare array; a [`Signal`](/reference/api/io/io/#signal) brings its own, and an explicit value that disagrees with it raises. |
| `field` | `'free'` (default) or `'diffuse'`. |
| `method` | `'din'` (default), `'aures'` or `'bismarck'`. |
| `calibration_factor` | Digital-units-to-Pa factor. An explicit value wins over the one a Signal carries. |

**Returns:** Sharpness in acum.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `field` or `method` is not a text. |

## sharpness_din_from_specific

```python
sharpness_din_from_specific(
    specific: NumericArrayLike,
    method: Literal['din', 'aures', 'bismarck'] = 'din',
) -> float
```

Sharpness in acum from a specific-loudness pattern (DIN 45692 Eq. 1).

**Parameters**

| Name | Description |
| :--- | :--- |
| `specific` | Specific loudness N'(z) at 0.1 Bark steps (240 values), e.g. `ZwickerLoudness.specific`. |
| `method` | `'din'` (default, Eq. 1), or the informative Annex B variants `'aures'` / `'bismarck'`. |

**Returns:** Sharpness in acum (0.0 for silence).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `method` is not a text, or `specific` holds a text or a value that is not a real number. |
