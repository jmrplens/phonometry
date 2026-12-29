#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for the CNOSSOS-EU road traffic source (Annex II 2.2 + Appendix F).

Two independent kinds of oracle are used, and they are kept strictly apart.

**The equations** are pinned by the official European Commission test workbook
``CNOSSOS_ROAD_EMISSION_TEST.xlsx`` published on CIRCABC with the CNOSSOS-EU
source module, whose 4 875 cases were produced twice, once by the reference
emission DLL of DGMR and once by the independent implementation of Stapelfeldt
Ingenieurgesellschaft (see the *Testing of Emission DLL's for CNOSSOS-EU Road,
Rail and Industry Noise Sources* report, 7 July 2014). Sixty of those cases are
committed under ``tests/data/cnossos/`` together with the coefficient tables
they were computed with, which are the ones published in Commission Directive
(EU) 2015/996 and later superseded by (EU) 2021/1226. Feeding the shipped
equations that superseded coefficient set has to reproduce the workbook, and
that is what ``test_workbook_*`` asserts.

**The coefficient tables** cannot be pinned by the workbook, which predates the
2021 amendment, so they are pinned against a second, machine-made transcription
of the Official Journal text held in ``tests/reference_data/``.

Everything the workbook does not reach - the studded-tyre speed branches above
50 km/h, the gradient breakpoints, the 20 km/h floor - is anchored on the exact
closed forms of the published equations.
"""

from __future__ import annotations

import dataclasses
import functools
import math
import warnings
from typing import TYPE_CHECKING

import matplotlib as mpl

mpl.use("Agg")
import numpy as np
import pytest
import reference_data as ref

from phonometry import environment

#: The workbook prints levels rounded to 0.01 dB, so that is the whole budget.
WORKBOOK_TOLERANCE = 0.01
CATEGORIES: tuple[RoadVehicleCode, ...] = ("1", "2", "3", "4a", "4b")


from cnossos_road_oracle import coefficients_2015 as _coefficients_2015
from cnossos_road_oracle import surfaces_2015 as _surfaces_2015

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

    from phonometry.environment.sources.cnossos_road import RoadVehicleCode


@functools.cache
def _workbook_cases() -> list[dict[str, str]]:
    return ref.cnossos_road_workbook_cases()


def _run_case(case: dict[str, str]) -> environment.RoadEmissionResult:
    surfaces = _surfaces_2015()
    traffic = [
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory(c),
            flow_rate=float(case[f"q_{c}"]),
            speed_kmh=float(case[f"v_{c}"]),
            studded_fraction=0.5 if c == "1" else 0.0,
        )
        for c in CATEGORIES
    ]
    return environment.road_source_power(
        traffic,
        surface=surfaces[case["surface"]],
        temperature_c=float(case["temperature_c"]),
        road_slope_percent=float(case["gradient_pct"]),
        studded_months=float(case["studded_months"]),
        junction_distance=float(case["junction_distance_m"]),
        junction_type=environment.JunctionType(int(case["junction_type"])),
        coefficients=_coefficients_2015(),
    )


def test_workbook_data_is_complete() -> None:
    """The committed subset spans every surface, correction and category."""
    cases = _workbook_cases()
    assert len(cases) == 60
    assert len({c["surface"] for c in cases}) == 13
    assert len({(c["temperature_c"], c["studded_months"]) for c in cases}) == 4
    assert len({(c["gradient_pct"], c["junction_type"]) for c in cases}) == 5
    speeds = {float(c[f"v_{k}"]) for c in cases for k in CATEGORIES}
    assert speeds == {
        20.0,
        30.0,
        40.0,
        50.0,
        60.0,
        70.0,
        80.0,
        90.0,
        100.0,
        110.0,
        120.0,
        130.0,
    }


@pytest.mark.parametrize("case", _workbook_cases(), ids=lambda c: c["case"])
def test_workbook_band_levels(case: dict[str, str]) -> None:
    """Per-band line power against the CIRCABC road emission test workbook.

    Oracle: ``CNOSSOS_ROAD_EMISSION_TEST.xlsx`` (European Commission, CIRCABC,
    CNOSSOS-EU source module test set, 2014), evaluated with the Appendix F
    tables of Commission Directive (EU) 2015/996.
    """
    result = _run_case(case)
    expected = [float(case[f"lw_{band}"]) for band in ref.CNOSSOS_ROAD_BANDS]
    assert result.total_line_power == pytest.approx(expected, abs=WORKBOOK_TOLERANCE)


@pytest.mark.parametrize("case", _workbook_cases(), ids=lambda c: c["case"])
def test_workbook_total_level(case: dict[str, str]) -> None:
    """Unweighted energy sum over the eight bands, same workbook oracle."""
    result = _run_case(case)
    total = 10.0 * np.log10(np.sum(10.0 ** (result.total_line_power / 10.0)))
    assert total == pytest.approx(float(case["lw_total"]), abs=WORKBOOK_TOLERANCE)


# ---------------------------------------------------------------------------
# The shipped Appendix F tables against the Official Journal transcription.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("category", CATEGORIES)
def test_table_f1_matches_official_journal(category: RoadVehicleCode) -> None:
    """Table F-1 as replaced by (EU) 2021/1226 Annex point (19)(a)."""
    expected = ref.CNOSSOS_ROAD_TABLE_F1[category]
    assert environment.ROAD_COEFFICIENTS.rolling_a[category] == expected["AR"]
    assert environment.ROAD_COEFFICIENTS.rolling_b[category] == expected["BR"]
    assert environment.ROAD_COEFFICIENTS.propulsion_a[category] == expected["AP"]
    assert environment.ROAD_COEFFICIENTS.propulsion_b[category] == expected["BP"]


def test_table_f2_matches_official_journal() -> None:
    """Table F-2 studded-tyre coefficients, unchanged since (EU) 2015/996."""
    assert environment.ROAD_COEFFICIENTS.studded_a == ref.CNOSSOS_ROAD_TABLE_F2["ai"]
    assert environment.ROAD_COEFFICIENTS.studded_b == ref.CNOSSOS_ROAD_TABLE_F2["bi"]


@pytest.mark.parametrize("category", CATEGORIES)
def test_table_f3_matches_official_journal(category: RoadVehicleCode) -> None:
    """Table F-3 junction coefficients, unchanged since (EU) 2015/996."""
    expected = ref.CNOSSOS_ROAD_TABLE_F3[category]
    assert environment.ROAD_COEFFICIENTS.junction_c[category] == (
        expected[1],
        expected[2],
    )


@pytest.mark.parametrize("surface", list(environment.RoadSurface))
def test_table_f4_matches_official_journal(surface: environment.RoadSurface) -> None:
    """Table F-4 as replaced by (EU) 2021/1226 Annex point (19)(b)."""
    row = environment.road_surface_coefficients(surface)
    expected = ref.CNOSSOS_ROAD_TABLE_F4[surface.value]
    for category in CATEGORIES:
        key = category if category in expected else "4a/4b"
        assert row.alpha[category] == expected[key][0], category
        assert row.beta[category] == expected[key][1], category


def test_a_weighting_matches_official_journal() -> None:
    """The octave-band A-weighting printed by (EU) 2021/1226 point (8)(b)."""
    assert environment.CNOSSOS_A_WEIGHTING == ref.CNOSSOS_A_WEIGHTING_TABLE


def test_octave_bands_are_the_corrected_range() -> None:
    """The corrigendum of OJ L 5, 10.1.2018 sets 2.2.1 to 63 Hz - 8 kHz."""
    assert environment.ROAD_OCTAVE_BANDS_HZ == (
        63.0,
        125.0,
        250.0,
        500.0,
        1000.0,
        2000.0,
        4000.0,
        8000.0,
    )


@pytest.mark.parametrize("surface", list(environment.RoadSurface))
def test_table_f4_speed_ranges(surface: environment.RoadSurface) -> None:
    """The validity ranges printed in the two leading columns of Table F-4."""
    expected = ref.CNOSSOS_ROAD_TABLE_F4_SPEED_RANGE[surface.value]
    assert environment.road_surface_coefficients(surface).speed_range_kmh == expected


def test_temperature_coefficients_match_the_directive() -> None:
    """``K_1 = 0.08`` and ``K_2 = K_3 = 0.04 dB/degC`` (Annex II 2.2.3).

    Category 4 has no rolling noise, so the Directive prints no ``K_m`` for it
    and the correction is identically zero; the stored zeros are asserted here
    because no computed level can reach them.
    """
    assert (
        environment.ROAD_COEFFICIENTS.temperature_coefficient_db_per_k
        == ref.CNOSSOS_ROAD_TEMPERATURE_COEFFICIENTS_DB_PER_C
    )


# ---------------------------------------------------------------------------
# Exact identity anchors: at the reference conditions every correction of 2.2
# vanishes identically, so the sound power *is* the Appendix F coefficient.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("category", CATEGORIES)
def test_reference_conditions_reduce_to_table_f1(category: RoadVehicleCode) -> None:
    """(2.2.4)/(2.2.11) at v_ref, reference surface, 20 degC, no junction."""
    rolling = environment.road_rolling_noise(
        category, environment.ROAD_REFERENCE_SPEED_KMH
    )
    propulsion = environment.road_propulsion_noise(
        category, environment.ROAD_REFERENCE_SPEED_KMH
    )
    assert np.array_equal(
        rolling, np.asarray(environment.ROAD_COEFFICIENTS.rolling_a[category])
    )
    assert np.array_equal(
        propulsion, np.asarray(environment.ROAD_COEFFICIENTS.propulsion_a[category])
    )


@pytest.mark.parametrize("category", ["1", "2", "3"])
def test_rolling_speed_law_is_exactly_logarithmic(category: RoadVehicleCode) -> None:
    """Doubling the speed adds exactly ``B_R lg 2`` to the rolling noise."""
    low = environment.road_rolling_noise(category, 45.0)
    high = environment.road_rolling_noise(category, 90.0)
    expected = np.asarray(
        environment.ROAD_COEFFICIENTS.rolling_b[category]
    ) * math.log10(2.0)
    assert high - low == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("category", CATEGORIES)
def test_propulsion_speed_law_is_exactly_linear(category: RoadVehicleCode) -> None:
    """(2.2.11) is affine in ``v``: equal speed steps give equal level steps."""
    step = np.asarray(environment.ROAD_COEFFICIENTS.propulsion_b[category]) * (
        10.0 / environment.ROAD_REFERENCE_SPEED_KMH
    )
    for v in (30.0, 60.0, 90.0, 120.0):
        delta = environment.road_propulsion_noise(
            category, v + 10.0
        ) - environment.road_propulsion_noise(category, v)
        assert delta == pytest.approx(step, abs=1e-12)


def test_two_wheelers_have_no_rolling_noise() -> None:
    """(2.2.3): for category 4 the total power is the propulsion term alone."""
    for category in ("4a", "4b"):
        total = environment.road_vehicle_sound_power(category, 60.0)
        assert np.array_equal(total, environment.road_propulsion_noise(category, 60.0))
        assert np.array_equal(
            environment.road_rolling_noise(category, 60.0), np.zeros(8)
        )


def test_speed_floor_freezes_the_power_below_20_km_h() -> None:
    """2.2.1: below 20 km/h the sound power is the one at 20 km/h."""
    frozen = environment.road_vehicle_sound_power("1", 20.0)
    for v in (5.0, 10.0, 19.999):
        assert np.array_equal(environment.road_vehicle_sound_power("1", v), frozen)


def test_flow_term_is_exactly_the_published_logarithm() -> None:
    """(2.2.1): doubling the hourly flow adds exactly ``10 lg 2``."""
    single = environment.road_source_power(
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.HEAVY,
            flow_rate=500.0,
            speed_kmh=80.0,
        )
    )
    double = environment.road_source_power(
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.HEAVY,
            flow_rate=1000.0,
            speed_kmh=80.0,
        )
    )
    assert double.total_line_power - single.total_line_power == pytest.approx(
        10.0 * math.log10(2.0), abs=1e-12
    )
    vehicle = environment.road_vehicle_sound_power("3", 80.0)
    assert single.total_line_power == pytest.approx(
        vehicle + 10.0 * math.log10(500.0 / (1000.0 * 80.0)), abs=1e-12
    )


def test_flow_term_uses_the_true_speed_below_the_floor() -> None:
    """The 20 km/h floor freezes the power, never the ``Q/(1000 v)`` term."""
    result = environment.road_source_power(
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=600.0,
            speed_kmh=10.0,
        )
    )
    expected = environment.road_vehicle_sound_power("1", 20.0) + 10.0 * math.log10(
        600.0 / 10000.0
    )
    assert result.total_line_power == pytest.approx(expected, abs=1e-12)


def test_zero_flow_contributes_nothing() -> None:
    """An empty category leaves the line power of the rest untouched."""
    busy = environment.RoadTraffic(
        category=environment.RoadVehicleCategory.LIGHT, flow_rate=800.0, speed_kmh=60.0
    )
    empty = environment.RoadTraffic(
        category=environment.RoadVehicleCategory.HEAVY, flow_rate=0.0, speed_kmh=60.0
    )
    alone = environment.road_source_power(busy)
    both = environment.road_source_power([busy, empty])
    assert both.total_line_power == pytest.approx(alone.total_line_power, abs=1e-12)
    # An empty road is a legitimate input: no source, no warning, -inf power.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        deserted = environment.road_source_power(empty)
    assert np.all(np.isneginf(deserted.total_line_power))


# ---------------------------------------------------------------------------
# Correction terms, each against its own closed form.
# ---------------------------------------------------------------------------


def test_temperature_correction_is_linear_and_zero_at_20_degrees() -> None:
    """(2.2.10): ``K_m (tau_ref - tau)``, equal in every octave band."""
    base = environment.road_rolling_noise("1", 50.0, temperature_c=20.0)
    warm = environment.road_rolling_noise("1", 50.0, temperature_c=30.0)
    cold = environment.road_rolling_noise("1", 50.0, temperature_c=-5.0)
    assert warm - base == pytest.approx(np.full(8, -0.8), abs=1e-12)
    assert cold - base == pytest.approx(np.full(8, 2.0), abs=1e-12)
    heavy = environment.road_rolling_noise(
        "3", 50.0, temperature_c=0.0
    ) - environment.road_rolling_noise("3", 50.0)
    assert heavy == pytest.approx(np.full(8, 0.8), abs=1e-12)


def test_studded_tyres_vanish_without_a_season_or_a_fleet() -> None:
    """(2.2.7)/(2.2.8): ``p_s = 0`` leaves ``10 lg 1 = 0``."""
    base = environment.road_rolling_noise("1", 60.0)
    assert np.array_equal(
        environment.road_rolling_noise(
            "1", 60.0, studded_fraction=0.0, studded_months=4.0
        ),
        base,
    )
    assert np.array_equal(
        environment.road_rolling_noise(
            "1", 60.0, studded_fraction=0.5, studded_months=0.0
        ),
        base,
    )


def test_studded_tyres_at_full_penetration_give_exactly_d_stud() -> None:
    """(2.2.8) with ``p_s = 1`` collapses to ``D_stud,i(v)`` of (2.2.6)."""
    v = 70.0
    d_stud = np.asarray(environment.ROAD_COEFFICIENTS.studded_a) + np.asarray(
        environment.ROAD_COEFFICIENTS.studded_b
    ) * math.log10(v / environment.ROAD_REFERENCE_SPEED_KMH)
    delta = environment.road_rolling_noise(
        "1", v, studded_fraction=1.0, studded_months=12.0
    ) - environment.road_rolling_noise("1", v)
    assert delta == pytest.approx(d_stud, abs=1e-12)


def test_studded_tyre_speed_branches_saturate() -> None:
    """(2.2.6) freezes below 50 km/h and above 90 km/h."""
    kwargs = {"studded_fraction": 1.0, "studded_months": 12.0}
    at_50 = environment.road_rolling_noise(
        "1", 50.0, **kwargs
    ) - environment.road_rolling_noise("1", 50.0)
    at_20 = environment.road_rolling_noise(
        "1", 20.0, **kwargs
    ) - environment.road_rolling_noise("1", 20.0)
    at_90 = environment.road_rolling_noise(
        "1", 90.0, **kwargs
    ) - environment.road_rolling_noise("1", 90.0)
    at_130 = environment.road_rolling_noise(
        "1", 130.0, **kwargs
    ) - environment.road_rolling_noise("1", 130.0)
    assert at_20 == pytest.approx(at_50, abs=1e-12)
    assert at_130 == pytest.approx(at_90, abs=1e-12)
    b = np.asarray(environment.ROAD_COEFFICIENTS.studded_b)
    assert at_50 == pytest.approx(
        np.asarray(environment.ROAD_COEFFICIENTS.studded_a)
        + b * math.log10(50.0 / 70.0),
        abs=1e-12,
    )
    assert at_90 == pytest.approx(
        np.asarray(environment.ROAD_COEFFICIENTS.studded_a)
        + b * math.log10(90.0 / 70.0),
        abs=1e-12,
    )


def test_studded_tyres_are_a_light_vehicle_effect_only() -> None:
    """(2.2.9): every category other than 1 takes zero."""
    for category in ("2", "3", "4a", "4b"):
        base = environment.road_rolling_noise(category, 60.0)
        studded = environment.road_rolling_noise(
            category, 60.0, studded_fraction=1.0, studded_months=12.0
        )
        assert np.array_equal(studded, base)


def test_junction_correction_breakpoints() -> None:
    """(2.2.17)/(2.2.18): full ``C`` at the junction, zero from 100 m out."""
    for category in ("1", "2", "3"):
        c_r, c_p = environment.ROAD_COEFFICIENTS.junction_c[category][0]
        at_zero = environment.road_rolling_noise(
            category,
            50.0,
            junction_distance=0.0,
            junction_type=environment.JunctionType.CROSSING,
        ) - environment.road_rolling_noise(category, 50.0)
        assert at_zero == pytest.approx(np.full(8, c_r), abs=1e-12)
        prop_zero = environment.road_propulsion_noise(
            category,
            50.0,
            junction_distance=0.0,
            junction_type=environment.JunctionType.CROSSING,
        ) - environment.road_propulsion_noise(category, 50.0)
        assert prop_zero == pytest.approx(np.full(8, c_p), abs=1e-12)
        half = environment.road_rolling_noise(
            category,
            50.0,
            junction_distance=-50.0,
            junction_type=environment.JunctionType.ROUNDABOUT,
        ) - environment.road_rolling_noise(category, 50.0)
        assert half == pytest.approx(
            np.full(8, environment.ROAD_COEFFICIENTS.junction_c[category][1][0] * 0.5),
            abs=1e-12,
        )
        for distance in (100.0, 150.0):
            far = environment.road_propulsion_noise(
                category,
                50.0,
                junction_distance=distance,
                junction_type=environment.JunctionType.CROSSING,
            )
            assert np.array_equal(
                far, environment.road_propulsion_noise(category, 50.0)
            )


@pytest.mark.parametrize(
    ("category", "flat_low", "flat_high"),
    [("1", -6.0, 2.0), ("2", -4.0, 0.0), ("3", -4.0, 0.0)],
)
def test_gradient_correction_is_zero_inside_the_flat_band(
    category: RoadVehicleCode, flat_low: float, flat_high: float
) -> None:
    """(2.2.13)-(2.2.15): no correction between the two breakpoints."""
    base = environment.road_propulsion_noise(category, 70.0)
    for slope in (flat_low, 0.5 * (flat_low + flat_high), flat_high):
        assert np.array_equal(
            environment.road_propulsion_noise(category, 70.0, road_slope_percent=slope),
            base,
        )


def test_gradient_correction_downhill_branches() -> None:
    """The published downhill branches, including the missing speed factor.

    Category 1 has no speed factor downhill, categories 2 and 3 do, and their
    speed offsets differ (20 km/h and 10 km/h).
    """
    v = 70.0
    base_1 = environment.road_propulsion_noise("1", v)
    assert environment.road_propulsion_noise(
        "1", v, road_slope_percent=-10.0
    ) - base_1 == pytest.approx(np.full(8, (10.0 - 6.0) / 1.0), abs=1e-12)
    base_2 = environment.road_propulsion_noise("2", v)
    assert environment.road_propulsion_noise(
        "2", v, road_slope_percent=-10.0
    ) - base_2 == pytest.approx(
        np.full(8, (10.0 - 4.0) / 0.7 * (v - 20.0) / 100.0), abs=1e-12
    )
    base_3 = environment.road_propulsion_noise("3", v)
    assert environment.road_propulsion_noise(
        "3", v, road_slope_percent=-10.0
    ) - base_3 == pytest.approx(
        np.full(8, (10.0 - 4.0) / 0.5 * (v - 10.0) / 100.0), abs=1e-12
    )


def test_gradient_correction_uphill_branches() -> None:
    """The published uphill branches, all three with a speed factor."""
    v = 80.0
    assert environment.road_propulsion_noise(
        "1", v, road_slope_percent=6.0
    ) - environment.road_propulsion_noise("1", v) == pytest.approx(
        np.full(8, (6.0 - 2.0) / 1.5 * v / 100.0), abs=1e-12
    )
    assert environment.road_propulsion_noise(
        "2", v, road_slope_percent=6.0
    ) - environment.road_propulsion_noise("2", v) == pytest.approx(
        np.full(8, 6.0 / 1.0 * v / 100.0), abs=1e-12
    )
    assert environment.road_propulsion_noise(
        "3", v, road_slope_percent=6.0
    ) - environment.road_propulsion_noise("3", v) == pytest.approx(
        np.full(8, 6.0 / 0.8 * v / 100.0), abs=1e-12
    )


@pytest.mark.parametrize(
    ("category", "inside", "just_outside"),
    [
        ("1", (-5.5, -0.5, 1.0), (-6.5, 2.5)),
        ("2", (-3.5, -0.5), (-4.5, 0.5)),
        ("3", (-3.5, -0.5), (-4.5, 0.5)),
    ],
)
def test_gradient_dead_band_is_pinned_on_both_sides_of_every_breakpoint(
    category: RoadVehicleCode,
    inside: tuple[float, ...],
    just_outside: tuple[float, ...],
) -> None:
    """(2.2.13)-(2.2.15): the dead band ends exactly at the printed breakpoints.

    The correction is continuous, so it evaluates to zero *at* every breakpoint
    and a test that samples only the edges cannot tell a widened branch from
    the printed one: at s = 2 % the category 1 uphill branch returns
    (2 - 2)/1.5 = 0 whether it opens at 0 % or at 2 %. These gradients sit
    strictly inside the band, where a breakpoint moved outwards makes the
    correction negative, and strictly outside it, where one moved inwards
    would leave it at zero.
    """
    base = environment.road_propulsion_noise(category, 70.0)
    for slope in inside:
        assert np.array_equal(
            environment.road_propulsion_noise(category, 70.0, road_slope_percent=slope),
            base,
        )
    for slope in just_outside:
        assert not np.array_equal(
            environment.road_propulsion_noise(category, 70.0, road_slope_percent=slope),
            base,
        )


def test_gradient_correction_never_subtracts() -> None:
    """The published correction only ever adds propulsion noise.

    Every branch of (2.2.13)-(2.2.15) is non-negative by construction, so a
    misplaced breakpoint shows up as a negative correction on the gentle
    slopes that make up most of a real network. Swept rather than sampled,
    because that is the property the breakpoints have to preserve.
    """
    for category in ("1", "2", "3", "4a", "4b"):
        base = environment.road_propulsion_noise(category, 70.0)
        for slope in np.arange(-15.0, 15.001, 0.25):
            assert np.all(
                environment.road_propulsion_noise(
                    category, 70.0, road_slope_percent=float(slope)
                )
                >= base - 1e-12
            )


def test_gradient_saturates_at_twelve_per_cent() -> None:
    """``Min(12 %, s)`` caps the correction in both directions."""
    for category in ("1", "2", "3"):
        for sign in (1.0, -1.0):
            capped = environment.road_propulsion_noise(
                category, 70.0, road_slope_percent=sign * 12.0
            )
            for slope in (sign * 20.0, sign * 100.0):
                assert np.array_equal(
                    environment.road_propulsion_noise(
                        category, 70.0, road_slope_percent=slope
                    ),
                    capped,
                )


def test_gradient_does_not_touch_powered_two_wheelers() -> None:
    """(2.2.16): the correction is identically zero for category 4."""
    for category in ("4a", "4b"):
        base = environment.road_propulsion_noise(category, 70.0)
        for slope in (-12.0, -5.0, 5.0, 12.0):
            assert np.array_equal(
                environment.road_propulsion_noise(
                    category, 70.0, road_slope_percent=slope
                ),
                base,
            )


def test_reference_surface_is_transparent() -> None:
    """Table F-4's first row is all zeros, so it changes nothing."""
    for category in CATEGORIES:
        assert np.array_equal(
            environment.road_rolling_noise(
                category, 90.0, surface=environment.RoadSurface.REFERENCE
            ),
            environment.road_rolling_noise(category, 90.0),
        )


