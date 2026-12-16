---
title: "electroacoustics.piston"
description: "Radiation of a rigid circular piston set in an infinite baffle."
sidebar:
  label: "piston"
---

Radiation of a rigid circular piston set in an infinite baffle.

The baffled circular piston is the canonical acoustic radiator: a flat rigid
disc of radius `a` vibrating with a uniform normal velocity in an otherwise
rigid infinite plane. It is the model behind a loudspeaker cone in a large
cabinet, the open end of a duct, and the reference source for the radiation
efficiency of any finite vibrating surface, so its two results, the
**radiation impedance** the air presents to the piston and the **directivity**
of the far field, are the base of the electroacoustics domain (Beranek &
Mellow, *Acoustics: Sound Fields, Transducers and Vibration* 2nd ed., §4.4;
Bies, Hansen & Howard, *Engineering Noise Control* 5th ed.).

**Radiation impedance.** The reaction force of the air on the piston is
$F = Z_\mathrm{r} u$ with the mechanical radiation impedance

$$
Z_\mathrm{r} = \rho c S \left( R_1(2ka) + j X_1(2ka) \right), \qquad S = \pi a^2
$$

where $k = \omega / c$ is the wavenumber, $\rho c$ the
characteristic
impedance of air and `S` the piston area. The dimensionless **piston
resistance** and **reactance** functions are (Beranek & Mellow Eqs. (13.117),
(13.118), PDF page 635, printed p. 635)

$$
R_1(x) = 1 - \frac{2 J_1(x)}{x}, \qquad X_1(x) = \frac{2 H_1(x)}{x}
$$

with `J1` the Bessel function of the first kind and `H1` the Struve
function, both of order one, evaluated at $x = 2ka$.

* **Low frequency** ($ka \ll 1$): $R_1 \to (ka)^2 / 2$ so the
  radiated power
  rises as $f^2$, and $X_1 \to (8 / 3\pi) ka$. The reactance is
  mass-like,
  $X_\mathrm{r} = \rho c S X_1 = \omega M_\mathrm{r}$ with the **radiation (accreted)
  mass** $M_\mathrm{r} = 8 \rho a^3 / 3$
  (Beranek & Mellow Eq. (4.151), PDF page 205, printed p. 200): the piston
  drags an extra
  $8 \rho a^3 / 3$ of
  air, equivalent to a layer $8a / 3\pi$ thick over its face.
* **High frequency** ($ka \gg 1$): $R_1 \to 1$ and
  $X_1 \to 0$, so
  $Z_\mathrm{r} \to \rho c S$: the piston radiates as if into an infinite tube
  and the
  air loads it purely resistively.

**Directivity.** The far-field pressure of the baffled piston varies with the
polar angle `theta` from the axis as (Beranek & Mellow Eq. (13.102), PDF
page 628, printed p. 628)

$$
D(\theta) = \frac{2 J_1(ka \sin\theta)}{ka \sin\theta}, \qquad D(0) = 1
$$

The main lobe narrows as `ka` grows; its first null is at
$ka \sin\theta = 3.8317$ (the first zero of `J1`), which exists only
once
$ka > 3.8317$. The **directivity factor** `Q` (on-axis intensity over
the
intensity of a point source of equal power radiating into the full sphere) and
the **directivity index** $DI = 10 \log_{10} Q$ follow from integrating
$|D|^2$ over the radiating hemisphere (Beranek & Mellow Eq. (4.142), PDF
page 197, printed p. 192),

$$
Q = \frac{2}{\int_0^{\pi/2} |D(\theta)|^2 \sin\theta \, d\theta} = \frac{(ka)^2}{R_1(2ka)}
$$

The integral is the power the piston radiates, so it closes on the radiation
resistance: the right-hand side is Eq. (4.143), on the same page, with
$D(0) = 1$ and the specific radiation resistance
$\rho c R_1(2ka)$ of Eq. (13.117). The
library evaluates that closed form, with no quadrature. Below $ka = 1$
the ratio $R_1(2ka) / (ka)^2$ is summed from its power series, which the
series of $J_1$ (Eq. (A2.71), PDF page 842, printed p. 844) gives term
by term,

$$
\frac{R_1(2ka)}{(ka)^2} = \sum_{m=0}^{\infty} \frac{(-1)^m (ka)^{2m}}{(m+1)!\,(m+2)!} = \frac{1}{2} - \frac{(ka)^2}{12} + \frac{(ka)^4}{144} - \dots
$$

