#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The tables of a caller's ANP export: what is read, how much, and what a cell holds.

``load_anp_database`` read every ``.csv`` of the directory with
``read_text``: a named pipe at a table's name kept it waiting for a writer, a
link to ``/dev/zero`` kept it reading without end, and a cell of ``nan`` or
``inf`` went into the NPD curves and the profiles as it was, to come out of an
event level as NaN with nothing to say where it came from. A table is now read
only from a regular file of at most 32 MiB, only when a keyword names it, and
every number in it is a finite one, refused otherwise with the table, the line
and the column.
"""

from __future__ import annotations

import re
import sys
from importlib.resources import files
from typing import TYPE_CHECKING

import pytest
from special_files import SPECIAL_KINDS, make_special, raised_within

from phonometry.aircraft import Aerodrome, anp_fleet, load_anp_database

if TYPE_CHECKING:
    from pathlib import Path

#: The three tables an export must carry, as the package names them.
_REQUIRED = ("Aircraft.csv", "NPD_data.csv", "Default_fixed_point_profiles.csv")
#: The tables an export may leave out, as the package names them.
_OPTIONAL = (
    "Aerodynamic_coefficients.csv",
    "Default_approach_procedural_steps.csv",
    "Default_departure_procedural_steps.csv",
    "Default_weights.csv",
    "Jet_engine_coefficients.csv",
    "Propeller_engine_coefficients.csv",
    "Spectral_classes.csv",
)
#: The first SEL row of the bundled NPD table, line 14 of the file.
_SEL_ROW = "2CF650;SEL;A;10000.0;99.9;95.0;91.4;87.5;81.3;74.6;69.7;64.2;57.7;50.7"


def _export(root: Path, *extra: str, **replaced: str) -> Path:
    """The three tables of the bundled database in *root*, any of them replaced.

    :param extra: Further tables of the bundled database to copy, by file name.
    :param replaced: Text for a table, keyed by its file name with the dots
        and the dashes turned into underscores (``NPD_data_csv``).
    """
    source = files("phonometry.aircraft.data.anp")
    for name in (*_REQUIRED, *extra):
        key = name.replace(".", "_")
        text = replaced.get(key, source.joinpath(name).read_text(encoding="utf-8"))
        (root / name).write_text(text, encoding="utf-8")
    return root


def _bundled(name: str) -> str:
    """The text of the bundled table *name*."""
    return files("phonometry.aircraft.data.anp").joinpath(name).read_text()


def _first_row_with(name: str, old: str, new: str) -> str:
    """The bundled table *name* with *old* replaced by *new* in its first row."""
    text = _bundled(name)
    first = text.splitlines()[1]
    broken = first.replace(old, new, 1)
    assert broken != first
    return text.replace(first, broken, 1)


def _npd_with(cell: str) -> str:
    """The bundled NPD table with the first level of its first SEL row replaced."""
    text = files("phonometry.aircraft.data.anp").joinpath("NPD_data.csv").read_text()
    assert _SEL_ROW in text
    return text.replace(_SEL_ROW, _SEL_ROW.replace(";99.9;", f";{cell};", 1), 1)


@pytest.mark.parametrize("kind", SPECIAL_KINDS)
def test_a_table_that_is_no_regular_file_is_refused_before_it_is_opened(
    kind: str, tmp_path: Path
) -> None:
    """A pipe kept the read waiting, a device kept it reading without end."""
    root = _export(tmp_path)
    table = root / "NPD_data.csv"
    table.unlink()
    what = make_special(kind, table)
    error = raised_within(
        lambda: load_anp_database(root), pipe=table if kind == "pipe" else None
    )
    assert isinstance(error, ValueError)
    assert str(error) == (
        f"ANP table {table}: is {what}, and an ANP table is read only from a "
        "regular file"
    )


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX pipes")
def test_a_file_no_table_keyword_names_is_never_opened(tmp_path: Path) -> None:
    """Only the table a keyword resolves is read; a pipe beside them waits for no one."""
    root = _export(tmp_path)
    notes = root / "notes.csv"
    make_special("pipe", notes)
    error = raised_within(lambda: load_anp_database(root), pipe=notes)
    assert error is None


def test_a_table_past_32_mib_is_refused_before_it_is_read(tmp_path: Path) -> None:
    root = _export(tmp_path)
    table = root / "NPD_data.csv"
    with table.open("r+b") as handle:
        # A sparse file: the size is refused before a byte of it is read.
        handle.truncate(anp_fleet._MAX_TABLE_BYTES + 1)
    with pytest.raises(
        ValueError, match=r"is 33554433 bytes, and an ANP table is at most"
    ):
        load_anp_database(root)


def test_a_table_that_is_not_utf8_is_refused_naming_it(tmp_path: Path) -> None:
    root = _export(tmp_path)
    (root / "NPD_data.csv").write_bytes(b"NPD_ID;Noise Metric\n\xff\xfe;SEL\n")
    with pytest.raises(
        ValueError, match=r"NPD_data\.csv: is not UTF-8 text \(byte 20\)"
    ):
        load_anp_database(root)


@pytest.mark.parametrize("cell", ["nan", "NaN", "inf", "-Infinity", "1e999"])
def test_a_level_that_is_no_finite_number_is_refused_with_its_place(
    cell: str, tmp_path: Path
) -> None:
    """The level went into the NPD curve as it was, and every event level after it."""
    root = _export(tmp_path, NPD_data_csv=_npd_with(cell))
    refusal = (
        f"ANP table 'NPD_data.csv', line 14, column 'L_200ft': {cell!r} is not a "
        "finite number, and an ANP table holds finite numbers only"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(refusal)}$"):
        load_anp_database(root)


def test_a_level_that_is_no_number_is_refused_with_its_place(tmp_path: Path) -> None:
    """It raised Python's own refusal, which named neither the table nor the line."""
    root = _export(tmp_path, NPD_data_csv=_npd_with("n/a"))
    with pytest.raises(
        ValueError,
        match=r"^ANP table 'NPD_data\.csv', line 14, column 'L_200ft': 'n/a' is not "
        r"a number$",
    ):
        load_anp_database(root)


