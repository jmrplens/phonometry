#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Reverberation times of fourteen office and lecture room responses against ACE.

Source: J. Eaton, N. D. Gaubitch, A. H. Moore and P. A. Naylor, the ACE
Challenge corpus, Zenodo, DOI 10.5281/zenodo.6257551; see
``tests/data/rir/ace``. Seven rooms of Imperial College London, each measured
in two configurations; the single-channel set holds one 16-bit response per
room and configuration, 0.52 s to 5 s long. The Zenodo record describes that
set as "Single-channel (based on cruciform channel 1)", and the corpus'
results table gives the authors' ISO 3382 T20 and T30 per third octave for
channel 1 of configuration ``Crucif``, which ``expected.json`` transcribes
with each value's line.

The authors' per-band values hold outliers (in the lobby at 1 kHz their T30
is 7.85 s where their T20 is 0.99 s), so the oracle is the set of cells,
from 100 Hz to 5 kHz, where the authors' own T20 and T30 agree within 10 %:
145 cells of 252. That filter reads the authors' data alone, never the
library's. No clause gives it, so the module holds a floor, not every cell:
the number of cells within one JND (5 %, ISO 3382-2:2008, 4.3.4) may not fall
and the number the library leaves NaN may not rise, both at what the library
measures on 9c2bfa016:

- T20: 132 of 145 within one JND, 2 NaN;
- T30: 117 of 145 within one JND, 26 NaN (the shortest records hold too little
  decay for 35 dB).
"""

from __future__ import annotations

import functools
import json
import math

import numpy as np
import pytest
import rir_records

#: The tests share one measurement of the fourteen responses (rule T19).
pytestmark = pytest.mark.xdist_group("rir-ace")

_EXPECTED = json.loads(
    (rir_records.RIR / "ace" / "expected.json").read_text(encoding="utf-8")
)
_RECORDS = sorted(name for name in _EXPECTED if name.startswith("Single_"))

#: The authors' T20 and T30 of a cell agree within this fraction for the
#: cell to count (module docstring).
_AGREEMENT = 0.10

#: The floor of cells within one JND and the ceiling of NaN cells, per
#: quantity, measured on 9c2bfa016 (module docstring).
_CELLS = 145
_FLOOR = {"t20": 132, "t30": 117}
_CEILING_NAN = {"t20": 2, "t30": 26}


@functools.cache
def _counts() -> dict[str, tuple[int, int, int]]:
    """Per quantity: the cells, those within one JND, and those left NaN."""
    counts = {"t20": [0, 0, 0], "t30": [0, 0, 0]}
    for name in _RECORDS:
        record = _EXPECTED[name]
        ir, fs = rir_records.read(f"ace/{name}.wav")
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == [], name
        centres = np.asarray(result.frequencies, dtype=float)
        for band in record["T20"]:
            t20 = record["T20"][band]["value"]
            t30 = record["T30"][band]["value"]
            if abs(t30 / t20 - 1.0) > _AGREEMENT:
                continue
            i = int(np.argmin(np.abs(centres - float(band))))
            for quantity, published in (("t20", t20), ("t30", t30)):
                value = float(getattr(result, quantity)[i])
                counts[quantity][0] += 1
                if not math.isfinite(value):
                    counts[quantity][2] += 1
                elif abs(rir_records.jnds(quantity, value, published)) <= 1.0:
                    counts[quantity][1] += 1
    return {quantity: (a, b, c) for quantity, (a, b, c) in counts.items()}


def test_the_corpus_tables_name_fourteen_records_two_per_room() -> None:
    assert len(_RECORDS) == 14
    rooms = {_EXPECTED[name]["room"] for name in _RECORDS}
    assert len(rooms) == 7
    assert {_EXPECTED[name]["rows"] for name in _RECORDS} == {"Crucif, channel 1"}


@pytest.mark.parametrize("quantity", ["t20", "t30"])
def test_the_cells_within_one_jnd_do_not_fall(quantity: str) -> None:
    cells, within, nan = _counts()[quantity]
    assert cells == _CELLS
    assert within >= _FLOOR[quantity], within
    assert nan <= _CEILING_NAN[quantity], nan
