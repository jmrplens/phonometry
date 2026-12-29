#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Sea water: the density this library had nowhere before, and its two pressures.

The oracle is Ainslie, *Principles of Sonar Performance Modelling* (Springer
2010): Equation (4.6) on printed folio 127 for the density, Equation (4.11) on
folio 128 for the absolute pressure, and the 1027 kg/m3 the book gives for the
standard ocean on folio 28.
"""

from __future__ import annotations

import warnings

import pytest

from phonometry import fluids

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
