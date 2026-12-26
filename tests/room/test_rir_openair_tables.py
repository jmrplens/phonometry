#  Copyright (c) 2026. Jose Manuel Requena Plens
"""OpenAIR's tables, reproduced from the response each matches.

OpenAIR prints one table for each space, T30, EDT, D50, C50 and C80 per octave
from 62.5 Hz to 16 kHz, names no response and publishes no method. In
thirty-nine of its fifty-seven spaces one response at hand gives the C80 of the
table within 0.25 dB in every octave from 500 Hz to 8 kHz, through a
Butterworth octave run forward over the whole response, filtered first and cut
afterwards at the first sample within 20 dB of the maximum of the squared
broadband response. ``openair_tables`` holds the thirty-nine, and
``reference_chains`` the filter; nothing of the library is in either. In eight of
them the response is the mean of the two channels of a stereo file. The other
eighteen spaces are tied to no response, and their tables are evidence of
nothing here, as a table is evidence of no other receiver of its space.

The tables do not come from one chain
(:func:`test_the_c80_of_a_table_picks_its_response`):

- Six poles give the C80 of twenty-six, eight that of eleven and four that of
  two.
- T30 is a line from -5 to -35 dB of the backward integral. Most records are
  quiet enough for it to be the same with their background left in and with it
  taken off. Four tables are given only with the mean power of the last tenth of
  the band subtracted, and two only with it left in
  (:func:`test_part_of_the_tables_subtract_their_background`).
- EDT is counted in blocks in twenty-six tables
  (:func:`test_the_early_decay_time_of_the_table_is_counted_in_blocks`): six
  times the time from the onset to a boundary between two blocks of 512 samples
  at 48 kHz, 10.67 ms, from the first sample of the record. The block is the one
  in which the chain's curve crosses -10 dB, or the next, and which of the two
  no chain tried says. One block is 64 ms of EDT, 0.8 % to 71 % of the tables'
  values, and six times a time to -10 dB is not the slope of a line, so the
  library is not asked for those.
- In four tables EDT is the line of least squares of the first 10 dB, the
  regression line that ISO 3382-1:2009, A.2.2 asks for. There the library reads
  it: valid and within one JND in 28 of the 32 octaves, and in the twenty from
  500 Hz to 8 kHz
  (:func:`test_the_library_reads_the_early_decay_time_of_the_line_tables`).
- Nine tables follow neither: the T2 Hangar of the Yorkshire Air Museum, Alcuin
  College, Elveden Hall, the Falkland Royal Tennis Court, the Lady Chapel of St
  Albans, Slinky IR, St. Mary's Abbey, the Tvísöngur model and Wheldrake Wood.
  Nothing is asserted of their EDT.

Twenty-five of the thirty-nine responses were measured in the space with an
omnidirectional microphone. Of those, from 500 Hz to 8 kHz, the library reads
C80 and D50 within one JND of the table in the 125 octaves and C50 in 123
(:func:`test_the_library_reads_the_early_and_late_energy_of_the_table`).

Four records are held closer: R1 Nuclear Reactor Hall, All Saints North Street,
St. Patrick's Church, Patrington, and York Minster. The chain was chosen on C80
alone, from 500 Hz to 8 kHz: six poles read those bands closer than four or
eight in each, within 0.12 dB (``test_six_poles_read_the_table_closest``). The
octaves from 62.5 to 250 Hz took no part in the choice, and the chain reads them
too: C80, C50 and D50 within 0.17 dB and 0.005, the rounding of the table
(``test_the_held_out_octaves_follow_the_chain``). The library reads C80 at
62.5 Hz 0.61 to 1.87 dB over the table; it reads its own octave of twelve
poles with the response divided before the filter (ISO 3382-1:2009, A.3.4)
within 0.14 dB in every band
(``test_the_library_reads_its_own_band_windowed_first``), so what stands
between it and the table is the order of the chain and the width of its band.
Their T30 is the chain with the background left in, within 2 % in 30 of the 32
cells. In the other two, 62.5 and 125 Hz of All Saints, the table reads 30.0 and
18.8 s and the chain reads the background of the record too
(``test_the_t30_of_the_table_holds_the_background``).

The responses and the tables are kept locally, not committed
(``tests/data/rir/openair-local``); in CI these tests skip by design.
"""

