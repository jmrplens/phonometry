#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Which decay times of measured rooms a flag by the decay range moves.

ISO 3382-1:2009, 5.3.2 asks for "a decay curve starting at least 35 dB above
the background noise in the corresponding frequency band", and for "a level
at least 45 dB above the background level" where T30 is to be measured. The
library flagged a decay time by how far the *peak* of the band stood over its
noise, 35 dB for EDT, 46 dB for T20 and 54 dB for T30; it now reads the level
the decay curve starts at. No value moves, only the flag, both ways: a T30 of
a decay 45 dB over its noise is accepted whatever its direct sound, and a T20
whose decay starts 33 dB over it is not, though the direct sound stands 46 dB
over it.

``tests/data/rir/derived/decay_range_cells.json`` lists every band of the
records the folders of ``tests/data/rir`` pin whose flag turned, over octaves
63 Hz to 8 kHz and broadband, and over one-third octaves 50 Hz to 10 kHz for
the 165 of those records that are among the 429 analysed so, with each
filtering of the decay; and, of those, the ones a deposit prints a value for.
Most deposits print it for the record, in one-third octaves; OpenAIR prints one
table for each space, in octaves, and names no response of it.
Each test analyses one record again and asks for exactly those bands: a flag
that turns in another band, or one listed that does not turn, fails. A record
committed as an extract is read from it; the others are read from the full
set, and skip without it.
"""

from __future__ import annotations

import dataclasses
import functools
import itertools
import json
import warnings
from typing import TYPE_CHECKING, Literal, TypedDict

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import PhonometryWarning, room
from phonometry.room.acoustics import (
    _EDT_RANGE,
    _T20_RANGE,
    _T30_RANGE,
    _decay_range_needed,
)

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from phonometry.room import DecayFiltering

_Analysis = Literal["octave", "third", "broadband"]
_Quantity = Literal["edt", "t20", "t30"]


class _Turned(TypedDict):
    """The bands of one decay time of one analysis whose flag turned."""

    folder: str
    source: str
    analysis: _Analysis
    decay_filtering: DecayFiltering
    quantity: _Quantity
    lost: list[int]
    gained: list[int]


class _Published(TypedDict):
    """A band a deposit prints a value for."""

    folder: str
    source: str
    analysis: _Analysis
    decay_filtering: DecayFiltering
    quantity: _Quantity
    band: int
    published: float
    valid: bool
    within_one_jnd: bool


_CELLS = json.loads(
    (rir_records.RIR / "derived" / "decay_range_cells.json").read_text(encoding="utf-8")
)
_TURNED: list[_Turned] = _CELLS["turned"]
_PUBLISHED: list[_Published] = _CELLS["published"]

_ANALYSES: dict[_Analysis, tuple[tuple[float, float] | None, Literal[1, 3]]] = {
    "octave": ((63.0, 8000.0), 1),
    "third": ((50.0, 10000.0), 3),
    "broadband": (None, 1),
}
_FILTERINGS: tuple[DecayFiltering, ...] = ("time_reversed", "forward")
_RANGES = {"edt": _EDT_RANGE, "t20": _T20_RANGE, "t30": _T30_RANGE}
_FOLDERS = {
    dataset.key.removeprefix("rir/"): dataset
    for dataset in (*oracle_data.RIR_COMMITTED, *oracle_data.RIR_LOCAL_ONLY)
}


def _committed(folder: str, source: str) -> str | None:
    """The whole recording of ``source`` this repository holds, or ``None``."""
    for recording in oracle_data.rirdata().collections()[folder].recordings:
        first = recording.channels is None or recording.channels[0] == 0
        if recording.source == source and first and recording.frames is None:
            return f"{folder}/{recording.file}"
    return None


@functools.lru_cache(maxsize=2)
def _first_channel(folder: str, source: str) -> tuple[NDArray[np.float64], float]:
    """The first channel of a record, from its extract or from the full set."""
    committed = _committed(folder, source)
    samples, fs = (
        rir_records.read_local(_FOLDERS[folder], source)
        if committed is None
        else rir_records.read(committed)
    )
    return (samples if samples.ndim == 1 else samples[0]), fs


@functools.lru_cache(maxsize=8)
def _analysed(
    folder: str, source: str, analysis: _Analysis, decay_filtering: DecayFiltering
) -> room.RoomAcousticsResult:
    """One analysis of a record; its advisories are tested elsewhere."""
    samples, fs = _first_channel(folder, source)
    limits, fraction = _ANALYSES[analysis]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            samples,
            fs,
            limits=limits,
            fraction=fraction,
            decay_filtering=decay_filtering,
        )
    assert all(issubclass(w.category, PhonometryWarning) for w in caught)
    return result


def _bands(result: room.RoomAcousticsResult, nominal: list[int]) -> list[int]:
    """The rows of ``nominal`` bands in a result; a broadband one is band 0."""
    if result.frequencies is None:
        return [0 for _ in nominal]
    return [int(np.argmin(np.abs(result.frequencies / f - 1.0))) for f in nominal]


def _ranges(result: room.RoomAcousticsResult, name: _Quantity) -> NDArray[np.float64]:
    """The decay range the flag of ``name`` reads."""
    ranges = result.early_decay_range if name == "edt" else result.decay_range
    assert ranges is not None
    return ranges


def _identifier(folder: str, source: str) -> str:
    """A record's folder and file name."""
    return f"{folder}/{source.rsplit('/', 1)[-1].removesuffix('.wav')}"


