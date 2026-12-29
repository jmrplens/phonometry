#  Copyright (c) 2026. Jose Manuel Requena Plens
"""EASA ANP fleet database bridge for the ECAC Doc 29 airport-noise chain.

The ECAC Doc 29 method in :mod:`phonometry.aircraft.airport_noise` places an
aircraft's noise at a receiver from a Noise-Power-Distance (NPD) table and a
flight profile. Both come, for real aircraft types, from the **Aircraft Noise
and Performance (ANP)** database maintained by EUROCONTROL/EASA: per aircraft it
tabulates NPD curves (``LAmax`` and ``SEL`` versus slant distance for a set of
engine power settings, per operation mode) and default trajectories.

This module reads the ANP database tables (the semicolon-delimited CSV exports)
and exposes, for a given aircraft identifier and operation:

* :class:`ANPNPDCurves`: the NPD curves (``LAmax``/``SEL`` versus distance for
  each tabulated power), with a ``.plot()``;
* :class:`ANPProfile`: the default fixed-point trajectory as a Doc 29 flight
  path ``(N, 5)`` with the takeoff/landing ground-roll masks, with a ``.plot()``;
* :class:`ANPAircraft`: the aircraft metadata plus convenience wiring
  (:meth:`ANPAircraft.event_level`, :meth:`ANPAircraft.noise_contour`) that feeds
  the NPD curves and the profile straight into the existing Doc 29 functions.

:func:`load_anp_database` returns an :class:`ANPDatabase`. Called without a path
it loads the full EASA ANP database (archive version 2.3) shipped with the
package (see ``aircraft/data/anp/PROVENANCE.md``); pointed at a directory it
reads any other ANP CSV export the user provides.

Aircraft whose default trajectory is published as *procedural steps* rather than
as fixed points are reached through :mod:`phonometry.aircraft.flight_performance`,
the ECAC Doc 29 Vol. 2 Appendix B performance model:
:meth:`ANPDatabase.flight_profile` flies the published procedure for an
aerodrome and its weather, and :meth:`ANPDatabase.procedural_profile` returns the
result as the same Doc 29 flight path the fixed-point bridge produces, so either
kind of profile feeds the same chain. NPD curves are available for every aircraft
regardless.

Source (clean-room, implemented from the published table format): EASA ANP
database v2.3 (2020) and the ECAC Doc 29 4th ed. Vol 2 NPD/profile conventions.
"""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, NamedTuple, cast, overload

import numpy as np

