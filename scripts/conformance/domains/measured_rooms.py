#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured room impulse responses against the values published with them.

The other room rows compare the library with a closed form or with a
synthetic decay whose answer is known. These read real rooms: recordings
other people measured, published with the room parameters they computed from
them, and committed under ``tests/data/rir``. Four collections carry such
values:

* the St. Nicholas Chapel of Aachen Cathedral (Zerwas & Kayku, 2026, DOI
  10.5281/zenodo.23312556), nine positions, read by its authors with IRIS;
  seven are compared for the room parameters and five for the lateral
  fractions, those whose lateral channels are committed;
* the seminar room and the auditorium of the BRAS benchmark (Aspöck et al.,
  2020, DOI 10.14279/depositonce-6726.3), the mean of ten responses of each,
  read with the ITA-Toolbox;
* fourteen responses of seven rooms of the ACE corpus (Eaton et al., 2022, DOI
  10.5281/zenodo.6257551), two of each, read with the authors' own
  implementation of ISO 3382;
* the stage of the Detmold Konzerthaus (Amengual Garí et al., 2020, DOI
  10.5281/zenodo.4116247), the six capsules of one position, read with the
  ITA-Toolbox.

What a row says and what it does not. The published figure is what another
program read from the same recording. It is no value of a standard, and two
programs that follow one clause differ by what the clause leaves open: the
band filter, whether the response is divided before it is filtered, where the
background begins.

No clause says how close two programs must come over one response, so each limit
is a figure a standard gives for something near, taken as the yardstick, and the
rows say which:

* the just noticeable difference of ISO 3382-1:2009, Table A.1 (p. 12). The
  table gives it beside a single number, the mean of the octave bands of 500 Hz
  and 1 kHz (125 Hz to 1 kHz for the lateral fractions), and here it is asked
  of each one-third octave. It has none for C50, which takes that of C80;
* the 5 % of a reverberation time in one-third octaves of ISO 3382-2:2008,
  4.3.4 (p. 5). That is the nominal accuracy the clause assumes of the precision
  method, whose result comes from 12 source and microphone combinations or
  more, and here it is asked of one response, or of the mean the deposit
  prints.

One more thing is taken from a published value and not found by the library:
the start of the sound in the gallery of the chapel. IRIS counted those
positions from an arrival up to 19 ms after the start the library finds, and an
energy ratio counted from another start is another quantity, so they are read
from the start IRIS took (``rir_published.stnicholas_iris_onset``). The rows say
so, and give the count from the start the library finds beside it.

Every cell of the quantities compared, from 100 Hz to 5 kHz, is counted, with
two exceptions stated where they apply: the ACE cells where the authors' own T20
and T30 differ by over 10 %, and the EDT, C80 and Ts of the Detmold sheet, which
are counted beside the decay times and not judged. A row states how many cells
lie within the limit; it names each of the others, with what is known of its
cause, and passes only while the cells named are the ones beyond, so a cell that
leaves the limit fails the row and so does one that enters it unsaid. The share a
row spends is that of the worst cell within, and the label carries how far those
beyond lie.

The nonlinearity and the curvature the St. Nicholas workbooks also publish
have no row, because no clause gives a tolerance for them; the oracle test
compares on which side of the 10 per mil and 10 % of ISO 3382-2:2008, Annex B
each falls. The collections whose licence keeps them out of the repository
have none either, because CI could not run it.

