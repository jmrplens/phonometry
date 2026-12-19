#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured records that sound again, whose bands meet their background first.

ISO 3382-1:2009, 5.3.3 integrates a band up to t1, where its decay line meets
the background noise, and leaves out what follows. In a record that sounds
again after its decay has met its background, a band that meets its own
background before the record sounds again has that point: it is read up to
it, and what it holds after t1 does not limit its decay times
(``test_a_band_keeps_clear_of_what_it_holds_after_the_record_sounds_again``
in ``tests/room/test_no_decay_records.py``). Read so, the 52 measured records
of the catalogue that sound again gain 15 T20, 18 T30 and 2 EDT in their
one-third octaves over a reading that kept every band 10 dB clear of all it
holds from where the record sounds again; four records move against that
reading, and each is held here with its reason:

- a Detmold stage record with artificial reverberation: one T20 that the
  limit of ISO 3382-2:2008, 7.3 now flags;
- an MIT classroom: C50 and D50 of five one-third octaves and two octaves;
- an OpenAIR space and a Detmold stage record: one value each moves beyond
  one just noticeable difference of the published one.

None of the four is committed: the Detmold deposit (CC BY 4.0) and the
OpenAIR space are pinned in ``tests/data/rir/detmold`` and
``tests/data/rir/openair`` beside what those folders commit, and the MIT IR
Survey states no licence (``tests/data/rir/mit-ir-survey``). Each test reads
the full set or skips and says where to get it; in CI they skip by design.
"""

from __future__ import annotations

import re
import warnings
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-local")

_REVC7 = (
    "SetA_SingleSources/Data/KonzertHaus/OpenArray/ArtificialReverb/C1S1R1_RevC7.wav"
)
_SOMMERTHEATER = "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R1.wav"
_PL001F1 = (
    "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
    "IR_EigenmikePL001F1_processed_Bformat.wav"
)
_CLASSROOM = "Audio/h039_Classroom_5txts.wav"


def _measured(
    dataset: oracle_data.LocalDataset,
    path: str,
    limits: tuple[float, float],
    fraction: int,
    decay_filtering: str,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The first channel of ``path``, analysed, and the text of each warning."""
    samples, fs = rir_records.read_local(dataset, path)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            channel, fs, limits, fraction, decay_filtering=decay_filtering
        )
    return result, [str(item.message) for item in caught]