def test_surface_effect_on_rolling_and_propulsion_differ() -> None:
    """(2.2.19) takes ``alpha + beta lg(v/v_ref)``, (2.2.20) ``min(alpha, 0)``."""
    surface = environment.RoadSurface.HARD_ELEMENTS_NOT_HERRINGBONE
    row = environment.road_surface_coefficients(surface)
    v = 40.0
    rolling = environment.road_rolling_noise(
        "1", v, surface=surface
    ) - environment.road_rolling_noise("1", v)
    expected = np.asarray(row.alpha["1"]) + row.beta["1"] * math.log10(
        v / environment.ROAD_REFERENCE_SPEED_KMH
    )
    assert rolling == pytest.approx(expected, abs=1e-12)
    propulsion = environment.road_propulsion_noise(
        "1", v, surface=surface
    ) - environment.road_propulsion_noise("1", v)
    assert propulsion == pytest.approx(
        np.minimum(np.asarray(row.alpha["1"]), 0.0), abs=1e-12
    )
    # Every alpha of this loud surface is positive, so propulsion is untouched.
    assert np.array_equal(propulsion, np.zeros(8))


def test_absorbing_surface_reduces_propulsion_noise() -> None:
    """A negative ``alpha`` passes straight through (2.2.20)."""
    surface = environment.RoadSurface.TWO_LAYER_ZOAB_FINE
    row = environment.road_surface_coefficients(surface)
    delta = environment.road_propulsion_noise(
        "1", 100.0, surface=surface
    ) - environment.road_propulsion_noise("1", 100.0)
    assert delta == pytest.approx(
        np.minimum(np.asarray(row.alpha["1"]), 0.0), abs=1e-12
    )
    assert float(np.min(delta)) < 0.0


