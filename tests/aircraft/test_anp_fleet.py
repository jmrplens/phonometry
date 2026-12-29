#  Copyright (c) 2026. Jose Manuel Requena Plens
"""EASA ANP fleet loader and its bridge to the ECAC Doc 29 chain.

The primary check is a clean-room round-trip: the loader must recover the ANP
database's own published NPD values exactly when interpolated at a tabulated
(power, distance) node. This validates the parser and the log-linear/power
interpolation, which are the main risk in wiring the real fleet data in.
"""

from __future__ import annotations

import contextlib
import csv
import dataclasses
import inspect
import re
import warnings
from importlib.resources import files
from typing import TYPE_CHECKING, Any

import matplotlib as mpl
import numpy as np
import pytest
from doc29_appendix_g_data import (
    SF340_MAX_STATIC_THRUST_LB,
    SF340_POWER_PARAMETER,
    SF340_PROPELLER,
    sf340_departure_percent,
)
from doc29_negative_thrust_data import (
    NEGATIVE_ARRIVALS,
    NODE_HEIGHT_FT,
    level_below_node_db,
    node_thrust_lb,
    rows,
)

mpl.use("Agg")
import matplotlib.pyplot as plt

from phonometry.aircraft import (
    Aerodrome,
    AirportNoiseWarning,
    ANPAircraft,
    ANPDatabase,
    ANPNPDCurves,
    ANPProfile,
    FlightProfileWarning,
    FlightSegmentState,
    event_level,
    load_anp_database,
    noise_contour,
)

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

_FT_M = 0.3048
_KT_MS = 0.514444
#: Representative aircraft with both NPD data and a fixed-point profile: a heavy
#: jet (wing), a narrowbody (fuselage) and a propeller aircraft.
_REPRESENTATIVE = ("747100", "727200", "PA31")
_DB = load_anp_database()


def _static_thrusts_in_percent_lb() -> dict[str, float]:
    """The types indexed on a percentage, with the static thrust it is taken of.

    Parsed from the bundled ``Aircraft.csv`` apart from the library.
    """
    text = files("phonometry.aircraft.data.anp").joinpath("Aircraft.csv")
    rows = csv.DictReader(
        text.read_text(encoding="utf-8-sig").splitlines(), delimiter=";"
    )
    return {
        row["ACFT_ID"]: float(row["Max Sea Level Static Thrust (lb)"])
        for row in rows
        if row["Power Parameter"] == "CNT (% of Max Static Thrust)"
    }


_PERCENT_THRUST_LB = _static_thrusts_in_percent_lb()


def _told_of_far_powers(*, when: bool) -> AbstractContextManager[object]:
    """The advisory on powers far outside the NPD table, asked for where it is due."""
    if when:
        return pytest.warns(AirportNoiseWarning, match="The level is extrapolated")
    return contextlib.nullcontext()


def _npd_oracle() -> list[dict[str, str]]:
    """Independent parse of the bundled NPD CSV (the published-value oracle)."""
    text = files("phonometry.aircraft.data.anp").joinpath("NPD_data.csv").read_text()
    return list(csv.DictReader(text.splitlines(), delimiter=";"))


def test_database_loads_full_fleet() -> None:
    ids = _DB.aircraft_ids
    assert len(ids) > 100  # full EASA ANP v2.3 (155 aircraft types)
    for rep in _REPRESENTATIVE:
        assert rep in ids
    assert "A320-211" in ids  # a modern narrowbody present in the full DB


def test_metadata_and_mounting_mapping() -> None:
    assert _DB.aircraft("747100").mounting == "wing"
    assert _DB.aircraft("727200").mounting == "fuselage"
    assert _DB.aircraft("PA31").mounting == "propeller"
    assert _DB.aircraft("747100").n_engines == 4
    assert "747" in _DB.aircraft("747100").description


def test_npd_round_trip_is_exact() -> None:
    """Every tabulated (power, distance) node is recovered to machine precision."""
    npd_ids = {_DB.aircraft(a).npd_id: a for a in _REPRESENTATIVE}
    dist_cols = [c for c in _npd_oracle()[0] if c.startswith("L_") and c.endswith("ft")]
    checked = 0
    for row in _npd_oracle():
        if row["NPD_ID"] not in npd_ids or row["Noise Metric"] not in ("SEL", "LAmax"):
            continue
        curves = _DB.npd_curves(
            npd_ids[row["NPD_ID"]], row["Op Mode"], row["Noise Metric"]
        )
        power = float(row["Power Setting"])
        for col in dist_cols:
            d_m = float(col[2:-2]) * _FT_M
            expected = float(row[col])
            got = curves.level(power, d_m)
            assert got == pytest.approx(expected, abs=1e-9), (row["NPD_ID"], col)
            checked += 1
    assert checked > 100  # all three aircraft, both metrics, both operations


def test_npd_log_midpoint_interpolation() -> None:
    """Between two nodes the level is log-linear in distance (Doc 29 Eq. 4-4)."""
    curves = _DB.npd_curves("747100", "departure", "SEL")
    d0, d1 = curves.distances_m[0], curves.distances_m[1]
    mid = curves.level(curves.powers[0], np.sqrt(d0 * d1))
    assert mid == pytest.approx(
        0.5 * (curves.levels[0, 0] + curves.levels[0, 1]), abs=1e-9
    )


def test_modern_aircraft_has_npd_but_no_fixed_point_profile() -> None:
    """A320-211 ships only procedural steps: NPD loads, the profile guard fires."""
    curves = _DB.npd_curves("A320-211", "departure", "SEL")
    assert curves.levels.shape[1] == 10
    with pytest.raises(
        KeyError,
        match=r"no fixed-point profile for aircraft 'A320-211'.*"
        r"only procedural-step profiles",
    ):
        _DB.profile("A320-211", "departure")


def test_profile_units_and_ground_roll_mask() -> None:
    dep = _DB.profile("747100", "departure")
    assert isinstance(dep, ANPProfile)
    assert dep.path.shape[1] == 5
    # First departure point of 747100: distance 0 ft, altitude 0 ft, TAS 35 kt.
    assert dep.path[0, 0] == pytest.approx(0.0)
    assert dep.path[0, 2] == pytest.approx(0.0)
    assert dep.path[0, 4] == pytest.approx(35.0 * _KT_MS)
    # Only the initial zero-altitude segment is takeoff ground roll.
    assert dep.ground_roll[0]
    assert not dep.ground_roll[1:].any()
    assert not dep.landing_roll.any()
    arr = _DB.profile("747100", "arrival")
    # Landing rollout: the trailing zero-altitude segments, no takeoff roll.
    assert arr.landing_roll[-1]
    assert not arr.ground_roll.any()


@pytest.mark.parametrize("aircraft_id", _REPRESENTATIVE)
@pytest.mark.parametrize("operation", ["departure", "arrival"])
def test_event_level_finite(aircraft_id: str, operation: str) -> None:
    observer = [500.0, 600.0, 0.0]
    # The PA31 rolls out at 1000 rpm, and its approach table begins at 2380. The
    # loudest segment here, which LAmax takes alone, is within 5 dB of the table.
    with _told_of_far_powers(when=(aircraft_id, operation) == ("PA31", "arrival")):
        fr = _DB.event_level(aircraft_id, observer, operation, metric="exposure")
    assert np.isfinite(fr.level)
    # The aircraft-object accessor matches the database method.
    by_aircraft = _DB.aircraft(aircraft_id).event_level(
        observer, operation, metric="maximum"
    )
    by_database = _DB.event_level(aircraft_id, observer, operation, metric="maximum")
    assert by_aircraft.level == pytest.approx(by_database.level)


def test_noise_contour_smoke() -> None:
    x = np.linspace(-2000.0, 8000.0, 30)
    y = np.linspace(-3000.0, 3000.0, 25)
    contour = _DB.noise_contour("747100", "departure", x=x, y=y, metric="exposure")
    assert contour.levels.shape == (y.size, x.size)
    assert np.isfinite(contour.levels).all()
    # Loudest near the track (y = 0), quieter far to the side.
    near = contour.levels[np.argmin(np.abs(y)), np.argmin(np.abs(x - 4000.0))]
    far = contour.levels[0, np.argmin(np.abs(x - 4000.0))]
    assert near > far


