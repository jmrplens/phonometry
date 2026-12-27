#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured responses that end over the background they hold before their sound.

Of the 338 omnidirectional responses of the Great Hall and the Octagon in the
C4DM set, 18 end more than 10 dB over what they hold before the direct sound: a
low sound wanders under the decay and is louder at the end of the record. ISO
3382-1:2009, 4.2.2.3 asks for "the final background level following the decay",
and none of the 18 shows it. In four of them, all of the Great Hall, the octave at
125 Hz rises to that end from a lower stretch, and is read as the record cut
there. So is the one-third octave at 160 Hz of the 18, and the one at 125 Hz of
some.

No author prints a value of these responses, and nothing in a record tells what
belongs to the room. What is held is what the reading is said to be: that of the
record cut where the warning says, against the same record with its last samples
taken away and nothing told of them, and a cut after which the band rises, by a
filter that is not the library's. The values below are the library's own, kept so
that a change is seen. What supports them is the rest of the set: of its fifteen
responses whose 125 Hz octave decays 15 dB or more along a line, half read a
centre time of 77 ms or less and nine in ten one of 0.22 s or less, where the
whole records of these four held 0.48 s to 0.65 s.

One response of the Ron Cooke Hub in OpenAIR ends over its background too, and
231 zeros follow it, as they would follow a window laid over its decay.

The responses are read from the sets ``tests/data/rir/c4dm-isophonics`` and
``tests/data/rir/openair-local`` pin and download, and the tests skip without
them.
"""

from __future__ import annotations

import re
import warnings
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np
import oracle_data
import pytest
import rir_records
from scipy import signal

from phonometry import room
from phonometry.room import _decay

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from phonometry.room import DecayFiltering

pytestmark = pytest.mark.xdist_group("rir-local")

_CUT = re.compile(
    r"rises to the level it ends at .* The record is cut ([0-9.]+) s after"
)


class _Band(NamedTuple):
    """A band read before it rises, with what the whole record holds.

    :ivar cut: Where the record is cut, in seconds from the direct sound.
    :ivar clarity: C80 in dB, on the cut record and on the whole one.
    :ivar centre: Centre time in ms, on both.
    """

    position: str
    fraction: Literal[1, 3]
    nominal: float
    decay_filtering: DecayFiltering
    cut: float
    clarity: tuple[float, float]
    centre: tuple[float, float]


_BANDS = (
    _Band("x04y11", 1, 125, "forward", 1.546, (2.05, -2.43), (124.8, 652.4)),
    _Band("x07y02", 1, 125, "time_reversed", 1.451, (-3.83, -5.83), (179.4, 550.1)),
    _Band("x07y02", 1, 125, "forward", 1.482, (-3.97, -5.83), (198.4, 550.1)),
    _Band("x07y04", 1, 125, "forward", 1.081, (1.70, -2.24), (109.5, 524.9)),
    _Band("x09y00", 1, 125, "time_reversed", 0.999, (-1.26, -4.21), (105.6, 476.9)),
    _Band("x04y11", 3, 125, "time_reversed", 0.589, (4.80, -2.72), (75.5, 800.2)),
    _Band("x07y04", 3, 160, "time_reversed", 1.550, (0.34, -1.36), (149.8, 442.7)),
    _Band("x09y00", 3, 160, "forward", 1.534, (-1.17, -1.73), (138.8, 265.0)),
)

_EACH_BAND = pytest.mark.parametrize(
    "band",
    _BANDS,
    ids=[
        f"{b.position}, {b.nominal:g} Hz, 1/{b.fraction}, {b.decay_filtering}"
        for b in _BANDS
    ],
)


def _measured(
    samples: NDArray[np.float64], fs: float, band: _Band
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """``room_parameters`` of the band, and the text of each warning it gave."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            samples,
            fs,
            limits=(0.98 * band.nominal, 1.02 * band.nominal),
            fraction=band.fraction,
            decay_filtering=band.decay_filtering,
        )
    return result, [str(warning.message) for warning in caught]


@_EACH_BAND
def test_a_band_that_rises_to_its_end_is_read_before_it(
    monkeypatch: pytest.MonkeyPatch, band: _Band
) -> None:
    """C80 and Ts are those of the cut record, and the warning says where."""
    samples, fs = rir_records.read_local(
        oracle_data.RIR_C4DM, f"greathall/Omni/{band.position}.wav"
    )
    result, advisories = _measured(samples, fs, band)
    (cut,) = (float(found[1]) for text in advisories if (found := _CUT.search(text)))
    assert cut == pytest.approx(band.cut, abs=0.001)
    assert float(result.c80[0]) == pytest.approx(band.clarity[0], abs=0.01)
    assert 1000.0 * float(result.ts[0]) == pytest.approx(band.centre[0], abs=0.1)
    # No decay time is read within 10 dB of what was left out.
    assert not result.t20_valid[0]
    assert not result.t30_valid[0]

    monkeypatch.setattr(
        _decay._BandReader, "before_it_rises", lambda *_, **__: iter(())
    )
    whole, _ = _measured(samples, fs, band)
    assert float(whole.c80[0]) == pytest.approx(band.clarity[1], abs=0.01)
    assert 1000.0 * float(whole.ts[0]) == pytest.approx(band.centre[1], abs=0.1)


