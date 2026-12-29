#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The advisory on NPD levels read at powers far outside their table.

ECAC Doc 29, 5th edition (2026), Volume 2, section 4.2 (folio 28) extrapolates
the noise-power-distance table to any power with Eq. 4-3 and tells users to be
"cautious of excessive power extrapolation leading to more than 5 dB difference
from the NPD envelope". The oracles are tables whose levels rise by a round
number of decibels per unit of power, so that the distance from the envelope is
read off the power by hand, and flights whose powers are held at the table by
rewriting the path, with no help from the comparison under test.
"""

from __future__ import annotations

import csv
import itertools
import re
import warnings
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
import pytest

from phonometry import aircraft

if TYPE_CHECKING:
    from collections.abc import Callable

_ROOT = Path(__file__).resolve().parents[2]
_DB = aircraft.load_anp_database()
_SEA_LEVEL = aircraft.Aerodrome(elevation_ft=0.0)
_VREF = 160.0 * 0.514444

#: Both levels rise by 1 dB per 1000 units of power at every distance, so a
#: power held at an end of the table moves the exposure and the maximum level
#: alike, leaves the scaled distance of the noise fraction as it was, and moves
#: the event by just that.
_POWERS = [8000.0, 12000.0]
_DISTANCES = [60.0, 120.0, 240.0, 480.0, 960.0, 1920.0, 3840.0]
_SEL = [
    [98.0, 92.0, 86.0, 80.0, 74.0, 68.0, 62.0],
    [102.0, 96.0, 90.0, 84.0, 78.0, 72.0, 66.0],
]
_LMAX = [
    [94.0, 88.0, 82.0, 76.0, 70.0, 64.0, 58.0],
    [98.0, 92.0, 86.0, 80.0, 74.0, 68.0, 62.0],
]
_TABLE = (_POWERS, _DISTANCES, _SEL, _LMAX)


def _advisories(call: Callable[[], object]) -> list[str]:
    """The text of every advisory on the NPD table that a call gives."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("error")
        warnings.simplefilter("always", aircraft.AirportNoiseWarning)
        call()
    return [str(warning.message) for warning in caught]


def _flyover(powers: list[float]) -> np.ndarray:
    """A level flight at 300 m with a waypoint every 2 km, one power at each."""
    x = 2000.0 * np.arange(len(powers), dtype=float)
    return np.column_stack(
        (
            x,
            np.zeros_like(x),
            np.full_like(x, 300.0),
            np.array(powers),
            np.full_like(x, _VREF),
        )
    )


def _in_steps(segment_powers: np.ndarray) -> np.ndarray:
    """The same flight with one power along each segment, changed between two.

    A power that changes at a point is a segment of no length, which the chain
    passes over, so holding the powers of the path is holding those of the
    segments and nothing is interpolated between them.
    """
    ends = _flyover([0.0] * (segment_powers.size + 1))
    rows = []
    for index, power in enumerate(segment_powers):
        for point in ends[index : index + 2]:
            row = point.copy()
            row[3] = power
            rows.append(row)
    return np.array(rows)


# --- one reading of the table ----------------------------------------------


@pytest.mark.parametrize(
    ("power", "decibels"),
    [(17010.0, "5.0 dB above"), (2990.0, "5.0 dB below"), (30000.0, "18.0 dB above")],
)
def test_a_reading_past_five_decibels_says_the_power_and_the_table(
    power: float, decibels: str
) -> None:
    """1 dB per 1000: 17 010 is 5.01 dB over the 12 000 at the end of the table."""
    said = _advisories(lambda: aircraft.npd_level(*_TABLE[:3], power, 500.0))
    assert len(said) == 1
    assert f"power of {power:.6g}" in said[0]
    assert "from 8000 to 12000" in said[0]
    assert decibels in said[0]


@pytest.mark.parametrize("power", [3010.0, 8000.0, 10000.0, 12000.0, 16990.0])
def test_a_reading_within_five_decibels_is_silent(power: float) -> None:
    assert not _advisories(lambda: aircraft.npd_level(*_TABLE[:3], power, 500.0))


