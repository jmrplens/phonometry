#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Early decay times of measured rooms over twice T20, and the line under them.

ISO 3382-1:2009, A.2.2 reads the early decay time from the line of least squares
of the first 10 dB, and Clause 6 a decay time from a curve that follows
"approximately a straight line". A direct sound that falls bends that line and
shortens the time, which is the early decay time of a place near the source. A
value over twice the T20 of its band on a bent line is a regression over a shelf
and a step, and ``edt_valid`` is false there: two times and 300 permille of
non-linearity, both levels of the library, asked together.

The records on either side of the two levels are read here. Those flagged no
more:

- St. Paul's Cathedral, the first take of position P7, in the Whispering
  Gallery: three one-third octaves read 15 s to 17 s, where the T20 of their
  bands is 2 s to 5 s, and the octave at 1 kHz 13 s for 5.4 s.
- St. Margaret's Church, York, and the Tyndall Bruce Monument, in the octave at
  8 kHz: 1.80 s and 0.90 s, where OpenAIR's table for each space, which names no
  response, prints 0.59 s and 0.11 s.

Those that keep their flag: the St. Nicholas Chapel at 63 Hz, whose authors
print the value read within one just noticeable difference at 1.95 times T20,
and a meeting room of the ACE set at 200 Hz, over twice its T20 on a line of
155 permille.

The records are read from the full sets the folders of ``tests/data/rir`` pin
and download, and the tests skip without them.
"""

from __future__ import annotations

import dataclasses
import functools
import warnings
from typing import TYPE_CHECKING, Literal, NamedTuple

import oracle_data
import pytest
import rir_records

from phonometry import room

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

    from phonometry.room import DecayFiltering

pytestmark = pytest.mark.xdist_group("rir-local")

_CHURCH = "st-margarets-church-national-centre-early-music/"
_MONUMENT = "tyndall-bruce-monument/"

#: The records, by the name :data:`_BANDS` gives them.
_RECORDS: dict[str, tuple[oracle_data.LocalDataset, str]] = {
    "St Paul's gallery": (
        oracle_data.RIR_OPENAIR_LOCAL,
        "extracted/st-pauls-cathedral/st-pauls-cathedral/b-format/"
        "bformat_P7T1 - WG Facing (33).wav",
    ),
    "St Margaret's R13": (
        oracle_data.RIR_OPENAIR_LOCAL,
        f"extracted/{_CHURCH * 3}b-format/r13_2nd_configuration.wav",
    ),
    "Tyndall Bruce": (
        oracle_data.RIR_OPENAIR_LOCAL,
        f"extracted/{_MONUMENT * 3}b-format/tyndall_bruce_b_format.wav",
    ),
    "St Nicholas R12": (
        oracle_data.RIR_STNICHOLAS,
        "Nikolauskapelle_Source3_BRIR/S3-Do_R12.wav",
    ),
    "ACE meeting room": (
        oracle_data.RIR_ACE,
        "Single/Meeting_Room_1/1/Single_503_1_RIR.wav",
    ),
}


class _Band(NamedTuple):
    """An early decay time, the T20 of its band and the line it is read from."""

    record: str
    fraction: Literal[1, 3]
    nominal: float
    edt: float
    t20: float
    nonlinearity: float
    valid: bool


_BANDS = (
    _Band("St Paul's gallery", 1, 1000, 13.156, 5.407, 676.1, valid=False),
    _Band("St Paul's gallery", 3, 1250, 15.479, 4.501, 754.5, valid=False),
    _Band("St Paul's gallery", 3, 3150, 16.840, 2.312, 825.3, valid=False),
    _Band("St Paul's gallery", 3, 4000, 15.438, 2.182, 756.0, valid=False),
    _Band("St Margaret's R13", 1, 8000, 1.797, 0.707, 485.5, valid=False),
    _Band("Tyndall Bruce", 1, 8000, 0.904, 0.363, 823.9, valid=False),
    _Band("St Nicholas R12", 3, 63, 5.997, 3.078, 61.2, valid=True),
    _Band("ACE meeting room", 3, 200, 0.995, 0.487, 155.5, valid=True),
)


@functools.lru_cache(maxsize=2)
def _samples(record: str) -> tuple[NDArray[np.float64], float]:
    """The first channel of a record."""
    samples, fs = rir_records.read_local(*_RECORDS[record])
    return (samples if samples.ndim == 1 else samples[0]), fs


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    "band",
    _BANDS,
    ids=[f"{b.record}, {b.nominal:g} Hz, 1/{b.fraction}" for b in _BANDS],
)
def test_an_early_decay_far_over_its_t20_is_flagged_by_its_line(
    band: _Band, decay_filtering: DecayFiltering
) -> None:
    """The value is given in every band, and T20 is valid in all of them.

    Without the line the eight are flagged valid: the range suffices and each
    band resolves its decay, so the flag that is off is off for the line alone.
    """
    x, fs = _samples(band.record)
    with warnings.catch_warnings():
        # St. Margaret's Church, whose bands end in gates; the others raise none.
        warnings.filterwarnings(
            "ignore",
            message="The record ends under the background its decay met",
            category=room.RoomAcousticsWarning,
        )
        read = room.room_parameters(
            x,
            fs,
            limits=(0.98 * band.nominal, 1.02 * band.nominal),
            fraction=band.fraction,
            decay_filtering=decay_filtering,
        )
    assert read.nonlinearity_edt is not None
    assert read.edt.size == 1
    assert float(read.edt[0]) == pytest.approx(band.edt, rel=1e-3)
    assert float(read.t20[0]) == pytest.approx(band.t20, rel=0.02)
    assert float(read.nonlinearity_edt[0]) == pytest.approx(band.nonlinearity, abs=1.0)
    assert bool(read.t20_valid[0])
    assert bool(read.edt_valid[0]) is band.valid
    alone = dataclasses.replace(read, nonlinearity_edt=None)
    assert bool(alone.edt_valid[0])
