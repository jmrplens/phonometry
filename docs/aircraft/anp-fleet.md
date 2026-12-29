<!-- Written by `make llms` from site/src/content/docs/aircraft/anp-fleet.mdx: edit that page and its Spanish twin, then run `make llms`. -->

← [Documentation index](../README.md) · Published at https://phonometry.dev/aircraft/anp-fleet/

# The ANP fleet database

[Airport Noise (ECAC Doc 29)](airport-noise.md) computes an
event level from a noise-power-distance table and a flight path. That guide
supplies both by hand, which is what you want while learning the method and
what you never want afterwards: for a real study the numbers come from the
**Aircraft Noise and Performance (ANP)** database that EASA and EUROCONTROL
publish for the aircraft types actually flying.

That database ships with phonometry. This guide is the bridge between it and
the Doc 29 functions: how to open it, what one aircraft record holds, and how
to go from an aircraft identifier to an event level or a contour without
writing a table yourself.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_anp_records_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/diagram_anp_records.svg" alt="Three bands. Top: one aircraft in the ANP tables. A dashed box for the substitutions table the ANP website keeps says the A320neo, which the database lacks, is modelled by the A320-211 with either 6.7 dB taken off the A320-211 departure NPD levels or each A320neo departure counted as 0.21 of one, and points to the Aircraft.csv record of the A320-211: a two-engine jet in the large weight class, NPD_ID CFM565, power parameter corrected net thrust in pounds, wing-mounted engines. From NPD_ID an arrow leads to the NPD table, drawn as a grid of four power settings from 12 000 to 22 500 lb by ten slant distances, with the four cells at 19 000 and 22 500 lb and 2 000 and 4 000 ft outlined and filled with their levels. From the aircraft identifier a second arrow leads to the trajectory tables: a dashed fixed-point profile table with no rows for this aircraft, or the departure procedural steps of profile DEFAULT at stage length 1, with the default weight and the engine and aerodynamic coefficients. Middle, left: the third of the ten profile segments in its plane with a receiver O. The segment is 1 236 m long, the foot of the perpendicular lies 676 m along it and O is 612 m from it. Middle, right: the first 5 km of the departure flown at sea level, with the ground roll, the segment climbing from 305 m to 392 m, the change from take-off to climb thrust, and the receiver 3 000 m along the track and 500 m to the side. Bottom: three boxes chain the NPD lookup of 89.3 dB, the segment corrections that bring it to 88.0 dB and the energy sum of the ten profile segments, 89.0 dB at O, above the segment level and event level equations" width="100%"></picture>

*One aircraft, from its record to one number. A type the database lacks enters
at the top, through a proxy the ANP website recommends and an adjustment you
apply yourself. The A320-211 ships no fixed-point departure, so its published
steps are flown at a sea-level aerodrome; the third of the ten profile segments
that result passes 612 m from a receiver 3 km down the track and 500 m to the
side, reads the four cells of the NPD table that surround 20 159 lb and 612 m,
and at 88.0 dB carries about four fifths of the sound energy of the 89.0 dB
event.*

## 1. Opening the database

`load_anp_database()` with no argument reads the copy shipped with the package.
Point it at a directory to read any other ANP CSV export instead. It
reads only the tables it needs, each from a regular file of 32 MiB at most
(the copy shipped with a package run from inside a zip archive is read as the
archive holds it), and refuses a cell that holds no finite number (`nan`, `inf`, `1e999`), or a
count (a stage length, a point or step number, a number of engines) that is
no whole one, with the table, the line and the column, before anything is
computed from it.

```python
from phonometry import aircraft

db = aircraft.load_anp_database()
print(len(db.aircraft_ids))          # 155 aircraft types
ac = db.aircraft("747100")
print(ac.description)                # Boeing 747-100 / JT9DBD
print(ac.engine_type, ac.n_engines, ac.weight_class)
print(ac.power_parameter, ac.mounting)   # CNT (lb) wing
```

The sibling guides import the module as `aircraft` and call
`aircraft.event_level(...)` on it; here `ac` is one **record** out of the
database, and its `event_level` and `noise_contour` are those same functions
with the NPD tables and the default profile already filled in. Keeping the two
apart matters if you concatenate snippets from both pages.

An `ANPAircraft` describes itself with the engine type and count and the weight
class of the ANP table, which is `Small`, `Large` or `Heavy` and not an ICAO wake
turbulence category, and carries two fields you will use directly.

The **power parameter** names the quantity the NPD table is indexed by. It
matters because it is not a force in newtons but whatever the manufacturer
tabulated against, corrected net thrust in pounds for every jet and a percentage
of the maximum static thrust for 17 propeller aircraft, so a power you pass to
`level` has to be in those units.