def test_five_decibels_in_decimal_are_not_more_than_five() -> None:
    """Over 0.1 and 0.2, a rise of 0.1 dB is 5 dB at 5.2, and a hair over in binary."""
    levels = [[60.0, 50.0], [60.1, 50.1]]
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        far = aircraft.npd_level([0.1, 0.2], [100.0, 1000.0], levels, 5.2, 100.0)
    assert far - levels[1][0] > 5.0
    assert far - levels[1][0] == pytest.approx(5.0, abs=1e-9)


def test_the_reading_is_the_one_doc29_extrapolates() -> None:
    """The advisory leaves Eq. 4-3 alone: 102 dB at 12 000 and 1 dB per 1000 on."""
    with pytest.warns(aircraft.AirportNoiseWarning, match=r"at 60 m is read"):
        level = aircraft.npd_level(*_TABLE[:3], 20000.0, 60.0)
    assert level == pytest.approx(110.0)


def test_the_advisory_names_the_distance_that_is_furthest() -> None:
    """The rows part by 1 dB at 100 m and by 4 dB at 1 km, so 1 km is told of."""
    levels = [[90.0, 60.0], [91.0, 64.0]]
    said = _advisories(
        lambda: aircraft.npd_level(
            [1.0, 2.0], [100.0, 1000.0], levels, 4.0, [100.0, 1000.0]
        )
    )
    assert len(said) == 1
    assert "at 1000 m" in said[0]
    assert "8.0 dB above" in said[0]


def test_a_curve_gives_one_advisory_for_its_two_sweeps() -> None:
    said = _advisories(lambda: aircraft.npd_curve(*_TABLE[:3], 20000.0))
    assert len(said) == 1
    assert "8.0 dB above" in said[0]


# --- an event ---------------------------------------------------------------


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
@pytest.mark.parametrize(
    ("power", "decibels"), [(17010.0, "5.0 dB above"), (1000.0, "7.0 dB below")]
)
def test_an_event_flown_outside_the_table_moves_with_it(
    metric: str, power: float, decibels: str
) -> None:
    path = _flyover([power] * 6)
    said = _advisories(
        lambda: aircraft.event_level(path, [5000.0, 400.0, 0.0], *_TABLE, metric=metric)
    )
    assert len(said) == 1
    assert decibels in said[0]
    assert f"power of {power:.6g}" in said[0]


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
@pytest.mark.parametrize("power", [3010.0, 16990.0])
def test_an_event_within_five_decibels_is_silent(metric: str, power: float) -> None:
    path = _flyover([power] * 6)
    assert not _advisories(
        lambda: aircraft.event_level(path, [5000.0, 400.0, 0.0], *_TABLE, metric=metric)
    )


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
@pytest.mark.parametrize(
    ("least", "told"), [(3010.0, []), (2990.0, ["power of 2990", "5.0 dB below"])]
)
def test_a_negative_power_is_judged_at_the_least_power_it_is_read_at(
    metric: str, least: float, told: list[str]
) -> None:
    """At -20 000 the table is left by 28 dB, and it is never read there.

    Section 4.2 resets the power before Eq. 4-3 is used, so what is told of is
    the distance from the envelope at the reset power: 4.99 dB under the lower
    row at 3010 and 5.01 dB at 2990, for the event and for the contour.
    """
    path = _flyover([-20000.0] * 6)
    for call in (
        lambda: aircraft.event_level(
            path, [5000.0, 400.0, 0.0], *_TABLE, metric=metric, min_power=least
        ),
        lambda: aircraft.noise_contour(
            path,
            *_TABLE,
            x=[1000.0, 5000.0],
            y=[0.0, 400.0],
            metric=metric,
            min_power=least,
        ),
    ):
        said = _advisories(call)
        assert len(said) == int(bool(told))
        assert [words for words in told if words not in said[0]] == []


