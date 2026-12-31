#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Early decay times of measured rooms over twice T20, and the line under them.

ISO 3382-1:2009, A.2.2 reads the early decay time from the line of least squares
of the first 10 dB, and Clause 6 a decay time from a curve that follows
"approximately a straight line". A direct sound that falls bends that line and
shortens the time, which is the early decay time of a place near the source. A
value over twice the T20 of its band on a bent line is a regression over a shelf
and a step, and ``edt_valid`` is false there: two times and 300 permille of
non-linearity, both levels of the library, asked together. Over three times it
is false on any line.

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

The octave at 8 kHz of that take in the Whispering Gallery reads a T30 of 1.8 s
beside a T20 of 4.2 s, which no decay does (``t30_valid``).

A line can also be straight and not be of the band. The same take in the
Whispering Gallery reads a T20 of 25 s in its one-third octave at 50 Hz, flagged
valid: a resonance at 60.7 Hz, over the upper edge of the band.

The records are read from the full sets the folders of ``tests/data/rir`` pin
and download, and the tests skip without them.
"""

from __future__ import annotations

import dataclasses
import functools
import warnings
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np
import oracle_data
import pytest
import reference_chains
import rir_records
from scipy import signal

from phonometry import room

if TYPE_CHECKING:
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

    Without the line the five up to three times their T20 are flagged valid: the
    range suffices and each band resolves its decay, so the flag that is off is
    off for the line alone. The three over three times, all in the Whispering
    Gallery, are not valid on any line.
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
    assert bool(alone.edt_valid[0]) is (band.edt <= 3.0 * band.t20)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_t30_far_under_its_t20_is_not_flagged_beside_it(
    decay_filtering: DecayFiltering,
) -> None:
    """A T30 of 1.83 s stood valid beside a T20 of 4.18 s that was not.

    The curve of the octave at 8 kHz in the Whispering Gallery falls 16 dB in
    26 ms and 2 dB in the next 180 ms, and at 0.30 s, where the last strong
    arrival has passed, 6 dB at once. A Butterworth filter run forward and the
    mean of the last tenth of the record taken off give the same pair: it is the
    curve that is steeper further down, and no line stands there for one decay.
    """
    x, fs = _samples("St Paul's gallery")
    with pytest.warns(
        room.RoomAcousticsWarning,
        match="T20 in the 8k Hz band is 4.1. s and T30 1.83 s: the decay curve "
        "falls faster further down",
    ):
        read = room.room_parameters(
            x, fs, limits=(7900.0, 8100.0), decay_filtering=decay_filtering
        )
    band = reference_chains.forward_band(x, fs, reference_chains.octave(8000.0))
    curve = reference_chains.decay_curve_less_background_db(
        band[reference_chains.onset(x) :]
    )
    t20, t30 = (
        reference_chains.line_time(curve, fs, -5.0, stop) for stop in (-25.0, -35.0)
    )
    assert t20 > 2.0 * t30
    assert float(read.t20[0]) == pytest.approx(t20, rel=0.08)
    assert float(read.t30[0]) == pytest.approx(t30, rel=0.02)
    assert read.nonlinearity_t30 is not None
    assert float(read.nonlinearity_t30[0]) < 300.0
    assert not bool(read.t20_valid[0])
    assert not bool(read.t30_valid[0])


@pytest.mark.parametrize(
    ("decay_filtering", "t20"), [("time_reversed", 25.0), ("forward", 24.6)]
)
def test_a_resonance_beside_the_band_gives_it_a_valid_t20(
    decay_filtering: DecayFiltering, t20: float
) -> None:
    """Declared: the 50 Hz one-third octave reads what lies over its edge.

    From 1 s to 12 s after the direct sound, more than nine tenths of what a
    band filter of the same order delivers lies between 59.7 Hz and 61.7 Hz and
    less than a tenth between the edges of the band, 44.7 Hz and 56.2 Hz, because
    in the response before the filter that line stands more than 37 dB over all
    that lies between them. The band says so in what it withholds: it holds too
    little beside the rest of the response to read an EDT, C50, D50 or Ts.
    """
    x, fs = _samples("St Paul's gallery")
    with pytest.warns(
        room.RoomAcousticsWarning,
        match="The 50 Hz band holds too little beside the rest of the response to "
        "read EDT, C50, D50 and Ts",
    ):
        read = room.room_parameters(
            x, fs, limits=(49.0, 51.0), fraction=3, decay_filtering=decay_filtering
        )
    assert float(read.t20[0]) == pytest.approx(t20, abs=0.05)
    assert bool(read.t20_valid[0])

    edges = reference_chains.third_octave(1000.0 * 10.0**-1.3)
    ring = reference_chains.filter_response(
        *reference_chains.BandFilter(edges, 12, fs, int(4.0 * fs))
    )
    band = signal.fftconvolve(x, ring)[: x.size]
    onset = reference_chains.onset(x)
    for start, end in ((1.0, 4.0), (4.0, 8.0), (8.0, 12.0)):
        held = slice(onset + round(start * fs), onset + round(end * fs))
        window = np.hanning(held.stop - held.start)
        hz = np.fft.rfftfreq(window.size, 1.0 / fs)
        line = (hz >= 59.7) & (hz <= 61.7)
        inside = (hz >= edges[0]) & (hz < edges[1])
        out, into = (
            np.abs(np.fft.rfft(part[held] * window)) ** 2 for part in (band, x)
        )
        assert np.sum(out[line]) > 0.9 * np.sum(out)
        assert np.sum(out[inside]) < 0.1 * np.sum(out)
        assert np.sum(into[line]) > 10.0**3.7 * np.sum(into[inside])