because $1 - 2 J_1(x)/x$ subtracts two nearly equal numbers there and
loses digits as $x^2$ shrinks. `Q` tends to 2 ($DI = 3.01$ dB,
the half-space baffle gain) at low `ka` and to $(ka)^2$
($DI \sim 20 \log_{10} ka$) at high `ka`.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## piston_directivity

```python
piston_directivity(
    ka: float | np.floating[Any] | np.integer[Any],
    theta: float | np.floating[Any] | np.integer[Any],
) -> float

piston_directivity(
    ka: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    theta: NumericArrayLike,
) -> NDArray[np.float64]

piston_directivity(
    ka: float | np.floating[Any] | np.integer[Any],
    theta: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

piston_directivity(
    ka: NumericArrayLike,
    theta: NumericArrayLike,
) -> float | NDArray[np.float64]
```

Far-field directivity $D = 2 J_1(ka \sin\theta) / (ka \sin\theta)$.

The pressure amplitude of a baffled circular piston relative to its
on-axis value (Beranek & Mellow Eq. (13.102), PDF page 628, printed
p. 628), normalized so
$D(0) = 1$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ka` | Wavenumber-radius product `ka` (scalar or array). |
| `theta` | Polar angle from the axis, rad (scalar or array). Broadcast against `ka`. |

**Returns:** `D`; a `float` when `ka` and `theta` are both numbers; an array of their broadcast shape when one is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `ka` or `theta` holds a text or a value that is not a real number. |

## piston_directivity_pattern

```python
piston_directivity_pattern(
    ka: NumericArrayLike,
    *,
    angles_rad: NumericArrayLike | None = None,
) -> PistonDirectivity
```

Far-field directivity pattern of one or more baffled circular pistons.

Samples the directivity
$D(\theta) = 2 J_1(ka \sin\theta) / (ka \sin\theta)$
(Beranek & Mellow Eq. (13.102), PDF page 628, printed p. 628) at every
`ka` over a polar-angle grid and
bundles it into a [`PistonDirectivity`](/reference/api/electroacoustics/piston/#pistondirectivity) that exposes `.plot()`. The
main lobe narrows as `ka` grows; its first null appears once `ka` passes
the first zero of `J1` ($ka \sin\theta = 3.8317$).

**Parameters**

| Name | Description |
| :--- | :--- |
| `ka` | Wavenumber-radius product(s) `ka` (scalar or 1-D array), each non-negative. |
| `angles_rad` | Polar angles `theta` from the axis, rad (1-D). `None` (default) uses 361 points spanning the front hemisphere `-90 deg` to `+90 deg`, 0.5 deg apart. |

**Returns:** A [`PistonDirectivity`](/reference/api/electroacoustics/piston/#pistondirectivity).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `angles_rad` or `ka` holds a text or a value that is not a real number. |

## piston_reactance

```python
piston_reactance(x: float | np.floating[Any] | np.integer[Any]) -> float