The engine **mounting** is the one field of the record that the Doc 29 chain
itself reads. It is derived from the ANP lateral directivity identifier and is
one of `"wing"`, `"fuselage"` or `"propeller"`, which selects the
engine-installation correction that the
[airport-noise guide](airport-noise.md) applies by hand.
The choice is not cosmetic: at small depression angles wing and fuselage
mountings differ by more than a decibel, propellers take none of that
correction, and the shipped fleet splits 70 / 55 / 30 across the three. In an
export of your own the identifier has to be one that Doc 29 gives, `Wing`,
`Fuselage` or `Prop`, or `Wing-mounted` or `Fuselage-mounted` in full, whatever
the capitals. `load_anp_database` refuses a blank or any other label and names
the cell. A table without the column is read, and `aircraft` then refuses each
aircraft: the table that EASA publishes as version 9 heads that column `Wing`, so
write `Lateral Directivity Identifier` over it.

### Finding your aircraft

The identifiers are the ANP database's own. They are close to an ICAO type
designator but not the same thing, because a type appears once per engine
variant: `A320-232` is the IAE-engined A320 and `747100` the JT9D-engined
747-100. Search the descriptions to find yours rather than guessing the string:

```python
from phonometry import aircraft

db = aircraft.load_anp_database()
for aid in db.aircraft_ids:
    rec = db.aircraft(aid)
    if "A320" in rec.description:
        print(aid, "|", rec.description, "|", rec.engine_type, "|", rec.mounting)
# A320-211 | Airbus A320-211 / CFM56-5A1 | Jet | wing
# A320-232 | Airbus A320-232 / V2527-A5 | Jet | wing
```

Match the engine variant before anything else: it changes the NPD levels by more
than any of the per-segment corrections.

### When your aircraft is not in the database

Every real movement list contains types the database does not hold, and the
accepted remedy is **substitution** by an acoustically and operationally similar
type, not invention. Match on engine type and count first, then on weight class
and engine mounting, because those change the *shape* of the answer rather than
shifting it; check that the substitute's `power_parameter` is the same quantity
as the original's, since a table indexed by corrected net thrust in pounds
cannot take power settings computed for one indexed by anything else. Record the
substitution with the results (it is a modelling assumption, not a detail). The
same reasoning applies one level down: a type whose NPD curves are tabulated but
whose trajectory is not (see section 3) is usually better modelled with a
substitute *trajectory* and its own NPD table than by substituting the whole
aircraft.

## 2. The noise-power-distance curves

`npd_curves` returns the tabulated NPD surface for one operation (`"D"` for
departure, `"A"` for arrival) and one metric (`"SEL"` or `"LAmax"`): a level for
each combination of engine power setting and slant distance. Between the
tabulated nodes the Doc 29 interpolation is logarithmic in distance and linear
in power, which is what the curves below draw.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_npd_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_npd.svg" alt="Noise-power-distance curves of a Boeing 747-100 for three tabulated thrust settings, each level falling with slant distance on a logarithmic axis, with markers on the tabulated nodes" width="82%"></picture>

*The three tabulated thrust settings are close to parallel: power mostly shifts
the level, while distance sets the shape. The fall is close to the
inverse-square rate at short range and steepens at long range as absorption
accumulates, and the markers are the only distances at which the database
asserts anything: everything between them is Doc 29 interpolation.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import aircraft

ac = aircraft.load_anp_database().aircraft("747100")
curves = ac.npd_curves("D", "SEL")

fig, ax = plt.subplots(figsize=(10, 6))
curves.plot(ax=ax)
ax.set_title(f"ANP NPD Curves - {ac.description} (SEL, departure)")
ax.text(0.02, 0.06,
        f"power parameter: {ac.power_parameter}\n"
        "markers: tabulated NPD nodes",
        transform=ax.transAxes, va="bottom", fontsize=9)
plt.show()
```

</details>

```python
from phonometry import aircraft

aircraft.load_anp_database().aircraft("747100").npd_curves("D", "SEL").plot()
```

To read a single value rather than draw the family, `level` interpolates at any
power and distance:

```python
from phonometry import aircraft

