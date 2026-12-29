---
title: "noise_control.valves"
description: "Control valve aerodynamic noise (IEC 60534-8-3:2010)."
sidebar:
  label: "valves"
---

Control valve aerodynamic noise (IEC 60534-8-3:2010).

A control valve throttles a compressible fluid by turning pressure into
velocity and then throwing that velocity away in a free jet inside the pipe.
A small, well-characterised fraction of the jet's stream power comes back as
sound, most of it radiated not by the valve but by the **pipe wall
downstream**, which is why the method ends in a transmission loss and not in a
sound power level.

The standard is a chain with a branch in the middle. The branch is the
**regime**: how far the throttling has gone, from subsonic flow in the vena
contracta (regime I) through the onset of choking to the fully developed
shock cells of regime V. Five printed pressure ratios,
Equations (3) to (7), cut the differential pressure ratio $x$ into
those five intervals, and Table 3 gives each one its own Mach number, its own
acoustical efficiency and its own peak frequency. Everything before the
branch (the pressure ratios, the jet diameter) and everything after it (the
internal level at the pipe wall, the pipe transmission loss, the level
outside) is common to all five.

**What is new in the 2010 edition, and what this module therefore does.** The
1997 method produced one number. This one produces a **third-octave
spectrum**: Equation (19) spreads the internal level around the peak
frequency, Equation (20a) gives the pipe a transmission loss that changes with
frequency through the ring and coincidence frequencies of Equations (21) to
(23), and only Equation (25) collapses the result back to a single A-weighted
level at 1 m. The band set is the 33 one-third-octave bands from 12.5 Hz to
20 kHz, printed as Table 5.

**Three things in Annex A do not reproduce themselves**, and all three are
recorded in `docs/ERRATA.md`:

* The piping geometry factor is printed as $F_p = 0.98$, but every one
  of the six printed vena contracta pressures needs $0.984$ to come
  out. The five examples that print a value of $p_{vc}$ all give
  $(F_{LP}/F_P)^2 = 0.647\,83$, which is $F_p = 0.984$ to six
  digits and not $0.98$.
* The equivalent orifice diameter is printed as $d_o = 0.010$ m in all
  six columns, where Equation (8c) with the annex's own $N_O = 6$ and
  $A = 0.00137$ m² gives $0.102$ m. The valve style modifier
  printed on the next row, $F_d = 0.30$, is the ratio of the printed
  $d_H = 0.030$ m to $0.102$ m, so the annex computed with the
  larger value and printed the smaller one.
* Two frequency factors of Table A.2 are printed one power of ten low,
  $G_{x,5}$ and $G_{x,10}$, in a column Table 6 makes
  proportional to $f_i^4$ and which therefore has to rise. The
  transmission losses printed two rows below them are what the corrected
  factors give.

This module implements Clause 5, the standard trim case, with the
noise-reducing trims of Clause 6 and the expander of Clause 7 alongside it.
The hydrodynamic case of IEC 60534-8-4, where the fluid is a liquid, is
[`phonometry.noise_control.valves_hydrodynamic`](/reference/api/noise_control/valves-hydrodynamic/).