piston_reactance(
    x: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

piston_reactance(x: NumericArrayLike) -> float | NDArray[np.float64]
```

Piston reactance function $X_1(x) = 2 H_1(x) / x$ (`H1` Struve
order 1).

The imaginary part of the normalized radiation impedance of a baffled
circular piston (Beranek & Mellow Eq. (13.118), PDF page 635, printed
p. 635). It rises as
$(8 / 3\pi) ka$ (mass-like) at low $x = 2ka$ and decays to 0
at high `x`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Argument $x = 2ka$ (scalar or array), dimensionless. |

**Returns:** `X1(x)`; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `x` holds a text or a value that is not a real number. |

## piston_resistance

```python
piston_resistance(x: float | np.floating[Any] | np.integer[Any]) -> float

piston_resistance(
    x: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

piston_resistance(x: NumericArrayLike) -> float | NDArray[np.float64]
```

Piston resistance function $R_1(x) = 1 - 2 J_1(x) / x$.

The real part of the normalized radiation impedance of a baffled circular
piston, as a function of $x = 2ka$ (Beranek & Mellow Eq. (13.117),
PDF page 635, printed p. 635).
It rises as $x^2 / 8 = (ka)^2 / 2$ at low `x` and tends to 1 at
high `x`. Up to $x = 2$ it is summed from its power series
(Beranek & Mellow Eq. (A2.71), PDF page 842, printed p. 844), because the
difference
$1 - 2 J_1(x) / x$ loses its digits as `x` shrinks.

**Parameters**

| Name | Description |
| :--- | :--- |
| `x` | Argument $x = 2ka$ (scalar or array), dimensionless. |

**Returns:** `R1(x)`; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `x` holds a text or a value that is not a real number. |

## PistonDirectivity

```python
PistonDirectivity(
    angles_rad: NDArray[np.float64],
    ka: NDArray[np.float64],
    directivity: NDArray[np.float64],
    directivity_db: NDArray[np.float64],
)
```

Far-field directivity pattern of a baffled circular piston.

Bundles the far-field directivity
$D(\theta) = 2 J_1(ka \sin\theta) / (ka \sin\theta)$ (Beranek &
Mellow Eq. (13.102), PDF page 628, printed p. 628) of one or more baffled
circular pistons over a shared
polar-angle grid, so the classic beam pattern can be drawn with
`plot`. The maths is [`piston_directivity`](/reference/api/electroacoustics/piston/#piston_directivity); this is a thin,
plottable bundle around it.

**Attributes**

| Name | Description |
| :--- | :--- |
| `angles_rad` | Polar angles `theta` from the axis, rad. |
| `ka` | Wavenumber-radius products `ka`, one per pattern (a 1-D array). |
| `directivity` | Linear directivity $D(\theta)$, normalized so $D(0) = 1$, as a `(len(ka), len(angles))` array; row `i` is the pattern for `ka[i]`. |
| `directivity_db` | Directivity in dB, $20 \log_{10} \lvert D\rvert$, same shape as `directivity` (the side-lobe nulls floor at a large negative value rather than `-inf`). |

### PistonDirectivity.plot()

```python
PistonDirectivity.plot(
    ax: PolarAxes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> PolarAxes
```

Plot the far-field directivity (beam) pattern on a polar axes.

Draws the directivity in dB against the polar angle: one curve per
`ka` value as a single family (still one concept, the directivity
pattern). A polar axes is created when `ax` is `None`. Requires
matplotlib (the `[plot]` extra).

**Parameters**

| Name | Description |
| :--- | :--- |
| `ax` | Existing (polar) axes, or `None` to create a figure. |
| `language` | Label language, `"en"` (default) or `"es"`. |
| `kwargs` | Forwarded to the `Axes.plot` call when the result holds a single `ka`; ignored for a multi-`ka` family so one user color or label cannot collapse the per-curve styling. |

**Returns:** The polar axes.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If *ax* is not a polar axes. |

## plot_piston_geometry

```python
plot_piston_geometry(
    radius: float,
    *,
    ax: Axes | None = ...,
    angles_rad: NumericArrayLike,
    directivity: NumericArrayLike,
    lobe_label: str | None = ...,
    language: Literal['en', 'es'] = ...,
    **kwargs: Any,
) -> Axes

plot_piston_geometry(
    radius: float,
    *,
    ax: Axes | None = ...,
    lobe_label: str | None = ...,
    language: Literal['en', 'es'] = ...,
    **kwargs: Any,
) -> Axes
```

Draw a baffled piston to scale, optionally with a directivity lobe.

The rigid baffle is the vertical wall, the piston the plate of radius
`a` set into it; when `angles_rad`/`directivity` are given the
normalised far-field lobe is overlaid on the radiation side.

**Parameters**

| Name | Description |
| :--- | :--- |
| `radius` | Piston radius `a`, in metres. |
| `ax` | Existing axes, or `None` to create a figure. |
| `angles_rad` | Far-field angles, in radians (0 on axis), matching `directivity`. |
| `directivity` | Linear directivity values in `[0, 1]`. |
| `lobe_label` | Optional legend label for the lobe (e.g. the `ka`). |
| `language` | Label language, `"en"` (default) or `"es"`. |
| `kwargs` | Forwarded to the piston rectangle. |

**Returns:** The axes.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for a non-positive radius, only one of the lobe pair, a lobe whose two arrays disagree, or a non-finite value in either of them. |
| TypeError | if `radius` is not a single number, or `angles_rad` or `directivity` holds a text or a value that is not a real number. |

## radiating_piston

```python
radiating_piston(
    radius: float,
    frequencies: NumericArrayLike,
    *,
    speed_of_sound: float = 343.0,
    density: float = 1.206,
    angles_rad: NumericArrayLike | None = None,
) -> RadiatingPistonResult
```

Radiation impedance and directivity of a rigid baffled circular
piston.

Evaluates the piston resistance $R_1(2ka)$ and reactance
$X_1(2ka)$, the mechanical radiation impedance
$\rho c S (R_1 + j X_1)$, the low-frequency radiation mass
$8 \rho a^3 / 3$ and the directivity index over the given
frequencies (Beranek & Mellow §4.4). Pass `angles_rad` to also sample
the far-field directivity pattern $D(\theta)$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `radius` | Piston radius `a`, m. |
| `frequencies` | Frequencies `f`, Hz (scalar or 1-D array), all > 0. |
| `speed_of_sound` | Speed of sound `c`, m/s (default 343). |
| `density` | Air density $\rho$, kg/m3 (default 1.206). |
| `angles_rad` | Optional polar angles `theta` from the axis, rad, at which to sample the directivity pattern. |

**Returns:** A [`RadiatingPistonResult`](/reference/api/electroacoustics/piston/#radiatingpistonresult).

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `density`, `radius` or `speed_of_sound` is not a single number, or `angles_rad` or `frequencies` holds a text or a value that is not a real number. |

## RadiatingPistonResult

```python
RadiatingPistonResult(
    frequencies: NDArray[np.float64],
    ka: NDArray[np.float64],
    resistance: NDArray[np.float64],
    reactance: NDArray[np.float64],
    radiation_resistance: NDArray[np.float64],
    radiation_reactance: NDArray[np.float64],
    radiation_mass: float,
    directivity_index: NDArray[np.float64],
    angles_rad: NDArray[np.float64] | None,
    directivity: NDArray[np.float64] | None,
    radius: float,
    speed_of_sound: float,
    density: float,
)
```

Radiation impedance and directivity of a baffled circular piston.

**Attributes**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz. |
| `ka` | Wavenumber-radius product `ka` at each frequency. |
| `resistance` | Normalized piston resistance $R_1(2ka)$ (real part of $Z_\mathrm{r} / (\rho c S)$). |
| `reactance` | Normalized piston reactance $X_1(2ka)$ (imaginary part of $Z_\mathrm{r} / (\rho c S)$). |
| `radiation_resistance` | Mechanical radiation resistance $\rho c S R_1$, N s/m. |
| `radiation_reactance` | Mechanical radiation reactance $\rho c S X_1$, N s/m. |
| `radiation_mass` | Low-frequency accreted air mass $M_\mathrm{r} = 8 \rho a^3/3$, kg (a single value; the mass limit of `radiation_reactance / omega`). |
| `directivity_index` | Directivity index $DI = 10 \log_{10} Q$, dB, with $Q = (ka)^2 / R_1(2ka)$. |
| `angles_rad` | Polar angles of `directivity`, rad, or `None` if not requested. |
| `directivity` | Far-field directivity $D(\theta)$ as a `(n_freq, n_angle)` array, or `None` if `angles_rad` was not given. |
| `radius` | Piston radius `a`, m. |
| `speed_of_sound` | Speed of sound `c`, m/s. |
| `density` | Air density $\rho$, kg/m3. |

### RadiatingPistonResult.plot()

```python
RadiatingPistonResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the normalized piston resistance and reactance against `ka`.

Reproduces the classic Beranek & Mellow figure: `R1` rising to 1 and
`X1` peaking then decaying, over the `ka` range of the result.
Requires matplotlib (the `[plot]` extra).

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | Label language, `"en"` (default) or `"es"`. |

### RadiatingPistonResult.plot_geometry()

```python
RadiatingPistonResult.plot_geometry(
    ax: Axes | None = None,
    *,
    frequency_index: int | np.integer[Any] = -1,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Draw the baffled piston to scale, with its directivity lobe.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ax` | Existing axes, or `None` to create a figure. |
| `frequency_index` | Index of the frequency whose far-field lobe is overlaid (default: the highest); ignored when the result carries no directivity. |
| `language` | Label language, `"en"` (default) or `"es"`. |
| `kwargs` | Forwarded to the piston rectangle. |

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `frequency_index` is not a single number. |
| ValueError | if `frequency_index` does not index one of the computed frequencies, when the result carries a directivity. |