def test_a_segment_the_receiver_does_not_hear_is_not_told_of() -> None:
    """At the start the table is read at 10 000, and 16 km on at 1 (8 dB off).

    The receiver beside the first segment hears that one alone. The one beside
    the last hears the idle, and is told the power it was read at.
    """
    path = _in_steps(np.array([10000.0, 10000.0, 10000.0, 10000.0, 1.0, 1.0, 1.0, 1.0]))
    table = (_POWERS, _DISTANCES, _SEL, _LMAX)
    assert not _advisories(
        lambda: aircraft.event_level(path, [1000.0, 200.0, 0.0], *table)
    )
    said = _advisories(
        lambda: aircraft.event_level(path, [15000.0, 200.0, 0.0], *table)
    )
    assert len(said) == 1
    assert "power of 1," in said[0]
    assert "8.0 dB below" in said[0]


def test_an_event_can_move_by_more_than_its_readings() -> None:
    """Ahead of a short flight, 3 dB of SEL and 1 dB of LAmax make 9 dB.

    Eq. 4-20 is the integral of 2 / (1 + a^2)^2 between the ends of the segment
    over its scaled distance, which far ahead of them goes as the cube of that
    distance. The scaled distance follows SEL less LAmax, 2 dB more here, so the
    noise fraction adds 6 dB to the 3 dB of the reading: past the 5 dB, with
    neither reading near it.
    """
    lmax = [_LMAX[0], [level + 1.0 for level in _LMAX[0]]]
    sel = [_SEL[0], [level + 3.0 for level in _SEL[0]]]
    path = _flyover([16000.0] * 2)
    said = _advisories(
        lambda: aircraft.event_level(
            path, [12000.0, 0.0, 0.0], _POWERS, _DISTANCES, sel, lmax
        )
    )
    assert len(said) == 1
    assert "9.0 dB above" in said[0]


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
def test_an_event_beyond_the_last_distance_is_judged_where_it_is(metric: str) -> None:
    """The two rows are one as far as 1920 m and part by 1.5 dB at 3840 m.

    In the logarithm of the distance they go on parting by 1.5 dB a doubling, so
    by 3.35 dB at the 9005 m of the receiver beside the middle of the flight. At
    20 000 the table is left by two of its intervals: 6.7 dB there, and 3 dB at
    most at any tabulated distance.
    """
    apart = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.5])
    sel = [_SEL[0], _SEL[0] + apart]
    lmax = [_LMAX[0], _LMAX[0] + apart]
    path = _flyover([20000.0] * 6)
    table = (_POWERS, _DISTANCES, sel, lmax)
    beside = 2.0 * 1.5 * (1.0 + np.log2(np.hypot(9000.0, 300.0) / 3840.0))
    assert beside == pytest.approx(6.7, abs=0.02)
    for across, decibels in ((9000.0, [beside]), (3000.0, [])):
        said = _advisories(
            lambda across=across: aircraft.event_level(
                path, [5000.0, across, 0.0], *table, metric=metric
            )
        )
        assert len(said) == len(decibels)
        for moved, text in zip(decibels, said, strict=True):
            assert f"{moved:.1f} dB above" in text


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
def test_the_power_named_is_that_of_the_segment_that_moves_the_event(
    metric: str,
) -> None:
    """The segment heard is read inside the table, and the other one moves it.

    The receiver is beside the second segment and 1.2 km past the first. With
    16 dB between the rows the second is 32 dB lower at a power of 1 than at the
    8000 of the lower row, so the first is the louder as flown, and it is the
    second that would have been heard with its power held.
    """
    sel = [[level - 8.0 for level in _SEL[0]], [level + 8.0 for level in _SEL[0]]]
    lmax = [[level - 8.0 for level in _LMAX[0]], [level + 8.0 for level in _LMAX[0]]]
    path = _in_steps(np.array([10000.0, 1.0]))
    flown = []
    said = _advisories(
        lambda: flown.append(
            aircraft.event_level(
                path,
                [3200.0, 200.0, 0.0],
                _POWERS,
                _DISTANCES,
                sel,
                lmax,
                metric=metric,
            )
        )
    )
    assert int(np.argmax(flown[0].segment_levels)) == 0
    assert len(said) == 1
    assert "read at a power of 1," in said[0]
    assert "dB below" in said[0]