The values, the committed files and the cells named are those of
``tests/rir_published.py``, which the oracle tests read too
(``tests/room/test_rir_*_oracle.py``). For the EDT and the centre time of the
chapel, for BRAS and for Detmold, those tests account for the cells beyond with
the chain of the program written again from its description. The cells beyond of
ACE and of the lateral fractions have no cause established.
"""

from __future__ import annotations

import dataclasses
import functools
import math
import warnings
from typing import TYPE_CHECKING, Literal

import numpy as np
import reference_chains
import rir_published as rir

import phonometry as ph

from ..registry import Basis, Outcome, numeric, register, within
from ..shared import in_threads

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from numpy.typing import NDArray

    from phonometry.room import RoomAcousticsResult

_DOMAIN = "Measured room impulse responses"

_TABLE_A1 = "ISO 3382-1:2009 Table A.1"
_PRECISION = "ISO 3382-2:2008 4.3.4"

_BANDS = "in one-third octaves from 100 Hz to 5 kHz"
_CHAPEL = (
    f"of seven responses of the St. Nicholas Chapel, {_BANDS}, against the values "
    "IRIS read from them, the three of the gallery counted from the start IRIS took"
)
_LATERAL_CHAPEL = (
    f"of five responses of the St. Nicholas Chapel, {_BANDS}, against the values "
    "IRIS read from them, the four of the gallery counted from the start IRIS took"
)
_BRAS = (
    f"of the BRAS seminar room and auditorium, {_BANDS}, mean of ten responses "
    "each, against the mean the ITA-Toolbox read from them"
)
_ACE = (
    f"of fourteen responses of the ACE corpus, {_BANDS} where the authors' own T20 "
    "and T30 agree within 10 %, against the values their program read from them"
)
_DETMOLD = (
    f"of a stage position of the Detmold Konzerthaus, {_BANDS}, mean of six "
    "capsules, against the deposit's sheet, read with the ITA-Toolbox"
)

#: What Table A.1 gives its JND for, and 4.3.4 its 5 %.
_OF_A_MEAN = "for the mean of the 500 Hz and 1 kHz octaves, asked here of each cell"
_OF_A_ROOM = (
    "5 %, the nominal accuracy assumed of the precision method, asked here of each cell"
)

#: The limit of each quantity, as the rows print it, whose value is
#: ``rir_published.JND``, with what the standard gives it for (module
#: docstring).
_LIMITS = {
    "edt": f"5 %, the JND {_OF_A_MEAN}",
    "t20": _OF_A_ROOM,
    "t30": _OF_A_ROOM,
    "c50": f"1 dB, the JND of C80 {_OF_A_MEAN}",
    "c80": f"1 dB, the JND {_OF_A_MEAN}",
    "d50": f"0.05, the JND {_OF_A_MEAN}",
    "ts": f"10 ms, the JND {_OF_A_MEAN}",
    "energy_fraction": (
        "0.05, the JND for the mean of the 125 Hz to 1 kHz octaves, asked here of "
        "each cell"
    ),
}

#: Why a cell of the St. Nicholas Chapel is not read.
_SOUNDS_AGAIN = "sounds again before it meets its background, so there is no point where ISO 3382-1:2009 5.3.3 ends the decay"
_UNDER_45_DB = "stands less than the 45 dB of ISO 3382-1:2009 5.3.2 over its background"

#: One response and what its analysis is told of where its sound starts.
type _Response = tuple[NDArray[np.float64], float, float | None]
#: Bands by position, record or scene.
type _Cells = Mapping[str, tuple[int, ...]]


@dataclasses.dataclass(frozen=True)
class _Named:
    """Cells a row names as lying outside its limit, and why they do."""

    cells: _Cells
    why: str
    #: Whether the library gives no value there, rather than a distant one.
    not_read: bool = False

    @property
    def keys(self) -> set[tuple[str, int]]:
        """The place and the band of each cell."""
        return {(place, band) for place, bands in self.cells.items() for band in bands}

    def text(self) -> str:
        """The cells and the reason, as the row prints them."""
        where = "; ".join(
            f"{place} at {', '.join(str(band) for band in bands)} Hz"
            for place, bands in self.cells.items()
        )
        return f"{'not read' if self.not_read else 'beyond it'}: {where} ({self.why})"


def _room(response: _Response) -> RoomAcousticsResult:
    """The room parameters of one response, per one-third octave."""
    samples, fs, onset = response
    return ph.room.room_parameters(
        samples, fs, limits=rir.LIMITS, fraction=3, onset_time_s=onset
    )


def _rooms(responses: Sequence[_Response]) -> list[RoomAcousticsResult]:
    """The room parameters of several responses, in their order.

    The advisories are kept out of the report: what a band that raises one
    costs is named in the rows, and the oracle tests assert each of them.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ph.room.RoomAcousticsWarning)
        return in_threads(_room, responses)