def test_surface_accepts_a_description_string() -> None:
    by_name = environment.road_rolling_noise("1", 60.0, surface="thin layer A")
    by_enum = environment.road_rolling_noise(
        "1", 60.0, surface=environment.RoadSurface.THIN_LAYER_A
    )
    assert np.array_equal(by_name, by_enum)


# ---------------------------------------------------------------------------
# Assembly, A-weighting and the hand-off to the propagation stage.
# ---------------------------------------------------------------------------


def test_categories_are_summed_energetically() -> None:
    """(2.3.1)-style energy sum of the per-category line powers."""
    flows = [
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=1200.0,
            speed_kmh=90.0,
        ),
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.HEAVY,
            flow_rate=150.0,
            speed_kmh=80.0,
        ),
    ]
    result = environment.road_source_power(flows)
    expected = 10.0 * np.log10(np.sum(10.0 ** (result.line_power / 10.0), axis=0))
    assert result.total_line_power == pytest.approx(expected, abs=1e-12)
    assert result.line_power.shape == (2, 8)
    assert result.categories == (
        environment.RoadVehicleCategory.LIGHT,
        environment.RoadVehicleCategory.HEAVY,
    )


def test_result_arrays_are_consistent() -> None:
    flows = [
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.MEDIUM_HEAVY,
            flow_rate=400.0,
            speed_kmh=70.0,
        )
    ]
    result = environment.road_source_power(flows)
    assert result.frequencies.tolist() == list(environment.ROAD_OCTAVE_BANDS_HZ)
    assert result.source_height_m == 0.05
    assert result.vehicle_power[0] == pytest.approx(
        10.0
        * np.log10(
            10.0 ** (result.rolling[0] / 10.0) + 10.0 ** (result.propulsion[0] / 10.0)
        ),
        abs=1e-12,
    )


