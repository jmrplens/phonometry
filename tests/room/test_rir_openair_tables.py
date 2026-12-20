#  Copyright (c) 2026. Jose Manuel Requena Plens
"""OpenAIR's tables of four spaces, reproduced from the response each matches.

OpenAIR prints one table for each space, T30, EDT, D50, C50 and C80 per octave
from 62.5 Hz to 16 kHz, names no response and publishes no method. For R1
Nuclear Reactor Hall, All Saints North Street, St. Patrick's Church,
Patrington, and York Minster the table is one response run through one chain,
written in ``reference_chains``: a Butterworth octave of six poles run forward
over the whole response, filtered first and cut afterwards at the first sample
within 20 dB of the maximum of the squared broadband response, and nothing
done about the background. The early and late energies are sums of the
squared band from there, up to and from 50 or 80 ms, and up to the end of the
record. Nothing of the library is in it.

The chain was chosen on C80 alone, from 500 Hz to 8 kHz: six poles read those
bands closer than four or eight in each of the four records, within 0.12 dB
(``test_six_poles_read_the_table_closest``). The octaves from 62.5 to 250 Hz
took no part in the choice, and the chain reads them too: C80, C50 and D50
within 0.17 dB and 0.005, the rounding of the table
(``test_the_held_out_octaves_follow_the_chain``). The library reads C80 at
62.5 Hz 0.61 to 1.87 dB over the table; it reads its own octave of twelve
poles with the response divided before the filter (ISO 3382-1:2009, A.3.4)
within 0.14 dB in every band
(``test_the_library_reads_its_own_band_windowed_first``), so what stands
between it and the table is the order of the chain and the width of its band.

T30 is the same chain with the background left in the backward integration,
a line from -5 to -35 dB: within 2 % in 30 of the 32 cells. In the other two,
62.5 and 125 Hz of All Saints, the table reads 30.0 and 18.8 s and the chain
reads the background of the record too
(``test_the_t30_of_the_table_holds_the_background``).

No chain tried reproduces the table's EDT. The table counts it in blocks of
512 samples at 48 kHz, 10.67 ms, from the first sample of the record: in
every cell of the four records EDT is six times the time from the onset of
the chain to a boundary between two blocks. The block is the one in which the
chain's curve crosses -10 dB, or the next, and which of the two the chain
does not say. One block is 64 ms of EDT, 0.9 % to 11 % of the table's
values, so the table's EDT is held to its grid and to those two blocks, not
to a quarter of one JND
(``test_the_early_decay_time_of_the_table_is_counted_in_blocks``).

The responses and the tables are kept locally, not committed
(``tests/data/rir/openair-local``); in CI these tests skip by design.
"""

from __future__ import annotations

import functools
import hashlib
import math
import warnings
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import reference_chains
import rir_records

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-local")

#: The response each table matches, by OpenAIR's folder of the space.
_RECORDS = {
    "r1-nuclear-reactor-hall": "b-format/r1_bformat-48k.wav",
    "shrine-and-parish-church-all-saints-north-street-_": "mono/r1.wav",
    "st-patricks-church-patrington": "b-format/soundfield_s1r1.wav",
    "york-minster": "b-format/minster1_bformat_48k.wav",
}
_R1, _ALL_SAINTS, _ST_PATRICKS, _YORK = _RECORDS

#: The octaves of the table read here, 62.5 Hz to 8 kHz, and their row in it.
_CENTRES = tuple(1000.0 * 2.0**k for k in range(-4, 4))
_COLUMNS = "BCDEFGHI"
_ROWS = {"t30": 5, "edt": 7, "d50": 9, "c50": 11, "c80": 13}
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


def _path(space: str) -> str:
    return f"extracted/{space}/{space}/{space}/{_RECORDS[space]}"


@functools.cache
def _response(space: str) -> tuple[NDArray[np.float64], float]:
    """The omnidirectional channel of the response the table of ``space`` matches."""
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, _path(space))
    return (samples if samples.ndim == 1 else samples[0]), fs