def test_a_refusal_comes_before_the_advisory() -> None:
    """The suite turns warnings into errors, so an early one would be met here."""
    path = _flyover([30000.0] * 4)
    path[:, 4] = 0.0
    with pytest.raises(ValueError, match="zero mean speed"):
        aircraft.event_level(path, [3000.0, 200.0, 0.0], *_TABLE)
    with pytest.raises(ValueError, match="zero mean speed"):
        aircraft.noise_contour(path, *_TABLE, x=[0.0, 1000.0], y=[0.0, 100.0])


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
def test_the_advisory_is_given_where_the_powers_held_move_the_event(
    metric: str,
) -> None:
    """Over drawn tables and flights, it is given past 5 dB and only there.

    The tables part by a different amount in SEL and in LAmax, so the noise
    fraction moves too and an event can move by more than its reading does. The
    level with the powers held is that of the path rewritten with each segment
    at the nearest tabulated power.
    """
    rng = np.random.default_rng(29)
    given = 0
    for _ in range(100):
        rise = rng.uniform(0.5, 6.0, (2, 1)) + rng.uniform(-0.3, 0.3, (2, 7))
        lmax = np.array([_LMAX[0], _LMAX[0] + rise[0]])
        sel = np.array([_SEL[0], _SEL[0] + rise[1]])
        table = (_POWERS, _DISTANCES, sel, lmax)
        powers = rng.uniform(1.0, 26000.0, 6)
        roll = aircraft.FlightSegmentState(landing_roll=[False] * 10 + [True])
        observer = [*rng.uniform([-3000.0, 50.0], [15000.0, 2000.0]), 0.0]
        levels = []
        for flown in (powers, np.clip(powers, *_POWERS)):
            path = _in_steps(flown)
            path[-2:, 2] = 0.0
            with warnings.catch_warnings():
                warnings.filterwarnings(
                    "ignore",
                    "the event level at this receiver",
                    aircraft.AirportNoiseWarning,
                )
                levels.append(
                    aircraft.event_level(
                        path, observer, *table, metric=metric, segments=roll
                    ).level
                )
        path = _in_steps(powers)
        path[-2:, 2] = 0.0
        said = _advisories(
            lambda path=path, observer=observer, table=table, roll=roll: (
                aircraft.event_level(
                    path, observer, *table, metric=metric, segments=roll
                )
            )
        )
        moved = levels[0] - levels[1]
        assert len(said) == int(abs(moved) > 5.0), (moved, said)
        given += len(said)
        if said:
            side = "above" if moved > 0.0 else "below"
            assert f"{abs(moved):.1f} dB {side}" in said[0]
    assert 20 < given < 80


# --- a contour --------------------------------------------------------------


@pytest.mark.parametrize("metric", ["exposure", "maximum"])
def test_a_contour_gives_one_advisory_with_the_points_it_moves(metric: str) -> None:
    powers = np.array([10000.0, 10000.0, 10000.0, 10000.0, 1.0, 1.0, 1.0, 1.0])
    x = np.linspace(-1000.0, 17000.0, 19)
    y = np.linspace(-900.0, 900.0, 7)
    path = _in_steps(powers)
    said = _advisories(
        lambda: aircraft.noise_contour(path, *_TABLE, x=x, y=y, metric=metric)
    )
    held = aircraft.noise_contour(
        _in_steps(np.clip(powers, *_POWERS)), *_TABLE, x=x, y=y, metric=metric
    ).levels
    with pytest.warns(aircraft.AirportNoiseWarning, match="grid points"):
        flown = aircraft.noise_contour(path, *_TABLE, x=x, y=y, metric=metric).levels
    moved = np.abs(flown - held)
    assert len(said) == 1
    assert said[0].startswith(f"{np.count_nonzero(moved > 5.0)} of the 133 grid points")
    assert 0 < np.count_nonzero(moved > 5.0) < 133
    row, column = np.unravel_index(np.argmax(moved.round(9)), moved.shape)
    assert f"{moved[row, column]:.1f} dB below" in said[0]
    place = re.search(r"x = (-?\d+) m and y = (-?\d+) m", said[0])
    assert place is not None
    at = moved[list(y).index(float(place[2])), list(x).index(float(place[1]))]
    assert at == pytest.approx(moved.max(), abs=1e-9)
    assert "power of 1," in said[0]