def _records(cells: list[_Turned] | list[_Published]) -> list[object]:
    """Each record of ``cells`` once, the ones read locally in one group."""
    names = sorted({(cell["folder"], cell["source"]) for cell in cells})
    return [
        pytest.param(
            folder,
            source,
            id=_identifier(folder, source),
            marks=()
            if _committed(folder, source)
            else (pytest.mark.xdist_group("rir-local"),),
        )
        for folder, source in names
    ]


def test_a_broadband_flag_that_turned_counts_once() -> None:
    """708 readings of 114 records turned: 614 lost their flag and 94 got it.

    A broadband analysis has no band filter to run either way, so its row
    under each filtering is one reading.
    """
    readings = {"lost": 0, "gained": 0}
    for row in _TURNED:
        if row["analysis"] == "broadband" and row["decay_filtering"] == "forward":
            twin: _Turned = {**row, "decay_filtering": "time_reversed"}
            assert twin in _TURNED
            continue
        readings["lost"] += len(row["lost"])
        readings["gained"] += len(row["gained"])
    assert readings == {"lost": 614, "gained": 94}
    assert len({(row["folder"], row["source"]) for row in _TURNED}) == 114


@pytest.mark.parametrize(("folder", "source"), _records(_TURNED))
def test_only_the_bands_listed_turn_their_flag(folder: str, source: str) -> None:
    """The flags by the peak and the flags by the decay range, band by band.

    A band that lost its flag starts its decay under the level 5.3.2 asks,
    and its value is there to be read; a band that gained it starts it at the
    level or over. Every analysis is made again with each filtering, one with
    no band listed included: a flag that turns there fails too. The flags are
    read without the non-linearity of the fits, whose level is a part of its
    own of a flag, so that what turns one here is the range alone.
    """
    listed = [c for c in _TURNED if (c["folder"], c["source"]) == (folder, source)]
    for analysis, filtering in itertools.product(_ANALYSES, _FILTERINGS):
        now = dataclasses.replace(
            _analysed(folder, source, analysis, filtering),
            nonlinearity_edt=None,
            nonlinearity_t20=None,
            nonlinearity_t30=None,
        )
        by_peak = dataclasses.replace(
            now,
            decay_range=None,
            early_decay_range=None,
            decay_range_is_lower_bound=None,
        )
        for name in _RANGES:
            cells = [
                cell
                for cell in listed
                if (cell["analysis"], cell["decay_filtering"], cell["quantity"])
                == (analysis, filtering, name)
            ]
            lost = _bands(now, [band for cell in cells for band in cell["lost"]])
            gained = _bands(now, [band for cell in cells for band in cell["gained"]])
            before = np.asarray(getattr(by_peak, f"{name}_valid"), dtype=np.bool_)
            after = np.asarray(getattr(now, f"{name}_valid"), dtype=np.bool_)
            where = f"{analysis}, {filtering}, {name}"
            assert np.flatnonzero(before & ~after).tolist() == sorted(lost), where
            assert np.flatnonzero(after & ~before).tolist() == sorted(gained), where
            values = np.asarray(getattr(now, name), dtype=np.float64)
            assert np.all(np.isfinite(values[lost])), where
            ranges = _ranges(now, name)
            asked = _decay_range_needed(_RANGES[name], now.bandwidth, values)
            assert np.all(ranges[lost] < asked[lost]), where
            assert np.all(ranges[gained] >= asked[gained] - 1e-6), where


@pytest.mark.parametrize(("folder", "source"), _records(_PUBLISHED))
def test_the_published_decay_times_whose_flag_turned(folder: str, source: str) -> None:
    """The reading of the record beside the value its deposit prints.

    The value stays the one it was; what turned is whether the record starts
    its decay far enough over its noise for ISO 3382-1:2009, 5.3.2 to accept
    it. A value of ISO 3382-1:2009 is told apart from its neighbour by one just
    noticeable difference (Table A.1), and the data file says of each cell
    whether the reading lies within one of the printed value.
    """
    for cell in _PUBLISHED:
        if (cell["folder"], cell["source"]) != (folder, source):
            continue
        result = _analysed(folder, source, cell["analysis"], cell["decay_filtering"])
        name = cell["quantity"]
        band = _bands(result, [cell["band"]])[0]
        assert bool(getattr(result, f"{name}_valid")[band]) is cell["valid"], cell
        away = rir_records.jnds(name, getattr(result, name)[band], cell["published"])
        assert (abs(float(away)) <= 1.0) is cell["within_one_jnd"], cell


def test_the_flags_gained_have_a_published_value_beside_them() -> None:
    """All but one of the values printed for a record that gain a flag are within one.

    The one is the T30 of the St Nicholas Chapel at position R18 in the 50 Hz
    one-third octave, 1.3 just noticeable differences away. The octaves of
    OpenAIR are left out: its table for a space may belong to another receiver.
    """
    beyond = [
        (cell["source"].rsplit("/", 1)[-1], cell["quantity"], cell["band"])
        for cell in _PUBLISHED
        if cell["analysis"] == "third" and cell["valid"] and not cell["within_one_jnd"]
    ]
    assert beyond == [("S1-Do_R18.wav", "t30", 50)]