@pytest.mark.parametrize(
    ("cell", "named"),
    [("1\x1b2", "1\\x1b2"), ("1\u202e2", "1\\u202e2"), ("1\x072", "1\\x072")],
)
def test_a_cell_that_holds_a_control_character_is_named_by_its_escape_once(
    cell: str, named: str, tmp_path: Path
) -> None:
    """The cell's text was escaped and then quoted by repr, which doubled each escape's backslash."""
    root = _export(tmp_path, NPD_data_csv=_npd_with(cell))
    refusal = f"ANP table 'NPD_data.csv', line 14, column 'L_200ft': '{named}' is not a number"
    with pytest.raises(ValueError, match="is not a number") as caught:
        load_anp_database(root)
    assert str(caught.value) == refusal


def test_a_distance_heading_that_is_no_finite_number_is_refused(tmp_path: Path) -> None:
    """An infinite last distance passed the check that the distances increase."""
    npd = files("phonometry.aircraft.data.anp").joinpath("NPD_data.csv").read_text()
    root = _export(tmp_path, NPD_data_csv=npd.replace("L_25000ft", "L_infft", 1))
    with pytest.raises(
        ValueError,
        match=r"ANP table 'NPD_data\.csv', line 1, column 'L_infft': 'inf' is not "
        r"a finite number",
    ):
        load_anp_database(root)


def test_a_profile_point_that_is_no_finite_number_is_refused(tmp_path: Path) -> None:
    profiles = (
        files("phonometry.aircraft.data.anp")
        .joinpath("Default_fixed_point_profiles.csv")
        .read_text()
    )
    first = profiles.splitlines()[1]
    broken = first.replace(";6000.0;", ";nan;", 1)
    assert broken != first
    root = _export(
        tmp_path,
        Default_fixed_point_profiles_csv=profiles.replace(first, broken, 1),
    )
    with pytest.raises(
        ValueError,
        match=r"'Default_fixed_point_profiles\.csv', line 2, column 'Altitude AFE "
        r"\(ft\)': 'nan' is not a finite number",
    ):
        load_anp_database(root)


def test_an_aircraft_number_is_checked_when_the_table_is_read(tmp_path: Path) -> None:
    """It was read only when an aircraft was asked for, and int(nan) raised then."""
    aircraft = (
        files("phonometry.aircraft.data.anp").joinpath("Aircraft.csv").read_text()
    )
    first = aircraft.splitlines()[1]
    broken = first.replace(";Turboprop;2;", ";Turboprop;nan;", 1)
    assert broken != first
    root = _export(tmp_path, Aircraft_csv=aircraft.replace(first, broken, 1))
    with pytest.raises(
        ValueError,
        match=r"'Aircraft\.csv', line 2, column 'Number Of Engines': 'nan' is not a "
        r"finite number",
    ):
        load_anp_database(root)