def _cells_row(
    quantity: str,
    deviations: Mapping[str, NDArray[np.float64]],
    *named: _Named,
    left_out: Collection[tuple[str, int]] = (),
    also: str = "",
) -> Outcome:
    """Judge each cell at one unit of its limit, the ones named apart.

    :param quantity: The key of :data:`_LIMITS` whose limit the row prints.
    :param deviations: Library less published in units of the limit (one just
        noticeable difference, or 5 % of a reverberation time), per place and
        band.
    :param named: The cells named as outside the limit, with their reasons.
    :param left_out: The cells the row does not compare, as its quantity says.
    :param also: What the computed side states of the values no cell compares.
    :return: The outcome: the worst share among the cells within, which passes
        while every cell named lies beyond, or holds no value, as it says.
    """
    cells = {
        (place, band): float(value)
        for place, values in deviations.items()
        for band, value in zip(rir.BANDS, values, strict=True)
        if (place, band) not in left_out
    }
    apart = set().union(*(group.keys for group in named)) if named else set()
    held = {key: value for key, value in cells.items() if key not in apart}
    # A cell with no value ranks over every other, so the row fails on it.
    place, band = max(
        held, key=lambda key: math.inf if math.isnan(held[key]) else abs(held[key])
    )
    worst = abs(held[place, band])
    beyond = [cells[key] for group in named if not group.not_read for key in group.keys]
    unread = [cells[key] for group in named if group.not_read for key in group.keys]
    as_named = all(
        not math.isnan(value) and not within(value, 1.0) for value in beyond
    ) and all(math.isnan(value) for value in unread)
    inside = sum(within(value, 1.0) for value in cells.values())
    computed = [
        f"{inside} of {len(cells)} cells within, the worst of them {worst:.3f} of "
        f"the limit ({place} at {band} Hz)"
    ]
    if beyond:
        sizes = sorted(abs(value) for value in beyond)
        spread = (
            f"{sizes[0]:.2f}"
            if len(sizes) == 1
            else f"{sizes[0]:.2f} to {sizes[-1]:.2f}"
        )
        computed.append(f"{len(beyond)} beyond, at {spread} times it")
    if unread:
        computed.append(f"{len(unread)} not read")
    if also:
        computed.append(also)
    outcome = numeric(
        0.0,
        worst,
        1.0,
        places=3,
        expected_label="; ".join(
            [
                f"{len(held)} of {len(cells)} cells within {_LIMITS[quantity]}",
                *(group.text() for group in named),
            ]
        ),
        computed_label="; ".join(computed),
        cells=len(held),
        share=True,
    )
    return dataclasses.replace(outcome, passed=outcome.passed and as_named)


# ---------------------------------------------------------------------------
# St. Nicholas Chapel
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class _Chapel:
    """The room parameters of the seven positions, from two starts."""

    #: The three of the gallery from the start IRIS took, an arrival later than
    #: the first at two of them; the other four from the start the library finds.
    compared: dict[str, RoomAcousticsResult]
    #: The seven from the start the library finds.
    own_start: dict[str, RoomAcousticsResult]


@functools.cache
def _chapel() -> _Chapel:
    gallery = rir.STNICHOLAS_GALLERY
    found = [(*rir.stnicholas_w(place), None) for place in rir.STNICHOLAS_POSITIONS]
    taken = [
        (*rir.stnicholas_w(place), rir.stnicholas_iris_onset(place))
        for place in gallery
    ]
    results = _rooms([*found, *taken])
    own_start = dict(zip(rir.STNICHOLAS_POSITIONS, results[: len(found)], strict=True))
    from_iris = dict(zip(gallery, results[len(found) :], strict=True))
    return _Chapel(own_start | from_iris, own_start)


def _from_own_start(deviations: Mapping[str, NDArray[np.float64]]) -> str:
    """What a row of the chapel says of the start the library finds."""
    cells = np.concatenate(list(deviations.values())).tolist()
    inside = sum(within(value, 1.0) for value in cells)
    return (
        "with the gallery counted from the start the library finds instead, "
        f"{inside} of {len(cells)}"
    )