from __future__ import annotations

import functools
import math
import warnings
from typing import TYPE_CHECKING

import numpy as np
import openair_tables
import pytest
import reference_chains
import rir_records

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-local")

#: The four spaces held closest (module docstring).
_R1 = "r1-nuclear-reactor-hall"
_ALL_SAINTS = "shrine-and-parish-church-all-saints-north-street-_"
_ST_PATRICKS = "st-patricks-church-patrington"
_YORK = "york-minster"
_RECORDS = (_R1, _ALL_SAINTS, _ST_PATRICKS, _YORK)

_CENTRES = openair_tables.CENTRES
#: The octaves that chose the chain, and those held out of the choice.
_CHOSEN = slice(3, None)
_HELD_OUT = slice(0, 3)
#: The poles tried, and the band filter of the library.
_POLES = (4, 6, 8)
_LIBRARY_POLES = 12

#: How close the chain stands to the table, in JNDs.
_CHAIN_JNDS = 0.25
#: The relative JND of T30 in octave bands (ISO 3382-2:2008, 4.3.4 and
#: Annex A).
_T30_JND = 0.025
#: The block the table counts its time to -10 dB in, s: 512 samples at 48 kHz.
_BLOCK_S = 512.0 / 48000.0


def _early_over_late_db(band: NDArray[np.float64], fs: float, limit: float) -> float:
    """The energy of ``band`` up to ``limit`` seconds over that after it, in dB."""
    cut = round(limit * fs)
    return 10.0 * math.log10(np.sum(band[:cut] ** 2) / np.sum(band[cut:] ** 2))


