<!-- Written by `make llms` from site/src/content/docs/devices/noise-control/control-valve-noise.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../../README.md) · Published at https://phonometry.dev/devices/noise-control/control-valve-noise/

# Control Valve Noise (IEC 60534-8-3)

A control valve is usually the loudest thing in a process plant, and it is
loud for a reason worth stating plainly: throttling turns pressure into
velocity, and the velocity is then thrown away in a free jet inside the pipe.
A small and well characterised fraction of that jet's power comes back as
sound. The valve does not radiate it. **The pipe does**, which is why a
prediction method that stops at the valve is not a prediction of anything
anyone hears.

IEC 60534-8-3 is that chain, from an operating point to a level one metre from
the pipe wall, and this page follows it.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_valve_noise_place_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_valve_noise_place.svg" alt="A section through a control valve on a pipe. The flow enters from the left, the valve body straddles the pipe with its plug closing on a seat, and the stream chokes at the vena contracta just downstream of the plug, marked as the source. From there a wedge-shaped jet spreads downstream inside the pipe. An arrow leaves the pipe wall and goes up to a microphone, labelled as the way out through the wall, and the microphone is dimensioned 1 m downstream of the valve body and 1 m from the outer pipe wall, where the A-weighted level L p A e 1 m is quoted. Further downstream an arrow points at the pipe to say a fast outlet is a second source, added to the first on energy. Underneath, a note that the body is not the path and the valve is not the source: the noise is made where the stream chokes, and the wall decides how much of it is heard." width="100%"></picture>

*The whole of Clause 5 lives between those two points: what the jet makes, and
what is left of it a metre outside the wall.*

## 1. Five regimes, and why the method has a branch in it

Everything turns on the **differential pressure ratio**, Equation (1):

$$
x = \frac{p_1 - p_2}{p_1}
$$

A valve barely throttling and a valve running a shock train are not the same
noise source, and the standard does not pretend otherwise. Equations (3) to
(7) cut $x$ into five intervals, and Table 3 gives each interval its own Mach
number, its own acoustical efficiency and its own peak frequency.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/control_valve_noise_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/control_valve_noise.svg" alt="Three panels. Left: the acoustical efficiency of one valve against the differential pressure ratio on a logarithmic axis, from one part in a million to two parts in a thousand, with the five regimes shaded and labelled with roman numerals and their four boundaries drawn as dotted lines. Middle: the sound pressure level in each one-third-octave band from 12.5 Hz to 20 kHz, once inside the pipe and once one metre outside it, about a hundred decibels lower, with the peak frequency marked. Right: the pipe transmission loss against frequency, rising from ninety decibels at the bottom of the range to a maximum near the internal coincidence frequency and falling again, with the external coincidence, internal coincidence and ring frequencies marked" width="100%"></picture>

*The same valve, from one part in a million of the stream power to two parts
in a thousand, and the hundred decibels the pipe wall is worth.*

The five are, in the order the clause prints them: **I** subsonic in the vena
contracta, **II** and **III** choked with a jet that is still growing, and
**IV** and **V** the shock-cell regimes, where the peak frequency stops
following the jet velocity and starts following the spacing of the cells.

```python
from phonometry import noise_control

bounds = noise_control.pressure_ratio_boundaries(1.22, 0.792 / 0.984)
print(round(bounds.critical, 3))              # 0.285  x_C
print(round(bounds.vena_contracta, 3))        # 0.439  x_vcc
print(round(bounds.break_point, 3))           # 0.576  x_B
print(round(bounds.constant_efficiency, 3))   # 0.942  x_CE

print(noise_control.flow_regime(0.28, bounds))   # 1
print(noise_control.flow_regime(0.52, bounds))   # 3
print(noise_control.flow_regime(0.95, bounds))   # 5
```

The second argument is the pressure recovery factor $F_L$, or
$F_{LP}/F_p$ when the valve has attached fittings, which is what the note to
Table 3 asks for and what every example in Annex A uses.