def test_a_weighted_line_power_uses_the_directive_table() -> None:
    result = environment.road_source_power(
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=1000.0,
            speed_kmh=70.0,
        )
    )
    weighted = result.total_line_power + np.asarray(environment.CNOSSOS_A_WEIGHTING)
    assert result.a_weighted_line_power == pytest.approx(
        float(10.0 * np.log10(np.sum(10.0 ** (weighted / 10.0)))), abs=1e-12
    )


def test_segment_power_is_the_line_power_plus_ten_log_length() -> None:
    line = np.array([90.0, 92.0, 94.0])
    assert environment.line_source_segment_power(line, 1.0) == pytest.approx(
        line, abs=1e-12
    )
    assert environment.line_source_segment_power(line, 10.0) == pytest.approx(
        line + 10.0, abs=1e-12
    )
    assert environment.line_source_segment_power(90.0, 25.0) == pytest.approx(
        np.array([90.0 + 10.0 * math.log10(25.0)]), abs=1e-12
    )


def test_segment_power_feeds_the_propagation_stage() -> None:
    """The emission output is an octave-band ``L_W`` on the 63 Hz - 8 kHz grid."""
    result = environment.road_source_power(
        [
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.LIGHT,
                flow_rate=1000.0,
                speed_kmh=90.0,
            ),
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.HEAVY,
                flow_rate=120.0,
                speed_kmh=80.0,
            ),
        ],
        surface=environment.RoadSurface.THIN_LAYER_A,
    )
    segment = environment.line_source_segment_power(result.total_line_power, 20.0)
    levels = environment.predicted_receiver_level(
        segment,
        environment.PropagationGeometry(
            distance=100.0,
            source_height_m=result.source_height_m,
            receiver_height_m=4.0,
        ),
        frequencies=result.frequencies,
    )
    assert levels.shape == (8,)
    assert np.all(levels < segment)