def test_a_maximum_takeoff_weight_is_refused_or_left_out(tmp_path: Path) -> None:
    """A cell that is no number is refused at the load, and a blank one gives none.

    The 1900D has default weights of 15 500 lb and 16 950 lb and the second is
    its maximum, so the blank leaves the two defaults.
    """
    first_row = ";Large;Commercial;16950;"
    unread = _first_row_with("Aircraft.csv", first_row, ";Large;Commercial;n/a;")
    root = _export(tmp_path, Aircraft_csv=unread)
    with pytest.raises(
        ValueError,
        match=r"line 2, column 'Max Gross Takeoff Weight \(lb\)': 'n/a' is not a",
    ):
        load_anp_database(root)
    blank = _first_row_with("Aircraft.csv", first_row, ";Large;Commercial;;")
    root = _export(
        tmp_path,
        "Aerodynamic_coefficients.csv",
        "Default_weights.csv",
        Aircraft_csv=blank,
    )
    flown = load_anp_database(root).performance_aircraft("1900D")
    assert flown.takeoff_weights_lb == (15500.0, 16950.0)


def test_the_bundled_database_reads_as_it_did(tmp_path: Path) -> None:
    """The same tables from a caller's directory give the same database."""
    from_package = load_anp_database()
    from_directory = load_anp_database(_export(tmp_path))
    assert from_directory.aircraft_ids == from_package.aircraft_ids
    assert from_directory.aircraft("747100") == from_package.aircraft("747100")
    curves = from_directory.npd_curves("727200", "arrival", "SEL")
    expected = from_package.npd_curves("727200", "arrival", "SEL")
    assert (curves.levels == expected.levels).all()


@pytest.mark.skipif(
    sys.platform == "win32", reason="a symbolic link asks for a privilege there"
)
@pytest.mark.parametrize("name", _OPTIONAL)
def test_an_optional_table_that_cannot_be_read_is_not_taken_for_one_left_out(
    name: str, tmp_path: Path
) -> None:
    """A link to nothing at an optional table's name loaded as if the table were absent."""
    root = _export(tmp_path)
    (root / name).symlink_to(tmp_path / "gone" / name)
    with pytest.raises(FileNotFoundError, match=re.escape(name)):
        load_anp_database(root)


#: The first data row of each table whose stage length is a bin or ``"M"``,
#: as the cell is spelt there and with a fresh cell in its place.
_STAGE_ROWS = {
    "Default_weights.csv": (";1;15500", ";{};15500"),
    "Default_departure_procedural_steps.csv": (";DEFAULT;1;1;", ";DEFAULT;{};1;"),
}


@pytest.mark.parametrize("name", sorted(_STAGE_ROWS))
@pytest.mark.parametrize(
    ("cell", "refusal"),
    [
        ("nan", "is not a finite number, and an ANP table holds finite numbers only"),
        ("inf", "is not a finite number, and an ANP table holds finite numbers only"),
        ("1e999", "is not a finite number, and an ANP table holds finite numbers only"),
        ("1.5", "falls between two ANP bins"),
    ],
)
def test_a_stage_length_that_names_no_bin_is_refused_with_its_place(
    name: str, cell: str, refusal: str, tmp_path: Path
) -> None:
    """It was refused as the caller's stage_length, naming no table, line or column."""
    old, new = _STAGE_ROWS[name]
    root = _export(
        tmp_path,
        name,
        **{name.replace(".", "_"): _first_row_with(name, old, new.format(cell))},
    )
    expected = f"ANP table {name!r}, line 2, column 'Stage Length': {cell!r} {refusal}"
    with pytest.raises(ValueError, match=f"^{re.escape(expected)}$"):
        load_anp_database(root)