**The boundaries are printed twice and not identically.** Clause 5.2 ends its
list with "Regime V if $x_{CE} < x$" and Table 3 prints $x_{CE} \le x$ for the
same row, while its regime IV row ends $x \le x_{CE}$. Read as the table
prints it, the single point $x = x_{CE}$ belongs to two regimes at once. The
clause is the normative text and its list is consistent, so `flow_regime`
follows the clause. The
[errata register](https://phonometry.dev/reference/errata/iec-60534/#iec-60534-8-32010-clause-52-and-table-3-regime-v-opens-at-xce-in-the-table-and-above-it-in-the-clause)
records the two printings.

## 2. The jet, which is not the valve

The peak frequency of the noise is set by the size of one jet, not by the size
of the valve. A cage with sixty small holes and a single-port plug of the same
capacity make the same power and put it in very different places.
Equations (8a) to (8c) are how the standard measures that:

$$
d_H = \frac{4A}{l_w}, \qquad
d_o = \sqrt{\frac{4 N_o A}{\pi}}, \qquad
F_d = \frac{d_H}{d_o}
$$

$d_H$ is the hydraulic diameter of one passage and $d_o$ the diameter of the
single circular orifice that would pass the same total area, so $F_d$ is near
one for a single large port and small for a cage.

```python
from phonometry import noise_control

# The cage of Annex A: six openings, each 0.00137 m2 with a 0.181 m perimeter.
fd = noise_control.valve_style_modifier(0.00137, 0.181, 6)
print(round(fd, 3))                                        # 0.296

print(round(noise_control.jet_diameter_m(90.0, fd, 0.792 / 0.984), 4))
# 0.0116  m
```

Equation (9) then turns the flow coefficient into the jet diameter,
$D_j = N_{14} F_d \sqrt{C\,F_{LP}/F_P}$, with $N_{14}$ from Table 1 by
whichever coefficient the valve is rated in.

**Annex A prints an orifice diameter ten times too small.** Its Table A.1
gives $d_o = 0.010$ m in all six columns where Equation (8c) with the
annex's own $N_O = 6$ and $A = 0.00137$ m² gives $0.102$ m. The row below
settles it: the printed $F_d = 0.30$ is $0.030/0.102$, and it would be
3.0 with the printed $d_o$. That one is in the
[errata register](https://phonometry.dev/reference/errata/iec-60534/#iec-60534-8-32010-table-a1-an-equivalent-orifice-diameter-ten-times-too-small-contradicted-by-the-row-below-it)
too, along with
[a piping geometry factor](https://phonometry.dev/reference/errata/iec-60534/#iec-60534-8-32010-annex-a-the-piping-geometry-factor-is-printed-rounded-and-the-annex-did-not-use-the-rounded-value)
the annex prints rounded to 0.98 and computed with 0.984.

## 3. The whole of Clause 5, in one call

The rest of the chain is the acoustical efficiency of Table 3, the sound power
of Equation (11), the internal level at the pipe wall of Equation (18), the
spectrum of Equation (19), the pipe transmission loss of Equation (20a) and
the level outside of Equations (24) and (25).

```python
from phonometry import noise_control

result = noise_control.valve_aerodynamic_noise(
    noise_control.GasStream(
        mass_flow=2.22,                # kg/s
        inlet_pressure_pa=1.0e6,       # Pa, absolute
        outlet_pressure_pa=7.2e5,
        inlet_density=5.3,             # kg/m3
        inlet_temperature_c=176.85,    # degC, 450 K
        specific_heat_ratio=1.22,
        molar_mass_kg_kmol=19.8,       # kg/kmol
    ),
    noise_control.ValveTrim(
        flow_coefficient=90.0,         # C_v
        style_modifier=noise_control.valve_style_modifier(0.00137, 0.181, 6),
        pressure_recovery=0.792 / 0.984,
        outlet_diameter_m=0.1,           # m
        efficiency_correction=-3.8,    # A_eta, Table 4
        strouhal_number=0.2,           # St_p, Table 4
    ),
    noise_control.DownstreamPipe(
        internal_diameter_m=0.2031,      # m
        wall_thickness_m=0.008,          # m
        density=8000.0,                # kg/m3, steel
    ),
)

print(result.regime)                                # 1
print(round(result.sound_power, 1))                 # 22.3  W
print(round(result.internal_level, 1))              # 155.3 dB
print(round(result.peak_frequency))                 # 7778  Hz
print(round(result.external_level, 1))              # 91.7  dB
```

Every one of those is a printed value of Annex A's example 1, including the
last: the annex prints $L_{pAe,1m} = 92$ dB(A) for it. Five of the six columns
end in a number Clause 5 alone reaches, and the library reproduces all five;
the sixth is the one whose valve outlet is narrower than its pipe, so the annex
adds the expander noise of Clause 7 to it, and Clause 5 by itself lands a
decibel low. The result also carries the rest of the printed intermediates, so
a calculation can be read against the standard row by row rather than trusted.

The last two arguments are the only ones a data sheet may not give.
$A_\eta$ is the exponent of the acoustical efficiency and $St_p$ the Strouhal
number at the peak; Table 4 prints typical pairs for thirteen valve styles and
says in its own NOTE 1 that a manufacturer states the real ones.

```python
from phonometry import noise_control

print(noise_control.VALVE_ACOUSTIC_STYLES["globe ported cage"])
# (-3.8, 0.2)
print(noise_control.VALVE_ACOUSTIC_STYLES["segmented ball 90 deg"])
# (-3.6, 0.3)
```

$A_\eta$ is $-4$ for a pure dipole, which is what a free jet expanding into a
large volume is; the printed values run from $-4.8$ to $-3.0$, so the
whole table spans a factor of sixty in efficiency, which is 18 dB.

## 4. Where the sound actually comes out

The internal level is around 155 dB in the example above, and nobody standing
beside the pipe hears anything like that. The pipe wall is what stands between
them, and Equation (20a) is worth more than a hundred decibels at the bottom
of the range.

It is not a flat hundred. Three frequencies shape it, and the middle one is
where the wall gives most away:

$$
f_r = \frac{c_s}{\pi D_i}, \qquad
f_o = \frac{f_r}{4}\left(\frac{c_2}{c_a}\right), \qquad
f_g = \frac{\sqrt{3}}{\pi t_S}\frac{c_a^2}{c_s}
$$

```python
from phonometry import noise_control

pipe = noise_control.coincidence_frequencies(0.200, 0.008, 408.0)
print(round(pipe.ring))                    # 7958  Hz, f_r
print(round(pipe.internal_coincidence))    # 2366  Hz, f_o
print(round(pipe.external_coincidence))    # 1622  Hz, f_g
```

$f_r$ is the ring frequency, where the circumference is one wavelength in the
steel. $f_o$ is the internal coincidence frequency, where the sound inside the
pipe and the bending waves in its wall travel at the same speed, so they
couple: that is the maximum in the right-hand panel of the figure, and it is
where a valve's noise gets out. $f_g$ is the external one, where the bending
waves match the air outside.

```python
import numpy as np
from phonometry import noise_control

bands = np.array([200.0, 1000.0, 2500.0])
loss = noise_control.pipe_transmission_loss(
    bands,
    internal_diameter_m=0.200,
    wall_thickness_m=0.008,
    valve_outlet_diameter_m=0.200,
    downstream_density=11.1,
    downstream_sound_speed=408.0,
    pipe_density=8000.0,
)
print(np.round(loss, 1))
# [-70.4 -56.9 -49.4]
```

All three are printed values of Annex A's example 7. The loss is
negative and Equation (24) *adds* it, which is the standard's own sign and not
a convention chosen here.

**A thinner pipe is a louder pipe, and by a lot.** The wall thickness enters
Equation (20a) squared, so halving it is worth about 6 dB in every band, which
is the cheapest and most often forgotten line in a valve noise budget.

## 5. When the outlet runs fast: the second source

Clause 5 stops where the flow after the valve runs fast, because the flow
leaving the outlet stops being a detail there and becomes **a second noise
source** in its own right. The table of Clause 1 puts the limit on two Mach
numbers, $M_o$ at the valve outlet, Equation (15), and $M_2$ in the downstream
pipe, Equation (17), and past either the calculation is Clause 7's:

| Mach number at | Standard trim (Clause 5) | [Noise-reducing trim](#a-quiet-trim-has-a-lower-limit) (Clause 6) | Clause 7 |
|---|---|---|---|
| Valve outlet, $M_o$ | 0.3 | 0.2 | 1.0 |
| Downstream pipe, $M_2$ | 0.3 | 0.2 | 0.8 |

The outlet is the one that usually gets there first, since it is seldom wider
than the pipe. The library warns past any of these limits. They are not the
0.3 of NOTE 2 to Equation (16), which only caps the $M_2$ that the velocity
correction is computed with, however fast the pipe runs.

```python
from phonometry import noise_control

case = dict(
    stream=noise_control.GasStream(
        mass_flow=0.89, inlet_pressure_pa=1.0e6, outlet_pressure_pa=5.0e4,
        inlet_density=5.3, inlet_temperature_c=176.85, specific_heat_ratio=1.22,
        molar_mass_kg_kmol=19.8,
    ),
    valve=noise_control.ValveTrim(
        flow_coefficient=30.0,
        style_modifier=noise_control.valve_style_modifier(0.00137, 0.181, 6),
        pressure_recovery=0.792 / 0.984, outlet_diameter_m=0.1,
        efficiency_correction=-3.8, strouhal_number=0.2,
    ),
    pipe=noise_control.DownstreamPipe(
        internal_diameter_m=0.15, wall_thickness_m=0.008, density=8000.0
    ),
)
both = noise_control.valve_aerodynamic_noise(
    **case, expander=noise_control.Expander()
)

print(round(both.outlet_mach, 2))     # 0.89, far past the 0.3 of NOTE 1
print(round(both.pipe_mach, 2))       # 0.4, clamped to 0.3 for the correction
print(round(both.external_level))     # 94  dB(A), trim and outlet together
```

That is Annex A's example 6, and 94 dB(A) is what the annex prints for it.
Without the `expander` the same call gives 93 and warns that a source is
missing: the level is the trim alone, which is not what a valve running at
Mach 0.89 sounds like.

Clause 7 is a small chain of its own. The flow is accelerated through the
narrower outlet, capped at Mach 0.8 in the pipe and at the speed of sound at
the outlet, and what it makes is Equations (34) to (41):

$$
U_R = \frac{U_p D_i^2}{\beta d_i^2}, \qquad
W_{mR} = \frac{\dot m U_R^2}{2}
         \left[\left(1 - \frac{d_i^2}{D_i^2}\right)^2 + 0.2\right],
\qquad
\eta_R = 10^{A_\eta} M_R^3
$$

```python
from phonometry import noise_control

outlet = both.expander
print(round(outlet.inlet_velocity))            # 460  m/s
print(round(outlet.mach, 2))                   # 0.96
print(round(outlet.stream_power))              # 47854  W
print(round(outlet.sound_power, 1))            # 42.0   W
print(round(outlet.peak_frequency))            # 920    Hz
print(round(outlet.internal_level))            # 151    dB
```

Every one of those is printed in the sixth column of Table A.1. Note the
company the outlet keeps: 42 W of sound against the 218 W the trim makes, but
at 920 Hz instead of 7.9 kHz, which is why it moves the A-weighted answer at
all.

**The two sources add in energy, not in level.** Equation (43) sums them
inside the pipe, and Equation (24) then takes the sum through the wall once,
because there is only one wall.

$$
L_{piS}(f_i) = 10 \lg\left(
  10^{L_{pi}(f_i)/10} + 10^{L_{piR}(f_i)/10}\right)
$$

Two other things about Clause 7 are worth knowing before using it. Its 7.1
limits the transition piece to **30 degrees of total included angle**, because
a steeper cone makes the flow unstable in ways the standard does not model.
And the contraction coefficient $\beta$ of Equation (35) is a measurement, not
a constant: NOTE 1 gives 0.93 for straight pattern globe valves, says some
rotary valves may be as low as 0.7, and admits there are no data for the rest.
`Expander` defaults to the 0.93 and to Table 4's own *expander* row, which is
$A_\eta = -3.0$ and not the valve's figure.

## 6. Trims designed to be quiet

Everything above is Clause 5, which is a valve with ordinary trim. A valve
bought to be quiet is not that, and Clause 6 says how it differs: **not by a
different method**, but by what is fed into the same one.

There are three families and each substitutes something. The plate draws
them, with the outlet expander of Clause 7 beside them.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_valve_quiet_trims_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_valve_quiet_trims.svg" alt="Four schematic sections in a two-by-two grid, none of them to scale or any maker's trim. Top left, a drilled cage: a valve plug beside a cage wall pierced by five passages, four of them sending a jet out, the passage length l drafted across the wall and the passage diameter d on the middle one; the notes say many small jets instead of one large one, passages of one hydraulic diameter far enough apart that the jets do not interact, and l over d counted up to 4 in Equation 26. Top right, a single flow path through three stages whose openings widen along the flow, with p1 at the inlet, pn before the last stage and p2 at the outlet, and the last stage marked with its flow coefficient Cn; the notes say each stage takes part of the drop while the flow area grows, only the last stage is computed, at pn in place of p1, and the stages before it enter through p1 over pn in Equation 31. Bottom left, three parallel paths from one inlet, each through three stages that widen along the flow, the last stage of each marked; the notes say every calculation of 6.4 is made on the last stage and the subclause covers linear travel valves only. Bottom right, the valve outlet of diameter di opening through a cone into the pipe of diameter Di, the cone marked as 30 degrees of total angle at most under 7.1; the notes say Clause 7 is for valves with higher outlet Mach numbers, with or without an expander downstream" width="100%"></picture>

*The three trims of Clause 6 and the outlet of Clause 7, each a schematic of
the kind the print itself calls one example of many. Panels (b) and (c) are
computed on their last stage alone.*

**A drilled cage** (6.2) makes many small jets instead of one large one, and
Equation (26) replaces the pressure recovery factor of Equation (9) with a
geometry, $[0.9 - 0.06\,(l/d)]$, where $l$ and $d$ are the length and
diameter of one hole. A long hole recovers less than a short one, and NOTE 1
caps the ratio at 4 because the bracket would otherwise reach zero at 15.

```python
from phonometry import noise_control

# 6.2's own example: 48 rectangular passages, 10 mm by 2 mm.
area = 0.010 * 0.002
perimeter = 2.0 * 0.010 + 2.0 * 0.002
print(round(4.0 * area / perimeter, 4))          # 0.0033  m, the hydraulic d
print(round(noise_control.multiple_passage_jet_diameter(
    90.0, 0.094, 0.020, 0.0033), 5))             # 0.00333 m
```

**A multistage trim** (6.3) drops most of its pressure before the stage that
makes the noise, so the method is run on that stage: the stagnation pressure
$p_n$ at its inlet stands in for $p_1$, the density there for $\rho_1$, and
the flow coefficient of the last stage for the valve's.

$$
C_n = N_{16} A_n, \qquad
p_n = \sqrt{\left(\frac{p_1 C}{1.155 C_n}\right)^2 + p_2^2}, \qquad
\rho_n = \rho_1 \frac{p_n}{p_1}
$$

Which equation gives $p_n$ is a **two-step reading** and not a formula. NOTE 3
says that with $p_1/p_2 \ge 2$ you assume $p_n/p_2 < 2$, take Equation (28a),
and fall through to (28b) if the answer turns out to be $2 p_2$ or more; below
a valve ratio of two, (28c) applies directly. The result says which branch it
took, because a report should not have to guess.

```python
from phonometry import noise_control

conditions = noise_control.multistage_trim_conditions(
    inlet_pressure_pa=7.0e6, outlet_pressure_pa=1.4e6, inlet_density=55.3,
    flow_coefficient=81.5,
    last_stage_coefficient=noise_control.last_stage_flow_coefficient(6.44e-3),
)
print(round(conditions.flow_coefficient))        # 315
print(round(conditions.stagnation_pressure_pa))     # 2102410  Pa
print(round(conditions.stagnation_density, 1))   # 16.6     kg/m3
print(conditions.equation)                       # 28a
```

Those three then go into the `GasStream` and the `ValveTrim` in place of the
valve's own inlet pressure, inlet density and flow coefficient. That is Annex A's example 7, a 432-passage cage on a 70 bar vapour
line, and it closes at the printed **89 dB(A)** with a jet 2.2 mm across and a
peak at 14.4 kHz.

**A multipath, multistage trim** (6.4) is both at once, and it is what example
7 actually is. It adds nothing new to the substitution: Equations (32) and
(33) restate the regime I Mach number and peak frequency with the last stage's
recovery factor, which is what the substitution has already put there.

For 6.3 there is one thing more. Clause 5 has been run on the last stage
alone, so Equation (31) puts the others back:

$$
L_{pi} = L_{pi,n} + \frac{1}{(n-1)^{0.125}}\,10 \lg\frac{p_1}{p_n}
$$

```python
from phonometry import noise_control

print(round(noise_control.stage_level_correction(150.0, 3, 7.0e6, 2.1e6), 1))
# 154.8  dB
```

The exponent is 0.125, so the number of stages barely enters: two stages and
eight differ by a quarter of a term that is itself only a few decibels. What
the correction really tracks is $p_1/p_n$, the pressure the earlier stages
took out.

### A quiet trim has a lower limit

The table of Clause 1 holds the outlet of these trims, and the pipe after it,
to **Mach 0.2**, where a standard trim has 0.3, and NOTE 4 of 6.4 puts a figure
on it: with the outlet at Mach 0.3 the errors may exceed 5 dB. The library cannot tell which trim it was handed, since
a cage is a flow coefficient and a style modifier like any other valve, so say
it with `trim_type`. It moves no level; it selects the limit the warning uses.

```python
import warnings
from phonometry import noise_control

def run(trim_type):
    """Column 3 of Table A.1, whose outlet the annex prints at Mach 0.27."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        found = noise_control.valve_aerodynamic_noise(
            noise_control.GasStream(
                mass_flow=2.59, inlet_pressure_pa=1.0e6,
                outlet_pressure_pa=4.8e5, inlet_density=5.3,
                inlet_temperature_c=176.85, specific_heat_ratio=1.22,
                molar_mass_kg_kmol=19.8,
            ),
            noise_control.ValveTrim(
                flow_coefficient=90.0,
                style_modifier=noise_control.valve_style_modifier(0.00137, 0.181, 6),
                pressure_recovery=0.792 / 0.984, outlet_diameter_m=0.1,
                efficiency_correction=-3.8, strouhal_number=0.2,
                trim_type=trim_type,
            ),
            noise_control.DownstreamPipe(
                internal_diameter_m=0.2031, wall_thickness_m=0.008, density=8000.0
            ),
        )
    return round(found.outlet_mach, 2), [w.category.__name__ for w in caught]

print(run("standard"))          # (0.27, [])
print(run("noise_reducing"))    # (0.27, ['ValveNoiseWarning'])
```

The answer to the warning is the same as for a standard trim: an `expander`,
which adds the outlet as Clause 7 does. A trim of Clause 6 left at the default
is held to 0.3, so between the two limits nothing is said about it. The trim
of example 7 is one of these, and its outlet runs at the printed Mach 0.16,
inside both.

## What this guide covers

- **Covered.** IEC 60534-8-3:2010, Clause 5, Clause 6 and the outlet-flow half of Clause 7,
  against all seven worked examples of Annex A. Clause 5 for a valve with
  standard trim: the
  pressure ratios of 5.1 and 5.2 with the five regimes they define, the valve
  style modifier and jet diameter of 5.3, the regime-dependent stream power,
  acoustical efficiency and peak frequency of Table 3, the internal level at the
  pipe wall of Equation (18), the third-octave spectrum of Equation (19), the
  pipe transmission loss of 5.5 with its ring and coincidence frequencies, and
  the external level of 5.6 in bands and as one A-weighted number. Clause 6 for
  a trim built to be quiet: the drilled cage of 6.2 with Equation (26), the
  multistage substitution of 6.3 with Equations (27) to (29) and its NOTE 3
  branch, the stage correction of Equation (31), and the multipath multistage
  case of 6.4. And Clause 7 for the flow leaving the valve outlet once it or the
  pipe passes its limit, Mach 0.3 or 0.2 by the trim, with the transition piece,
  its stream power and efficiency, and Equation (43), which adds it to the trim
  inside the pipe.

  Clause 1 makes the method valid only for steel and steel alloy pipes. The
  introduction puts it within 5 dB(A) of most of the laboratory data, taken
  mainly with air at up to 18.3 bar upstream, and says that the uncertainty grows
  at extreme temperatures, far from atmospheric pressure downstream and near the
  critical point. The library computes a pipe of another material from the
  density and the speed of sound it is given, and that lies outside the standard.

- **Not covered yet.** The experimentally determined efficiency factors of Clause 8, which are a
  laboratory procedure rather than a calculation; Clause 9, which combines a
  valve with two or more fixed-area stages installed downstream of it. The
  hydrodynamic case, where the fluid is a liquid and the sources are the
  turbulence of the jet and the cavitation that joins it once the corrected
  threshold is passed, is IEC 60534-8-4 and has
  [a page of its own](valve-cavitation.md).

## See also

- [Reactive Silencers](silencers.md): the
  four-pole chain that would be put downstream of a valve this loud.
- [Duct-Borne Noise](duct-path.md): the same
  question for a ventilation system, where the source is a fan rather than a
  jet.
- [HVAC Noise (VDI 2081)](vdi2081-air-systems.md):
  another chain that ends in a level rather than in a sound power.
- [Sound Power in a Duct](../emission/sound-power-in-duct.md):
  the ISO 5136 measurement of what a source puts into a pipe, which is the
  measured counterpart of what this page predicts.
- API reference:
  [`noise_control.valves`](https://phonometry.dev/reference/api/noise_control/valves/).

## References

- **International Electrotechnical Commission. (2010).** *Industrial-process control valves — Part 8-3: Noise considerations — Control valve aerodynamic noise prediction method* (IEC 60534-8-3:2010).
  The whole of this page: Clause 5 with its Tables 1, 3, 4, 5, 6 and 7, and the seven worked examples of Annex A.
- **International Electrotechnical Commission. (2014).** [*Electroacoustics — Octave-band and fractional-octave-band filters — Part 1: Specifications*](https://webstore.iec.ch/en/publication/5063) (IEC 61260-1:2014).
  The 33 one-third-octave bands from 12.5 Hz to 20 kHz that Table 5 indexes and every spectrum on this page is carried on.
- **Reethof, G., & Ward, W. C. (1986).** A theoretically based valve noise prediction method for compressible fluids. *Journal of Vibration, Acoustics, Stress, and Reliability in Design*, *108*(3), 329-338. <https://doi.org/10.1115/1.3269349>
  Where the five regimes and the acoustical efficiency of each of them come from.