@functools.cache
def _table(space: str) -> dict[str, NDArray[np.float64]]:
    """OpenAIR's table of ``space``, 62.5 Hz to 8 kHz, as its workbook gives it."""
    _response(space)
    deposit = oracle_data.resolve(oracle_data.RIR_OPENAIR_LOCAL).path
    assert deposit is not None
    relative = f"files/{space}/Data Tables/{space}.xlsx"
    pinned = oracle_data.rirdata().collections()["openair-local"].pins()[relative]
    assert hashlib.sha256((deposit / relative).read_bytes()).hexdigest() == pinned
    cells = oracle_data.rirdata().xlsx_sheet(deposit / relative, "Sheet1")
    assert [cells[f"{column}3"] for column in _COLUMNS[:2]] == ["62.5 Hz", "125 Hz"]
    return {
        name: np.array([float(cells[f"{column}{row}"]) for column in _COLUMNS])
        for name, row in _ROWS.items()
    }


@functools.cache
def _chain(space: str, poles: int) -> dict[str, NDArray[np.float64]]:
    """The parameters of the chain of the module docstring, per octave."""
    ir, fs = _response(space)
    start = reference_chains.onset(ir)
    found: dict[str, list[float]] = {
        "c50": [],
        "c80": [],
        "d50": [],
        "t30": [],
        "t10 block": [],
    }
    block = round(_BLOCK_S * fs)
    for centre in _CENTRES:
        band = reference_chains.forward_band(
            ir, fs, reference_chains.octave(centre), poles
        )
        power = band[start:] ** 2
        for name, limit in (("c50", 0.05), ("c80", 0.08)):
            cut = round(limit * fs)
            found[name].append(10.0 * math.log10(power[:cut].sum() / power[cut:].sum()))
        found["d50"].append(float(power[: round(0.05 * fs)].sum() / power.sum()))
        curve = reference_chains.decay_curve_db(band[start:])
        found["t30"].append(reference_chains.line_time(curve, fs, -5.0, -35.0))
        crossing = start + int(np.argmax(curve <= -10.0))
        found["t10 block"].append(-(-crossing // block))
    return {name: np.array(values) for name, values in found.items()}


def _jnds(name: str, measured: object, published: object) -> NDArray[np.float64]:
    """C50 borrows the 1 dB of C80 (ISO 3382-1:2009, Table A.1 has no line)."""
    return rir_records.jnds("c80" if name == "c50" else name, measured, published)


@pytest.mark.parametrize("space", _RECORDS)
def test_six_poles_read_the_table_closest(space: str) -> None:
    """C80 from 500 Hz to 8 kHz, the bands the chain was chosen on.

    Six poles read them closer than four or eight, within 0.12 dB; measured,
    0.05, 0.12, 0.08 and 0.03 dB at most, where four poles leave 0.23 to 0.48
    and eight 0.17 to 0.26.
    """
    published = _table(space)["c80"][_CHOSEN]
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
    deviation = _jnds(name, chain, _table(space)[name][_HELD_OUT])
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
    ir, fs = _response(space)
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
    above = c80[0] - _table(space)["c80"][0]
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
    published = _table(space)["t30"]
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


@pytest.mark.parametrize("space", _RECORDS)
def test_the_early_decay_time_of_the_table_is_counted_in_blocks(space: str) -> None:
    """EDT is six times a time to -10 dB counted in blocks of 10.67 ms.

    The blocks are 512 samples at 48 kHz and 1024 at 96 kHz, from the first
    sample of the record, and the time runs from the onset of the chain. In
    every octave of the four records the table's EDT over six, plus that
    onset, falls on a block within 0.1 of one, where the two decimals of the
    table leave 0.08. That block is the one in which the chain's curve
    crosses -10 dB, or in 15 of the 32 cells, 250 Hz in all four records, the
    next one (``_ONE_BLOCK_LATER``). No chain tried, of four to twelve poles,
    its curve integrated sample by sample or block by block, gives the
    table's block in all 32 cells.
    """
    ir, fs = _response(space)
    block = round(_BLOCK_S * fs)
    start = reference_chains.onset(ir)
    blocks = (_table(space)["edt"] / 6.0 * fs + start) / block
    nearest = np.round(blocks)
    np.testing.assert_allclose(blocks - nearest, 0.0, atol=0.1)
    later = nearest - _chain(space, reference_chains.FORWARD_POLES)["t10 block"]
    assert set(later.tolist()) <= {0.0, 1.0}
    found = tuple(c for c, n in zip(_CENTRES, later, strict=True) if n == 1.0)
    assert found == _ONE_BLOCK_LATER[space]
