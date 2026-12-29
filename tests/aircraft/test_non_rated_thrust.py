#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The non-rated ("General") jet thrust of ECAC Doc 29 Vol. 2, Eq. B-9a and B-9b.

Footnote 34 of B4.1 (5th ed., folio B-11) adds ``K1 EPR + K2 EPR^2`` or
``K3 (N1/sqrt(theta)) + K4 (N1/sqrt(theta))^2`` to Eq. B-9 for an engine set by
its pressure ratio or by its fan speed. No document prints a worked example of
either, so the thrusts here are worked by hand from the two ``General`` rows of
Table G-2 (folio G-12), which prints one of each kind.
"""

from __future__ import annotations

import dataclasses
import math
from importlib.resources import files
from typing import TYPE_CHECKING, Any

import pytest

from phonometry import aircraft

if TYPE_CHECKING:
    from pathlib import Path

_DB = aircraft.load_anp_database()

#: The two ``General`` rows of Table G-2, folio G-12, as printed.
_G2_FAN = aircraft.JetEngineCoefficients(
    e=11106.0, f=-10.09, ga=-4.09e-2, gb=0.0, h=0.0, k3=-369.8, k4=4.835
)
_G2_PRESSURE = aircraft.JetEngineCoefficients(
    e=-65083.3, f=-7.25, ga=-1.918e-2, gb=2.575e-8, h=0.0, k1=8.78176e4, k2=-1.86931e4
)
#: Eq. B-9b at 200 kt, 2 000 ft and a corrected fan speed of 90 %:
#: 11106 - 2018 - 81.8 - 369.8 x 90 + 4.835 x 8100.
_FAN_LB = 14887.7
#: Eq. B-9a at 200 kt, 2 000 ft and an EPR of 1.4:
#: -65083.3 - 1450 - 38.36 + 0.103 + 122944.64 - 36638.476.
_PRESSURE_LB = 19734.607


_COEFFICIENTS = ("e", "f", "ga", "gb", "h", "k1", "k2", "k3", "k4")


def _at_200_kt(
    row: aircraft.JetEngineCoefficients, temperature_c: float, **setting: float
) -> float:
    return row.corrected_net_thrust_lb(
        calibrated_airspeed_kt=200.0,
        pressure_altitude_ft=2000.0,
        temperature_c=temperature_c,
        **setting,
    )


def test_fan_speed_gives_the_thrust_of_eq_b_9b() -> None:
    """At 15 degC the temperature ratio is 1 and the speed read is the corrected one."""
    thrust = _at_200_kt(_G2_FAN, 15.0, fan_speed_percent=90.0)
    assert thrust == pytest.approx(_FAN_LB, abs=1e-6)


def test_fan_speed_is_corrected_for_the_air_at_the_aeroplane() -> None:
    """At 26.64126 degC theta is 1.02^2, so 91.8 % is a corrected speed of 90 %."""
    warm = 288.15 * 1.02**2 - 273.15
    thrust = _at_200_kt(_G2_FAN, warm, fan_speed_percent=91.8)
    assert thrust == pytest.approx(_FAN_LB, abs=1e-6)


def test_pressure_ratio_gives_the_thrust_of_eq_b_9a() -> None:
    thrust = _at_200_kt(_G2_PRESSURE, 40.0, engine_pressure_ratio=1.4)
    assert thrust == pytest.approx(_PRESSURE_LB, abs=1e-6)


@pytest.mark.parametrize(
    ("aircraft_id", "printed"), [("737300", _G2_FAN), ("A320-232", _G2_PRESSURE)]
)
def test_the_database_row_is_the_one_table_g_2_prints(
    aircraft_id: str, printed: aircraft.JetEngineCoefficients
) -> None:
    """The database rounds ``Gb`` of the A320-232 to 2.58E-8, and nothing else."""
    row = _DB.performance_aircraft(aircraft_id).jet_coefficients["General"]
    held = [getattr(row, name) or 0.0 for name in _COEFFICIENTS]
    table = [getattr(printed, name) or 0.0 for name in _COEFFICIENTS]
    assert held == pytest.approx(table, rel=2e-3)


def _general_ids() -> list[str]:
    return [
        aircraft_id
        for aircraft_id in _DB.aircraft_ids
        if "General" in _DB.performance_aircraft(aircraft_id).jet_coefficients
    ]


def _thrust_or_none(
    row: aircraft.JetEngineCoefficients, **conditions: float
) -> float | None:
    """The thrust of a ``General`` row, or ``None`` where its fit falls."""
    try:
        return row.corrected_net_thrust_lb(**conditions)
    except ValueError:
        return None


def _climb_setting(aircraft_id: str) -> float | None:
    """The first setting that gives the rated climb thrust, of those engines have.

    At 250 kt, 3 000 ft and the standard temperature there, an EPR from 1.2 to
    2.1 or a fan speed from 65 % to 105 %, in steps of a hundredth of the range.
    """
    table = _DB.performance_aircraft(aircraft_id).jet_coefficients
    point = {
        "calibrated_airspeed_kt": 250.0,
        "pressure_altitude_ft": 3000.0,
        "temperature_c": 9.06,
    }
    general = table["General"]
    name, low, high = (
        ("fan_speed_percent", 65.0, 105.0)
        if general.k3 is not None
        else ("engine_pressure_ratio", 1.2, 2.1)
    )
    climb = table["MaxClimb"].corrected_net_thrust_lb(**point)
    settings = [low + (high - low) * step / 100.0 for step in range(101)]
    thrusts = [_thrust_or_none(general, **point, **{name: value}) for value in settings]
    reached = [
        value
        for value, thrust in zip(settings, thrusts, strict=True)
        if thrust is not None and thrust >= climb
    ]
    return reached[0] if reached and reached[0] > low else None


def test_every_general_row_reaches_its_climb_thrust_at_a_setting_engines_have() -> None:
    """The rated climb thrust is one of the thrusts the free setting can give.

    The A310-304 is the one row that does not reach it: it turns at 48 in the
    columns of the pressure ratio, and gives the climb thrust at 97, which is a
    fan speed in per cent.
    """
    ids = _general_ids()
    assert len(ids) == 75
    assert [name for name in ids if _climb_setting(name) is None] == ["A310-304"]
    row = _DB.performance_aircraft("A310-304").jet_coefficients["General"]
    assert (row.k1, row.k2) == (-1131.6, 11.8)


# --------------------------------------------------------------------------
# A departure with a step at a non-rated thrust
# --------------------------------------------------------------------------
_HOT = aircraft.Aerodrome(elevation_ft=0.0, temperature_c=40.0)
_STANDARD = aircraft.Aerodrome(elevation_ft=0.0, temperature_c=15.0)


def _climb(
    end_altitude_ft: float, rating: str = "General", **setting: Any
) -> aircraft.DepartureStep:
    return aircraft.DepartureStep(
        step_type="Climb",
        thrust_rating=rating,
        flap_id="1",
        end_altitude_ft=end_altitude_ft,
        **setting,
    )


def _steps(*climbs: aircraft.DepartureStep) -> list[aircraft.DepartureStep]:
    takeoff = aircraft.DepartureStep(
        step_type="Takeoff", thrust_rating="MaxTakeoff", flap_id="5"
    )
    return [takeoff, *climbs]


def _reference_jet(
    general: aircraft.JetEngineCoefficients | None,
) -> aircraft.PerformanceAircraft:
    """The JETW of Doc 29 Vol. 3 (sheets C-1 to C-4) with a ``General`` row added."""
    jet = {
        "MaxTakeoff": aircraft.JetEngineCoefficients(
            e=25000.0, f=-25.0, ga=0.3, gb=1e-5, h=0.0
        )
    }
    if general is not None:
        jet["General"] = general
    return aircraft.PerformanceAircraft(
        aircraft_id="JETW",
        n_engines=2,
        max_static_thrust_lb=25000.0,
        max_landing_weight_lb=159222.0,
        jet_coefficients=jet,
        aerodynamic_coefficients={
            ("D", "1"): aircraft.AerodynamicCoefficients(drag_ratio=0.06),
            ("D", "5"): aircraft.AerodynamicCoefficients(
                drag_ratio=0.07, ground_roll_coefficient=0.0075, speed_coefficient=0.4
            ),
        },
    )


def _fly(
    airframe: aircraft.PerformanceAircraft,
    steps: list[aircraft.DepartureStep],
    at: aircraft.Aerodrome = _STANDARD,
) -> list[tuple[float, float, float]]:
    """Height, calibrated airspeed and thrust of each point of a departure."""
    flown = aircraft.departure_profile(
        airframe, steps, weight_lb=135000.0, aerodrome=at
    )
    return [
        (
            point.altitude_ft,
            at.calibrated_airspeed_kt(point.true_airspeed_kt, point.altitude_ft),
            point.corrected_net_thrust_lb,
        )
        for point in flown.points
    ]


@pytest.mark.parametrize("aerodrome", [_STANDARD, _HOT])
def test_a_step_flies_its_own_pressure_ratio(aerodrome: aircraft.Aerodrome) -> None:
    """The thrust at the end of the step is Eq. B-9a there, on a hot day too.

    Eq. B-11 would put an ``E`` of -65 083 lb in the place of a rated thrust on
    the hot one, and its value is negative.
    """
    points = _fly(
        _reference_jet(_G2_PRESSURE),
        _steps(_climb(3000.0, engine_pressure_ratio=1.4)),
        aerodrome,
    )
    height, speed, thrust = points[-1]
    assert height == pytest.approx(3000.0)
    # 1.4 x 87817.6 - 1.96 x 18693.1 = 86306.164, and h is 3000 ft at 29.92 inHg.
    expected = -65083.3 - 7.25 * speed - 57.54 + 0.23175 + 86306.164
    assert thrust == pytest.approx(expected, abs=1e-3)


def test_a_change_of_setting_gets_the_transition_of_a_change_of_rating() -> None:
    """B6.1.6 puts 1 000 ft between two thrusts; one setting held needs none."""
    jet = _reference_jet(_G2_FAN)
    held = _fly(
        jet,
        _steps(
            _climb(2000.0, fan_speed_percent=95.0),
            _climb(3000.0, fan_speed_percent=95.0),
        ),
    )
    cut = _fly(
        jet,
        _steps(
            _climb(2000.0, fan_speed_percent=95.0),
            _climb(3000.0, fan_speed_percent=88.0),
        ),
    )
    assert len(held) == 5
    assert len(cut) == 6
    # Eq. B-9b falls by 369.8 x 7 - 4.835 x (95^2 - 88^2) lb at theta = 1.
    assert cut[4][2] - cut[3][2] == pytest.approx(-3605.0, abs=60.0)


@pytest.mark.parametrize(
    ("general", "name", "held"),
    [
        (_G2_FAN, "fan_speed_percent", 95.0),
        (_G2_PRESSURE, "engine_pressure_ratio", 1.4),
    ],
)
def test_the_smallest_change_of_setting_is_a_change(
    general: aircraft.JetEngineCoefficients, name: str, held: float
) -> None:
    """B6.1.6 says "any changes", so no tolerance stands between two settings."""
    after = math.nextafter(held, 0.0)
    steps = _steps(_climb(2000.0, **{name: held}), _climb(3000.0, **{name: after}))
    assert len(_fly(_reference_jet(general), steps)) == 6


# --------------------------------------------------------------------------
# What is refused, and by what name
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("setting", "said"),
    [
        ({}, r"'fan_speed_percent' and of no other.*K3 and K4.*B-9b.*got none"),
        ({"engine_pressure_ratio": 1.4}, r"got 'engine_pressure_ratio'"),
        (
            {"engine_pressure_ratio": 1.4, "fan_speed_percent": 90.0},
            r"got 'engine_pressure_ratio' and 'fan_speed_percent'",
        ),
        (
            {"fan_speed_percent": 0.9},
            r"falls as the setting rises.*rises only above 38\.24",
        ),
    ],
)
def test_a_general_step_without_the_setting_it_needs_is_refused(
    setting: dict[str, float], said: str
) -> None:
    """Before, the first was flown at 9 006 lb, a thrust of no setting."""
    airframe = _DB.performance_aircraft("737300")
    steps = _steps(_climb(3000.0, **setting))
    with pytest.raises(
        ValueError, match=rf"^aircraft '737300', thrust rating 'General': .*{said}"
    ):
        _fly(airframe, steps)


@pytest.mark.parametrize(
    "general",
    [
        aircraft.JetEngineCoefficients(e=11106.0, f=-10.09, ga=-0.0409, gb=0.0, h=0.0),
        aircraft.JetEngineCoefficients(
            e=11106.0,
            f=-10.09,
            ga=-0.0409,
            gb=0.0,
            h=0.0,
            k1=0.0,
            k2=0.0,
            k3=0.0,
            k4=0.0,
        ),
    ],
)
def test_a_general_row_without_its_coefficients_is_refused(
    general: aircraft.JetEngineCoefficients,
) -> None:
    airframe, steps = _reference_jet(general), _steps(_climb(3000.0))
    with pytest.raises(ValueError, match=r"'General': .*hold none of the four"):
        _fly(airframe, steps)


def test_the_a310_304_has_no_thrust_at_a_pressure_ratio() -> None:
    """Its K1 and K2 are those of a fan speed: thrust falls as the ratio rises."""
    airframe = _DB.performance_aircraft("A310-304")
    steps = [
        aircraft.DepartureStep(
            step_type="Takeoff",
            thrust_rating="General",
            flap_id="1500",
            engine_pressure_ratio=1.5,
        )
    ]
    with pytest.raises(ValueError, match=r"'A310-304'.*rises only above 47\.95"):
        _fly(airframe, steps)


@pytest.mark.parametrize("names", [("k1", "k2"), ("k3", "k4")])
@pytest.mark.parametrize(
    ("linear", "square", "setting", "said"),
    [
        # The slope is linear + 2 x square x setting. A straight line has no
        # turn, and a parabola that falls from zero on has it at none of the
        # settings an engine takes: both fall everywhere.
        (-5.0, 0.0, 1.4, "rises at no setting"),
        (-5.0, -1.0, 1.4, "rises at no setting"),
        # 10 x - 2 x^2 rises up to 2.5, and -10 x + 2 x^2 from there on.
        (10.0, -2.0, 2.6, r"rises only below 2\.5"),
        (-10.0, 2.0, 2.4, r"rises only above 2\.5"),
    ],
)
def test_a_setting_where_the_fit_falls_is_refused_and_says_where_it_rises(
    names: tuple[str, str], linear: float, square: float, setting: float, said: str
) -> None:
    pair = dict(zip(names, (linear, square), strict=True))
    row = aircraft.JetEngineCoefficients(
        e=10000.0, f=-10.0, ga=0.0, gb=0.0, h=0.0, **pair
    )
    read = "engine_pressure_ratio" if names[0] == "k1" else "fan_speed_percent"
    with pytest.raises(ValueError, match=rf"^'{read}'.* falls .*: the fit {said},"):
        _at_200_kt(row, 15.0, **{read: setting})


def test_a_rated_step_reads_no_setting() -> None:
    steps = [
        aircraft.DepartureStep(
            step_type="Takeoff",
            thrust_rating="MaxTakeoff",
            flap_id="5",
            fan_speed_percent=90.0,
        )
    ]
    airframe = _reference_jet(None)
    with pytest.raises(ValueError, match=r"'MaxTakeoff': 'fan_speed_percent' sets a"):
        _fly(airframe, steps)


@pytest.mark.parametrize(
    ("setting", "said"),
    [
        ({"fan_speed_percent": 90.0}, "'fan_speed_percent' sets a non-rated thrust"),
        ({}, "coefficients hold a term of K1 to K4"),
    ],
)
def test_a_rated_row_with_the_terms_of_a_setting_is_refused(
    setting: dict[str, float], said: str
) -> None:
    """It took the setting, and left out the high-temperature thrust of a rating."""
    airframe = dataclasses.replace(
        _reference_jet(None), jet_coefficients={"MaxTakeoff": _G2_FAN}
    )
    steps = [
        aircraft.DepartureStep(
            step_type="Takeoff", thrust_rating="MaxTakeoff", flap_id="5", **setting
        )
    ]
    with pytest.raises(
        ValueError, match=rf"^aircraft 'JETW', thrust rating 'MaxTakeoff': .*{said}"
    ):
        _fly(airframe, steps, _HOT)


def test_a_high_temperature_row_with_the_terms_of_a_setting_is_named() -> None:
    """The refusal asked for a fan speed, and named no aircraft and no rating."""
    airframe = _reference_jet(None)
    airframe = dataclasses.replace(
        airframe,
        jet_coefficients={**airframe.jet_coefficients, "MaxTkoffHiTemp": _G2_FAN},
    )
    steps = _steps(_climb(2000.0, "MaxTakeoff"))
    with pytest.raises(
        ValueError,
        match=r"^aircraft 'JETW', thrust rating 'MaxTkoffHiTemp': .*K1 to K4",
    ):
        _fly(airframe, steps)


def test_a_propeller_rating_reads_no_setting() -> None:
    airframe = aircraft.PerformanceAircraft(
        aircraft_id="PROP",
        n_engines=2,
        max_static_thrust_lb=5000.0,
        max_landing_weight_lb=30000.0,
        propeller_coefficients={
            "MaxTakeoff": aircraft.PropellerEngineCoefficients(
                efficiency=0.85, power_hp=1700.0
            )
        },
        aerodynamic_coefficients=_reference_jet(None).aerodynamic_coefficients,
    )
    steps = [
        aircraft.DepartureStep(
            step_type="Takeoff",
            thrust_rating="MaxTakeoff",
            flap_id="5",
            engine_pressure_ratio=1.4,
        )
    ]
    with pytest.raises(ValueError, match=r"'PROP'.*'engine_pressure_ratio'.*propeller"):
        _fly(airframe, steps)


@pytest.mark.parametrize("rating", ["AdaptedThrust", "MinimumThrust"])
def test_a_solved_thrust_reads_no_setting(rating: str) -> None:
    with pytest.raises(ValueError, match=rf"'fan_speed_percent'.*'{rating}' is solved"):
        _climb(3000.0, rating, fan_speed_percent=90.0)


def _level(rating: str, **setting: float) -> aircraft.DepartureStep:
    return aircraft.DepartureStep(
        step_type="Level",
        thrust_rating=rating,
        flap_id="1",
        distance_ft=5000.0,
        **setting,
    )


@pytest.mark.parametrize("rating", ["General", "MaxTakeoff", "AdaptedThrust"])
@pytest.mark.parametrize(
    "setting", [{"engine_pressure_ratio": 1.4}, {"fan_speed_percent": 90.0}]
)
def test_a_level_step_reads_no_setting_at_any_rating(
    rating: str, setting: dict[str, float]
) -> None:
    """Its thrust was that of level flight at any fan speed, and nothing said so."""
    with pytest.raises(
        ValueError, match=rf"'{next(iter(setting))}' sets .*thrust of a Level step"
    ):
        _level(rating, **setting)


def test_a_level_step_without_a_setting_holds_height_and_speed() -> None:
    """Eq. B-30 per engine: 0.06 / 2 of the weight over the pressure ratio."""
    steps = _steps(_climb(2000.0, "MaxTakeoff"), _level("AdaptedThrust"))
    height, _, thrust = _fly(_reference_jet(None), steps)[-1]
    assert height == pytest.approx(2000.0)
    assert thrust == pytest.approx(0.03 * 135000.0 / _STANDARD.pressure_ratio(2000.0))


@pytest.mark.parametrize("before", [{"fan_speed_percent": 90.0}, {}])
def test_a_level_step_written_general_flies_as_an_adapted_one(
    before: dict[str, float],
) -> None:
    """The point B6.1.6 inserts before it asked for the setting the step refuses."""
    climb = _climb(2000.0, "General" if before else "MaxTakeoff", **before)
    airframe = _reference_jet(_G2_FAN)
    general = _fly(airframe, _steps(climb, _level("General")))
    assert general == _fly(airframe, _steps(climb, _level("AdaptedThrust")))
    level = 0.03 * 135000.0 / _STANDARD.pressure_ratio(2000.0)
    assert [point[2] for point in general[-2:]] == pytest.approx([level, level])


@pytest.mark.parametrize(
    ("step_type", "ends"),
    [
        ("Takeoff", {}),
        ("Climb", {"end_altitude_ft": 1000.0}),
        (
            "Accelerate",
            {"end_calibrated_airspeed_kt": 220.0, "energy_share_percent": 60.0},
        ),
        ("Level-Accelerate", {"end_calibrated_airspeed_kt": 220.0}),
    ],
)
def test_every_other_step_type_flies_the_setting_it_is_given(
    step_type: str, ends: dict[str, float]
) -> None:
    """Less fan speed is less thrust at the end of each of the four."""
    ending = {}
    for fan_speed in (95.0, 88.0):
        step = aircraft.DepartureStep(
            step_type=step_type,
            thrust_rating="General",
            flap_id="5",
            fan_speed_percent=fan_speed,
            **ends,
        )
        steps = [step] if step_type == "Takeoff" else _steps(step)
        ending[fan_speed] = _fly(_reference_jet(_G2_FAN), steps)[-1][2]
    # Eq. B-9b between the two, as above: 3605 lb at theta = 1, and a little more
    # in the colder air the climbing steps end in.
    assert ending[88.0] - ending[95.0] == pytest.approx(-3605.0, abs=100.0)


@pytest.mark.parametrize("name", ["engine_pressure_ratio", "fan_speed_percent"])
def test_a_setting_that_is_not_positive_is_refused(name: str) -> None:
    with pytest.raises(ValueError, match=f"'{name}' must be positive"):
        _climb(3000.0, **{name: 0.0})


def test_setting_coefficients_come_in_pairs_and_one_pair_at_a_time() -> None:
    rated = {"e": 1.0, "f": 0.0, "ga": 0.0, "gb": 0.0, "h": 0.0}
    with pytest.raises(ValueError, match="'k1' and 'k2' are the two"):
        aircraft.JetEngineCoefficients(**rated, k1=1.0)
    with pytest.raises(ValueError, match="'k3' and 'k4' are the two"):
        aircraft.JetEngineCoefficients(**rated, k4=1.0)
    with pytest.raises(ValueError, match="an engine is set by one of the two"):
        aircraft.JetEngineCoefficients(**rated, k1=1.0, k2=0.0, k3=1.0, k4=0.0)


# --------------------------------------------------------------------------
# The four columns in an export
# --------------------------------------------------------------------------
def _export_with_jet_table(root: Path, text: str) -> Path:
    source = files("phonometry.aircraft.data.anp")
    for table in source.iterdir():
        if table.name.endswith(".csv"):
            (root / table.name).write_text(table.read_text(encoding="utf-8"), "utf-8")
    (root / "Jet_engine_coefficients.csv").write_text(text, encoding="utf-8")
    return root


def _jet_table() -> str:
    table = files("phonometry.aircraft.data.anp") / "Jet_engine_coefficients.csv"
    return table.read_text(encoding="utf-8")


def test_an_export_without_the_four_columns_flies_its_ratings_only(
    tmp_path: Path,
) -> None:
    text = "\n".join(
        ";".join(line.split(";")[:7]) for line in _jet_table().splitlines()
    )
    database = aircraft.load_anp_database(_export_with_jet_table(tmp_path, text))
    flown = database.flight_profile("737300", "D", aerodrome=_STANDARD)
    bundled = _DB.flight_profile("737300", "D", aerodrome=_STANDARD)
    assert flown.points == bundled.points
    airframe, steps = database.performance_aircraft("737300"), _steps(_climb(3000.0))
    with pytest.raises(ValueError, match="hold none of the four"):
        _fly(airframe, steps)


def test_an_export_that_writes_zeros_for_blanks_reads_the_same(tmp_path: Path) -> None:
    text = "\n".join(
        ";".join(cell or "0" for cell in line.split(";"))
        for line in _jet_table().splitlines()
    )
    database = aircraft.load_anp_database(_export_with_jet_table(tmp_path, text))
    flown = database.flight_profile("737300", "D", aerodrome=_STANDARD)
    assert flown.points == _DB.flight_profile("737300", "D", aerodrome=_STANDARD).points
    row = database.performance_aircraft("737300").jet_coefficients["General"]
    assert _at_200_kt(row, 15.0, fan_speed_percent=90.0) == pytest.approx(_FAN_LB)


def test_an_export_that_lost_the_sign_of_k1_is_refused_by_name(
    tmp_path: Path,
) -> None:
    """The 747-400 has no K2, so a negative K1 leaves a line that only falls."""
    whole = "747400;General;-49250.0;0;0;0;0;62210;0;;"
    assert whole in _jet_table()
    text = _jet_table().replace(whole, whole.replace(";62210;", ";-62210;"))
    database = aircraft.load_anp_database(_export_with_jet_table(tmp_path, text))
    steps = [
        aircraft.DepartureStep(
            step_type="Takeoff",
            thrust_rating="General",
            flap_id="10",
            engine_pressure_ratio=1.5,
        )
    ]
    airframe = database.performance_aircraft("747400")
    with pytest.raises(
        ValueError, match=r"^aircraft '747400', thrust rating 'General': .*no setting"
    ):
        _fly(airframe, steps)


def test_an_export_with_half_a_pair_is_refused_with_its_place(tmp_path: Path) -> None:
    """A lost K4 would leave a thrust that falls as the fan speed rises."""
    whole = "737300;General;11106.0;-10.09;-0.0409;0;0;;;-369.8;4.835"
    lines = _jet_table().splitlines()
    line = lines.index(whole) + 1
    text = _jet_table().replace(whole, whole.removesuffix("4.835"))
    root = _export_with_jet_table(tmp_path, text)
    with pytest.raises(
        ValueError,
        match=rf"^ANP table 'Jet_engine_coefficients\.csv', line {line}: .*'k3' and 'k4'",
    ):
        aircraft.load_anp_database(root)