# ---------------------------------------------------------------------------
# Validation and plotting.
# ---------------------------------------------------------------------------


def test_unknown_category_and_surface_are_rejected() -> None:
    with pytest.raises(ValueError, match="'category' must be one of"):
        environment.road_rolling_noise("7", 50.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="'category' must be one of"):
        environment.road_rolling_noise("4A", 50.0)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="'category' must be one of .*, a text"):
        environment.road_rolling_noise(1, 50.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="'surface' must be one of"):
        environment.road_surface_coefficients("gravel")  # type: ignore[arg-type]


def test_invalid_inputs_are_rejected() -> None:
    with pytest.raises(
        ValueError, match="'speed_kmh' must be a positive number of km/h"
    ):
        environment.road_rolling_noise("1", 0.0)
    with pytest.raises(ValueError, match=r"'temperature_c' must be a finite number"):
        environment.road_rolling_noise("1", 50.0, temperature_c=float("nan"))
    with pytest.raises(ValueError, match="at least one vehicle category"):
        environment.road_source_power([])
    repeated = [
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=100.0,
            speed_kmh=50.0,
        ),
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=200.0,
            speed_kmh=60.0,
        ),
    ]
    with pytest.raises(ValueError, match="at most one flow per vehicle category"):
        environment.road_source_power(repeated)
    negative = environment.RoadTraffic(
        category=environment.RoadVehicleCategory.LIGHT, flow_rate=-1.0, speed_kmh=50.0
    )
    with pytest.raises(ValueError, match=r"'flow_rate' must be a non-negative number"):
        environment.road_source_power(negative)
    power = np.array([90.0])
    with pytest.raises(
        ValueError, match="'length' must be a positive number of metres"
    ):
        environment.line_source_segment_power(power, 0.0)


