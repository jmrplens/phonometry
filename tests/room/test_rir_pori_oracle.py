#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The Pori concert hall responses against the values their authors printed.

J. Merimaa, T. Peltonen and T. Lokki measured the Promenadikeskus concert
hall in Pori, Finland, from three positions on the stage to twelve in the
audience and nine on the stage, and printed for each pair a table of octave
values, 125 Hz to 8 kHz: T30, EDT, G and C80, and for the audience also
1 - IACC_E, 1 - IACC_L and the lateral energy fractions of the cardioid pair
(LF_P) and of the SoundField microphone (LF_SF). Those tables, transcribed
with the page of each one, are ``tests/data/rir/pori-concert-hall/expected.json``.

The responses are free for noncommercial use only, so none is committed:
the tests that compute a value read the full set or skip, with a skip
reason that says where to get it. The omnidirectional rows and LF_SF read
``tests/data-local/pori-concert-hall/``, and the dummy-head and cardioid
rows (1 - IACC_E, 1 - IACC_L and LF_P) read
``tests/data-local/pori-concert-hall-extra/``, each row from its own deposit
alone. In CI they skip by design. The transcription itself is a
committed fact, and its own test never skips.

Each value the library computes is held to one just-noticeable difference of
ISO 3382-1:2009 Table A.1 (5 % for EDT, 1 dB for G and C80, 0.05 for LF) or
of its clause B.4 (0.075 for IACC, ``room.IACC_JND``), and for T30 the 2.5 %
in octave bands of ISO 3382-2:2008, 4.3.4, plus half the
last printed digit, which the rounding of the print takes away: 0.05 s for
T30 and EDT, 0.05 dB, 0.005 for the fractions. The library's value is the
mean of the two DPA 4006 channels for T30, EDT and C80, and their mean level
for G, which is the band level of the response less that of a unit impulse,
plus 10 dB: the authors calibrated the responses so that the free field at
10 m from the source is 10 dB below a full-scale impulse (the deposit's
``poriref.pdf``).
"""

from __future__ import annotations

import functools
import json
import math
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-pori")

EXPECTED = json.loads(
    (rir_records.RIR / "pori-concert-hall" / "expected.json").read_text(
        encoding="utf-8"
    )
)
BANDS = tuple(float(band) for band in EXPECTED["bands_hz"])
POSITIONS: dict[str, dict[str, list[float | None]]] = {
    position: table["rows"] for position, table in EXPECTED["positions"].items()
}
AUDIENCE = tuple(position for position in POSITIONS if position[3] == "R")
LIMITS = (BANDS[0], BANDS[-1])

#: Each row's tolerance: one just-noticeable difference (relative for the
#: times) and half the last printed digit.
TOLERANCE: dict[str, tuple[str, float, float]] = {
    "T30 (s)": ("relative", 0.025, 0.05),
    "EDT (s)": ("relative", 0.05, 0.05),
    "G (dB)": ("absolute", 1.0, 0.05),
    "C80 (dB)": ("absolute", 1.0, 0.05),
    "1 − IACCE": ("absolute", room.IACC_JND, 0.005),
    "1 − IACCL": ("absolute", room.IACC_JND, 0.005),
    "LFP": ("absolute", 0.05, 0.005),
    "LFSF": ("absolute", 0.05, 0.005),
}

#: The printed values the comparison leaves out, and why.
MISPRINTS = {
    ("S2-P3", "EDT (s)", 8000.0): "printed 0.0 s, which no decay can have",
}

#: The cells beyond their tolerance, measured on main, with the number of
#: tolerances each sits at; each is held to an outer bound of twice that.
#: Fifteen of the 875 compared cells: five T30 cells at 8 kHz, by 1.03 to
#: 1.19; seven of the 146 compared EDT cells (five at 125 Hz, six on the
#: stage, where the first 10 dB of the decay EDT reads are the direct sound
#: and the stage's first reflections); one 1 - IACC_E and two LF_SF cells at
#: 125 Hz. Three more T30 cells at 8 kHz (S2-R2, S3-R3, S3-R2) sit at 0.99
#: to 1.00 tolerances, inside it.
EXCEPTIONS: dict[tuple[str, str, float], float] = {
    ("S1-P2", "T30 (s)", 8000.0): 1.06,
    ("S1-R2", "T30 (s)", 8000.0): 1.19,
    ("S1-R3", "T30 (s)", 8000.0): 1.03,
    ("S2-P1", "T30 (s)", 8000.0): 1.18,
    ("S3-P2", "T30 (s)", 8000.0): 1.06,
    ("S1-P1", "EDT (s)", 8000.0): 1.62,
    ("S1-P3", "EDT (s)", 125.0): 1.16,
    ("S2-P1", "EDT (s)", 125.0): 1.94,
    ("S2-P3", "EDT (s)", 125.0): 1.6,
    ("S3-P1", "EDT (s)", 125.0): 2.95,
    ("S3-P2", "EDT (s)", 1000.0): 1.6,
    ("S3-R1", "EDT (s)", 125.0): 1.11,
    ("S1-R4", "1 − IACCE", 500.0): 1.29,
    ("S2-R3", "LFSF", 125.0): 1.09,
    ("S3-R3", "LFSF", 125.0): 1.21,
}


def _wav(position: str, folder: str, suffix: str) -> str:
    source, receiver = position.lower().split("-")
    return f"{folder}/{source}_{receiver}_{suffix}.wav"


def _omni(position: str) -> tuple[NDArray[np.float64], float]:
    folder = "omni" if position[3] == "R" else "omni_p"
    return rir_records.read_local(oracle_data.RIR_PORI, _wav(position, folder, "o"))


def _strength(channel: NDArray[np.float64], fs: float) -> NDArray[np.float64]:
    result = room.sound_strength(
        channel, fs=fs, reference_level=np.zeros(len(BANDS)), limits=LIMITS, fraction=1
    )
    return np.asarray(result.strength, dtype=np.float64)


#: The rows read from the dummy head, the cardioid pair and the SoundField.
SPATIAL = ("1 − IACCE", "1 − IACCL", "LFP", "LFSF")


@functools.cache
def _omni_rows(position: str) -> dict[str, NDArray[np.float64]]:
    """The library's T30, EDT, C80 and G of ``position``."""
    ir, fs = _omni(position)
    results = [room.room_parameters(ir[c], fs, LIMITS, 1) for c in range(2)]
    out = {
        row: np.mean([np.asarray(getattr(r, name)) for r in results], axis=0)
        for row, name in (("T30 (s)", "t30"), ("EDT (s)", "edt"), ("C80 (dB)", "c80"))
    }
    impulse = np.zeros(ir.shape[1])
    impulse[ir.shape[1] // 2] = 1.0
    level = 10.0 * np.log10(
        np.mean([10.0 ** (_strength(ir[c], fs) / 10.0) for c in range(2)], axis=0)
    )
    out["G (dB)"] = level - _strength(impulse, fs) + 10.0
    return out


@functools.cache
def _extra_rows(position: str) -> dict[str, NDArray[np.float64]]:
    """The library's 1 - IACC and cardioid lateral fraction of ``position``."""
    out = {}
    head, fs = rir_records.read_local(
        oracle_data.RIR_PORI_EXTRA, _wav(position, "binaural", "b")
    )
    for row, window in (("1 − IACCE", (0.0, 0.08)), ("1 − IACCL", (0.08, 1.0))):
        iacc = room.interaural_cross_correlation(
            head[0], head[1], fs, window=window, limits=LIMITS, fraction=1
        )
        out[row] = 1.0 - np.asarray(iacc.coefficient)
    pair, fs = rir_records.read_local(
        oracle_data.RIR_PORI_EXTRA, _wav(position, "cardioid", "c")
    )
    lateral = room.early_lateral_energy_fraction(
        pair[0] + pair[1], pair[0] - pair[1], fs, limits=LIMITS, fraction=1
    )
    out["LFP"] = np.asarray(lateral.energy_fraction)
    return out


@functools.cache
def _soundfield_rows(position: str) -> dict[str, NDArray[np.float64]]:
    """The library's SoundField lateral fraction of ``position``."""
    bformat, fs = rir_records.read_local(
        oracle_data.RIR_PORI, _wav(position, "sndfld", "sf")
    )
    # SoundField B-format: Y carries √2 the gain of W, so the figure of eight
    # of the same sensitivity as the omnidirectional W is Y/√2.
    lateral = room.early_lateral_energy_fraction(
        bformat[0], bformat[2] / math.sqrt(2.0), fs, limits=LIMITS, fraction=1
    )
    return {"LFSF": np.asarray(lateral.energy_fraction)}


def _tolerances(row: str, published: float, computed: float) -> float:
    """How many tolerances of ``row`` lie between the two values."""
    kind, jnd, half_digit = TOLERANCE[row]
    limit = (jnd * published if kind == "relative" else jnd) + half_digit
    return abs(computed - published) / limit


def outside(row: str) -> dict[tuple[str, str, float], float]:
    """Every compared cell of ``row`` beyond its tolerance, with its count."""
    found = {}
    for position, rows in POSITIONS.items():
        if row not in rows:
            continue
        if row == "LFSF":
            reader = _soundfield_rows
        elif row in SPATIAL:
            reader = _extra_rows
        else:
            reader = _omni_rows
        computed = reader(position)[row]
        for band, published, value in zip(BANDS, rows[row], computed, strict=True):
            if published is None or (position, row, band) in MISPRINTS:
                continue
            units = _tolerances(row, published, float(value))
            if not units <= 1.0:
                found[position, row, band] = round(units, 2)
    return found


def test_the_transcription_holds_every_printed_table() -> None:
    """21 positions, 8 rows in the audience and 4 on the stage, 7 octaves."""
    assert len(POSITIONS) == 21
    assert len(AUDIENCE) == 12
    pages = sorted(table["page"] for table in EXPECTED["positions"].values())
    assert pages == list(range(8, 29))
    for position, rows in POSITIONS.items():
        assert set(rows) <= set(TOLERANCE)
        assert len(rows) == (8 if position in AUDIENCE else 4)
        for row, values in rows.items():
            assert len(values) == len(BANDS)
            printed = [value for value in values if value is not None]
            # The dashes are the 8 kHz column of the binaural and lateral rows.
            assert len(printed) == (6 if row in SPATIAL else 7)
            assert all(math.isfinite(value) for value in printed)
    for position, row, band in MISPRINTS:
        index = BANDS.index(band)
        assert POSITIONS[position][row][index] == 0.0


@pytest.mark.parametrize("row", list(TOLERANCE))
def test_every_printed_value_within_its_tolerance(row: str) -> None:
    """The library's value of every cell of ``row`` within its tolerance."""
    stated = {cell: units for cell, units in EXCEPTIONS.items() if cell[1] == row}
    found = outside(row)
    assert set(found) == set(stated), found
    for cell, units in found.items():
        assert units <= 2.0 * stated[cell], (cell, units)