def _chapel_row(quantity: str, *named: _Named) -> Outcome:
    def deviations(
        results: Mapping[str, RoomAcousticsResult],
    ) -> dict[str, NDArray[np.float64]]:
        return {
            position: rir.jnds(
                quantity,
                getattr(result, quantity),
                rir.stnicholas_published(position, quantity),
            )
            for position, result in results.items()
        }

    return _cells_row(
        quantity,
        deviations(_chapel().compared),
        *named,
        also=_from_own_start(deviations(_chapel().own_start)),
    )


def _chapel_beyond(quantity: str, why: str) -> _Named:
    return _Named(
        {
            position: quantities[quantity]
            for position, quantities in rir.STNICHOLAS_BEYOND.items()
            if quantity in quantities
        },
        why,
    )


def _chapel_sounds_again() -> _Named:
    return _Named(
        {
            position: tuple(bands)
            for position, bands in rir.STNICHOLAS_SOUNDS_AGAIN.items()
        },
        _SOUNDS_AGAIN,
        not_read=True,
    )


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) EDT with ISO 3382-1:2009 A.2.2",
    f"EDT {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_edt() -> Outcome:
    """The program's EDT, rebuilt, accounts for each of the eight cells."""
    return _chapel_row(
        "edt",
        _chapel_beyond(
            "edt",
            "the delay the program leaves its band filter with, the width of that "
            "band, or both",
        ),
    )


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) T20 with ISO 3382-1:2009 Clause 6",
    f"T20 {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_chapel_t20() -> Outcome:
    return _chapel_row("t20", _chapel_sounds_again())


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) T30 with ISO 3382-1:2009 Clause 6",
    f"T30 {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_chapel_t30() -> Outcome:
    return _chapel_row(
        "t30",
        _chapel_sounds_again(),
        _Named(rir.STNICHOLAS_T30_WITHHELD, _UNDER_45_DB, not_read=True),
    )


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) C50 with ISO 3382-1:2009 Annex A (informative) Eq. (A.10)",
    f"C50 {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_c50() -> Outcome:
    return _chapel_row("c50")


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) C80 with ISO 3382-1:2009 Annex A (informative) Eq. (A.10)",
    f"C80 {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_c80() -> Outcome:
    return _chapel_row("c80")


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) D50 with ISO 3382-1:2009 Annex A (informative) Eq. (A.11)",
    f"D50 {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_d50() -> Outcome:
    return _chapel_row("d50")


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) Ts with ISO 3382-1:2009 Annex A (informative) Eq. (A.13)",
    f"Centre time {_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_ts() -> Outcome:
    """The published centre time holds a filter delay the library's does not.

    ISO 3382-1:2009, A.3.4 notes that "filters create signal delays". That of
    the program is 31.0 ms in the 100 Hz one-third octave and 3.1 ms at 1 kHz;
    with it and the shape of the program's band added, the library's value is
    within the JND in every cell, which the oracle test asserts.
    """
    return _chapel_row(
        "ts",
        _chapel_beyond(
            "ts",
            "all shorter here: the published value holds the delay of the program's "
            "band filter, 31 ms at 100 Hz, and its band is wider",
        ),
    )


def _lateral_inputs(
    position: str, *, own_start: bool
) -> tuple[NDArray[np.float64], NDArray[np.float64], float, float | None]:
    """The pressure and the figure-of-eight record of a position, and its start.

    ``S1-Do_R1`` faces its source, so its figure-of-eight is the Y channel and
    its start the one the library finds. In the gallery it is steered out of X
    and Y, with its null where the first millisecond arrives from
    (ISO 3382-1:2009, A.2.4 points the null at the source), and both are
    counted from the start IRIS took or, with ``own_start``, from the one the
    library finds, the first sample within 20 dB of the maximum. The fractions
    end 80 ms after the start, so the ten seconds of ``S1-Do_R1`` are read over
    the first; the gallery channels are committed over their first half.
    """
    if position == "S1-Do_R1":
        w, fs = rir.stnicholas_w(position)
        lateral, _ = rir.read("stnicholas/S1-Do_R1_Y.wav")
        stop = round(_LATERAL_READ_S * fs)
        # FuMa B-format records W 3 dB down.
        return math.sqrt(2.0) * w[:stop], lateral[:stop], fs, None
    pressure, x, y, fs = rir.stnicholas_b_format(position)
    onset = None if own_start else rir.stnicholas_iris_onset(position)
    first = reference_chains.onset(pressure) if onset is None else round(onset * fs)
    null = rir.stnicholas_direction(position, first)
    return pressure, math.cos(null) * y - math.sin(null) * x, fs, onset