curves = aircraft.load_anp_database().aircraft("A320-232").npd_curves("D", "SEL")
print(curves.powers)                       # [10000. 14000. 19000. 23000.] lb
print(curves.level(19000.0, [304.8, 1000.0, 3000.0]))
```

The record's `power_parameter` names those units: never assume newtons. A power
far outside `powers` is extrapolated, and gives an `AirportNoiseWarning` once the
level is more than 5 dB from the one at the nearest tabulated power (section 5
says why).

The distances are metres. The database tabulates them in feet, at the ten Doc 29
nodes from 200 ft to 25000 ft, and this bridge converts on read so everything
downstream stays in SI.

## 3. The default trajectory

An aircraft record also carries default trajectories. `profile` returns one as a
Doc 29 flight path: an `(N, 5)` array of along-track, lateral and vertical
position plus the power setting and true airspeed, with boolean masks marking
which segments are the takeoff ground roll or the landing rollout.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_profile_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_profile.svg" alt="Default departure profile of a Boeing 747-100: altitude against along-track distance, rising from the runway through eleven fixed points, with the ground-roll points marked at zero altitude" width="82%"></picture>

*The first points sit at zero altitude and are the ground roll. What follows is
the climb gradient, and it is the gradient rather than the level that decides
the contour, because it fixes the slant distance at every receiver; the same
aircraft at a longer stage length is heavier and climbs more slowly, so its
footprint is longer and wider.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import aircraft

ac = aircraft.load_anp_database().aircraft("747100")
profile = ac.profile("D", stage_length=1)

fig, ax = plt.subplots(figsize=(10, 6))
profile.plot(ax=ax)
ax.set_title(f"ANP Default Departure Profile - {ac.description}")
ax.text(0.98, 0.06,
        f"stage length {profile.stage_length}, "
        f"{profile.path.shape[0]} fixed points",
        transform=ax.transAxes, va="bottom", ha="right", fontsize=9)
plt.show()
```

</details>

```python
from phonometry import aircraft

profile = aircraft.load_anp_database().aircraft("747100").profile("D", stage_length=1)
print(profile.profile_id, profile.stage_length, profile.path.shape)   # DEFAULT 1 (11, 5)
profile.plot()
```

The **stage length** selects the trip-distance bin: a longer stage means more
fuel, more weight and a shallower climb, so the same aircraft has one profile
per bin. Doc 29 Vol. 2 Appendix G3.5 defines the bins by trip length in nautical
miles: 1 is 0-500, 2 is 500-1 000, 3 is 1 000-1 500, 4 is 1 500-2 500, 5 is
2 500-3 500, 6 is 3 500-4 500, 7 is 4 500-5 500, and so on in 1 000 nmi steps to
10 (7 500-8 500), with 11 for anything longer and "M" for maximum range at
maximum take-off mass. The take-off weight of each profile is computed at the
bin's representative range, defined as the minimum plus 70 % of the span, so
bin 1 is weighed at 350 nmi and bin 4 at 2 200 nmi. Not every aircraft flies
every bin, and the shipped fixed-point profiles cover stage lengths 1 to 7 for
departures and 1 only for arrivals.

A **fixed-point** profile is a trajectory ready to fly, and most ANP entries do
not carry one: they describe their departures as procedural steps instead (climb
at this rate to that altitude, accelerate, retract flaps), which have to be flown
through a flight-mechanics performance model before they become a path. Of the
155 aircraft in the shipped database only 13 have a fixed-point *departure*
profile and 20 a fixed-point *arrival* profile; section 4 flies the rest. Asking
for a fixed-point profile that does not exist raises a `KeyError` naming the
stage lengths that do, which is also how to discover the bins an aircraft
actually ships:

```python
from phonometry import aircraft

db = aircraft.load_anp_database()
for identifier, operation, stage in (("A320-232", "D", 1), ("747100", "D", 9)):
    try:
        db.profile(identifier, operation, stage)
    except KeyError as exc:
        print(exc)
# ... 'A320-232', operation 'D', stage length 1 (available stage lengths: [])
# ... '747100', operation 'D', stage length 9 (available: [1, 2, 3, 4, 5, 6])
```

An empty list means the type has no fixed-point profile at all and needs a
trajectory flown for it; a non-empty one means you asked for a bin this aircraft
does not fly. NPD curves, on the other hand, are tabulated for every aircraft in
the database.

## 4. Flying a published procedure

A procedure is not a trajectory, and that is the whole of the difficulty. Its
steps say what the aeroplane does, not where it goes: climb at this rate to that
altitude, accelerate to that speed, change to climb thrust. Where those
instructions put it over the ground depends on the field, because the same steps
flown from a hot runway high above sea level reach 10 000 ft much further out
than from a cold one at the coast. There is nothing to tabulate, which is why
the database ships the steps and not the points.