def test_an_aerodrome_runs_the_chain_for_an_aircraft_with_no_fixed_point_profile() -> (
    None
):
    """The A320-211 has no tabulated departure, so only the flown profile reaches it."""
    from phonometry.aircraft.flight_performance import Aerodrome

    observer = [3000.0, 500.0, 0.0]
    with pytest.raises(KeyError, match=r"no fixed-point profile for aircraft"):
        _DB.event_level("A320-211", observer, "departure")
    flown = _DB.event_level(
        "A320-211", observer, "departure", aerodrome=Aerodrome(elevation_ft=0.0)
    )
    assert np.isfinite(flown.level)
    # It is the flown trajectory that was fed in, not some fallback: driving the
    # bare Doc 29 function with that path and the aircraft's own NPD curves
    # reaches the same level.
    from phonometry.aircraft.airport_noise import FlightSegmentState, event_level

    sel = _DB.npd_curves("A320-211", "departure", "SEL")
    lmax = _DB.npd_curves("A320-211", "departure", "LAmax")
    profile = _DB.procedural_profile(
        "A320-211", "departure", aerodrome=Aerodrome(elevation_ft=0.0)
    )
    by_hand = event_level(
        profile.path,
        observer,
        sel.powers,
        sel.distances_m,
        sel.levels,
        lmax.levels,
        mounting=_DB.aircraft("A320-211").mounting,
        segments=FlightSegmentState(
            ground_roll=profile.ground_roll, landing_roll=profile.landing_roll
        ),
    )
    assert flown.level == pytest.approx(by_hand.level)


def test_the_aerodrome_also_answers_for_the_impedance_adjustment() -> None:
    """One field, one atmosphere: Appendix B and the section 4 adjustment share it."""
    from phonometry.aircraft.flight_performance import Aerodrome

    hot = Aerodrome(elevation_ft=5000.0, temperature_c=35.0)
    observer = [3000.0, 500.0, 0.0]
    followed = _DB.event_level("A320-211", observer, "departure", aerodrome=hot)
    # Stating the field's own conditions by hand cannot change the answer: they
    # are what the aerodrome was already answering with.
    at_field_kpa = hot.pressure_ratio(hot.elevation_ft) * 101.325
    stated = _DB.event_level(
        "A320-211",
        observer,
        "departure",
        aerodrome=hot,
        temperature_c=35.0,
        static_pressure_kpa=at_field_kpa,
    )
    assert followed.level == pytest.approx(stated.level)
    # Leaving the standard atmosphere in place instead does change it, which is
    # the mistake a caller can no longer make by omission.
    standard_day = _DB.event_level(
        "A320-211",
        observer,
        "departure",
        aerodrome=hot,
        temperature_c=15.0,
        static_pressure_kpa=101.325,
    )
    assert standard_day.level != pytest.approx(followed.level)


def test_no_aerodrome_leaves_the_fixed_point_chain_exactly_as_it_was() -> None:
    """The tabulated trajectory and the standard atmosphere, as before the model."""
    flyover = _DB.event_level("747100", [3000.0, 500.0, 0.0], "departure")
    assert float(flyover.level) == pytest.approx(100.4, abs=0.05)
    # Spelling out the old defaults reaches the same number, so the None
    # sentinels resolve to what the signature used to name.
    spelled = _DB.event_level(
        "747100",
        [3000.0, 500.0, 0.0],
        "departure",
        temperature_c=15.0,
        static_pressure_kpa=101.325,
    )
    assert flyover.level == pytest.approx(spelled.level)


def test_external_directory_load(tmp_path: object) -> None:
    """The loader reads a user-supplied CSV export directory (archive naming)."""
    import pathlib

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in ("Aircraft.csv", "NPD_data.csv", "Default_fixed_point_profiles.csv"):
        (root / f"ANP2.3_{name}").write_text(src.joinpath(name).read_text())
    db = load_anp_database(root)
    assert db.npd_curves("727200", "arrival", "SEL").levels.shape[1] == 10


def test_error_paths() -> None:
    with pytest.raises(KeyError, match=r"aircraft 'NOPE' not in this ANP database"):
        _DB.aircraft("NOPE")
    with pytest.raises(ValueError, match=r"'metric' must be one of"):
        _DB.npd_curves("747100", "departure", "EPNL")
    with pytest.raises(ValueError, match=r"'operation' must be one of"):
        _DB.npd_curves("747100", "sideways", "SEL")  # type: ignore[arg-type]
    for spelling in ("Departure", "d", "approach", "takeoff", " A "):
        with pytest.raises(ValueError, match=r"'operation' must be one of"):
            _DB.npd_curves("747100", spelling, "SEL")  # type: ignore[arg-type]
    with pytest.raises(
        KeyError, match=r"no fixed-point profile for aircraft 'PA31'.*stage length 9"
    ):
        _DB.profile("PA31", "departure", stage_length=9)


def test_profile_unknown_aircraft_reports_missing_aircraft() -> None:
    """An unknown id raises the 'unknown aircraft' error, not 'no profile'."""
    with pytest.raises(KeyError, match="not in this ANP database"):
        _DB.profile("NOPE", "departure")


def test_parsed_arrays_are_read_only() -> None:
    """NPD and profile arrays are exposed as read-only views."""
    curves = _DB.npd_curves("747100", "departure", "SEL")
    for arr in (curves.powers, curves.distances_m, curves.levels):
        assert not arr.flags.writeable
        with pytest.raises(ValueError, match="read-only"):
            arr[0] = 0.0
    assert not _DB.profile("747100", "departure").path.flags.writeable


def test_npd_curves_reject_level_table_short_of_its_powers() -> None:
    """A level table one power row short cannot be built into a curve set."""
    curves = _DB.npd_curves("747100", "departure", "SEL")
    short = curves.levels[:-1]
    with pytest.raises(
        ValueError, match=r"'levels'.*must each carry one value per power setting"
    ):
        dataclasses.replace(curves, levels=short)


def test_npd_curves_reject_level_table_short_of_its_distances() -> None:
    """The distance axis is pinned on its own: the power axis still agrees."""
    curves = _DB.npd_curves("747100", "departure", "SEL")
    short = curves.levels[:, :-1]
    with pytest.raises(ValueError, match=r"'levels \(axis 1\)'"):
        dataclasses.replace(curves, levels=short)


def test_npd_curves_reject_level_table_with_an_extra_axis() -> None:
    """Both counts agree on a (powers, distances, 1) table; the rank pin does not."""
    curves = _DB.npd_curves("747100", "departure", "SEL")
    boxed = curves.levels[:, :, None]
    with pytest.raises(ValueError, match="'levels' must have 2 axes"):
        dataclasses.replace(curves, levels=boxed)


def test_profile_rejects_roll_mask_missing_a_segment() -> None:
    """The roll masks are per segment, so one entry short is not a profile."""
    prof = _DB.profile("747100", "departure")
    short = prof.ground_roll[:-1]
    with pytest.raises(
        ValueError, match=r"'ground_roll'.*must each carry one value per segment"
    ):
        dataclasses.replace(prof, ground_roll=short)


def test_profile_rejects_roll_mask_with_an_extra_axis() -> None:
    """A column-shaped mask counts one entry per segment and is still refused."""
    prof = _DB.profile("747100", "departure")
    column = np.asarray(prof.ground_roll)[:, None]
    with pytest.raises(ValueError, match="'ground_roll' must have one axis"):
        dataclasses.replace(prof, ground_roll=column)


def test_profile_names_the_segments_and_not_the_vertices_it_counted() -> None:
    """A profile of N breakpoints has N-1 segments, and the message says so.

    Naming the count ``path`` would report one fewer than ``path`` holds and
    send a reader to measure the wrong attribute; naming it ``path segments``
    says which derived quantity the number is.
    """
    prof = _DB.profile("747100", "departure")
    vertices = len(prof.path)
    surplus = np.zeros(vertices, dtype=bool)
    with pytest.raises(ValueError, match=rf"'path segments' \({vertices - 1}\)"):
        dataclasses.replace(prof, ground_roll=surplus, landing_roll=surplus)


def test_profile_rejects_a_path_short_of_the_five_documented_columns() -> None:
    """The rank pin passes a two-column path; the figure dies reading column 2.

    ``path`` is documented as ``(N, 5)`` and the altitude the trajectory plot
    draws is column 2, so a path without it clears every per-segment count and
    stops at ``path[:, 2]`` with an ``IndexError`` that names neither the field
    nor the profile it came from.
    """
    prof = _DB.profile("747100", "departure")
    flat = np.asarray(prof.path)[:, :2]
    with pytest.raises(ValueError, match=r"'path' must have shape \(N, 5\)"):
        dataclasses.replace(prof, path=flat)


