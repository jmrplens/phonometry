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

from phonometry import room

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


#: The authors' values of ``Single_403a_1_RIR`` in the 6.3 kHz third octave,
#: from line 12122 of their results table (module docstring): T30 ISO, T20 ISO
#: and T60 by their AHM method, in seconds.
_LECTURE_ROOM_6300 = {"t30": 0.9526953892, "t20": 0.7665926656, "t60_ahm": 0.7170423955}


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_6300_hz_band_of_a_lecture_room_sounds_again(decay_filtering: str) -> None:
    """A loss the rule for a band that sounds again declares, above the oracle's range.

    In the 6.3 kHz third octave of ``Single_403a_1_RIR``, a record of 1.04 s,
    the band falls lowest 0.67 s after the direct sound and rises 13.5 dB
    over that level, for little more than a window, before it meets its
    background: ISO 3382-1:2009, 5.3.3 has no point there where the decay
    meets the noise, and no decay time is read within 10 dB of what the band
    holds from there on, 37.6 dB under its whole energy. Its T30 is NaN
    with the warning, where the analysis before that rule read 0.945 s,
    flagged valid: 0.8 % under the authors' T30 ISO of 0.953 s, a value
    lost that agreed with theirs. Their own per-band ISO columns hold
    outliers (module docstring), and their T20 ISO (0.767 s) and T60 AHM
    (0.717 s) of the band lie 16 % to 25 % under it, so that agreement
    proves nothing either way. The T20 stays, 0.763 s, flagged valid,
    within one JND of theirs.
    """
    ir, fs = rir_records.read("ace/Single_403a_1_RIR.wav")
    with pytest.warns(
        room.RoomAcousticsWarning, match="6.3k Hz band sounds again"
    ) as caught:
        result = room.room_parameters(
            ir, fs, (5000.0, 8000.0), 3, decay_filtering=decay_filtering
        )
    said = [str(warning.message) for warning in caught]
    assert any("falls lowest 0.66" in text for text in said), said
    assert any("37.6 dB under its whole energy" in text for text in said), said
    assert math.isnan(result.t30[1])
    assert not bool(result.t30_valid[1])
    assert bool(result.t20_valid[1])
    np.testing.assert_allclose(result.t20[1], 0.763, atol=0.002)
    assert abs(rir_records.jnds("t20", result.t20[1], _LECTURE_ROOM_6300["t20"])) <= 1.0