def test_result_band_axis_is_refused_when_a_field_disagrees() -> None:
    """A spectrum short of its band centres never reaches the A-weighting.

    Unguarded, a one-band ``total_line_power`` beside eight band centres was
    stretched over the eight weights of 2.5.5 by
    :attr:`RoadEmissionResult.a_weighted_line_power`, which returned an
    ordinary-looking dB(A) figure *above* the eight-band spectrum it came
    from rather than raising anywhere.
    """
    result = environment.road_source_power(
        [
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.LIGHT,
                flow_rate=1200.0,
                speed_kmh=50.0,
            ),
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.HEAVY,
                flow_rate=45.0,
                speed_kmh=50.0,
            ),
        ]
    )
    one_band = result.total_line_power[:1]
    with pytest.raises(ValueError, match=r"'total_line_power' \(1\)"):
        dataclasses.replace(result, total_line_power=one_band)


def test_result_band_axis_is_refused_off_the_weighting_grid() -> None:
    """Fields that agree with one another are still pinned to the eight bands.

    The A-weights of 2.5.5 are a fixed table, not a field of the result, so
    agreement among the fields does not reach them: a result whose every
    array consistently carried one band passed every count and was stretched
    over all eight just the same.
    """
    result = environment.road_source_power(
        environment.RoadTraffic(
            category=environment.RoadVehicleCategory.LIGHT,
            flow_rate=1200.0,
            speed_kmh=50.0,
        )
    )
    first_band = {
        "frequencies": result.frequencies[:1],
        "rolling": result.rolling[:, :1],
        "propulsion": result.propulsion[:, :1],
        "vehicle_power": result.vehicle_power[:, :1],
        "line_power": result.line_power[:, :1],
        "total_line_power": result.total_line_power[:1],
    }
    with pytest.raises(ValueError, match=r"'frequencies' \(1\)"):
        dataclasses.replace(result, **first_band)