def _lateral_fraction(
    weighting: Literal["squared", "cosine"], position: str, *, own_start: bool = False
) -> NDArray[np.float64]:
    """A lateral energy fraction of one position, per one-third octave."""
    pressure, lateral, fs, onset = _lateral_inputs(position, own_start=own_start)
    result = ph.room.early_lateral_energy_fraction(
        pressure,
        lateral,
        fs,
        weighting=weighting,
        limits=rir.LIMITS,
        fraction=3,
        onset_time_s=onset,
    )
    return np.asarray(result.energy_fraction, dtype=np.float64)


def _chapel_lateral(
    group: Literal["LF", "LFC"], weighting: Literal["squared", "cosine"]
) -> Outcome:
    """A lateral fraction of the five positions whose channels are committed.

    Under 250 Hz the 75 ms the fraction is counted over hold a product of
    bandwidth and time under 4. That does not account for the cells beyond:
    most of the cells of those bands lie within, and the 4 is what the NOTE to
    ISO 3382-2:2008, 7.3 (p. 8) asks of a very short reverberation time, not of
    an energy fraction. The rows give both counts and no cause.
    """
    positions = ("S1-Do_R1", *rir.STNICHOLAS_B_FORMAT)
    published = {
        position: rir.stnicholas_published(position, group) for position in positions
    }
    compared = {
        position: rir.jnds(
            "energy_fraction", _lateral_fraction(weighting, position), values
        )
        for position, values in published.items()
    }
    own_start = compared | {
        position: rir.jnds(
            "energy_fraction",
            _lateral_fraction(weighting, position, own_start=True),
            published[position],
        )
        for position in rir.STNICHOLAS_B_FORMAT
    }
    low = [
        value
        for values in compared.values()
        for band, value in zip(rir.BANDS, values.tolist(), strict=True)
        if band < _LATERAL_RESOLVED_HZ
    ]
    return _cells_row(
        "energy_fraction",
        compared,
        _Named(
            {
                position: groups[group]
                for position, groups in rir.STNICHOLAS_LATERAL_BEYOND.items()
            },
            f"cause not established; under {_LATERAL_RESOLVED_HZ} Hz the bandwidth "
            "times the 75 ms counted is under 4, but "
            f"{sum(within(value, 1.0) for value in low)} of the {len(low)} cells "
            "there are within",
        ),
        also=_from_own_start(own_start),
    )


#: The part of ``S1-Do_R1`` its lateral fractions are read over, s: the values
#: are those of the whole record, at a tenth of its cost.
_LATERAL_READ_S = 1.0

#: The lowest one-third octave whose bandwidth, 0.23 of its centre
#: (ISO 3382-1:2009, 7.1), times the 75 ms of the lateral fraction is over 4.
_LATERAL_RESOLVED_HZ = 250


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) LF with ISO 3382-1:2009 Annex A (informative) Eq. (A.14)",
    f"Early lateral energy fraction {_LATERAL_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_lf() -> Outcome:
    return _chapel_lateral("LF", "squared")


