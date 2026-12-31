---
title: "room.image_source"
description: "Synthetic room impulse response by the image-source method (rectangular room)."
sidebar:
  label: "image_source"
---

Synthetic room impulse response by the image-source method (rectangular room).

A rigid-walled (or absorbing) rectangular room, a *shoebox*, reflects a
point source in its six walls. Each reflection is equivalent to the free-field
sound of a mirror image of the source, so the room impulse response (RIR) is
the sum of the direct sound and one delayed, attenuated pulse per image
(Kuttruff, *Room Acoustics* 6th ed., 4.1-4.2, Equations (4.4)-(4.5); Vorlander,
*Auralization* 2nd ed., 11.4, the Allen-Berkley/Borish construction). This is
the deterministic complement of the statistical reverberation-time formulae of
[`phonometry.room.reverberation_prediction`](/reference/api/rooms/reverberation-prediction/): where those give a single
decay rate, the image-source model gives the whole early reflection pattern and
the decay it implies.

**Image lattice.** For a room
$[0, L_x] \times [0, L_y] \times [0, L_z]$ with the source at
`(xs, ys, zs)`, mirroring a coordinate in a wall (Vorlander Equation (11.36),
$S_n = S - 2 d n$) turns the source into a regular lattice of images.
Along one axis the images sit at $2 n L \pm x$ for every integer `n`
and the two
mirror parities; the parity index `p` and the lattice index `n` give the
number of reflections off the two walls of that axis as $|n - p|$
(wall at 0)
and $|n|$ (wall at `L`), so the total reflection order of an image is
$|2 n_x - p_x| + |2 n_y - p_y| + |2 n_z - p_z|$ (Allen & Berkley,
*J. Acoust.
Soc. Am.* 65 (1979) 943). The audible images up to order `i0` number
$(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)$ in a shoebox (Kuttruff Equation
(9.23)); the
temporal density of reflections grows as
$dN/dt = 4 \pi c^3 t^2 / V$
(Kuttruff Equation (4.6)).

**Per-image contribution.** Image `i` at distance `r_i` from the receiver
arrives at $t_i = r_i / c$ (Vorlander Equation (11.38)) with amplitude

$$
A_i = \left[ \prod_{\text{walls}} R_{\text{wall}}^{n_{\text{wall}}} \right] \frac{\mathrm{e}^{-m r_i / 2}}{4 \pi r_i}
$$

with $n_{\text{wall}}$ the reflections that image made off each wall:
the $1 / (4 \pi r_i)$ spherical spreading, the product of the wall
*pressure* reflection factors $R = \sqrt{1 - \alpha}$ (Vorlander
Equation
(11.39); $|R|^2 = 1 - \alpha$ in energy, Kuttruff 4.1) each raised to
the
number of reflections that image made off that wall, and the air pressure
attenuation $\mathrm{e}^{-m r_i / 2}$ over the path (Kuttruff 4.1; `m` the
*intensity* attenuation constant, so intensity falls as $\mathrm{e}^{-m r}$).
The RIR
is the sum of unit impulses at $t_i$ weighted by $A_i$ (Kuttruff
Equation
(4.5), $g(t) = \sum_i A_i \delta(t - t_i)$), assembled broadband from a
single
absorption set or one curve per octave band from per-band coefficients.