def test_a_profile_with_no_path_reports_no_segments_rather_than_minus_one() -> None:
    """An empty path has nought segments, which is a count and not an error."""
    prof = _DB.profile("747100", "departure")
    empty = dataclasses.replace(
        prof,
        path=np.zeros((0, np.asarray(prof.path).shape[1])),
        ground_roll=np.zeros(0, dtype=bool),
        landing_roll=np.zeros(0, dtype=bool),
    )
    assert len(empty.path) == 0


def test_profile_plot_highlights_full_roll_span() -> None:
    """The roll highlight includes both endpoints of every roll segment."""
    prof = _DB.profile("747100", "arrival")
    seg = prof.landing_roll
    n_roll_points = int(np.count_nonzero(np.r_[seg, False] | np.r_[False, seg]))
    # One more point than segments in the (contiguous) roll span.
    assert n_roll_points == int(seg.sum()) + 1


def test_pick_ambiguous_table_raises(tmp_path: object) -> None:
    """Two files matching the same table keyword raise an explicit error."""
    import pathlib

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    text = src.joinpath("Aircraft.csv").read_text()
    (root / "Aircraft.csv").write_text(text)
    (root / "ANP2.3_Aircraft.csv").write_text(text)  # second "aircraft" match
    (root / "NPD_data.csv").write_text(src.joinpath("NPD_data.csv").read_text())
    (root / "Default_fixed_point_profiles.csv").write_text(
        src.joinpath("Default_fixed_point_profiles.csv").read_text()
    )
    with pytest.raises(ValueError, match=r"ambiguous ANP table for 'aircraft'"):
        load_anp_database(root)


def test_utf8_bom_export_is_tolerated(tmp_path: object) -> None:
    """A leading BOM in an exported CSV does not corrupt the first column."""
    import pathlib

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in ("Aircraft.csv", "NPD_data.csv", "Default_fixed_point_profiles.csv"):
        (root / name).write_text("﻿" + src.joinpath(name).read_text(), encoding="utf-8")
    db = load_anp_database(root)
    assert "747100" in db.aircraft_ids  # first column not mangled by the BOM


def test_mismatched_sel_lamax_powers_raise() -> None:
    """A malformed database with SEL/LAmax power mismatch is rejected."""
    distances = np.array([60.0, 120.0, 240.0])
    sel = (
        np.array([8000.0, 12000.0]),
        np.array([[95.0, 90.0, 85.0], [99.0, 94.0, 89.0]]),
    )
    lmax = (
        np.array([8000.0, 14000.0]),  # different top power on purpose
        np.array([[90.0, 85.0, 80.0], [96.0, 91.0, 86.0]]),
    )
    aircraft = {
        "X": {
            "ACFT_ID": "X",
            "NPD_ID": "NX",
            "Power Parameter": "CNT",
            "Lateral Directivity Identifier": "Wing",
            "Number Of Engines": "2",
        }
    }
    npd = {("NX", "SEL", "D"): sel, ("NX", "LAmax", "D"): lmax}
    path = np.array([[0.0, 0.0, 0.0, 8000.0, 20.0], [1000.0, 0.0, 300.0, 8000.0, 80.0]])
    profiles = {("X", "D", "DEFAULT", 1): path}
    db = ANPDatabase(
        aircraft=aircraft, npd=npd, distances_m=distances, profiles=profiles
    )
    with pytest.raises(ValueError, match="power settings differ"):
        db.event_level("X", [100.0, 100.0, 0.0], "departure")


def test_plot_smoke_en_es() -> None:
    npd = _DB.npd_curves("747100", "departure", "SEL")
    assert isinstance(npd, ANPNPDCurves)
    ax = npd.plot()
    assert "747100" in ax.get_title()
    npd.plot(language="es")
    prof = _DB.profile("747100", "departure")
    ax2 = prof.plot(language="es")
    assert ax2.get_xlabel().startswith("Distancia")
    with pytest.raises(ValueError, match=r"Unknown language 'xx'"):
        npd.plot(language="xx")
    plt.close("all")


def test_aircraft_object_type() -> None:
    assert isinstance(_DB.aircraft("PA31"), ANPAircraft)


# ---------------------------------------------------------------------------
# Profile identity: Profile_ID is part of the parse key, so aircraft with
# several fixed-point profiles for the same operation and stage length
# (weight variants) must not have their points interleaved into one path.
# ---------------------------------------------------------------------------

_PROFILE_HEADER = (
    "ACFT_ID;Op Type;Profile_ID;Stage Length;Point Number;"
    "Distance (ft);Altitude AFE (ft);TAS (kt);Power Setting"
)


def _profiles_oracle() -> list[dict[str, str]]:
    """Independent parse of the bundled fixed-point profiles CSV."""
    text = (
        files("phonometry.aircraft.data.anp")
        .joinpath("Default_fixed_point_profiles.csv")
        .read_text()
    )
    return list(csv.DictReader(text.splitlines(), delimiter=";"))


def _synthetic_db(tmp_path: object, profile_rows: list[str]) -> ANPDatabase:
    """Bundled aircraft/NPD tables plus a synthetic fixed-point profile CSV."""
    import pathlib

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in ("Aircraft.csv", "NPD_data.csv"):
        (root / name).write_text(src.joinpath(name).read_text())
    (root / "Default_fixed_point_profiles.csv").write_text(
        "\n".join([_PROFILE_HEADER, *profile_rows]) + "\n"
    )
    return load_anp_database(root)


def test_colliding_profiles_stay_separate() -> None:
    """CNA206 D/1 ships DEFAULT and 3000LB: each loads whole, not interleaved."""
    prof = _DB.profile("CNA206", "departure", 1)
    assert prof.profile_id == "DEFAULT"
    assert prof.path.shape[0] == 9  # its own 9 CSV rows, not 9 + 9 merged
    # A departure climbs: altitude must be non-decreasing (the interleaved
    # merge produced a sawtooth with negative increments).
    assert np.all(np.diff(prof.path[:, 2]) >= 0.0)
    alt = _DB.profile("CNA206", "departure", 1, profile_id="3000LB")
    assert alt.profile_id == "3000LB"
    assert alt.path.shape[0] == 9
    assert np.all(np.diff(alt.path[:, 2]) >= 0.0)
    # The aircraft-object accessor threads profile_id through.
    via_acft = _DB.aircraft("CNA206").profile("departure", profile_id="3000LB")
    assert via_acft.path.shape == alt.path.shape


def test_profile_point_counts_match_csv_rows() -> None:
    """Every bundled profile loads exactly its own CSV rows, nothing merged."""
    counts: dict[tuple[str, str, str, int], int] = {}
    for row in _profiles_oracle():
        key = (
            row["ACFT_ID"],
            row["Op Type"],
            row["Profile_ID"],
            int(float(row["Stage Length"])),
        )
        counts[key] = counts.get(key, 0) + 1
    assert len(counts) > 50  # 77 bundled (aircraft, op, profile, stage) keys
    for (acft, op, pid, stage), n in counts.items():
        prof = _DB.profile(acft, op, stage, profile_id=pid)
        assert prof.path.shape[0] == n, (acft, op, pid, stage)
        assert prof.profile_id == pid


def test_synthetic_two_profile_export_selects_default(tmp_path: object) -> None:
    """With several profiles per key, DEFAULT wins unless profile_id says else."""
    db = _synthetic_db(
        tmp_path,
        [
            "747100;D;HEAVY;1;1;0.0;0.0;30.0;40000.0",
            "747100;D;HEAVY;1;2;5000.0;500.0;150.0;40000.0",
            "747100;D;DEFAULT;1;1;0.0;0.0;35.0;45000.0",
            "747100;D;DEFAULT;1;2;6000.0;800.0;160.0;45000.0",
            "747100;D;DEFAULT;1;3;12000.0;2000.0;180.0;42000.0",
        ],
    )
    prof = db.profile("747100", "departure", 1)
    assert prof.profile_id == "DEFAULT"
    assert prof.path.shape[0] == 3
    heavy = db.profile("747100", "departure", 1, profile_id="HEAVY")
    assert heavy.path.shape[0] == 2
    assert heavy.path[1, 2] == pytest.approx(500.0 * _FT_M)


