---
title: "aircraft.airport_noise"
description: "Noise-Power-Distance (NPD) event-level interpolation (ECAC Doc 29)."
sidebar:
  label: "airport_noise"
---

Noise-Power-Distance (NPD) event-level interpolation (ECAC Doc 29).

The ECAC Doc 29 airport-noise method describes an aircraft's noise emission with
**Noise-Power-Distance (NPD)** tables: the event noise level (`LAmax` or the
sound exposure level `SEL`) of an aircraft in steady straight flight on an
infinite path, tabulated over a grid of engine power settings and slant
distances at reference conditions. Placing an aircraft's noise at a receiver
starts by reading a level from this table for an arbitrary power and distance.

* [`npd_level`](/reference/api/aeroacoustics/airport-noise/#npd_level): the interpolated event level `L(P, d)`, linear in power
  and log-linear in distance (Eqs. 4-3/4-4), with extrapolation beyond the
  tabulated envelope and an [`AirportNoiseWarning`](/reference/api/aeroacoustics/airport-noise/#airportnoisewarning) where the power takes
  it more than 5 dB away.
* [`npd_curve`](/reference/api/aeroacoustics/airport-noise/#npd_curve): the level over a distance sweep at one power, returned as
  an [`NPDLevelResult`](/reference/api/aeroacoustics/airport-noise/#npdlevelresult) with a `.plot()`.

The single-event stage segments a flight path and adjusts the NPD baseline per
segment (§4.3-4.5): [`impedance_adjustment`](/reference/api/aeroacoustics/airport-noise/#impedance_adjustment) (Eq. 4-6/4-7),
[`lateral_attenuation`](/reference/api/aeroacoustics/airport-noise/#lateral_attenuation) (β, ℓ), [`engine_installation_correction`](/reference/api/aeroacoustics/airport-noise/#engine_installation_correction)
(φ, mounting), [`duration_correction`](/reference/api/aeroacoustics/airport-noise/#duration_correction), the finite-segment
[`noise_fraction`](/reference/api/aeroacoustics/airport-noise/#noise_fraction) and, behind takeoff ground-roll segments, the
[`start_of_roll_directivity`](/reference/api/aeroacoustics/airport-noise/#start_of_roll_directivity) `ΔSOR` (§4.5.7). [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level)
assembles and sums them into the `SEL`/`LAmax` of a movement (mark takeoff
ground-roll segments with the `ground_roll` mask of its
[`FlightSegmentState`](/reference/api/aeroacoustics/airport-noise/#flightsegmentstate)), and [`noise_contour`](/reference/api/aeroacoustics/airport-noise/#noise_contour)
evaluates it over a ground grid.

Source (clean-room, implemented from the standard text): ECAC Doc 29, 4th ed.,
Vol 2 (2016), §4.2-4.5, and the 5th ed. (2026) for what the 4th does not treat: a
negative power (Eq. 3-2e to 3-2g and the reset of §4.2) and the caution of §4.2
against far power extrapolation. Validated per-term and end-to-end against the
ECAC Doc 29 5th ed. Vol 3 Part 1 reference workbook.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## AerodromeAtmosphere

```python
AerodromeAtmosphere(
    *,
    temperature_c: float = 15.0,
    static_pressure_kpa: float = 101.325,
)
```

The aerodrome air the NPD levels are corrected to (Eq. 4-6/4-7).

The two quantities [`impedance_adjustment`](/reference/api/aeroacoustics/airport-noise/#impedance_adjustment) needs, at the standard
atmosphere by default, so an event at reference conditions needs no
atmosphere at all.

The Doc 32 rotorcraft chain keeps its own
[`RotorcraftAtmosphere`](/reference/api/aeroacoustics/rotorcraft-noise/#rotorcraftatmosphere)
instead of sharing this one: it propagates band by band, so it also needs
the humidity and the absorption method, and its reference conditions are
the ICAO 25 °C/70 % of the hemisphere database, not the 15 °C of Eq. 4-7.

**Attributes**

| Name | Description |
| :--- | :--- |
| `temperature_c` | Aerodrome air temperature `T`, in °C (default 15). |
| `static_pressure_kpa` | Aerodrome air pressure `p`, in kPa (default 101.325). |

## AirportNoiseWarning

A level that rests on powers far outside its noise-power-distance table.

ECAC Doc 29 (5th ed., Vol. 2, section 4.2, folio 28) extrapolates the NPD
table to any power outside it, and tells users to be "cautious of excessive
power extrapolation leading to more than 5 dB difference from the NPD
envelope that may result in unrealistic noise levels". Emitted by
[`npd_level`](/reference/api/aeroacoustics/airport-noise/#npd_level), [`npd_curve`](/reference/api/aeroacoustics/airport-noise/#npd_curve), [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level) and
[`noise_contour`](/reference/api/aeroacoustics/airport-noise/#noise_contour), and by the methods of the ANP database that call
them, when the level they return is more than 5 dB from the one read with
every power held at the nearest end of the table. The level is returned as
Doc 29 computes it.

## duration_correction

```python
duration_correction(
    reference_speed_m_s: float,
    segment_speed_m_s: float,
) -> float
```

Duration correction (Eq. 4-14, exposure only).

$\Delta V = 10 \cdot \log_{10}(V_{\mathrm{ref}}/V_{\mathrm{seg}})$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `reference_speed_m_s` | NPD reference speed `Vref`, in m/s, the unit [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level) passes; only the ratio enters, so two speeds in any one unit give the same correction. |
| `segment_speed_m_s` | Segment speed `Vseg`, in the unit of `reference_speed_m_s`. |

**Returns:** The duration correction `ΔV`, in dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a speed is not strictly positive. |
| TypeError | if `reference_speed_m_s` or `segment_speed_m_s` is not a single number. |

## engine_installation_correction

```python
engine_installation_correction(
    depression_deg: float,
    mounting: Literal['wing', 'fuselage', 'propeller'] = 'wing',
) -> float
```

Engine-installation lateral-directivity correction `ΔI(φ)` (Eq. 4-15/4-16).

**Parameters**

| Name | Description |
| :--- | :--- |
| `depression_deg` | Depression angle `φ` (from the wing plane), in degrees. |
| `mounting` | `"wing"`, `"fuselage"` or `"propeller"`. |

**Returns:** The correction `ΔI`, in dB (added to the level).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `mounting` is unknown or the angle is non-finite. |
| TypeError | if `depression_deg` is not a single number, or `mounting` is not a text. |

## event_level

```python
event_level(
    path: NumericArrayLike,
    observer: NumericArrayLike,
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    exposure_levels: NumericArrayLike,
    max_levels: NumericArrayLike,
    *,
    reference_speed_m_s: float = 82.31104,
    mounting: Literal['wing', 'fuselage', 'propeller'] = 'wing',
    metric: Literal['exposure', 'maximum'] = 'exposure',
    atmosphere: AerodromeAtmosphere = ...,
    segments: FlightSegmentState = ...,
    min_power: float | None = None,
) -> FlyoverResult
```

Single-event noise level of a flight path at a receiver (ECAC Doc 29).

Assembles the segment event levels (Eq. 4-8/4-9), the NPD baseline plus the
duration, engine-installation, lateral-attenuation and finite-segment
(noise-fraction) corrections, and the start-of-roll directivity behind takeoff
ground-roll segments, and combines them into the exposure level `SEL`
(energy sum, Eq. 4-11) or the maximum level (Eq. 4-10).

**Parameters**

| Name | Description |
| :--- | :--- |
| `path` | Flight-path points, shape `(N, 5)`: columns `x, y, z` (m), engine power setting, in the unit of `powers`, and speed (m/s). `N-1` segments are formed. |
| `observer` | Receiver position `(x, y, z)`, in metres. |
| `powers` | NPD tabulated power settings. |
| `distances_m` | NPD tabulated slant distances, in metres. |
| `exposure_levels` | NPD exposure (SEL) levels, shape `(P, D)`. |
| `max_levels` | NPD maximum levels, shape `(P, D)`. |
| `reference_speed_m_s` | NPD reference speed, in m/s (default 160 kt). |
| `mounting` | Engine mounting (`"wing"`/`"fuselage"`/`"propeller"`). |
| `metric` | `"exposure"` (SEL) or `"maximum"` (LAmax). |
| `atmosphere` | Aerodrome air temperature and pressure, an [`AerodromeAtmosphere`](/reference/api/aeroacoustics/airport-noise/#aerodromeatmosphere) (default: the standard atmosphere); they set the impedance adjustment. |
| `segments` | What each segment is doing, a [`FlightSegmentState`](/reference/api/aeroacoustics/airport-noise/#flightsegmentstate) (default: airborne and unbanked): the takeoff ground-roll and landing-rollout masks and the per-segment bank angle. |
| `min_power` | One pound of thrust per engine in the unit of `powers`. The performance model of Appendix B can give a negative thrust, at idle or where a step slows the aircraft faster than it would slow with no thrust, and Doc 29 Vol. 2 (5th ed.) §4.2 resets a power below that pound to it before the table is read: `1.0` for a table in pounds, `100.0 / max_static_thrust_lb` for one in percent of the maximum static thrust. The power is first interpolated along the segment with its sign (Eq. 3-2d to 3-2g). `None` (default) resets nothing and refuses a negative power, since the unit of `powers` is not known here. |

**Returns:** A [`FlyoverResult`](/reference/api/aeroacoustics/airport-noise/#flyoverresult). If every segment is degenerate (zero length) the level is `-inf`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the inputs are invalid, a negative power without a `min_power` included. |
| TypeError | if `metric` or `mounting` is not a text, or `distances_m`, `exposure_levels`, `max_levels`, `observer`, `path` or `powers` holds a text or a value that is not a real number. `reference_speed_m_s` and `min_power` are refused the same way when they are not one real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AirportNoiseWarning | if powers outside `powers` put the level more than 5 dB from the one with every power held at the nearest end of the table (section 4.2), a power below `min_power` read at it in both. A segment read far outside the table that adds little to the event is not told of. |

## FlightSegmentState

```python
FlightSegmentState(
    *,
    ground_roll: NumericArrayLike | None = None,
    landing_roll: NumericArrayLike | None = None,
    bank: NumericArrayLike | None = None,
)
```

What each segment of a flight path is doing (§4.5.2/4.5.5-4.5.7).

One entry per segment, so every field an `N`-point path fills has length
`N-1`. Everything left unset describes an airborne, unbanked movement.

**Attributes**

| Name | Description |
| :--- | :--- |
| `ground_roll` | Optional boolean mask marking takeoff ground-roll segments; these receive the start-of-roll directivity `ΔSOR` and reduced noise fraction behind the aircraft (§4.5.6-4.5.7). |
| `landing_roll` | Optional boolean mask marking landing rollout segments; ahead of them the reduced fraction (Eq. 4-21b), the nearest-end lateral geometry and no directivity term apply (§4.5.5-4.5.6). |
| `bank` | Optional per-segment bank angle `ε` in degrees, measured counter-clockwise about the roll axis (positive in a left turn, starboard wing up); the depression angle becomes $\phi = \beta + \varepsilon$ for observers to starboard (right) of the track and $\phi = \beta - \varepsilon$ for observers to port (§4.5.2). |

## FlyoverResult

```python
FlyoverResult(
    level: float,
    metric: Literal['exposure', 'maximum'],
    segment_levels: NDArray[np.float64],
    observer: NDArray[np.float64],
)
```

Single-event noise level of an aircraft movement at a receiver.

**Attributes**

| Name | Description |
| :--- | :--- |
| `level` | The event level, in dB (SEL for `metric="exposure"`, else the maximum level). |
| `metric` | `"exposure"` (SEL) or `"maximum"` (LAmax). |
| `segment_levels` | Per-segment contribution, in dB. |
| `observer` | Receiver position `(x, y, z)`, in metres. |

### FlyoverResult.plot()

```python
FlyoverResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the per-segment contributions to the event level.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## impedance_adjustment

```python
impedance_adjustment(
    *,
    temperature_c: float = 15.0,
    static_pressure_kpa: float = 101.325,
) -> float
```

Acoustic-impedance adjustment of the standard NPD data (Eq. 4-6/4-7).

The ANP NPD levels are normalised to a reference specific acoustic impedance
of 409.81 N·s/m³. At the aerodrome's temperature and pressure the air
impedance is $\rho c = 416.86 \cdot (\delta/\sqrt{\theta})$ with
$\delta = p/p_0$ and
$\theta = (T+273.15)/(T_0+273.15)$, and the adjustment
$10 \cdot \log_{10}(\rho c/409.81)$ is
added to the NPD levels. Under the standard atmosphere it is +0.074 dB.

**Parameters**

| Name | Description |
| :--- | :--- |
| `temperature_c` | Aerodrome air temperature `T`, in °C (default 15 °C). |
| `static_pressure_kpa` | Aerodrome air pressure `p`, in kPa (default 101.325 kPa). |

**Returns:** The impedance adjustment, in dB (added to the NPD level).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the pressure is not positive, the temperature is at or below -273.15 degC, or either input is non-finite. |
| TypeError | if `static_pressure_kpa` or `temperature_c` is not a single number. |

## lateral_attenuation

```python
lateral_attenuation(elevation_deg: float, lateral_m: float) -> float
```

Excess lateral attenuation `Λ(β, ℓ)` over soft ground (Eq. 4-18/4-19).

**Parameters**

| Name | Description |
| :--- | :--- |
| `elevation_deg` | Elevation angle `β` of the (equivalent level) path, in degrees. |
| `lateral_m` | Lateral displacement `ℓ` from the ground track, in metres. |

**Returns:** The lateral attenuation `Λ`, in dB (subtracted from the level).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `lateral_m` is negative or non-finite. |
| TypeError | if `elevation_deg` or `lateral_m` is not a single number. |

## noise_contour

```python
noise_contour(
    path: NumericArrayLike,
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    exposure_levels: NumericArrayLike,
    max_levels: NumericArrayLike,
    *,
    x: NumericArrayLike,
    y: NumericArrayLike,
    reference_speed_m_s: float = 82.31104,
    mounting: Literal['wing', 'fuselage', 'propeller'] = 'wing',
    metric: Literal['exposure', 'maximum'] = 'exposure',
    atmosphere: AerodromeAtmosphere = ...,
    segments: FlightSegmentState = ...,
    min_power: float | None = None,
) -> NoiseContourResult
```

Single-event noise level over a ground grid (ECAC Doc 29 contour).

Evaluates [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level) at every grid point `(xi, yj, 0)`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `path` | Flight-path points, shape `(N, 5)` (see [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level)). |
| `powers` | NPD tabulated power settings. |
| `distances_m` | NPD tabulated slant distances, in metres. |
| `exposure_levels` | NPD exposure (SEL) levels, shape `(P, D)`. |
| `max_levels` | NPD maximum levels, shape `(P, D)`. |
| `x` | Grid x coordinates, in metres. |
| `y` | Grid y coordinates, in metres. |
| `reference_speed_m_s` | NPD reference speed, in m/s. |
| `mounting` | Engine mounting. One of `"wing"`, `"fuselage"` or `"propeller"`. |
| `metric` | `"exposure"` (SEL) or `"maximum"` (LAmax). |
| `atmosphere` | Aerodrome air temperature and pressure, an [`AerodromeAtmosphere`](/reference/api/aeroacoustics/airport-noise/#aerodromeatmosphere) (impedance adjustment). |
| `segments` | What each segment is doing, a [`FlightSegmentState`](/reference/api/aeroacoustics/airport-noise/#flightsegmentstate) (see [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level)). |
| `min_power` | One pound of thrust per engine in the unit of `powers`, which a lower power is reset to (see [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level)); `None` (default) refuses a negative power. |

**Returns:** A [`NoiseContourResult`](/reference/api/aeroacoustics/airport-noise/#noisecontourresult).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the inputs are invalid, a negative power without a `min_power` included. |
| TypeError | if `metric` or `mounting` is not a text, or `distances_m`, `exposure_levels`, `max_levels`, `path`, `powers`, `x` or `y` holds a text or a value that is not a real number. `reference_speed_m_s` and `min_power` are refused the same way when they are not one real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AirportNoiseWarning | as [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level) does, once for the whole grid, with how many of its points are more than 5 dB away and the furthest. |

## noise_fraction

```python
noise_fraction(
    q: float,
    segment_length: float,
    scaled_distance_m: float,
) -> float
```

Finite-segment correction (noise fraction) `ΔF` (Eq. 4-20, exposure only).

**Parameters**

| Name | Description |
| :--- | :--- |
| `q` | Signed distance from the segment start `S1` to the perpendicular foot `Sp`, in metres (negative behind the segment). |
| `segment_length` | Segment length `λ`, in metres (`> 0`). |
| `scaled_distance_m` | The scaled distance `dλ` (Appendix E), in metres (`> 0`). |

**Returns:** The finite-segment correction `ΔF`, in dB (`<= 0`, floored at −150 dB).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `segment_length` or `scaled_distance_m` is not positive. |
| TypeError | if `q`, `scaled_distance_m` or `segment_length` is not a single number. |

## NoiseContourResult

```python
NoiseContourResult(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    levels: NDArray[np.float64],
    metric: Literal['exposure', 'maximum'],
)
```

Single-event noise level over a ground grid (ECAC Doc 29).

**Attributes**

| Name | Description |
| :--- | :--- |
| `x` | Grid x coordinates, in metres. |
| `y` | Grid y coordinates, in metres. |
| `levels` | Event level over the grid `(len(y), len(x))`, in dB. |
| `metric` | `"exposure"` (SEL) or `"maximum"` (LAmax). |

### NoiseContourResult.plot()

```python
NoiseContourResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot filled noise contours over the ground plane.

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## npd_curve

```python
npd_curve(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    *,
    query_distances_m: NumericArrayLike | None = None,
) -> NPDLevelResult
```

NPD event level over a distance sweep at one power setting.

**Parameters**

| Name | Description |
| :--- | :--- |
| `powers` | Tabulated engine power settings. |
| `distances_m` | Tabulated slant distances, in metres. |
| `levels` | Tabulated event levels, shape `(len(powers), len(distances))`. |
| `power` | Query engine power setting. |
| `query_distances_m` | Distances to evaluate, in metres; defaults to a log sweep across the tabulated envelope. |

**Returns:** An [`NPDLevelResult`](/reference/api/aeroacoustics/airport-noise/#npdlevelresult).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the inputs are invalid. |
| TypeError | if `power` is not a single number, or `distances_m`, `levels`, `powers` or `query_distances_m` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AirportNoiseWarning | as [`npd_level`](/reference/api/aeroacoustics/airport-noise/#npd_level) does, once for the whole curve. |

## npd_level

```python
npd_level(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: float | np.floating[Any] | np.integer[Any],
) -> float

npd_level(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

npd_level(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: NumericArrayLike,
) -> float | NDArray[np.float64]
```

Interpolated NPD event level `L(P, d)` (ECAC Doc 29 §4.2, Eqs. 4-3/4-4).

Interpolates log-linearly in slant distance (Eq. 4-4) at the two bracketing
tabulated powers, then linearly in power (Eq. 4-3). Queries outside the
tabulated envelope are extrapolated from the terminal segments.

**Parameters**

| Name | Description |
| :--- | :--- |
| `powers` | Tabulated engine power settings (1-D, strictly increasing). |
| `distances_m` | Tabulated slant distances, in metres (1-D, strictly increasing, positive). |
| `levels` | Tabulated event levels, shape `(len(powers), len(distances))`, in dB. |
| `power` | Query engine power setting `P`, in the unit of `powers`, read as given. Doc 29 Vol. 2 (5th ed.) §4.2 resets a negative thrust to one pound per engine before this lookup; [`event_level`](/reference/api/aeroacoustics/airport-noise/#event_level) does it with its `min_power`. |
| `distance_m` | Query slant distance(s) `d`, in metres. |

**Returns:** The interpolated event level per query distance, in dB. A `float` for a number, an array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the table or inputs are invalid. |
| TypeError | if `power` is not a single number, or `distance_m`, `distances_m`, `levels` or `powers` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| AirportNoiseWarning | if `power` lies outside `powers` and a level is more than 5 dB from the one at the nearest tabulated power (section 4.2). |

## NPDLevelResult

```python
NPDLevelResult(
    distances_m: NDArray[np.float64],
    levels: NDArray[np.float64],
    power: float,
    table_distances_m: NDArray[np.float64],
    table_levels: NDArray[np.float64],
)
```

NPD event level over a distance sweep at one power (ECAC Doc 29).

**Attributes**

| Name | Description |
| :--- | :--- |
| `distances_m` | Slant distances, in metres. |
| `levels` | Interpolated event level per distance, in dB. |
| `power` | The engine power setting queried. |
| `table_distances_m` | The tabulated slant distances, in metres. |
| `table_levels` | The tabulated levels at the queried power, in dB. |

### NPDLevelResult.plot()

```python
NPDLevelResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the interpolated level versus slant distance (log axis).

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

## start_of_roll_directivity

```python
start_of_roll_directivity(
    azimuth_deg: float,
    distance_m: float,
    engine: Literal['jet', 'turboprop'] = 'jet',
) -> float
```

Start-of-roll (ground-roll) directivity correction `ΔSOR` (Eq. 4-22/4-25).

Behind a takeoff ground-roll segment, jet-exhaust noise radiates a lobed
rearward pattern. `ΔSOR` adjusts the segment level relative to the level to
the side of the start of roll, as a function of the azimuth `ψ` between the
aircraft forward axis and the observer (Eq. 4-24a for turbofan jets, 4-24b for
turboprops), scaled beyond 762 m by $d_{\mathrm{SOR},0}/d_\mathrm{SOR}$ (Eq. 4-25).
It is only
applied behind takeoff ground-roll segments
($90^\circ \le \psi \le 180^\circ$); ahead of the
aircraft ($\psi < 90^\circ$) it is zero.

**Parameters**

| Name | Description |
| :--- | :--- |
| `azimuth_deg` | Azimuth `ψ` from the forward axis to the observer, in degrees ($\psi = \arccos(q/d_\mathrm{SOR})$, in `[90, 180]` behind the aircraft). Values below 90° return 0; values above 180° are clamped to 180°. |
| `distance_m` | Distance `dSOR` from the observer to the segment start, in metres. |
| `engine` | `"jet"` (turbofan, Eq. 4-24a) or `"turboprop"` (Eq. 4-24b). |

**Returns:** The directivity correction `ΔSOR`, in dB (added to the level).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `engine` is unknown or the inputs are invalid. |
| TypeError | if `azimuth_deg` or `distance_m` is not a single number, or `engine` is not a text. |