def test_substituted_database_may_replace_one_row() -> None:
    """A national Appendix F row overrides only the coefficients it carries."""
    row = (83.4, 89.0, 88.1, 93.6, 100.4, 96.9, 87.0, 76.5)
    national = dataclasses.replace(
        environment.ROAD_COEFFICIENTS,
        rolling_a={**environment.ROAD_COEFFICIENTS.rolling_a, "1": row},
    )
    assert environment.road_rolling_noise(
        "1", 70.0, coefficients=national
    ) == pytest.approx(np.asarray(row), abs=1e-12)
    assert environment.road_rolling_noise(
        "3", 70.0, coefficients=national
    ) == pytest.approx(
        np.asarray(environment.ROAD_COEFFICIENTS.rolling_a["3"]), abs=1e-12
    )


def test_incomplete_database_is_rejected_as_an_invalid_input() -> None:
    """A database missing the requested category fails as a ValueError.

    ``_category_key`` only checks Table [2.2.a]; the coefficients actually in
    use may cover fewer categories, and that has to surface as an invalid input
    rather than as a bare lookup error deeper in the calculation.
    """
    partial = environment.RoadEmissionCoefficients(
        rolling_a={"1": environment.ROAD_COEFFICIENTS.rolling_a["1"]},
        rolling_b={"1": environment.ROAD_COEFFICIENTS.rolling_b["1"]},
        propulsion_a={"1": environment.ROAD_COEFFICIENTS.propulsion_a["1"]},
        propulsion_b={"1": environment.ROAD_COEFFICIENTS.propulsion_b["1"]},
        studded_a=environment.ROAD_COEFFICIENTS.studded_a,
        studded_b=environment.ROAD_COEFFICIENTS.studded_b,
        junction_c={"1": environment.ROAD_COEFFICIENTS.junction_c["1"]},
        temperature_coefficient_db_per_k={
            "1": environment.ROAD_COEFFICIENTS.temperature_coefficient_db_per_k["1"]
        },
    )
    assert environment.road_rolling_noise("1", 70.0, coefficients=partial).shape == (8,)
    unknown = r"coefficient database has no category '3'"
    for call in (environment.road_rolling_noise, environment.road_propulsion_noise):
        with pytest.raises(ValueError, match=unknown):
            call("3", 70.0, coefficients=partial)
    with pytest.raises(ValueError, match=unknown):
        environment.road_vehicle_sound_power("3", 70.0, coefficients=partial)
    heavy = environment.RoadTraffic(
        category=environment.RoadVehicleCategory.HEAVY, flow_rate=100.0, speed_kmh=70.0
    )
    with pytest.raises(ValueError, match=unknown):
        environment.road_source_power(heavy, coefficients=partial)


def test_incomplete_surface_row_is_rejected_as_an_invalid_input() -> None:
    """A Table F-4 row missing the requested category fails as a ValueError."""
    published = environment.road_surface_coefficients(
        environment.RoadSurface.THIN_LAYER_A
    )
    partial = environment.RoadSurfaceCoefficients(
        name="light vehicles only",
        alpha={"1": published.alpha["1"]},
        beta={"1": published.beta["1"]},
        speed_range_kmh=published.speed_range_kmh,
    )
    assert environment.road_rolling_noise("1", 70.0, surface=partial).shape == (8,)
    with pytest.raises(ValueError, match="no coefficients for category '2'"):
        environment.road_rolling_noise("2", 70.0, surface=partial)
    with pytest.raises(ValueError, match="no coefficients for category '2'"):
        environment.road_propulsion_noise("2", 70.0, surface=partial)


def test_studded_tyre_inputs_are_range_checked() -> None:
    """``Q_stud,ratio`` is a fraction and ``T_s`` a share of a 12-month year.

    Outside those ranges ``p_s`` of (2.2.7) leaves [0, 1] and the logarithm of
    (2.2.8) takes a negative argument, which would silently return NaN.
    """
    for fraction in (-0.1, 1.5):
        with pytest.raises(
            ValueError, match=r"'studded_fraction' must be a fraction in"
        ):
            environment.road_rolling_noise(
                "1", 60.0, studded_fraction=fraction, studded_months=3.0
            )
    for months in (-1.0, 13.0):
        with pytest.raises(
            ValueError, match=r"'studded_months' must be a number of months in"
        ):
            environment.road_rolling_noise(
                "1", 60.0, studded_fraction=0.5, studded_months=months
            )
    # The check runs for every category, not only the one it can affect.
    with pytest.raises(ValueError, match=r"'studded_fraction' must be a fraction in"):
        environment.road_rolling_noise("3", 60.0, studded_fraction=2.0)
    # The two extremes themselves are valid.
    assert environment.road_rolling_noise(
        "1", 60.0, studded_fraction=1.0, studded_months=12.0
    ).shape == (8,)


def test_plot_draws_the_total_and_every_category() -> None:
    import matplotlib.pyplot as plt

    result = environment.road_source_power(
        [
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.LIGHT,
                flow_rate=1000.0,
                speed_kmh=90.0,
            ),
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.HEAVY,
                flow_rate=200.0,
                speed_kmh=80.0,
            ),
            environment.RoadTraffic(
                category=environment.RoadVehicleCategory.MOTORCYCLES,
                flow_rate=50.0,
                speed_kmh=70.0,
            ),
        ]
    )
    ax = result.plot()
    assert len(ax.lines) == 3
    assert len(ax.containers) == 1
    assert ax.get_ylabel()
    ax_es = result.plot(language="es")
    assert "CNOSSOS" in ax_es.get_title()
    plt.close("all")


def test_the_coefficient_tables_refuse_writes_on_any_instance() -> None:
    """``frozen=True`` alone let ``ROAD_COEFFICIENTS.rolling_a["1"] = ...`` through.

    The default database is shared by every caller, and a database a caller
    builds from plain dictionaries is held the same way.
    """
    built = dataclasses.replace(
        environment.ROAD_COEFFICIENTS, temperature_coefficient_db_per_k={"1": 0.08}
    )
    for database in (environment.ROAD_COEFFICIENTS, built):
        with pytest.raises(TypeError, match="does not support item assignment"):
            database.rolling_a["1"] = (0.0,) * 8  # type: ignore[index]
        with pytest.raises(TypeError, match="does not support item assignment"):
            database.temperature_coefficient_db_per_k["1"] = 0.0  # type: ignore[index]