def test_a_contour_within_five_decibels_is_silent() -> None:
    path = _flyover([16990.0] * 6)
    assert not _advisories(
        lambda: aircraft.noise_contour(
            path, *_TABLE, x=[-1000.0, 3000.0, 30000.0], y=[0.0, 500.0]
        )
    )


# --- the ANP database -------------------------------------------------------


def _aircraft_table() -> dict[str, dict[str, str]]:
    """The bundled ``Aircraft.csv``, parsed apart from the library."""
    text = files("phonometry.aircraft.data.anp").joinpath("Aircraft.csv")
    lines = text.read_text(encoding="utf-8-sig").splitlines()
    return {row["ACFT_ID"]: row for row in csv.DictReader(lines, delimiter=";")}


_PERCENT_TYPES = sorted(
    name
    for name, row in _aircraft_table().items()
    if row["Power Parameter"] == "CNT (% of Max Static Thrust)"
)


def _flown_at(
    name: str, operation: str, factor: float
) -> tuple[np.ndarray, tuple[np.ndarray, ...]]:
    """A flown profile with its thrust in pounds times *factor*, and its table.

    An idle thrust under zero is taken as the one pound per engine that section
    4.2 reads it at, before it is changed of unit.
    """
    flown = _DB.flight_profile(name, operation, aerodrome=_SEA_LEVEL)
    path = _DB.procedural_profile(name, operation, aerodrome=_SEA_LEVEL).path.copy()
    path[:, 3] = np.maximum(flown.corrected_net_thrust_lb, 1.0) * factor
    sel = _DB.npd_curves(name, operation, "SEL")
    lmax = _DB.npd_curves(name, operation, "LAmax")
    return path, (sel.powers, sel.distances_m, sel.levels, lmax.levels)


@pytest.mark.parametrize("operation", ["D", "A"])
def test_pounds_read_in_a_table_in_percent_are_told_of(operation: str) -> None:
    """The contour of every type indexed on a percentage, flown in pounds."""
    assert len(_PERCENT_TYPES) == 17
    x = [3000.0, 6000.0] if operation == "D" else [-6000.0, -3000.0]
    silent = []
    for name in _PERCENT_TYPES:
        path, table = _flown_at(name, operation, 1.0)
        said = _advisories(
            lambda path=path, table=table: aircraft.noise_contour(
                path, *table, x=x, y=[0.0, 300.0, 1000.0]
            )
        )
        if not said:
            silent.append(name)
    assert not silent


def test_a_table_whose_curves_cross_is_judged_where_the_receiver_is() -> None:
    """The two approach curves of the SD330 cross at some 600 m.

    In pounds its table is read 15 to 30 times past its end, and yet at the
    distance of the crossing the power moves nothing: 300 m to the side the event
    is within 5 dB of the table and is not told of, and 1 km to the side it is.
    """
    path, table = _flown_at("SD330", "A", 1.0)
    assert not _advisories(
        lambda: aircraft.event_level(path, [-3000.0, 300.0, 4.0], *table)
    )
    assert _advisories(
        lambda: aircraft.event_level(path, [-3000.0, 1000.0, 4.0], *table)
    )


@pytest.mark.parametrize("name", ["A320-211", "747400", "737800", "CRJ9-ER"])
def test_newtons_read_in_a_table_in_pounds_are_told_of(name: str) -> None:
    """One pound-force is 4.4482216 N; read in pounds these departures are silent."""
    for factor, count in ((1.0, 0), (4.4482216, 1)):
        path, table = _flown_at(name, "D", factor)
        said = _advisories(
            lambda path=path, table=table: aircraft.event_level(
                path, [3000.0, 300.0, 4.0], *table
            )
        )
        assert len(said) == count


