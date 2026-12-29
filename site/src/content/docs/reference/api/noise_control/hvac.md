---
title: "noise_control.hvac"
description: "HVAC duct acoustics: fan power, duct losses, plenums and flow-generated noise."
sidebar:
  label: "hvac"
---

HVAC duct acoustics: fan power, duct losses, plenums and flow-generated noise.

A ventilation duct network attenuates fan noise through several mechanisms
that add up along the path, and it *regenerates* noise wherever the airflow is
disturbed. This module gathers the element models that a duct-borne noise
calculation needs, from two engineering references that are kept side by side
rather than merged, with the German guideline VDI 2081 beside them as a third
model where it gives one:

* **Bies, Hansen & Howard**, *Engineering Noise Control* 5th ed., Chapter 8,
  for the **duct end reflection** (§8.13, Table 8.14), the **bends/elbows**
  (§8.11, Table 8.11), the **plenum chambers** (§8.17, Wells' method) and the
  **flow-generated (self) noise** of straight ducts and bends (§8.15).
* **Long**, *Architectural Acoustics* 2nd ed., Chapters 8, 13 and 14, for the
  **fan sound power** from the operating point (Eq. 13.1 with the ASHRAE
  Tables 13.5-13.7), the **straight-duct attenuation** of unlined and lined
  rectangular and circular ducts (Eqs. 14.9-14.13 with Tables 14.1-14.3, the
  Reynolds regressions), the **lined flexible duct** insertion loss
  (Table 14.4), the **branch split loss** (Eq. 14.17), the closed-form **end
  reflection** (Eqs. 14.14-14.16), the **silencer self-noise** (Eq. 14.31 with
  Table 14.8) and the **room effect** (Eq. 8.85) that turns the sound power
  arriving at the terminal device into a sound pressure level in the room.
* **VDI 2081** Part 1 for the German **fan model** (Section 4.3), the
  **flow noise** of straight ducts and bends (Section 5.2), the straight-duct,
  bend, branch and end-reflection **reductions** (Tables 5 and 7, Equation
  (35), Figure 28) and the silencer self-noise (Section 7.2.4.2), each
  selected with `model="vdi2081"` (`method="vdi2081"` for the end
  reflection); and Part 2 for the **octave limits** an A-weighted room
  requirement sets, read through the spectral assessment curve
  [`SPECTRAL_CORRECTION`](/reference/api/noise_control/hvac/#spectral_correction).

Both references trace back to the same ASHRAE data for the elbows: Bies
Table 8.11 is indexed by $W / \lambda$ and Long Tables 14.5-14.7 by the
frequency-width product `f w` (kHz times inches), and the two indexings agree
band by band ($W / \lambda = 0.074 f w$), so [`elbow_insertion_loss`](/reference/api/noise_control/hvac/#elbow_insertion_loss)
serves both. Where they genuinely differ (the end reflection, tabulated by
Bies and given in closed form by Long), both are selectable
(`method="bies"` or `method="long"`) and neither replaces the other.

[`phonometry.noise_control.duct_path`](/reference/api/noise_control/duct-path/#duct_path) chains these elements into the
end-to-end fan-to-room calculation.

:::note
Bies 5th ed. gives the duct end reflection only as the ASHRAE Table 8.14
look-up (there is no closed form in this edition); this module reproduces
that table and interpolates it. Rectangular ducts use the equivalent
diameter $D = \sqrt{4S/\pi}$.
:::

:::caution
Long's worked duct-borne sheet (Table 14.9) was produced by a commercial
computer program, not by hand from the tables printed alongside it, and
several of its element rows do **not** follow from the book's own data.
The functions here implement the *printed* equations and tables (Eq. 13.1
with its pressure term put right, see [`fan_sound_power`](/reference/api/noise_control/hvac/#fan_sound_power)), so they
reproduce some rows of that sheet and not others. Verified band by band:

* `split_loss` reproduces the 25 per cent split row (-6 dB) exactly, and
  [`elbow_insertion_loss`](/reference/api/noise_control/hvac/#elbow_insertion_loss) reproduces the unlined-elbow row exactly
  when the elbow is read as round (Table 14.7) at $w = 24$ in;
* [`lined_rectangular_duct_attenuation`](/reference/api/noise_control/hvac/#lined_rectangular_duct_attenuation) with `include_unlined=True`
  reproduces the whole 18 x 12 in run (3/3/5/11/25/22/16/13 dB) and the
  36 x 24 in run at 250 Hz, 500 Hz and 8 kHz, and is 1-2 dB low in the
  other bands of that one;
* the fan row (90/86/82/79/77/75/71/61 dB) is **not** reproducible from
  Eq. 13.1 with the Table 13.5 forward-curved constants, which give
  102/102/92/87/85/80/75/70 dB at the same duty for intake and discharge
  together, 3 dB less for one of the two; the printed spectrum is not
  a level shift of the tabulated one, so it comes from other data;
* the flexible-duct row (14/14/16/15/17/22/16/13 dB) is **not** the
  Table 14.4 entry for 12 in by 6 ft (3/5/10/15/17/16/9 dB);
* [`diffuser_sound_power`](/reference/api/noise_control/hvac/#diffuser_sound_power) reproduces the supply diffuser row
  (33/32/29/23/15/4/0/0 dB) to better than 1 dB in five of the six bands
  that carry it (+0.4/+0.4/+0.2/+0.7/+0.9 dB from 63 Hz to 1 kHz) and to
  1.9 dB in the sixth (2 kHz), reading the device as a 24 x 24 in
  rectangular diffuser;
* the silencer and grille rows are manufacturer data, which is what a
  real sheet uses and what [`DuctElement`](/reference/api/noise_control/duct-path/#ductelement) accepts.

The cascade arithmetic of that sheet is reproduced exactly (see the
duct-path tests, which feed it its own printed element rows), and the
sheet's own internal rounding is 1 dB.
:::

> Auto-generated from the source docstrings by `scripts/generate_api_docs.py` (`make api-docs`). Do not edit by hand.

## air_terminal_damper_correction

```python
air_terminal_damper_correction(
    pressure_ratio: float,
    *,
    location: Literal['diffuser_neck', 'plenum_inlet', 'supply_duct'] = 'diffuser_neck',
) -> float
```

Level to add to a diffuser sound rating for a throttled volume damper.

ASHRAE (2019) *HVAC Applications Handbook* Chapter 49, Table 10. A balancing
damper throttled in the neck of a diffuser turns the pressure it drops into
noise right at the outlet, where the room hears it: at a damper pressure
ratio of 3 the published penalty is 15 dB in the neck, 5 dB in the inlet
plenum and 2 dB when the damper sits at least 1.5 m back in the supply duct.
That ordering is the whole design rule: throttle far from the outlet, or
balance the system with duct sizing instead.

The table is interpolated linearly between its tabulated pressure ratios
(1.5 to 6) and held flat outside them, with an [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning): a
ratio under 1.5 is charged the whole penalty of 1.5, 5 dB in the neck of an
open damper, and a ratio over 6 only that of 6, less than it adds.

**Parameters**

| Name | Description |
| :--- | :--- |
| `pressure_ratio` | Damper pressure ratio, the total pressure drop across the damper divided by the pressure drop of the outlet itself (1.5 to 6 tabulated). |
| `location` | Where the damper sits: `"diffuser_neck"` (in the neck of a linear diffuser), `"plenum_inlet"` (in the inlet of the plenum of a linear diffuser) or `"supply_duct"` (in the supply duct at least 1.5 m from the inlet plenum). |

**Returns:** The level to add to the diffuser's rated sound power, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `pressure_ratio` is not positive or `location` is unknown. |
| TypeError | if `location` is not a text, or `pressure_ratio` is not a single number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `pressure_ratio` is outside the table. |

## air_terminal_velocity_limit

```python
air_terminal_velocity_limit(
    design_criterion: float,
    *,
    opening: Literal['supply', 'return'] = 'supply',
) -> float
```

Maximum recommended neck velocity of a diffuser or register.

ASHRAE (2019) *HVAC Applications Handbook* Chapter 49, Table 9: the "free"
opening airflow velocity not to be exceeded if the room is to reach a given
design `RC(N)`, for use when no sound data is available for the selected
device. It is a screening check, not a spectrum: the sound power of a real
grille, register or diffuser comes from manufacturer data measured to
ASHRAE Standard 70, and [`diffuser_sound_power`](/reference/api/noise_control/hvac/#diffuser_sound_power) estimates it when that
data is not to hand. Several devices in the same room, or a damper
throttled in the neck, raise the level further and the allowable velocity
has to be reduced accordingly.

**Parameters**

| Name | Description |
| :--- | :--- |
| `design_criterion` | Design `RC(N)` of the room; one of 25, 30, 35, 40 or 45. |
| `opening` | `"supply"` (supply air outlet) or `"return"` (return air opening). |

**Returns:** The maximum recommended neck velocity, m/s.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the design criterion is not tabulated. |
| TypeError | if `opening` is not a text, or `design_criterion` is not a single number. |

## blade_passing_frequency

```python
blade_passing_frequency(
    rotational_speed_rpm: float,
    n_blades: int | np.integer[Any],
) -> float
```

Blade passing frequency (Long Eq. 13.4).

$f_{bp} = \mathrm{rpm} \times \mathrm{blades} / 60$.

**Parameters**

| Name | Description |
| :--- | :--- |
| `rotational_speed_rpm` | Fan speed, revolutions per minute. |
| `n_blades` | Number of impeller blades. |

**Returns:** The blade passing frequency, Hz.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `n_blades` is not a whole number from 1, or the speed is not positive. |
| TypeError | if `rotational_speed_rpm` is not a single number, or `n_blades` is a flag, a text or an array where a count goes. |

## diffuser_sound_power

```python
diffuser_sound_power(
    frequencies: NumericArrayLike | None,
    face_area: float,
    volume_flow: float,
    pressure_drop_pa: float,
    *,
    shape: Literal['rectangular', 'round'] = 'rectangular',
    n_devices: int | np.integer[Any] = 1,
) -> HVACSpectrumResult
```

Regenerated (self) noise of a grille, register or diffuser.

Reynolds's estimate as Long Eqs. 13.27 to 13.33, for when the
manufacturer's ASHRAE Standard 70 data is not to hand. The overall sound
power level is Eq. 13.27:

$$
L_W = 10 \log_{10} S_\mathrm{G} + 30 \log_{10} \xi + 60 \log_{10} U_\mathrm{G} - 31.3
$$

with `S_\mathrm{G}` the face area of the device (ft2),
$U_\mathrm{G} = Q / (60 S_\mathrm{G})$ the approach velocity (ft/s) and
$\xi = 334.9\, dP / (\rho_0 U_\mathrm{G}^2)$ the normalised pressure-drop
coefficient of Eq. 13.28 (`dP` in inches of water gauge,
$\rho_0 = 0.075$ lb/ft3); this function takes and returns SI and
converts internally.

The octave-band spectrum follows from Eq. 13.29,
$L_{W,\mathrm{oct}} = L_W + C_\mathrm{D}$, with the shape functions of Eqs. 13.30
and 13.31:

$$
C_\mathrm{D} = -5.82 - 0.15 A - 1.13 A^2 \qquad \text{(round)}
$$

$$
C_\mathrm{D} = -11.82 - 0.15 A - 1.13 A^2 \qquad \text{(rectangular, including slot)}
$$

normalised to the peak frequency $f_P = 48.8 U_\mathrm{G}$ of Eq. 13.32,
where $A = N_B(f_P) - N_B(f)$ is the distance in octaves from the
peak band (Eq. 13.33) counted on Long's band numbering, 0 at 32 Hz.

The sixth power of velocity in Eq. 13.27 is the design message: the level
rises about 18 dB for every doubling of the approach velocity, and for a
given air volume doubling the face area buys about 15 dB. Nothing
downstream can take that noise back out, because there is no ductwork
left, which is why the terminal device usually sets the room criterion in
the mid and high bands.

Several identical devices serving the same room add $10 \log_{10} n$,
which is what `n_devices` applies.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` uses the eight octave bands from 63 Hz to 8 kHz. |
| `face_area` | Cross-sectional face area `S_\mathrm{G}` of one device, m2. |
| `volume_flow` | Volume flow `Q` through one device, m3/s. |
| `pressure_drop_pa` | Static pressure drop `dP` across the device, Pa. |
| `shape` | `"rectangular"` (Eq. 13.31, includes slot diffusers) or `"round"` (Eq. 13.30). |
| `n_devices` | Number of identical devices `n` in the room. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the band sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a dimension is not positive, `n_devices` is not a whole number from 1 or `shape` is unknown. |
| TypeError | if `shape` is not a text, `face_area`, `pressure_drop_pa` or `volume_flow` is not a single number, or `n_devices` is a flag, a text or an array where a count goes, or `frequencies` holds a text or a value that is not a real number. |

## elbow_insertion_loss

```python
elbow_insertion_loss(
    frequencies: NumericArrayLike,
    width_m: float,
    *,
    bend_type: Literal['round', 'square'] = 'square',
    vanes: bool = False,
    lined: bool = False,
    speed_of_sound: float = 343.0,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
    lined_side: Literal['both', 'one'] = 'both',
) -> HVACSpectrumResult
```

Duct bend/elbow insertion loss per bend, by either method.

Indexed by the frequency-to-width ratio $W / \lambda$
($\lambda = c / f$).
Lined bends assume the lining extends at least three duct diameters up- and
downstream. Round bends are treated as unlined with no vanes.

`model="vdi2081"` reads Table 7 of VDI 2081 Part 1 Section 6.2, which is
printed once, for a 1250 mm side, and carried along the frequency axis for
every other size. The duct's limit frequency comes from Equation (33),
`c / (2 a)`, or Equation (34), `0.586 c / d`; the octave holding it
takes the place of the table's own 125 Hz column, and the whole row moves
with it. Below the shifted row the loss is nought, which is the guideline's
statement that a bend reflects nothing while only plane waves run.

The two methods index the same physics on the same ratio, but they do not
tabulate the same bends: Table 7 distinguishes lining before, after, or on
both sides of the corner, which the ASHRAE table does not, and `width_m` is
read there as the largest side of a rectangular duct or the bore of a round
one rather than as the width in the plane of the bend.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz (1-D array). |
| `width_m` | Duct width `W` in the plane of the bend, m. For `model="vdi2081"` it is the largest side of a rectangular duct, or the internal diameter of a round one. |
| `bend_type` | `"square"` or `"round"`. VDI 2081 reads a square bend as sharp-edged and a round one as radiused with `r <= 2 D`. |
| `vanes` | Turning vanes fitted (square bends only). |
| `lined` | Acoustically lined bend (square bends only). |
| `lined_side` | **VDI 2081 only.** `"both"` (default) for lining before and after the corner, or `"one"` for lining on one side of it, which Table 7 tabulates separately. Ignored unless `lined`. |
| `speed_of_sound` | Speed of sound `c`, m/s. |
| `model` | `"ashrae"` (default) or `"vdi2081"`. |

**Returns:** A [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the insertion loss, dB per bend.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `lined_side` or `model` is not a text, or `speed_of_sound` or `width_m` is not a single number, or `bend_type` is not a text, or `frequencies` holds a text or a value that is not a real number. |

## end_reflection_loss

```python
end_reflection_loss(
    frequencies: NumericArrayLike,
    diameter_m: float,
    *,
    termination: Literal['flush', 'room', 'wall', 'edge', 'corner', 'free'] = 'flush',
    method: Literal['vdi2081', 'bies', 'long'] = 'bies',
    speed_of_sound: float = 343.0,
    aspect_ratio: float = 1.0,
    max_reduction: float | None = 15.0,
) -> HVACSpectrumResult
```

Duct end reflection loss (Bies Table 8.14, ASHRAE; or Long's closed form).

The low-frequency reflection of sound back up a duct at its open
termination into a room. Two published methods are offered and neither
replaces the other:

* `method="bies"` (default) interpolates the ASHRAE look-up of Bies
  Table 8.14 over `log` diameter and `log` frequency, passing exactly
  through the tabulated `(diameter, octave band)` nodes. The table covers
  63 Hz to 2 kHz and 150 mm to 1830 mm and is held at its edges: below
  63 Hz or under 150 mm the loss returned is lower than the real one, by
  3.5 dB at 63 Hz for a 100 mm duct against the closed form, and past
  1830 mm or 2 kHz it is higher, by less than the edge value itself.
  [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) says when an edge has been held, except past
  1830 mm or 2 kHz where the edge is already 0 dB. A frequency within
  5 per cent of 63 Hz or of 2 kHz is read as that band, with no warning.
* `method="long"` evaluates Reynolds' closed form as given by Long
  (Eqs. 14.14-14.15), [`end_reflection_loss_closed_form`](/reference/api/noise_control/hvac/#end_reflection_loss_closed_form), which has no
  frequency or diameter range limit.

The two agree within a couple of decibels over the bands both cover.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz (1-D array). |
| `diameter_m` | Duct internal diameter `D`, m (use [`equivalent_diameter`](/reference/api/noise_control/hvac/#equivalent_diameter) for a rectangular duct of area `S`). |
| `termination` | `"flush"` (duct flush with a wall/ceiling) or `"free"` (free space / suspended in the room). |
| `method` | `"bies"` (Table 8.14 look-up), `"long"` (closed form) or `"vdi2081"` (VDI 2081 Part 1 Figure 28). |
| `aspect_ratio` | **VDI 2081 only.** Nozzle length over height `m` (default 1, a square opening), the longer side over the shorter. Figure 28 is drawn from 1 to 30; its term for the slot is in proportion to `m`, so past 30 it adds a loss at high frequency that no curve of the figure shows, and a ratio given upside down, under 1, gets less than a square opening does. |
| `max_reduction` | **VDI 2081 only.** Ceiling on the reduction, dB (default 15). Section 6.6 says the theoretical value is not reached because the duct walls radiate what the nozzle reflects, and the guideline's own worked example applies exactly this cap. `None` returns the uncapped closed form. |
| `speed_of_sound` | Speed of sound `c`, m/s (used by the closed form; the table is indexed by frequency directly). |

**Returns:** A [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the reflection loss, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `method` is not a text, or `aspect_ratio`, `diameter_m`, `max_reduction` or `speed_of_sound` is not a single number, or `termination` is not a text, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `method="bies"` holds the edge of Table 8.14, or `aspect_ratio` is outside the 1 to 30 of Figure 28. |

## end_reflection_loss_closed_form

```python
end_reflection_loss_closed_form(
    frequencies: NumericArrayLike,
    diameter_m: float,
    *,
    termination: Literal['flush', 'free'] = 'flush',
    speed_of_sound: float = 343.0,
) -> HVACSpectrumResult
```

Duct end reflection loss in closed form (Long Eqs. 14.14-14.15, Reynolds).

$R = 10 \log_{10}[1 + (c / (\pi f d))^{1.88}]$ for a duct terminated in
free space and $R = 10 \log_{10}[1 + (0.8 c / (\pi f d))^{1.88}]$ for one
terminated flush with
a wall, `d` being the duct diameter (use the equivalent diameter
[`equivalent_diameter`](/reference/api/noise_control/hvac/#equivalent_diameter) for a rectangular duct, Eq. 14.16). The
exponent 1.88 is Reynolds' empirical fit: the plane-wave area-change result
over-predicts at high frequency, where the sound leaves the duct as a beam
and never sees the expansion. This is the closed-form alternative to the
Bies/ASHRAE table look-up of [`end_reflection_loss`](/reference/api/noise_control/hvac/#end_reflection_loss); the two agree
within a couple of decibels over the bands where both are defined.

End-reflection loss does not occur when the duct terminates in a diffuser,
whose flare smooths the impedance transition into the room.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz (1-D array). |
| `diameter_m` | Duct internal diameter `d`, m. |
| `termination` | `"flush"` (flush with a wall or ceiling) or `"free"` (free space). |
| `speed_of_sound` | Speed of sound `c`, m/s. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the reflection loss, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `termination` is not a text, or `diameter_m` or `speed_of_sound` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

## equivalent_diameter

```python
equivalent_diameter(area: float) -> float
```

Equivalent duct diameter $d = \sqrt{4S/\pi}$ (Long Eq. 14.16).

**Parameters**

| Name | Description |
| :--- | :--- |
| `area` | Duct cross-sectional area `S`, m2. |

**Returns:** The equivalent diameter, m.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `area` is not a single number. |

## fan_casing_attenuation

```python
fan_casing_attenuation(
    frequencies: NumericArrayLike | None = None,
) -> HVACSpectrumResult
```

Fan-housing (casing) attenuation of the radiated power (Long Table 13.8).

Subtracted from the sound power level of [`fan_sound_power`](/reference/api/noise_control/hvac/#fan_sound_power) to
estimate what the fan radiates *through its housing* into the plant room
rather than into the duct. The values assume no separate enclosure and no
absorption inside the housing, but a silencer or a lining in the ductwork
close to the fan; at low frequency the vibrating casing radiates as much as
the unhoused fan would, hence the zeroes. Miller (1980) states them as
approximate: real values depend strongly on the gauge and construction of
the housing.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` (default) uses the eight octave bands from 63 Hz to 8 kHz. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the attenuation, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `frequencies` holds a text or a value that is not a real number. |

## fan_efficiency_correction

```python
fan_efficiency_correction(*, relative_efficiency_percent: float) -> float
```

Off-peak efficiency correction `C_EFF` (Long Table 13.6).

A fan running away from its peak static efficiency is noisier at the same
duty. The correction is a step function of the static efficiency expressed
as a percentage of the peak (Long Eq. 13.3): 90 per cent of peak and above
adds nothing, and anything below 50 per cent adds 16 dB. When the peak
efficiency is unknown Long recommends assuming 80 per cent, which lands in
the 6 dB step.

**Parameters**

| Name | Description |
| :--- | :--- |
| `relative_efficiency_percent` | **ASHRAE only.** Static efficiency as a **percentage** of the peak, in `(0, 100]`. A fraction is not accepted in disguise: the table is tabulated from 50 % up, so 0.8 would fall to its bottom row and return 16 dB where 80 % returns 6, ten decibels with nothing to say it happened. Below 50 % the caller is warned that the value is outside the span Table 13.6 tabulates. |

**Returns:** The correction `C_EFF`, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the efficiency is not in `(0, 100]`. |
| TypeError | if `relative_efficiency_percent` is not a single number. |

## fan_sound_power

```python
fan_sound_power(
    volume_flow: float,
    *,
    fan_static_pressure_pa: float,
    model: Literal['ashrae'] = ...,
    fan_type: Literal['airfoil_large', 'airfoil_small', 'forward_curved', 'radial_low', 'radial_medium', 'radial_high', 'vaneaxial_hub_low', 'vaneaxial_hub_medium', 'vaneaxial_hub_high', 'tubeaxial_large', 'tubeaxial_small', 'propeller'] = ...,
    relative_efficiency_percent: float = ...,
    blade_frequency: float | None = ...,
    frequencies: NumericArrayLike | None = ...,
) -> HVACSpectrumResult

fan_sound_power(
    volume_flow: float,
    *,
    model: Literal['vdi2081'],
    fan_total_pressure_pa: float,
    assembly: Literal['rr', 't', 'am'],
    fan_speed_rpm: float,
    specific_sound_power_level: float | None = ...,
    n_blades: int | np.integer[Any] | None = ...,
    relative_flow: float = ...,
    frequencies: NumericArrayLike | None = ...,
) -> HVACSpectrumResult
```

Octave-band fan sound power from the operating point, by either method.

Two schools of calculation answer the same question and do not agree on
how. `model="ashrae"` (the default) is the scaling law below;
`model="vdi2081"` is the German method, described after it. Each takes
the arguments its own standard is written on, so neither can be handed the
other's: the ASHRAE law scales the **static** pressure, VDI 2081 the
**total** pressure rise, and confusing them is worth 20 log of the ratio.
They do not return the level of the same power either: the ASHRAE one is
the total of intake and discharge and the VDI 2081 one, `L_W4`, is the
discharge duct alone. Subtract 3 dB from the first before comparing the
two or starting a path from it.

The ASHRAE (1987) scaling law, originally due to Beranek and published by
Graham (1975):

$$
L_W = K_\mathrm{F} + 10 \log_{10}(Q_\mathrm{F} / Q_\mathrm{REF}) + 20 \log_{10}(P_\mathrm{F} / P_\mathrm{REF}) + C_{EFF} + C_{BFI}
$$

with the spectral constant `K_\mathrm{F}` of Long Table 13.5 (one row per fan
type), the off-peak efficiency correction `C_EFF` of Table 13.6
([`fan_efficiency_correction`](/reference/api/noise_control/hvac/#fan_efficiency_correction)) and the blade frequency increment
`C_BFI` of Table 13.7, added to the single octave band that contains the
blade passing frequency. In SI the reference volume flow is
$Q_\mathrm{REF} = 0.472$ L/s and the reference pressure
$P_\mathrm{REF} = 249$ Pa, so the two logarithmic terms take the same
values as the foot-pound form in cfm and inches of water gauge.

Long prints the pressure term of Eq. 13.1 (p. 504) as 10 log, and it is
20 log: Harris (*Manual de medidas acústicas y control del ruido*, 3e, 1995)
prints the same constants on another reference in Table 41.1 (p. 41.6) and
20 log in Eq. (41.2) (p. 41.21). UFC 3-450-01 (2022), Equation B-5, prints
20 log too, over constants for one side of the fan (its Table B-13 adds
3 dB for the total). The errata register has the entry.

The heading of Harris's Table 41.1 also sets a floor that Long does not
print: a total pressure under 125 Pa is taken as 125 Pa. This function
applies no floor, so for a fan that works below it (a propeller fan, say)
the level comes out under his, by 8 dB at 50 Pa.

The law assumes ideal inlet and outlet flow conditions and gives the
**total** power of the fan, intake and discharge together, as the title of
Table 13.5 says. Each of the two radiates half: subtract 3 dB for the power
into the supply duct or into the return duct alone (Harris, p. 41.21).
Manufacturer data measured to AMCA 300 should be
preferred wherever it exists: this model is the early-design fallback, and
ASHRAE's own current guidance (2019 *HVAC Applications Handbook*, Ch. 49)
is that a fan's sound power "is best obtained from manufacturers' test data"
to AMCA Standard 300 or ASHRAE Standard 68. Long's worked sheet (Table 14.9)
prints a forward-curved row that this equation does not reproduce; see the
module warning.

**VDI 2081 Part 1:2001-07, Section 4.3.** The German method describes a fan
by its assembly type rather than by a per-type band table:

$$
L_{W4} = L_\mathrm{WSM} + 10 \log_{10} \dot{V} + 20 \log_{10} \Delta p_\mathrm{t}
$$

$$
\Delta L_{W,\mathrm{oct}} = -5 - 5 \left( \log_{10} St + c_3 \right)^{2}, \qquad St = f \, 60 / (\pi n)
$$

Equation (13) and Equation (15). `L_W4` is the power radiated into the
discharge duct alone (Section 4.1); the intake duct takes about the same,
`L_W3` (Section 4.3.3), so a path starts from it as it is. The factor 20
on the pressure is the
general $5(\gamma - 1)$ of Equation (11) with the Mach number
exponent taken as 5, which Section 4.3.2 does for every ventilation fan.
The Strouhal number carries no diameter: it cancels between the tip speed
and the impeller circumference, so the impeller size a nomogram gives is
not an input here. Section 4.3.3 sets the specific level and the spectral
parameter for each of the three assemblies of VDI 3731 Part 2, and
Figures 13 and 14 add a cubic allowance for running away from the best
duty point, worth 0.1 dB at the optimum itself.

**Parameters**

| Name | Description |
| :--- | :--- |
| `volume_flow` | Volume flow through the fan `Q_\mathrm{F}`, m3/s. |
| `fan_static_pressure_pa` | **ASHRAE only.** Fan static pressure `P_\mathrm{F}`, in **pascals gauge**. This is the pressure rise the fan produces across itself, not an ambient pressure, and it shares neither the unit nor the datum of the `static_pressure_kpa` the ISO 3740 family takes in kilopascals absolute. No plausibility guard can separate the two: 101 325 Pa is a legitimate duty for a panel or propeller fan, so the name is what keeps them apart. |
| `fan_type` | **ASHRAE only.** One of `"airfoil_large"` / `"airfoil_small"` (backward-curved or backward-inclined centrifugal wheels above and below 36 in diameter), `"forward_curved"`, `"radial_low"` / `"radial_medium"` / `"radial_high"` (radial blades by total pressure), `"vaneaxial_hub_low"` / `"vaneaxial_hub_medium"` / `"vaneaxial_hub_high"` (hub ratios 0.3-0.4, 0.4-0.6 and 0.6-0.8), `"tubeaxial_large"` / `"tubeaxial_small"` (above and below 40 in wheel diameter) or `"propeller"`. |
| `relative_efficiency_percent` | Static efficiency as a **percentage** of the peak (default 80, Long's recommendation when the peak is unknown). Table 13.6 is tabulated from 50 % up, so a fraction such as 0.8 falls through to the table's bottom row and returns its worst-case 16 dB correction instead of the 6 dB that 80 % earns. That is what [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) says when it fires below the floor. |
| `blade_frequency` | **ASHRAE only.** Blade passing frequency `f_bp`, Hz (from [`blade_passing_frequency`](/reference/api/noise_control/hvac/#blade_passing_frequency)). `None` (default) places the increment in the octave band Table 13.7 tabulates for the fan type. |
| `model` | `"ashrae"` (default) or `"vdi2081"`. |
| `fan_total_pressure_pa` | **VDI 2081 only.** Total pressure rise `\Delta p_\mathrm{t}` across the fan, Pa. Not the static pressure of the ASHRAE law: the total pressure carries the dynamic head as well. |
| `assembly` | **VDI 2081 only.** `"rr"` (radial, rearwards curved blades), `"t"` (cylindrical rotor, forwards curved blades) or `"am"` (axial with a downstream diffuser). |
| `fan_speed_rpm` | **VDI 2081 only.** Impeller speed `n`, min^-1. |
| `specific_sound_power_level` | **VDI 2081 only.** The specific sound power level `L_\mathrm{WSM}`, dB. `None` (default) takes the representative value of the assembly, 34, 36 or 42 dB. Section 4.3.3 says a fan can sit up to 7 dB above its assembly average at the optimum duty point, so a manufacturer's own value belongs here. |
| `n_blades` | **VDI 2081 only.** Number of impeller blades `z`, which places the blade-frequency allowance of Section 4.3.4 in the octave holding `n z / 60`. `None` (default) omits it. The allowance is nought for assemblies RR and T built to the state of the art and 4 dB for AM. |
| `relative_flow` | **VDI 2081 only.** Duty as a fraction of the best efficiency point, `\dot{V} / \dot{V}_\mathrm{opt}` (default 1). Figures 13 and 14 are drawn from 0.5 to 1.5; outside it the cubic runs on by itself and reaches 16 dB (RR and AM) or 21 dB (T) at twice the best flow. |
| `frequencies` | Octave-band centres, Hz; `None` (default) uses the eight octave bands from 63 Hz to 8 kHz. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the band sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `assembly`, `fan_type` or `model` is not a text, or `blade_frequency`, `fan_speed_rpm`, `fan_static_pressure_pa`, `fan_total_pressure_pa`, `n_blades`, `relative_flow`, `specific_sound_power_level` or `volume_flow` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `relative_efficiency_percent` is below the 50 % Table 13.6 is tabulated from, or `relative_flow` is outside the 0.5 to 1.5 of Figures 13 and 14. |

## flexible_duct_insertion_loss

```python
flexible_duct_insertion_loss(
    frequencies: NumericArrayLike | None,
    diameter_m: float,
    length: float,
) -> HVACSpectrumResult
```

Insertion loss of a lined round flexible duct (Long Table 14.4, ASHRAE 1995).

The last run of a supply branch is usually flexible duct: a fabric liner
inside a lightweight fibreglass fill inside a plastic membrane. Its
published insertion loss is remarkably high, 2 to 3 dB per foot in the mid
bands, partly because the test replaces a length of sheet-metal duct and so
credits the flexible duct's breakout as well as its dissipation. That same
property makes a serpentine run of flexible duct in an attic or a joist
space work as an improvised breakout silencer. The table is interpolated
linearly over length and over log diameter; it stops at 4 kHz, so no 8 kHz
value is returned.

The table is held at its edges, and [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) says when it has
been. A run under 0.9 m returns the loss of 0.9 m, which is too much: 8 dB
at 500 Hz for a 0.3 m stub that would earn 2.7 dB in proportion to its
length. A run over 3.7 m returns the loss of 3.7 m, which is too little. A
duct wider than 406 mm returns the loss of 406 mm, and the table falls with
the diameter there. A duct under 100 mm returns the loss of 100 mm, which
may stand on either side of its own: from 127 mm to 100 mm at 1.8 m the
table falls by 1 dB at 63 Hz and 250 Hz and rises by 1 dB at 4 kHz. ASHRAE recommends runs of 0.9 m to 1.8 m (*HVAC
Applications Handbook*, 2019, Chapter 49, printed p. 49.23).

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz, within 63 Hz to 4 kHz; `None` uses all seven tabulated bands. |
| `diameter_m` | Internal diameter, m (100 mm to 406 mm tabulated). |
| `length` | Duct run length, m (0.9 m to 3.7 m tabulated). |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the insertion loss, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `diameter_m` or `length` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If the diameter or the length is outside the table. |

## flow_noise_bend

```python
flow_noise_bend(
    frequencies: NumericArrayLike,
    flow_velocity: float,
    area: float,
    height_m: float,
    *,
    density: float = 1.206,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
    branch_diameter_m: float | None = None,
    approach_velocity: float | None = None,
    rounding_ratio: float | None = None,
) -> HVACSpectrumResult
```

Flow-generated octave-band sound power of a bend or junction, by either method.

$$
L_{W\mathrm{B}} = L_{W\mathrm{s}} - 10 \log_{10}(1 + 0.165 N_\mathrm{s}^2) + 30 \log_{10}(U) - 103
$$

$$
L_{W\mathrm{s}} = 30 \log_{10}(U) + 10 \log_{10}(S) + 10 \log_{10}(\rho) + 117
$$

with the stream power level $L_{W\mathrm{s}}$ (Bies Eq. (8.252)) and the
Strouhal number $N_\mathrm{s} = f H / U$ (`H` the duct
height in the plane of the bend). The radiated sound power grows as the
sixth power of the stream speed at low `N_\mathrm{s}` (the inner-corner drag
dipole) and the eighth power at high `N_\mathrm{s}` (the outer-corner shear
quadrupole); equivalently, the *efficiency* referenced to the stream power
grows as $U^3$ and $U^5$ respectively.

`model="vdi2081"` is Equation (18) of VDI 2081 Part 1 Section 5.2.2,
which covers a junction and a bend with one law:

$$
L_W = L_W^{*} + 10 \log_{10} \Delta f + 30 \log_{10} d_\mathrm{a} + 50 \log_{10} v_\mathrm{a} + K
$$

with the normalised level of Figure 17,
$L_W^{*} = 12 - 21.5 (\lg St)^{1.268} + (32 + 13 \lg St) \lg (v_\mathrm{h}/v_\mathrm{a})$, the rounding correction of Figure 18,
$K = 13.9 (3.43 - \lg St)(0.15 - r/d_\mathrm{a})$, and
$St = f d_\mathrm{a} / v_\mathrm{a}$. A bend is the same law with
the two velocities equal, which sends the second term of $L_W^{*}$
and the velocity ratio to nought.

Both figures state that they hold only for $St > 1$, so a band below
that returns negative infinity, the level of no contribution at all, rather
than an extrapolation: the fit turns over there and its fractional power of
$\lg St$ is not real below one.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centre frequencies `f`, Hz (1-D array). |
| `flow_velocity` | Mean flow speed `U`, m/s. |
| `area` | Duct cross-sectional area `S`, m2. |
| `height_m` | Duct height `H` in the plane of the bend, m. |
| `density` | Air density `rho`, kg/m3. |
| `model` | `"ashrae"` (default, Bies) or `"vdi2081"`. |
| `branch_diameter_m` | **VDI 2081 only.** Diameter of the branch duct `d_a`, m; for a bend, the duct's own diameter. |
| `approach_velocity` | **VDI 2081 only.** Flow speed in the main duct ahead of the junction `v_h`, m/s. `None` (default) takes it equal to `flow_velocity`, which is the bend case. The curves of Figure 17 run from `v_h / v_a` = 0.8 to 5. |
| `rounding_ratio` | **VDI 2081 only.** Rounding radius over branch diameter `r / d_a`, which applies the correction of Figure 18. `None` (default) leaves it out altogether, which is how the guideline's own worked example treats a bend: Figure 18 is drawn for the rounding of a **junction**, and its curves all cross zero at `r / d_a = 0.15`, so passing 0 asks for a sharp-cornered junction and is worth over 6 dB rather than nothing. Figure 18 is drawn from 0 to 0.20; past it the correction goes on falling in a straight line, and at 0.5 it takes 10 to 13 dB more off the bands from 63 Hz to 250 Hz of a 160 mm branch at 4 m/s than at 0.20. |

**Returns:** A [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the band sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `model` is not a text, or `area`, `branch_diameter_m`, `density`, `flow_velocity`, `height_m` or `rounding_ratio` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `model="vdi2081"` is read at a velocity ratio outside the 0.8 to 5 of Figure 17 or a `rounding_ratio` outside the 0 to 0.20 of Figure 18. |

## flow_noise_straight_duct

```python
flow_noise_straight_duct(
    frequencies: NumericArrayLike,
    flow_velocity: float,
    area: float,
) -> HVACSpectrumResult
```

Flow-generated octave-band sound power of a straight duct (VDI 2081-1, 5.2.1).

$$
L_{W\mathrm{B}} = \underbrace{7 + 50 \log_{10}(v) + 10 \log_{10}(S)}_{(16)} \underbrace{- 2 - 26 \log_{10}(1.14 + 0.02 f_\mathrm{m} / v)}_{\text{Figure 16}}
$$

in dB re 1e-12 W, for airflow speed `v` in a duct of area `S`. The two
halves come from two places on the same page of VDI 2081 Part 1: Equation
(16) is the overall level, and the level difference
$\Delta L_W = L_{W\mathrm{Okt}} - L_W$ is printed inside Figure 16,
whose abscissa is $f_\mathrm{m}/v$. Bies, Hansen & Howard 5e
Eq. (8.251) prints the two as one line and credits the same guideline.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centre frequencies `f_m`, Hz (1-D array). |
| `flow_velocity` | Mean flow speed `v` in the duct, m/s. |
| `area` | Duct cross-sectional area `S`, m2. |

**Returns:** A [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the band sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `area` or `flow_velocity` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

## flow_noise_straight_duct_overall

```python
flow_noise_straight_duct_overall(
    flow_velocity: float,
    area: float,
    *,
    weighting: Literal['Z', 'A'] = 'Z',
) -> float
```

Overall flow-noise sound power of a straight duct (VDI 2081 Part 1, 5.2.1).

$$
L_W = 7 + 50 \log_{10}(v) + 10 \log_{10}(S)
$$

$$
L_{WA} = -25 + 70 \log_{10}(v) + 10 \log_{10}(S)
$$

Equations (16) and (17): the unweighted overall level and the A-weighted
one, in dB re 1e-12 W, for a mean flow speed `v` in a duct of section
`S`. Neither depends on how long the run is, only on how fast the air
moves through how large a section, and the fifth power of the speed in the
unweighted form is why halving the duct velocity is worth fifteen decibels.

The two are not one number weighted: fifty times the logarithm is a fifth
power of the speed, and seventy is a seventh, because raising the speed
also moves the spectrum up into the part of the curve the weighting stops
attenuating. Faster air is worse than the unweighted number says.

[`flow_noise_straight_duct`](/reference/api/noise_control/hvac/#flow_noise_straight_duct) is this level with the relative spectrum
of Figure 16 on it. The band levels do not sum back here, and not by a
fixed amount either: the difference the figure prints tends to
$-2 - 26 \lg 1.14 = -2.5$ dB as $f_\mathrm{m}/v$ falls, so
the energy sum grows with however many octaves are taken. Over the range
the figure is drawn for it lands within half a decibel of this number, and
outside it the sum means nothing.

**Parameters**

| Name | Description |
| :--- | :--- |
| `flow_velocity` | Mean flow speed `v` in the duct, m/s. |
| `area` | Duct cross-sectional area `S`, m2. |
| `weighting` | `"Z"` (default) for Equation (16) or `"A"` for Equation (17). |

**Returns:** The overall sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the speed or the area is not positive, or the weighting is neither of the two the guideline prints. |
| TypeError | if `weighting` is not a text, or `area` or `flow_velocity` is not a single number. |

## HVACSpectrumResult

```python
HVACSpectrumResult(
    frequencies: NDArray[np.float64],
    values: NDArray[np.float64],
    quantity: Literal['attenuation', 'sound_power_level'],
    label: str,
)
```

A per-frequency HVAC quantity (attenuation or regenerated power level).

**Attributes**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz. |
| `values` | The quantity per frequency (dB, or dB re 1e-12 W for a sound power level). |
| `quantity` | What `values` holds (`"attenuation"` or `"sound_power_level"`). |
| `label` | A short human label of the element. |

### HVACSpectrumResult.plot()

```python
HVACSpectrumResult.plot(
    ax: Axes | None = None,
    *,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Plot the quantity against a continuous log-frequency axis.

Requires matplotlib (the `[plot]` extra).

**Parameters**

| Name | Description |
| :--- | :--- |
| `language` | The language of the labels: `"en"` or `"es"`. |

### HVACSpectrumResult.report()

```python
HVACSpectrumResult.report(
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    engine: Literal['reportlab'] = 'reportlab',
    verbose: bool = False,
    language: Literal['en', 'es'] = 'en',
) -> str
```

Render an HVAC duct-noise-spectrum fiche to `path`.

Writes a one-page HVAC-noise sheet: the method-basis line naming the
reported quantity and the Bies, Hansen & Howard chapter (Engineering
Noise Control 5th ed., Chapter 8), an optional metadata header (client,
duct element, test environment, instrumentation, climate, date), a
per-band table (nominal frequency and the reported quantity) beside the
spectrum, the boxed single-number result (for a regenerated-noise
spectrum the A-weighted sound power level `L_WA` re 1 pW with the
overall unweighted total; for an attenuation spectrum the mean
attenuation with its band range), an optional verdict row against a
declared limit, and a method-basis strip stating the reported quantity's
relation.

**Parameters**

| Name | Description |
| :--- | :--- |
| `path` | Destination path of the PDF file. |
| `metadata` | Optional [`ReportMetadata`](/reference/api/building/insulation/#reportmetadata) supplying the header (`client`, `specimen` the duct element, `test_room` the test environment, `instrumentation`, `temperature_c`, `relative_humidity_percent`, `pressure`, `test_date`), the footer identity (`laboratory`, `operator`, `report_id`, `notes`) and, via `requirement`, a declared maximum A-weighted sound power level for a regenerated-noise spectrum (lower is better) or a declared minimum mean attenuation for an attenuation spectrum (more is better). |
| `engine` | Rendering back end; only `"reportlab"` is supported. |
| `verbose` | When `True` a regenerated-noise table adds the A-weighting correction and the A-weighted band level columns. |
| `language` | Fiche language: `"en"` (default) or `"es"`. |

**Returns:** The written `path` as a `str`.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `engine` is not `"reportlab"` or `language` is unknown. |
| ImportError | If reportlab (or, for the figure, matplotlib) is not installed (the `[report]` extra). |

## HVACWarning

An HVAC input outside the span its table or its regression was drawn from.

## lined_circular_duct_attenuation

```python
lined_circular_duct_attenuation(
    frequencies: NumericArrayLike | None,
    diameter_m: float,
    length: float,
    lining_thickness_m: float,
) -> HVACSpectrumResult
```

Insertion loss of a lined circular duct (Long Eq. 14.13, Table 14.3).

The Reynolds (1990) third-order regression
$R = (A + B t + C t^2 + D d + E d^2 + F d^3) l$, with the lining
thickness `t` and the internal diameter `d` in inches and the length
`l` in feet. It was developed for spiral ducts with a 12 kg/m3 fibreglass
lining 25 mm to 76 mm thick behind a 25 per cent open perforated facing,
over internal diameters from 150 mm to 1.5 m (Long, printed p. 536).
Outside those sizes the polynomial turns wherever its cubic and its
parabola take it, and [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) says so: 3 m of duct with 50 mm
of lining read 1 dB at 1 kHz at 1.5 m of diameter, 18 dB at 2 m and the
40 dB limit at 2.5 m, and 0.6 m of diameter reads 20 dB at 500 Hz with
76 mm of lining and nothing with 150 mm.

The ASHRAE *HVAC Applications Handbook* (2019), Chapter 49, Tables 20 and
21 (printed pp. 49.23 and 49.24), prints no round duct above 1520 mm either.
Its rows under 305 mm and over 1220 mm come from its earlier editions, and
this regression reads them. Those between are later measurements with a
denser liner, of 64 kg/m3, and take out more: up to 25 dB more than this
regression over 3 m, the most of it at 1 kHz and 2 kHz in the narrowest.

Negative regression values are clipped to zero and, as for rectangular
ducts, flanking limits the run to 40 dB. The unlined contribution is so
small for circular ducts that Long ignores it.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` uses the eight octave bands from 63 Hz to 8 kHz. |
| `diameter_m` | Internal diameter `d`, m (150 mm to 1.5 m tested). |
| `length` | Duct run length `l`, m. |
| `lining_thickness_m` | Lining thickness `t`, m (25 mm to 76 mm tested). |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the attenuation, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `diameter_m`, `length` or `lining_thickness_m` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If the diameter or the lining is outside the sizes Eq. 14.13 was developed from. |

## lined_rectangular_duct_attenuation

```python
lined_rectangular_duct_attenuation(
    frequencies: NumericArrayLike | None,
    width_m: float,
    height_m: float,
    length: float,
    lining_thickness_m: float,
    *,
    include_unlined: bool = False,
) -> HVACSpectrumResult
```

Insertion loss of a lined rectangular duct (Long Eq. 14.12, Table 14.2).

The Reynolds (1990) regression $R = B (P/S)^C t^D l$, with the duct
perimeter `P` in feet, its area `S` in square feet, the lining
thickness `t` in inches and the run length `l` in feet. It was fitted
to 25 mm to 52 mm linings of 24 to 48 kg/m3 density over `P / S` from
1.1667 to 6 ft^-1, and Long gives it as valid within those ranges
(printed p. 535); linings thinner than 25 mm are generally ineffective.
A square duct is inside from 200 mm to 1.04 m. Outside, the power law is
extrapolated and [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) says so: 2 m of a 0.6 m square duct
reads 21 dB at 500 Hz with a 52 mm lining and the 40 dB limit with a
100 mm one, and from 1 kHz up the exponent `D` is nought, so a 5 mm
lining is credited with the loss of a 25 mm one.

The ASHRAE *HVAC Applications Handbook* (2019), Chapter 49, printed
p. 49.21, agrees on the 25 mm minimum and adds that the loss does not vary
exactly in proportion to the length, as this equation has it.

The insertion loss is measured by substituting the lined section for an
unlined one of the same face size, so the unlined attenuation may be added
on top (`include_unlined=True`, which Long recommends for rectangular
ducts). Flanking limits the total to 40 dB.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` uses the eight octave bands from 63 Hz to 8 kHz. |
| `width_m` | Duct width, m. |
| `height_m` | Duct height, m. |
| `length` | Duct run length `l`, m. |
| `lining_thickness_m` | Lining thickness `t`, m (25 mm to 52 mm tested). |
| `include_unlined` | Add the unlined-duct attenuation of [`unlined_rectangular_duct_attenuation`](/reference/api/noise_control/hvac/#unlined_rectangular_duct_attenuation), the side-wall contribution the insertion-loss measurement subtracts out. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the attenuation, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `height_m`, `length`, `lining_thickness_m` or `width_m` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If the perimeter over area or the lining is outside the range of Eq. 14.12. |

## octave_band_limits

```python
octave_band_limits(
    a_weighted_limit_db: float,
    frequencies: NumericArrayLike | None = None,
) -> HVACSpectrumResult
```

Octave limits from an A-weighted room requirement (VDI 2081 Part 2 Eq. (1)).

$$
L_{\mathrm{Okt,max}} = L_A + K_A
$$

with the correction [`SPECTRAL_CORRECTION`](/reference/api/noise_control/hvac/#spectral_correction), which is the
inverse A-weighting less 5 dB. The 5 dB is what Section 1.1 allows for
summing eight octave bands: a spectrum flat in A-weighted terms would earn
9 dB, and the guideline takes 5 because the noise of an air-conditioning
system does not follow the inverse A curve.

The result is the **unweighted** octave level each band may reach. The same
requirement can be read the other way round, which is what the guideline's
own worked example does: add the A-weighting to the computed spectrum and
compare every band against the flat `L_A - 5`. The two are the same
test, since `K_A = -A - 5`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `a_weighted_limit_db` | The A-weighted level the room is required to meet `L_A`, dB. |
| `frequencies` | Octave-band centres, Hz; `None` (default) uses the eight octave bands from 63 Hz to 8 kHz. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the per-band limit, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| TypeError | if `a_weighted_limit_db` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

## plenum_attenuation

```python
plenum_attenuation(
    exit_area: float,
    line_of_sight: float,
    wall_area: float,
    mean_absorption: float | np.floating[Any] | np.integer[Any],
    *,
    angle_rad: float = 0.0,
) -> float

plenum_attenuation(
    exit_area: float,
    line_of_sight: float,
    wall_area: float,
    mean_absorption: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    *,
    angle_rad: float = 0.0,
) -> NDArray[np.float64]

plenum_attenuation(
    exit_area: float,
    line_of_sight: float,
    wall_area: float,
    mean_absorption: NumericArrayLike,
    *,
    angle_rad: float = 0.0,
) -> float | NDArray[np.float64]
```

Plenum-chamber transmission loss by Wells' method (Bies Eq. (8.275)).

$$
\mathrm{TL} = -10 \log_{10}\!\left[S_{\mathrm{out}} \left(\frac{\cos(\theta)}{\pi r^2} + \frac{1 - \alpha}{S_\mathrm{w} \alpha}\right)\right],
$$

where the reverberant term uses the plenum room constant
$R = S_\mathrm{w} \alpha / (1 - \alpha)$
([`phonometry.room.room_constant`](/reference/api/rooms/steady-field/#room_constant)). The
method holds above the inlet cut-on and when the plenum is large compared
with the wavelength; it underpredicts the low-frequency loss by 5-10 dB.

**Parameters**

| Name | Description |
| :--- | :--- |
| `exit_area` | Outlet-opening area `S_out`, m2. |
| `line_of_sight` | Straight-line inlet-to-outlet distance `r`, m. |
| `wall_area` | Total internal wall area `S_\mathrm{w}`, m2. |
| `mean_absorption` | Mean Sabine wall absorption `alpha` in `(0, 1)` (scalar or per-band). |
| `angle_rad` | Angle `theta` between the inlet axis and the line to the outlet, in `[0, pi/2]` rad (default 0). |

**Returns:** The transmission loss, dB; a `float` for a number as the mean absorption; a per-band array for a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If a dimension is not positive, `mean_absorption` leaves `(0, 1)` or `angle_rad` leaves `[0, pi/2]`. |
| TypeError | if `angle_rad`, `exit_area`, `line_of_sight` or `wall_area` is not a single number, or `mean_absorption` holds a text or a value that is not a real number. |

## plot_plenum_geometry

```python
plot_plenum_geometry(
    exit_area: float,
    line_of_sight: float,
    wall_area: float,
    *,
    ax: Axes | None = None,
    angle_rad: float = 0.0,
    language: Literal['en', 'es'] = 'en',
    **kwargs: Any,
) -> Axes
```

Draw the plenum-chamber section honouring the acoustic geometry.

The two truly geometric parameters of
[`plenum_attenuation`](/reference/api/noise_control/hvac/#plenum_attenuation) are drawn exactly:
the inlet-to-outlet line of sight `r` and its `angle_rad` off the inlet
axis fix the box; the exit area sets the drawn outlet mouth (square-duct
side `sqrt(S_out)`) and the wall area is annotated.

**Parameters**

| Name | Description |
| :--- | :--- |
| `exit_area` | Outlet area `S_out`, in m2. |
| `line_of_sight` | Inlet-to-outlet distance `r`, in metres. |
| `wall_area` | Total internal wall area `S_w`, in m2 (annotation). |
| `ax` | Existing axes, or `None` to create a figure. |
| `angle_rad` | Angle between the inlet axis and the line of sight, in radians (0 \<= angle \< pi/2). |
| `language` | Label language, `"en"` (default) or `"es"`. |
| `kwargs` | Forwarded to the wall-segment `plot` calls (line properties such as `linewidth` or `color`). |

**Returns:** The axes.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | naming the first of the three that is not finite and positive, or for an angle outside `[0, pi/2)`. |
| TypeError | if `angle_rad`, `exit_area`, `line_of_sight` or `wall_area` is not a single number. |

## room_effect

```python
room_effect(
    distance: float,
    room_constant: float | np.floating[Any] | np.integer[Any],
    *,
    directivity: float | np.floating[Any] | np.integer[Any] = ...,
) -> float

room_effect(
    distance: float,
    room_constant: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    *,
    directivity: NumericArrayLike = ...,
) -> NDArray[np.float64]

room_effect(
    distance: float,
    room_constant: float | np.floating[Any] | np.integer[Any],
    *,
    directivity: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

room_effect(
    distance: float,
    room_constant: NumericArrayLike,
    *,
    directivity: NumericArrayLike = ...,
) -> float | NDArray[np.float64]

room_effect(
    distance: float,
    *,
    absorption_area: float | np.floating[Any] | np.integer[Any],
    directivity: float | np.floating[Any] | np.integer[Any] = ...,
) -> float

room_effect(
    distance: float,
    *,
    absorption_area: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
    directivity: NumericArrayLike = ...,
) -> NDArray[np.float64]

room_effect(
    distance: float,
    *,
    absorption_area: float | np.floating[Any] | np.integer[Any],
    directivity: Sequence[float] | Sequence[np.floating[Any]] | Sequence[np.integer[Any]] | NDArray[np.bool_ | np.integer[Any] | np.floating[Any]],
) -> NDArray[np.float64]

room_effect(
    distance: float,
    *,
    absorption_area: NumericArrayLike,
    directivity: NumericArrayLike = ...,
) -> float | NDArray[np.float64]
```

Room effect: the drop from the terminal sound power to the room level.

The last step of a duct-path calculation turns the sound power arriving at
the terminal device into a sound pressure level at the listener, through
the steady-state room relation
$L_p = L_W + 10 \log_{10}[Q / (4 \pi r^2) + 4 / R]$ (Long Eq. 8.85; Bies
Eq. (6.43), [`phonometry.room.steady_state_spl`](/reference/api/rooms/steady-field/#steady_state_spl)). This function
returns the *attenuation*, the positive number
$-10 \log_{10}[Q / (4 \pi r^2) + 4 / R]$, so it drops into a duct-path
cascade beside every other loss; Long's worked sheets print it as the
negative level change. A ceiling diffuser radiates into a half space,
hence the default $Q = 2$.

VDI 2081 Blatt 1 Section 6.7.3 closes its own chain with the same
expression, written in the equivalent absorption area `A` rather than
the room constant `R` (Equation (36)), and prints the result as the
*Raumdämpfung* $L_W - L_p$, which is what this returns. The two
measures are not interchangeable, so each has its own argument; and the
guideline's directivity comes from a chart against frequency, which is why
`Q` may be given one value per band.

**Parameters**

| Name | Description |
| :--- | :--- |
| `distance` | Terminal-to-listener distance `r`, m. |
| `room_constant` | Room constant $R = S \alpha / (1 - \alpha)$, m2 (scalar or per-band; from [`phonometry.room.room_constant`](/reference/api/rooms/steady-field/#room_constant)). Give this or `absorption_area`, not both. |
| `absorption_area` | Equivalent absorption area $A = S \alpha$, m2 (scalar or per-band; from [`phonometry.room.equivalent_absorption_area`](/reference/api/rooms/enclosed-space-absorption/#equivalent_absorption_area)). Give this or `room_constant`, not both. |
| `directivity` | Directivity factor `Q` of the terminal device (`2` flush in a ceiling or wall, `4` at an edge, `8` in a corner), scalar or per-band. |

**Returns:** The room effect as a positive attenuation, dB; a `float` when the absorption measure and `directivity` are both numbers; an array of their broadcast shape when one is a sequence or an array, a zero-dimensional one included.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | unless exactly one absorption measure is given, or if an argument is not positive and finite. |
| TypeError | if `distance` is not a single number, or `directivity` holds a text or a value that is not a real number. |

## section_change_loss

```python
section_change_loss(
    frequencies: NumericArrayLike,
    upstream_area: float,
    downstream_area: float,
    *,
    shape: Literal['rectangular', 'round'] = 'rectangular',
    upstream_size: float | None = None,
    speed_of_sound: float = 343.0,
    cap: float = 5.0,
) -> HVACSpectrumResult
```

Reflection at a sudden change of duct section (VDI 2081 Part 1, 6.3).

Figure 26 gives the reduction of the internal sound power level in closed
form, for the area ratio $r = S_1/S_2$:

$$
\Delta L_{Wi} = 10 \log_{10} \frac{(r + 1)^{2}}{4r}
$$

and it applies differently on the two sides of unity. A **sudden
reduction** ($r > 1$) reflects at every frequency; the figure's own
column says the frequency has no effect. A **sudden increase**
($r < 1$) reflects only below the limit frequency of the upstream
duct, Equation (33) or (34), and above it the figure gives nought: past
that frequency the duct carries more than plane waves and the mismatch
stops behaving as one.

A gradual change is not this: 6.3 says that where the transition is
smooth, through a tapered adapter long compared with the wavelength, the
reduction is negligibly small.

The reduction is reached only with the duct anechoically terminated at
both ends, which practice rarely is, so VDI 3733 recommends taking no more
than 5 dB from it. That is the default `cap`, and it binds from an area
ratio of about 10.5 upwards, or 0.095 downwards.

There is no ASHRAE counterpart to call through `model=`: Long folds the
reflection from a change of total section into the junction itself, which
is what [`split_loss`](/reference/api/noise_control/hvac/#split_loss) implements for `model="ashrae"`, while
VDI 2081 treats the two as separate elements of the chain.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Frequencies `f`, Hz (1-D array). |
| `upstream_area` | Section `S1` the sound arrives through, m². |
| `downstream_area` | Section `S2` it continues into, m². |
| `shape` | `"rectangular"` (default) or `"round"`, which decides which limit-frequency equation the upstream duct takes. |
| `upstream_size` | The largest side of the upstream duct, m, for a rectangular one; its internal diameter for a round one. Needed only for a sudden increase, which is the only case a limit frequency enters the answer, and only for a rectangular duct, since a round one's diameter follows from its area. Giving a round duct both is allowed while the two agree. |
| `speed_of_sound` | Speed of sound `c`, m/s. |
| `cap` | The largest reduction to take, dB (default 5). |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the reflection loss, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If an area, a size, the speed of sound or the cap is not positive, the shape is unknown, a round duct's size contradicts its area, or a rectangular duct meeting a sudden increase is given no size. |
| TypeError | if `shape` is not a text, or `cap`, `downstream_area`, `speed_of_sound`, `upstream_area` or `upstream_size` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

## silencer_self_noise

```python
silencer_self_noise(
    frequencies: NumericArrayLike | None,
    airway_velocity: float,
    n_passages: int | np.integer[Any],
    height_m: float,
    *,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
    pressure_drop_pa: float | None = None,
    approach_area: float | None = None,
    airway_width: float | None = None,
) -> HVACSpectrumResult
```

Regenerated (self) noise of a splitter silencer (Long Eq. 14.31).

Fry's (1988) estimate, for when manufacturer self-noise data is not
available:

$$
L_W = 55 \log_{10}(V / V_0) + 10 \log_{10} N + 10 \log_{10}(H / H_0) - 45
$$

with `V` the velocity in the splitter airway ($V_0 = 1$ m/s),
`N` the number of air passages and `H` the silencer height or, for a
round unit, its circumference ($H_0 = 1$ mm). The octave-band
spectrum follows by subtracting the corrections of Table 14.8, which
fall steeply above 500 Hz.

The fifth-and-a-half power of the airway velocity is the practical message:
doubling the face velocity of a silencer adds about 17 dB, which is how a
silencer ends up *making* the noise it was bought to remove.

Manufacturer self-noise data is measured on a 600 x 600 mm face, so a
published spectrum has to be corrected by $10 \log_{10}(S / S_0)$ for
the actual face area before it is used; this estimate needs no such
correction because the face size enters through `N` and `H`.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` uses the eight octave bands from 63 Hz to 8 kHz. |
| `airway_velocity` | Velocity `V` in the splitter airway, m/s. |
| `n_passages` | Number of air passages `N` between the splitters. |
| `height_m` | Silencer height `H` (or circumference, if round), m. |
| `model` | `"ashrae"` (default, Long Eq. 14.31) or `"vdi2081"` (Section 7.2.4.2). |
| `pressure_drop_pa` | **VDI 2081 only.** Total pressure drop across the silencer, Pa, which Equation (49) takes. |
| `approach_area` | **VDI 2081 only.** Frontal area the silencer is approached over `S`, m2. That is the duct's whole section, not the clear area between the splitters. |
| `airway_width` | **VDI 2081 only.** Clear gap between splitters `s`, m. The Strouhal number is taken on the hydraulic diameter of that gap, which the guideline's own worked example computes as `2 s`, the parallel-plate limit, rather than as `4 A / P`; `docs/ERRATA.md` records the difference. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the band sound power level, dB re 1e-12 W.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `n_passages` is not a whole number from 1. |
| TypeError | if `model` is not a text, `airway_velocity`, `airway_width`, `approach_area`, `height_m` or `pressure_drop_pa` is not a single number, or `n_passages` is a flag, a text or an array where a count goes, or `frequencies` holds a text or a value that is not a real number. |

## SPECTRAL_CORRECTION

*Constant* (`numpy.ndarray, shape (8,)`).

## split_loss

```python
split_loss(
    main_area: float,
    branch_areas: NumericArrayLike,
    *,
    branch: int | np.integer[Any] = 0,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
) -> float
```

Power split loss into one branch of a duct division (Long Eq. 14.17).

Where a duct divides, the sound power is shared between the branches in
proportion to their areas, and a further reflection occurs when the total
branch area does not match the feeder area:

$$
R = -10 \log_{10}\!\left[ 1 - \left( \frac{\sum S_i - S_m}{\sum S_i + S_m} \right)^2 \right] - 10 \log_{10}\!\left( \frac{S_i}{\sum S_i} \right)
$$

Long prints this as a negative level change (a 25 per cent area split shows
as -6 dB in his worked sheet); this function returns it as a positive
attenuation, like every other loss in the module.

`model="vdi2081"` keeps only the second term, which is Equation (35) of
VDI 2081 Part 1 Section 6.4:

$$
\Delta L_W = \left| 10 \log_{10} \frac{S_1}{\sum_i S_i} \right|
$$

The two standards divide the same physics differently rather than
disagreeing about it. Long folds the reflection from a change of total
section into the junction; VDI 2081 treats a junction and a change of
section as two elements of the chain, the second in Section 6.3, and its
junction is the area split alone. Where the branches happen to sum to the
feeder area the two agree; where they do not, the difference is exactly
the reflection term, half a decibel in the guideline's own Table 1 for the
junction whose branch areas sum to twice its feeder.

The split is the same in every octave. The German text says so
("frequenzunabhängig") and Figure 27 has no frequency axis; the English
column of the same page says the opposite, which `docs/ERRATA.md`
records.

**Parameters**

| Name | Description |
| :--- | :--- |
| `main_area` | Cross-sectional area of the main feeder duct `S_m`, m2. |
| `branch_areas` | Areas `S_i` of the branches continuing on from the main duct, m2 (1-D array-like). |
| `branch` | Index into `branch_areas` of the branch being followed. |
| `model` | `"ashrae"` (default, Long Eq. 14.17, reflection included) or `"vdi2081"` (Equation (35), the area split alone). |

**Returns:** The split loss, dB (positive).

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If the areas are not positive or `branch` is not a whole number in range. |
| TypeError | if `model` is not a text, `main_area` is not a single number, or `branch` is a flag, a text or an array where an index goes, or `branch_areas` holds a text or a value that is not a real number. |

## splitter_silencer_insertion_loss

```python
splitter_silencer_insertion_loss(
    height_m: float,
    length: float,
    airway_widths: NumericArrayLike,
    splitter_thickness_m: float,
    *,
    frequencies: NumericArrayLike | None,
) -> HVACSpectrumResult
```

Insertion loss of a parallel-splitter (dissipative) silencer.

A splitter silencer divides the duct into parallel airways separated by
absorbent baffles. Bies, Hansen & Howard (§8.10.5) reduce it to a lined
duct: each airway is calculated *as a lined duct whose liner thickness is
half the splitter thickness*, because each face of a splitter lines the
airway beside it, and the insertion losses of the airways combine as

$$
\mathrm{IL}_{tot} = -10 \log_{10}\!\left[ \frac{1}{N} \sum_i 10^{-\mathrm{IL}_i / 10} \right] \tag{8.241}
$$

which is the energy average over the airways: when they are identical the
total equals the loss of a single passage, and when they differ the leakiest
airway dominates, exactly as a real unit does. The airway loss itself comes
from the Reynolds (1990) lined-rectangular-duct regression of
[`lined_rectangular_duct_attenuation`](/reference/api/noise_control/hvac/#lined_rectangular_duct_attenuation) (Long Eq. 14.12), so the same
validity envelope applies: linings of 25 mm to 52 mm at 24 to 48 kg/m3,
which is splitters of 50 mm to 104 mm, and a perimeter-to-area ratio of the
airway between 1.1667 and 6 ft^-1, which a 600 mm high airway keeps from
122 mm of width up. Many real units are outside it, with thicker splitters
or narrower airways; [`HVACWarning`](/reference/api/noise_control/hvac/#hvacwarning) then says that the loss is an
extrapolation.

Published dynamic insertion loss (DIL) from the silencer manufacturer,
measured with the design airflow and in the design direction, should be
preferred wherever it exists; this estimate is the early-design fallback and
ignores the entrance and exit losses of the unit. The unit's regenerated
noise is a separate quantity, [`silencer_self_noise`](/reference/api/noise_control/hvac/#silencer_self_noise).

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` (default) uses the eight octave bands from 63 Hz to 8 kHz. |
| `height_m` | Height of the silencer face, m (the airway dimension the splitters do not divide). |
| `length` | Length of the silencer in the flow direction, m. |
| `airway_widths` | Free width of each airway between splitters, m (a scalar is taken as a single airway; give one value per airway when they differ). |
| `splitter_thickness_m` | Full thickness of a splitter baffle, m; the equivalent liner thickness of an airway is half of it. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the insertion loss, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If any dimension is not positive, or if `airway_widths` is not a non-empty 1-D array. |
| TypeError | if `height_m`, `length` or `splitter_thickness_m` is not a single number, or `airway_widths` or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If an airway or half the splitter is outside the range of Eq. 14.12, once for the whole unit. |

## unlined_circular_duct_attenuation

```python
unlined_circular_duct_attenuation(
    frequencies: NumericArrayLike | None,
    length: float,
    *,
    diameter_m: float | None = None,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
) -> HVACSpectrumResult
```

Attenuation of an unlined circular sheet-metal duct (Long Table 14.1).

A circular duct is far stiffer than a rectangular one in its breathing
mode, so the sound field can hardly excite it: the loss is about a tenth of
the rectangular value and is tabulated as a length rate alone, 0.03 dB/ft
up to 250 Hz and 0.05 to 0.07 dB/ft above. The published table stops at
4 kHz; the 4 kHz rate is held for the 8 kHz band.

`model="vdi2081"` reads Table 5 of VDI 2081 Part 1 Section 6.1, which
does depend on the diameter: a wide round duct is stiffer still and its
tabulated loss falls to nothing at 63 Hz above 400 mm, where the table
prints a dash. That is the substantive difference between the two accounts
of this element, and it is why `diameter_m` is required there and not here.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centres, Hz; `None` uses the eight octave bands from 63 Hz to 8 kHz. |
| `length` | Duct run length, m. |
| `diameter_m` | **VDI 2081 only.** Internal diameter, m, which selects the Table 5 row. The table runs from 0.10 m to 1.00 m. |
| `model` | `"ashrae"` (default, Long Table 14.1) or `"vdi2081"`. |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the attenuation, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `model="vdi2081"` and the diameter is missing or over the 1.00 m the table stops at. |
| TypeError | if `model` is not a text, or `diameter_m` or `length` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `model="vdi2081"` and the diameter is under the 0.10 m Table 5 opens at; its first row is returned. |

## unlined_rectangular_duct_attenuation

```python
unlined_rectangular_duct_attenuation(
    frequencies: NumericArrayLike,
    width_m: float,
    height_m: float,
    length: float,
    *,
    wrapped: bool = False,
    model: Literal['ashrae', 'vdi2081'] = 'ashrae',
) -> HVACSpectrumResult
```

Attenuation of an unlined rectangular sheet-metal duct (Long Eqs. 14.9-14.11).

Sound running down an unlined duct loses energy into the induced motion of
the duct walls, so the loss follows the perimeter-to-area ratio `P / S`
(a wide, shallow duct has floppier side walls): it grows with it, except in
the 63 Hz to 250 Hz bands from 3 ft^-1 up. Reynolds (1990) fits those
bands with $R = 17.0 (P/S)^{-0.25} f^{-0.85} l$ for
$P/S \ge 3$ ft^-1 and $R = 1.64 (P/S)^{0.73} f^{-0.58} l$
below it, and
everything above 250 Hz with $R = 0.02 (P/S)^{0.8} l$. The two
low-band fits meet at $P/S = 3$ to within about 20 per cent, and
the exponent of the first is negative: above the split, the loss in those
bands falls slowly as `P / S` rises. An external
fibreglass blanket adds surface mass and doubles the low-frequency loss
(`wrapped=True`).

`model="vdi2081"` reads Table 5 of VDI 2081 Part 1 Section 6.1 instead: a
step table in dB per metre, keyed on the **largest** clear side length and
on five frequency columns, 63, 125, 250, 500 and above 1000 Hz. It is a
different account of the same loss, not a restatement of this one: Reynolds
fits a continuous power law of the perimeter-to-area ratio, VDI 2081
tabulates four size bands of 1 mm steel sheet, and where the two overlap
they differ by less than a decibel per metre, the most at 63 Hz.
`wrapped` has no meaning there and is refused.

**Parameters**

| Name | Description |
| :--- | :--- |
| `frequencies` | Octave-band centre frequencies `f`, Hz (1-D array). |
| `width_m` | Duct width, m. |
| `height_m` | Duct height, m. |
| `length` | Duct run length `l`, m. |
| `wrapped` | The duct is externally wrapped with a fibreglass blanket, which doubles the 63 Hz to 250 Hz attenuation. |
| `model` | `"ashrae"` (default, Reynolds) or `"vdi2081"` (Table 5, the largest side length selecting the row, from 0.10 m to 1.00 m). |

**Returns:** An [`HVACSpectrumResult`](/reference/api/noise_control/hvac/#hvacspectrumresult) of the attenuation, dB.

**Raises**

| Exception | When |
| :--- | :--- |
| ValueError | If `model="vdi2081"` and the largest side is over the 1.00 m the table stops at. |
| TypeError | if `model` is not a text, or `height_m`, `length` or `width_m` is not a single number, or `frequencies` holds a text or a value that is not a real number. |

**Warns**

| Warning | When |
| :--- | :--- |
| HVACWarning | If `model="vdi2081"` and the largest side is under the 0.10 m Table 5 opens at; its first row is returned. |