def test_the_coefficients_survive_pickling_and_deep_copies() -> None:
    """A read-only mapping cannot be pickled; the database still has to be.

    Passing the coefficients to a process pool pickles them, and a deep copy
    goes through the same protocol.
    """
    import copy
    import pickle

    for clone in (
        # Own object
        pickle.loads(pickle.dumps(environment.ROAD_COEFFICIENTS)),
        copy.deepcopy(environment.ROAD_COEFFICIENTS),
    ):
        assert clone == environment.ROAD_COEFFICIENTS
        with pytest.raises(TypeError, match="does not support item assignment"):
            clone.junction_c["1"] = ((0.0, 0.0), (0.0, 0.0))  # type: ignore[index]


# ---------------------------------------------------------------------------
# The speeds Table F-4 declares each surface valid at
# ---------------------------------------------------------------------------
_RANGED_SURFACES = [
    (name, span)
    for name, span in ref.CNOSSOS_ROAD_TABLE_F4_SPEED_RANGE.items()
    if span is not None
]


@pytest.mark.parametrize(("name", "span"), _RANGED_SURFACES)
def test_a_surface_warns_outside_its_printed_speeds_only(
    name: str, span: tuple[float, float]
) -> None:
    # Delegated Directive (EU) 2021/1226, Table F-4 (OJ L 269, p. 97), columns "Min
    # speed at which it is valid" and "Maximum speed at which it is valid". A
    # warning is an error in this suite, so the calls at the ends are the check.
    slowest, fastest = span
    for speed in span:
        environment.road_vehicle_sound_power("1", speed, surface=name)
    for speed in (slowest - 5.0, fastest + 5.0):
        named = rf"{slowest:g} to {fastest:g} km/h \(asked for {speed:g} km/h\)"
        with pytest.warns(environment.RoadEmissionWarning, match=named) as caught:
            environment.road_vehicle_sound_power("1", speed, surface=name)
        assert len(caught) == 1


@pytest.mark.parametrize(
    "function", [environment.road_rolling_noise, environment.road_propulsion_noise]
)
def test_each_term_warns_of_a_surface_outside_its_speeds(
    function: Callable[..., np.ndarray],
) -> None:
    with pytest.warns(
        environment.RoadEmissionWarning, match="'1-layer ZOAB'"
    ) as caught:
        function("1", 30.0, surface=environment.RoadSurface.ONE_LAYER_ZOAB)
    assert len(caught) == 1


def test_a_traffic_outside_the_speeds_of_its_surface_warns_once() -> None:
    traffic = [
        environment.RoadTraffic(category="1", flow_rate=1000.0, speed_kmh=140.0),
        environment.RoadTraffic(category="2", flow_rate=50.0, speed_kmh=40.0),
        environment.RoadTraffic(category="3", flow_rate=80.0, speed_kmh=45.0),
    ]
    named = r"50 to 130 km/h \(asked for 40 km/h and 140 km/h\)"
    with pytest.warns(environment.RoadEmissionWarning, match=named) as caught:
        result = environment.road_source_power(traffic, surface="1-layer ZOAB")
    assert len(caught) == 1
    # The levels are those of each term, whose correction is still the formula's.
    with pytest.warns(environment.RoadEmissionWarning):
        light = environment.road_vehicle_sound_power("1", 140.0, surface="1-layer ZOAB")
    np.testing.assert_allclose(result.vehicle_power[0], light)


def test_a_surface_of_the_caller_is_warned_about_as_its_own() -> None:
    # Its range is the caller's: Table F-4 has no such row to send the reader to.
    national = environment.RoadSurfaceCoefficients(
        name="national mix",
        alpha=dict.fromkeys(("1", "2", "3", "4a", "4b"), (1.0,) * 8),
        beta=dict.fromkeys(("1", "2", "3", "4a", "4b"), 0.0),
        speed_range_kmh=(80.0, 80.0),
    )
    environment.road_vehicle_sound_power("1", 80.0, surface=national)
    named = r"'national mix' .* 80 to 80 km/h \(asked for 90 km/h\)"
    with pytest.warns(environment.RoadEmissionWarning, match=named) as caught:
        environment.road_vehicle_sound_power("1", 90.0, surface=national)
    (only,) = caught
    assert "F-4" not in str(only.message)


def test_a_category_the_row_does_not_correct_is_not_asked_its_speed() -> None:
    # Table F-4 prints zeros for the two-wheelers of every surface and for the
    # heavy vehicles of SMA-NL8, so there is no correction to extrapolate.
    expected = ref.CNOSSOS_ROAD_TABLE_F4["SMA-NL8"]
    assert not np.any(np.asarray(expected["3"][0]))
    for category in ("3", "4a", "4b"):
        np.testing.assert_allclose(
            environment.road_vehicle_sound_power(category, 30.0, surface="SMA-NL8"),
            environment.road_vehicle_sound_power(category, 30.0),
        )


def test_the_reference_surface_has_no_speed_to_leave() -> None:
    for speed in (20.0, 200.0):
        environment.road_vehicle_sound_power("1", speed)


@pytest.mark.parametrize(
    "term", [environment.road_rolling_noise, environment.road_propulsion_noise]
)
def test_a_surface_of_one_value_is_not_spread_over_the_eight_bands(
    term: Callable[..., NDArray[np.float64]],
) -> None:
    surface = environment.RoadSurfaceCoefficients(
        name="one value", alpha={"1": (-3.0,)}, beta={"1": 0.0}, speed_range_kmh=None
    )
    with pytest.raises(
        ValueError, match=r"'alpha' of the road surface 'one value' .* 8; got 1\."
    ):
        term("1", 50.0, surface=surface)