from .._internal.display import RichDisplay
from .._internal.frozen import OwnsArrays, read_only, read_only_copy
from .._internal.json_input import (
    NotRegularError,
    TooLargeError,
    escaped,
    read_at_most,
)
from .._internal.validation import (
    real_number,
    require_axis_count,
    require_choice,
    require_equal_counts,
    require_ranks,
    require_same_length,
)
from .._internal.warnings import advisories_held
from .airport_noise import (
    AerodromeAtmosphere,
    EventMetric,
    FlightSegmentState,
    FlyoverResult,
    Mounting,
    NoiseContourResult,
    _npd_table_named,
    event_level,
    noise_contour,
)
from .certification import NOY_BANDS_HZ
from .flight_performance import (
    AerodynamicCoefficients,
    ApproachStep,
    DepartureStep,
    FlightProfile,
    JetEngineCoefficients,
    PerformanceAircraft,
    PropellerEngineCoefficients,
    approach_profile,
    departure_profile,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence
    from importlib.resources.abc import Traversable

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, RealScalar, RealValues
    from .flight_performance import Aerodrome
    from .npd_atmosphere import RevisedNPDCurves

Operation = Literal["departure", "D", "arrival", "A"]
Metric = Literal["SEL", "LAmax"]
Absorption = Literal["arp5534", "arp866a"]
OperationCode = Literal["A", "D"]

__all__ = [
    "ANPAircraft",
    "ANPDatabase",
    "ANPNPDCurves",
    "ANPProfile",
    "SpectralClass",
    "load_anp_database",
]

#: Feet-to-metres conversion (NPD slant distances and profile altitudes/distances).
_FT_M = 0.3048
#: How far, in Hz, a spectral-class column may sit from its nominal band.
_BAND_MATCH_HZ = 0.5
#: Knots-to-metres-per-second conversion (profile true airspeed).
_KT_MS = 0.514444
#: Altitude below which a profile point counts as on the ground, in metres.
_GROUND_ALTITUDE_M = 1.0
#: Standard sea-level pressure, kPa: the unit the Doc 29 atmospheric impedance
#: adjustment reads, where Appendix B works in inHg.
_STANDARD_PRESSURE_KPA = 101.325
#: Minimum number of ``L_<ft>ft`` slant-distance columns an NPD table must
#: provide: the NPD level lookup (Doc 29 Eq. 4-3/4-4) interpolates over the
#: distance grid, which needs at least two tabulated distances.
_MIN_NPD_DISTANCES = 2
#: Lateral-directivity identifier -> Doc 29 engine mounting, matched after
#: folding case and padding. ECAC Doc 29 Vol. 2 lists the identifiers in words
#: (G2, folio G-3: "Fuselage-mounted, Wing-mounted or Prop") and its Table G-1
#: and the database files write the short forms, so an export may hold either.
_MOUNTING: dict[str, Mounting] = {
    "wing": "wing",
    "wing-mounted": "wing",
    "fuselage": "fuselage",
    "fuselage-mounted": "fuselage",
    "prop": "propeller",
}
#: ANP operation code for departure (on-ground segments are a ground roll).
_DEPARTURE: OperationCode = "D"
#: ANP operation code for arrival (on-ground segments are a landing roll).
_ARRIVAL: OperationCode = "A"
#: The operations a caller names, as :data:`Operation` spells them.
_OPERATIONS: tuple[Operation, ...] = ("departure", "D", "arrival", "A")
#: Operation spellings of the ANP database files -> ANP operation code (``"A"``
#: arrival, ``"D"`` departure), matched after folding case and padding: the
#: files are data the library reads, and their exports disagree on both.
_FILE_OPERATION: dict[str, OperationCode] = {
    "a": _ARRIVAL,
    "arrival": _ARRIVAL,
    "arrivals": _ARRIVAL,
    "approach": _ARRIVAL,
    "landing": _ARRIVAL,
    "d": _DEPARTURE,
    "departure": _DEPARTURE,
    "departures": _DEPARTURE,
    "takeoff": _DEPARTURE,
    "take-off": _DEPARTURE,
}
#: Supported NPD noise metrics for the Doc 29 chain.
_METRICS: tuple[Metric, ...] = ("SEL", "LAmax")
#: The ANP database's identifier for an aircraft's default fixed-point profile,
#: selected when the caller passes ``profile_id=None``.
_DEFAULT_PROFILE_ID = "DEFAULT"
#: ANP column headings read from more than one table. Named because the tables
#: spell them exactly this way, spaces, capitals and parenthesised unit and all,
#: and a typo in one copy of several is a table that quietly loads short.
_COL_STAGE_LENGTH = "Stage Length"
_COL_DISTANCE_FT = "Distance (ft)"
_COL_THRUST_RATING = "Thrust Rating"
_COL_OP_TYPE = "Op Type"
_COL_ENGINES = "Number Of Engines"
_COL_MAX_THRUST = "Max Sea Level Static Thrust (lb)"
_COL_MAX_TAKEOFF = "Max Gross Takeoff Weight (lb)"
_COL_POWER_PARAMETER = "Power Parameter"
_COL_MOUNTING = "Lateral Directivity Identifier"
_COL_THRUST_POLYNOMIAL = ("E", "F", "Ga", "Gb", "H")
#: The aircraft table's numbers, read when an aircraft is asked for and
#: checked when the table is read, so that a cell no number can be read from is
#: refused at the load with its place, not at the first question about it.
_AIRCRAFT_NUMBERS = (
    _COL_ENGINES,
    _COL_MAX_THRUST,
    _COL_MAX_TAKEOFF,
    "Max Gross Landing Weight (lb)",
)
#: The two power parameters a flown procedure can be read against, as ECAC Doc 29
#: Vol. 2 Table G-1 (folio G-11) prints them. The performance model gives a
#: corrected net thrust per engine in pounds, and these two are the ones that
#: say how it goes to the power of the NPD table.
_CNT_POUNDS = "CNT (lb)"
_CNT_PERCENT = "CNT (% of Max Static Thrust)"
#: The most bytes one table of a caller's export may hold: 32 MiB, some 68 times
#: the largest table of the EASA ANP database v2.3, its departure procedural
#: steps at 491 047 bytes (9 379 lines); the tables of version 9 hold fewer rows.
#: The bound keeps a file at a table's name that grows while it is read, or a
#: device behind a name, from being read without end.
_MAX_TABLE_BYTES = 32 * 1024 * 1024


def _operation_code(operation: object) -> OperationCode:
    """The ANP code ``"A"``/``"D"`` of an operation a caller names, as written."""
    named = require_choice(operation, "operation", _OPERATIONS)
    return _ARRIVAL if named in {"arrival", "A"} else _DEPARTURE


def _file_operation_code(text: str) -> OperationCode:
    """The ANP code ``"A"``/``"D"`` of an operation a database file spells."""
    key = text.strip().lower()
    if key not in _FILE_OPERATION:
        msg = (
            f"an ANP file gives the operation {text!r}, which names neither an "
            "arrival nor a departure."
        )
        raise ValueError(msg)
    return _FILE_OPERATION[key]


class _Table(NamedTuple):
    """One table of an ANP export: the name of its file and its text."""

    name: str
    text: str


class _Row(dict[str, str]):
    """One row of an ANP table, its cells by column, and where it was read.

    :ivar table: The name of the table's file.
    :ivar line: The line of the file the row ends on.
    """

    __slots__ = ("line", "table")

    def __init__(self, cells: Mapping[str, str], table: str, line: int) -> None:
        super().__init__(cells)
        self.table = table
        self.line = line


def _rows(table: _Table) -> list[_Row]:
    """Parse a semicolon-delimited ANP CSV table into rows that know their place."""
    reader = csv.DictReader(table.text.splitlines(), delimiter=";")
    return [
        _Row(
            {(k or "").strip(): (v or "").strip() for k, v in row.items()},
            table.name,
            reader.line_num,
        )
        for row in reader
    ]


def _spelling(text: str) -> str:
    """A table's text without what its spelling may vary in, capitals and spaces."""
    return "".join(text.split()).casefold()


def _table_name(aircraft_id: str, power_parameter: str) -> str:
    """The NPD table of an aircraft and the unit of its powers, as an advisory names it."""
    name = f"the NPD table of {escaped(aircraft_id)!r}"
    unit = " ".join(power_parameter.split())
    return f"{name}, in {escaped(unit)!r}," if unit else name


def _cell_place(row: Mapping[str, str], column: str) -> str:
    """Where a cell of *row* is, as a refusal names it."""
    if isinstance(row, _Row):
        return f"ANP table '{escaped(row.table)}', line {row.line}, column {column!r}"
    return f"ANP column {column!r}"


def _number(row: Mapping[str, str], column: str) -> float:
    """The cell of *row* at *column* as a finite number, or its refusal.

    A cell Python reads as ``nan`` or ``inf`` (spelt so, or a number too large
    for a float, such as ``1e999``) is refused with the table, the line and the
    column, as is a cell that holds no number: a non-finite level or distance
    would pass through the interpolation of every NPD curve and every profile
    built on it, and come out of an event level as NaN with nothing to say
    where it came from.

    :raises KeyError: for a table without the column.
    :raises ValueError: for a cell that holds no finite number.
    """
    text = row[column]
    try:
        value = float(text)
    except ValueError:
        msg = f"{_cell_place(row, column)}: '{escaped(text)}' is not a number"
        raise ValueError(msg) from None
    if not math.isfinite(value):
        msg = (
            f"{_cell_place(row, column)}: '{escaped(text)}' is not a finite "
            "number, and an ANP table holds finite numbers only"
        )
        raise ValueError(msg)
    return value


def _whole(row: Mapping[str, str], column: str, value: float) -> int:
    """*value*, read from the cell of *row* at *column*, as the whole number it counts.

    A point, a step and an engine are counted, and ``int()`` would take
    ``1.5`` for ``1`` and say nothing: a point read so would land on its
    neighbour's place in the profile, a step would be flown out of its order.

    :raises ValueError: for a fraction, naming the table, the line and the
        column.
    """
    if not value.is_integer():
        msg = (
            f"{_cell_place(row, column)}: '{escaped(row[column])}' is not a whole "
            "number, and the column counts in whole numbers"
        )
        raise ValueError(msg)
    return int(value)


def _whole_cell(row: Mapping[str, str], column: str) -> int:
    """The cell of *row* at *column* as a whole number, or its refusal.

    :raises KeyError: for a table without the column.
    :raises ValueError: for a cell that holds no finite number, or a fraction,
        naming the table, the line and the column.
    """
    return _whole(row, column, _number(row, column))


def _stage_cell(row: Mapping[str, str]) -> str:
    """The stage length of *row*, as the label its table is keyed by.

    The cell is a trip-distance bin or the ``"M"`` of a maximum-weight
    procedure. A label is kept as written, in capitals, as :func:`_stage_label`
    keeps the caller's; a number is read through :func:`_number`, so that a
    ``nan``, an ``inf`` or a ``1e999`` is refused with its place, and a number
    between two bins is refused too, where it would key a profile no caller
    can name.

    :raises ValueError: for a number that is not finite or falls between two
        bins, naming the table, the line and the column.
    """
    text = row[_COL_STAGE_LENGTH].strip()
    try:
        float(text)
    except ValueError:
        return text.upper()
    value = _number(row, _COL_STAGE_LENGTH)
    if not value.is_integer():
        msg = (
            f"{_cell_place(row, _COL_STAGE_LENGTH)}: '{escaped(text)}' falls "
            "between two ANP bins"
        )
        raise ValueError(msg)
    return str(int(value))


def _header_number(table: _Table, column: str, text: str) -> float:
    """The number a column heading carries (``L_200ft``, ``L_50Hz``), finite.

    :raises ValueError: for a heading whose number is not one, or not finite.
    """
    return _number(_Row({column: text}, table.name, 1), column)


def _table_text(source: Traversable) -> str:
    """The text of the table *source*, a caller's file or one of the package.

    A file the caller's directory holds is read as :func:`_checked_text`
    reads it. A table of the package's own is read as the package gives it;
    on a file system that is the same check, and inside a zip archive it is a
    member of the archive no caller names.

    :raises ValueError: for what :func:`_checked_text` refuses.
    """
    if isinstance(source, Path):
        return _checked_text(source)
    return source.read_text(encoding="utf-8-sig")


def _checked_text(path: Path) -> str:
    """The text of the table at *path*, a regular file of a bounded size.

    Read through :func:`~phonometry._internal.json_input.read_at_most`: a
    pipe, a device, a socket or a directory at the name is refused before it
    is opened, since opening a pipe waits for a writer and reading a device
    never ends, and a file past :data:`_MAX_TABLE_BYTES` before more than one
    byte past it is read. A leading byte-order mark, which exported ANP tables
    may carry, is left out.

    :raises ValueError: for either, and for a file that is not UTF-8 text,
        naming the table.
    :raises OSError: as the file system raises it, untouched.
    """
    named = f"ANP table {escaped(str(path))}"
    try:
        raw = read_at_most(path, _MAX_TABLE_BYTES)
    except NotRegularError as exc:
        msg = (
            f"{named}: is {exc.kind}, and an ANP table is read only from a regular file"
        )
        raise ValueError(msg) from None
    except TooLargeError as exc:
        held = (
            f"is {exc.size} bytes"
            if exc.size is not None
            else f"runs past {_MAX_TABLE_BYTES} bytes"
        )
        msg = (
            f"{named}: {held}, and an ANP table is at most {_MAX_TABLE_BYTES} bytes "
            "(32 MiB)"
        )
        raise ValueError(msg) from None
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        msg = f"{named}: is not UTF-8 text (byte {exc.start})"
        raise ValueError(msg) from None


def _match(name: str, tables: Mapping[str, Traversable]) -> str | None:
    """The file of one logical ANP table, by a case-insensitive filename keyword.

    Accepts both the archive naming (``ANP2.3_NPD_data.csv``) and the curated
    subset naming (``NPD_data.csv``). Nothing is read: the name alone says
    whether the export carries the table, so that a table the export does
    carry and that cannot be read is never taken for one it leaves out.

    :return: The file's name, or ``None`` when no file matches.
    :raises ValueError: for a keyword two files match.
    """
    matches = [f for f in tables if name in f.lower()]
    if len(matches) > 1:
        msg = (
            f"ambiguous ANP table for {name!r}: {sorted(matches)}. Keep a single "
            f"file per table in the export directory."
        )
        raise ValueError(msg)
    return matches[0] if matches else None


def _pick(name: str, tables: Mapping[str, Traversable]) -> _Table:
    """Read the logical ANP table *name* an export must carry.

    Only the table :func:`_match` resolves is read, so a file in the directory
    that no keyword names is never opened.

    :raises ValueError: for a keyword two files match, and for what
        :func:`_table_text` refuses.
    :raises FileNotFoundError: for a keyword no file matches, and for a
        matching file that is gone when it is read (a link to nothing).
    """
    found = _match(name, tables)
    if found is None:
        msg = f"no ANP table matching {name!r} found (looked in: {sorted(tables)})."
        raise FileNotFoundError(msg)
    return _Table(found, _table_text(tables[found]))


def _select_profile_id(
    ids: list[str], profile_id: str | None, aircraft_id: str, what: str
) -> str:
    """Pick one profile identifier out of those an aircraft publishes.

    The same rule the fixed-point bridge follows: an explicit request wins,
    ``"DEFAULT"`` is taken when it is there, a lone profile is taken because
    there is nothing to choose between, and anything else is ambiguous and says
    so rather than picking alphabetically.

    :raises KeyError: if *profile_id* is not among *ids*.
    :raises ValueError: if the choice is ambiguous.
    """
    if profile_id is not None:
        pid = str(profile_id)
        if pid not in ids:
            msg = (
                f"no procedural-step profile {pid!r} for aircraft "
                f"{aircraft_id!r}, {what} (available profiles: {ids})."
            )
            raise KeyError(msg)
        return pid
    if _DEFAULT_PROFILE_ID in ids:
        return _DEFAULT_PROFILE_ID
    if len(ids) == 1:
        return ids[0]
    msg = (
        f"aircraft {aircraft_id!r}, {what} has several procedural-step "
        f"profiles and none is {_DEFAULT_PROFILE_ID!r}: {ids}. Pass "
        f"profile_id= to choose one."
    )
    raise ValueError(msg)


def _stage_label(stage_length: int | str) -> str:
    """Normalise an ANP stage length to the label its tables are keyed by.

    The stage-length column is not a number. Alongside the numbered
    trip-distance bins the weights and procedural-step tables carry ``"M"`` for
    a maximum-weight procedure, so an ``int`` key would drop every profile that
    uses it. A number is written without its decimal point either way, so
    ``1``, ``"1"`` and ``"1.0"`` all name the same bin.

    :raises ValueError: for a number that falls between the bins. They are
        whole, and truncating ``1.5`` to bin 1 would answer with a profile flown
        at a different trip length and say nothing about the substitution.
    """
    text = str(stage_length).strip().upper()
    try:
        number = float(text)
    except ValueError:
        return text
    if not number.is_integer():
        msg = (
            f"'stage_length' must name a whole ANP bin or 'M'; got "
            f"{stage_length!r}, which falls between two bins."
        )
        raise ValueError(msg)
    return str(int(number))


def _optional(
    row: Mapping[str, str], column: str, *, absent_is_blank: bool = False
) -> float | None:
    """One ANP cell as a finite number, or ``None`` for the blank the table leaves.

    A blank is a quantity the row does not define (the take-off ground-roll
    coefficient of a flap setting no take-off uses, the rate of climb of a step
    that is not an Accelerate), and the performance model refuses a zero
    standing in for one, so the distinction survives the read.

    :param absent_is_blank: Whether a table without the column reads as blank
        in every row, for a column some exports leave out.
    :raises KeyError: for a table without the column, unless *absent_is_blank*.
    :raises ValueError: for a cell that is neither blank nor a finite number.
    """
    text = row.get(column, "") if absent_is_blank else row[column]
    return _number(row, column) if text.strip() else None


def _mounting(row: Mapping[str, str]) -> Mounting:
    """The engine mounting an aircraft row names, which Eq. 4-15 reads.

    :raises ValueError: for a blank, a label that is none of
        :data:`_MOUNTING` or a table without the column. The installation term
        of the three mountings differs by up to 3 dB, so none of them can stand
        in for the one the row does not say.
    """
    text = row.get(_COL_MOUNTING)
    label = (text or "").strip()
    if label.lower() in _MOUNTING:
        return _MOUNTING[label.lower()]
    said = "the table has no such column" if text is None else f"'{escaped(label)}'"
    msg = (
        f"{_cell_place(row, _COL_MOUNTING)}: {said}, and the engine mounting must "
        "be given as 'Wing', 'Fuselage' or 'Prop' ('Wing-mounted' and "
        "'Fuselage-mounted' are read too)."
    )
    raise ValueError(msg)


def _spectral_class_id(row: Mapping[str, str], op: OperationCode) -> str:
    """The spectral class an aircraft row gives an operation, blank for none."""
    flown = "Departure" if op == _DEPARTURE else "Approach"
    return row.get(f"{flown} Spectral Class ID", "")


def _distances_m(table: _Table, header: Iterable[str]) -> NDArray[np.float64]:
    """Slant distances (metres) parsed from the ``L_<ft>ft`` NPD column headers."""
    dist_ft: list[float] = []
    for col in header:
        c = col.strip()
        if c.startswith("L_") and c.endswith("ft"):
            dist_ft.append(_header_number(table, c, c[2:-2]))
    if len(dist_ft) < _MIN_NPD_DISTANCES:
        msg = "NPD table has fewer than two 'L_<ft>ft' distance columns."
        raise ValueError(msg)
    distances = np.asarray(dist_ft, dtype=np.float64) * _FT_M
    if np.any(np.diff(distances) <= 0.0):
        msg = "NPD 'L_<ft>ft' distance columns must be strictly increasing."
        raise ValueError(msg)
    distances.flags.writeable = False  # shared across every ANPNPDCurves
    return distances


@dataclass(frozen=True, kw_only=True)
class ANPNPDCurves(OwnsArrays):
    """ANP Noise-Power-Distance curves for one aircraft, metric and operation.

    :ivar aircraft_id: ANP aircraft identifier.
    :ivar npd_id: ANP noise identifier (shared by aircraft with the same NPD set).
    :ivar metric: ``"SEL"`` or ``"LAmax"``.
    :ivar operation: ``"A"`` (arrival) or ``"D"`` (departure).
    :ivar power_parameter: Name/unit of the power setting (e.g. corrected net thrust).
    :ivar powers: Tabulated engine power settings (1-D, strictly increasing).
    :ivar distances_m: Tabulated slant distances, in metres (1-D, strictly increasing).
    :ivar levels: Tabulated event levels, shape ``(len(powers), len(distances))``, in dB.

    The ``powers``, ``distances_m`` and ``levels`` arrays are read-only views shared
    with the parent database; copy them before mutating.
    """

    aircraft_id: str
    npd_id: str
    metric: Metric
    operation: OperationCode
    power_parameter: str
    powers: NDArray[np.float64]
    distances_m: NDArray[np.float64]
    levels: NDArray[np.float64]

    if TYPE_CHECKING:

        def __init__(
            self,
            *,
            aircraft_id: str,
            npd_id: str,
            metric: Metric,
            operation: OperationCode,
            power_parameter: str,
            powers: NumericArrayLike,
            distances_m: NumericArrayLike,
            levels: NumericArrayLike,
        ) -> None: ...

    def __post_init__(self) -> None:
        """Hold the three tables read-only, and reject a level table that does not match its axes.

        A table given as a list (a row read from the CSV export) is held as
        the read-only ``float64`` array every reader of the set reads it as.

        The table's axes are what say which power setting and which slant
        distance every level belongs to, and this class is where a CSV export
        becomes one: a malformed export reaches the Doc 29 chain, the ``.plot()``
        and :meth:`level` as a table whose entries are attached to the wrong
        settings, and each of those reports it, if at all, as a shape it could
        not use rather than as the aircraft whose table was short. Checking on
        construction names the export where it was read.

        The two axes are pinned separately because they are independent: the
        bundled database holds sets of anything from two power settings to
        thirteen over the same ten distances, so one count over both would
        reject every set but the two whose axes happen to be equally long.

        :raises ValueError: if the level table disagrees with the powers or the
            distances.
        :raises TypeError: if ``metric`` or ``operation`` is not a text.
        """
        require_choice(self.metric, "metric", ("SEL", "LAmax"))
        require_choice(self.operation, "operation", ("A", "D"))
        for name in ("powers", "distances_m", "levels"):
            table = np.asarray(getattr(self, name), dtype=np.float64)
            object.__setattr__(self, name, read_only(table))
        require_ranks(self, powers=1, distances_m=1, levels=2)
        require_same_length(self, "powers", "levels", axis="power setting")
        require_same_length(self, "distances_m", ("levels", 1), axis="slant distance")

    @overload
    def level[S: RealScalar](self, power: float, distance_m: S) -> float: ...

    @overload
    def level[V: RealValues](
        self, power: float, distance_m: V
    ) -> NDArray[np.float64]: ...

    @overload
    def level[A: NumericArrayLike](
        self, power: float, distance_m: A
    ) -> float | NDArray[np.float64]: ...

    def level(
        self, power: float, distance_m: NumericArrayLike
    ) -> float | NDArray[np.float64]:
        """Interpolated NPD level ``L(P, d)`` (Doc 29 Eq. 4-3/4-4).

        :param power: Query engine power setting, in the unit ``power_parameter``
            names.
        :param distance_m: Query slant distance(s), in metres.
        :return: The interpolated level per query distance, in dB. A ``float``
            for a number, an array for a sequence or an array, a
            zero-dimensional one included.
        :warns AirportNoiseWarning: as
            :func:`~phonometry.aircraft.airport_noise.npd_level` does, with the
            aircraft and its power parameter named.
        """
        from .airport_noise import npd_level

        with _npd_table_named(_table_name(self.aircraft_id, self.power_parameter)):
            return npd_level(
                self.powers, self.distances_m, self.levels, power, distance_m
            )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the NPD curve at each tabulated power versus slant distance.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_anp_npd

        return plot_anp_npd(self, ax=ax, language=check_language(language), **kwargs)


@dataclass(frozen=True)
class ANPProfile(OwnsArrays):
    """Default fixed-point trajectory of an ANP aircraft as a Doc 29 flight path.

    :ivar aircraft_id: ANP aircraft identifier.
    :ivar operation: ``"A"`` (arrival) or ``"D"`` (departure).
    :ivar profile_id: ANP profile label (usually ``"DEFAULT"``).
    :ivar stage_length: ANP stage length (trip-distance/weight bin). Usually one
        of the numbered bins, but the database's own column also carries ``"M"``
        for a maximum-weight procedure, so the label is kept as it is read.
    :ivar path: Flight-path points, shape ``(N, 5)``: ``x, y, z`` (m, along-track,
        lateral, altitude), engine power setting and true airspeed (m/s).
    :ivar ground_roll: Boolean mask (length ``N-1``) of takeoff ground-roll segments.
    :ivar landing_roll: Boolean mask (length ``N-1``) of landing rollout segments.

    ``path`` is a read-only view shared with the parent database; copy it before
    mutating.
    """

    aircraft_id: str
    operation: OperationCode
    profile_id: str
    stage_length: int | str
    path: NDArray[np.float64]
    ground_roll: NDArray[np.bool_]
    landing_roll: NDArray[np.bool_]

    def __post_init__(self) -> None:
        """Reject a profile whose roll masks do not cover its path's segments.

        The masks are per segment and the path is per point, so an ``N``-point
        trajectory takes masks of ``N-1``; ``path`` is the authority here and
        the masks are what have to follow it. The figure marks the runway by
        OR-ing the two masks and folding the result onto both endpoints of
        every roll span, so a mask of any other length raises from numpy about
        operands it could not broadcast, naming neither the mask nor the
        profile it was read from. The Doc 29 chain does check the masks, but
        against the path it was handed at the call, so it reports the trajectory
        rather than the export the pair actually came from.

        The column count of ``path`` is pinned too, not only its rank: the
        type documents shape ``(N, 5)`` and the figure reads column 2 for the
        altitude, so a path short of it passes every per-segment count above
        and dies at ``path[:, 2]`` with an ``IndexError`` naming neither the
        field nor the profile.

        :raises ValueError: if a mask does not carry one entry per path
            segment, or ``path`` does not carry the five documented columns.
        :raises TypeError: if ``ground_roll`` or ``landing_roll`` is a single number
            where an array goes.
        """
        require_ranks(self, path=2, ground_roll=1, landing_roll=1)
        path_columns = 5
        if np.shape(self.path)[1] != path_columns:
            msg = (
                "ANPProfile: 'path' must have shape (N, 5) "
                "(x, y, z, power, speed); got shape "
                f"{np.shape(self.path)}."
            )
            raise ValueError(msg)
        owner = type(self).__name__
        require_equal_counts(
            owner,
            {
                "path segments": max(len(self.path) - 1, 0),
                "ground_roll": require_axis_count(
                    self.ground_roll, owner, "ground_roll", "segment", rank=None
                ),
                "landing_roll": require_axis_count(
                    self.landing_roll, owner, "landing_roll", "segment", rank=None
                ),
            },
            "segment",
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the trajectory altitude versus along-track distance.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_anp_profile

        return plot_anp_profile(
            self, ax=ax, language=check_language(language), **kwargs
        )


@dataclass(frozen=True, kw_only=True)
class SpectralClass(OwnsArrays):
    """One ANP spectral class: the reference spectrum of a group of aircraft.

    ECAC Doc 29 Vol. 2 G4.3: the average unweighted spectrum at the time of the
    maximum level, at 1 000 ft, normalised to the same SAE AIR-1845 attenuation
    rates as the NPD data and, for historical reasons, to 70 dB in the 1 kHz
    band. Every aircraft is assigned one for approach and one for departure.
    Appendix D recalculates the aircraft's NPD curves for another atmosphere
    from it (:func:`~phonometry.aircraft.npd_atmosphere.revise_npd_curves`).

    :ivar class_id: Spectral class identifier (``"103"``, ``"205"``...).
    :ivar operation: ``"A"`` (approach) or ``"D"`` (departure).
    :ivar description: The aircraft family the class describes.
    :ivar frequencies: Nominal one-third-octave-band centre frequencies, in
        Hz, from 50 Hz to 10 kHz.
    :ivar levels: Band levels at 1 000 ft, in dB.
    """

    class_id: str
    operation: OperationCode
    description: str
    frequencies: NDArray[np.float64]
    levels: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a class whose levels do not run over its bands.

        :raises ValueError: if the two arrays disagree or carry an extra axis.
        :raises TypeError: if ``operation`` is not a text.
        """
        require_choice(self.operation, "operation", ("A", "D"))
        require_ranks(self, frequencies=1, levels=1)
        require_same_length(self, "frequencies", "levels")

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the band levels versus frequency.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_spectral_class

        return plot_spectral_class(
            self, ax=ax, language=check_language(language), **kwargs
        )


@dataclass(frozen=True)
class ANPAircraft(RichDisplay):
    """One ANP aircraft type: metadata plus NPD/profile access and Doc 29 wiring.

    :ivar aircraft_id: ANP aircraft identifier (e.g. ``"747100"``).
    :ivar description: Human-readable aircraft/engine description.
    :ivar engine_type: ``"Jet"``, ``"Turboprop"`` or ``"Piston"``.
    :ivar n_engines: Number of engines.
    :ivar weight_class: Weight class as the ANP table writes it: Small, Large or
        Heavy (ECAC Doc 29 Vol. 2, G2, folio G-3). They are not the ICAO wake
        turbulence categories Light, Medium and Heavy, and no calculation here
        reads the field.
    :ivar mounting: Doc 29 engine mounting (``"wing"``/``"fuselage"``/``"propeller"``).
    :ivar npd_id: ANP noise identifier.
    :ivar power_parameter: Name/unit of the NPD power parameter.
    :ivar approach_spectral_class_id: Spectral class of the approach NPD.
    :ivar departure_spectral_class_id: Spectral class of the departure NPD.
    :ivar database: The :class:`ANPDatabase` the aircraft was read from, which
        its NPD, spectral-class, profile and Doc 29 methods consult.
    """

    aircraft_id: str
    description: str
    engine_type: str
    n_engines: int
    weight_class: str
    mounting: Mounting
    npd_id: str
    power_parameter: str
    approach_spectral_class_id: str
    departure_spectral_class_id: str
    database: ANPDatabase = field(repr=False, compare=False)

    def npd_curves(self, operation: Operation, metric: Metric = "SEL") -> ANPNPDCurves:
        """NPD curves for this aircraft (see :meth:`ANPDatabase.npd_curves`).

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :param metric: One of ``"SEL"`` or ``"LAmax"``.
        :raises ValueError: for an ``operation`` or ``metric`` other than those
            listed (the spelling as written, ``"departure"`` and not
            ``"Departure"``).
        :raises TypeError: if ``operation`` or ``metric`` is not a text.
        """
        return self.database.npd_curves(self.aircraft_id, operation, metric)

    def spectral_class(self, operation: Operation) -> SpectralClass:
        """Spectral class of this aircraft's NPD for an operation.

        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :return: The :class:`SpectralClass` the ANP database assigns.
        :raises KeyError: if the database carries no such class.
        :raises TypeError: if ``operation`` is not a text.
        """
        op = _operation_code(operation)
        class_id = (
            self.departure_spectral_class_id
            if op == _DEPARTURE
            else self.approach_spectral_class_id
        )
        return self.database.spectral_class(class_id)

    def revised_npd_curves(
        self,
        operation: Operation,
        metric: Metric = "SEL",
        *,
        temperature_c: float,
        relative_humidity_percent: float,
        static_pressure_kpa: float = _STANDARD_PRESSURE_KPA,
        absorption: Absorption = "arp5534",
    ) -> RevisedNPDCurves:
        """NPD curves for another atmosphere (see :meth:`ANPDatabase.revised_npd_curves`).

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :param metric: One of ``"SEL"`` or ``"LAmax"``.
        :param absorption: One of ``"arp5534"`` or ``"arp866a"``.
        :raises ValueError: for an ``operation``, ``metric`` or ``absorption``
            other than those listed (the spelling as written).
        :raises TypeError: if ``operation``, ``absorption`` or ``metric`` is not a text.
        """
        return self.database.revised_npd_curves(
            self.aircraft_id,
            operation,
            metric,
            temperature_c=temperature_c,
            relative_humidity_percent=relative_humidity_percent,
            static_pressure_kpa=static_pressure_kpa,
            absorption=absorption,
        )

    def profile(
        self,
        operation: Operation,
        stage_length: int = 1,
        *,
        profile_id: str | None = None,
    ) -> ANPProfile:
        """Fixed-point profile (see :meth:`ANPDatabase.profile`).

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :raises ValueError: for an ``operation`` other than the four listed
            (the spelling as written, ``"arrival"`` and not ``"ARRIVAL"``).
        :raises TypeError: if ``operation`` is not a text.
        """
        return self.database.profile(
            self.aircraft_id, operation, stage_length, profile_id=profile_id
        )

    def event_level(
        self,
        observer: NumericArrayLike,
        operation: Operation,
        *,
        aerodrome: Aerodrome | None = None,
        stage_length: int | str = 1,
        metric: EventMetric = "exposure",
        temperature_c: float | None = None,
        static_pressure_kpa: float | None = None,
        relative_humidity_percent: float | None = None,
        absorption: Absorption = "arp5534",
    ) -> FlyoverResult:
        """Single-event level at a receiver (see :meth:`ANPDatabase.event_level`).

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :param metric: One of ``"exposure"`` or ``"maximum"``.
        :param absorption: One of ``"arp5534"`` or ``"arp866a"``.
        :raises ValueError: for an ``operation``, ``metric`` or ``absorption``
            other than those listed (the spelling as written).
        :raises TypeError: if ``operation``, ``metric`` or ``absorption`` is not
            a text.
        :warns AirportNoiseWarning: as :meth:`ANPDatabase.event_level` does.
        """
        return self.database.event_level(
            self.aircraft_id,
            observer,
            operation,
            aerodrome=aerodrome,
            stage_length=stage_length,
            metric=metric,
            temperature_c=temperature_c,
            static_pressure_kpa=static_pressure_kpa,
            relative_humidity_percent=relative_humidity_percent,
            absorption=absorption,
        )

    def noise_contour(
        self,
        operation: Operation,
        *,
        x: NumericArrayLike,
        y: NumericArrayLike,
        aerodrome: Aerodrome | None = None,
        stage_length: int | str = 1,
        metric: EventMetric = "exposure",
        temperature_c: float | None = None,
        static_pressure_kpa: float | None = None,
        relative_humidity_percent: float | None = None,
        absorption: Absorption = "arp5534",
    ) -> NoiseContourResult:
        """Single-event ground contour (see :meth:`ANPDatabase.noise_contour`).

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :param metric: One of ``"exposure"`` or ``"maximum"``.
        :param absorption: One of ``"arp5534"`` or ``"arp866a"``.
        :raises ValueError: for an ``operation``, ``metric`` or ``absorption``
            other than those listed (the spelling as written).
        :raises TypeError: if ``operation``, ``metric`` or ``absorption`` is not
            a text.
        :warns AirportNoiseWarning: as :meth:`ANPDatabase.noise_contour` does.
        """
        return self.database.noise_contour(
            self.aircraft_id,
            operation,
            x=x,
            y=y,
            aerodrome=aerodrome,
            stage_length=stage_length,
            metric=metric,
            temperature_c=temperature_c,
            static_pressure_kpa=static_pressure_kpa,
            relative_humidity_percent=relative_humidity_percent,
            absorption=absorption,
        )


@dataclass(frozen=True)
class _PerformanceTables:
    """The five ANP tables the Doc 29 Appendix B model reads, parsed.

    Kept apart from the NPD and fixed-point tables because they are optional:
    an export that carries only NPD curves and trajectories is a complete
    database for the fixed-point bridge, and only a procedural-step profile
    needs these. Each field is keyed by aircraft identifier so one lookup
    gathers everything one aeroplane needs.
    """

    jet: dict[str, dict[str, JetEngineCoefficients]] = field(default_factory=dict)
    propeller: dict[str, dict[str, PropellerEngineCoefficients]] = field(
        default_factory=dict
    )
    aerodynamic: dict[str, dict[tuple[str, str], AerodynamicCoefficients]] = field(
        default_factory=dict
    )
    weights: dict[tuple[str, str], float] = field(default_factory=dict)
    departure_steps: dict[tuple[str, str, str], tuple[DepartureStep, ...]] = field(
        default_factory=dict
    )
    approach_steps: dict[tuple[str, str], tuple[ApproachStep, ...]] = field(
        default_factory=dict
    )


class ANPDatabase:
    """A parsed ANP database (aircraft metadata, NPD curves and default profiles).

    Build one with :func:`load_anp_database`. NPD curves are available for every
    aircraft; default profiles are available for aircraft that have a fixed-point
    trajectory in the database, and procedural-step profiles for those whose
    coefficient and step tables the export carries.
    """

    def __init__(
        self,
        aircraft: Mapping[str, Mapping[str, str]],
        npd: Mapping[
            tuple[str, str, str], tuple[NDArray[np.float64], NDArray[np.float64]]
        ],
        distances_m: NumericArrayLike,
        profiles: Mapping[tuple[str, str, str, int], NDArray[np.float64]],
        spectral_classes: Mapping[str, SpectralClass] | None = None,
    ) -> None:
        self._aircraft = dict(aircraft)
        # The curves and paths handed out later are read-only copies of the
        # database's own, so editing the arrays a database was built from
        # moves nothing it returns.
        self._npd = {
            key: (
                read_only_copy(powers, name="npd", owner=self),
                read_only_copy(levels, name="npd", owner=self),
            )
            for key, (powers, levels) in npd.items()
        }
        self._distances = read_only_copy(distances_m, name="distances_m", owner=self)
        self._profiles = {
            key: read_only_copy(path, name="profiles", owner=self)
            for key, path in profiles.items()
        }
        # Only an export carries the performance tables, and only
        # load_anp_database reads one (through _from_export); a database built
        # here flies fixed-point profiles and refuses a procedural one.
        self._performance = _PerformanceTables()
        self._spectral_classes = dict(spectral_classes or {})

    @classmethod
    def _from_export(
        cls,
        aircraft: Mapping[str, Mapping[str, str]],
        npd: Mapping[
            tuple[str, str, str], tuple[NDArray[np.float64], NDArray[np.float64]]
        ],
        distances_m: NDArray[np.float64],
        profiles: Mapping[tuple[str, str, str, int], NDArray[np.float64]],
        *,
        performance: _PerformanceTables,
        spectral_classes: Mapping[str, SpectralClass] | None = None,
    ) -> ANPDatabase:
        """A database holding the performance tables an ANP export carries.

        The tables are the parser's own record, not something a caller builds,
        so they enter here rather than through the public constructor.
        """
        database = cls(aircraft, npd, distances_m, profiles, spectral_classes)
        database._performance = performance
        return database

    @property
    def aircraft_ids(self) -> list[str]:
        """Sorted list of aircraft identifiers in the database."""
        return sorted(self._aircraft)

    def aircraft(self, aircraft_id: str) -> ANPAircraft:
        """The :class:`ANPAircraft` for an identifier.

        :raises KeyError: If the identifier is not in the database.
        :raises ValueError: If its row names no engine mounting: the
            ``Lateral Directivity Identifier`` is blank, unknown or a column
            the table does not have.
        """
        if aircraft_id not in self._aircraft:
            msg = (
                f"aircraft {aircraft_id!r} not in this ANP database "
                f"(available: {self.aircraft_ids})."
            )
            raise KeyError(msg)
        m = self._aircraft[aircraft_id]
        return ANPAircraft(
            aircraft_id=aircraft_id,
            description=m.get("Description", ""),
            engine_type=m.get("Engine Type", ""),
            n_engines=int(float(m.get(_COL_ENGINES, "0") or 0)),
            weight_class=m.get("Weight Class", ""),
            mounting=_mounting(m),
            npd_id=m.get("NPD_ID", ""),
            power_parameter=m.get(_COL_POWER_PARAMETER, ""),
            approach_spectral_class_id=_spectral_class_id(m, _ARRIVAL),
            departure_spectral_class_id=_spectral_class_id(m, _DEPARTURE),
            database=self,
        )

    @property
    def spectral_class_ids(self) -> list[str]:
        """Sorted list of the spectral class identifiers in the database."""
        return sorted(self._spectral_classes)

    def spectral_class(self, class_id: int | str) -> SpectralClass:
        """One spectral class of the database (ECAC Doc 29 Vol. 2 G4.3).

        :param class_id: Spectral class identifier, as a number or as the
            table writes it (``103`` or ``"103"``).
        :return: A :class:`SpectralClass`.
        :raises KeyError: if the export carries no such class, or no
            spectral-class table at all.
        """
        key = str(class_id).strip()
        if key not in self._spectral_classes:
            available = (
                str(self.spectral_class_ids)
                if self._spectral_classes
                else "none, the export has no spectral-class table"
            )
            msg = (
                f"spectral class {key!r} not in this ANP database "
                f"(available: {available})."
            )
            raise KeyError(msg)
        return self._spectral_classes[key]

    def revised_npd_curves(
        self,
        aircraft_id: str,
        operation: Operation,
        metric: Metric = "SEL",
        *,
        temperature_c: float,
        relative_humidity_percent: float,
        static_pressure_kpa: float = _STANDARD_PRESSURE_KPA,
        absorption: Absorption = "arp5534",
    ) -> RevisedNPDCurves:
        """NPD curves recalculated for another atmosphere (Doc 29 Vol. 2 Appendix D).

        The curves of :meth:`npd_curves` revised by the increment of the
        aircraft's own spectral class for the operation, as
        :func:`~phonometry.aircraft.npd_atmosphere.revise_npd_curves` computes
        it.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param metric: ``"SEL"`` (default) or ``"LAmax"``.
        :param temperature_c: Air temperature, in degrees Celsius.
        :param relative_humidity_percent: Relative humidity, in percent.
        :param static_pressure_kpa: Air pressure, in kPa (default 101.325).
        :param absorption: ``"arp5534"`` (default) or ``"arp866a"``.
        :return: A :class:`~phonometry.aircraft.npd_atmosphere.RevisedNPDCurves`.
        :raises KeyError: if the aircraft, its NPD data or its spectral class is
            missing.
        :raises ValueError: for an unknown metric, operation or absorption route.
        :raises TypeError: if ``operation``, ``absorption`` or ``metric`` is not a text.
        """
        from .npd_atmosphere import revise_npd_curves

        curves = self.npd_curves(aircraft_id, operation, metric)
        return revise_npd_curves(
            curves,
            # From the row and not from the ANPAircraft, which needs an engine
            # mounting that Appendix D does not read.
            self.spectral_class(
                _spectral_class_id(
                    self._aircraft[aircraft_id], _operation_code(operation)
                )
            ),
            temperature_c=temperature_c,
            relative_humidity_percent=relative_humidity_percent,
            static_pressure_kpa=static_pressure_kpa,
            absorption=absorption,
        )

    def npd_curves(
        self, aircraft_id: str, operation: Operation, metric: Metric = "SEL"
    ) -> ANPNPDCurves:
        """NPD curves for an aircraft, operation and noise metric.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param metric: ``"SEL"`` (default) or ``"LAmax"``.
        :return: An :class:`ANPNPDCurves`.
        :raises KeyError: If the aircraft has no NPD data for the request.
        :raises ValueError: If the metric or operation is unknown.
        :raises TypeError: if ``operation`` or ``metric`` is not a text.
        """
        require_choice(metric, "metric", _METRICS)
        op = _operation_code(operation)
        m = self._aircraft.get(aircraft_id)
        if m is None:
            msg = f"aircraft {aircraft_id!r} not in this ANP database."
            raise KeyError(msg)
        npd_id = m.get("NPD_ID", "")
        key = (npd_id, metric, op)
        if key not in self._npd:
            msg = (
                f"no {metric} NPD data for aircraft {aircraft_id!r} "
                f"(NPD_ID {npd_id!r}), operation {op!r}."
            )
            raise KeyError(msg)
        powers, levels = self._npd[key]
        return ANPNPDCurves(
            aircraft_id=aircraft_id,
            npd_id=npd_id,
            metric=metric,
            operation=op,
            power_parameter=m.get(_COL_POWER_PARAMETER, ""),
            powers=powers,
            distances_m=self._distances,
            levels=levels,
        )

    def profile(
        self,
        aircraft_id: str,
        operation: Operation,
        stage_length: int | str = 1,
        *,
        profile_id: str | None = None,
    ) -> ANPProfile:
        """Fixed-point trajectory for an aircraft, operation and stage length.

        Aircraft may ship several fixed-point profiles for the same operation
        and stage length (e.g. weight variants). With ``profile_id=None`` the
        ``"DEFAULT"`` profile is selected when present; otherwise the single
        available profile is used, and an ambiguous request (several profiles,
        none named ``"DEFAULT"``) raises listing the identifiers.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param stage_length: ANP stage length (default 1).
        :param profile_id: Optional ANP profile identifier (e.g. ``"DEFAULT"``,
            ``"3000LB"``); ``None`` (default) selects as described above.
        :return: An :class:`ANPProfile` (a Doc 29 flight path with ground-roll masks).
        :raises KeyError: If the aircraft is unknown, has no fixed-point profile
            for the request, or ``profile_id`` is not among the available ones.
        :raises ValueError: If ``profile_id`` is ``None`` and several profiles
            exist with none of them named ``"DEFAULT"``.
        :raises TypeError: if ``operation`` is not a text.
        """
        if aircraft_id not in self._aircraft:
            msg = (
                f"aircraft {aircraft_id!r} not in this ANP database "
                f"(available: {self.aircraft_ids})."
            )
            raise KeyError(msg)
        op = _operation_code(operation)
        # Normalised first and outside the guard below, so a number between the
        # bins is refused as that, with its own message, rather than swept into
        # the one for a non-numeric label.
        label = _stage_label(stage_length)
        try:
            stage = int(label)
        except ValueError:
            # The fixed-point table is keyed by the numbered bins alone; "M" is
            # a procedural-step label. Left to int() this arrives as a bare
            # ValueError quoting a string and naming neither the argument nor
            # the way in.
            msg = (
                f"'stage_length' {stage_length!r} names no fixed-point bin for "
                f"aircraft {aircraft_id!r}: the fixed-point table is keyed by "
                "the numbered trip-distance bins, and a maximum-weight "
                "procedure is flown with flight_profile() instead, which needs "
                "an aerodrome."
            )
            raise ValueError(msg) from None
        ids = sorted(
            pid
            for (a, o, pid, sl) in self._profiles
            if a == aircraft_id and o == op and sl == stage
        )
        if not ids:
            avail = sorted(
                {
                    sl
                    for (a, o, _pid, sl) in self._profiles
                    if a == aircraft_id and o == op
                }
            )
            msg = (
                f"no fixed-point profile for aircraft {aircraft_id!r}, operation "
                f"{op!r}, stage length {stage_length} (available stage lengths: "
                f"{avail}). An aircraft with only procedural-step profiles is "
                f"flown with flight_profile() instead, which needs an aerodrome."
            )
            raise KeyError(msg)
        if profile_id is not None:
            pid = str(profile_id)
            if pid not in ids:
                msg = (
                    f"no fixed-point profile {pid!r} for aircraft "
                    f"{aircraft_id!r}, operation {op!r}, stage length "
                    f"{stage_length} (available profiles: {ids})."
                )
                raise KeyError(msg)
        elif _DEFAULT_PROFILE_ID in ids:
            pid = _DEFAULT_PROFILE_ID
        elif len(ids) == 1:
            pid = ids[0]
        else:
            msg = (
                f"aircraft {aircraft_id!r}, operation {op!r}, stage length "
                f"{stage_length} has several fixed-point profiles and none is "
                f"{_DEFAULT_PROFILE_ID!r}: {ids}. Pass profile_id= to choose one."
            )
            raise ValueError(msg)
        path = self._profiles[(aircraft_id, op, pid, stage)]
        # Ground-roll segments run along the runway: both endpoints at field
        # elevation. Tabulated ground points sit at exactly 0 m and the lowest
        # airborne point is above 150 m, so a 1 m threshold separates them.
        on_ground = np.abs(path[:, 2]) <= _GROUND_ALTITUDE_M
        seg_zero = on_ground[:-1] & on_ground[1:]
        ground_roll = seg_zero & (op == _DEPARTURE)
        landing_roll = seg_zero & (op == _ARRIVAL)
        return ANPProfile(
            aircraft_id=aircraft_id,
            operation=op,
            profile_id=pid,
            stage_length=stage,
            path=path,
            ground_roll=ground_roll,
            landing_roll=landing_roll,
        )

    def performance_aircraft(self, aircraft_id: str) -> PerformanceAircraft:
        """The aeroplane's ECAC Doc 29 Vol. 2 Appendix B coefficient set.

        Gathers the engine, aerodynamic and weight tables into the
        :class:`~phonometry.aircraft.flight_performance.PerformanceAircraft` the
        performance model takes. The engine count, the maximum sea-level static
        thrust and the maximum landing weight come from the aircraft table; the
        approach weight follows from the last of those as Doc 29 defines it.
        The take-off weights are the default ones of every stage length and the
        maximum take-off weight.

        :param aircraft_id: ANP aircraft identifier.
        :return: A
            :class:`~phonometry.aircraft.flight_performance.PerformanceAircraft`.
        :raises KeyError: If the aircraft is not in the database.
        :raises ValueError: If the export carries no performance tables at all,
            which is the case for an NPD-only export.
        """
        meta = self._aircraft.get(aircraft_id)
        if meta is None:
            msg = (
                f"aircraft {aircraft_id!r} not in this ANP database "
                f"(available: {self.aircraft_ids})."
            )
            raise KeyError(msg)
        tables = self._performance
        if not tables.aerodynamic:
            msg = (
                "this ANP export carries no performance tables (the "
                "aerodynamic, engine-coefficient and procedural-step CSVs), so "
                "no procedure can be flown from it. Load the bundled database, "
                "or point load_anp_database() at a full export."
            )
            raise ValueError(msg)
        return PerformanceAircraft(
            aircraft_id=aircraft_id,
            n_engines=int(float(meta.get(_COL_ENGINES, "0") or 0)),
            max_static_thrust_lb=float(meta.get(_COL_MAX_THRUST, "0") or 0.0),
            max_landing_weight_lb=float(
                meta.get("Max Gross Landing Weight (lb)", "0") or 0.0
            ),
            jet_coefficients=tables.jet.get(aircraft_id, {}),
            propeller_coefficients=tables.propeller.get(aircraft_id, {}),
            aerodynamic_coefficients=tables.aerodynamic.get(aircraft_id, {}),
            takeoff_weights_lb=self._takeoff_weights_lb(aircraft_id),
        )

    def _takeoff_weights_lb(self, aircraft_id: str) -> tuple[float, ...]:
        """Take-off weights the tables give an aircraft, lb, lightest first.

        The default weight of every stage length and the maximum gross take-off
        weight, which five aircraft have a default weight above. A cell the
        export leaves blank gives none.
        """
        given = {
            weight
            for (acft, _stage), weight in self._performance.weights.items()
            if acft == aircraft_id
        }
        given.add(float(self._aircraft[aircraft_id].get(_COL_MAX_TAKEOFF, "0") or 0.0))
        return tuple(sorted(weight for weight in given if weight > 0.0))

    def procedural_steps(
        self,
        aircraft_id: str,
        operation: Operation,
        stage_length: int | str = 1,
        *,
        profile_id: str | None = None,
    ) -> tuple[DepartureStep, ...] | tuple[ApproachStep, ...]:
        """The published procedure for an aircraft, as procedural steps.

        The rows of the ANP departure or approach procedural-step table, in step
        order, as the types
        :mod:`~phonometry.aircraft.flight_performance` flies. Approach
        procedures are not tabulated per stage length, so ``stage_length`` is
        read only for a departure.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param stage_length: ANP stage length (default 1), departures only.
        :param profile_id: Optional ANP profile identifier; ``None`` (default)
            selects ``"DEFAULT"`` when present, or the single available one.
        :return: The steps, in order.
        :raises KeyError: If the aircraft has no procedural-step profile for the
            request, or ``profile_id`` is not among the available ones.
        :raises ValueError: If ``profile_id`` is ``None`` and several profiles
            exist with none of them named ``"DEFAULT"``, or for an ``operation``
            other than the four listed.
        :raises TypeError: if ``operation`` is not a text.
        """
        return self._selected_procedural_steps(
            aircraft_id, operation, stage_length, profile_id=profile_id
        )[1]

    def _selected_procedural_steps(
        self,
        aircraft_id: str,
        operation: str,
        stage_length: int | str,
        *,
        profile_id: str | None,
    ) -> tuple[str, tuple[DepartureStep, ...] | tuple[ApproachStep, ...]]:
        """:meth:`procedural_steps`, and the identifier the procedure was found under.

        The flown profile is labelled with the procedure it was actually taken
        from, which is not always the one the caller named: ``profile_id=None``
        takes ``"DEFAULT"`` where the export publishes it and the lone profile
        where it publishes exactly one under another name.
        """
        op = _operation_code(operation)
        stage = _stage_label(stage_length)
        keyed: dict[str, tuple[DepartureStep, ...] | tuple[ApproachStep, ...]] = {}
        if op == _DEPARTURE:
            keyed.update(
                (pid, steps)
                for (acft, pid, sl), steps in self._performance.departure_steps.items()
                if acft == aircraft_id and sl == stage
            )
            what = f"departure, stage length {stage_length}"
        else:
            keyed.update(
                (pid, steps)
                for (acft, pid), steps in self._performance.approach_steps.items()
                if acft == aircraft_id
            )
            what = "approach"
        if not keyed:
            msg = f"no procedural-step profile for aircraft {aircraft_id!r}, {what}."
            raise KeyError(msg)
        pid = _select_profile_id(sorted(keyed), profile_id, aircraft_id, what)
        return pid, keyed[pid]

    def flight_profile(
        self,
        aircraft_id: str,
        operation: Operation,
        *,
        aerodrome: Aerodrome,
        stage_length: int | str = 1,
        profile_id: str | None = None,
        weight_lb: float | None = None,
    ) -> FlightProfile:
        """Fly an aircraft's published procedure into a Doc 29 flight profile.

        The ECAC Doc 29 Vol. 2 Appendix B model applied to this aircraft's ANP
        procedural steps: the profile depends on the aerodrome and its weather,
        which is why one has to be given and why the answer is not a table entry.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param aerodrome: The
            :class:`~phonometry.aircraft.flight_performance.Aerodrome` to fly
            from, carrying its elevation, temperature, pressure and headwind.
        :param stage_length: ANP stage length (default 1), which selects the
            take-off weight of a departure.
        :param profile_id: Optional ANP profile identifier.
        :param weight_lb: Weight to fly at, lb. ``None`` (default) takes the
            ANP default weight for the stage length on a departure, and 90 % of
            the maximum landing weight on an arrival, as Doc 29 defines it. In
            pounds: a weight in kilograms flies the aircraft at less than half
            its weight, and is warned about.
        :return: A
            :class:`~phonometry.aircraft.flight_performance.FlightProfile`.
        :raises KeyError: If the aircraft has no procedural-step profile or no
            default weight for the request.
        :raises TypeError: if ``operation`` is not a text.
        :warns FlightProfileWarning: if the weight is outside those the tables
            give the aircraft, from the lightest of its default take-off weights
            and its approach weight to its heaviest take-off weight on a
            departure or its maximum landing weight on an arrival, or the
            aerodrome is above 43 °C or 6 000 ft (ECAC Doc 29 Vol. 2 B1, folio
            B-4).
        """
        op = _operation_code(operation)
        acft = self.performance_aircraft(aircraft_id)
        pid, steps = self._selected_procedural_steps(
            aircraft_id, op, stage_length, profile_id=profile_id
        )
        if op == _ARRIVAL:
            return approach_profile(
                acft,
                cast("Sequence[ApproachStep]", steps),
                aerodrome=aerodrome,
                weight_lb=weight_lb,
                procedure_id=pid,
            )
        weight = weight_lb
        if weight is None:
            key = (aircraft_id, _stage_label(stage_length))
            if key not in self._performance.weights:
                available = sorted(
                    sl
                    for (acft_id, sl) in self._performance.weights
                    if acft_id == aircraft_id
                )
                msg = (
                    f"no default departure weight for aircraft {aircraft_id!r}, "
                    f"stage length {stage_length} (available stage lengths: "
                    f"{available}). Pass weight_lb= to fly another weight."
                )
                raise KeyError(msg)
            weight = self._performance.weights[key]
        return departure_profile(
            acft,
            cast("Sequence[DepartureStep]", steps),
            weight_lb=weight,
            aerodrome=aerodrome,
            procedure_id=pid,
        )

    def _npd_pound(self, aircraft_id: str) -> float | None:
        """One pound of thrust per engine in the power unit of the NPD tables.

        ``None`` where the ``Power Parameter`` does not say: any other than the
        two of ECAC Doc 29 Vol. 2 Table G-1, or a percentage of a maximum
        static thrust the aircraft table leaves out.
        """
        meta = self._aircraft[aircraft_id]
        unit = _spelling(meta.get(_COL_POWER_PARAMETER, ""))
        if unit == _spelling(_CNT_POUNDS):
            return 1.0
        static_thrust_lb = float(meta.get(_COL_MAX_THRUST, "0") or 0.0)
        if unit == _spelling(_CNT_PERCENT) and static_thrust_lb > 0.0:
            return 100.0 / static_thrust_lb
        return None

    def _least_npd_power(self, prof: ANPProfile) -> float | None:
        """The least power the NPD tables are read at along *prof*, in their unit.

        One pound of thrust per engine, which ECAC Doc 29 Vol. 2 (5th ed.)
        section 4.2 resets a negative thrust to; ``None`` where the aircraft
        table does not say what a pound is and the profile needs none.

        :raises ValueError: for a negative power whose unit gives no pound to
            reset it to. Only a fixed-point profile gets here with one, since
            :meth:`procedural_profile` flies no procedure in such a unit.
        """
        pound = self._npd_pound(prof.aircraft_id)
        least = float(np.min(prof.path[:, 3]))
        if pound is not None or least >= 0.0:
            return pound
        meta = self._aircraft[prof.aircraft_id]
        parameter = " ".join(meta.get(_COL_POWER_PARAMETER, "").split())
        msg = (
            f"aircraft {prof.aircraft_id!r}: its fixed-point profile "
            f"{prof.profile_id!r}, operation {prof.operation!r}, has a negative "
            f"power, {least:g}, and its NPD tables are indexed on '{escaped(parameter)}' "
            f"({_cell_place(meta, _COL_POWER_PARAMETER)}). A negative power is "
            "read at one pound of thrust per engine (ECAC Doc 29 Vol. 2, 5th ed., "
            f"section 4.2), so only where that parameter is {_CNT_POUNDS!r}, or "
            f"{_CNT_PERCENT!r} with a positive {_COL_MAX_THRUST!r}. Correct the "
            "cell that is wrong, or the power of the profile."
        )
        raise ValueError(msg)

    def _npd_power_per_lb(self, aircraft_id: str) -> float:
        """NPD power units in one pound of corrected net thrust per engine.

        The ``Power Parameter`` of the aircraft table "indicates which
        noise-related power parameter is used to access the NPD data [...] and
        the associated unit (pounds, percent, other)" (ECAC Doc 29 Vol. 2 G2,
        folio G-3). Pounds are the thrust as the performance model gives it; a
        percentage of the maximum sea-level static thrust is Eq. B-79 (folio
        B-47) solved for it. Anything else is refused, a blank cell included,
        because a power read in the wrong unit lies far outside the table, and
        the lookup extrapolates to it with no more than a warning. Capitals and
        spaces do not count.

        :raises ValueError: for any other power parameter.
        """
        pound = self._npd_pound(aircraft_id)
        if pound is not None:
            return pound
        meta = self._aircraft[aircraft_id]
        parameter = " ".join(meta.get(_COL_POWER_PARAMETER, "").split())
        msg = (
            f"aircraft {aircraft_id!r}: its NPD tables are indexed on '{escaped(parameter)}' "
            f"({_cell_place(meta, _COL_POWER_PARAMETER)}), and a flown procedure "
            f"gives a corrected net thrust, read as {_CNT_POUNDS!r} or as "
            f"{_CNT_PERCENT!r} only. Correct the cell if it means one of the two, "
            "or use the aircraft's fixed-point profile, where it has one."
        )
        raise ValueError(msg)

    def procedural_profile(
        self,
        aircraft_id: str,
        operation: Operation,
        *,
        aerodrome: Aerodrome,
        stage_length: int | str = 1,
        profile_id: str | None = None,
        weight_lb: float | None = None,
    ) -> ANPProfile:
        """A flown procedure as the flight path the Doc 29 noise chain reads.

        :meth:`flight_profile` converted into the same :class:`ANPProfile` the
        fixed-point bridge returns, so an aircraft that publishes procedural
        steps and one that publishes fixed points feed
        :meth:`~ANPDatabase.event_level` and :meth:`~ANPDatabase.noise_contour`
        alike. The units change on the way (Appendix B works in feet, knots and
        pounds; the noise chain in metres and metres per second) and the power
        setting is the corrected net thrust per engine in the unit the
        aircraft's NPD tables are indexed on:
        pounds where its ``Power Parameter`` is ``CNT (lb)``, percent of the
        maximum sea-level static thrust (ECAC Doc 29 Vol. 2 Eq. B-79) where it
        is ``CNT (% of Max Static Thrust)``. Capitals and spaces aside, no
        other spelling is read, since a power in the wrong unit would be
        extrapolated to with no more than a warning.

        The power keeps the sign the performance model gives it, which can be
        negative at idle, or where a step slows the aircraft faster than it
        would slow with no thrust; :meth:`~ANPDatabase.event_level` and
        :meth:`~ANPDatabase.noise_contour` read the NPD tables at one pound per
        engine there.

        Takes the same arguments as :meth:`flight_profile`.

        :param operation: One of ``"departure"``, ``"D"``, ``"arrival"`` or ``"A"``.
        :return: An :class:`ANPProfile`.
        :raises ValueError: for an ``operation`` other than the four listed (the
            spelling as written), for an aircraft whose ``Power Parameter`` is
            blank or neither of those two, and as :meth:`flight_profile` does.
        :raises TypeError: if ``operation`` is not a text.
        :warns FlightProfileWarning: as :meth:`flight_profile` does.
        """
        with advisories_held():
            flown = self.flight_profile(
                aircraft_id,
                operation,
                aerodrome=aerodrome,
                stage_length=stage_length,
                profile_id=profile_id,
                weight_lb=weight_lb,
            )
            power_per_lb = self._npd_power_per_lb(aircraft_id)
        path = np.column_stack(
            (
                flown.distance_ft * _FT_M,
                np.zeros(len(flown.points)),
                flown.altitude_ft * _FT_M,
                flown.corrected_net_thrust_lb * power_per_lb,
                flown.true_airspeed_kt * _KT_MS,
            )
        )
        path.flags.writeable = False  # exposed by reference on ANPProfile
        # A synthesised profile puts its ground points at exactly zero height,
        # so the same threshold the fixed-point bridge uses separates them.
        on_ground = np.abs(path[:, 2]) <= _GROUND_ALTITUDE_M
        seg_zero = on_ground[:-1] & on_ground[1:]
        return ANPProfile(
            aircraft_id=aircraft_id,
            operation=flown.operation,
            profile_id=flown.procedure_id,
            stage_length=_stage_label(stage_length),
            path=path,
            ground_roll=seg_zero & (flown.operation == _DEPARTURE),
            landing_roll=seg_zero & (flown.operation == _ARRIVAL),
        )

    def _doc29_inputs(
        self,
        aircraft_id: str,
        operation: Operation,
        stage_length: int | str,
        aerodrome: Aerodrome | None = None,
        npd_air: _NPDAir | None = None,
    ) -> tuple[
        ANPAircraft,
        ANPProfile,
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        float | None,
    ]:
        """Gather what the chain reads for an aircraft and an operation.

        The aircraft, the profile, the powers, distances, SEL and LAmax of its
        NPD tables, and the least power they are read at: one pound of thrust
        per engine, which ECAC Doc 29 Vol. 2 (5th ed.) section 4.2 resets a
        negative thrust to.

        Without an aerodrome the trajectory is the tabulated one, which is what
        every caller wanted while the fixed points were all this bridge could
        fly. With one it is the published procedure flown at that field, which
        is the only trajectory most of the fleet has.

        With *npd_air* both NPD tables are recalculated for that air by ECAC
        Doc 29 Vol. 2 Appendix D, with the aircraft's spectral class for the
        operation; without it they stay in the SAE AIR-1845 atmosphere the
        database is normalised to.
        """
        acft = self.aircraft(aircraft_id)
        prof = (
            self.profile(aircraft_id, operation, stage_length)
            if aerodrome is None
            else self.procedural_profile(
                aircraft_id, operation, aerodrome=aerodrome, stage_length=stage_length
            )
        )
        sel = self.npd_curves(aircraft_id, operation, "SEL")
        lmax = self.npd_curves(aircraft_id, operation, "LAmax")
        # The Doc 29 chain reads SEL and LAmax on a single (power, distance) grid,
        # so the two metrics must share power settings. They always do in the ANP
        # database; this guards a malformed user-supplied export.
        if not np.array_equal(sel.powers, lmax.powers):
            msg = (
                f"SEL and LAmax NPD power settings differ for aircraft "
                f"{aircraft_id!r}, operation {operation!r}: {sel.powers} vs "
                f"{lmax.powers}."
            )
            raise ValueError(msg)
        pound = self._least_npd_power(prof)
        if npd_air is None:
            return (
                acft,
                prof,
                sel.powers,
                sel.distances_m,
                sel.levels,
                lmax.levels,
                pound,
            )
        from .npd_atmosphere import npd_atmosphere_increment

        increment = npd_atmosphere_increment(
            acft.spectral_class(operation),
            temperature_c=npd_air.atmosphere.temperature_c,
            relative_humidity_percent=npd_air.relative_humidity_percent,
            static_pressure_kpa=npd_air.atmosphere.static_pressure_kpa,
            absorption=npd_air.absorption,
            distances_m=sel.distances_m,
        ).increment_db
        return (
            acft,
            prof,
            sel.powers,
            sel.distances_m,
            sel.levels + increment[None, :],
            lmax.levels + increment[None, :],
            pound,
        )

    def event_level(
        self,
        aircraft_id: str,
        observer: NumericArrayLike,
        operation: Operation,
        *,
        aerodrome: Aerodrome | None = None,
        stage_length: int | str = 1,
        metric: EventMetric = "exposure",
        temperature_c: float | None = None,
        static_pressure_kpa: float | None = None,
        relative_humidity_percent: float | None = None,
        absorption: Absorption = "arp5534",
    ) -> FlyoverResult:
        """Doc 29 single-event level of an ANP aircraft at a receiver.

        Feeds the aircraft's profile and NPD curves into
        :func:`phonometry.aircraft.airport_noise.event_level`. Where the thrust
        along the profile is below one pound per engine, as it is at idle on the
        arrival of many jets, the tables are read at that pound (ECAC Doc 29
        Vol. 2, 5th ed., section 4.2), in the unit they are indexed on.

        :param aircraft_id: ANP aircraft identifier.
        :param observer: Receiver position ``(x, y, z)``, in metres.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param aerodrome: Fly the published procedural steps at this field
            through the Appendix B performance model instead of reading the
            tabulated fixed-point trajectory. Most ANP types publish only
            steps, so for them this is not an alternative but the only way in.
        :param stage_length: ANP stage length (default 1).
        :param metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
        :param temperature_c: Air temperature at the field, in °C, for the
            atmospheric impedance adjustment. Left unset it follows
            *aerodrome*, or the standard atmosphere when there is none.
        :param static_pressure_kpa: Air pressure at the field, in kPa, likewise.
        :param relative_humidity_percent: Relative humidity at the field, in
            percent. Given, the SEL and LAmax NPD curves are recalculated for
            that humidity and the temperature and pressure above by ECAC Doc 29
            Vol. 2 Appendix D, with the aircraft's spectral class for the
            operation; left unset they stay in the SAE AIR-1845 atmosphere the
            database is normalised to.
        :param absorption: The Appendix D absorption route, ``"arp5534"``
            (default) or ``"arp866a"``; read only with a humidity.
        :return: A :class:`~phonometry.aircraft.airport_noise.FlyoverResult`.
        :raises ValueError: for an ``operation``, ``metric`` or ``absorption``
            other than those listed (the spelling as written, ``"departure"``
            and not ``"DEPARTURE"`` or ``"takeoff"``), for a fixed-point
            profile with a negative power where the ``Power Parameter`` of the
            aircraft does not say what one pound of thrust is, and with an
            *aerodrome* as :meth:`procedural_profile` does.
        :raises TypeError: if ``operation``, ``metric`` or ``absorption`` is not
            a text.
            ``relative_humidity_percent`` is refused the same way when it is not one real number.
        :warns AirportNoiseWarning: as
            :func:`~phonometry.aircraft.airport_noise.event_level` does, with the
            aircraft and its power parameter named.
        :warns FlightProfileWarning: with an *aerodrome* above 43 °C or
            6 000 ft, as :meth:`flight_profile` does.
        """
        atmosphere = _impedance_atmosphere(
            aerodrome, temperature_c, static_pressure_kpa
        )
        with advisories_held():
            acft, prof, p, d, sel, lmax, pound = self._doc29_inputs(
                aircraft_id,
                operation,
                stage_length,
                aerodrome,
                _npd_air(atmosphere, relative_humidity_percent, absorption),
            )
            with _npd_table_named(_table_name(aircraft_id, acft.power_parameter)):
                return event_level(
                    prof.path,
                    observer,
                    p,
                    d,
                    sel,
                    lmax,
                    mounting=acft.mounting,
                    metric=metric,
                    atmosphere=atmosphere,
                    segments=FlightSegmentState(
                        ground_roll=prof.ground_roll, landing_roll=prof.landing_roll
                    ),
                    min_power=pound,
                )

    def noise_contour(
        self,
        aircraft_id: str,
        operation: Operation,
        *,
        x: NumericArrayLike,
        y: NumericArrayLike,
        aerodrome: Aerodrome | None = None,
        stage_length: int | str = 1,
        metric: EventMetric = "exposure",
        temperature_c: float | None = None,
        static_pressure_kpa: float | None = None,
        relative_humidity_percent: float | None = None,
        absorption: Absorption = "arp5534",
    ) -> NoiseContourResult:
        """Doc 29 single-event ground contour of an ANP aircraft.

        Feeds the aircraft's profile and NPD curves into
        :func:`phonometry.aircraft.airport_noise.noise_contour`. A negative
        thrust is read as in :meth:`~ANPDatabase.event_level`.

        :param aircraft_id: ANP aircraft identifier.
        :param operation: ``"departure"``/``"D"`` or ``"arrival"``/``"A"``.
        :param x: Grid x coordinates (along-track), in metres.
        :param y: Grid y coordinates (lateral), in metres.
        :param aerodrome: Fly the published procedural steps at this field
            through the Appendix B performance model instead of reading the
            tabulated fixed-point trajectory. Most ANP types publish only
            steps, so for them this is not an alternative but the only way in.
        :param stage_length: ANP stage length (default 1).
        :param metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
        :param temperature_c: Air temperature at the field, in °C, for the
            atmospheric impedance adjustment. Left unset it follows
            *aerodrome*, or the standard atmosphere when there is none.
        :param static_pressure_kpa: Air pressure at the field, in kPa, likewise.
        :param relative_humidity_percent: Relative humidity at the field, in
            percent. Given, the SEL and LAmax NPD curves are recalculated for
            that humidity and the temperature and pressure above by ECAC Doc 29
            Vol. 2 Appendix D, with the aircraft's spectral class for the
            operation; left unset they stay in the SAE AIR-1845 atmosphere the
            database is normalised to.
        :param absorption: The Appendix D absorption route, ``"arp5534"``
            (default) or ``"arp866a"``; read only with a humidity.
        :return: A :class:`~phonometry.aircraft.airport_noise.NoiseContourResult`.
        :raises ValueError: for an ``operation``, ``metric`` or ``absorption``
            other than those listed (the spelling as written, ``"departure"``
            and not ``"DEPARTURE"`` or ``"takeoff"``), for a fixed-point
            profile with a negative power where the ``Power Parameter`` of the
            aircraft does not say what one pound of thrust is, and with an
            *aerodrome* as :meth:`procedural_profile` does.
        :raises TypeError: if ``operation``, ``metric`` or ``absorption`` is not
            a text.
            ``relative_humidity_percent`` is refused the same way when it is not one real number.
        :warns AirportNoiseWarning: as
            :func:`~phonometry.aircraft.airport_noise.noise_contour` does, with the
            aircraft and its power parameter named.
        :warns FlightProfileWarning: with an *aerodrome* above 43 °C or
            6 000 ft, as :meth:`flight_profile` does.
        """
        atmosphere = _impedance_atmosphere(
            aerodrome, temperature_c, static_pressure_kpa
        )
        with advisories_held():
            acft, prof, p, d, sel, lmax, pound = self._doc29_inputs(
                aircraft_id,
                operation,
                stage_length,
                aerodrome,
                _npd_air(atmosphere, relative_humidity_percent, absorption),
            )
            with _npd_table_named(_table_name(aircraft_id, acft.power_parameter)):
                return noise_contour(
                    prof.path,
                    p,
                    d,
                    sel,
                    lmax,
                    x=x,
                    y=y,
                    mounting=acft.mounting,
                    metric=metric,
                    atmosphere=atmosphere,
                    segments=FlightSegmentState(
                        ground_roll=prof.ground_roll, landing_roll=prof.landing_roll
                    ),
                    min_power=pound,
                )


def _impedance_atmosphere(
    aerodrome: Aerodrome | None,
    temperature_c: float | None,
    static_pressure_kpa: float | None,
) -> AerodromeAtmosphere:
    """Conditions for the Doc 29 atmospheric impedance adjustment.

    Appendix B and the impedance adjustment of section 4 read the same weather
    at the same field: there is one air, and asking the caller to describe it
    twice invites a profile flown at 40 degrees C whose levels are corrected
    for 15. So an :class:`~phonometry.aircraft.flight_performance.Aerodrome`
    answers for both unless the caller overrides a value, and with no aerodrome
    the standard atmosphere stands as it always did.

    The pressure the adjustment wants is the one at the field, where the
    aerodrome carries the sea-level QNH, so Eq. B-4's ratio at the elevation is
    what converts between them.
    """
    if aerodrome is None:
        return AerodromeAtmosphere(
            temperature_c=15.0 if temperature_c is None else temperature_c,
            static_pressure_kpa=_STANDARD_PRESSURE_KPA
            if static_pressure_kpa is None
            else static_pressure_kpa,
        )
    at_field_kpa = (
        aerodrome.pressure_ratio(aerodrome.elevation_ft) * _STANDARD_PRESSURE_KPA
    )
    return AerodromeAtmosphere(
        temperature_c=aerodrome.temperature_c
        if temperature_c is None
        else temperature_c,
        static_pressure_kpa=at_field_kpa
        if static_pressure_kpa is None
        else static_pressure_kpa,
    )


class _NPDAir(NamedTuple):
    """The air the Appendix D recalculation of the NPD tables is made for."""

    atmosphere: AerodromeAtmosphere
    relative_humidity_percent: float
    absorption: Absorption


def _npd_air(
    atmosphere: AerodromeAtmosphere,
    relative_humidity_percent: float | None,
    absorption: Absorption,
) -> _NPDAir | None:
    """The Appendix D air, or ``None`` when no humidity asks for one.

    The temperature and pressure are the ones the impedance adjustment reads,
    for the reason :func:`_impedance_atmosphere` gives: there is one air at the
    field, and the humidity completes it rather than describing another. The
    route is checked even when no humidity asks for it, so a misspelt one is
    refused rather than ignored.

    :raises ValueError: for an absorption route Appendix D does not offer.
    """
    from .npd_atmosphere import _ABSORPTION

    route = require_choice(absorption, "absorption", _ABSORPTION)
    if relative_humidity_percent is None:
        return None
    return _NPDAir(
        atmosphere,
        real_number(relative_humidity_percent, "relative_humidity_percent"),
        route,
    )


def _read_tables(path: str | os.PathLike[str] | None) -> dict[str, Traversable]:
    """Return ``{filename: table}`` for the bundled database or a user directory.

    Nothing is read here: :func:`_pick` reads the table it resolves, so a file
    of the directory that names no table is never opened.
    """
    if path is None:
        from importlib.resources import files

        # Read as files, never imported as a namespace package.
        root = files("phonometry.aircraft") / "data" / "anp"
        return {
            entry.name: entry
            for entry in root.iterdir()
            if entry.name.lower().endswith(".csv")
        }
    directory = Path(path)
    # os.fspath, since the repr of an os.PathLike of another library is the
    # object's; escaped and quoted by hand, as repr would escape it again.
    named = escaped(os.fspath(path))
    if not directory.is_dir():
        msg = f"ANP database path '{named}' is not a directory."
        raise NotADirectoryError(msg)
    files_found = sorted(directory.glob("*.csv")) + sorted(directory.glob("*.CSV"))
    if not files_found:
        msg = f"no .csv ANP tables found in '{named}'."
        raise FileNotFoundError(msg)
    return {f.name: f for f in files_found}


def _parse_aircraft(table: _Table) -> dict[str, _Row]:
    """The aircraft table by identifier, its numbers checked as it is read.

    The rows are kept as they are, since :class:`ANPAircraft` reads them when it
    is asked for; the cells of :data:`_AIRCRAFT_NUMBERS` are checked here, so a
    cell that is no finite number, or a number of engines that is left blank
    or is no whole one, is refused at the load with its place. A blank number
    of engines came out of the aircraft as no engine at all; a table without
    the column, which some exports leave out, is still read. The engine mounting
    is checked the same way, and a table without its column is refused by the
    aircraft that is asked for, since its NPD curves need no mounting.
    """
    rows = _rows(table)
    for row in rows:
        for column in _AIRCRAFT_NUMBERS:
            if column == _COL_ENGINES and column in row:
                _whole_cell(row, column)
            else:
                _optional(row, column, absent_is_blank=True)
        if _COL_MOUNTING in row:
            _mounting(row)
    return {row["ACFT_ID"]: row for row in rows}


def _parse_npd(
    table: _Table,
) -> tuple[
    dict[tuple[str, str, str], tuple[NDArray[np.float64], NDArray[np.float64]]],
    NDArray[np.float64],
]:
    """Parse the NPD table into ``{(npd_id, metric, op): (powers, levels)}``."""
    rows = _rows(table)
    if not rows:
        msg = "empty NPD table."
        raise ValueError(msg)
    level_cols = [c for c in rows[0] if c.startswith("L_") and c.endswith("ft")]
    distances = _distances_m(table, rows[0].keys())
    grouped: dict[tuple[str, str, str], list[tuple[float, list[float]]]] = {}
    key: tuple[str, str, str]
    for row in rows:
        metric = row["Noise Metric"]
        if metric not in _METRICS:
            continue
        key = (row["NPD_ID"], metric, row["Op Mode"])
        power = _number(row, "Power Setting")
        levels = [_number(row, c) for c in level_cols]
        grouped.setdefault(key, []).append((power, levels))
    npd: dict[
        tuple[str, str, str], tuple[NDArray[np.float64], NDArray[np.float64]]
    ] = {}
    for key, entries in grouped.items():
        entries.sort(key=lambda e: e[0])
        powers = np.asarray([e[0] for e in entries], dtype=np.float64)
        levels_arr = np.asarray([e[1] for e in entries], dtype=np.float64)
        powers.flags.writeable = False  # exposed by reference on ANPNPDCurves
        levels_arr.flags.writeable = False
        npd[key] = (powers, levels_arr)
    return npd, distances


def _parse_profiles(
    table: _Table,
) -> dict[tuple[str, str, str, int], NDArray[np.float64]]:
    """Parse fixed-point profiles into ``{(acft, op, profile_id, stage): path}``.

    The path is the Doc 29 ``(N, 5)`` array ``x, y, z, power, speed`` in SI units,
    ordered by point number. Each profile is keyed by its full ANP identity
    (aircraft, operation, profile identifier, stage length), so aircraft with
    several fixed-point profiles for the same operation and stage length (e.g.
    weight variants) stay separate. Point numbers must be unique and consecutive
    within each profile; a violation means rows from distinct profiles collided
    (or the CSV is malformed), so it raises instead of silently interleaving.
    """
    rows = _rows(table)
    grouped: dict[tuple[str, str, str, int], list[tuple[int, list[float]]]] = {}
    key: tuple[str, str, str, int]
    for row in rows:
        key = (
            row["ACFT_ID"],
            # Normalised for the same reason as the aerodynamic table: the
            # lookup compares against an already-normalised code, so a row
            # spelling its operation "d" would simply never be found and the
            # aeroplane would report no fixed-point profile at all.
            _file_operation_code(row[_COL_OP_TYPE]),
            row["Profile_ID"],
            _whole_cell(row, _COL_STAGE_LENGTH),
        )
        point = _whole_cell(row, "Point Number")
        x = _number(row, _COL_DISTANCE_FT) * _FT_M
        z = _number(row, "Altitude AFE (ft)") * _FT_M
        speed = _number(row, "TAS (kt)") * _KT_MS
        power = _number(row, "Power Setting")
        grouped.setdefault(key, []).append((point, [x, 0.0, z, power, speed]))
    profiles: dict[tuple[str, str, str, int], NDArray[np.float64]] = {}
    for key, pts in grouped.items():
        pts.sort(key=lambda e: e[0])
        numbers = [p[0] for p in pts]
        if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            acft, op, pid, stage = key
            msg = (
                f"fixed-point profile for aircraft {acft!r}, operation {op!r}, "
                f"profile {pid!r}, stage length {stage} has duplicate or "
                f"non-consecutive point numbers {numbers}; the table is "
                f"malformed."
            )
            raise ValueError(msg)
        path = np.asarray([p[1] for p in pts], dtype=np.float64)
        path.flags.writeable = False  # exposed by reference on ANPProfile
        profiles[key] = path
    return profiles


def _parse_performance(tables: Mapping[str, Traversable]) -> _PerformanceTables:
    """Parse the five performance tables an export carries, skipping any absent.

    These are optional: an export limited to NPD curves and fixed-point
    trajectories is complete for the fixed-point bridge, and the absence is
    reported later, against the procedure that needed them, rather than as a
    load failure that stops an NPD-only export from being read at all.
    """
    out = _PerformanceTables()
    if (table := _optional_table("jet_engine", tables)) is not None:
        _parse_jet_engine_table(_rows(table), out)
    if (table := _optional_table("propeller_engine", tables)) is not None:
        _parse_propeller_engine_table(_rows(table), out)
    if (table := _optional_table("aerodynamic", tables)) is not None:
        _parse_aerodynamic_table(_rows(table), out)
    if (table := _optional_table("weights", tables)) is not None:
        _parse_weights_table(_rows(table), out)
    if (table := _optional_table("departure_procedural", tables)) is not None:
        _parse_departure_step_table(_rows(table), out)
    if (table := _optional_table("approach_procedural", tables)) is not None:
        _parse_approach_step_table(_rows(table), out)
    return out


def _parse_jet_engine_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect the Eq. B-9 thrust polynomial, by aircraft and thrust rating.

    One row per aeroplane and rating, carrying the ``E``, ``F``, ``Ga``, ``Gb``
    and ``H`` that ``CNT = E + F Vc + Ga h + Gb h^2 + H T`` is summed from, and
    in a ``General`` row the ``K1`` and ``K2`` of Eq. B-9a or the ``K3`` and
    ``K4`` of Eq. B-9b. An export may leave the four columns out. A
    turboprop appears here or in the propeller table, never in both, which is
    what lets the thrust lookup choose between B4.1 and B4.2 by presence alone.
    """
    for row in rows:
        k1, k2, k3, k4 = (
            _optional(row, column, absent_is_blank=True)
            for column in ("K1", "K2", "K3", "K4")
        )
        e, f, ga, gb, h = (_number(row, column) for column in _COL_THRUST_POLYNOMIAL)
        try:
            coefficients = JetEngineCoefficients(
                e=e, f=f, ga=ga, gb=gb, h=h, k1=k1, k2=k2, k3=k3, k4=k4
            )
        except ValueError as error:
            msg = f"ANP table '{escaped(row.table)}', line {row.line}: {error}"
            raise ValueError(msg) from error
        out.jet.setdefault(row["ACFT_ID"], {})[row[_COL_THRUST_RATING]] = coefficients


def _parse_propeller_engine_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect the Eq. B-12 propeller pair, by aircraft and thrust rating.

    The efficiency ``eta`` and installed net propulsive power ``Pp`` that
    ``CNT = (326 eta Pp / Vt) / delta`` reads for a piston or turboprop
    aeroplane.
    """
    for row in rows:
        out.propeller.setdefault(row["ACFT_ID"], {})[row[_COL_THRUST_RATING]] = (
            PropellerEngineCoefficients(
                efficiency=_number(row, "Propeller Efficiency"),
                power_hp=_number(row, "Installed Net Propulsive Power (hp)"),
            )
        )


def _parse_aerodynamic_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect each flap configuration's ``R``, ``B`` and speed coefficient.

    Keyed by operation and flap identifier: ``R`` is the drag ratio every force
    balance of Appendix B carries, ``B`` the ground-roll coefficient of
    Eq. B-16, and the speed coefficient is ``C`` of Eq. B-15 on a departure and
    ``D`` of Eq. B-75 on an arrival.
    """
    for row in rows:
        # Normalised on read, not compared raw: the column below is chosen
        # by an exact match while PerformanceAircraft.flap folds case when
        # it looks the row up again, so a table spelling the operation "d"
        # would be stored with the landing coefficient and still be found
        # by a departure. Eq. B-15 would then rotate at the wrong speed
        # with nothing to show for it.
        op = _file_operation_code(row[_COL_OP_TYPE])
        # The take-off speed coefficient C and the landing one D live in
        # separate columns, and a row fills whichever its operation flies.
        speed = _optional(row, "C" if op == _DEPARTURE else "D")
        out.aerodynamic.setdefault(row["ACFT_ID"], {})[(op, row["Flap_ID"])] = (
            AerodynamicCoefficients(
                drag_ratio=_number(row, "R"),
                ground_roll_coefficient=_optional(row, "B"),
                speed_coefficient=speed,
            )
        )


def _parse_weights_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect the departure weight of each aircraft and stage length, lb.

    ``W`` of Eq. B-4, which every thrust balance of Appendix B is corrected
    from, published once per trip-distance bin. An arrival takes no weight from
    here: B7 flies the 90 % of maximum landing weight of folio B-31 instead.
    """
    for row in rows:
        out.weights[(row["ACFT_ID"], _stage_cell(row))] = _number(row, "Weight (lb)")


def _parse_departure_step_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect the departure procedures of B6.1, in step-number order.

    Keyed by aircraft, profile identifier and stage length, since a departure
    procedure is published once per trip-distance bin. Each row carries its own
    step number and the table need not arrive in that order, so the steps are
    sorted on it before the sweep of B6 walks them out from brake release.
    """
    grouped: dict[tuple[str, str, str], list[tuple[int, DepartureStep]]] = {}
    for row in rows:
        dkey = (
            row["ACFT_ID"],
            row["Profile_ID"],
            _stage_cell(row),
        )
        step = DepartureStep(
            step_type=row["Step Type"],
            thrust_rating=row[_COL_THRUST_RATING],
            flap_id=row["Flap_ID"],
            end_altitude_ft=_optional(row, "End Point Altitude (ft)"),
            rate_of_climb_ft_per_min=_optional(row, "Rate Of Climb (ft/min)"),
            end_calibrated_airspeed_kt=_optional(row, "End Point CAS (kt)"),
            energy_share_percent=_optional(row, "Accel Percentage (%)"),
            distance_ft=_optional(row, _COL_DISTANCE_FT, absent_is_blank=True),
        )
        grouped.setdefault(dkey, []).append((_whole_cell(row, "Step Number"), step))
    for dkey, steps in grouped.items():
        steps.sort(key=lambda e: e[0])
        out.departure_steps[dkey] = tuple(step for _n, step in steps)


def _parse_approach_step_table(rows: list[_Row], out: _PerformanceTables) -> None:
    """Collect the approach procedures of B7.1, in step-number order.

    Keyed by aircraft and profile identifier alone, with no stage length: an
    approach is flown at the landing weight of folio B-31 rather than for a trip
    distance. Sorted on the step number for the same reason as the departure
    table, though the sweep of B7 walks the result backwards from touchdown.
    """
    by_profile: dict[tuple[str, str], list[tuple[int, ApproachStep]]] = {}
    for row in rows:
        akey = (row["ACFT_ID"], row["Profile_ID"])
        astep = ApproachStep(
            step_type=row["Step Type"],
            flap_id=row["Flap_ID"],
            start_altitude_ft=_optional(row, "Start Altitude(ft)"),
            start_calibrated_airspeed_kt=_optional(row, "Start CAS (kt)"),
            descent_angle_deg=_optional(row, "Descent Angle (deg)"),
            touchdown_roll_ft=_optional(row, "Touchdown Roll (ft)"),
            distance_ft=_optional(row, _COL_DISTANCE_FT),
            start_thrust_percent=_optional(row, "Start Thrust"),
        )
        by_profile.setdefault(akey, []).append((_whole_cell(row, "Step Number"), astep))
    for akey, asteps in by_profile.items():
        asteps.sort(key=lambda e: e[0])
        out.approach_steps[akey] = tuple(step for _n, step in asteps)


def _spectral_frequencies(table: _Table, header: Iterable[str]) -> NDArray[np.float64]:
    """Band centre frequencies (Hz) parsed from the ``L_<f>Hz`` column headers.

    :raises ValueError: unless they are the 24 one-third-octave bands from
        50 Hz to 10 kHz that G4.3 of Doc 29 Vol. 2 describes.
    """
    found = [
        _header_number(table, c.strip(), c.strip()[2:-2])
        for c in header
        if c.strip().startswith("L_") and c.strip().endswith("Hz")
    ]
    frequencies = np.asarray(found, dtype=np.float64)
    if frequencies.shape != NOY_BANDS_HZ.shape or not np.allclose(
        frequencies, NOY_BANDS_HZ, rtol=0.0, atol=_BAND_MATCH_HZ
    ):
        msg = (
            "spectral-class table must carry the 24 'L_<f>Hz' columns from "
            f"L_50Hz to L_10000Hz; got {found}."
        )
        raise ValueError(msg)
    return frequencies


def _parse_spectral_classes(table: _Table) -> dict[str, SpectralClass]:
    """Parse the spectral-class table into ``{class_id: SpectralClass}``."""
    rows = _rows(table)
    if not rows:
        return {}
    frequencies = _spectral_frequencies(table, rows[0].keys())
    frequencies.flags.writeable = False  # shared by every class
    columns = [c for c in rows[0] if c.startswith("L_") and c.endswith("Hz")]
    out: dict[str, SpectralClass] = {}
    for row in rows:
        levels = np.asarray([_number(row, c) for c in columns], dtype=np.float64)
        levels.flags.writeable = False
        class_id = row["Spectral Class ID"]
        out[class_id] = SpectralClass(
            class_id=class_id,
            operation=_file_operation_code(row[_COL_OP_TYPE]),
            description=row.get("Description", ""),
            frequencies=frequencies,
            levels=levels,
        )
    return out


def _optional_table(name: str, tables: Mapping[str, Traversable]) -> _Table | None:
    """One logical table by filename keyword, or ``None`` when the export omits it.

    Whether the export carries the table is decided by its name alone, and a
    table it carries is read as a required one is: a file of the table's name
    that cannot be read (a link to nothing, a pipe) is refused, never taken for
    a table the export leaves out.

    :raises ValueError: for a keyword two files match, and for what
        :func:`_table_text` refuses.
    :raises FileNotFoundError: for a matching file that is gone when it is read.
    """
    found = _match(name, tables)
    if found is None:
        return None
    return _Table(found, _table_text(tables[found]))


def load_anp_database(path: str | os.PathLike[str] | None = None) -> ANPDatabase:
    """Load an EASA ANP database (aircraft, NPD curves and default profiles).

    :param path: Directory of an ANP CSV export (the ``*Aircraft.csv``,
        ``*NPD_data.csv``, ``*fixed_point_profiles.csv`` tables, plus the
        optional performance tables the procedural-step model reads:
        ``*engine_coefficients.csv``, ``*Aerodynamic_coefficients.csv``,
        ``*weights.csv`` and the two ``*procedural_steps.csv``, and the
        ``*Spectral_classes.csv`` table ECAC Doc 29 Vol. 2 Appendix D reads to
        recalculate the NPD curves for another atmosphere). If ``None``
        (default), loads the full EASA ANP database v2.3 shipped with the
        package (see ``aircraft/data/anp/PROVENANCE.md``).
        Every table is read from a regular file of at most 32 MiB (the copy
        shipped with a package run from inside a zip archive is read as the
        archive holds it), and every number in it is a finite one.
    :return: An :class:`ANPDatabase`.
    :raises FileNotFoundError: If a required table is missing, or the file of
        a table the export carries is gone when it is read (a link to
        nothing).
    :raises NotADirectoryError: If *path* is not a directory.
    :raises ValueError: If two files match one table, a table is a named
        pipe, a device, a socket or a directory rather than a regular file
        (refused before it is opened), holds more than 32 MiB or is not UTF-8
        text, a cell that holds a number is not a finite one (``nan``,
        ``inf``, ``1e999``) or no number at all, or a count (a stage length,
        a point or step number, a number of engines) is not a whole one, or an
        engine mounting (``Lateral Directivity Identifier``) is blank or not one
        of ``Wing``, ``Wing-mounted``, ``Fuselage``, ``Fuselage-mounted`` and
        ``Prop``, whatever the capitals, naming the table, the line and the
        column.
    """
    tables = _read_tables(path)
    aircraft = _parse_aircraft(_pick("aircraft", tables))
    npd, distances = _parse_npd(_pick("npd", tables))
    profiles = _parse_profiles(_pick("fixed_point", tables))
    spectral = _optional_table("spectral", tables)
    return ANPDatabase._from_export(
        aircraft=aircraft,
        npd=npd,
        distances_m=distances,
        profiles=profiles,
        performance=_parse_performance(tables),
        spectral_classes=_parse_spectral_classes(spectral) if spectral else None,
    )