@functools.cache
def _chain(space: str, poles: int) -> dict[str, NDArray[np.float64]]:
    """The parameters of a forward chain of ``poles`` poles, per octave.

    ``t30`` with the background left in the integral and ``t30 less`` with it
    taken off, and in ``t10 block`` the block of 10.67 ms in which the curve
    crosses -10 dB.
    """
    ir, fs = openair_tables.response(space)
    start = reference_chains.onset(ir)
    found: dict[str, list[float]] = {}
    block = round(_BLOCK_S * fs)
    for centre in _CENTRES:
        band = reference_chains.forward_band(
            ir, fs, reference_chains.octave(centre), poles
        )[start:]
        curve = reference_chains.decay_curve_db(band)
        less = reference_chains.decay_curve_less_background_db(band)
        crossing = start + int(np.argmax(curve <= -10.0))
        for name, value in (
            ("c50", _early_over_late_db(band, fs, 0.05)),
            ("c80", _early_over_late_db(band, fs, 0.08)),
            ("d50", float(np.sum(band[: round(0.05 * fs)] ** 2) / np.sum(band**2))),
            ("edt", reference_chains.line_time(curve, fs, 0.0, -10.0)),
            ("t30", reference_chains.line_time(curve, fs, -5.0, -35.0)),
            ("t30 less", reference_chains.line_time(less, fs, -5.0, -35.0)),
            ("t10 block", -(-crossing // block)),
        ):
            found.setdefault(name, []).append(value)
    return {name: np.array(values) for name, values in found.items()}


def _jnds(name: str, measured: object, published: object) -> NDArray[np.float64]:
    """C50 borrows the 1 dB of C80 (ISO 3382-1:2009, Table A.1 has no line)."""
    return rir_records.jnds("c80" if name == "c50" else name, measured, published)


@functools.cache
def _library(space: str) -> room.RoomAcousticsResult:
    """The library's parameters of the response of ``space``, per octave."""
    ir, fs = openair_tables.response(space)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(ir, fs, limits=(62.5, 8000.0), fraction=1)
    assert all(issubclass(item.category, room.RoomAcousticsWarning) for item in caught)
    assert np.allclose(result.frequencies, _CENTRES, rtol=0.03)
    return result


@pytest.mark.parametrize("space", openair_tables.PAIRS)
def test_the_c80_of_a_table_picks_its_response(space: str) -> None:
    """The response of each pair gives the C80 of the table, 500 Hz to 8 kHz.

    Within 0.25 dB with the poles the pair names; measured, 0.244 dB in
    Creswell Crags, 0.215 dB in the Lady Chapel and 0.174 dB at most in the
    others.
    """
    pair = openair_tables.PAIRS[space]
    chain = _chain(space, pair.poles)["c80"][_CHOSEN]
    np.testing.assert_allclose(
        chain, openair_tables.table(space)["c80"][_CHOSEN], rtol=0.0, atol=0.25
    )


#: The octaves from 500 Hz to 8 kHz where the library is beyond one JND of the
#: table, by quantity and space: the table's value and the library's.
_ENERGY_BEYOND_ONE_JND = {
    ("c50", "creswell-crags"): {1000.0: (9.03, 7.94)},
    ("c50", "trollers-gill"): {500.0: (11.72, 12.85)},
}


@pytest.mark.parametrize("name", ["c80", "c50", "d50"])
@pytest.mark.parametrize("space", openair_tables.OWN)
def test_the_library_reads_the_early_and_late_energy_of_the_table(
    space: str, name: str
) -> None:
    """C80, C50 and D50 from 500 Hz to 8 kHz, in the twenty-five own records.

    Within one JND in 125 octaves of 125 for C80 and D50 and in 123 for C50, the
    two others named in ``_ENERGY_BEYOND_ONE_JND`` and asserted beyond it. Under
    500 Hz the delay of the forward filter moves the table's own early energy.
    """
    published = openair_tables.table(space)[name]
    measured = np.asarray(getattr(_library(space), name), dtype=float)
    beyond = _ENERGY_BEYOND_ONE_JND.get((name, space), {})
    deviation = _jnds(name, measured, published)
    for band, centre in list(enumerate(_CENTRES))[_CHOSEN]:
        if centre in beyond:
            assert (published[band], measured[band]) == pytest.approx(
                beyond[centre], abs=0.01
            )
            assert abs(deviation[band]) > 1.0, centre
        else:
            assert abs(deviation[band]) <= 1.0, (centre, deviation[band])


@pytest.mark.parametrize("space", _RECORDS)
def test_six_poles_read_the_table_closest(space: str) -> None:
    """C80 from 500 Hz to 8 kHz, the bands the chain was chosen on.

    Six poles read them closer than four or eight, within 0.12 dB; measured,
    0.05, 0.12, 0.08 and 0.03 dB at most, where four poles leave 0.23 to 0.48
    and eight 0.17 to 0.26.
    """
    published = openair_tables.table(space)["c80"][_CHOSEN]
    worst = {
        poles: float(np.max(np.abs(_chain(space, poles)["c80"][_CHOSEN] - published)))
        for poles in _POLES
    }
    assert min(worst, key=worst.__getitem__) == reference_chains.FORWARD_POLES
    assert worst[reference_chains.FORWARD_POLES] <= 0.12


@pytest.mark.parametrize("name", ["c80", "c50", "d50"])
@pytest.mark.parametrize("space", _RECORDS)
def test_the_held_out_octaves_follow_the_chain(space: str, name: str) -> None:
    """62.5, 125 and 250 Hz, which took no part in the choice of the chain.

    Within a quarter of one JND; measured, 0.10 dB of C80, 0.17 dB of C50 and
    0.005 of D50 at most, which the table rounds to two decimals.
    """
    chain = _chain(space, reference_chains.FORWARD_POLES)[name][_HELD_OUT]
    deviation = _jnds(name, chain, openair_tables.table(space)[name][_HELD_OUT])
    np.testing.assert_allclose(deviation, 0.0, atol=_CHAIN_JNDS)


#: C80 of the library at 62.5 Hz less the table's, dB, as measured.
_LIBRARY_AT_62 = {_R1: 0.79, _ALL_SAINTS: 1.87, _ST_PATRICKS: 1.13, _YORK: 0.61}


@pytest.mark.parametrize("space", _RECORDS)
def test_the_library_reads_its_own_band_windowed_first(space: str) -> None:
    """The library's C80 is its octave of twelve poles, divided before it is filtered.

    ISO 3382-1:2009, A.3.4. Within a quarter of one JND in the eight octaves;
    measured, 0.14 dB at most. At 62.5 Hz the library reads 0.61 to 1.87 dB
    over the table where the chain reads it within 0.10: the difference is
    the order of the chain and the width of its band.
    """
    ir, fs = openair_tables.response(space)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        result = room.room_parameters(ir, fs, limits=(62.5, 8000.0), fraction=1)
    assert np.allclose(result.frequencies, _CENTRES, rtol=0.03)
    start = reference_chains.onset(ir)
    ahead = min(start, round(0.001 * fs))
    heard = ir[start - ahead :]
    cut = ahead + round(0.08 * fs)
    first = []
    for centre in _CENTRES:
        edges = reference_chains.octave(centre)
        band = reference_chains.BandFilter(edges, _LIBRARY_POLES, fs, int(2.0 * fs))
        first.append(
            10.0 * math.log10(band.energy(heard[:cut]) / band.energy(heard[cut:]))
        )
    c80 = np.asarray(result.c80, dtype=float)
    np.testing.assert_allclose(c80 - np.array(first), 0.0, atol=_CHAIN_JNDS)
    above = c80[0] - openair_tables.table(space)["c80"][0]
    assert above == pytest.approx(_LIBRARY_AT_62[space], abs=0.01)


@pytest.mark.parametrize("space", _RECORDS)
def test_the_t30_of_the_table_holds_the_background(space: str) -> None:
    """The chain with the background left in reads the table's T30.

    Within 2.5 % (one JND in octave bands) in every octave but 62.5 and
    125 Hz of All Saints; measured, 2.0 % at most. There the table reads
    30.04 s and 18.76 s, and the chain more than 60 s: the record holds no
    decay that either reads.
    """
    chain = _chain(space, reference_chains.FORWARD_POLES)["t30"]
    published = openair_tables.table(space)["t30"]
    held = slice(2, None) if space == _ALL_SAINTS else slice(None)
    np.testing.assert_allclose(chain[held] / published[held] - 1.0, 0.0, atol=_T30_JND)
    if space == _ALL_SAINTS:
        np.testing.assert_allclose(published[:2], (30.04, 18.76))
        assert np.all(chain[:2] > 60.0)


#: The octaves where the table counts one block more than the chain, by record.
_ONE_BLOCK_LATER = {
    _R1: (250.0, 500.0, 1000.0, 2000.0, 4000.0),
    _ALL_SAINTS: (250.0, 500.0, 1000.0),
    _ST_PATRICKS: (62.5, 250.0, 4000.0),
    _YORK: (250.0, 2000.0, 4000.0, 8000.0),
}
#: The cells of the block tables that are not on the chain's block or the next,
#: by space and octave: how far the table lies from a boundary, in blocks, and
#: how many blocks after the chain's that boundary is.
_OFF_THE_BLOCKS = {
    ("creswell-crags", 125.0): (0.01, 4),
    ("st-margarets-church-ncem-5-piece-band-spatial-measurements", 62.5): (0.0, -1),
    ("st-patricks-church-patrington-model", 125.0): (0.11, 1),
}


def _blocks_of_the_table(space: str) -> NDArray[np.float64]:
    """The table's EDT over six, from the first sample of the record, in blocks."""
    ir, fs = openair_tables.response(space)
    from_start = openair_tables.table(space)["edt"] / 6.0 * fs
    return (from_start + reference_chains.onset(ir)) / round(_BLOCK_S * fs)


@pytest.mark.parametrize("space", openair_tables.of_early_decay("blocks"))
def test_the_early_decay_time_of_the_table_is_counted_in_blocks(space: str) -> None:
    """EDT is six times a time to -10 dB counted in blocks of 10.67 ms.

    The blocks are 512 samples at 48 kHz and 1024 at 96 kHz, from the first
    sample of the record, and the time runs from the onset of the chain. In 207
    of the 208 octaves of the twenty-six tables the table's EDT over six, plus
    that onset, falls on a block within 0.1 of one, where the two decimals of the
    table leave 0.08, and in 205 that block is the one in which the chain's curve
    crosses -10 dB, with six poles or with the table's own, or the next. The
    three others are in ``_OFF_THE_BLOCKS``. Of the 32 octaves of the four
    records held closest, 15 take the next one, 250 Hz in all four
    (``_ONE_BLOCK_LATER``). No chain tried, of four to twelve poles, its curve
    integrated sample by sample or block by block, gives the table's block in all
    32.
    """
    blocks = _blocks_of_the_table(space)
    nearest = np.round(blocks)
    pair = openair_tables.PAIRS[space]
    later = nearest - _chain(space, reference_chains.FORWARD_POLES)["t10 block"]
    own = nearest - _chain(space, pair.poles)["t10 block"]
    for band, centre in enumerate(_CENTRES):
        off = abs(float(blocks[band] - nearest[band]))
        declared = _OFF_THE_BLOCKS.get((space, centre))
        if declared is None:
            assert off <= 0.1, (centre, off)
            assert {float(later[band]), float(own[band])} & {0.0, 1.0}, centre
        else:
            assert (off, later[band]) == pytest.approx(declared, abs=0.005), centre
            assert off > 0.1 or later[band] not in {0.0, 1.0}, centre
    if space in _ONE_BLOCK_LATER:
        found = tuple(c for c, n in zip(_CENTRES, later, strict=True) if n > 0.5)
        assert found == _ONE_BLOCK_LATER[space]


#: Where the library's EDT is not valid and within one JND of a line table, by
#: space and octave: its deviation in JNDs, and whether it is flagged valid.
_LINE_EXCEPTIONS = {
    ("PL001", 62.5): (1.43, True),
    ("PL001", 250.0): (1.53, True),
    ("holy-trinity-church", 62.5): (-1.56, True),
    ("cliffords-tower", 62.5): (0.63, False),
}


@pytest.mark.parametrize("space", openair_tables.of_early_decay("line"))
def test_the_library_reads_the_early_decay_time_of_the_line_tables(space: str) -> None:
    """Four tables print the regression line of the first 10 dB, and the library too.

    None of them falls on the blocks of the others, but one octave of P/L/001.
    The line of the chain, six poles and the background left in, reads the table
    within one JND in 31 of the 32 octaves; in the other, 62.5 Hz of Holy
    Trinity, it is 1.88 JND over.

    The library's EDT is flagged valid and within one JND in 28. In the twenty
    from 500 Hz to 8 kHz it is 0.73 JND off at most. The four others are under
    that (``_LINE_EXCEPTIONS``): three beyond one JND, and 62.5 Hz of Clifford's
    Tower, whose curve starts 34.9 dB over its noise, short of the 35 dB of
    ISO 3382-1:2009, 5.3.2: not flagged, and 0.63 JND from the table.
    """
    blocks = _blocks_of_the_table(space)
    on_grid = int(np.count_nonzero(np.abs(blocks - np.round(blocks)) <= 0.1))
    assert on_grid == (1 if space == "PL001" else 0)
    published = openair_tables.table(space)["edt"]
    chain = _chain(space, reference_chains.FORWARD_POLES)["edt"]
    off = _jnds("edt", chain, published)
    if space == "holy-trinity-church":
        assert abs(off[0] - 1.88) <= 0.01
        off = off[1:]
    np.testing.assert_allclose(off, 0.0, atol=1.0)
    result = _library(space)
    deviation = _jnds("edt", result.edt, published)
    for centre, jnd, flag in zip(_CENTRES, deviation, result.edt_valid, strict=True):
        found = _LINE_EXCEPTIONS.get((space, centre))
        if found is None:
            assert flag, centre
            assert abs(jnd) <= (0.75 if centre >= 500.0 else 1.0), (centre, jnd)
        else:
            assert (jnd, bool(flag)) == pytest.approx(found, abs=0.01), centre


#: The tables whose T30 only one treatment of the background gives: the octaves
#: within one JND with it taken off, and with it left in.
_ONE_TREATMENT = {
    "cliffords-tower": (8, 3),
    "wheldrake-wood": (7, 2),
    "alcuin-college-university-york": (8, 4),
    "st-georges-episcopal-church": (8, 6),
    "saint-lawrence-church-molenbeek-wersbeek-belgium": (5, 8),
    "sports-centre-university-york": (5, 7),
}
#: The octaves of two more that only taking it off gives: JNDs off and left in.
_SUBTRACTED_IN_ONE_OCTAVE = {
    ("PL001", 125.0): (0.08, 2.54),
    ("air-museum", 62.5): (0.78, 32.81),
}


@pytest.mark.parametrize("space", _ONE_TREATMENT)
def test_part_of_the_tables_subtract_their_background(space: str) -> None:
    """T30 with the background taken off in four tables, and left in in two.

    The background is the mean power of the last tenth of the band, and the
    chain runs with the table's own poles. Taken off, it gives the eight octaves
    of Clifford's Tower within 0.40 JND, the seven of Wheldrake Wood within
    0.38, and the eight of Alcuin College and of St. George's Church; left in, it
    gives 3, 2, 4 and 6 of them. Saint Lawrence and the Sports Centre are the
    other way round.
    """
    pair = openair_tables.PAIRS[space]
    published = openair_tables.table(space)["t30"]
    chain = _chain(space, pair.poles)
    within = tuple(
        int(np.count_nonzero(np.abs(_jnds("t30", chain[name], published)) <= 1.0))
        for name in ("t30 less", "t30")
    )
    assert within == _ONE_TREATMENT[space]
    assert (pair.background == "subtracted") == (within[0] > within[1])


@pytest.mark.parametrize(("space", "centre"), _SUBTRACTED_IN_ONE_OCTAVE)
def test_one_octave_of_two_tables_subtracts_its_background(
    space: str, centre: float
) -> None:
    """125 Hz of P/L/001 and 62.5 Hz of the T2 Hangar, whose others read either way."""
    chain = _chain(space, openair_tables.PAIRS[space].poles)
    published = openair_tables.table(space)["t30"]
    band = _CENTRES.index(centre)
    found = tuple(
        abs(float(_jnds("t30", chain[name], published)[band]))
        for name in ("t30 less", "t30")
    )
    assert found == pytest.approx(_SUBTRACTED_IN_ONE_OCTAVE[space, centre], abs=0.01)


def test_a_space_whose_workbook_is_not_at_hand_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the responses fetched and not the workbooks, a table skips its test.

    The response of Terry's Factory Warehouse and its table come from two
    collections, and either can be fetched without the other.
    """
    space = "terrys-factory-warehouse"
    assert space in openair_tables.PAIRS
    held = openair_tables.oracle_data.resolve

    def only_the_responses(
        dataset: openair_tables.oracle_data.LocalDataset,
    ) -> openair_tables.oracle_data.Resolution:
        if dataset is openair_tables.oracle_data.RIR_OPENAIR_LOCAL:
            return openair_tables.oracle_data.Resolution(dataset, None, "committed")
        return held(dataset)

    monkeypatch.setattr(openair_tables, "response", lambda space: None)
    monkeypatch.setattr(openair_tables.oracle_data, "resolve", only_the_responses)
    with pytest.raises(pytest.skip.Exception, match="openair-local"):
        openair_tables.table.__wrapped__(space)