@register(
    _DOMAIN,
    "Zerwas & Kayku (2026) LFC with ISO 3382-1:2009 Annex A (informative) Eq. (A.15)",
    f"Cosine-weighted lateral energy fraction {_LATERAL_CHAPEL}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_chapel_lfc() -> Outcome:
    return _chapel_lateral("LFC", "cosine")


# ---------------------------------------------------------------------------
# BRAS
# ---------------------------------------------------------------------------


@functools.cache
def _bras() -> dict[str, list[RoomAcousticsResult]]:
    """The room parameters of the ten responses of each committed scene."""
    inputs = [
        (*rir.bras_response(scene, source, mp), None)
        for scene in rir.BRAS_COMMITTED
        for source, mp in rir.BRAS_POSITIONS
    ]
    results = _rooms(inputs)
    each = len(rir.BRAS_POSITIONS)
    return {
        scene: results[each * i : each * (i + 1)]
        for i, scene in enumerate(rir.BRAS_COMMITTED)
    }


def _bras_row(parameter: Literal["EDT", "T20", "C80", "D50"], why: str = "") -> Outcome:
    """The mean of the ten responses of each scene, as the deposit takes it."""
    quantity = parameter.lower()
    deviations, fewer = {}, []
    for scene, results in _bras().items():
        values = np.array([getattr(result, quantity) for result in results])
        given = np.count_nonzero(np.isfinite(values), axis=0)
        fewer += [
            f"{scene} at {band} Hz is the mean of the {count} responses that give it"
            for band, count in zip(rir.BANDS, given.tolist(), strict=True)
            if count < len(results)
        ]
        deviations[scene] = rir.jnds(
            quantity, np.nanmean(values, axis=0), rir.bras_published(scene, parameter)
        )
    beyond = {
        scene: rir.BRAS_BEYOND[scene][quantity]
        for scene in deviations
        if quantity in rir.BRAS_BEYOND[scene]
    }
    named = [_Named(beyond, why)] if beyond else []
    return _cells_row(quantity, deviations, *named, also="; ".join(fewer))


#: Why the energy ratios and the EDT of BRAS part from the library's.
_FILTERED_FIRST = (
    "the program filters the response before it divides it, where "
    "ISO 3382-1:2009 A.3.4 divides it first"
)


@register(
    _DOMAIN,
    "Aspöck et al. (2020) EDT with ISO 3382-1:2009 A.2.2",
    f"EDT {_BRAS}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_bras_edt() -> Outcome:
    return _bras_row("EDT", _FILTERED_FIRST)


@register(
    _DOMAIN,
    "Aspöck et al. (2020) T20 with ISO 3382-1:2009 Clause 6",
    f"T20 {_BRAS}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_bras_t20() -> Outcome:
    return _bras_row("T20")


@register(
    _DOMAIN,
    "Aspöck et al. (2020) C80 with ISO 3382-1:2009 Annex A (informative) Eq. (A.10)",
    f"C80 {_BRAS}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_bras_c80() -> Outcome:
    return _bras_row("C80", _FILTERED_FIRST)


@register(
    _DOMAIN,
    "Aspöck et al. (2020) D50 with ISO 3382-1:2009 Annex A (informative) Eq. (A.11)",
    f"D50 {_BRAS}",
    basis=Basis.CLAUSE,
    clause=_TABLE_A1,
)
def _chk_bras_d50() -> Outcome:
    return _bras_row("D50", _FILTERED_FIRST)


# ---------------------------------------------------------------------------
# ACE
# ---------------------------------------------------------------------------


@functools.cache
def _ace() -> dict[str, RoomAcousticsResult]:
    """The room parameters of the fourteen responses."""
    records = rir.ace_records()
    inputs = [(*rir.read(f"ace/{record}.wav"), None) for record in records]
    return dict(zip(records, _rooms(inputs), strict=True))


def _ace_place(record: str) -> str:
    """A response as the corpus numbers its rooms: ``403a_1``."""
    return record.removeprefix("Single_").removesuffix("_RIR")


def _ace_row(quantity: Literal["t20", "t30"], held_db: float) -> Outcome:
    """A reverberation time of the fourteen, cell by cell, the outliers apart.

    The cells left out are chosen on the authors' two columns alone, and the
    computed side says how many of all of them the library agrees with.
    """
    deviations: dict[str, NDArray[np.float64]] = {}
    left_out: set[tuple[str, int]] = set()
    for record, result in _ace().items():
        published = rir.ace_published(record)
        place = _ace_place(record)
        deviations[place] = rir.jnds(
            quantity, getattr(result, quantity), published[quantity]
        )
        counts = rir.ace_counts(published).tolist()
        left_out |= {
            (place, band)
            for band, counted in zip(rir.BANDS, counts, strict=True)
            if not counted
        }
    everything = np.concatenate(list(deviations.values())).tolist()
    agreeing = sum(within(value, 1.0) for value in everything)

    def placed(cells: _Cells) -> _Cells:
        return {_ace_place(record): bands for record, bands in cells.items()}

    return _cells_row(
        quantity,
        deviations,
        _Named(placed(rir.ACE_BEYOND[quantity]), "cause not established"),
        _Named(
            placed(rir.ACE_NOT_READ[quantity]),
            f"the decay is held less than the {held_db:g} dB of ISO 3382-1:2009 "
            "5.3.2 under its start",
            not_read=True,
        ),
        left_out=left_out,
        also=(
            f"with the cells left out too, {agreeing} of the {len(everything)} published"
        ),
    )


@register(
    _DOMAIN,
    "Eaton et al. (2022) T20 with ISO 3382-1:2009 Clause 6",
    f"T20 {_ACE}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_ace_t20() -> Outcome:
    return _ace_row("t20", 35.0)


@register(
    _DOMAIN,
    "Eaton et al. (2022) T30 with ISO 3382-1:2009 Clause 6",
    f"T30 {_ACE}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_ace_t30() -> Outcome:
    return _ace_row("t30", 45.0)


# ---------------------------------------------------------------------------
# Detmold
# ---------------------------------------------------------------------------


@functools.cache
def _detmold() -> dict[str, NDArray[np.float64]]:
    """Library less sheet in units of the limit, for its five quantities.

    The sheet names neither how the six capsules were combined nor how much of
    the record was read: the mean of the six and the first 4 s are choices of
    the oracle test, which gives their grounds.
    """
    capsules, fs = rir.read(rir.DETMOLD_FILE)
    stop = int(rir.DETMOLD_WINDOW_S * fs)
    results = _rooms([(capsule[:stop], fs, None) for capsule in capsules])
    return {
        quantity: rir.jnds(
            quantity,
            np.mean([getattr(result, quantity) for result in results], axis=0),
            rir.detmold_published(quantity),
        )
        for quantity in rir.DETMOLD_COLUMNS
    }


def _detmold_row(quantity: Literal["t20", "t30"], why: str = "") -> Outcome:
    """A decay time of the sheet, and what of its other columns agrees.

    The program filters with a modulus and no phase, so every sound rings
    before it and after it, and what rings before the direct sound is dropped:
    10 % to 39 % of a band, 62 cm from the source. With that energy kept, the
    chain of the program reads the library's T20 in 17 of the 18 bands and its
    T30 in all, and its C80 and Ts in every one; the EDT follows the order of
    the chain (``tests/room/test_rir_detmold_oracle.py``).
    """
    deviations = _detmold()
    others = ", ".join(
        f"{name} {sum(within(value, 1.0) for value in deviations[key].tolist())}"
        for key, name in (("edt", "EDT"), ("c80", "C80"), ("ts", "Ts"))
    )
    return _cells_row(
        quantity,
        {"R1": deviations[quantity]},
        _Named(
            {"R1": rir.DETMOLD_BEYOND[quantity]},
            "the program's filter rings before the direct sound too, and what falls "
            f"there, 10 % to 39 % of the energy of a band, is dropped{why}",
        ),
        also=(
            "the sheet's other columns, which its filter moves most, are not judged: "
            f"of 18 cells each, within their JND {others}"
        ),
    )


@register(
    _DOMAIN,
    "Amengual Garí et al. (2020) T20 with ISO 3382-1:2009 Clause 6",
    f"T20 {_DETMOLD}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_detmold_t20() -> Outcome:
    return _detmold_row(
        "t20", "; at 200 Hz most of it is what the filter rings after each sound"
    )


@register(
    _DOMAIN,
    "Amengual Garí et al. (2020) T30 with ISO 3382-1:2009 Clause 6",
    f"T30 {_DETMOLD}",
    basis=Basis.CLAUSE,
    clause=_PRECISION,
)
def _chk_detmold_t30() -> Outcome:
    return _detmold_row("t30")