The Schroeder backward integral of the synthetic RIR (see
[`phonometry.room.decay_curve`](/reference/api/rooms/acoustics/#decay_curve)) reproduces the Eyring reverberation time
$T = -24 V \ln 10 / (c S \ln(1 - \bar{\alpha}))$ (Kuttruff Equation
(5.23)) of the
same room to within a few percent, closing the loop between this deterministic
model and the statistical prediction. The construction is exact only for walls
whose reflection factor is real and angle-independent (Kuttruff 4.1: exact for
a specific wall impedance of +-1, a good approximation when the source stands a
few wavelengths from every wall); it captures specular reflections only, with
no diffraction or diffuse scattering.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## audible_image_count

```python
audible_image_count(max_order: int | np.integer[Any]) -> int
```

Number of audible shoebox images up to reflection order `max_order`.

Kuttruff *Room Acoustics* 6th ed., Equation (9.23):
$(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)$. Every image of a rectangular
room is
audible (no visibility test needed), so this is exactly the number of
impulses [`image_source_rir`](/reference/api/rooms/image-source/#image_source_rir) sums at that order.

**Parameters**

| Name | Description |
| :--- | :--- |
| `max_order` | Reflection-order cut-off `i0` (non-negative integer). |

**Returns:** The audible image count.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `max_order` is a flag, a text or an array where a count goes. |

## image_source_rir

```python
image_source_rir(
    dimensions: tuple[float, float, float],
    source: NumericArrayLike,
    receiver: NumericArrayLike,
    absorption: NumericArrayLike,
    *,
    fs: int | np.integer[Any],
    max_order: int | np.integer[Any] = 20,
    speed_of_sound: float = 343.0,
    air_attenuation_per_m: NumericArrayLike = 0.0,
    duration_s: float | None = None,
    frequencies: NumericArrayLike | None = None,
) -> ImageSourceResult
```

Synthetic room impulse response of a shoebox by the image-source method.

Builds every image of the source up to reflection order `max_order`
(Vorlander Equation (11.36); Allen & Berkley 1979), then assembles the RIR
as the sum of the direct sound and one attenuated, delayed unit impulse per
image (Kuttruff Equations (4.4)-(4.5)). Each image at distance `r`
arrives at $r / c$ (Vorlander Equation (11.38)) with amplitude
$\left[ \prod R_{\text{wall}}^{n_{\text{wall}}} \right] \mathrm{e}^{-m r / 2} / (4 \pi r)$: the $1 / (4 \pi r)$
spherical spreading, the product of the wall pressure reflection factors
$R = \sqrt{1 - \alpha}$ (Vorlander Equation (11.39)) over the
reflections
the image made, and the air pressure attenuation $\mathrm{e}^{-m r / 2}$.

With scalar or per-wall `absorption` (and no `frequencies`) the result
is a broadband RIR; a per-band `absorption` (or a given `frequencies`)
produces one RIR per band. The Schroeder decay of the synthetic RIR
reproduces the Eyring reverberation time of the room (Kuttruff Equation
(5.23)); feed `ir` straight to [`phonometry.room.decay_curve`](/reference/api/rooms/acoustics/#decay_curve) or
[`phonometry.room.room_parameters`](/reference/api/rooms/acoustics/#room_parameters). A per-band result holds one
response per band, each a train of impulses weighted with that band's
absorption and not a band-limited signal: analyse each with
`limits=None`, since a band filter would only pass the share of its
impulses that falls in the band.

Every impulse is positive, so the RIR holds most of its energy under the
lowest octaves, where a loudspeaker plays nothing, and a broadband RIR
analysed in low bands reads the EDT, C50, C80 and D50 of that part, or none.
With `max_order` at its default of 20 or more, and at least twice the
longest side of the room over the shortest, take that part out before the
analysis with a high-pass filter at 20 Hz. With fewer orders read C50 and C80
from the RIR as it is, from the 500 Hz octave up: the filter fills the
silences between the arrivals, which are then no longer told from a decay
into noise, and C50 and C80 can come out more than 10 dB off in octaves as
high as 8 kHz. The EDT needs orders that cover its decay, filtered or not:
raise `max_order` until it stops moving.

**Parameters**

| Name | Description |
| :--- | :--- |
| `dimensions` | Room lengths `(Lx, Ly, Lz)`, m. |
| `source` | Source position `(x, y, z)`, m, strictly inside the room. |
| `receiver` | Receiver position `(x, y, z)`, m, strictly inside. |
| `absorption` | Wall absorption coefficient(s) in `[0, 1]`: a scalar (uniform), a length-6 per-wall vector (in the order `x0`, `xL`, `y0`, `yL`, `z0`, `zL`), a per-band vector, or a `(6, n_bands)` per-wall per-band array. A length-6 vector is read as the six per-wall values *unless* `frequencies` declares six bands, in which case it is a per-band curve (uniform across walls); use the `(6, n_bands)` form for six per-wall values that also vary with frequency. |
| `fs` | Sample rate, Hz. |
| `max_order` | Reflection-order cut-off (total wall reflections). The shoebox has $(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)$ audible images up to order `i0` (Kuttruff Equation (9.23)). Default 20. |
| `speed_of_sound` | Speed of sound `c`, m/s (default 343 m/s, dry air at 20 °C). |
| `air_attenuation_per_m` | Air *intensity* attenuation coefficient `m`, in reciprocal metres (the power attenuation coefficient of ISO 354 8.1.2.1, $m = \alpha / (10 \lg \mathrm{e})$), scalar or per-band; the pressure amplitude of each path is scaled by $\mathrm{e}^{-m r / 2}$ (Kuttruff 4.1). Default 0 (air absorption neglected). Obtain a physical `m` from [`air_power_attenuation_per_m`](/reference/api/environment/air-absorption/#air_power_attenuation_per_m). |
| `duration_s` | RIR length, s; default the latest image arrival rounded up to the next sample. |
| `frequencies` | Optional band centre frequencies, Hz, labelling a per-band result. When given, its length must match the band count of `absorption` (or broadcast against it). |

**Returns:** An [`ImageSourceResult`](/reference/api/rooms/image-source/#imagesourceresult).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | for a `dimensions` that is not three positive lengths, a non-positive sample rate, a non-integer or negative `max_order`, a source/receiver outside the room, an absorption outside `[0, 1]` or of an unsupported shape, a negative `air_attenuation_per_m`, or a `frequencies` length that does not match the band count. |
| TypeError | if `duration_s` or `speed_of_sound` is not a single number, or `fs` or `max_order` is a flag, a text or an array where a count goes, or `absorption`, `air_attenuation_per_m`, `dimensions`, `frequencies`, `receiver` or `source` holds a text or a value that is not a real number. |

## ImageSourceResult

```python
ImageSourceResult(
    ir: NDArray[np.float64],
    fs: int,
    frequencies: NDArray[np.float64] | None,
    times: NDArray[np.float64],
    distances: NDArray[np.float64],
    orders: NDArray[np.intp],
    amplitudes: NDArray[np.float64],
    image_positions: NDArray[np.float64],
    dimensions: tuple[float, float, float],
    source: tuple[float, float, float],
    receiver: tuple[float, float, float],
    max_order: int,
    speed_of_sound: float,
)
```

Synthetic room impulse response by the image-source method.

`ir` is the sampled RIR: a 1D array for a broadband model, or a
`(n_bands, n_samples)` array with one decay per octave band for per-band
absorption. Each image contributes a unit impulse at the nearest sample to
its exact arrival time; the exact, sub-sample reflection table is kept
separately in `times` / `distances` / `orders` / `amplitudes` /
`image_positions` so the geometry stays exact regardless of `fs`.

**Attributes**

| Name | Description |
| :--- | :--- |
| `ir` | Sampled impulse response (Kuttruff Equation (4.5)); shape `(n_samples,)` (broadband) or `(n_bands, n_samples)` (per band). |
| `fs` | Sample rate, Hz. |
| `frequencies` | Band centre frequencies, Hz, or `None` for a broadband model. |
| `times` | Exact arrival time $t_i = r_i / c$ of every image, s (sorted ascending). |
| `distances` | Image-to-receiver distance `r_i`, m (aligned with `times`). |
| `orders` | Total reflection order of every image (aligned with `times`). |
| `amplitudes` | Exact per-image amplitude `A_i`; shape `(n_images,)` (broadband) or `(n_bands, n_images)` (per band). |
| `image_positions` | Image-source coordinates `(x, y, z)`, m, shape `(n_images, 3)` (aligned with `times`). |
| `dimensions` | Room lengths `(Lx, Ly, Lz)`, m. |
| `source` | Source position `(x, y, z)`, m. |
| `receiver` | Receiver position `(x, y, z)`, m. |
| `max_order` | Reflection-order cut-off used. |
| `speed_of_sound` | Speed of sound `c`, m/s. |

### ImageSourceResult.direct_time

*property*

Arrival time of the direct sound (order 0), s.

### ImageSourceResult.plot()

```python
ImageSourceResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the reflectogram: reflection level in dB against arrival time.

Stems the per-image amplitudes (in dB re the direct sound), coloured by
reflection order, with the $1 / r$ free-field envelope overlaid.
Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

### ImageSourceResult.plot_geometry()

```python
ImageSourceResult.plot_geometry(
    ax: Axes | None = None,
    *,
    max_order: int | np.integer[Any] | None = None,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Draw the image-source lattice in plan view (x-y), to scale.

Requires matplotlib (the `[plot]` extra); returns the
`Axes`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `ax` | Existing axes, or `None` to create a figure. |
| `max_order` | Highest reflection order drawn; `None` draws up to order 3 (or the result's own maximum if lower), and `0` draws the direct sound only. |
| `language` | Label language, `"en"` (default) or `"es"`. |
| `kwargs` | Forwarded to the room-outline rectangle. |

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `max_order` is a flag, a text or an array where a count goes. |
| ValueError | for a negative `max_order`. |

## reflection_density

```python
reflection_density(
    time: float | np.floating[Any] | np.integer[Any],
    volume: float,
    *,
    speed_of_sound: float = 343.0,
) -> float

reflection_density(
    time: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    volume: float,
    *,
    speed_of_sound: float = 343.0,
) -> NDArray[np.float64]

reflection_density(
    time: NumericArrayLike,
    volume: float,
    *,
    speed_of_sound: float = 343.0,
) -> float | NDArray[np.float64]
```

Temporal density of reflections $dN/dt = 4 \pi c^3 t^2 / V$.

Kuttruff *Room Acoustics* 6th ed., Equation (4.6): the number of image
sources per unit time whose spheres of radius $c t$ sweep the
receiver.
Independent of room shape. Useful to judge the reflection-order cut-off of
[`image_source_rir`](/reference/api/rooms/image-source/#image_source_rir) (the model is complete only while its images keep
up with this density).

**Parameters**

| Name | Description |
| :--- | :--- |
| `time` | Time after the direct sound, s (scalar or array). |
| `volume` | Room volume `V`, m3. |
| `speed_of_sound` | Speed of sound `c`, m/s. |

**Returns:** `dN/dt` in reflections per second; a `float` for a number; an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `speed_of_sound` or `volume` is not a single number, or `time` holds a text or a value that is not a real number. |