def _sounds_again_at(advisories: list[str]) -> float:
    """The time the record-wide warning gives for the later sound, in s."""
    found = [
        re.search(r"The response sounds again ([0-9.]+) s after", text)
        for text in advisories
    ]
    times = [float(match.group(1)) for match in found if match]
    assert len(times) == 1, advisories
    return times[0]


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "valid"),
    [("time_reversed", 1.4431, True), ("forward", 1.3879, False)],
)
def test_a_t20_of_a_stage_with_artificial_reverberation_meets_the_limit_of_7_3(
    decay_filtering: str, t20: float, *, valid: bool
) -> None:
    """The 50 Hz one-third octave of the Konzerthaus with condition 7.

    The record sounds again 9.691 s after its direct sound. Forward, its
    50 Hz band read T20 1.389 s when kept clear of all it holds from there,
    flagged valid; read up to its own t1 it is 1.388 s, and the product of
    its bandwidth and T20 comes out at 15.999, under the 16 ISO 3382-2:2008,
    7.3 asks of forward analysis: flagged invalid, as on the analysis before
    either reading (1.383 s). Time-reversed it reads 1.443 s, flagged valid.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, _REVC7, (40.0, 63.0), 3, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(9.691)
    np.testing.assert_allclose(result.t20[1], t20, atol=5e-4)
    assert bool(result.t20_valid[1]) is valid
    assert result.bandwidth is not None
    product = float(result.bandwidth[1] * result.t20[1])
    assert (product > 16.0) is valid, product


def test_a_classroom_band_under_its_background_by_50_ms_reads_no_c50() -> None:
    """The bands of an MIT classroom from 125 Hz to 315 Hz, time-reversed.

    The record, 0.75 s long, sounds again 0.453 s after its direct sound;
    each of these bands meets its background long before that and is read
    up to its t1, with the noise of the band taken off each sample. Between 50 ms and 80 ms it lies
    under that noise, so the early curve at 50 ms, the late part of C50 and
    D50, holds less than nothing once the noise is off (-2.1e-11 against an
    early part of 6.5e-7 at 125 Hz): C50 and D50 are NaN, and C80, whose
    late part starts at 80 ms, reads. Kept clear of all they hold from
    where the record sounds again, these bands read C50 of 39.7 dB to
    45.2 dB and D50 of 1.000, as the analysis before either reading did. The
    octaves of 125 Hz and 250 Hz lose theirs alike; forward, each band reads
    both.
    """
    thirds, advisories = _measured(
        oracle_data.RIR_MIT, _CLASSROOM, (100.0, 400.0), 3, "time_reversed"
    )
    assert _sounds_again_at(advisories) == pytest.approx(0.453)
    lost = slice(1, 6)
    assert np.all(np.isnan(thirds.c50[lost]))
    assert np.all(np.isnan(thirds.d50[lost]))
    assert np.all(np.isfinite(thirds.c80[lost]))
    assert np.isfinite(thirds.c50[0])
    assert np.isfinite(thirds.c50[6])
    octaves, _ = _measured(
        oracle_data.RIR_MIT, _CLASSROOM, (125.0, 500.0), 1, "time_reversed"
    )
    assert np.all(np.isnan(octaves.c50[:2]))
    assert np.all(np.isnan(octaves.d50[:2]))
    assert np.isfinite(octaves.c50[2])
    forward, _ = _measured(
        oracle_data.RIR_MIT, _CLASSROOM, (100.0, 400.0), 3, "forward"
    )
    assert np.all(np.isfinite(forward.c50))
    assert np.all(np.isfinite(forward.d50))


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_t30_read_up_to_t1_lies_under_the_published_one(
    decay_filtering: str,
) -> None:
    """The 125 Hz octave of the first position of OpenAIR's P/L/001.

    The record sounds again 1.832 s after its direct sound, and its 125 Hz
    octave meets its background before that: read up to its t1, its T30 is
    1.064 s under either filtering, flagged valid, as the analysis before
    either reading read it. OpenAIR's page prints 1.22 s for the space
    (``_index/param_img/PL001-AP.png``, one table that names no position):
    the value lies 12.8 % under it, 2.6 just noticeable differences. Kept clear of all the
    band holds from where the record sounds again, it read 1.228 s, within
    one of the page; that reading runs the 5.3.3 line past t1, through what
    the band holds after it.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR, _PL001F1, (63.0, 250.0), 1, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(1.832)
    np.testing.assert_allclose(result.t30[1], 1.064, atol=1e-3)
    assert bool(result.t30_valid[1])
    assert rir_records.jnds("t30", result.t30[1], 1.22) == pytest.approx(
        -2.56, abs=0.02
    )


@pytest.mark.parametrize(
    ("decay_filtering", "ts_ms"),
    [("time_reversed", 15.10), ("forward", 11.78)],
)
def test_a_centre_time_of_a_stage_lies_under_the_published_one(
    decay_filtering: str, ts_ms: float
) -> None:
    """The 80 Hz one-third octave of the Sommertheater, receiver R1.

    The record sounds again 4.762 s after its direct sound. The deposit's
    ``StageParameters.xlsx`` publishes, in the sheet ``DSToriginalR1``,
    Ts 22.4 ms at 80 Hz. Forward, the band read 15.1 ms when kept clear of
    all it holds from where the record sounds again; read up to its own t1
    it is 11.8 ms, as the analysis before either reading read it (11.6 ms),
    1.06 just noticeable differences (10 ms) under the sheet where it was
    0.73. Time-reversed it reads 15.1 ms, where the analysis before either
    reading read 11.6 ms.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, _SOMMERTHEATER, (63.0, 100.0), 3, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(4.762)
    deposit = oracle_data.resolve(oracle_data.RIR_DETMOLD).path
    assert deposit is not None
    published = oracle_data.rirdata().xlsx_sheet(
        deposit / "SetA_SingleSources/Documentation/StageParameters.xlsx",
        "DSToriginalR1",
    )
    assert published["A6"] == 80.0
    assert published["K6"] == pytest.approx(0.0224421)
    np.testing.assert_allclose(result.ts[1] * 1e3, ts_ms, atol=0.01)
