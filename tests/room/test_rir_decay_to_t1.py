#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured records that sound again, whose bands meet their background first.

ISO 3382-1:2009, 5.3.3 integrates a band up to t1, where its decay line meets
the background noise, and leaves out what follows. In a record that sounds
again after its decay has met its background, a band that meets its own
background before the record sounds again has that point: it is read up to
it, and what it holds after t1 enters neither its integral nor its clarity,
while its decay times still keep 10 dB clear of the energy it holds of the
record's later sounds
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

Three more records hold what a band integrated whole to its last sample keeps
clear of: an outdoor site of OpenAIR's Koli National Park, whose 63 Hz octave
holds a plateau until the later sound and keeps clear of the tail it has as
one decay of the whole record; C4DM's Great Hall, whose octaves from 500 Hz to
2 kHz still decay along their line when the record sounds again and keep
their T30; and Creswell Crags across the water, whose 63 Hz and 125 Hz
octaves leave their line at the end of the record and read no EDT.

None of these records is committed: the Detmold deposit (CC BY 4.0) and the
OpenAIR spaces are pinned in ``tests/data/rir/detmold`` and
``tests/data/rir/openair`` beside what those folders commit, the C4DM
responses (CC BY-NC-SA 4.0) in ``tests/data/rir/c4dm-isophonics``, and the
MIT IR Survey states no licence (``tests/data/rir/mit-ir-survey``). Each test reads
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


_KOLI = (
    "extracted/koli-national-park-winter/koli-national-park-winter/"
    "koli-national-park-winter/b-format/koli_snow_site4_1way_bformat.wav"
)
_ACROSS_THE_WATER = (
    "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
    "3_r_rhcbottom_s_acrosswater.wav"
)
_GREAT_HALL = "greathall/Omni/x05y10.wav"


@pytest.mark.parametrize(
    ("decay_filtering", "level"),
    [("time_reversed", -22.288), ("forward", -25.665)],
)
def test_an_outdoor_band_held_until_the_record_sounds_again_reads_no_decay_time(
    decay_filtering: str, level: float
) -> None:
    """The 63 Hz octave of the fourth site of Koli National Park in winter.

    The record sounds again 3.44 s after its direct sound. The band falls
    30 dB within 0.1 s, then holds a fading plateau about 15 dB over its
    last tenth until that sound, and never meets its noise before it: it
    is integrated whole to its last sample. Read as one decay of the whole
    record, as 5.3.3 reads a record that does not sound again, it no longer
    follows its line where the record ends, and the decay it lacks there
    lies 22.3 dB (25.7 dB forward) under its whole energy: neither T20 nor
    T30 is read, as the analysis that read the record as one decay read
    none. Integrated whole with no such floor, it read the plateau as its
    decay, T20 26.79 s and T30 17.67 s time-reversed (23.10 s and 17.03 s
    forward), flagged valid, where OpenAIR prints T30 0.18 s at 62.5 Hz
    for the space (one table that names no response) and the record's own
    EDT there is 0.13 s.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR, _KOLI, (63.0, 125.0), 1, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(3.438, abs=0.001)
    assert np.isnan(result.t20[0])
    assert np.isnan(result.t30[0])
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t30"),
    [
        ("time_reversed", (2.372, 2.398, 2.300)),
        ("forward", (2.377, 2.398, 2.300)),
    ],
)
def test_a_hall_band_still_decaying_when_the_record_sounds_again_keeps_its_t30(
    decay_filtering: str, t30: tuple[float, float, float]
) -> None:
    """The octaves from 500 Hz to 2 kHz of C4DM's Great Hall, position x05y10.

    The record sounds again in a rumble of its 125 Hz octave 1.49 s to
    1.65 s after its direct sound, 14 dB over that octave's decay; the
    octaves from 500 Hz to 2 kHz hold none of it and fall smoothly to 85 dB
    under their start. What they hold from the rumble on is their own
    decay, which follows its line before and after: continued, it holds
    all of it, and the later sound holds none of those bands. Taken for the
    later sound, their own curve 40.6 dB to 42.5 dB under their start
    withheld their T30; they read 2.372 s, 2.398 s and 2.300 s, 2.8 %, 2.9 %
    and 1.8 % under the 2.440 s, 2.469 s and 2.341 s of the analysis that
    read the record as one decay, within one just noticeable difference.
    """
    result, advisories = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL, (500.0, 2000.0), 1, decay_filtering
    )
    assert _sounds_again_at(advisories) > 1.4
    assert result.t30_valid.all()
    np.testing.assert_allclose(result.t30, t30, atol=5e-4)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_cave_band_that_leaves_its_line_reads_no_early_decay_time(
    decay_filtering: str,
) -> None:
    """The 63 Hz and 125 Hz octaves of Creswell Crags across the water.

    Both lie 10 dB or more under their decay line where the record ends,
    and add no tail C: the decay the record lacks there lies 12.6 dB and
    15.4 dB under their whole energy (12.3 dB and 15.7 dB forward), and no
    decay time is read within 10 dB of it, their EDT included, as the
    analysis that added the tail to the early curve read none. With no
    floor in its place, the early curve read EDT 5.864 s and 5.740 s,
    flagged valid, where OpenAIR prints EDT 1.02 s at 62.5 Hz and 125 Hz
    for the space (one table that names no response) and the record's own
    EDT at 250 Hz is 1.42 s.
    """
    result, _ = _measured(
        oracle_data.RIR_OPENAIR, _ACROSS_THE_WATER, (63.0, 250.0), 1, decay_filtering
    )
    assert np.isnan(result.edt[:2]).all()
    assert not result.edt_valid[:2].any()
    assert result.edt_valid[2]
    np.testing.assert_allclose(result.edt[2], 1.421, atol=5e-4)