`flight_profile` flies them, through the [ECAC Doc 29 Vol. 2 Appendix
B](https://phonometry.dev/reference/api/aeroacoustics/flight-performance/) flight
performance model. It requires an `aerodrome`, because it computes the
trajectory and the trajectory depends on the field, where `profile` returns an
already tabulated fixed-point one and needs no such argument. It works in the
standard's own units: feet, knots and pounds.

```python
from phonometry import aircraft

sea_level = aircraft.Aerodrome(elevation_ft=0.0)
flown = aircraft.load_anp_database().flight_profile(
    "A320-211", "departure", aerodrome=sea_level, stage_length=1
)
print(len(flown.points), round(flown.distance_ft[-1]), flown.altitude_ft[-1])
# 11 79423 10000.0
flown.plot()
```

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_procedural_profile_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_procedural_profile.svg" alt="Departure profile of an Airbus A320-211 synthesised from its published procedural steps: height climbing to 10 000 ft against along-track distance, with corrected net thrust on a second axis falling through the ground roll and stepping down at the change to climb thrust" width="82%"></picture>

*The A320-211 ships no fixed-point departure profile at all, so this is the only
way to fly it. The shaded band is the take-off ground roll; the dotted line is
where the procedure changes from take-off to climb thrust, a fall of 3 047 lb
per engine that the height curve barely registers. That is what computing the
thrust buys over reading a trajectory: nothing in the shape of the climb says
the engines were throttled back, and the noise says it plainly.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
from phonometry import aircraft

db = aircraft.load_anp_database()
airframe = db.aircraft("A320-211")
profile = db.flight_profile(
    "A320-211", "D", aerodrome=aircraft.Aerodrome(elevation_ft=0.0), stage_length=1
)

fig, ax = plt.subplots(figsize=(10, 6))
profile.plot(ax=ax)
fig.axes[-1].set_ylim(0.0, 1.35 * float(profile.corrected_net_thrust_lb.max()))
ax.set_title(f"Doc 29 Procedural Departure Profile - {airframe.description}", pad=12)
plt.show()
```

</details>

`procedural_profile` crosses back into the units the noise chain speaks,
returning the same `ANPProfile` a fixed-point lookup does. `event_level` and
`noise_contour` take an `aerodrome` for the same reason, so an aircraft that
publishes only steps enters the Doc 29 chain from its identifier alone. That
gives a trajectory and its levels to 309 of the database's 310 aircraft and
operation pairs, against the 33 that have a tabulated one.

The power of a flown path is the corrected net thrust per engine in the unit the
aircraft's NPD tables are indexed on, which its power parameter names (ECAC Doc
29, 5th ed., Vol. 2, G2, p. G-3): pounds where it is `CNT (lb)`, and for the 17
aircraft where it is `CNT (% of Max Static Thrust)` a percentage of the maximum
sea-level static thrust of the aircraft table, Eq. B-79 (p. B-47) solved for the
percentage. Capitals and spaces aside, those are the two spellings read: an
aircraft of an export of your own whose power parameter is blank or anything
else flies no procedure, and `procedural_profile` refuses it and names the cell.
It still has its NPD curves and its fixed-point profiles.

An engine at idle can brake more than it pushes, and then the corrected net
thrust is negative. At a sea-level aerodrome that happens on the default arrival
of 13 jets, among them the 737-800, the 737 MAX 8 and most of the Airbus types,
down to -1 862 lb per engine on the A330-301. The arrival of the ATR72 has no
idle step and goes below zero too, where a step slows the aircraft faster than
it would slow with no thrust. `flight_profile` and `procedural_profile` keep
that thrust, and `event_level` and `noise_contour` read the NPD tables at one
pound per engine wherever the power along a segment falls below it, which is
what Doc 29 asks for (5th ed., Vol. 2, section 4.2, p. 28), or at its percentage
where the table is in percent. A fixed-point profile of an export of your own is
read the same way, and one with a negative power in any other unit is refused.

```python
from phonometry import aircraft

db = aircraft.load_anp_database()
sea_level = aircraft.Aerodrome(elevation_ft=0.0)
descent = db.flight_profile("A320-211", "arrival", aerodrome=sea_level)
print(round(descent.corrected_net_thrust_lb.min(), 1))    # -595.8 lb
below = db.event_level(
    "A320-211", [-25_000.0, 0.0, 0.0], "arrival", aerodrome=sea_level
)
print(round(float(below.level), 1))    # 72.6 dB
```

`flight_profile` and `procedural_profile` fly the default weight of the stage
length on a departure and 90 % of the maximum landing weight on an arrival, or
the `weight_lb` you give them. It is in pounds, and a figure in kilograms off
a load sheet, taken as pounds, is less than half the real weight: the A320-232
at 60 282 lb instead of 132 900 lb climbs so steeply that its departure reads
70.8 dB of SEL 6.5 km along the track, not 80.0 dB. Doc 29 calls its
coefficients adequate "for air temperatures up to 43 °C, aerodrome altitudes up
to 6,000 ft and across the range of weights specified in the ANP database" (5th
ed., Vol. 2, B1, p. B-4), so a profile flown outside that is still given, with
a `FlightProfileWarning`. The weights the database specifies for an aircraft
are its default take-off weights, its maximum take-off and landing weights and
that 90 %; the range runs from the lightest of them all to the heaviest
take-off weight for a departure and to the maximum landing weight for an
arrival, with half a per cent of rounding at each end. A landing at less than
90 % of the maximum weight is common, and in most aircraft it is warned about,
but it moves a level little: 0.6 dB in the median aircraft 6.5 km before the
threshold for a weight 20 % lower, because the approach path stays, and what
changes is the thrust and, near the threshold, the speed. `event_level` and
`noise_contour` take no weight, and warn about the aerodrome alone.

```python
from phonometry import aircraft

db = aircraft.load_anp_database()
print(db.performance_aircraft("A320-232").takeoff_weights_lb[0])    # 132900.0

LB_PER_KG = 1 / 0.45359237
loaded = db.flight_profile(
    "A320-232",
    "departure",
    aerodrome=aircraft.Aerodrome(elevation_ft=0.0),
    weight_lb=62_000 * LB_PER_KG,    # 62 t is 136 687 lb, inside the range
)
```

```python
from phonometry import aircraft

hot_and_high = aircraft.Aerodrome(elevation_ft=5000.0, temperature_c=25.0)
level = aircraft.load_anp_database().event_level(
    "A320-211", [3000.0, 500.0, 0.0], "departure", aerodrome=hot_and_high
)
print(round(float(level.level), 1))    # 89.3 dB
```

One aerodrome, one atmosphere: the field's temperature and pressure reach the
Doc 29 impedance adjustment as well as the performance model, so a profile flown
on a 35 °C day is not corrected for 15 °C by omission. `temperature_c` and
`static_pressure_kpa` still override it where the two genuinely differ.

### A thrust that is not a rating

A published step names a rating, such as `MaxTakeoff` or `MaxClimb`, and the
rating implies the engine setting. For 75 of the jets and turboprops the database
also holds a `General` row, which gives the thrust as a function of the setting
the crew chooses (ECAC Doc 29, 5th ed., Vol. 2, B4.1, footnote 34, p. B-11):
$K_1\,\mathrm{EPR} + K_2\,\mathrm{EPR}^2$ is added to the thrust equation for an
engine set by its pressure ratio (Eq. B-9a, 49 rows), and
$K_3\,(N_1/\sqrt{\theta}) + K_4\,(N_1/\sqrt{\theta})^2$ for one set by its fan speed
(Eq. B-9b, 26 rows), where $\theta$ is the temperature ratio at the aeroplane. No
published procedure uses them. A step of your own does, with
`engine_pressure_ratio` or with `fan_speed_percent`, which is $N_1$ in per cent as
the cockpit shows it:

```python
from phonometry import aircraft

airframe = aircraft.load_anp_database().performance_aircraft("737300")
steps = [
    aircraft.DepartureStep(
        step_type="Takeoff", thrust_rating="MaxTakeoff", flap_id="5"
    ),
    aircraft.DepartureStep(
        step_type="Climb",
        thrust_rating="MaxTakeoff",
        flap_id="5",
        end_altitude_ft=1000.0,
    ),
    aircraft.DepartureStep(
        step_type="Climb",
        thrust_rating="General",
        flap_id="5",
        end_altitude_ft=3000.0,
        fan_speed_percent=85.0,
    ),
]
flown = aircraft.departure_profile(
    airframe,
    steps,
    weight_lb=108_800.0,    # published for stage length 1
    aerodrome=aircraft.Aerodrome(elevation_ft=0.0),
)
print(round(flown.corrected_net_thrust_lb[-1]))    # 13301 lb, for 15142 at MaxClimb
```

Without its setting, or with the other one, the step is refused, because the rest
of the row gives no thrust an engine has: this 737-300 would hold 9 395 lb at
3 000 ft whatever its fan speed. The database does not print the range each fit was made
for. A setting on the side of the parabola where more of it gives less thrust is
refused too: above the turn in a pressure ratio fit, and below it in most fan
speed fits, which for this 737-300 is under a corrected 38 %. The fit of the
`A310-304` rises only above 48, so the aircraft has no `General` thrust at any
pressure ratio an engine has. The two coefficients in its pressure ratio columns
are those of a fan speed, since they give its rated climb thrust at 97. Only a
`General` step takes a setting: a step at any other rating is refused with one, and
so is a `Level` step, whose thrust is solved to hold the height and the speed, so
write it without a setting whatever its rating. No high-temperature thrust is
computed for a `General` step, whose setting is yours and not a rating that the air
temperature limits.

## 5. Straight to an event level or a contour

With both halves in the record, the aircraft can run the Doc 29 chain itself.
`event_level` places one flyover at a receiver, and `noise_contour` sweeps it
over a ground grid, each wiring the NPD curves and the default profile into the
functions the airport-noise guide builds by hand.

The observer is `(x, y, z)` in metres in the **runway frame**, and the origin
of that frame is not the airport boundary: $x$ runs along the runway centre
line with $x = 0$ at start of roll for a departure and at the landing threshold
for an arrival, so arrival profiles carry negative $x$ on final approach. The
shipped data says it plainly: `db.profile("747100", "D", 1).path[0]` starts at
$x = 0$ (brake release) and ends 39.5 km downrange, while
`db.profile("707", "A", 1).path[0]` starts at $x = -34.9$ km and ends 1.5 km
past the threshold, so the two frames are nearly 35 km apart. $y$ is the lateral
offset from the extended centre line, positive to starboard of the direction of
travel; its sign is what selects the depression-angle branch of the
banked-segment rule. $z$ is the receiver height above local ground, left at 0 in
these examples where Doc 29 measures at 1.2 m, normally a difference under a
decibel.

Three arguments decide the rest, and two of them are silent. The metric
defaults to the sound exposure level, with `"LAmax"` available on request; the
stage length defaults to 1, the shortest trip-distance bin and therefore the
steepest climb and the smallest footprint; and the optional `temperature_c` and
`static_pressure_kpa` re-reference the tabulated levels from the reference
specific acoustic impedance to the air at the aerodrome, defaulting to the 15
°C and 101.325 kPa of the standard atmosphere. That last pair is a bookkeeping
term and not a weather correction: at the standard atmosphere it is worth +0.07
dB, and it rarely exceeds a few tenths. The NPD levels still carry the
absorption of the atmosphere they were reduced to, so a hot dry aerodrome is not
modelled by passing its temperature alone. Pass its `relative_humidity_percent`
as well and the event and contour wiring recalculates both NPD tables for that
air by ECAC Doc 29 Vol. 2 Appendix D, with the aircraft's spectral class; left
unset, the tables stay in the AIR-1845 atmosphere they were normalised to.
[NPD data for the air at the airport](npd-atmosphere.md)
walks through that recalculation.

```python
from phonometry import aircraft

ac = aircraft.load_anp_database().aircraft("747100")
flyover = ac.event_level([3000.0, 500.0, 0.0], "D")
print(round(float(flyover.level), 1))     # 100.4 dB
```

That is the single-event sound exposure level of one 747-100 departure at a
receiver 3 km down the track and 500 m to the side of it. Move the receiver out
to 1 500 m lateral and it costs more than the extra distance alone, because the
lateral attenuation switches on as the elevation angle falls below 50°.

```python
import numpy as np
from phonometry import aircraft

ac = aircraft.load_anp_database().aircraft("747100")
contour = ac.noise_contour(
    "D",
    x=np.linspace(-2000.0, 12000.0, 40),
    y=np.linspace(-3000.0, 3000.0, 30),
)
print(contour.levels.shape)      # (30, 40): one SEL per grid point
contour.plot()
```

The grid is indexed `(y, x)`, which is why the shape is `(30, 40)` and not the
other way round. The cheapest check that the grid and the path are in the same
frame is that the maximum of the array agrees with an `event_level` call at the
grid point where it occurs.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_contour_dark.svg"><img src="https://raw.githubusercontent.com/jmrplens/phonometry/main/.github/images/anp_contour.svg" alt="Single-event sound exposure level contour of a Boeing 747-100 departure computed from the shipped ANP database, over a grid 14 km along the track by 6 km across it. The take-off ground roll is drawn as a thick bar on the runway and the default ground track as a dashed line along y equals zero; the footprint is loudest over the ground roll and the first part of the climb and stretches downrange, reaching about 8 km at the 95 dB contour and 12 km at the outermost one, and the event_level receiver at 3 km along the track and 500 m to the side is marked with its 100.4 dB single-event level" width="90%"></picture>

*The real 747-100 footprint, from the database's own NPD tables and default
departure profile: four lines of code, and nothing hand-written. It is narrower
and far more elongated than the teaching contour of the airport-noise guide,
because a real climb profile puts the aeroplane high quickly and the loud part
of the event stays close to the runway. The marked receiver is the
`event_level` call above, so the two halves of this section are the same
calculation at one point and at 1 200 of them.*

<details>
<summary>Show the code for this figure</summary>

```python
import matplotlib.pyplot as plt
import numpy as np
from phonometry import aircraft

ac = aircraft.load_anp_database().aircraft("747100")
profile = ac.profile("D", stage_length=1)
x = np.linspace(-2000.0, 12000.0, 40)
y = np.linspace(-3000.0, 3000.0, 30)

fig, ax = plt.subplots(figsize=(10, 5.5))
ac.noise_contour("D", x=x, y=y).plot(ax=ax)      # the plot works in kilometres
inside = profile.path[:, 0] <= x.max()
ax.plot(profile.path[inside, 0] / 1000.0, profile.path[inside, 1] / 1000.0,
        "k--", lw=1.4, label="default ground track")
ax.plot([3.0], [0.5], "o", ms=8,
        label=f"event_level receiver: SEL {float(flyover.level):.1f} dB")
ax.set_xlim(x.min() / 1000.0, x.max() / 1000.0)
ax.set_ylim(y.min() / 1000.0, y.max() / 1000.0)
ax.legend(loc="lower left", fontsize=8)
plt.show()
```

</details>

Everything these two return is the same result type the airport-noise guide
uses, so the plotting, the contour extraction and the per-segment breakdown all
work unchanged.

### When the power leaves the table

An NPD table covers the powers it was measured at, and many published flights go
past them. Doc 29 extrapolates in a straight line to any power, and tells users
to be "cautious of excessive power extrapolation leading to more than 5 dB
difference from the NPD envelope that may result in unrealistic noise levels"
(5th ed., Vol. 2, section 4.2, p. 28). `event_level` and `noise_contour` give the
level Doc 29 asks for and, when it is more than 5 dB from the one with every
power held at the nearest end of the table, an `AirportNoiseWarning` that names
the aircraft, the power, the range of the table and the decibels. It is the
level of the event that is compared, not each reading of the table: an aeroplane
that idles below its table far from your receiver changes nothing there, and is
not told of. A contour gives one warning, with how many of its points moved and
the furthest.

```python
import warnings

from phonometry import aircraft

db = aircraft.load_anp_database()
sea_level = aircraft.Aerodrome(elevation_ft=0.0)
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    level = db.event_level("DHC8", [300.0, 300.0, 0.0], "A", aerodrome=sea_level)
print(round(float(level.level), 1), caught[0].category.__name__)
# 62.0 AirportNoiseWarning
print(caught[0].message)
# ... at a power of 17.3786, and the NPD table of 'DHC8', in 'CNT (% of Max Static
# Thrust)', runs from 35 to 40. The level is extrapolated, and is 13.1 dB below ...
```

A power in the wrong unit is the first thing to rule out. In the shipped
database the units are right, and the warning says that the table is short for
that flight. With the default arguments, an SEL contour over the runway and
20 km of the path gives it for these aircraft at sea level in the standard
atmosphere:

| Flight | Aircraft | What leaves the table |
| --- | --- | --- |
| Arrival, below the table | `CNA206`, `CNA20T`, `PA28`, `PA31` | The tabulated profile rolls out at 1 000 rpm and the tables begin at 1 500 to 2 400 rpm: up to 7 to 34 dB beside the landing roll. |
| Arrival, below the table | `DHC7`, `DHC8`, `DHC830` | The tables hold 35 % and 40 % of the static thrust, and the descent and most of the landing roll are flown at 4 % to 26 %: up to 19 to 28 dB, over nearly the whole contour. |
| Arrival, below the table | `707320`, `720B`, `727QF`, `737N17`, `737N9`, `CIT3`, `CL600`, `CONCRD`, `DC1010`, `DC1030`, `DC1040`, `DC850`, `DC860`, `DC95HW`, `DHC6QP`, `EMB14L`, `HS748A`, `IA1125`, `L1011`, `L10115`, `LEAR25`, `LEAR35`, `MD81`, `MD82`, `MD83`, `MU3001` | The descent at low thrust and the end of the landing roll are under the lowest approach power tabulated: up to 5 to 12 dB where that part of the flight is what is heard. |
| Arrival, above the table | `737400`, `ATR72`, `CNA525C`, `CNA560U`, `CNA560XL`, `CNA680`, `CNA750` | The reverse thrust of the landing roll, 40 % to 76 % of the static thrust, or, for the `CNA750`, the thrust on final approach is over the highest power tabulated: up to 5 to 12 dB. |
| Departure, above the table | `767300`, `777200`, `7773ER`, `CNA182`, `CNA208`, `CNA500`, `DC870`, `EMB120`, `GIV`, `IA1125`, `LEAR35`, `PA30`, `PA42` | The take-off thrust is over the highest power tabulated: up to 5 to 16 dB around the runway. |
| Departure, below the table | `DHC8`, `DHC830` | The tables begin at 90 % of the static thrust, and the climb falls to about 65 %: up to 9 to 10 dB. |

The list and its decibels are those of a grid fine enough to settle them: points
every 5 m beside the runway and every 50 m out to 3 km from the path, and closer
around the ones that come near 5 dB. Five of the flights, the arrivals of the
`737400`, `ATR72`, `CNA525C` and `CNA680` and the departure of the `IA1125`, pass
5 dB only on a patch of 25 m to 160 m along the runway, which for the `ATR72` lies
1.1 km to 1.6 km to the side, so a coarser grid may step over it and say nothing.

The arrivals whose thrust falls below zero are read there at one pound per engine,
and none of them is in the list for it: over the runway and those 20 km, holding
that part of the flight at the end of the table moves the level by less than 3 dB.
One flown arrival is not judged, that of the `A350-941`, because the default call
has no contour of it: it has two procedures and asks for one.

The list moves with the question. A hot aerodrome shortens it and a high one
lengthens it, because both change the thrust; another stage length or `LAmax`
adds a few rows and drops others; and a single receiver gives the warning only where the
extrapolated part of the flight is what it hears. The level with the powers held
is a yardstick and not a better answer: idle really is quieter than the lowest
approach power in the table. What the warning says is that nothing was measured
there, so a result that turns on those levels needs another source.

## What this guide covers

- **Covered.** Opening the shipped EASA ANP database (or another ANP CSV export) with
  `load_anp_database`; what one aircraft record holds, including the power
  parameter its NPD table is indexed by and the engine mounting the Doc 29 chain
  reads; reading and interpolating the NPD surface with `npd_curves` and
  `level`; the default fixed-point trajectories and their stage-length bins; and
  running the Doc 29 single-event level and ground-grid contour from an aircraft
  identifier through `event_level` and `noise_contour`.

- **Covered.** The procedural-step profiles, which are how most ANP entries describe a
  departure, through the ECAC Doc 29 Vol. 2 Appendix B flight performance model:
  `flight_profile` flies a published procedure for an aerodrome and its weather,
  and `procedural_profile` hands the result to the Doc 29 chain as the same
  flight path a fixed-point profile produces.

- **Not covered.** Nothing of the database's own content: it is read, never written, and
  phonometry ships version 2.3 and does not update it.

## See also

Pages elsewhere on the site that this section leans on:

- [Airport Noise (ECAC Doc 29)](airport-noise.md): the method
  itself, built from a hand-written NPD table and flight path.
- [Aircraft noise: Effective Perceived Noise Level](aircraft-noise.md):
  the certification metric, which is measured rather than tabulated.
- API reference:
  [`aircraft.anp_fleet`](https://phonometry.dev/reference/api/aeroacoustics/anp-fleet/).

## References

- **European Civil Aviation Conference. (2016).** [*Report on standard method of computing noise contours around civil airports, Volume 2: Technical guide*](https://www.ecac-ceac.org/images/documents/ECAC-Doc_29_4th_edition_Dec_2016_Volume_2.pdf) (ECAC.CEAC Doc 29, 4th ed.).
  The NPD and profile conventions the database follows, and the single-event chain the aircraft records feed. The linked PDF is the free download; the volumes are catalogued on the ECAC documents page (<https://www.ecac-ceac.org/documents/ecac-documents-and-international-agreements>).
- **European Civil Aviation Conference. (2026).** [*Report on standard method of computing noise contours around civil airports, Volume 2: Technical guide*](https://www.ecac-ceac.org/documents/ecac-documents-and-international-agreements) (ECAC.CEAC Doc 29, 5th ed.).
  Section 4.2 (p. 28), for a negative thrust and for the caution on powers extrapolated more than 5 dB from the NPD envelope; Appendix B, the flight performance model that turns procedural steps into a trajectory, with Eq. B-79 for a thrust given as a percentage and Eq. B-9a and B-9b for one that is not a rating; G2 and Table G-1 for the power parameter. The volumes are catalogued on the ECAC documents page.
- **European Union Aviation Safety Agency. (2020).** [*Aircraft Noise and Performance (ANP) database, version 2.3*](https://www.easa.europa.eu/en/domains/environment/policy-support-and-research/aircraft-noise-and-performance-anp-data). EASA.
  The NPD tables, aircraft metadata and default fixed-point profiles this guide reads. The database is published by EASA and EUROCONTROL and shipped with phonometry; its provenance is recorded in aircraft/data/anp/PROVENANCE.md.