@_EACH_BAND
def test_a_band_read_before_it_rises_reads_as_the_record_cut_there(
    band: _Band,
) -> None:
    """C80 and Ts are those of a record that ends at the sample the warning names.

    That record holds nothing of what follows, so it says nothing of a rise. The
    warning gives the cut to a millisecond, and half of one moves the end of the
    band by 24 samples: up to 0.026 dB of C80 and 0.95 ms of Ts here, against the
    1 dB and 10 ms of Table A.1. At the sample itself the two readings lie within
    0.0002 dB and 0.002 ms, what the offset of a shorter background moves.

    The last tenth of the band stands over twice the tenth around the cut, or the
    one that ends at it, in the energy a Butterworth filter delivers.
    """
    samples, fs = rir_records.read_local(
        oracle_data.RIR_C4DM, f"greathall/Omni/{band.position}.wav"
    )
    result, advisories = _measured(samples, fs, band)
    (cut,) = (float(found[1]) for text in advisories if (found := _CUT.search(text)))
    stop = _decay.broadband_onset(samples, fs).index + round(cut * fs)
    short, others = _measured(samples[:stop], fs, band)
    assert not any("rises to the level" in text for text in others)
    assert float(result.c80[0]) == pytest.approx(float(short.c80[0]), abs=0.03)
    assert float(result.ts[0]) == pytest.approx(float(short.ts[0]), abs=1e-3)

    half = 2.0 ** (0.5 / band.fraction)
    edges = (band.nominal / half, band.nominal * half)
    sos = signal.butter(4, edges, "bandpass", fs=fs, output="sos")
    power = signal.sosfiltfilt(sos, samples - np.mean(samples)) ** 2
    tenth = samples.size // 10
    lowest = min(
        float(np.mean(power[first : first + tenth]))
        for first in (stop - tenth, stop - tenth // 2)
    )
    assert float(np.mean(power[-tenth:])) > 2.0 * lowest


@pytest.mark.parametrize("position", ["x04y11", "x07y04"])
def test_the_two_filterings_can_read_one_band_apart(position: str) -> None:
    """Declared: the 125 Hz octave is cut filtered forward and not reversed.

    The question is put to the band as each filtering delivers it, and the two
    stand on either side of an answer: reversed, the octave keeps the whole
    record and the warning says so.
    """
    samples, fs = rir_records.read_local(
        oracle_data.RIR_C4DM, f"greathall/Omni/{position}.wav"
    )
    with pytest.warns(room.RoomAcousticsWarning, match="No decay could be told"):
        result = room.room_parameters(samples, fs, limits=(120.0, 130.0), fraction=1)
    assert float(result.ts[0]) > 0.5


#: A response of the Ron Cooke Hub, in B-format, that zeros follow.
_RON_COOKE = (
    "extracted/ron-cooke-hub-university-york/ron-cooke-hub-university-york/"
    "ron-cooke-hub-university-york/b-format/tstr_ir.wav"
)


@pytest.mark.parametrize(
    ("decay_filtering", "others"), [("time_reversed", 2), ("forward", 3)]
)
def test_a_measured_record_that_zeros_follow_keeps_its_samples(
    decay_filtering: DecayFiltering, others: int
) -> None:
    """Its octaves hold what they held, and the level one met is said.

    The decay line of the 250 Hz octave meets the level the record ends at, which
    nothing shows to be its background. C80 and Ts are those of the samples, as
    they were before that was said, and every decay time stays valid.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, _RON_COOKE)
    omni = np.ascontiguousarray(samples[0])
    assert omni.size - _decay.live_length(omni) == 231
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            omni, fs, limits=(125.0, 4000.0), decay_filtering=decay_filtering
        )
    np.testing.assert_allclose(
        result.c80, [12.080, 7.069, 5.318, 6.786, 3.154, 3.174], atol=0.01
    )
    np.testing.assert_allclose(
        1000.0 * result.ts, [22.17, 50.39, 60.60, 50.15, 76.58, 74.74], atol=0.1
    )
    assert result.edt_valid.all()
    assert result.t20_valid.all()
    (text,) = [str(warning.message) for warning in caught]
    assert text.startswith(
        f"The decay line of the 250 Hz band, the lowest of {others} such bands, met "
        "the level the band ends at"
    )