#: A count of each table that ``int()`` took whole, the first data row of the
#: table as it is spelt there, and as it is spelt with a fraction in its place.
_COUNTS = [
    (
        "Default_fixed_point_profiles.csv",
        "Stage Length",
        ";DEFAULT;1;1;",
        ";DEFAULT;1.5;1;",
    ),
    (
        "Default_fixed_point_profiles.csv",
        "Point Number",
        ";DEFAULT;1;1;",
        ";DEFAULT;1;1.5;",
    ),
    (
        "Default_departure_procedural_steps.csv",
        "Step Number",
        ";DEFAULT;1;1;",
        ";DEFAULT;1;1.5;",
    ),
    (
        "Default_approach_procedural_steps.csv",
        "Step Number",
        ";DEFAULT;1;",
        ";DEFAULT;1.5;",
    ),
    ("Aircraft.csv", "Number Of Engines", ";Turboprop;2;", ";Turboprop;1.5;"),
]


@pytest.mark.parametrize(("name", "column", "old", "new"), _COUNTS)
def test_a_count_that_is_no_whole_number_is_refused_with_its_place(
    name: str, column: str, old: str, new: str, tmp_path: Path
) -> None:
    """int() took 1.5 for 1 and said nothing: a point or a step moved, an engine was lost."""
    extra = () if name in _REQUIRED else (name,)
    root = _export(
        tmp_path, *extra, **{name.replace(".", "_"): _first_row_with(name, old, new)}
    )
    expected = (
        f"ANP table {name!r}, line 2, column {column!r}: '1.5' is not a whole "
        "number, and the column counts in whole numbers"
    )
    with pytest.raises(ValueError, match=f"^{re.escape(expected)}$"):
        load_anp_database(root)


@pytest.mark.parametrize(("name", "column", "old", "new"), _COUNTS)
def test_a_count_left_blank_is_refused_with_its_place(
    name: str, column: str, old: str, new: str, tmp_path: Path
) -> None:
    """A blank number of engines was read as no engine at all; no count is left blank.

    Every other count column already refused a blank as a cell that holds no
    number; the number of engines let it through the load and the aircraft
    came out with ``n_engines`` 0.
    """
    extra = () if name in _REQUIRED else (name,)
    blank = new.replace("1.5", "", 1)
    root = _export(
        tmp_path, *extra, **{name.replace(".", "_"): _first_row_with(name, old, blank)}
    )
    expected = f"ANP table {name!r}, line 2, column {column!r}: '' is not a number"
    with pytest.raises(ValueError, match=f"^{re.escape(expected)}$"):
        load_anp_database(root)


def _flown(
    root: Path, aircraft_csv: str, temperature_c: float = 15.0
) -> anp_fleet.ANPProfile:
    """The 1900D, whose row is line 2, flown from an export with that aircraft table."""
    _export(root, *_OPTIONAL, Aircraft_csv=aircraft_csv)
    database = load_anp_database(root)
    return database.procedural_profile(
        "1900D",
        "departure",
        aerodrome=Aerodrome(elevation_ft=0.0, temperature_c=temperature_c),
    )


@pytest.mark.parametrize(
    "parameter",
    ["", "CNT", "CNT (N)", "CNT (kN)", "CNT (%)", "% of Max Static Thrust", "SHP (%)"],
)
def test_a_power_parameter_that_says_no_known_unit_is_refused_when_flown(
    parameter: str, tmp_path: Path
) -> None:
    """Each of them was read as pounds in 4.1.0, whatever it said.

    ECAC Doc 29 Vol. 2 Table G-1 (folio G-11) prints the two spellings that say
    how a corrected net thrust goes to the power of the NPD table. The NPD
    tables of such an aircraft are still read, since they hold for whatever
    unit their owner passes.
    """
    table = _first_row_with("Aircraft.csv", ";CNT (lb);", f";{parameter};")
    with pytest.raises(
        ValueError,
        match=r"'1900D'.*'Aircraft\.csv', line 2, column 'Power Parameter'.*"
        r"'CNT \(lb\)' or as 'CNT \(% of Max Static Thrust\)' only",
    ) as refused:
        _flown(tmp_path, table)
    assert f"'{parameter}'" in str(refused.value) or not parameter
    curves = load_anp_database(tmp_path).npd_curves("1900D", "departure")
    assert curves.power_parameter == parameter


def test_a_refused_power_parameter_gives_no_advisory_before_it(tmp_path: Path) -> None:
    """The profile stands before its power is refused, and nothing is said of it.

    The field is over the 43 degC of ECAC Doc 29 Vol. 2 B1 (folio B-4), and
    every warning is an error here, so an advisory would hide the refusal.
    """
    table = _first_row_with("Aircraft.csv", ";CNT (lb);", ";CNT (N);")
    with pytest.raises(ValueError, match="column 'Power Parameter'"):
        _flown(tmp_path, table, temperature_c=44.0)