def test_single_non_default_profile_is_selected(tmp_path: object) -> None:
    db = _synthetic_db(
        tmp_path,
        [
            "747100;D;ONLY;1;1;0.0;0.0;30.0;40000.0",
            "747100;D;ONLY;1;2;5000.0;500.0;150.0;40000.0",
        ],
    )
    assert db.profile("747100", "departure", 1).profile_id == "ONLY"


def test_ambiguous_profiles_without_default_raise(tmp_path: object) -> None:
    db = _synthetic_db(
        tmp_path,
        [
            "747100;D;LIGHT;1;1;0.0;0.0;30.0;40000.0",
            "747100;D;LIGHT;1;2;5000.0;500.0;150.0;40000.0",
            "747100;D;HEAVY;1;1;0.0;0.0;30.0;42000.0",
            "747100;D;HEAVY;1;2;5000.0;400.0;150.0;42000.0",
        ],
    )
    with pytest.raises(ValueError, match=r"'HEAVY', 'LIGHT'"):
        db.profile("747100", "departure", 1)
    assert (
        db.profile("747100", "departure", 1, profile_id="LIGHT").profile_id == "LIGHT"
    )
    with pytest.raises(
        KeyError, match=r"no fixed-point profile 'NOPE' for aircraft '747100'"
    ):
        db.profile("747100", "departure", 1, profile_id="NOPE")


def test_duplicate_point_numbers_raise(tmp_path: object) -> None:
    """A malformed table with duplicate point numbers errors instead of merging."""
    with pytest.raises(
        ValueError,
        match=r"fixed-point profile for aircraft '747100'.*"
        r"duplicate or non-consecutive point numbers",
    ):
        _synthetic_db(
            tmp_path,
            [
                "747100;D;DEFAULT;1;1;0.0;0.0;30.0;40000.0",
                "747100;D;DEFAULT;1;1;5000.0;500.0;150.0;40000.0",
            ],
        )


# --------------------------------------------------------------------------
# Procedural-step profiles (ECAC Doc 29 Vol. 2 Appendix B)
# --------------------------------------------------------------------------
def test_procedural_profile_reaches_an_aircraft_with_no_fixed_point_trajectory() -> (
    None
):
    """The gap this bridge used to have: an A320 publishes steps, not fixed points.

    The fixed-point accessor refuses it and says where to go instead, and the
    performance model flies the same aircraft's published procedure into a
    profile the Doc 29 chain reads without knowing which of the two it came
    from.
    """
    from phonometry.aircraft.flight_performance import Aerodrome

    with pytest.raises(KeyError, match=r"flight_profile\(\)"):
        _DB.profile("A320-211", "departure", 1)
    aerodrome = Aerodrome(elevation_ft=0.0, temperature_c=15.0)
    flown = _DB.flight_profile("A320-211", "departure", aerodrome=aerodrome)
    assert flown.operation == "D"
    assert flown.points[0].distance_ft == 0.0
    assert flown.points[-1].altitude_ft > flown.points[0].altitude_ft
    synthesised = _DB.procedural_profile("A320-211", "departure", aerodrome=aerodrome)
    assert synthesised.path.shape == (len(flown.points), 5)
    # The path is the same profile in the chain's units: feet to metres for the
    # distance and the height, knots to metres per second for the speed, and
    # the power setting left as the corrected net thrust per engine the NPD
    # tables are indexed on. All four columns, every point: a wrong factor on
    # the speed column alone changes no distance and no level anywhere in this
    # file, and silently moves every duration-weighted metric downstream.
    assert synthesised.path[:, 0] == pytest.approx(flown.distance_ft * _FT_M)
    assert synthesised.path[:, 2] == pytest.approx(flown.altitude_ft * _FT_M)
    assert synthesised.path[:, 3] == pytest.approx(flown.corrected_net_thrust_lb)
    assert synthesised.path[:, 4] == pytest.approx(flown.true_airspeed_kt * _KT_MS)
    assert synthesised.ground_roll[0]
    assert not synthesised.landing_roll.any()


def test_procedural_profile_feeds_the_doc29_chain() -> None:
    """A synthesised profile is an ANPProfile, so the noise functions take it."""
    from phonometry.aircraft.airport_noise import FlightSegmentState, event_level
    from phonometry.aircraft.flight_performance import Aerodrome

    prof = _DB.procedural_profile(
        "A320-211", "departure", aerodrome=Aerodrome(elevation_ft=0.0)
    )
    sel = _DB.npd_curves("A320-211", "departure", "SEL")
    lmax = _DB.npd_curves("A320-211", "departure", "LAmax")
    result = event_level(
        prof.path,
        [4000.0, 500.0, 0.0],
        sel.powers,
        sel.distances_m,
        sel.levels,
        lmax.levels,
        mounting=_DB.aircraft("A320-211").mounting,
        segments=FlightSegmentState(
            ground_roll=prof.ground_roll, landing_roll=prof.landing_roll
        ),
    )
    assert 50.0 < float(result.level) < 130.0


def test_performance_aircraft_carries_the_coefficient_tables() -> None:
    """The four Appendix B tables, gathered per aircraft from the CSV export."""
    acft = _DB.performance_aircraft("A320-211")
    assert acft.n_engines == 2
    assert acft.approach_weight_lb == pytest.approx(0.9 * acft.max_landing_weight_lb)
    assert "MaxClimb" in acft.jet_coefficients
    assert acft.flap("D", "ZERO").drag_ratio > 0.0


def test_performance_aircraft_tables_are_read_only_copies() -> None:
    """The coefficient tables cannot be edited after the aeroplane was checked.

    The database handed its own per-aircraft dictionaries to the record, so an
    assignment into one reached every later call; a caller's dictionary stayed
    the caller's to edit after the record had validated it.
    """
    import copy
    import pickle

    acft = _DB.performance_aircraft("A320-211")
    rating = next(iter(acft.jet_coefficients))
    with pytest.raises(TypeError, match="does not support item assignment"):
        acft.jet_coefficients[rating] = acft.jet_coefficients[rating]  # type: ignore[index]
    with pytest.raises(TypeError, match="does not support item assignment"):
        acft.aerodynamic_coefficients[("D", "X")] = acft.flap("D", "ZERO")  # type: ignore[index]
    assert dict(_DB.performance_aircraft("A320-211").jet_coefficients) == dict(
        acft.jet_coefficients
    )

    jets = dict(acft.jet_coefficients)
    own = dataclasses.replace(acft, jet_coefficients=jets)
    jets.clear()
    assert dict(own.jet_coefficients) == dict(acft.jet_coefficients)

    # The bytes are the ones made on this line, never read from elsewhere.
    for back in (pickle.loads(pickle.dumps(own)), copy.deepcopy(own)):  # noqa: S301
        assert back == own
        assert type(back.propeller_coefficients).__name__ == "mappingproxy"


def test_procedural_steps_are_returned_in_step_order() -> None:
    steps = _DB.procedural_steps("A320-211", "departure", 1)
    assert steps[0].kind == "takeoff"
    approach = _DB.procedural_steps("A320-211", "arrival")
    assert [s.kind for s in approach].count("land") == 1