def test_the_anp_methods_name_the_aircraft_and_the_unit() -> None:
    named = r"NPD table of 'DHC8', in 'CNT \(% of Max Static Thrust\)', runs from 35 to"
    ac = _DB.aircraft("DHC8")
    curves = ac.npd_curves("A")
    with pytest.warns(aircraft.AirportNoiseWarning, match=named):
        curves.level(4750.0, 1000.0)
    with pytest.warns(aircraft.AirportNoiseWarning, match=named):
        ac.event_level([300.0, 300.0, 0.0], "A", aerodrome=_SEA_LEVEL)
    with pytest.warns(aircraft.AirportNoiseWarning, match=named):
        ac.noise_contour("A", x=[-3000.0, 300.0], y=[0.0, 300.0], aerodrome=_SEA_LEVEL)
    # The name is of that call alone: a table given by hand has none.
    with pytest.warns(
        aircraft.AirportNoiseWarning, match="and the NPD table runs from"
    ):
        aircraft.npd_level(*_TABLE[:3], 30000.0, 500.0)


def test_a_table_with_no_power_parameter_is_named_by_its_aircraft() -> None:
    curves = aircraft.ANPNPDCurves(
        aircraft_id="MINE",
        npd_id="MINE",
        metric="SEL",
        operation="D",
        power_parameter=" ",
        powers=_POWERS,
        distances_m=_DISTANCES,
        levels=_SEL,
    )
    with pytest.warns(
        aircraft.AirportNoiseWarning, match="NPD table of 'MINE' runs from"
    ):
        curves.level(30000.0, 500.0)


#: The bundled arrival with no contour of the flown procedure to be told of: it has
#: two procedures and none by default.
_REFUSED = {
    "A350-941": (
        "aircraft 'A350-941', approach has several procedural-step profiles and none "
        "is 'DEFAULT': ['DEFAULT1', 'DEFAULT2']. Pass profile_id= to choose one."
    )
}

#: The points of the contours: every 20 m beside the runway, where the thrust of a
#: take-off or of a landing roll is told of over a few tens of metres, and every
#: kilometre of the 20 km flown. The landing roll of the ATR72 is told of from
#: 1.1 km to 1.6 km to its side alone.
_BESIDE_THE_RUNWAY = np.arange(-60.0, 501.0, 20.0)
_ALONG = {
    "A": np.union1d(_BESIDE_THE_RUNWAY, np.arange(-20000.0, 5001.0, 1000.0)),
    "D": np.union1d(_BESIDE_THE_RUNWAY, np.arange(-5000.0, 20001.0, 1000.0)),
}
_ACROSS = [0.0, 20.0, 200.0, 600.0, 1200.0, 1600.0, 3000.0]


class _Bundled(NamedTuple):
    """The decibels of every bundled flight told of, and the refusals met."""

    told: dict[tuple[str, str, str], float]
    refused: dict[str, str]


#: One worker computes the contours of ``bundled``, for every test that reads them.
_ONE_SWEEP = pytest.mark.xdist_group("npd-bundled-contours")


@pytest.fixture(scope="module")
def bundled() -> _Bundled:
    """The contour of every bundled flight at sea level, by the default arguments.

    Each aircraft and operation, from the tabulated profile and from the flown
    procedure, over the runway and 20 km of the path. A flight told of is keyed by
    its aircraft, its operation and the side of the table.
    """
    told: dict[tuple[str, str, str], float] = {}
    refused = {}
    missing = []
    for name, operation, how in itertools.product(
        _DB.aircraft_ids, "AD", (None, _SEA_LEVEL)
    ):
        try:
            said = _advisories(
                lambda name=name, operation=operation, how=how: _DB.noise_contour(
                    name, operation, x=_ALONG[operation], y=_ACROSS, aerodrome=how
                )
            )
        except KeyError as absent:
            missing.append(str(absent))
            continue
        except ValueError as refusal:
            assert operation == "A"
            refused[name] = str(refusal)
            continue
        assert len(said) <= 1
        for text in said:
            assert f"NPD table of {name!r}" in text
            moved = re.search(r"is (\d+\.\d) dB (above|below)", text)
            assert moved is not None
            key = (name, operation, moved[2])
            told[key] = max(told.get(key, 0.0), float(moved[1]))
    # The database holds most flights in one of the two forms only.
    of_no_profile = re.compile("no (fixed-point|procedural-step) profile")
    assert [text for text in missing if not of_no_profile.search(text)] == []
    return _Bundled(told, refused)


