#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Sea water: the density this library had nowhere before, and its two pressures.

The oracle is Ainslie, *Principles of Sonar Performance Modelling* (Springer
2010): Equation (4.6) on printed folio 127 for the density, Equation (4.11) on
folio 128 for the absolute pressure, and the 1027 kg/m3 the book gives for the
standard ocean on folio 28.
"""

from __future__ import annotations

import dataclasses
import math
import warnings
from typing import TYPE_CHECKING

import pytest
from scipy.optimize import brentq

from phonometry import fluids, underwater

if TYPE_CHECKING:
    from collections.abc import Callable

#: Eq. (4.11) at the surface: 98 066.5 x 1.04, one atmosphere rather than zero.
_SURFACE_ABSOLUTE_PA = 101989.16


def test_the_two_pressures_answer_different_questions() -> None:
    """One is gauge in megapascals, the other absolute in pascals.

    They differ by a factor of a million and an offset of an atmosphere, which
    is why each name carries its unit and its datum. At the surface the gauge
    one is zero by definition and the absolute one is an atmosphere.
    """
    assert fluids.depth_to_gauge_pressure_mpa(depth_m=0.0) == pytest.approx(
        0.0, abs=1e-12
    )
    assert fluids.depth_to_absolute_pressure_pa(depth_m=0.0) == pytest.approx(
        _SURFACE_ABSOLUTE_PA, abs=1e-6
    )


def test_density_reproduces_the_standard_ocean() -> None:
    """Folio 28: the density of sea water under the book's representative
    conditions, 10 degC and salinity 35 at the surface, is 1027 kg/m3.
    """
    rho = fluids.sea_water_density(
        temperature_c=10.0,
        salinity_psu=35.0,
        static_pressure_pa=fluids.depth_to_absolute_pressure_pa(depth_m=0.0),
    )
    assert round(rho) == 1027


def test_the_pressure_term_is_small_but_present() -> None:
    """4.3e-7 per pascal: an atmosphere is worth 0.044 kg/m3.

    Small enough to be invisible against any tolerance in this library, and the
    reason the book's own folio 177 disagrees with its Equation (4.6) by
    exactly that much.
    """
    at_surface = fluids.sea_water_density(
        temperature_c=23.0, salinity_psu=35.0, static_pressure_pa=_SURFACE_ABSOLUTE_PA
    )
    without_the_term = fluids.sea_water_density(
        temperature_c=23.0, salinity_psu=35.0, static_pressure_pa=1.0
    )
    assert at_surface - without_the_term == pytest.approx(0.0439, abs=1e-4)


def test_density_falls_with_temperature_and_rises_with_salt_and_depth() -> None:
    """The three signs Equation (4.6) prints."""
    base = {"salinity_psu": 35.0, "static_pressure_pa": _SURFACE_ABSOLUTE_PA}
    assert fluids.sea_water_density(
        temperature_c=25.0, **base
    ) < fluids.sea_water_density(temperature_c=5.0, **base)
    assert fluids.sea_water_density(
        temperature_c=10.0, salinity_psu=38.0, static_pressure_pa=_SURFACE_ABSOLUTE_PA
    ) > fluids.sea_water_density(temperature_c=10.0, **base)
    deep = fluids.depth_to_absolute_pressure_pa(depth_m=4000.0)
    assert fluids.sea_water_density(
        temperature_c=10.0, salinity_psu=35.0, static_pressure_pa=deep
    ) > fluids.sea_water_density(temperature_c=10.0, **base)


def test_sea_water_gives_a_fluid_that_says_where_it_came_from() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        water = fluids.sea_water(temperature_c=10.0)
    assert isinstance(water, fluids.Fluid)
    assert round(water.density) == 1027
    assert water.speed_of_sound == pytest.approx(1489.832, abs=1e-3)
    assert water.characteristic_impedance == pytest.approx(
        water.density * water.speed_of_sound, rel=1e-15
    )
    assert "Ainslie" in water.model
    assert water.composition["salinity_psu"] == pytest.approx(35.0)


@pytest.mark.parametrize(
    "quantity",
    ["heat_capacity_ratio", "viscosity", "thermal_diffusivity", "thermal_conductivity"],
)
def test_sea_water_refuses_what_no_source_here_prints(quantity: str) -> None:
    """Air has these and water does not, and the type says so rather than
    returning a number nobody printed. This is the case the accessor exists
    for.
    """
    water = fluids.sea_water(temperature_c=10.0)
    with pytest.raises(fluids.FluidPropertyUnavailableError, match="Ainslie"):
        getattr(water, quantity)


@pytest.mark.parametrize("model", ["unesco", "del_grosso", "mackenzie", "medwin"])
def test_every_sound_speed_model_still_reaches_the_fluid(model: str) -> None:
    """The four fits are competing answers to one question, so the constructor
    takes a model where air's does not.
    """
    water = fluids.sea_water(temperature_c=10.0, sound_speed_model=model)
    assert 1400.0 < water.speed_of_sound < 1600.0


# The domain of each equation. UNESCO: Wong & Zhu (1995), printed p. 1733, to 1000 bar.
# Del Grosso, to 1000 kg/cm2, and Medwin: Etter (2003), Table 2.1, printed p. 26.
# Mackenzie: the same table and Ainslie (2010), Eq. (4.22), printed p. 144.
# (temperature_c, salinity_psu, depth_m); at the 45 degrees of latitude of the
# default the depths of the first two are 999 bar and 999 kg/cm2 of gauge pressure.
_DOMAINS = {
    "unesco": ((0.0, 40.0), (0.0, 40.0), (0.0, 9690.0)),
    "del_grosso": ((0.0, 35.0), (29.0, 43.0), (0.0, 9506.0)),
    "mackenzie": ((-2.0, 30.0), (25.0, 40.0), (0.0, 8000.0)),
    "medwin": ((0.0, 35.0), (0.0, 45.0), (0.0, 1000.0)),
}


@pytest.mark.parametrize("model", _DOMAINS)
def test_the_ends_of_each_domain_are_silent(model: str) -> None:
    # A warning is an error in this suite, so the calls are the check.
    for temperature_c, salinity_psu, depth_m in zip(*_DOMAINS[model], strict=True):
        speed = fluids.sea_water_sound_speed(
            temperature_c, salinity_psu, depth_m, model=model
        )
        assert speed > 1300.0


@pytest.mark.parametrize("model", _DOMAINS)
@pytest.mark.parametrize("which", [0, 1])
def test_a_temperature_or_a_salinity_outside_the_domain_warns_once(
    model: str, which: int
) -> None:
    low, high = _DOMAINS[model][which]
    for asked in (low - 0.5, high + 0.5):
        if which == 1 and asked < 0.0:
            continue  # refused as a salinity before any domain
        state = [10.0, 35.0, 100.0]
        state[which] = asked
        with pytest.warns(
            fluids.FluidWarning, match=rf"{model}.*asked for {asked:g}"
        ) as caught:
            fluids.sea_water_sound_speed(*state, model=model)
        assert len(caught) == 1


@pytest.mark.parametrize(
    ("model", "depth_m", "named"),
    [
        ("unesco", 9710.0, r"pressure at depth of 0 to 1000 bar \(asked for 1001"),
        ("del_grosso", 9526.0, r"of 0 to 1000 kg/cm2 \(asked for 1001"),
        ("mackenzie", 8001.0, r"depth of 0 to 8000 m \(asked for 8001 m\)"),
        ("medwin", 1001.0, r"depth of 0 to 1000 m \(asked for 1001 m\)"),
    ],
)
def test_water_too_deep_for_the_equation_warns_once(
    model: str, depth_m: float, named: str
) -> None:
    # At 45 degrees of latitude 9710 m is 1001 bar and 9526 m is 1001 kg/cm2 of gauge
    # pressure, the other side of the ends the previous test holds silent.
    with pytest.warns(fluids.FluidWarning, match=named) as caught:
        fluids.sea_water_sound_speed(5.0, 35.0, depth_m, model=model)
    assert len(caught) == 1


def test_del_grosso_holds_in_the_warm_salty_water_it_is_printed_for() -> None:
    # Etter's Table 2.1 gives it to 35 degC, past the 30 degC its ITS-90 coefficients
    # were refitted on. The UNESCO equation, whose own range reaches 40 degC and a
    # salinity of 40, is the check there: their printed standard errors are 0.05 m/s
    # and 0.19 m/s.
    for salinity_psu in (29.0, 35.0, 40.0):
        warm = fluids.sea_water_sound_speed(35.0, salinity_psu, 0.0, model="del_grosso")
        unesco = fluids.sea_water_sound_speed(35.0, salinity_psu, 0.0)
        assert warm == pytest.approx(unesco, abs=0.24)


def test_polar_water_is_inside_mackenzie_and_outside_the_default() -> None:
    mackenzie = fluids.sea_water_sound_speed(-1.8, 35.0, 0.0, model="mackenzie")
    with pytest.warns(
        fluids.FluidWarning, match=r"0 to 40 degC \(asked for -1\.8 degC\)"
    ):
        default = fluids.sea_water_sound_speed(-1.8, 35.0, 0.0)
    assert default == pytest.approx(mackenzie, abs=0.3)


def test_sea_water_warns_once_and_only_when_it_answers() -> None:
    with pytest.warns(fluids.FluidWarning, match="-1.8 degC") as caught:
        fluids.sea_water(temperature_c=-1.8)
    assert len(caught) == 1
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        with pytest.raises(ValueError, match="salinity"):
            fluids.sea_water(temperature_c=-1.8, salinity_psu=-1.0)
    assert not seen


def test_impossible_states_are_refused() -> None:
    with pytest.raises(ValueError, match="'temperature_c' must be"):
        fluids.sea_water_density(
            temperature_c=-300.0, salinity_psu=35.0, static_pressure_pa=101325.0
        )
    with pytest.raises(ValueError, match="'salinity_psu' must be non-negative"):
        fluids.sea_water_density(
            temperature_c=10.0, salinity_psu=-1.0, static_pressure_pa=101325.0
        )
    with pytest.raises(ValueError, match="'depth_m' must be non-negative"):
        fluids.depth_to_absolute_pressure_pa(depth_m=-1.0)


@pytest.mark.parametrize("depth_m", [0.0, 1000.0, 5000.0])
@pytest.mark.parametrize("latitude_deg", [1e-9, 1.0, 45.0, 90.0])
def test_water_in_the_south_is_the_water_of_the_same_latitude_in_the_north(
    depth_m: float, latitude_deg: float
) -> None:
    """Both pressures read the latitude through the square of its sine.

    Leroy and Parthiot (1998) for the sound speed and Ainslie (2010), Eq.
    (4.11), printed p. 128, for the density: so the two hemispheres agree to the
    last bit, and only the record tells them apart.
    """
    north = fluids.sea_water(
        temperature_c=10.0, depth_m=depth_m, latitude_deg=latitude_deg
    )
    south = fluids.sea_water(
        temperature_c=10.0, depth_m=depth_m, latitude_deg=-latitude_deg
    )
    assert dict(south.properties) == dict(north.properties)
    assert south.static_pressure_pa == north.static_pressure_pa
    assert south.composition["latitude_deg"] == pytest.approx(-latitude_deg)
    assert north.composition["latitude_deg"] == pytest.approx(latitude_deg)


def test_the_south_pole_presses_more_than_the_equator() -> None:
    """The term in latitude of Eq. (4.11) at 1000 m, from its printed coefficients.

    98 066.5 x 0.102506 x 5.28e-3 x 1000 = 53 077 Pa: a southern latitude taken
    for the default or for nought would not show it.
    """
    pole, equator = (
        fluids.sea_water(temperature_c=10.0, depth_m=1000.0, latitude_deg=latitude_deg)
        for latitude_deg in (-90.0, 0.0)
    )
    assert pole.static_pressure_pa - equator.static_pressure_pa == pytest.approx(
        98066.5 * 0.102506 * 5.28e-3 * 1000.0, abs=1e-3
    )


def _leroy_parthiot_mpa(depth_m: float, latitude_deg: float) -> float:
    """Leroy and Parthiot (1998), the standard ocean, from its printed coefficients.

    The pressure at 45 degrees, h45(Z), scaled by the gravity of the latitude:
    h45(Z) (g - 2e-5 Z) / (9.80612 - 2e-5 Z), with
    g = 9.7803 (1 + 5.3e-3 sin^2).
    """
    z = depth_m
    at_45 = 1.00818e-2 * z + 2.465e-8 * z**2 - 1.25e-13 * z**3 + 2.8e-19 * z**4
    gravity = 9.7803 * (1.0 + 5.3e-3 * math.sin(math.radians(latitude_deg)) ** 2)
    return at_45 * (gravity - 2e-5 * z) / (9.80612 - 2e-5 * z)


@pytest.mark.parametrize(
    ("latitude_deg", "printed_mpa"), [(0.0, 10.079660), (-90.0, 10.133192)]
)
def test_the_gauge_pressure_reads_the_latitude(
    latitude_deg: float, printed_mpa: float
) -> None:
    """At 1000 m h45 is 10.106325 MPa, and the gravity takes it to these two."""
    assert _leroy_parthiot_mpa(1000.0, latitude_deg) == pytest.approx(
        printed_mpa, abs=1e-6
    )
    assert fluids.depth_to_gauge_pressure_mpa(
        depth_m=1000.0, latitude_deg=latitude_deg
    ) == pytest.approx(printed_mpa, abs=1e-6)


def _speeds_at(model: str, depth_m: float, latitude_deg: float) -> list[float]:
    """The sound speed of one point by the three calls that take a latitude."""
    return [
        fluids.sea_water_sound_speed(
            10.0, 35.0, depth_m, model=model, latitude_deg=latitude_deg
        ),
        fluids.sea_water(
            temperature_c=10.0,
            depth_m=depth_m,
            latitude_deg=latitude_deg,
            sound_speed_model=model,
        ).speed_of_sound,
        underwater.sound_speed_profile(
            [0.0, depth_m], 10.0, 35.0, model=model, latitude=latitude_deg
        ).speeds_of_sound[-1],
    ]


@pytest.mark.parametrize("model", ["unesco", "del_grosso"])
@pytest.mark.parametrize("latitude_deg", [0.0, -90.0])
def test_the_sound_speed_is_the_one_of_the_pressure_at_that_latitude(
    model: str, latitude_deg: float
) -> None:
    """These two equations read a pressure, so equal pressures give equal speeds.

    The 1000 m of the equator weigh what 997.36 m do at 45 degrees, and those of
    the south pole what 1002.64 m do. That depth is solved here from the printed
    pressure formula. A latitude lost on the way moves the speed by 0.044 m/s.
    """
    asked = _leroy_parthiot_mpa(1000.0, latitude_deg)
    same_pressure_m = brentq(
        lambda z: _leroy_parthiot_mpa(z, 45.0) - asked, 900.0, 1100.0, xtol=1e-9
    )
    expected = fluids.sea_water_sound_speed(10.0, 35.0, same_pressure_m, model=model)
    assert _speeds_at(model, 1000.0, latitude_deg) == pytest.approx(
        [expected] * 3, abs=1e-6
    )


@pytest.mark.parametrize("model", ["mackenzie", "medwin"])
def test_the_equations_of_a_depth_read_no_latitude(model: str) -> None:
    """Mackenzie and Medwin print the depth itself, the same at every latitude."""
    default = fluids.sea_water_sound_speed(10.0, 35.0, 1000.0, model=model)
    for latitude_deg in (0.0, -90.0):
        assert _speeds_at(model, 1000.0, latitude_deg) == pytest.approx(
            [default] * 3, abs=1e-9
        )


def _sound_speed_at(model: str) -> Callable[[float], object]:
    return lambda latitude_deg: fluids.sea_water_sound_speed(
        10.0, 35.0, 1000.0, model=model, latitude_deg=latitude_deg
    )


#: The five calls that take a latitude, and what each names it. The sound speed
#: is asked of every model, for two of them take the depth and read no latitude.
_ASKED_OF_A_LATITUDE: list[tuple[str, Callable[[float], object], str]] = [
    (
        "depth_to_gauge_pressure_mpa",
        lambda latitude_deg: fluids.depth_to_gauge_pressure_mpa(
            depth_m=1000.0, latitude_deg=latitude_deg
        ),
        "latitude_deg",
    ),
    (
        "depth_to_absolute_pressure_pa",
        lambda latitude_deg: fluids.depth_to_absolute_pressure_pa(
            depth_m=1000.0, latitude_deg=latitude_deg
        ),
        "latitude_deg",
    ),
    *(
        (f"sea_water_sound_speed-{model}", _sound_speed_at(model), "latitude_deg")
        for model in _DOMAINS
    ),
    (
        "sea_water",
        lambda latitude_deg: fluids.sea_water(
            temperature_c=10.0, depth_m=1000.0, latitude_deg=latitude_deg
        ),
        "latitude_deg",
    ),
    (
        "sound_speed_profile",
        lambda latitude: underwater.sound_speed_profile(
            [0.0, 1000.0], 10.0, 35.0, latitude=latitude
        ),
        "latitude",
    ),
]


@pytest.mark.parametrize(
    ("ask", "named"),
    [case[1:] for case in _ASKED_OF_A_LATITUDE],
    ids=[case[0] for case in _ASKED_OF_A_LATITUDE],
)
def test_a_latitude_past_a_pole_is_refused_by_the_name_the_caller_wrote(
    ask: Callable[[float], object], named: str
) -> None:
    for pole in (-90.0, 90.0):
        ask(pole)
    for nowhere in (-90.001, 90.001, float("nan")):
        with pytest.raises(
            ValueError, match=f"^'{named}' must be a latitude from -90 to 90 degrees"
        ):
            ask(nowhere)


def test_a_salinity_is_still_no_coordinate() -> None:
    """The south excuses the sign of the latitude and of nothing else."""
    south = fluids.sea_water(temperature_c=10.0, latitude_deg=-45.0)
    with pytest.raises(ValueError, match="'salinity_psu' must be non-negative"):
        fluids.sea_water(temperature_c=10.0, salinity_psu=-1.0, latitude_deg=-45.0)
    for amount in ("salinity_psu", "depth_m"):
        with pytest.raises(ValueError, match=rf"'composition\['{amount}'\]'"):
            dataclasses.replace(south, composition={**south.composition, amount: -1.0})