def test_a_level_approach_step_holds_the_speed_of_the_step_below_it() -> None:
    """A published Level step with an empty start CAS, at its Eq. B-62 thrust.

    Eq. B-61 reads a start calibrated airspeed the A380's own approach does not
    give: its third step is a Level step with the speed column empty, flown at
    flap A_1+F for 11 893 ft at 3000 ft. A Level step changes neither height
    nor speed, so the speed is the one the step below it is entered at, and
    Eq. B-62 fixes the thrust at ``(W/delta)/N (R/cos eps)`` (folio B-39) with
    W the approach weight and delta the pressure ratio of the step's own level.
    Both are read here off a bundled fleet entry rather than a written fixture,
    because it is real ANP entries that leave the column empty.
    """
    from phonometry.aircraft.flight_performance import Aerodrome, ApproachStep

    steps = _DB.procedural_steps("A380-841", "arrival")
    level, below = steps[2], steps[3]
    assert isinstance(level, ApproachStep)
    assert isinstance(below, ApproachStep)
    assert level.kind == "level"
    assert level.start_calibrated_airspeed_kt is None
    # The tabulated pair the flown profile has to reproduce: the step's own
    # level, and the speed the step below it is entered at.
    level_ft, below_cas_kt = 3000.0, 205.0
    assert level.start_altitude_ft == level_ft
    assert below.start_calibrated_airspeed_kt == below_cas_kt
    # At sea level a step's own level is its altitude, and sea-level ISA is
    # where the idle step below it holds its tabulated start speed (B7.1.4).
    aerodrome = Aerodrome(elevation_ft=0.0, temperature_c=15.0)
    acft = _DB.performance_aircraft("A380-841")
    thrust_lb = (
        acft.approach_weight_lb
        / aerodrome.pressure_ratio(level_ft)
        / acft.n_engines
        * acft.flap("A", level.flap_id).drag_ratio
    )
    profile = _DB.flight_profile("A380-841", "arrival", aerodrome=aerodrome)
    flown = [
        p
        for p in profile.points
        if p.corrected_net_thrust_lb == pytest.approx(thrust_lb)
    ]
    assert flown, "no profile point carries the Level step's Eq. B-62 thrust"
    inherited_kt = aerodrome.true_airspeed_kt(below_cas_kt, level_ft)
    assert all(p.altitude_ft == level_ft for p in flown)
    assert all(p.true_airspeed_kt == pytest.approx(inherited_kt) for p in flown)


def test_procedural_steps_name_the_aircraft_that_publishes_none() -> None:
    with pytest.raises(KeyError, match=r"no procedural-step profile"):
        _DB.procedural_steps("747100", "departure", 1)


def test_ambiguous_procedural_profile_lists_the_identifiers() -> None:
    """The A350 publishes DEFAULT1 and DEFAULT2 and neither is 'DEFAULT'."""
    with pytest.raises(ValueError, match=r"'DEFAULT1', 'DEFAULT2'"):
        _DB.procedural_steps("A350-941", "arrival")


def test_a_named_procedure_is_the_one_flown_and_the_one_reported() -> None:
    """An explicit request wins over the DEFAULT, and an unpublished name is refused."""
    from phonometry.aircraft.flight_performance import Aerodrome

    flown = _DB.flight_profile(
        "A320-211",
        "departure",
        aerodrome=Aerodrome(elevation_ft=0.0),
        profile_id="ICAO_B",
    )
    assert flown.procedure_id == "ICAO_B"
    with pytest.raises(KeyError, match=r"no procedural-step profile 'NOPE'"):
        _DB.procedural_steps("A320-211", "departure", 1, profile_id="NOPE")


def test_a_lone_procedure_is_labelled_with_the_identifier_it_was_found_under(
    tmp_path: object,
) -> None:
    """``profile_id=None`` does not mean the answer came from 'DEFAULT'.

    A profile with nothing to choose between is taken whatever it is called, so
    the label has to come from the selection and not from the argument: a
    procedure published as ICAO_A is flown and then reported as ICAO_A, both by
    ``FlightProfile.procedure_id`` and by the ``ANPProfile.profile_id`` the
    noise chain reads it through.

    Only a user-supplied export gets here. Every key of the bundled v2.3 fleet
    that publishes procedural steps at all publishes a ``"DEFAULT"`` among
    them, bar the A350's approach, which publishes two and is refused as
    ambiguous, so the fixture trims one aircraft down to its ICAO_A departure.
    """
    import pathlib

    from phonometry.aircraft.flight_performance import Aerodrome

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in (
        "Aircraft.csv",
        "NPD_data.csv",
        "Default_fixed_point_profiles.csv",
        "Jet_engine_coefficients.csv",
        "Aerodynamic_coefficients.csv",
        "Default_weights.csv",
    ):
        (root / name).write_text(src.joinpath(name).read_text())
    # Every row of the step table but the A320's DEFAULT and ICAO_B departures.
    kept = [
        line
        for line in src.joinpath("Default_departure_procedural_steps.csv")
        .read_text()
        .splitlines()
        if not line.startswith("A320-211;") or line.startswith("A320-211;ICAO_A;")
    ]
    (root / "Default_departure_procedural_steps.csv").write_text("\n".join(kept) + "\n")
    db = load_anp_database(root)
    aerodrome = Aerodrome(elevation_ft=0.0)
    flown = db.flight_profile("A320-211", "departure", aerodrome=aerodrome)
    assert flown.procedure_id == "ICAO_A"
    synthesised = db.procedural_profile("A320-211", "departure", aerodrome=aerodrome)
    assert synthesised.profile_id == "ICAO_A"


def test_an_export_that_spells_the_operation_in_lower_case_flies_the_same(
    tmp_path: object,
) -> None:
    """``Op Type`` is normalised on read, so its spelling cannot pick a column.

    The take-off speed coefficient sits in column C and the landing one in
    column D, chosen by an exact match on the operation, while
    ``PerformanceAircraft.flap`` folds case when it looks the row up again. An
    export spelling the operation ``"d"`` therefore stored the landing
    coefficient under a key a departure still finds.

    What that costs depends on the export. No row of the bundled table fills
    both columns, all 1218 of them carrying only the one their operation flies,
    so there the wrong column is empty and the Take-off step refuses outright:
    an aeroplane that should fly does not. It is a table filling both that
    would take a rotation speed from the landing coefficient and say nothing,
    and the ANP schema does not produce one. Loud on real data, then, and the
    fixed-point table fails a third way, reporting no profile at all.

    All of it is unreachable on the bundled v2.3 fleet, which spells every
    operation ``"A"`` or ``"D"``, and reachable on any user-supplied export.
    """
    import pathlib

    from phonometry.aircraft.flight_performance import Aerodrome

    def lower_operation(text: str, column: int) -> str:
        head, *rows = text.splitlines()
        out = [head]
        for line in rows:
            cells = line.split(";")
            if len(cells) > column:
                cells[column] = cells[column].lower()
            out.append(";".join(cells))
        return "\n".join(out) + "\n"

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in (
        "Aircraft.csv",
        "NPD_data.csv",
        "Jet_engine_coefficients.csv",
        "Default_weights.csv",
        "Default_departure_procedural_steps.csv",
    ):
        (root / name).write_text(src.joinpath(name).read_text())
    # "Op Type" is the second column of both tables that carry it.
    for name in ("Aerodynamic_coefficients.csv", "Default_fixed_point_profiles.csv"):
        (root / name).write_text(
            lower_operation(src.joinpath(name).read_text(), column=1)
        )

    db = load_anp_database(root)
    aerodrome = Aerodrome(elevation_ft=0.0)
    shouted = _DB.flight_profile("A320-211", "departure", aerodrome=aerodrome)
    whispered = db.flight_profile("A320-211", "departure", aerodrome=aerodrome)
    assert whispered.distance_ft == pytest.approx(shouted.distance_ft)
    assert whispered.altitude_ft == pytest.approx(shouted.altitude_ft)
    # And the fixed-point table is still reachable, which is the other failure.
    assert db.profile("747100", "departure", 1).path.shape == (
        _DB.profile("747100", "departure", 1).path.shape
    )


def test_maximum_weight_stage_length_survives_the_lookup() -> None:
    """The stage-length column is a label, not a number: 'M' is one of its values."""
    from phonometry.aircraft.flight_performance import Aerodrome

    flown = _DB.flight_profile(
        "7378MAX", "departure", aerodrome=Aerodrome(elevation_ft=0.0), stage_length="M"
    )
    assert flown.points[-1].altitude_ft > 0.0
    # And it reaches the whole Doc 29 chain, not only the profile: the label has
    # to survive every hop, and event_level is the last one.
    level = _DB.event_level(
        "7378MAX",
        [3000.0, 500.0, 0.0],
        "departure",
        aerodrome=Aerodrome(elevation_ft=0.0),
        stage_length="M",
    )
    assert np.isfinite(level.level)


def test_the_fixed_point_table_says_why_it_has_no_maximum_weight_bin() -> None:
    """'M' is a procedural label, and the fixed-point table is keyed by numbers.

    Left to ``int()`` this surfaced as ``invalid literal for int() with base 10:
    'M'``, which names neither the argument nor the way in.
    """
    with pytest.raises(ValueError, match=r"'stage_length' 'M' names no fixed-point"):
        _DB.profile("747100", "departure", "M")