def test_an_aircraft_table_without_the_power_parameter_flies_no_procedure(
    tmp_path: Path,
) -> None:
    """The column left out says no more of the unit than the cell left blank."""
    table = _bundled("Aircraft.csv").replace(";Power Parameter;", ";Another;", 1)
    with pytest.raises(ValueError, match=r"'1900D'.*indexed on '' .*'Power Parameter'"):
        _flown(tmp_path, table)


@pytest.mark.parametrize(
    "parameter", ["CNT (lb)", "cnt (LB)", " CNT  (lb) ", "CNT(lb)", "CNT ( lb )"]
)
def test_pounds_are_read_whatever_the_capitals_and_the_spaces(
    parameter: str, tmp_path: Path
) -> None:
    bundled = load_anp_database().flight_profile(
        "1900D", "departure", aerodrome=Aerodrome(elevation_ft=0.0)
    )
    table = _bundled("Aircraft.csv").replace(";CNT (lb);", f";{parameter};", 1)
    path = _flown(tmp_path, table).path
    assert path[:, 3].tolist() == bundled.corrected_net_thrust_lb.tolist()


@pytest.mark.parametrize(
    "parameter",
    ["cnt (% of max static thrust)", "CNT(%of Max Static Thrust)"],
)
def test_a_percentage_is_taken_of_the_thrust_of_the_users_own_table(
    parameter: str, tmp_path: Path
) -> None:
    """The 1900D at half its bundled thrust, 3367 lb, in percent of the 1683.5 left."""
    table = _first_row_with(
        "Aircraft.csv",
        ";3367;1;PT6A67;CNT (lb);",
        f";1683.5;1;PT6A67;{parameter};",
    )
    pounds = load_anp_database().flight_profile(
        "1900D", "departure", aerodrome=Aerodrome(elevation_ft=0.0)
    )
    path = _flown(tmp_path, table).path
    assert path[:, 3] == pytest.approx(
        100.0 * pounds.corrected_net_thrust_lb / 1683.5, rel=1e-12
    )


@pytest.mark.parametrize(
    ("thrust", "said"),
    [
        ("n/a", "column 'Max Sea Level Static Thrust \\(lb\\)': 'n/a' is not a number"),
        ("nan", "column 'Max Sea Level Static Thrust \\(lb\\)': 'nan' is not a finite"),
        ("", "'max_static_thrust_lb' must be positive"),
        ("0", "'max_static_thrust_lb' must be positive"),
        ("-3367", "'max_static_thrust_lb' must be positive"),
    ],
)
def test_no_percentage_is_taken_of_a_thrust_that_is_none(
    thrust: str, said: str, tmp_path: Path
) -> None:
    """At the load where the cell holds no number, when flown where it holds none to use."""
    table = _first_row_with(
        "Aircraft.csv",
        ";3367;1;PT6A67;CNT (lb);",
        f";{thrust};1;PT6A67;CNT (% of Max Static Thrust);",
    )
    with pytest.raises(ValueError, match=said):
        _flown(tmp_path, table)


def _negative_737800(
    root: Path, *replaced: tuple[str, str, str]
) -> tuple[float, float]:
    """SEL below the idle descent of the 737800, with cells of the tables replaced.

    The level of the event and that of the contour, at one receiver.

    :param replaced: The table, the text in it and the text in its place.
    """
    tables: dict[str, str] = {}
    for name, old, new in replaced:
        key = name.replace(".", "_")
        text = tables.get(key, _bundled(name))
        assert old in text
        tables[key] = text.replace(old, new)
    database = load_anp_database(_export(root, *_OPTIONAL, **tables))
    sea_level = Aerodrome(elevation_ft=0.0)
    level = database.event_level(
        "737800", (-27000.0, 200.0, 0.0), "A", aerodrome=sea_level
    ).level
    contour = database.noise_contour(
        "737800", "A", x=[-27000.0, 0.0], y=[200.0, 400.0], aerodrome=sea_level
    )
    return float(level), float(contour.levels[0, 0])