_ENGLISH = {"Arrival": "A", "Departure": "D", "above": "above", "below": "below"}
_SPANISH = {"Llegada": "A", "Salida": "D", "encima": "above", "debajo": "below"}


@_ONE_SWEEP
@pytest.mark.parametrize(
    ("page", "words"),
    [("aircraft/anp-fleet.mdx", _ENGLISH), ("es/aircraft/anp-fleet.mdx", _SPANISH)],
)
def test_the_guide_lists_the_bundled_flights_that_give_the_advisory(
    bundled: _Bundled, page: str, words: dict[str, str]
) -> None:
    """Each page names these flights, no other gives it, and its decibels are theirs."""
    text = (_ROOT / "site/src/content/docs" / page).read_text(encoding="utf-8")
    listed = set()
    for line in text.splitlines():
        cells = line.strip("|").split("|")
        flight = [words[word] for word in re.findall(r"\w+", cells[0]) if word in words]
        if len(cells) != 3 or len(flight) != 2:
            continue
        row = {(name, *flight) for name in re.findall(r"`([^`]+)`", cells[1])}
        assert row <= bundled.told.keys(), line
        printed = re.search(r"(\d+) (?:to|a) (\d+)\sdB", cells[2])
        assert printed is not None, line
        moved = [bundled.told[key] for key in row]
        assert [int(printed[1]), int(printed[2])] == [
            round(min(moved)),
            round(max(moved)),
        ], line
        listed |= row
    assert listed == bundled.told.keys()
    assert len(listed) == 55


@_ONE_SWEEP
def test_the_bundled_arrivals_that_cannot_be_judged_are_these(
    bundled: _Bundled,
) -> None:
    """A refusal that comes or goes changes what the list of the guide covers."""
    assert bundled.refused == _REFUSED
    for page in ("aircraft/anp-fleet.mdx", "es/aircraft/anp-fleet.mdx"):
        text = (_ROOT / "site/src/content/docs" / page).read_text(encoding="utf-8")
        assert [name for name in _REFUSED if f"`{name}`" not in text] == []


@pytest.mark.parametrize(("min_power", "count"), [(1.0, 1), (0.01, 0)])
@pytest.mark.parametrize("metric", ["exposure", "maximum"])
def test_a_power_reset_past_the_table_is_told_of(
    metric: str, min_power: float, count: int
) -> None:
    """The power that is read decides, not the one of the path.

    Both ends of the segment lie inside a table that rises by 10 dB per unit of
    power up to 0.2; the reset to 1 reads it 8 dB past its end.
    """
    table = ([0.1, 0.2], [100.0, 1000.0], [[60.0, 60.0], [61.0, 61.0]])
    path = [[0.0, 0.0, 300.0, 0.15, 80.0], [1000.0, 0.0, 300.0, 0.15, 80.0]]
    event = _advisories(
        lambda: aircraft.event_level(
            path,
            (500.0, 100.0, 0.0),
            *table,
            table[2],
            metric=metric,
            min_power=min_power,
        )
    )
    contour = _advisories(
        lambda: aircraft.noise_contour(
            path,
            *table,
            table[2],
            x=[500.0, 600.0],
            y=[100.0, 200.0],
            metric=metric,
            min_power=min_power,
        )
    )
    assert [len(event), len(contour)] == [count, count]
    assert all("is 8.0 dB above" in text for text in event)