def test_a_stage_length_between_two_bins_is_refused_not_truncated() -> None:
    """The bins are whole, so 1.5 is not bin 1 with a rounding error."""
    with pytest.raises(ValueError, match=r"'stage_length' must name a whole ANP bin"):
        _DB.profile("747100", "departure", "1.5")


def test_flight_profile_names_the_stage_length_it_has_no_weight_for(
    tmp_path: object,
) -> None:
    """A weight the export does not carry is refused, not guessed at."""
    import pathlib

    from phonometry.aircraft.flight_performance import Aerodrome

    root = pathlib.Path(str(tmp_path))
    src = files("phonometry.aircraft.data.anp")
    for name in (
        "Aircraft.csv",
        "NPD_data.csv",
        "Default_fixed_point_profiles.csv",
        "Jet_engine_coefficients.csv",
        "Aerodynamic_coefficients.csv",
        "Default_departure_procedural_steps.csv",
    ):
        (root / name).write_text(src.joinpath(name).read_text())
    # Every row but the one the A320's stage length 1 would have used.
    kept = [
        line
        for line in src.joinpath("Default_weights.csv").read_text().splitlines()
        if not line.startswith("A320-211;1;")
    ]
    (root / "Default_weights.csv").write_text("\n".join(kept) + "\n")
    db = load_anp_database(root)
    aerodrome = Aerodrome(elevation_ft=0.0)
    with pytest.raises(
        KeyError, match=r"no default departure weight for aircraft 'A320-211'"
    ):
        db.flight_profile("A320-211", "departure", aerodrome=aerodrome)
    # The same profile flies once the caller says what weight to use.
    flown = db.flight_profile(
        "A320-211", "departure", aerodrome=aerodrome, weight_lb=150000.0
    )
    assert flown.points[-1].altitude_ft > 0.0


def test_unknown_stage_length_is_reported_against_the_step_table() -> None:
    from phonometry.aircraft.flight_performance import Aerodrome

    aerodrome = Aerodrome(elevation_ft=0.0)
    with pytest.raises(
        KeyError,
        match=r"no procedural-step profile for aircraft 'A320-211'.*stage length 99",
    ):
        _DB.flight_profile(
            "A320-211", "departure", aerodrome=aerodrome, stage_length=99
        )


def test_an_npd_only_export_says_what_it_is_missing(tmp_path: object) -> None:
    """The performance tables are optional, and their absence is reported late."""
    db = _synthetic_db(tmp_path, ["747100;D;DEFAULT;1;1;0.0;0.0;30.0;40000.0"])
    with pytest.raises(ValueError, match=r"no performance tables"):
        db.performance_aircraft("747100")


def test_a_database_built_by_hand_keeps_arrays_of_its_own() -> None:
    """The constructor kept the caller's distances, powers, levels and paths,
    so the curves and profiles it handed out moved with every later edit.
    """
    distances = np.array([60.0, 120.0, 240.0])
    powers = np.array([8000.0, 12000.0])
    levels = np.array([[95.0, 90.0, 85.0], [99.0, 94.0, 89.0]])
    path = np.array([[0.0, 0.0, 0.0, 8000.0, 20.0], [1000.0, 0.0, 300.0, 8000.0, 80.0]])
    db = ANPDatabase(
        aircraft={"X": {"ACFT_ID": "X", "NPD_ID": "NX", "Power Parameter": "CNT"}},
        npd={("NX", "SEL", "D"): (powers, levels)},
        distances_m=distances,
        profiles={("X", "D", "DEFAULT", 1): path},
    )
    curves = db.npd_curves("X", "departure", "SEL")
    profile = db.profile("X", "departure")
    distances[0] = 1.0
    powers[0] = 1.0
    levels[0, 0] = 0.0
    path[1, 2] = 0.0
    np.testing.assert_array_equal(curves.distances_m, [60.0, 120.0, 240.0])
    np.testing.assert_array_equal(curves.powers, [8000.0, 12000.0])
    assert curves.levels[0, 0] == 95.0
    assert profile.path[1, 2] == 300.0
    for kept in (curves.distances_m, curves.powers, curves.levels, profile.path):
        assert not kept.flags.writeable


def _hand_built_database() -> ANPDatabase:
    path = np.array([[0.0, 0.0, 0.0, 8000.0, 20.0], [1000.0, 0.0, 300.0, 8000.0, 80.0]])
    return ANPDatabase(
        aircraft={"X": {"ACFT_ID": "X", "NPD_ID": "NX", "Power Parameter": "CNT"}},
        npd={
            ("NX", "SEL", "D"): (
                np.array([8000.0, 12000.0]),
                np.array([[95.0, 90.0, 85.0], [99.0, 94.0, 89.0]]),
            )
        },
        distances_m=np.array([60.0, 120.0, 240.0]),
        profiles={("X", "D", "DEFAULT", 1): path},
    )


def test_an_aircraft_names_the_database_it_was_read_from() -> None:
    """``database`` is a public field, out of the repr and out of comparisons."""
    aircraft = _DB.aircraft("747100")
    assert aircraft.database is _DB
    assert "database" not in repr(aircraft)
    other = dataclasses.replace(aircraft, database=_hand_built_database())
    assert other == aircraft
    assert other.database is not aircraft.database


def test_a_database_built_by_hand_takes_no_performance_tables() -> None:
    """The tables are the parser's record; only an export carries them."""
    parameters = inspect.signature(ANPDatabase).parameters
    assert list(parameters) == [
        "aircraft",
        "npd",
        "distances_m",
        "profiles",
        "spectral_classes",
    ]


def test_a_database_built_by_hand_flies_fixed_point_profiles_only() -> None:
    db = _hand_built_database()
    assert db.profile("X", "departure").path.shape == (2, 5)
    with pytest.raises(ValueError, match=r"no performance tables"):
        db.performance_aircraft("X")


def test_flown_power_is_in_the_unit_of_the_npd_tables(tmp_path: object) -> None:
    """A percent-of-thrust type is read at a percentage, not at pounds.

    ANP gives the thrust of a rollout step as ``Start_Thrust``, a percentage of
    the maximum static thrust, which Appendix B turns into pounds (Eq. B-79).
    The path of a type indexed on that percentage has to read the tabulated
    numbers back. Departures are held near the powers of their NPD table, which
    a number of pounds overshoots by more than an order of magnitude.
    """
    db = load_anp_database()
    aerodrome = Aerodrome(elevation_ft=0.0)
    percent = [
        a
        for a in db.aircraft_ids
        if db.aircraft(a).power_parameter == "CNT (% of Max Static Thrust)"
    ]
    assert percent
    for aircraft_id in percent:
        steps = db.procedural_steps(aircraft_id, "A")
        rollout = [step for step in steps if step.kind == "decelerate"]
        tabulated = [rollout[0].start_thrust_percent] + [
            following.start_thrust_percent
            for step, following in zip(rollout, rollout[1:], strict=False)
            if step.distance_ft
        ]
        arrival = db.procedural_profile(aircraft_id, "A", aerodrome=aerodrome).path
        np.testing.assert_allclose(arrival[-len(tabulated) :, 3], tabulated)
        departure = db.procedural_profile(aircraft_id, "D", aerodrome=aerodrome).path
        npd = db.npd_curves(aircraft_id, "D", "SEL")
        assert departure[:, 3].max() < 2.0 * npd.powers.max()


@pytest.mark.parametrize(
    "parameter",
    ["Other (RPM)", "", "CNT (N)", "CNT (% of Max Takeoff Thrust)"],
)
def test_an_unsupported_power_parameter_is_refused(
    tmp_path: object, parameter: str
) -> None:
    """A user's export may publish steps for a type indexed on something else.

    No bundled type with procedural steps is one, so the export is the bundled
    one with the power parameter of one type that has them changed.
    """
    import pathlib

    root = pathlib.Path(str(tmp_path))
    for entry in files("phonometry.aircraft.data.anp").iterdir():
        if entry.name.endswith(".csv"):
            text = entry.read_text(encoding="utf-8-sig")
            if entry.name.endswith("Aircraft.csv"):
                lines = text.split("\n")
                for i, line in enumerate(lines):
                    if line.startswith(("DHC8;", "DHC8,")):
                        lines[i] = line.replace(
                            "CNT (% of Max Static Thrust)", parameter
                        )
                text = "\n".join(lines)
            (root / f"ANP2.3_{entry.name}").write_text(text, encoding="utf-8")
    db = load_anp_database(root)
    assert db.aircraft("DHC8").power_parameter == parameter
    aerodrome = Aerodrome(elevation_ft=0.0)
    refusal = re.escape(f"'DHC8': its NPD tables are indexed on {parameter!r}")
    with pytest.raises(ValueError, match=refusal):
        db.procedural_profile("DHC8", "D", aerodrome=aerodrome)