def test_the_pound_of_a_table_in_percent_is_a_percentage(tmp_path: Path) -> None:
    """One table written in both units gives one level, the reset included.

    The bundled 737800 idles below zero and its NPD tables are in pounds. Here
    their powers are divided by the 26300 lb of its static thrust, which is the
    same table in percent. No bundled type in percent idles below zero.
    """
    pounds = _negative_737800(tmp_path)
    in_percent = [
        (
            "NPD_data.csv",
            f"CF567B;{metric};A;{power}.0;",
            f"CF567B;{metric};A;{100.0 * power / 26300.0!r};",
        )
        for metric in ("SEL", "LAmax")
        for power in (3000, 4000, 5000, 6000, 7000)
    ]
    percent = _negative_737800(
        tmp_path,
        (
            "Aircraft.csv",
            ";26300;3;CF567B;CNT (lb);",
            ";26300;3;CF567B;CNT (% of Max Static Thrust);",
        ),
        *in_percent,
    )
    assert percent == pytest.approx(pounds, abs=1e-9)


def _fixed_707(
    root: Path, power: str, parameter: str, *, thrust: str | None = None
) -> float:
    """Maximum level 2 km short of the first fixed point of the 707, at 6000 ft.

    A receiver behind the first segment reads the power of its nearest end
    (ECAC Doc 29 Vol. 2 section 4.4.2), which is that point.

    :param power: The power of the point, as its table writes it.
    :param parameter: The power parameter of the aircraft.
    :param thrust: Its maximum static thrust, the bundled 10120 lb unless given.
    """
    row = "707;A;DEFAULT;1;1;-114487.0;6000.0;250.0;600.0"
    points = _bundled("Default_fixed_point_profiles.csv")
    aircraft = _bundled("Aircraft.csv")
    first = next(line for line in aircraft.splitlines() if line.startswith("707;"))
    assert row in points
    own = first.replace(";CNT (lb);", f";{parameter};")
    if thrust is not None:
        assert ";10120;" in own
        own = own.replace(";10120;", f";{thrust};")
    database = load_anp_database(
        _export(
            root,
            Default_fixed_point_profiles_csv=points.replace(
                row, row.replace(";600.0", f";{power}")
            ),
            Aircraft_csv=aircraft.replace(first, own),
        )
    )
    behind = (-114487.0 * 0.3048 - 2000.0, 0.0, 0.0)
    return float(database.event_level("707", behind, "A", metric="maximum").level)


def test_a_fixed_point_with_a_negative_thrust_is_read_at_one_pound(
    tmp_path: Path,
) -> None:
    """A trajectory of your own export may carry the idle thrust of its model."""
    assert _fixed_707(tmp_path, "-600.0", "CNT (lb)") == pytest.approx(
        _fixed_707(tmp_path, "1.0", "CNT (lb)"), abs=1e-9
    )


def test_a_negative_power_in_a_unit_that_is_no_thrust_is_refused(
    tmp_path: Path,
) -> None:
    """There is no pound of thrust in revolutions per minute."""
    first = next(
        number
        for number, line in enumerate(_bundled("Aircraft.csv").splitlines(), start=1)
        if line.startswith("707;")
    )
    said = (
        r"aircraft '707': its fixed-point profile 'DEFAULT', operation 'A', has a "
        r"negative power, -600, and its NPD tables are indexed on 'Other \(RPM\)' \(ANP table "
        rf"'Aircraft.csv', line {first}, column 'Power Parameter'\).*one pound of "
        r"thrust per engine .*only where that parameter is 'CNT \(lb\)'"
    )
    with pytest.raises(ValueError, match=said):
        _fixed_707(tmp_path, "-600.0", "Other (RPM)")


def test_a_negative_percentage_of_no_thrust_is_refused(tmp_path: Path) -> None:
    """A pound is a percentage of the static thrust, and the 707 here gives none."""
    with pytest.raises(
        ValueError, match=r"negative power, -3, .*with a positive 'Max Sea Level Static"
    ):
        _fixed_707(tmp_path, "-3.0", "CNT (% of Max Static Thrust)", thrust="0")


def test_a_power_that_is_not_negative_needs_no_pound(tmp_path: Path) -> None:
    """Fixed points in revolutions per minute are read as they always were."""
    assert _fixed_707(tmp_path, "600.0", "Other (RPM)") == _fixed_707(
        tmp_path, "600.0", "CNT (lb)"
    )
