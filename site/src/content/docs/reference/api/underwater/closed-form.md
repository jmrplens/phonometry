---
title: "underwater.propagation.closed_form"
description: "Underwater sound propagation: propagation loss (closed-form)."
sidebar:
  label: "closed_form"
---

Underwater sound propagation: propagation loss (closed-form).

Propagation loss `PL`, $N_\mathrm{PL}$ (dB) is the difference between
the source level in a given direction and the mean-square sound pressure level
at the receiver, $N_\mathrm{PL}(x) = L_\mathrm{S} - L_p(x)$ (ISO 18405:2017,
3.4.1.4). Here it is the sum of geometrical spreading and volume absorption:

* [`spreading_loss`](/reference/api/underwater/closed-form/#spreading_loss): geometrical spreading, $20 \log_{10} R$
  (spherical), $10 \log_{10} R$ (cylindrical) or spherical-then-cylindrical
  (`"practical"`).
* [`seawater_absorption`](/reference/api/underwater/closed-form/#seawater_absorption): the volume absorption coefficient
  $\alpha$ in
  dB/km, from three coexisting formulations selectable through `model`:
  Francois & Garrison (1982, the default and reference), Ainslie & McColm (1998,
  a legible simplification of it) and Thorp (1967, a frequency-only form).
* [`propagation_loss`](/reference/api/underwater/closed-form/#propagation_loss): the total
  $\mathrm{PL} = \text{spreading} + \alpha R$ versus range,
  returned as a [`PropagationLossResult`](/reference/api/underwater/closed-form/#propagationlossresult) with a `.plot()`.

Not *transmission loss*, which ISO 18405:2017, 3.4.1.3 reserves for the
reduction in a specified level between two specified points and whose Note 6 to
entry deprecates as a synonym of this quantity.

Sources (clean-room, implemented from the published equations): Francois &
Garrison, JASA 72 (1982) via Medwin & Clay; Ainslie & McColm, JASA 103 (1998);
Thorp (1967) via Etter (2003). Absorption is validated by the mutual agreement of
Francois-Garrison and Ainslie-McColm (~10 % as the latter's paper states;
marginally exceeded at the extreme corners of the stated domain, e.g. 10.4 % at
T = −6 °C / 1 MHz and 12.3 % at z = 7 km, a property of the published
simplification, both transcriptions verified digit-for-digit).

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## propagation_loss

```python
propagation_loss(
    range_m: NumericArrayLike,
    frequency_hz: float,
    *,
    law: Literal['spherical', 'cylindrical', 'practical'] = 'spherical',
    temperature_c: float = 10.0,
    salinity: float = 35.0,
    depth: float = 0.0,
    ph: float = 8.0,
    model: Literal['francois-garrison', 'ainslie-mccolm', 'thorp'] = 'francois-garrison',
    transition_range: float | None = None,
) -> PropagationLossResult
```

Total propagation loss
$\mathrm{PL} = \text{spreading} + \alpha R$ versus range.

**Parameters**

| Name | Description |
| :--- | :--- |
| `range_m` | Range(s) from the source, in metres (scalar or array). |
| `frequency_hz` | Acoustic frequency, in Hz. |
| `law` | Spreading law (see [`spreading_loss`](/reference/api/underwater/closed-form/#spreading_loss)). One of `"spherical"`, `"cylindrical"` or `"practical"`. |
| `temperature_c` | Temperature `T`, in degrees Celsius. |
| `salinity` | Salinity `S`, in parts per thousand. |
| `depth` | Depth, in metres. |
| `ph` | Acidity (default 8). |
| `model` | Absorption model (see [`seawater_absorption`](/reference/api/underwater/closed-form/#seawater_absorption)). One of `"francois-garrison"`, `"ainslie-mccolm"` or `"thorp"`. |
| `transition_range` | Transition range for the `"practical"` law, in m. |

**Returns:** A [`PropagationLossResult`](/reference/api/underwater/closed-form/#propagationlossresult).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the inputs are invalid. |
| TypeError | if `frequency_hz` is not a single number, or `law` or `model` is not a text, or `range_m` holds a text or a value that is not a real number, or `ph` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| FluidWarning | if the frequency or the water lies outside the conditions of the absorption model (see [`seawater_absorption`](/reference/api/underwater/closed-form/#seawater_absorption)). |

## PropagationLossResult

```python
PropagationLossResult(
    range_m: NDArray[np.float64],
    pl: NDArray[np.float64],
    spreading: NDArray[np.float64],
    absorption: NDArray[np.float64],
    frequency: float,
    absorption_db_per_km: float,
    law: Literal['spherical', 'cylindrical', 'practical'],
    model: Literal['francois-garrison', 'ainslie-mccolm', 'thorp'],
)
```

Propagation loss versus range (closed-form).

**Attributes**

| Name | Description |
| :--- | :--- |
| `range_m` | Ranges from the source, in metres. |
| `pl` | Total propagation loss per range, in dB. |
| `spreading` | Geometrical-spreading contribution per range, in dB. |
| `absorption` | Volume-absorption contribution per range, in dB. |
| `frequency` | The acoustic frequency, in Hz. |
| `absorption_db_per_km` | The absorption coefficient $\alpha$, in dB/km. |
| `law` | The spreading law used. One of `"spherical"`, `"cylindrical"` or `"practical"`. |
| `model` | The absorption model used. One of `"francois-garrison"`, `"ainslie-mccolm"` or `"thorp"`. |

### PropagationLossResult.plot()

```python
PropagationLossResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the propagation loss versus range with its two contributions.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## seawater_absorption

```python
seawater_absorption(
    frequency_hz: float | np.floating[Any] | np.integer[Any],
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: Literal['francois-garrison', 'ainslie-mccolm', 'thorp'] = ...,
) -> float

seawater_absorption(
    frequency_hz: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: Literal['francois-garrison', 'ainslie-mccolm', 'thorp'] = ...,
) -> NDArray[np.float64]

seawater_absorption(
    frequency_hz: NumericArrayLike,
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: Literal['francois-garrison', 'ainslie-mccolm', 'thorp'] = ...,
) -> float | NDArray[np.float64]
```

Volume absorption coefficient $\alpha$, in dB/km.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequency_hz` | Acoustic frequency, in Hz (scalar or array). |
| `temperature_c` | Temperature `T`, in degrees Celsius. |
| `salinity` | Salinity `S`, in parts per thousand. |
| `depth` | Depth, in metres (`>= 0`). |
| `ph` | Acidity (used by Francois-Garrison and Ainslie-McColm; default 8). |
| `model` | `"francois-garrison"` (default), `"ainslie-mccolm"` or `"thorp"` (the Thorp 1967 frequency-only form of Etter, valid below 50 kHz; ignores `temperature_c`/`salinity`/`depth`/`ph`). |

**Returns:** Absorption coefficient per frequency, in dB/km. A `float` for a number, an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `model` is unknown or an input is invalid. |
| TypeError | if `depth`, `salinity` or `temperature_c` is not a single number, or `model` is not a text, or `frequency_hz` holds a text or a value that is not a real number, or `ph` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| FluidWarning | if the water lies outside the conditions the chosen model states for itself, or the frequency above them (50 kHz for `"thorp"`, 1 MHz for the other two), once per call however many do. |

:::note
Each model states where it holds, and outside it the coefficient is an
extrapolation. Francois & Garrison: 200 Hz to 1 MHz, -2 °C to 30 °C,
salinities of 30 to 41, depths to 5000 m (Part II, printed pp. 1888
and 1889). Where every frequency is above 500 kHz the water may lie
instead in the range Part I (printed p. 906) states there, which is
fresher and deeper: 0 °C to 30 °C, salinities of 0 to 40, depths to
10 000 m. It has to lie whole in one of the two. Below 200 Hz a loss
by scattering of up to 0.004 dB/km, which no model here holds, may
exceed the boric acid term; that is too little to be warned about.
Ainslie & McColm: within 10 % of the former from 100 Hz to 1 MHz, -6 °C
to 35 °C, pH 7.7 to 8.3, salinities of 5 to 50, depths to 7 km, each
varied alone (printed p. 1671). Thorp: below 50 kHz (Etter 2003, printed
p. 80). Thorp's formula has no term for the viscosity of the water,
whose absorption grows with the square of the frequency where the rest
of the formula levels off: at 200 kHz it gives 39.8 dB/km and at 500 kHz
43.2 dB/km, where Francois & Garrison give 54.5 and 124.7 dB/km in the
default water.
:::

## spreading_loss

```python
spreading_loss(
    range_m: float | np.floating[Any] | np.integer[Any],
    *,
    law: Literal['spherical', 'cylindrical', 'practical'] = ...,
    transition_range: float | None = ...,
) -> float

spreading_loss(
    range_m: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    *,
    law: Literal['spherical', 'cylindrical', 'practical'] = ...,
    transition_range: float | None = ...,
) -> NDArray[np.float64]

spreading_loss(
    range_m: NumericArrayLike,
    *,
    law: Literal['spherical', 'cylindrical', 'practical'] = ...,
    transition_range: float | None = ...,
) -> float | NDArray[np.float64]
```

Geometrical spreading loss, in dB.

`"spherical"` gives $20 \log_{10}(R)$ (free field), `"cylindrical"`
gives $10 \log_{10}(R)$ (perfect waveguide) and `"practical"` is
spherical up to `transition_range` `R0` then cylindrical:
$20 \log_{10}(R_0) + 10 \log_{10}(R/R_0)$ (mode stripping in a channel).

**Parameters**

| Name | Description |
| :--- | :--- |
| `range_m` | Range `R` from the source, in metres (scalar or array, strictly positive). |
| `law` | `"spherical"` (default), `"cylindrical"` or `"practical"`. |
| `transition_range` | Transition range `R0` in metres; required for `"practical"`. |

**Returns:** Spreading loss per range, in dB. A `float` for a number, an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the inputs are invalid. |
| TypeError | if `transition_range` is not a single number, or `law` is not a text, or `range_m` holds a text or a value that is not a real number. |