def test_the_sf340_carries_the_rows_doc29_prints() -> None:
    """ECAC Doc 29 Vol. 2 Tables G-1 (folio G-11) and G-3 (folio G-12)."""
    aircraft = _DB.aircraft("SF340")
    assert aircraft.power_parameter == SF340_POWER_PARAMETER
    engine = _DB.performance_aircraft("SF340")
    assert engine.max_static_thrust_lb == SF340_MAX_STATIC_THRUST_LB
    assert {
        rating: (row.efficiency, row.power_hp)
        for rating, row in engine.propeller_coefficients.items()
    } == SF340_PROPELLER


@pytest.mark.parametrize("elevation_ft", [0.0, 5000.0])
def test_the_sf340_flies_at_the_percentage_its_printed_rows_give(
    elevation_ft: float,
) -> None:
    """The power of every departure point, from the printed coefficients.

    The expected percentage is Eq. B-12 (folio B-12) with the efficiency and
    the power of Table G-3, over the 4067 lb of Table G-1, evaluated in
    ``doc29_appendix_g_data`` at the airspeed and the altitude of the point.
    """
    aerodrome = Aerodrome(elevation_ft=elevation_ft)
    points = _DB.flight_profile("SF340", "D", aerodrome=aerodrome).points
    path = _DB.procedural_profile("SF340", "D", aerodrome=aerodrome).path
    expected = sf340_departure_percent(
        [point.true_airspeed_kt for point in points],
        [elevation_ft + point.altitude_ft for point in points],
    )
    np.testing.assert_allclose(path[:, 3], expected, rtol=1e-12)


def test_seventeen_types_are_indexed_on_a_percentage_of_thrust() -> None:
    assert len(_PERCENT_THRUST_LB) == 17


@pytest.mark.parametrize("operation", ["D", "A"])
@pytest.mark.parametrize("aircraft_id", list(_PERCENT_THRUST_LB))
def test_a_level_flown_in_percent_reads_the_table_at_the_percentage(
    aircraft_id: str, operation: str
) -> None:
    """The level and the contour are the bare chain at 100 Fn / Fn,max.

    The path tests above stop at ``procedural_profile``; a unit lost between it
    and the lookup would leave them green and the levels wrong. The power
    column here is the thrust ``flight_profile`` gives in pounds over the static
    thrust of the CSV (ECAC Doc 29 Vol. 2 Eq. B-79, folio B-47, solved for the
    percentage), and the chain is driven without the database.
    """
    aerodrome = Aerodrome(elevation_ft=0.0)
    flown = _DB.procedural_profile(aircraft_id, operation, aerodrome=aerodrome)
    thrust_lb = _DB.flight_profile(
        aircraft_id, operation, aerodrome=aerodrome
    ).corrected_net_thrust_lb
    path = flown.path.copy()
    path[:, 3] = 100.0 * thrust_lb / _PERCENT_THRUST_LB[aircraft_id]
    sel = _DB.npd_curves(aircraft_id, operation, "SEL")
    lmax = _DB.npd_curves(aircraft_id, operation, "LAmax")
    table = (sel.powers, sel.distances_m, sel.levels, lmax.levels)
    segments = FlightSegmentState(
        ground_roll=flown.ground_roll, landing_roll=flown.landing_roll
    )
    x = 3000.0 if operation == "D" else -3000.0

    # Their approach tables begin at 35 %, and they descend at 8 % to 21 %.
    far = operation == "A" and aircraft_id in {"DHC7", "DHC8", "DHC830"}
    with _told_of_far_powers(when=far):
        level = _DB.event_level(
            aircraft_id, (x, 300.0, 4.0), operation, aerodrome=aerodrome
        ).level
    with _told_of_far_powers(when=far):
        by_hand = event_level(
            path, (x, 300.0, 4.0), *table, mounting="propeller", segments=segments
        ).level
    assert level == pytest.approx(by_hand, abs=1e-9)

    grid = {"x": [x, 1.5 * x], "y": [0.0, 300.0]}
    with _told_of_far_powers(when=far):
        contour = _DB.noise_contour(aircraft_id, operation, **grid, aerodrome=aerodrome)
    with _told_of_far_powers(when=far):
        swept = noise_contour(
            path, *table, **grid, mounting="propeller", segments=segments
        ).levels
    np.testing.assert_allclose(contour.levels, swept, rtol=0.0, atol=1e-9)


def test_the_arrivals_with_a_negative_thrust_are_the_fourteen_of_the_table() -> None:
    """Over the default arrival of every type, at sea level in the standard air.

    The A350-941 publishes two arrivals and neither is the default one; both
    idle at a negative thrust too, and have to be asked for by name.
    """
    aerodrome = Aerodrome(elevation_ft=0.0)
    published = rows("Default_approach_procedural_steps.csv")
    default = {
        row["ACFT_ID"] for row in published if row["Profile_ID"].strip() == "DEFAULT"
    }
    negative = {
        aircraft_id
        for aircraft_id in default
        if _DB.flight_profile(
            aircraft_id, "A", aerodrome=aerodrome, profile_id="DEFAULT"
        ).corrected_net_thrust_lb.min()
        < 0.0
    }
    assert negative == set(NEGATIVE_ARRIVALS)
    for profile_id in ("DEFAULT1", "DEFAULT2"):
        flown = _DB.flight_profile(
            "A350-941", "A", aerodrome=aerodrome, profile_id=profile_id
        )
        assert flown.corrected_net_thrust_lb.min() < 0.0


@pytest.mark.parametrize("aircraft_id", list(NEGATIVE_ARRIVALS))
def test_a_negative_thrust_reads_the_table_at_one_pound(aircraft_id: str) -> None:
    """The level right below the point at 3000 ft where each of the 14 has one.

    The thrust of the point and the level below it are worked by hand in
    ``doc29_negative_thrust_data``, from the printed equations and the cells of
    the ANP tables: ECAC Doc 29 Vol. 2 5th ed. section 4.2 (folio 28) resets
    the power to one pound before Eq. 4-3. All 14 were refused in 4.1.0.
    """
    aerodrome = Aerodrome(elevation_ft=0.0)
    thrust_lb = node_thrust_lb(aircraft_id)
    assert thrust_lb < 0.0
    point = _DB.flight_profile(aircraft_id, "A", aerodrome=aerodrome).points[
        NEGATIVE_ARRIVALS[aircraft_id].point
    ]
    # The performance model still says what the engine gives.
    assert point.altitude_ft == NODE_HEIGHT_FT
    assert point.corrected_net_thrust_lb == pytest.approx(thrust_lb, abs=1e-9)

    x = point.distance_ft * _FT_M
    expected = level_below_node_db(aircraft_id)
    level = _DB.event_level(
        aircraft_id, (x, 0.0, 0.0), "A", aerodrome=aerodrome, metric="maximum"
    ).level
    assert level == pytest.approx(expected, abs=1e-9)
    contour = _DB.noise_contour(
        aircraft_id,
        "A",
        x=[x, x + 100.0],
        y=[0.0, 100.0],
        aerodrome=aerodrome,
        metric="maximum",
    )
    assert contour.levels[0, 0] == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("aircraft_id", list(NEGATIVE_ARRIVALS))
def test_the_other_reset_the_text_prints_gives_the_same_exposure(
    aircraft_id: str,
) -> None:
    """Footnote 13 of folio 20 resets the ends of the segments and calls it equivalent.

    With no negative end left the chain needs no pound, and the SEL along and
    beside the approach is the same to 0.04 dB: the two differ only inside a
    segment that crosses zero.
    """
    aerodrome = Aerodrome(elevation_ft=0.0)
    flown = _DB.procedural_profile(aircraft_id, "A", aerodrome=aerodrome)
    path = flown.path.copy()
    path[:, 3] = np.maximum(path[:, 3], 1.0)
    sel = _DB.npd_curves(aircraft_id, "A", "SEL")
    lmax = _DB.npd_curves(aircraft_id, "A", "LAmax")
    grid = {"x": np.linspace(-45000.0, 2000.0, 48), "y": [-2000.0, 0.0, 500.0]}
    ends_reset = noise_contour(
        path,
        sel.powers,
        sel.distances_m,
        sel.levels,
        lmax.levels,
        **grid,
        mounting=_DB.aircraft(aircraft_id).mounting,
        segments=FlightSegmentState(landing_roll=flown.landing_roll),
    ).levels
    contour = _DB.noise_contour(aircraft_id, "A", **grid, aerodrome=aerodrome).levels
    np.testing.assert_allclose(contour, ends_reset, rtol=0.0, atol=0.04)