**Where the method holds.** Clause 1 (printed p. 7) makes it valid only for
steel and steel alloy pipes, and holds the Mach numbers at the valve outlet and
in the downstream pipe both to 0.3 for a standard trim and to 0.2 for a
noise-reducing one. Past either the calculation is Clause 7's, which the same
table holds to 1.0 at the outlet and to 0.8 in the pipe.
[`valve_aerodynamic_noise`](/reference/api/noise_control/valves/#valve_aerodynamic_noise) warns past any of them. The introduction
(printed p. 6) puts the prediction within 5 dB(A) of most of the laboratory
data.

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## AERODYNAMIC_A_WEIGHTING_DB

*Constant* (`tuple`).

```python
AERODYNAMIC_A_WEIGHTING_DB = (-63.4, -56.7, -50.5, -44.7, -39.4, -34.6, -30.2, -26.2, -22.5, -19.1, -16.1, -13.4, -10.9, -8.6, -6.6, -4.8, -3.2, -1.9, -0.8, 0.0, 0.6, 1.0, 1.2, 1.3, 1.2, 1.0, 0.5, -0.1, -1.1, -2.5, -4.3, -6.6, -9.3)
```

## AerodynamicValveNoise

```python
AerodynamicValveNoise(
    boundaries: RegimeBoundaries,
    pressure_ratio: float,
    vena_contracta_pressure_pa: float,
    jet_diameter_m: float,
    mach: float,
    acoustical_efficiency: float,
    stream_power: float,
    sound_power: float,
    sound_power_level: float,
    peak_frequency: float,
    outlet_mach: float,
    pipe_mach: float,
    velocity_correction: float,
    internal_level: float,
    frequencies: NDArray[np.float64],
    band_internal_level: NDArray[np.float64],
    band_transmission_loss: NDArray[np.float64],
    band_external_level: NDArray[np.float64],
    external_level: float,
    pipe_frequencies: PipeFrequencies,
    expander: ExpanderNoise | None,
    *,
    specific_heat_ratio: float,
    pressure_recovery: float,
    efficiency_correction: float,
)
```

What IEC 60534-8-3 Clause 5 says about one operating point.

**Attributes**

| Name | Description |
| :--- | :--- |
| `boundaries` | The four pressure ratios that place it in a regime. |
| `pressure_ratio` | $x$ of Equation (1). |
| `vena_contracta_pressure_pa` | $p_{vc}$ of Equation (2), in Pa. It goes negative past the choking point, where the equation is being read outside the range it means anything in. |
| `jet_diameter_m` | $D_j$ of Equation (9), in m. |
| `mach` | The Mach number Table 3 uses in this regime. |
| `acoustical_efficiency` | $\eta$, the fraction of the stream power that leaves as sound. |
| `stream_power` | $W_m$, in W. |
| `sound_power` | $W_a$ of Equation (11), in W. |
| `sound_power_level` | $L_{wi}$ of Equation (12), in dB. |
| `peak_frequency` | $f_p$ from Table 3, in Hz. |
| `outlet_mach` | $M_o$ of Equation (15), which Clause 5 is only valid below 0.3. |
| `pipe_mach` | $M_2$ of Equation (17), before the 0.3 limit. |
| `velocity_correction` | $L_g$ of Equation (16), in dB. |
| `internal_level` | $L_{pi}$ of Equation (18), in dB. |
| `frequencies` | The 33 one-third-octave band centres of Table 5, in Hz. |
| `band_internal_level` | $L_{pi}(f_i)$ of Equation (19), in dB. |
| `band_transmission_loss` | $TL(f_i)$ of Equation (20a), in dB. |
| `band_external_level` | $L_{pe,1m}(f_i)$ of Equation (24), in dB. |
| `external_level` | $L_{pAe,1m}$ of Equation (25), in dB. |
| `pipe_frequencies` | The ring and coincidence frequencies the transmission loss is shaped by. |
| `expander` | What Clause 7 says the flow leaving the valve outlet makes, or `None` when no expander was given. When it is present its spectrum is already in `band_internal_level`, and so in `band_external_level` and `external_level`, combined with the trim by Equation (43); this field carries the outlet flow on its own, which is the only place it can be read apart. |
| `specific_heat_ratio` | $\gamma$ of the gas the boundaries and the Mach number were taken for. |
| `pressure_recovery` | $F_L$ (or $F_{LP}/F_p$) the boundaries and the Mach number were taken for. |
| `efficiency_correction` | $A_\eta$ from Table 4, the correction the acoustical efficiency of Table 3 was scaled by. |

The regime (`regime`) is read from `pressure_ratio` and
`boundaries`, so it is not a field, and the Mach number and the
acoustical efficiency beside it are the ones Table 3 gives in that regime.

### AerodynamicValveNoise.regime

*property*

Which of the five regimes of Clause 5.2 the valve is in, 1 to 5.

Read from `pressure_ratio` and `boundaries` by
[`flow_regime`](/reference/api/noise_control/valves/#flow_regime), the intervals of Clause 5.2 closed at the top.

## AIR_SPEED_OF_SOUND_M_S

*Constant* (`float`).

```python
AIR_SPEED_OF_SOUND_M_S = 343.0
```

## coincidence_frequencies

```python
coincidence_frequencies(
    internal_diameter_m: float,
    wall_thickness_m: float,
    downstream_sound_speed: float,
    *,
    pipe_sound_speed: float = 5000.0,
    air_sound_speed: float = 343.0,
) -> PipeFrequencies
```

Equations (21), (22) and (23).

$$
f_r = \frac{c_s}{\pi D_i}, \qquad f_o = \frac{f_r}{4}\left(\frac{c_2}{c_a}\right), \qquad f_g = \frac{\sqrt{3}}{\pi t_S}\frac{c_a^2}{c_s}
$$

**Parameters**

| Name | Description |
| :--- | :--- |
| `internal_diameter_m` | $D_i$ of the downstream pipe, in m. |
| `wall_thickness_m` | $t_S$ of the pipe wall, in m. |
| `downstream_sound_speed` | $c_2$ in the fluid downstream of the valve, in m/s. |
| `pipe_sound_speed` | $c_s$, 5 000 m/s for steel by NOTE 4. |
| `air_sound_speed` | $c_a$, 343 m/s by NOTE 3. |

**Returns:** The three frequencies, in Hz.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If any argument is not positive and finite. |
| TypeError | if `air_sound_speed`, `downstream_sound_speed`, `internal_diameter_m`, `pipe_sound_speed` or `wall_thickness_m` is not a single number. |

## combined_internal_levels

```python
combined_internal_levels(
    levels: Sequence[NumericArrayLike],
) -> NDArray[np.float64]
```

Equation (43): two internal spectra at the same pipe wall, added.

$$
L_{piS}(f_i) = 10 \lg\left( 10^{L_{pi}(f_i)/10} + 10^{L_{piR}(f_i)/10}\right)
$$

The valve trim and the expander are two sources inside one pipe, so they
add in energy and not in level, and the sum is what Equation (24) then
takes through the wall.

**Parameters**

| Name | Description |
| :--- | :--- |
| `levels` | One sequence of two or more band level arrays of the same shape, in dB, one per source. |

**Returns:** Their energy sum, in dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If an entry is a single level rather than a band array (one spectrum passed where the sequence of spectra belongs), if fewer than two are given, or if they disagree in shape. |
| TypeError | if `levels` holds a text or a value that is not a real number. |

## DEFAULT_EXPANDER

*Constant* (`phonometry.noise_control.valves.Expander`).

## DownstreamPipe

```python
DownstreamPipe(
    *,
    internal_diameter_m: float,
    wall_thickness_m: float,
    density: float,
    speed_of_sound: float = 5000.0,
    air_sound_speed: float = 343.0,
    atmospheric_pressure_pa: float = 101325.0,
    standard_pressure_pa: float = 101325.0,
)
```

The pipe the noise actually comes out of, and what surrounds it.

The last four fields are the values the standard prints for a steel pipe
in air at atmospheric pressure, and they are defaults for that reason,
not settings anyone is expected to change. Clause 1 makes the method valid
only for steel and steel alloy pipes; a pipe of another material is
computed as it is described and lies outside the standard.

**Attributes**

| Name | Description |
| :--- | :--- |
| `internal_diameter_m` | $D_i$, in m. |
| `wall_thickness_m` | $t_S$, in m. |
| `density` | $\rho_s$ of the pipe material, in kg/m³. |
| `speed_of_sound` | $c_s$ in the pipe wall, in m/s. |
| `air_sound_speed` | $c_a$ outside the pipe, in m/s. |
| `atmospheric_pressure_pa` | $p_a$, in Pa. |
| `standard_pressure_pa` | $p_s$, in Pa. |

## Expander

```python
Expander(
    *,
    contraction: float = 0.93,
    efficiency_correction: float = -3.0,
    strouhal_number: float = 0.2,
)
```

The transition piece downstream of the valve (Clause 7).

A valve whose outlet is narrower than the pipe it discharges into makes a
second jet, at the step. Clause 7 is the method for it, and 7.1 limits
the method to a transition of 30 degrees total included angle: a steeper
cone makes the flow unstable in ways the standard does not model.

**Attributes**

| Name | Description |
| :--- | :--- |
| `contraction` | $\beta$ of Equation (35). NOTE 1 puts it at 0.93 for straight pattern globe valves and as low as 0.7 for some rotary ones, and says there are no data for the rest. |
| `efficiency_correction` | $A_\eta$ for the expander, which is its own row of Table 4 and not the valve's: the table prints -3.0. |
| `strouhal_number` | $St_p$ for the expander, 0.2 in Table 4. |

## expander_noise

```python
expander_noise(
    frequencies: NumericArrayLike,
    *,
    mass_flow: float,
    downstream_density: float,
    downstream_sound_speed: float,
    internal_diameter_m: float,
    throat_diameter_m: float,
    velocity_correction: float,
    expander: Expander = ...,
) -> ExpanderNoise
```

Clause 7: the noise the flow makes leaving the valve outlet.

$$
U_p = \frac{4 \dot m}{\pi \rho_2 D_i^2}, \qquad U_R = \frac{U_p D_i^2}{\beta d_i^2}, \qquad M_R = \frac{U_R}{c_2}
$$

$$
W_{mR} = \frac{\dot m U_R^2}{2} \left[\left(1 - \frac{d_i^2}{D_i^2}\right)^2 + 0.2\right], \qquad \eta_R = 10^{A_\eta} M_R^3, \qquad f_{pR} = \frac{St_p U_R}{d_i}
$$

The two caps are the clause's: $U_p$ is limited to Mach 0.8 and
$U_R$ to the sonic velocity, so a step that would otherwise be
computed as supersonic is computed at Mach one instead.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | The band centre frequencies, in Hz. |
| `mass_flow` | $\dot m$, in kg/s. |
| `downstream_density` | $\rho_2$, in kg/m³. |
| `downstream_sound_speed` | $c_2$, in m/s. |
| `internal_diameter_m` | $D_i$ of the downstream pipe, in m. |
| `throat_diameter_m` | $d_i$, the smaller of the valve outlet and the expander inlet, in m. |
| `velocity_correction` | $L_g$ of Equation (16), in dB, which Equation (41) adds exactly as Equation (18) does. |
| `expander` | The transition piece. |

**Returns:** An [`ExpanderNoise`](/reference/api/noise_control/valves/#expandernoise).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a physical quantity is not positive and finite, if the two signed dB corrections are not finite, or if the throat is wider than the pipe. The efficiency correction of Table 4 and the velocity correction of Equation (16) are both signed, and the expander's own row prints $A_\eta = -3.0$. |
| TypeError | if `downstream_density`, `downstream_sound_speed`, `internal_diameter_m`, `mass_flow` or `throat_diameter_m` is not a single number, or `frequencies` holds a text or a value that is not a real number, or `velocity_correction` is not a single number. |

## EXPANDER_PIPE_MACH_LIMIT

*Constant* (`float`).

```python
EXPANDER_PIPE_MACH_LIMIT = 0.8
```

## ExpanderNoise

```python
ExpanderNoise(
    pipe_velocity: float,
    inlet_velocity: float,
    mach: float,
    stream_power: float,
    acoustical_efficiency: float,
    sound_power: float,
    peak_frequency: float,
    internal_level: float,
    band_internal_level: NDArray[np.float64],
)
```

What Clause 7 says the flow leaving the valve outlet makes.

**Attributes**

| Name | Description |
| :--- | :--- |
| `pipe_velocity` | $U_p$ of Equation (34), in m/s, after the Mach 0.8 cap. |
| `inlet_velocity` | $U_R$ of Equation (35), in m/s, after the sonic cap. |
| `mach` | $M_R$ of Equation (39). |
| `stream_power` | $W_{mR}$ of Equation (36), in W. |
| `acoustical_efficiency` | $\eta_R$ of Equation (38). |
| `sound_power` | $W_{aR}$ of Equation (40), in W. |
| `peak_frequency` | $f_{pR}$ of Equation (37), in Hz. |
| `internal_level` | $L_{piR}$ of Equation (41), in dB. |
| `band_internal_level` | $L_{piR}(f_i)$ of Equation (42), in dB. |

## FLOW_COEFFICIENT_CONSTANTS

*Constant* (`mapping`).

```python
FLOW_COEFFICIENT_CONSTANTS = {'Cv': 0.0046, 'Kv': 0.0049}
```

## flow_regime

```python
flow_regime(pressure_ratio: float, boundaries: RegimeBoundaries) -> int
```

Which of the five regimes of Clause 5.2 a pressure ratio falls in.

The clause prints the five intervals half open, each one closed at the
top: $x \le x_C$, then $x_C < x \le x_{vcc}$, then
$x_{vcc} < x \le x_B$, then $x_B < x \le x_{CE}$, and finally
$x_{CE} < x$.

Table 3 prints the last one as $x_{CE} \le x$, which would put the
single point $x = x_{CE}$ in two regimes at once. Clause 5.2 is the
normative text and its list is consistent, so this follows the clause.

**Parameters**

| Name | Description |
| :--- | :--- |
| `pressure_ratio` | $x$ of Equation (1). |
| `boundaries` | The output of [`pressure_ratio_boundaries`](/reference/api/noise_control/valves/#pressure_ratio_boundaries). |

**Returns:** The regime number, 1 to 5.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the pressure ratio is not a finite number in (0, 1). |
| TypeError | if `pressure_ratio` is not a single number. |

## GasStream

```python
GasStream(
    *,
    mass_flow: float,
    inlet_pressure_pa: float,
    outlet_pressure_pa: float,
    inlet_density: float,
    inlet_temperature_c: float,
    specific_heat_ratio: float,
    molar_mass_kg_kmol: float,
)
```

The gas and the operating point, which Clause 5.1 reads first.

**Attributes**

| Name | Description |
| :--- | :--- |
| `mass_flow` | $\dot m$, in kg/s. |
| `inlet_pressure_pa` | $p_1$, absolute, in Pa. |
| `outlet_pressure_pa` | $p_2$, absolute, in Pa. |
| `inlet_density` | $\rho_1$, in kg/m³. |
| `inlet_temperature_c` | $T_1$, in °C; Clause 5 reads it absolute, converted inside. |
| `specific_heat_ratio` | $\gamma$. |
| `molar_mass_kg_kmol` | $M$, in kg/kmol. |

## GLOBE_CONTRACTION_COEFFICIENT

*Constant* (`float`).

```python
GLOBE_CONTRACTION_COEFFICIENT = 0.93
```

## IEC60534_MOLAR_GAS_CONSTANT_J_KMOL_K

*Constant* (`float`).

```python
IEC60534_MOLAR_GAS_CONSTANT_J_KMOL_K = 8314.0
```

## internal_spectrum

```python
internal_spectrum(
    internal_level: float,
    peak_frequency: float,
    frequencies: NumericArrayLike,
) -> NDArray[np.float64]
```

Equation (19): the internal level spread over the third-octave bands.

$$
L_{pi}(f_i) = L_{pi} - 8 - 10 \lg\left\{ \left[1 + \left(\frac{f_i}{2 f_p}\right)^{2.5}\right] \left[1 + \left(\frac{f_p}{2 f_i}\right)^{1.7}\right]\right\}
$$

The two brackets are not symmetric: the spectrum falls as
$f^{-2.5}$ above the peak and as $f^{1.7}$ below it, so a
valve is heard further above its peak than below it. The 8 dB is what
turns an overall level into a one-third-octave one; the NOTE to Table 7
puts 3 dB there for octave bands instead.

**Parameters**

| Name | Description |
| :--- | :--- |
| `internal_level` | $L_{pi}$ of Equation (18), in dB. |
| `peak_frequency` | $f_p$ from Table 3, in Hz. |
| `frequencies` | The band centre frequencies, in Hz. |

**Returns:** The internal level in each band, in dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the peak frequency is not positive and finite, or a band centre is not. |
| TypeError | if `peak_frequency` is not a single number, or `frequencies` holds a text or a value that is not a real number, or `internal_level` is not a single number. |

## jet_diameter_m

```python
jet_diameter_m(
    flow_coefficient: float,
    style_modifier: float,
    pressure_recovery: float,
    *,
    coefficient: Literal['Cv', 'Kv'] = 'Cv',
) -> float
```

The jet diameter of Equation (9).

$$
D_j = N_{14}\, F_d \sqrt{C\, F_{LP}/F_P}
$$

**Parameters**

| Name | Description |
| :--- | :--- |
| `flow_coefficient` | $C$, the required flow coefficient of the valve at the travel being examined. |
| `style_modifier` | $F_d$, from [`valve_style_modifier`](/reference/api/noise_control/valves/#valve_style_modifier). |
| `pressure_recovery` | $F_{LP}/F_p$, or $F_L$ for a valve with no attached fittings. |
| `coefficient` | Which flow coefficient `flow_coefficient` is, `"Cv"` or `"Kv"`, which selects $N_{14}$ from Table 1. |

**Returns:** $D_j$, in m.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a value is not positive and finite, or the coefficient is not one Table 1 prints a constant for. |
| TypeError | if `coefficient` is not a text, or `flow_coefficient`, `pressure_recovery` or `style_modifier` is not a single number. |

## LAST_STAGE_AREA_CONSTANTS

*Constant* (`mapping`).

```python
LAST_STAGE_AREA_CONSTANTS = {'Cv': 48900.0, 'Kv': 42300.0}
```

## last_stage_flow_coefficient

```python
last_stage_flow_coefficient(
    total_area: float,
    *,
    coefficient: Literal['Cv', 'Kv'] = 'Cv',
) -> float
```

Equation (27): the flow coefficient of the last stage, from its area.

$$
C_n = N_{16} A_n
$$

6.3 asks for $C_n$ in place of $C$ everywhere in Clause 5,
and says to use this only when the manufacturer does not state one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `total_area` | $A_n$, the total flow area of the last stage, in m². |
| `coefficient` | Which flow coefficient to return, `"Cv"` or `"Kv"`, which selects $N_{16}$ from Table 1. |

**Returns:** $C_n$.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the area is not positive and finite, or the coefficient is not one Table 1 prints a constant for. |
| TypeError | if `coefficient` is not a text, or `total_area` is not a single number. |

## MACH_LIMIT_NOISE_REDUCING_TRIM

*Constant* (`float`).

```python
MACH_LIMIT_NOISE_REDUCING_TRIM = 0.2
```

## MACH_LIMIT_STANDARD_TRIM

*Constant* (`float`).

```python
MACH_LIMIT_STANDARD_TRIM = 0.3
```

## MAX_PASSAGE_ASPECT

*Constant* (`float`).

```python
MAX_PASSAGE_ASPECT = 4.0
```

## multiple_passage_jet_diameter

```python
multiple_passage_jet_diameter(
    flow_coefficient: float,
    style_modifier: float,
    passage_length: float,
    passage_diameter_m: float,
    *,
    coefficient: Literal['Cv', 'Kv'] = 'Cv',
) -> float
```

Equation (26): the jet diameter of a single-stage, many-passage trim.

$$
D_j = N_{14} F_d \sqrt{C\left[0.9 - 0.06\,(l/d)\right]}
$$

6.2 replaces the pressure recovery factor of Equation (9) with that
bracket, which is what a drilled cage does instead: a long hole recovers
less than a short one, and NOTE 1 caps the ratio at 4 because the bracket
would otherwise reach zero at 15.

NOTE 2 adds two conditions on the geometry rather than on the arithmetic,
and neither is checked here: above a pressure ratio of 4 the valve style
modifier only holds when the wall between passages is thicker than
$0.7 d$, and it fails altogether once the outlet Mach number
passes 0.2, which [`valve_aerodynamic_noise`](/reference/api/noise_control/valves/#valve_aerodynamic_noise) checks for a
[`ValveTrim`](/reference/api/noise_control/valves/#valvetrim) whose `trim_type` is `"noise_reducing"`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `flow_coefficient` | $C$ of the valve. |
| `style_modifier` | $F_d$, from [`valve_style_modifier`](/reference/api/noise_control/valves/#valve_style_modifier). |
| `passage_length` | $l$ of one flow passage, in m. |
| `passage_diameter_m` | $d$ of one flow passage, in m; the hydraulic diameter for a passage that is not round. |
| `coefficient` | `"Cv"` or `"Kv"`, selecting $N_{14}$. |

**Returns:** $D_j$, in m.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a value is not positive and finite, or the coefficient is not one Table 1 prints a constant for. |
| TypeError | if `coefficient` is not a text, or `flow_coefficient`, `passage_diameter_m`, `passage_length` or `style_modifier` is not a single number. |

## multistage_trim_conditions

```python
multistage_trim_conditions(
    *,
    inlet_pressure_pa: float,
    outlet_pressure_pa: float,
    inlet_density: float,
    flow_coefficient: float,
    last_stage_coefficient: float,
) -> MultistageConditions
```

Equations (27) to (29): the last stage seen as a valve of its own.

A multistage trim drops most of the pressure before the stage that makes
the noise, so Clause 5 is run on that stage: 6.3 substitutes the
stagnation pressure $p_n$ at its inlet for $p_1$, the density
$\rho_n$ there for $\rho_1$, and $C_n$ for $C$.

Which equation gives $p_n$ is NOTE 3's, and it is a two-step
reading rather than a formula:

$$
p_n = \sqrt{\left(\frac{p_1 C}{1.155 C_n}\right)^2 + p_2^2} \quad (28a), \qquad p_n = p_1 \frac{C}{C_n} \quad (28b)
$$

$$
p_n = \sqrt{\left(\frac{C}{C_n}\right)^2 (p_1^2 - p_2^2) + p_2^2} \quad (28c)
$$

With $p_1/p_2 \ge 2$ the note says to assume $p_n/p_2 < 2$,
take (28a), and fall through to (28b) if the answer it gives turns out to
be $2 p_2$ or more. Below a valve ratio of two, (28c) applies
directly.

**Parameters**

| Name | Description |
| :--- | :--- |
| `inlet_pressure_pa` | $p_1$ at the valve inlet, absolute, in Pa. |
| `outlet_pressure_pa` | $p_2$ at the valve outlet, in Pa. |
| `inlet_density` | $\rho_1$ at the valve inlet, in kg/m³. |
| `flow_coefficient` | $C$ of the whole valve. |
| `last_stage_coefficient` | $C_n$ of the last stage, from [`last_stage_flow_coefficient`](/reference/api/noise_control/valves/#last_stage_flow_coefficient) or from the manufacturer. |

**Returns:** A [`MultistageConditions`](/reference/api/noise_control/valves/#multistageconditions), whose three fields stand in for the valve's own inlet when the chain is run: the stagnation pressure and density go into the [`GasStream`](/reference/api/noise_control/valves/#gasstream) in place of $p_1$ and $\rho_1$, and the flow coefficient into the [`ValveTrim`](/reference/api/noise_control/valves/#valvetrim) in place of $C$.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a value is not positive and finite, or the outlet pressure is not below the inlet. |
| TypeError | if `flow_coefficient`, `inlet_density`, `inlet_pressure_pa`, `last_stage_coefficient` or `outlet_pressure_pa` is not a single number. |

## MultistageConditions

```python
MultistageConditions(
    flow_coefficient: float,
    stagnation_pressure_pa: float,
    stagnation_density: float,
    equation: Literal['28a', '28b', '28c'],
)
```

What a multistage trim hands Clause 5 in place of the valve inlet.

**Attributes**

| Name | Description |
| :--- | :--- |
| `flow_coefficient` | $C_n$ of the last stage, Equation (27). |
| `stagnation_pressure_pa` | $p_n$ at the inlet of the last stage, in Pa, from whichever of Equations (28a) to (28c) NOTE 3 selects. |
| `stagnation_density` | $\rho_n$ there, in kg/m³, Equation (29). |
| `equation` | Which of `"28a"`, `"28b"` and `"28c"` was used, because the branch is a reading of NOTE 3 rather than an arithmetic fact and a report should say which one it took. |

## PIPE_SPEED_OF_SOUND_M_S

*Constant* (`float`).

```python
PIPE_SPEED_OF_SOUND_M_S = 5000.0
```

## pipe_transmission_loss

```python
pipe_transmission_loss(
    frequencies: NumericArrayLike,
    *,
    internal_diameter_m: float,
    wall_thickness_m: float,
    valve_outlet_diameter_m: float,
    downstream_density: float,
    downstream_sound_speed: float,
    pipe_density: float,
    pipe_sound_speed: float = 5000.0,
    air_sound_speed: float = 343.0,
    atmospheric_pressure_pa: float = 101325.0,
    standard_pressure_pa: float = 101325.0,
) -> NDArray[np.float64]
```

Equation (20a): what the pipe wall keeps in, band by band.

$$
TL(f_i) = 10 \lg\left[ 8.25\times10^{-7} \left(\frac{c_2}{t_S f_i}\right)^2 \frac{G_x(f_i)} {\dfrac{\rho_2 c_2 + 2\pi t_S f_i \rho_s \eta_s(f_i)} {415\, G_y(f_i)} + 1} \frac{p_a}{p_s}\right] - \Delta TL
$$

The result is a large negative number, and Equation (24) *adds* it to the
internal level, so the sign is not a convention this module chose.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | The band centre frequencies, in Hz. |
| `internal_diameter_m` | $D_i$, in m. |
| `wall_thickness_m` | $t_S$, in m. |
| `valve_outlet_diameter_m` | $D$, in m, which selects the damping factor of Equation (20b) and is the valve outlet and not the pipe. |
| `downstream_density` | $\rho_2$, in kg/m³. |
| `downstream_sound_speed` | $c_2$, in m/s. |
| `pipe_density` | $\rho_s$ of the pipe material, in kg/m³. |
| `pipe_sound_speed` | $c_s$, in m/s. |
| `air_sound_speed` | $c_a$, in m/s. |
| `atmospheric_pressure_pa` | $p_a$, in Pa. |
| `standard_pressure_pa` | $p_s$, in Pa. |

**Returns:** The transmission loss in each band, in dB, negative.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If an argument is not positive and finite. |
| TypeError | if `atmospheric_pressure_pa`, `downstream_density`, `downstream_sound_speed`, `pipe_density`, `standard_pressure_pa`, `valve_outlet_diameter_m` or `wall_thickness_m` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

## PIPE_WALL_MACH_LIMIT

*Constant* (`float`).

```python
PIPE_WALL_MACH_LIMIT = 0.3
```

## PipeFrequencies

```python
PipeFrequencies(
    ring: float,
    internal_coincidence: float,
    external_coincidence: float,
)
```

The three frequencies Clause 5.5 shapes the transmission loss with.

**Attributes**

| Name | Description |
| :--- | :--- |
| `ring` | $f_r$ of Equation (21), where the pipe rings as a circumference of one wavelength. |
| `internal_coincidence` | $f_o$ of Equation (22). |
| `external_coincidence` | $f_g$ of Equation (23). |

## pressure_ratio_boundaries

```python
pressure_ratio_boundaries(
    specific_heat_ratio: float,
    pressure_recovery: float,
) -> RegimeBoundaries
```

The regime boundaries of Equations (3) to (7).

$$
x_{vcc} = 1 - \left(\frac{2}{\gamma + 1}\right)^{\gamma/(\gamma-1)}, \qquad x_C = F_L^2\, x_{vcc}, \qquad \alpha = \frac{1 - x_{vcc}}{1 - x_C}
$$

$$
x_B = 1 - \frac{1}{\alpha} \left(\frac{1}{\gamma}\right)^{\gamma/(\gamma-1)}, \qquad x_{CE} = 1 - \frac{1}{22\,\alpha}
$$

**Parameters**

| Name | Description |
| :--- | :--- |
| `specific_heat_ratio` | $\gamma$ of the flowing fluid. |
| `pressure_recovery` | $F_L$, or $F_{LP}/F_p$ when the valve has attached fittings, which is what the NOTE to Table 3 asks for and what every example in Annex A uses. |

**Returns:** The four boundaries and the recovery factor behind two of them.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If either argument is not positive and finite, or if the specific heat ratio is not above one. |
| TypeError | if `pressure_recovery` or `specific_heat_ratio` is not a single number. |

## REGIME_CHOKED

*Constant* (`int`).

```python
REGIME_CHOKED = 2
```

## REGIME_CONSTANT_EFFICIENCY

*Constant* (`int`).

```python
REGIME_CONSTANT_EFFICIENCY = 5
```

## REGIME_COUNT

*Constant* (`int`).

```python
REGIME_COUNT = 5
```

## REGIME_SHOCK

*Constant* (`int`).

```python
REGIME_SHOCK = 4
```

## REGIME_SUBSONIC

*Constant* (`int`).

```python
REGIME_SUBSONIC = 1
```

## REGIME_SUPERSONIC

*Constant* (`int`).

```python
REGIME_SUPERSONIC = 3
```

## RegimeBoundaries

```python
RegimeBoundaries(
    *,
    vena_contracta: float,
    critical: float,
    break_point: float,
    constant_efficiency: float,
    recovery: float,
)
```

The four pressure ratios that cut Clause 5.2 into five regimes.

**Attributes**

| Name | Description |
| :--- | :--- |
| `vena_contracta` | $x_{vcc}$, where the flow in the vena contracta first reaches the speed of sound, Equation (3). |
| `critical` | $x_C$, the same point seen from the valve inlet, Equation (4). |
| `break_point` | $x_B$, where the jet stops growing and shock cells take over, Equation (6). |
| `constant_efficiency` | $x_{CE}$, where the acoustical efficiency stops rising with pressure ratio, Equation (7). |
| `recovery` | $\alpha$, the recovery correction factor of Equation (5), which the other two are written in terms of. |

## stage_level_correction

```python
stage_level_correction(
    last_stage_level: float,
    n_stages: int | np.integer[Any],
    inlet_pressure_pa: float,
    stagnation_pressure_pa: float,
) -> float
```

Equation (31): what the stages before the last one add.

$$
L_{pi} = L_{pi,n} + \frac{1}{(n-1)^{0.125}}\,10 \lg\frac{p_1}{p_n}
$$

Clause 5 is run on the last stage alone, and this puts the others back.
The exponent is small, so the correction barely notices how many stages
there are: two stages and eight differ by 26 % of a term that is itself
only a few decibels.

**Parameters**

| Name | Description |
| :--- | :--- |
| `last_stage_level` | $L_{pi,n}$ of Equation (18) computed on the last stage, in dB. |
| `n_stages` | $n$, the number of throttling stages, at least two. |
| `inlet_pressure_pa` | $p_1$ at the valve inlet, in Pa. |
| `stagnation_pressure_pa` | $p_n$ at the last stage, in Pa. |

**Returns:** $L_{pi}$ for the whole trim, in dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the stage count is below two, or a pressure is not positive and finite, or the stagnation pressure exceeds the inlet. |
| TypeError | if `inlet_pressure_pa`, `last_stage_level` or `stagnation_pressure_pa` is not a single number, or `n_stages` is a flag, a text or an array where a count goes. |

## STANDARD_ATMOSPHERE_PA

*Constant* (`float`).

```python
STANDARD_ATMOSPHERE_PA = 101325.0
```

## STRUCTURAL_LOSS_REFERENCE_HZ

*Constant* (`float`).

```python
STRUCTURAL_LOSS_REFERENCE_HZ = 1.0
```

## VALVE_ACOUSTIC_STYLES

*Constant* (`mapping`).

```python
VALVE_ACOUSTIC_STYLES = {'globe parabolic plug': (-4.2, 0.19), 'globe V-port plug': (-4.2, 0.19), 'globe ported cage': (-3.8, 0.2), 'globe multihole to open': (-4.8, 0.2), 'globe multihole to close': (-4.4, 0.2), 'butterfly eccentric': (-4.2, 0.3), 'butterfly swing-through': (-4.2, 0.3), 'butterfly fluted vane': (-4.2, 0.3), 'butterfly 60 deg flat disk': (-4.2, 0.3), 'eccentric rotary plug': (-3.6, 0.3), 'segmented ball 90 deg': (-3.6, 0.3), 'drilled hole plate': (-4.8, 0.2), 'expander': (-3.0, 0.2)}
```

## valve_aerodynamic_noise

```python
valve_aerodynamic_noise(
    stream: GasStream,
    valve: ValveTrim,
    pipe: DownstreamPipe,
    *,
    expander: Expander | None = None,
) -> AerodynamicValveNoise
```

The whole of Clause 5, from the operating point to the level at 1 m.

The chain is Clause 5.7's own flow chart: the pressure ratios of 5.1 and
5.2, the geometry of 5.3, the regime-dependent stream power and
acoustical efficiency of 5.4, then the pipe transmission loss of 5.5 and
the external level of 5.6, which are common to every regime.

**Parameters**

| Name | Description |
| :--- | :--- |
| `stream` | The gas and the operating point, a [`GasStream`](/reference/api/noise_control/valves/#gasstream). |
| `valve` | The valve at the travel being examined, a [`ValveTrim`](/reference/api/noise_control/valves/#valvetrim). |
| `pipe` | The downstream pipe and what surrounds it, a [`DownstreamPipe`](/reference/api/noise_control/valves/#downstreampipe). |
| `expander` | The transition piece downstream of the valve. Give one when the Mach number at the valve outlet or in the pipe has passed its limit, 0.3 for a standard trim and 0.2 for a noise-reducing one (`trim_type` of `valve`), which is where the table of Clause 1 goes on to Clause 7. The flow leaving the outlet is then a second source, and Equation (43) adds it to the trim inside the pipe: the `band_internal_level` of the result is the sum of the two, and the transmission loss and the external level follow from that sum. |

**Returns:** An [`AerodynamicValveNoise`](/reference/api/noise_control/valves/#aerodynamicvalvenoise) carrying every printed intermediate as well as the level at 1 m.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a value is outside the range its equation is written for. |

**Warns**

| Warning | When |
| :--- | :--- |
| ValveNoiseWarning | If the valve outlet or the downstream pipe runs past the Mach number Clause 1 holds it to: 0.3 or 0.2 for both, by the `trim_type`, and with an `expander` 1.0 at the outlet and 0.8 in the pipe. |

## valve_style_modifier

```python
valve_style_modifier(
    passage_area: float,
    wetted_perimeter: float,
    n_passages: int | np.integer[Any],
) -> float
```

The valve style modifier of Equations (8a) to (8c).

$$
d_H = \frac{4A}{l_w}, \qquad d_o = \sqrt{\frac{4 N_o A}{\pi}}, \qquad F_d = \frac{d_H}{d_o}
$$

$F_d$ compares the hydraulic diameter of one flow passage with the
diameter of the single circular orifice that would pass the same total
area. A cage full of small holes has a small $F_d$ and a small jet;
a single large port has $F_d$ near one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `passage_area` | $A$, the area of a single flow passage, in m². |
| `wetted_perimeter` | $l_w$ of that passage, in m. |
| `n_passages` | $N_o$, the number of independent flow passages. |

**Returns:** $F_d$, dimensionless.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If an argument is not positive and finite, or if the passage count is not a whole number. |
| TypeError | if `passage_area` or `wetted_perimeter` is not a single number, or `n_passages` is a flag, a text or an array where a count goes. |

## ValveNoiseWarning

A valve read outside the conditions its part of IEC 60534-8 prints for it.

Emitted when the outlet of a valve on a gas line or the pipe after it runs
past the Mach number Clause 1 of IEC 60534-8-3 holds the trim to, or, where
an expander is given, the one it holds Clause 7 to; when the stages of a
multistage trim on a liquid line miss the series law of Clause 6 of
IEC 60534-8-4, and when a valve on a liquid line lies outside the
conditions Clause 1 of that part states its accuracy for: an inlet
pressure over 15 bar, or a differential pressure ratio within 0.1 of a
calculated $x_{Fz}$. The number is still returned.

## ValveTrim

```python
ValveTrim(
    *,
    flow_coefficient: float,
    style_modifier: float,
    pressure_recovery: float,
    outlet_diameter_m: float,
    efficiency_correction: float,
    strouhal_number: float,
    coefficient: Literal['Cv', 'Kv'] = 'Cv',
    trim_type: Literal['standard', 'noise_reducing'] = 'standard',
)
```

The valve, at the travel being examined.

Every field is a manufacturer's datum except `efficiency_correction`
and `strouhal_number`, which Table 4 prints as typical values for a
valve style and NOTE 1 to that table calls typical only.

**Attributes**

| Name | Description |
| :--- | :--- |
| `flow_coefficient` | $C$. |
| `style_modifier` | $F_d$, from [`valve_style_modifier`](/reference/api/noise_control/valves/#valve_style_modifier). |
| `pressure_recovery` | $F_L$, or $F_{LP}/F_p$ with attached fittings. |
| `outlet_diameter_m` | $D$ of the valve outlet, in m. |
| `efficiency_correction` | $A_\eta$ from Table 4. |
| `strouhal_number` | $St_p$ from Table 4. |
| `coefficient` | Which flow coefficient `flow_coefficient` is, `"Cv"` or `"Kv"`, which selects $N_{14}$ from Table 1. |
| `trim_type` | `"standard"` for the trims of Clause 5 or `"noise_reducing"` for those of Clause 6: many flow passages, more than one stage, or both. It selects the Mach number the valve outlet and the downstream pipe are held to, 0.3 or 0.2 (Clause 1), and changes no level. Nothing else in the record tells the two apart, so a trim of Clause 6 left at the default is held to 0.3. |
