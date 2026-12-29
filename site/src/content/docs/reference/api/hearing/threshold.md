---
title: "hearing.threshold"
description: "Age-related hearing threshold (ISO 7029:2017) and audiometric reference zero (ISO 389-7:2005)."
sidebar:
  label: "threshold"
---

Age-related hearing threshold (ISO 7029:2017) and audiometric reference zero
(ISO 389-7:2005).

Implements the statistical distribution of the hearing threshold of an
otologically normal population as a function of age and sex (ISO 7029:2017),
and the reference threshold of hearing under free-field and diffuse-field
listening (ISO 389-7:2005, Table 1), over the audiometric frequencies from
125 Hz to 8000 Hz.

ISO 7029 gives the median threshold deviation from the value at age 18 as
$dH_\mathrm{md} = a \, (\mathrm{age} - 18)^b$ (clause 4.2, Table 1) and the
spread around the
median as two half-Gaussian standard deviations `su` (worse than median) and
`sl` (better than median), each a fifth-degree polynomial in `age - 18`
(clause 4.3, Tables 2-5). A population fractile is obtained by shifting the
median by the standard-normal quantile times the appropriate spread
(clause 4.4 / Annex A).

The ages run from 18 to 80 years, and above 70 years the values from 3000 Hz to
8000 Hz are informative only (clause 4.1). A call past either age warns with
[`HearingThresholdWarning`](/reference/api/hearing/threshold/#hearingthresholdwarning). Past 80 years the polynomials of the spreads
are extrapolated, and where one of them has fallen to zero it is NaN with every
fractile on its side of the median.

The noise-induced permanent threshold shift of ISO 1999 (which combines a noise
component with this age component) is not part of this module.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## age_threshold

```python
age_threshold(
    age: float,
    sex: Literal['male', 'female'] = 'male',
    fractile: float = 0.5,
    frequencies: NumericArrayLike | None = None,
) -> AgeThresholdResult
```

Age-related hearing threshold distribution (ISO 7029:2017).

Returns, per audiometric frequency, the median threshold deviation from the
value at age 18 (clause 4.2), the upper/lower half-Gaussian spreads
(clause 4.3) and the threshold at the requested population `fractile`
(clause 4.4): `median + z * spread` where `z` is the standard-normal
quantile of `fractile` and the spread is the upper one above the median
(worse hearing) or the lower one below it.

The standard gives its values from 18 to 80 years, and marks those from
3000 Hz to 8000 Hz above 70 years as informative only (clause 4.1). Past
80 years the formulae are extrapolated. The median goes on rising, but the
polynomials of the spreads can fall through zero: at 8000 Hz the upper one of
men does at 80.6 years, and the lower one of women at 90.0 years. A negative
spread would put the worst-hearing tenth on the better side of the median, so
from the age a spread reaches zero on, it is NaN, and so is every fractile on
its side of the median. The NaN is the library's reading: the standard gives
nothing there.

**Parameters**

| Name | Description |
| :--- | :--- |
| `age` | Listener age, in years (must be at least 18). |
| `sex` | `"male"` or `"female"`. |
| `fractile` | Population fractile in the open interval (0, 1); `0.5` gives the median. The standard calls the tails of its distributions reliable only from 0.05 to 0.95 (clause 4.4); a fractile beyond is computed all the same. |
| `frequencies` | Optional subset of the audiometric frequencies, in hertz; `None` uses all eleven (125 Hz to 8000 Hz). |

**Returns:** An [`AgeThresholdResult`](/reference/api/hearing/threshold/#agethresholdresult) with the distribution and `.plot()`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for an age below 18 or not finite, an unknown sex, a fractile outside (0, 1), or an unknown frequency. |
| TypeError | if `age` or `fractile` is not a single number, or `sex` is not a text, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HearingThresholdWarning | if `age` is past 80 years, or past 70 years with a frequency from 3000 Hz up among those asked for. The message names the frequencies where a spread is NaN. |

## AgeThresholdResult

```python
AgeThresholdResult(
    age: float,
    sex: Literal['male', 'female'],
    fractile: float,
    frequencies: NDArray[np.float64],
    median: NDArray[np.float64],
    spread_upper: NDArray[np.float64],
    spread_lower: NDArray[np.float64],
    threshold: NDArray[np.float64],
)
```

Age-related hearing threshold distribution (ISO 7029:2017).

All arrays are in dB and aligned with [`AUDIOMETRIC_FREQUENCIES_HZ`](/reference/api/hearing/threshold/#audiometric_frequencies_hz).

**Attributes**

| Name | Description |
| :--- | :--- |
| `age` | Listener age, in years. |
| `sex` | `"male"` or `"female"`. |
| `fractile` | Population fractile of `threshold` (0-1). |
| `frequencies` | Audiometric frequencies, in hertz. |
| `median` | Median threshold deviation from age 18 (clause 4.2). |
| `spread_upper` | Upper half-Gaussian standard deviation `su`; NaN where its polynomial, extrapolated past 80 years, has fallen to zero. |
| `spread_lower` | Lower half-Gaussian standard deviation `sl`; NaN on the same terms. |
| `threshold` | Threshold deviation at `fractile` (clause 4.4); NaN where the spread on its side of the median is. |

### AgeThresholdResult.plot()

```python
AgeThresholdResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the median threshold with the fractile band over frequency.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## AUDIOMETRIC_FREQUENCIES_HZ

*Constant* (`numpy.ndarray, shape (11,)`).

## EARPHONE_COUPLERS

*Constant* (`mapping`).

```python
EARPHONE_COUPLERS = {'DT 48': 'IEC 60303 acoustic coupler', 'TDH 39': 'IEC 60303 acoustic coupler', 'other supra-aural': 'IEC 60318 artificial ear'}
```

## earphone_reference_level

```python
earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    frequencies: None = None,
) -> NDArray[np.float64]

earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'],
    frequencies: float | np.floating[Any] | np.integer[Any],
) -> float

earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: float | np.floating[Any] | np.integer[Any],
) -> float

earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'],
    frequencies: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

earphone_reference_level(
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    frequencies: NumericArrayLike | None = None,
) -> float | NDArray[np.float64]
```

Reference equivalent threshold sound pressure level (ISO 389-1:1998).

The sound pressure level, in dB re 20 uPa, that an audiometer has to
produce **in the coupler** for a hearing level of 0 dB HL. It is what
audiometric zero means for a supra-aural earphone, and it depends on the
earphone model and on the coupler it is calibrated on, which is why the
standard prints two tables rather than one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `earphone` | `"DT 48"` or `"TDH 39"` (Table 1, on the IEC 60303 coupler), or `"other supra-aural"` (Table 2, on the IEC 60318 artificial ear, for an earphone meeting the requirements of 4.3). |
| `frequencies` | Optional subset of [`RETSPL_FREQUENCIES_HZ`](/reference/api/hearing/threshold/#retspl_frequencies_hz), in hertz; `None` uses all twenty-three. |

**Returns:** The reference level, in dB, aligned with the frequencies. A `float` for a number, an array for a sequence or an array, a zero-dimensional one included, and every frequency without frequencies.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | For an unknown earphone or frequency. |
| TypeError | if `earphone` is not a text, or `frequencies` holds a text or a value that is not a real number. |

## EARPHONES

*Constant* (`tuple`).

```python
EARPHONES = ('DT 48', 'TDH 39', 'other supra-aural')
```

## FIELDS

*Constant* (`tuple`).

```python
FIELDS = ('free', 'diffuse')
```

## hearing_level_to_coupler_spl

```python
hearing_level_to_coupler_spl(
    hearing_level: float | np.floating[Any] | np.integer[Any],
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: float | np.floating[Any] | np.integer[Any],
) -> float

hearing_level_to_coupler_spl(
    hearing_level: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: NumericArrayLike | None = None,
) -> NDArray[np.float64]

hearing_level_to_coupler_spl(
    hearing_level: float | np.floating[Any] | np.integer[Any],
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

hearing_level_to_coupler_spl(
    hearing_level: NumericArrayLike,
    earphone: Literal['DT 48', 'TDH 39', 'other supra-aural'] = ...,
    *,
    frequencies: NumericArrayLike | None = None,
) -> float | NDArray[np.float64]
```

An audiogram in dB HL as the level the coupler has to see, in dB SPL.

Hearing level is defined against the audiometric zero, so the two differ
by the reference level of the earphone and nothing else: an audiogram of
0 dB HL is the reference level itself, and every decibel of hearing loss
is a decibel more in the coupler.

**Parameters**

| Name | Description |
| :--- | :--- |
| `hearing_level` | The audiogram, in dB HL, one value per frequency. |
| `earphone` | As in [`earphone_reference_level`](/reference/api/hearing/threshold/#earphone_reference_level). One of `"DT 48"`, `"TDH 39"` or `"other supra-aural"`. |
| `frequencies` | The frequencies the audiogram was taken at; `None` uses all twenty-three of [`RETSPL_FREQUENCIES_HZ`](/reference/api/hearing/threshold/#retspl_frequencies_hz). |

**Returns:** The equivalent sound pressure level in the coupler, in dB. A `float` when `hearing_level` and `frequencies` are both numbers, an array when either is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the audiogram does not match the frequencies, or for an unknown earphone or frequency. |
| TypeError | if `earphone` is not a text, or `hearing_level` or `frequencies` holds a text or a value that is not a real number. |

## HearingThresholdWarning

An age-related threshold past the ages ISO 7029 specifies it for.

## reference_threshold

```python
reference_threshold(
    field: Literal['free', 'diffuse'] = ...,
    frequencies: None = None,
) -> NDArray[np.float64]

reference_threshold(
    field: Literal['free', 'diffuse'],
    frequencies: float | np.floating[Any] | np.integer[Any],
) -> float

reference_threshold(
    field: Literal['free', 'diffuse'] = ...,
    *,
    frequencies: float | np.floating[Any] | np.integer[Any],
) -> float

reference_threshold(
    field: Literal['free', 'diffuse'],
    frequencies: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

reference_threshold(
    field: Literal['free', 'diffuse'] = ...,
    *,
    frequencies: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

reference_threshold(
    field: Literal['free', 'diffuse'] = ...,
    frequencies: NumericArrayLike | None = None,
) -> float | NDArray[np.float64]
```

Reference threshold of hearing (ISO 389-7:2005, Table 1).

The sound pressure level, in dB, that corresponds to the audiometric zero
(0 dB HL) under the given listening condition, at the audiometric
frequencies.

**Parameters**

| Name | Description |
| :--- | :--- |
| `field` | `"free"` (a free field, frontal incidence) or `"diffuse"` (a diffuse field). |
| `frequencies` | Optional subset of the audiometric frequencies, in hertz; `None` uses all eleven (125 Hz to 8000 Hz). |

**Returns:** The reference threshold, in dB, aligned with the frequencies. A `float` for a number, an array for a sequence or an array, a zero-dimensional one included, and every band without frequencies.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for an unknown field or frequency. |
| TypeError | if `field` is not a text, or `frequencies` holds a text or a value that is not a real number. |

## RETSPL_FREQUENCIES_HZ

*Constant* (`numpy.ndarray, shape (23,)`).

## SEXES

*Constant* (`tuple`).

```python
SEXES = ('male', 'female')
```