def _bundled_rows(table: str) -> list[dict[str, str]]:
    """One bundled table, parsed apart from the library."""
    text = files("phonometry.aircraft.data.anp").joinpath(table)
    lines = text.read_text(encoding="utf-8-sig").splitlines()
    return list(csv.DictReader(lines, delimiter=";"))


def _published_weights_lb() -> tuple[
    dict[str, list[tuple[str, float]]], dict[str, float]
]:
    """The default take-off weights by stage length, and the landing weights."""
    takeoff: dict[str, list[tuple[str, float]]] = {}
    for row in _bundled_rows("Default_weights.csv"):
        takeoff.setdefault(row["ACFT_ID"], []).append(
            (row["Stage Length"], float(row["Weight (lb)"]))
        )
    landing = {
        row["ACFT_ID"]: float(row["Max Gross Landing Weight (lb)"])
        for row in _bundled_rows("Aircraft.csv")
    }
    return takeoff, landing


def _flown_procedures(operation: str) -> list[tuple[str, str, str]]:
    """One published procedure of each aircraft and stage length: id, stage, profile."""
    table = (
        "Default_departure_procedural_steps.csv"
        if operation == "D"
        else "Default_approach_procedural_steps.csv"
    )
    profiles: dict[tuple[str, str], str] = {}
    for row in _bundled_rows(table):
        key = (row["ACFT_ID"], row.get("Stage Length", "1"))
        name = row["Profile_ID"].strip()
        if profiles.setdefault(key, name) != "DEFAULT" and name == "DEFAULT":
            profiles[key] = name
    return [(acft, stage, name) for (acft, stage), name in profiles.items()]


def _advised(aircraft_id: str, operation: str, **kwargs: Any) -> list[str]:
    """The advisories of one flown procedure at a standard sea-level field."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _DB.flight_profile(
            aircraft_id, operation, aerodrome=Aerodrome(elevation_ft=0.0), **kwargs
        )
    assert all(w.category is FlightProfileWarning for w in caught)
    return [str(w.message) for w in caught]


def test_no_published_weight_is_advised_on() -> None:
    """Every default departure, and every arrival at its two landing weights.

    The database "specifies" these weights (ECAC Doc 29 Vol. 2 B1, folio B-4),
    the only take-off weight 41 of the aircraft have among them.
    """
    takeoff, landing = _published_weights_lb()
    assert sum(len(weights) == 1 for weights in takeoff.values()) == 41
    departures = _flown_procedures("D")
    arrivals = _flown_procedures("A")
    assert len(departures) == 577
    assert len(arrivals) == 135
    for aircraft_id, stage, name in departures:
        weight = dict(takeoff[aircraft_id])[stage]
        assert not _advised(
            aircraft_id, "D", stage_length=stage, profile_id=name, weight_lb=weight
        )
    for aircraft_id, _stage, name in arrivals:
        for weight in (0.9 * landing[aircraft_id], landing[aircraft_id]):
            assert not _advised(aircraft_id, "A", profile_id=name, weight_lb=weight)


def test_the_takeoff_weights_are_the_default_ones_and_the_maximum() -> None:
    """The maximum gross take-off weight is one the database specifies (G2, G-3).

    The 720B has no default weight over 210 000 lb, and its maximum is
    234 000 lb, 11 % above that.
    """
    takeoff, _landing = _published_weights_lb()
    for row in _bundled_rows("Aircraft.csv"):
        aircraft_id = row["ACFT_ID"]
        weights = {weight for _stage, weight in takeoff.get(aircraft_id, [])}
        weights.add(float(row["Max Gross Takeoff Weight (lb)"]))
        given = _DB.performance_aircraft(aircraft_id).takeoff_weights_lb
        assert given == tuple(sorted(weights))
    assert not _advised("720B", "D", weight_lb=234000.0)
    (heavier,) = _advised("720B", "D", weight_lb=236000.0)
    assert "to 234000 lb" in heavier


def test_a_weight_in_kilograms_never_flies_in_silence() -> None:
    """The published weights in kilograms, passed as pounds, all over the fleet.

    Three turboprops are refused instead at stage length 1: the thrust of a
    Climb step exceeds the drag by the whole of that weight, so that no angle of
    climb balances it (Eq. B-21).
    """
    kg_per_lb = 0.45359237
    takeoff, landing = _published_weights_lb()
    refused = {("CVR580", "1"), ("L188", "1"), ("SF340", "1")}
    for aircraft_id, stage, name in _flown_procedures("D"):
        pounds = dict(takeoff[aircraft_id])[stage]
        flight = {
            "stage_length": stage,
            "profile_id": name,
            "weight_lb": pounds * kg_per_lb,
        }
        if (aircraft_id, stage) in refused:
            with pytest.raises(ValueError, match="too light to fly"):
                _advised(aircraft_id, "D", **flight)
            continue
        (message,) = _advised(aircraft_id, "D", **flight)
        assert f"If it is a weight in kilograms, it is {pounds:.0f} lb" in message
    for aircraft_id, _stage, name in _flown_procedures("A"):
        weight = landing[aircraft_id] * kg_per_lb
        (message,) = _advised(aircraft_id, "A", profile_id=name, weight_lb=weight)
        assert "If it is a weight in kilograms" in message


def test_the_advisory_names_the_range_the_tables_print() -> None:
    """The A320-232: 0.9 of 145 505 lb is under its lightest take-off, 132 900 lb.

    Its heaviest default take-off weight, 172 000 lb, is over the maximum of the
    aircraft table, 169 756 lb, and the arrival stops at the landing weight.
    """
    (departure,) = _advised("A320-232", "D", weight_lb=60282.0)
    assert "'weight_lb' 60282 lb" in departure
    assert "for a departure, 130954 lb to 172000 lb" in departure
    assert "it is 132899 lb" in departure
    (arrival,) = _advised("A320-232", "A", weight_lb=150000.0)
    assert "for an arrival, 130954 lb to 145505 lb" in arrival


def test_the_noise_chain_advises_once_of_the_field_it_flies_from() -> None:
    high = Aerodrome(elevation_ft=7000.0)
    axis = np.linspace(1000.0, 5000.0, 3)
    for call in (
        lambda: _DB.procedural_profile("A320-211", "D", aerodrome=high),
        lambda: _DB.event_level("A320-211", [3000.0, 500.0, 0.0], "D", aerodrome=high),
        lambda: _DB.noise_contour("A320-211", "D", x=axis, y=axis, aerodrome=high),
    ):
        with pytest.warns(FlightProfileWarning, match="elevation_ft 7000 ft") as given:
            call()
        assert len(given) == 1


def test_a_far_power_flown_from_a_high_field_is_told_of_with_the_field() -> None:
    """The DHC8 descends at 8 % to 17 % of a table that begins at 35 %.

    From 7000 ft each of the two advisories is about a cause of its own, so a
    call gives both, once each.
    """
    high = Aerodrome(elevation_ft=7000.0)
    beside, grid = [300.0, 300.0, 0.0], {"x": [0.0, 300.0], "y": [300.0, 600.0]}
    for call in (
        lambda: _DB.event_level("DHC8", beside, "A", aerodrome=high),
        lambda: _DB.noise_contour("DHC8", "A", **grid, aerodrome=high),
    ):
        with warnings.catch_warnings(record=True) as given:
            warnings.simplefilter("always")
            call()
        assert [w.category for w in given] == [
            FlightProfileWarning,
            AirportNoiseWarning,
        ]
        assert "NPD table of 'DHC8'" in str(given[1].message)


def test_a_refused_level_gives_no_advisory_before_it() -> None:
    """An observer that is no point is refused, with every warning an error."""
    high = Aerodrome(elevation_ft=7000.0)
    with pytest.raises(ValueError, match="observer"):
        _DB.event_level("A320-211", [3000.0, 500.0], "D", aerodrome=high)
