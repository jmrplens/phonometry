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

Keeping 10 dB clear of the later sounds withholds 22 T20 and 33 T30 that the
analysis that read each record as one decay flagged valid, in 19 records: 44
in twelve Detmold stage records, the rest in three MIT rooms, one BRAS coupled
room and three OpenAIR spaces. This module holds each of the 55 against what
the record cut before its later sound reads: 48 within 5 % of the earlier
value, five that differ and two that the cut record does not read either.

A band shown to hold the later sound is read as the record cut before it reads
it, by every measure (``room_parameters``). Of the 74 measured records that
sound again, 23 have such a band under one filtering or both: 56 bands, whose
C80, C50 and D50 stay within one just noticeable difference and whose Ts moves
beyond it in thirteen readings, twelve of them of the one-third octave of
158 Hz in six records of two halls. The floor of what they hold after the cut
withholds seven more decay times, two T20 and five T30 of two records of one
Detmold stage, which the cut record reads. Both sets are held here, and so are
two bands the rule must not take.

Only the BRAS record is committed, and its test runs in CI. The Detmold
deposit (CC BY 4.0) and the OpenAIR spaces are pinned in
``tests/data/rir/detmold``, ``tests/data/rir/openair`` and
``tests/data/rir/openair-local`` beside what those folders commit, the C4DM
responses (CC BY-NC-SA 4.0) in ``tests/data/rir/c4dm-isophonics``, and the
MIT IR Survey states no licence (``tests/data/rir/mit-ir-survey``). Each of
their tests reads the full set or skips and says where to get it; in CI they
skip by design.
"""

from __future__ import annotations

import dataclasses
import functools
import re
import warnings
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room
from phonometry.room import _decay, auditorium
from phonometry.room.acoustics import _T30_RANGE, _decay_range_needed

if TYPE_CHECKING:
    from pathlib import Path

    from numpy.typing import NDArray

pytestmark = pytest.mark.xdist_group("rir-local")

_REVC7 = (
    "SetA_SingleSources/Data/KonzertHaus/OpenArray/ArtificialReverb/C1S1R1_RevC7.wav"
)
_REVC7_C2 = (
    "SetA_SingleSources/Data/KonzertHaus/OpenArray/StandOnStage/C2S1R1_RevC7.wav"
)
_SOMMERTHEATER = "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R1.wav"
_BRAHMSSAAL = "SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R1.wav"
_STAGE_PARAMETERS = "SetA_SingleSources/Documentation/StageParameters.xlsx"
_PL001F1 = (
    "extracted/PL001/PL001-UoY/PL001-UoY/PL001-bformat/"
    "IR_EigenmikePL001F1_processed_Bformat.wav"
)
_CLASSROOM = "Audio/h039_Classroom_5txts.wav"


def _measured(
    dataset: oracle_data.LocalDataset,
    path: str,
    limits: tuple[float, float] | None,
    fraction: int,
    decay_filtering: str,
    seconds: float | None = None,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The first channel of ``path``, analysed, and the text of each warning.

    Its first ``seconds`` only, where given.
    """
    samples, fs = rir_records.read_local(dataset, path)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    if seconds is not None:
        channel = channel[: round(seconds * fs)]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, limits, fraction, decay_filtering=decay_filtering
        )
    return result, [str(item.message) for item in caught]


def _read_as_cut(advisories: list[str]) -> list[str]:
    """What shows a later sound in each band said to be read without it."""
    return [
        match.group(1)
        for text in advisories
        if (match := re.search(r" Hz band ((?:ends in|holds) a later sound)", text))
    ]


def _measured_before_the_later_sound(
    dataset: oracle_data.LocalDataset,
    path: str,
    limits: tuple[float, float],
    fraction: int,
    decay_filtering: str,
) -> room.RoomAcousticsResult:
    """The first channel of ``path``, cut where it first sounds again, analysed."""
    samples, fs = rir_records.read_local(dataset, path)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    response = auditorium._response(channel, fs)
    first = _decay.first_later_sound(response.verdict)
    assert first is not None
    cut = response.onset.index + round(first.time * fs)
    result, _ = _measured(
        dataset, path, limits, fraction, decay_filtering, seconds=cut / fs
    )
    return result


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
    ("decay_filtering", "t20"),
    [("time_reversed", 1.4436), ("forward", 1.3883)],
)
def test_a_t20_of_a_stage_with_artificial_reverberation_meets_the_limit_of_7_3(
    decay_filtering: str, t20: float
) -> None:
    """The 50 Hz one-third octave of the Konzerthaus with condition 7.

    The record sounds again 9.691 s after its direct sound. Read up to its
    own t1, its 50 Hz band reads T20 1.444 s time-reversed and 1.388 s
    forward, where the analysis before either reading read 1.437 s and
    1.383 s. Forward, the product of its bandwidth and T20 lies on the 16
    ISO 3382-2:2008, 7.3 asks of forward analysis: 16.003 here, 15.999 on
    the branch before its line kept clear of the images of the sweep, and
    15.945 on the analysis before either reading, flagged invalid. A flag
    within 0.01 of its limit is not held here, since the last digits of a
    platform's arithmetic can flip it; the value and the product are.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, _REVC7, (40.0, 63.0), 3, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(9.691)
    np.testing.assert_allclose(result.t20[1], t20, atol=5e-4)
    assert result.bandwidth is not None
    product = float(result.bandwidth[1] * result.t20[1])
    if decay_filtering == "forward":
        assert product == pytest.approx(16.0, abs=0.01)
    else:
        assert product > 16.5
        assert bool(result.t20_valid[1])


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


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_centre_time_of_a_stage_lies_under_the_published_one(
    decay_filtering: str,
) -> None:
    """The 80 Hz one-third octave of the Sommertheater, receiver R1.

    The record sounds again 4.762 s after its direct sound. The deposit's
    ``StageParameters.xlsx`` publishes, in the sheet ``DSToriginalR1``,
    Ts 22.4 ms at 80 Hz. Read up to its own t1, the band reads 7.75 ms
    under either filtering, what the record cut at 3.5 s, before the images
    of its sweep, reads: the centre of gravity of the band, which an
    independent filter run forward and in reverse gives as 7.76 ms. That is
    1.47 just noticeable differences (10 ms) under the sheet, whose chain
    drops what its filter puts before the start of the response
    (``tests/room/test_rir_detmold_oracle.py``). Read as the area under its
    early curve the band gave 11.78 ms, 1.07 under the sheet.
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
    np.testing.assert_allclose(result.ts[1] * 1e3, 7.754, atol=0.001)
    cut, _ = _measured(
        oracle_data.RIR_DETMOLD, _SOMMERTHEATER, (63.0, 100.0), 3, decay_filtering, 3.5
    )
    np.testing.assert_allclose(result.ts[1], cut.ts[1], atol=1e-5)


_KOLI = (
    "extracted/koli-national-park-winter/koli-national-park-winter/"
    "koli-national-park-winter/b-format/koli_snow_site4_1way_bformat.wav"
)
_ACROSS_THE_WATER = (
    "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
    "3_r_rhcbottom_s_acrosswater.wav"
)
_GREAT_HALL = "greathall/Omni/x05y10.wav"
_GREAT_HALL_X05Y11 = "greathall/Omni/x05y11.wav"
_OCTAGON_X04Y12 = "octagon/Omni/x04y12.wav"
_R19 = (
    "extracted/st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/b-format/"
    "r19_1st_configuration.wav"
)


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
        ("time_reversed", (2.4324, 2.4611, 2.3372)),
        ("forward", (2.4397, 2.4616, 2.3376)),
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
    withheld their T30. The record ends in its background and these bands
    do not: their last tenth is still their own decay, more than 10 dB over
    what they hold before the direct sound, and taking it off every sample
    read them 2.372 s, 2.398 s and 2.300 s. With nothing taken off they read
    2.432 s, 2.461 s and 2.337 s (2.440 s, 2.462 s and 2.338 s forward),
    0.3 %, 0.3 % and 0.15 % under the 2.440 s, 2.469 s and 2.341 s of the
    analysis that read the record as one decay.
    """
    result, advisories = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL, (500.0, 2000.0), 1, decay_filtering
    )
    assert _sounds_again_at(advisories) > 1.4
    assert result.t30_valid.all()
    np.testing.assert_allclose(result.t30, t30, atol=5e-4)


@pytest.mark.parametrize(
    ("dataset", "path", "whole", "cut"),
    [
        pytest.param(
            oracle_data.RIR_DETMOLD,
            _BRAHMSSAAL,
            {"t20": "10111111", "t30": "00011111"},
            {"t20": "11111111", "t30": "11111111"},
            id="images of a sweep",
        ),
        pytest.param(
            oracle_data.RIR_C4DM,
            _GREAT_HALL,
            {"t20": "00111111", "t30": "00011111"},
            {"t20": "00.10111", "t30": "00000011"},
            id="a hall still decaying",
        ),
    ],
)
def test_cutting_a_record_before_its_later_sound_gives_or_takes(
    dataset: Path, path: str, whole: dict[str, str], cut: dict[str, str]
) -> None:
    """T20 and T30 flagged valid in the octaves from 63 Hz to 8 kHz, 1 for each.

    A point stands for a flag on its limit, which rounding decides.

    The warning of a later sound says when to cut the record before it, and
    that the cut can lose what the whole record reads. Two records cut 50 ms
    before the instant it gives:

    - the Brahmssaal stage, receiver R1, whose sweep leaves the images of its
      distortion 4.772 s after the direct sound (ISO 18233:2006, B.5): four
      more times are valid, the T20 of 125 Hz and the T30 of the three lowest
      octaves, and none is lost;
    - C4DM's Great Hall, position x05y10, which a rumble of 125 Hz joins
      1.491 s after the direct sound, while every octave under 4 kHz still
      decays: cut there they end 31 dB to 38 dB down, under the 35 dB of a
      T20 or the 45 dB of a T30 (ISO 3382-1:2009, 5.3.2), and four of its
      eleven valid times are lost, or five with the T20 of 250 Hz, whose
      range is 34.9993 dB. None is gained.
    """
    samples, fs = rir_records.read_local(dataset, path)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    octaves = (63.0, 8000.0)
    result, advisories = _measured(dataset, path, octaves, 1, "time_reversed")
    start = auditorium._response(channel, fs).onset.index / fs
    seconds = start + _sounds_again_at(advisories) - 0.05
    shorter, silent = _measured(dataset, path, octaves, 1, "time_reversed", seconds)
    assert not any("sounds again" in text for text in silent), silent
    for reading, expected in ((result, whole), (shorter, cut)):
        for name, flags in expected.items():
            valid = getattr(reading, f"{name}_valid")
            found = "".join(str(int(flag)) for flag in valid)
            assert re.fullmatch(flags, found), (name, found)


@pytest.mark.parametrize(
    ("decay_filtering", "c80", "ts", "t30"),
    [
        ("time_reversed", -2.529, 0.1925, 2.3650),
        ("forward", -2.536, 0.1929, 2.3681),
    ],
)
def test_a_hall_band_that_ends_in_a_later_sound_reads_as_the_record_cut_before_it(
    decay_filtering: str, c80: float, ts: float, t30: float
) -> None:
    """The one-third octaves of 158 Hz and 501 Hz of the Great Hall, x05y10.

    The band of 158 Hz falls to 30 dB under its start by 1.3 s to 1.5 s after
    the direct sound, rises again with the rumble the record sounds again in,
    to 14 dB under it by 1.9 s, and ends in it. It is read as the record cut
    before that sound: with every sample counted it read C80 -2.974 dB and Ts
    299.6 ms. The band of 501 Hz ends in its own decay, more than 10 dB over
    what it holds before the direct sound: it is not taken, nothing is taken
    off its samples, and its T30 stays valid, where with its last tenth taken
    off it read 2.301 s.
    """
    result, advisories = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL, (125.0, 200.0), 3, decay_filtering
    )
    assert _sounds_again_at(advisories) > 1.4
    assert _read_as_cut(advisories) == ["ends in a later sound"], advisories
    np.testing.assert_allclose(result.frequencies[1], 158.0, rtol=0.01)
    np.testing.assert_allclose(result.c80[1], c80, atol=0.002)
    np.testing.assert_allclose(result.ts[1], ts, atol=1e-4)
    before = _measured_before_the_later_sound(
        oracle_data.RIR_C4DM, _GREAT_HALL, (125.0, 200.0), 3, decay_filtering
    )
    np.testing.assert_allclose(result.c80[1], before.c80[1], atol=0.002)
    np.testing.assert_allclose(result.ts[1], before.ts[1], atol=1e-4)
    finite = result.ts[np.isfinite(result.ts)]
    assert finite.size
    assert (finite > 0.0).all()
    band, _ = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL, (450.0, 560.0), 3, decay_filtering
    )
    assert band.t30_valid[0]
    np.testing.assert_allclose(band.t30[0], t30, atol=5e-4)


@pytest.mark.parametrize(
    ("position", "taken_off", "level"),
    [
        ("greathall/Omni/x05y10.wav", 23.715, 24.329),
        ("greathall/Omni/x05y11.wav", 24.114, 26.255),
        ("greathall/Omni/x07y10.wav", 23.767, 24.298),
        ("greathall/Omni/x08y08.wav", 21.695, 23.637),
        ("octagon/Omni/x06y08.wav", 20.429, 22.177),
        ("octagon/Omni/x09y10.wav", 18.871, 19.456),
    ],
)
def test_the_level_of_a_hall_band_is_read_up_to_where_the_record_sounds_again(
    position: str, taken_off: float, level: float
) -> None:
    """The one-third octave of 158 Hz at four positions of the Great Hall
    and two of the Octagon.

    Each record ends in its background and sounds again before it, and the
    band shows no decay to fit: it ends in the later sound, over all that the
    record cut before it holds after its decay. The level it ends at, taken off every sample to
    the end of the record, read L_pE of Equation (A.2) at ``taken_off``.
    Read up to where the record sounds again, as 5.3.3 reads a band up to
    t1, it is 0.53 dB to 2.14 dB higher, and what the record cut there
    reads. The later sound would add less than the 1 dB of Table A.1 to
    each, and nothing is said of it. The deposit publishes no level: this
    declares what the reading moves.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_C4DM, position)

    def read(record: NDArray[np.float64]) -> float:
        levels = room.sound_pressure_exposure_level(
            record, fs, limits=(125.0, 200.0), fraction=3
        )
        return float(np.asarray(levels)[1])

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reading = read(samples)
    assert reading == pytest.approx(level, abs=0.005)
    assert reading - taken_off > 0.5
    assert not [w for w in caught if "a later sound" in str(w.message)]
    response = auditorium._response(samples, fs)
    again = response.onset.index + round(response.verdict.time * fs)
    assert reading == pytest.approx(read(samples[:again]), abs=0.005)


@pytest.mark.parametrize(
    ("limits", "fraction"), [((63.0, 8000.0), 1), ((50.0, 1e4), 3)]
)
@pytest.mark.parametrize(
    "position",
    [
        "greathall/Omni/x05y10.wav",
        "greathall/Omni/x05y11.wav",
        "greathall/Omni/x07y10.wav",
        "greathall/Omni/x08y08.wav",
        "octagon/Omni/x06y08.wav",
        "octagon/Omni/x09y10.wav",
    ],
)
def test_no_other_level_of_those_hall_records_moves(
    position: str,
    limits: tuple[float, float],
    fraction: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every other octave and one-third octave of the six records.

    Against the same records with no band asked what it ends at nor whether it
    holds the later sound, so that the level it ends at is taken off every
    sample: only the one-third octave of 158 Hz moves by more than 0.04 dB.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_C4DM, position)

    def read() -> NDArray[np.float64]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            levels = room.sound_pressure_exposure_level(
                samples, fs, limits=limits, fraction=fraction
            )
        texts = [str(warning.message) for warning in caught]
        assert all("sounds again" in text for text in texts), texts
        return np.asarray(levels)

    reading = read()
    monkeypatch.setattr(_decay, "first_later_sound", lambda _: None)
    monkeypatch.setattr(auditorium, "_before_it_sounds_again", lambda *_: None)
    monkeypatch.setattr(_decay, "stands_over_its_background", lambda *_, **__: False)
    taken_off = read()
    moved = np.flatnonzero(~np.isclose(reading, taken_off, atol=0.04, equal_nan=True))
    assert moved.tolist() == ([] if fraction == 1 else [5])


def test_the_stage_support_of_hall_bands_that_end_in_a_sound_of_their_own() -> None:
    """The one-third octaves of 126 Hz and 158 Hz of the Great Hall, x05y11.

    The record sounds again and ends in its background; these bands do not.
    The 126 Hz one carries no noise through the windows of ISO 3382-1:2009,
    Equations (C.1) and (C.2), and the 158 Hz one, shown to end in the later
    sound, the noise of the record cut before it. They read ST_early 6.222 dB
    and ST_late 6.298 dB, and 5.503 dB and 9.051 dB (9.063 dB with no noise
    taken); taken for noise, their last tenth read 5.659 dB and NaN, and
    5.355 dB and 7.570 dB.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_C4DM, _GREAT_HALL_X05Y11)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    support = room.stage_support(channel, fs, limits=(100.0, 200.0), fraction=3)
    np.testing.assert_allclose(support.early[1:3], [6.222, 5.503], atol=0.005)
    np.testing.assert_allclose(support.late[1:3], [6.298, 9.051], atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30", "first", "second"),
    [
        ("time_reversed", 1.1753, 1.1645, 1.1747, 1.1852),
        ("forward", 1.2154, 1.0924, 1.1036, 1.1180),
    ],
)
def test_a_stage_band_reads_what_its_record_cut_in_its_plateau_reads(
    decay_filtering: str, t20: float, t30: float, first: float, second: float
) -> None:
    """The 79 Hz one-third octave of the Sommertheater, receiver R6.

    The record sounds again 3.055 s after its direct sound, and the band
    reads T20 1.175 s and T30 1.165 s (1.215 s and 1.092 s forward), flagged
    valid, truncated 50.6 dB (50.4 dB) under its start, where the analysis
    that read the record as one decay read no T30. The record cut at 1.6 s
    and at 2.3 s, which end in the plateau the band holds from 1.0 s to
    2.6 s, read T30 1.175 s and 1.185 s (1.104 s and 1.118 s), within 1.5 %
    and 3 % of it. Cut at 3.5 s it reads 1.278 s (1.227 s), 9.7 % and
    12.3 % longer: its last tenth lies in a dip 10 dB under that plateau,
    and the cut counts the plateau as decay. A band read up to where a
    record sounds again reads what the record cut there reads only where
    that cut ends in the same background.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD,
        _SOMMERTHEATER_AT.format(6),
        (63.0, 100.0),
        3,
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(3.055, abs=0.001)
    band = int(np.argmin(np.abs(result.frequencies - 79.4)))
    assert result.t20_valid[band]
    assert result.t30_valid[band]
    np.testing.assert_allclose(result.t20[band], t20, atol=5e-4)
    np.testing.assert_allclose(result.t30[band], t30, atol=5e-4)
    for seconds, cut_t30, tolerance in ((1.6, first, 0.015), (2.3, second, 0.03)):
        cut, _ = _measured(
            oracle_data.RIR_DETMOLD,
            _SOMMERTHEATER_AT.format(6),
            (63.0, 100.0),
            3,
            decay_filtering,
            seconds,
        )
        assert cut.t30_valid[band]
        np.testing.assert_allclose(cut.t30[band], cut_t30, atol=5e-4)
        np.testing.assert_allclose(result.t30[band], cut.t30[band], rtol=tolerance)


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


def _stage_parameter(sheet: str, cell: str) -> float:
    """A cell of the deposit's ``StageParameters.xlsx``."""
    deposit = oracle_data.resolve(oracle_data.RIR_DETMOLD).path
    assert deposit is not None
    value = oracle_data.rirdata().xlsx_sheet(deposit / _STAGE_PARAMETERS, sheet)[cell]
    assert isinstance(value, float)
    return value


@pytest.mark.parametrize(
    ("path", "limits", "decay_filtering", "level", "t20", "cut_s", "cut_t30", "cell"),
    [
        pytest.param(
            _BRAHMSSAAL,
            (125.0, 200.0),
            "time_reversed",
            -37.16,
            1.517,
            3.5,
            1.417,
            ("BSoriginalR1", "D9", 1.4266),
            id="Brahmssaal 158 Hz time-reversed",
        ),
        pytest.param(
            _SOMMERTHEATER,
            (1250.0, 2000.0),
            "time_reversed",
            -43.53,
            0.936,
            3.5,
            0.941,
            ("DSToriginalR1", "D19", 0.9536),
            id="Sommertheater 1.6 kHz time-reversed",
        ),
        pytest.param(
            _SOMMERTHEATER,
            (1250.0, 2000.0),
            "forward",
            -43.53,
            0.938,
            3.5,
            0.942,
            ("DSToriginalR1", "D19", 0.9536),
            id="Sommertheater 1.6 kHz forward",
        ),
    ],
)
def test_a_stage_band_short_of_45_db_under_its_later_floor_reads_no_t30(
    path: str,
    limits: tuple[float, float],
    decay_filtering: str,
    level: float,
    t20: float,
    cut_s: float,
    cut_t30: float,
    cell: tuple[str, str, float],
) -> None:
    """Two stage records whose sweep images sound again, read up to their t1.

    The Brahmssaal (receiver R1) sounds again 4.772 s after its direct
    sound and the Sommertheater 4.762 s, with the images of their sweeps.
    The 158 Hz one-third octave of the first (the sheet's row 155 Hz) and
    the 1.6 kHz one of the second meet their background before that, and
    are read up to their t1 (ISO 3382-1:2009, 5.3.3); what each holds of
    the images from where the record sounds again, less its noise, is
    their later floor, and their curve reaches 37.16 dB and
    43.53 dB under it, short of the 45 dB that 5.3.3 gives for a T30 as the
    evaluation range plus 15 dB. Their T30 is NaN, where the analysis before
    these rules read 1.380 s and 0.968 s (0.969 s forward), flagged valid,
    against the sheet's 1.4266 s and 0.9536 s; forward, the Brahmssaal band
    reads none either, as that analysis flagged its 1.358 s invalid. The T20
    of each stays valid. The record cut before its images, at 3.5 s
    (ISO 18233:2006, B.5), reads a T30 within 5 % of the sheet: 1.417 s
    (1.396 s forward), and 0.941 s and 0.942 s.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, path, limits, 3, decay_filtering
    )
    assert _sounds_again_at(advisories) > 4.7
    assert np.isnan(result.t30[1])
    np.testing.assert_allclose(result.truncation_level[1], level, atol=0.01)
    assert bool(result.t20_valid[1])
    np.testing.assert_allclose(result.t20[1], t20, atol=1e-3)
    cut, _ = _measured(oracle_data.RIR_DETMOLD, path, limits, 3, decay_filtering, cut_s)
    assert bool(cut.t30_valid[1])
    np.testing.assert_allclose(cut.t30[1], cut_t30, atol=1e-3)
    sheet, ref, published = cell
    assert _stage_parameter(sheet, ref) == pytest.approx(published, abs=1e-4)
    assert abs(rir_records.jnds("t30", cut.t30[1], published)) <= 1.0


@pytest.mark.parametrize(
    ("limits", "quantity", "decay_filtering", "value", "cell"),
    [
        pytest.param(
            (250.0, 400.0),
            "t30",
            "time_reversed",
            0.9206,
            ("D12", 0.9735),
            id="T30 315 Hz time-reversed",
        ),
        pytest.param(
            (250.0, 400.0),
            "t30",
            "forward",
            0.8982,
            ("D12", 0.9735),
            id="T30 315 Hz forward",
        ),
        pytest.param(
            (100.0, 160.0),
            "c80",
            "time_reversed",
            17.98,
            ("E8", 16.11),
            id="C80 125 Hz time-reversed",
        ),
        pytest.param(
            (100.0, 160.0),
            "c80",
            "forward",
            17.98,
            ("E8", 16.11),
            id="C80 125 Hz forward",
        ),
        pytest.param(
            (125.0, 200.0),
            "ts",
            "time_reversed",
            0.01314,
            ("K9", 0.0233),
            id="Ts 158 Hz time-reversed",
        ),
        pytest.param(
            (125.0, 200.0),
            "ts",
            "forward",
            0.01314,
            ("K9", 0.0233),
            id="Ts 158 Hz forward",
        ),
    ],
)
def test_a_stage_band_read_before_its_sweep_images_reads_what_the_cut_record_reads(
    limits: tuple[float, float],
    quantity: str,
    decay_filtering: str,
    value: float,
    cell: tuple[str, float],
) -> None:
    """Three bands of the Sommertheater, receiver R1, read up to their t1.

    The record sounds again 4.762 s after its direct sound with the images
    of its sweep. These bands meet their background before that, and their
    line ends there (ISO 3382-1:2009, 5.3.3): they read what the record cut
    at 3.5 s reads, before its images (ISO 18233:2006, B.5), to four
    decimals; the forward T30, whose line is drawn again through the end of
    its decay, to three. The analysis before these rules read the whole record's images
    into its line or its late energy, and its values lie nearer the sheet
    ``DSToriginalR1``, which publishes the same quantities by the ITA
    Toolbox:

    - T30 at 315 Hz: 0.9206 s time-reversed and 0.8982 s forward, 5.4 % and
      7.7 % under the sheet's 0.9735 s, where that analysis read 0.9641 s
      and 0.9352 s;
    - C80 at 125 Hz: 17.98 dB under either filtering, 1.9 dB over the
      sheet's 16.11 dB, where it read 15.18 dB and 15.45 dB; the record's
      T20 and T30 there stay NaN, its curve 28.9 dB under its start, as
      they were;
    - Ts at 158 Hz (the sheet's row 155 Hz): 13.1 ms under either
      filtering, 10.2 ms under the sheet's 23.3 ms, where it read 22.9 ms
      and 22.8 ms.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, _SOMMERTHEATER, limits, 3, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(4.762)
    cut, _ = _measured(
        oracle_data.RIR_DETMOLD, _SOMMERTHEATER, limits, 3, decay_filtering, 3.5
    )
    whole_value = float(getattr(result, quantity)[1])
    cut_value = float(getattr(cut, quantity)[1])
    tolerance = {"t30": 5e-4, "c80": 0.01, "ts": 1e-5}[quantity]
    np.testing.assert_allclose(whole_value, value, atol=tolerance)
    apart = (
        1e-3 if (quantity, decay_filtering) == ("t30", "forward") else tolerance / 5.0
    )
    np.testing.assert_allclose(whole_value, cut_value, atol=apart)
    if quantity == "t30":
        assert bool(result.t30_valid[1])
    if quantity == "c80":
        assert np.isnan(result.t20[1])
        assert np.isnan(result.t30[1])
    ref, published = cell
    assert _stage_parameter("DSToriginalR1", ref) == pytest.approx(
        published, abs=0.005 if quantity == "c80" else 5e-5
    )
    assert abs(rir_records.jnds(quantity, whole_value, published)) > 1.0


@pytest.mark.parametrize(
    ("path", "limits", "quantity", "decay_filtering", "value", "cell"),
    [
        pytest.param(
            _BRAHMSSAAL,
            (200.0, 315.0),
            "t30",
            "time_reversed",
            1.4050,
            ("BSoriginalR1", "D11", 1.4875),
            id="Brahmssaal T30 250 Hz time-reversed",
        ),
        pytest.param(
            _BRAHMSSAAL,
            (80.0, 125.0),
            "ts",
            "time_reversed",
            0.02897,
            ("BSoriginalR1", "K7", 0.0390),
            id="Brahmssaal Ts 100 Hz time-reversed",
        ),
        pytest.param(
            _BRAHMSSAAL,
            (80.0, 125.0),
            "ts",
            "forward",
            0.02897,
            ("BSoriginalR1", "K7", 0.0390),
            id="Brahmssaal Ts 100 Hz forward",
        ),
        pytest.param(
            _SOMMERTHEATER,
            (200.0, 315.0),
            "t30",
            "forward",
            1.1196,
            ("DSToriginalR1", "D11", 1.2062),
            id="Sommertheater T30 250 Hz forward",
        ),
    ],
)
def test_a_stage_band_free_of_its_sweep_images_can_lie_under_the_sheet(
    path: str,
    limits: tuple[float, float],
    quantity: str,
    decay_filtering: str,
    value: float,
    cell: tuple[str, str, float],
) -> None:
    """Four bands of the Brahmssaal and the Sommertheater, read up to their t1.

    The two records sound again with the images of their sweeps, 4.77 s and
    4.76 s after their direct sound, and the line of each band ends where it
    meets its background before them (ISO 3382-1:2009, 5.3.3): the whole
    record reads what its first 3.5 s read, which hold no image
    (ISO 18233:2006, B.5), within 0.3 %. That value lies more than one just
    noticeable difference under the deposit's ``StageParameters.xlsx``,
    which the ITA Toolbox wrote:

    - T30 of the 250 Hz one-third octave: 1.405 s in the Brahmssaal,
      time-reversed, and 1.120 s in the Sommertheater, forward, 5.5 % and
      7.2 % under the sheet's 1.4875 s and 1.2062 s, where the analysis
      before these rules read none; a line that took the images in read
      1.503 s and 1.181 s;
    - Ts of the 100 Hz one-third octave of the Brahmssaal: 29.0 ms under
      either filtering, 10.03 ms under the sheet's 39.0 ms, where that
      analysis read 25.4 ms and 25.6 ms; a line that took the images in
      read 35.7 ms and 35.8 ms.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, path, limits, 3, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(4.767, abs=0.006)
    cut, _ = _measured(oracle_data.RIR_DETMOLD, path, limits, 3, decay_filtering, 3.5)
    whole_value = float(getattr(result, quantity)[1])
    np.testing.assert_allclose(
        whole_value, value, atol={"t30": 5e-4, "ts": 1e-5}[quantity]
    )
    np.testing.assert_allclose(whole_value, getattr(cut, quantity)[1], rtol=3e-3)
    if quantity == "t30":
        assert bool(result.t30_valid[1])
    sheet, ref, published = cell
    assert _stage_parameter(sheet, ref) == pytest.approx(published, abs=1e-4)
    assert rir_records.jnds(quantity, whole_value, published) < -1.0


@pytest.mark.parametrize("path", [_REVC7, _REVC7_C2], ids=["C1", "C2"])
@pytest.mark.parametrize(
    ("decay_filtering", "cut_t20"),
    [("time_reversed", 1.632), ("forward", 1.388)],
)
def test_a_stage_octave_short_of_35_db_under_its_later_floor_reads_no_t20(
    path: str, decay_filtering: str, cut_t20: float
) -> None:
    """The 63 Hz octave of the Konzerthaus with condition 7, two sources.

    Both records sound again 9.69 s after their direct sound. The 63 Hz
    octave meets its background before that and is read up to its t1. What
    it holds of the images from where the record sounds again, less its
    noise, is its later floor; the noise it meets there lies 30 dB under
    what its record read for it while the images bent its line, so that
    less is taken off and the floor stands 0.25 dB higher. Its curve
    reaches 34.95 dB and 34.96 dB under it, 0.05 dB short of the 35 dB that
    ISO 3382-1:2009, 5.3.3 gives for a T20 as the evaluation range plus
    15 dB: no T20 is read, where the analysis before these rules read 1.581 s
    and 1.335 s (1.580 s and 1.336 s from C2), flagged valid. The record cut
    at 4.0 s, before its images (ISO 18233:2006, B.5), reads 1.632 s and
    1.388 s (1.633 s and 1.387 s). The deposit publishes no value for these
    cells.
    """
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, path, (63.0, 125.0), 1, decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(9.69, abs=0.005)
    assert np.isnan(result.t20[0])
    assert -35.0 < float(result.truncation_level[0]) < -34.9
    cut, _ = _measured(
        oracle_data.RIR_DETMOLD, path, (63.0, 125.0), 1, decay_filtering, 4.0
    )
    assert bool(cut.t20_valid[0])
    np.testing.assert_allclose(cut.t20[0], cut_t20, atol=1.5e-3)


#: The analyses of :class:`_Withheld`: the limits and the bands per octave of
#: ``room_parameters``, and the filtering.
_BROADBAND: tuple[tuple[float, float] | None, int] = (None, 1)
_REVERSED = "time_reversed"
_FORWARD = "forward"

_BRAHMSSAAL_R3 = "SetA_SingleSources/Data/Brahmssaal/OpenArray/C1S1R3.wav"
_ON_STAGE = "SetA_SingleSources/Data/Brahmssaal/OpenArray/StandOnStage/C{}S1R1.wav"
_SOMMERTHEATER_AT = "SetA_SingleSources/Data/SommerTheater/OpenArray/C1S1R{}.wav"
_HENDRIX_R2 = (
    "extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/"
    "IR_EigenmikeHHR2_processed_Bformat.wav"
)
_ALL_SAINTS = (
    "extracted/shrine-and-parish-church-all-saints-north-street-_/"
    "shrine-and-parish-church-all-saints-north-street-_/"
    "shrine-and-parish-church-all-saints-north-street-_/b-format/"
    "r4_90_bformat.wav"
)
_WALSALL = (
    "extracted/st-matthews-church-walsall/st-matthews-church-walsall/"
    "st-matthews-church-walsall/mono/ir_-_location_2_s1_-_r2.wav"
)

#: Each record of :data:`_WITHHELD`: its set, its file, the time the warning
#: gives for its later sound, and the length that leaves that sound out, both
#: in s, the length from the first sample of the record.
_SOUND_AGAIN: dict[str, tuple[oracle_data.LocalDataset, str, float, float]] = {
    "MIT h176": (
        oracle_data.RIR_MIT,
        "Audio/h176_LivingRoom_1txts.wav",
        0.835,
        0.75,
    ),
    "MIT h202": (
        oracle_data.RIR_MIT,
        "Audio/h202_Diningroom_1txts.wav",
        0.604,
        0.50,
    ),
    "MIT h245": (
        oracle_data.RIR_MIT,
        "Audio/h245_Classroom_1txts.wav",
        0.422,
        0.35,
    ),
    "Brahmssaal C1 R1": (oracle_data.RIR_DETMOLD, _BRAHMSSAAL, 4.772, 4.70),
    "Brahmssaal C1 R3": (oracle_data.RIR_DETMOLD, _BRAHMSSAAL_R3, 4.779, 4.75),
    "Brahmssaal C2 R1": (oracle_data.RIR_DETMOLD, _ON_STAGE.format(2), 4.774, 4.70),
    "Brahmssaal C3 R1": (oracle_data.RIR_DETMOLD, _ON_STAGE.format(3), 4.774, 4.70),
    "Brahmssaal C4 R1": (oracle_data.RIR_DETMOLD, _ON_STAGE.format(4), 4.773, 4.70),
    "Brahmssaal C5 R1": (oracle_data.RIR_DETMOLD, _ON_STAGE.format(5), 4.774, 4.70),
    "Brahmssaal C6 R1": (oracle_data.RIR_DETMOLD, _ON_STAGE.format(6), 4.774, 4.70),
    "RevC7 C1": (oracle_data.RIR_DETMOLD, _REVC7, 9.691, 9.65),
    "RevC7 C2": (oracle_data.RIR_DETMOLD, _REVC7_C2, 9.692, 9.65),
    "Sommertheater R1": (oracle_data.RIR_DETMOLD, _SOMMERTHEATER, 4.762, 4.70),
    "Sommertheater R2": (
        oracle_data.RIR_DETMOLD,
        _SOMMERTHEATER_AT.format(2),
        4.762,
        4.70,
    ),
    "Sommertheater R3": (
        oracle_data.RIR_DETMOLD,
        _SOMMERTHEATER_AT.format(3),
        4.761,
        4.75,
    ),
    "Hendrix R2": (oracle_data.RIR_OPENAIR_LOCAL, _HENDRIX_R2, 1.570, 1.50),
    "All Saints r4_90": (oracle_data.RIR_OPENAIR_LOCAL, _ALL_SAINTS, 14.436, 14.40),
    "St Matthew's": (oracle_data.RIR_OPENAIR_LOCAL, _WALSALL, 1.981, 1.95),
}


class _Withheld(NamedTuple):
    """A decay time the later floor of a measured record withholds.

    Its record (:data:`_SOUND_AGAIN`), the analysis and the band, the level
    the band is truncated at in dB, and two readings in s: that of the
    analysis before these rules, flagged valid, and that of the record cut
    before its later sound.
    """

    record: str
    analysis: tuple[tuple[float, float] | None, int]
    band: int
    decay_filtering: str
    quantity: str
    level: float
    before: float
    cut: float


#: The T20 and T30 the later floor withholds and the cut record gives back
#: within 5 % of what the analysis before these rules read.
_WITHHELD = (
    _Withheld(
        "MIT h176", ((63.0, 125.0), 3), 1, _REVERSED, "t30", -41.95, 0.2733, 0.2727
    ),
    _Withheld(
        "MIT h176", ((63.0, 125.0), 3), 2, _REVERSED, "t30", -42.17, 0.2852, 0.2851
    ),
    _Withheld("MIT h202", _BROADBAND, 0, _REVERSED, "t30", -44.06, 0.5728, 0.5501),
    _Withheld(
        "MIT h245", ((63.0, 125.0), 1), 0, _REVERSED, "t30", -44.41, 0.1949, 0.1947
    ),
    _Withheld(
        "Brahmssaal C1 R1",
        ((100.0, 200.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.72,
        1.1327,
        1.1563,
    ),
    _Withheld(
        "Brahmssaal C1 R1",
        ((100.0, 200.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.72,
        1.1315,
        1.1612,
    ),
    _Withheld(
        "Brahmssaal C1 R3", _BROADBAND, 0, _REVERSED, "t30", -44.29, 1.4253, 1.4013
    ),
    _Withheld(
        "Brahmssaal C1 R3",
        ((63.0, 250.0), 1),
        1,
        _REVERSED,
        "t20",
        -31.10,
        1.7375,
        1.7665,
    ),
    _Withheld(
        "Brahmssaal C1 R3",
        ((63.0, 250.0), 1),
        1,
        _FORWARD,
        "t20",
        -31.10,
        1.7221,
        1.7465,
    ),
    _Withheld(
        "Brahmssaal C2 R1",
        ((100.0, 250.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.32,
        1.1205,
        1.1345,
    ),
    _Withheld(
        "Brahmssaal C2 R1",
        ((100.0, 250.0), 3),
        2,
        _REVERSED,
        "t30",
        -36.19,
        1.3867,
        1.4202,
    ),
    _Withheld(
        "Brahmssaal C2 R1",
        ((100.0, 250.0), 3),
        3,
        _REVERSED,
        "t30",
        -38.51,
        1.6399,
        1.6721,
    ),
    _Withheld(
        "Brahmssaal C2 R1",
        ((100.0, 250.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.32,
        1.1085,
        1.1394,
    ),
    _Withheld(
        "Brahmssaal C2 R1",
        ((100.0, 250.0), 3),
        2,
        _FORWARD,
        "t30",
        -36.19,
        1.3641,
        1.3768,
    ),
    _Withheld(
        "Brahmssaal C3 R1",
        ((100.0, 250.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.54,
        1.1272,
        1.1416,
    ),
    _Withheld(
        "Brahmssaal C3 R1",
        ((100.0, 250.0), 3),
        2,
        _REVERSED,
        "t30",
        -36.00,
        1.3854,
        1.4012,
    ),
    _Withheld(
        "Brahmssaal C3 R1",
        ((100.0, 250.0), 3),
        3,
        _REVERSED,
        "t30",
        -38.31,
        1.6362,
        1.6680,
    ),
    _Withheld(
        "Brahmssaal C3 R1",
        ((100.0, 250.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.54,
        1.1254,
        1.1536,
    ),
    _Withheld(
        "Brahmssaal C3 R1",
        ((100.0, 250.0), 3),
        2,
        _FORWARD,
        "t30",
        -36.00,
        1.3617,
        1.3733,
    ),
    _Withheld(
        "Brahmssaal C4 R1",
        ((100.0, 250.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.56,
        1.1254,
        1.1403,
    ),
    _Withheld(
        "Brahmssaal C4 R1",
        ((100.0, 250.0), 3),
        2,
        _REVERSED,
        "t30",
        -36.00,
        1.3966,
        1.4289,
    ),
    _Withheld(
        "Brahmssaal C4 R1",
        ((100.0, 250.0), 3),
        3,
        _REVERSED,
        "t30",
        -38.10,
        1.6451,
        1.6792,
    ),
    _Withheld(
        "Brahmssaal C4 R1",
        ((100.0, 250.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.56,
        1.1109,
        1.1500,
    ),
    _Withheld(
        "Brahmssaal C4 R1",
        ((100.0, 250.0), 3),
        2,
        _FORWARD,
        "t30",
        -36.00,
        1.3723,
        1.4048,
    ),
    _Withheld(
        "Brahmssaal C5 R1",
        ((100.0, 250.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.46,
        1.1232,
        1.1369,
    ),
    _Withheld(
        "Brahmssaal C5 R1",
        ((100.0, 250.0), 3),
        3,
        _REVERSED,
        "t30",
        -38.42,
        1.6432,
        1.6784,
    ),
    _Withheld(
        "Brahmssaal C5 R1",
        ((100.0, 250.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.46,
        1.1056,
        1.1391,
    ),
    _Withheld(
        "Brahmssaal C6 R1",
        ((100.0, 250.0), 3),
        1,
        _REVERSED,
        "t20",
        -30.74,
        1.1465,
        1.1602,
    ),
    _Withheld(
        "Brahmssaal C6 R1",
        ((100.0, 250.0), 3),
        2,
        _REVERSED,
        "t30",
        -35.88,
        1.3923,
        1.4220,
    ),
    _Withheld(
        "Brahmssaal C6 R1",
        ((100.0, 250.0), 3),
        1,
        _FORWARD,
        "t20",
        -30.74,
        1.1310,
        1.1678,
    ),
    _Withheld(
        "Brahmssaal C6 R1",
        ((100.0, 250.0), 3),
        2,
        _FORWARD,
        "t30",
        -35.88,
        1.3679,
        1.4001,
    ),
    _Withheld(
        "RevC7 C1", ((50.0, 200.0), 3), 5, _REVERSED, "t20", -32.05, 1.7973, 1.8651
    ),
    _Withheld(
        "RevC7 C2", ((50.0, 200.0), 3), 5, _REVERSED, "t20", -32.05, 1.7788, 1.8482
    ),
    _Withheld(
        "Sommertheater R1",
        ((63.0, 125.0), 1),
        0,
        _REVERSED,
        "t30",
        -42.43,
        0.7842,
        0.8125,
    ),
    _Withheld(
        "Sommertheater R2",
        ((63.0, 125.0), 1),
        0,
        _REVERSED,
        "t30",
        -37.04,
        0.7752,
        0.7986,
    ),
    _Withheld(
        "Sommertheater R3",
        ((158.0, 250.0), 3),
        1,
        _REVERSED,
        "t30",
        -35.82,
        1.4032,
        1.4322,
    ),
    _Withheld(
        "Hendrix R2", ((79.0, 126.0), 3), 1, _REVERSED, "t30", -44.43, 1.8680, 1.8713
    ),
    _Withheld(
        "Hendrix R2", ((79.0, 126.0), 3), 1, _FORWARD, "t30", -44.24, 1.8594, 1.8577
    ),
    _Withheld("St Matthew's", _BROADBAND, 0, _REVERSED, "t30", -39.41, 1.5699, 1.5456),
    _Withheld(
        "St Matthew's", ((63.0, 125.0), 1), 0, _REVERSED, "t20", -32.00, 1.0876, 1.0948
    ),
    _Withheld(
        "St Matthew's", ((63.0, 125.0), 1), 0, _FORWARD, "t20", -31.98, 1.0781, 1.0762
    ),
)

#: Those the cut record gives back further off.
_WITHHELD_ELSEWHERE = (
    _Withheld(
        "RevC7 C1", ((50.0, 200.0), 3), 1, _REVERSED, "t30", -38.72, 1.9229, 2.5054
    ),
    _Withheld(
        "RevC7 C1", ((50.0, 200.0), 3), 1, _FORWARD, "t30", -38.73, 1.8250, 2.4688
    ),
    _Withheld(
        "RevC7 C2", ((1000.0, 1600.0), 3), 1, _FORWARD, "t30", -39.36, 5.6001, 4.7245
    ),
    _Withheld(
        "RevC7 C2", ((50.0, 200.0), 3), 1, _REVERSED, "t30", -38.61, 1.8776, 2.4742
    ),
    _Withheld(
        "RevC7 C2", ((50.0, 200.0), 3), 1, _FORWARD, "t30", -38.63, 1.7751, 2.4445
    ),
)

#: The T30 of the 63 Hz one-third octave of All Saints North Street, York.
_ALL_SAINTS_T30 = _Withheld(
    "All Saints r4_90", ((50.0, 79.0), 3), 1, _FORWARD, "t30", -38.06, 1.1975, 1.1076
)

#: The depth under the start of a curve, in dB, a T20 and a T30 ask of the
#: noise (ISO 3382-1:2009, 5.3.3: the evaluation range plus 15 dB).
_DEPTHS = {"t20": -35.0, "t30": -45.0}


def _cell_id(cell: _Withheld) -> str:
    limits, fraction = cell.analysis
    analysis = "broadband" if limits is None else f"1/{fraction} octave {cell.band}"
    return f"{cell.record} {analysis} {cell.decay_filtering} {cell.quantity}"


@functools.cache
def _whole_and_cut(
    record: str,
    analysis: tuple[tuple[float, float] | None, int],
    decay_filtering: str,
) -> tuple[
    tuple[room.RoomAcousticsResult, list[str]],
    tuple[room.RoomAcousticsResult, list[str]],
]:
    """A record of :data:`_SOUND_AGAIN`, whole and cut before its later sound."""
    dataset, path, _, seconds = _SOUND_AGAIN[record]
    return (
        _measured(dataset, path, *analysis, decay_filtering),
        _measured(dataset, path, *analysis, decay_filtering, seconds),
    )


def _cut_reading_of_a_withheld(cell: _Withheld) -> tuple[float, bool]:
    """Hold ``cell`` withheld in the whole record, and read the cut one.

    :return: What the cut record reads, and whether it flags it valid.
    """
    (whole, advisories), (cut, silent) = _whole_and_cut(
        cell.record, cell.analysis, cell.decay_filtering
    )
    again = _SOUND_AGAIN[cell.record][2]
    assert _sounds_again_at(advisories) == pytest.approx(again, abs=0.001)
    assert np.isnan(getattr(whole, cell.quantity)[cell.band])
    assert not getattr(whole, f"{cell.quantity}_valid")[cell.band]
    level = float(whole.truncation_level[cell.band])
    np.testing.assert_allclose(level, cell.level, atol=0.02)
    assert level > _DEPTHS[cell.quantity]
    assert not any("sounds again" in text for text in silent), silent
    value = float(getattr(cut, cell.quantity)[cell.band])
    np.testing.assert_allclose(value, cell.cut, atol=1e-3)
    return value, bool(getattr(cut, f"{cell.quantity}_valid")[cell.band])


def test_the_later_floor_withholds_the_declared_decay_times() -> None:
    """55 decay times of 19 records: 22 T20 and 33 T30, 44 of them of 12 stages.

    The 47 of this table, its All Saints row in a test of its own; the three
    T30 and the four T20 of the two tests above; and the T30 of the BRAS
    coupled rooms below.
    """
    rows = (*_WITHHELD, *_WITHHELD_ELSEWHERE, _ALL_SAINTS_T30)
    assert len(rows) == 47
    assert len(set(rows)) == 47
    t20 = sum(cell.quantity == "t20" for cell in rows)
    assert t20 + 4 == 22
    assert len(rows) - t20 + 3 + 1 == 33
    assert {cell.record for cell in rows} == set(_SOUND_AGAIN)
    assert len(_SOUND_AGAIN) + 1 == 19
    stages = [
        name
        for name, (dataset, *_) in _SOUND_AGAIN.items()
        if dataset is oracle_data.RIR_DETMOLD
    ]
    assert len(stages) == 12
    assert sum(cell.record in stages for cell in rows) + 3 + 4 == 44


@pytest.mark.parametrize("cell", _WITHHELD, ids=_cell_id)
def test_a_record_cut_before_its_later_sound_gives_back_what_its_floor_withholds(
    cell: _Withheld,
) -> None:
    """Decay times the analysis before these rules read, flagged valid.

    Each band meets its background before its record sounds again and is read
    up to its t1; what it holds of the later sound stands less than the
    evaluation range plus 15 dB under its start, the level ISO 3382-1:2009,
    5.3.3 gives for an integral that adds nothing past its starting point, and
    its decay time is NaN. The record cut before that sound raises no such
    warning and reads it, flagged valid, within 5 % of what the analysis
    before these rules read of the whole record. Where that sound is the
    images of a sweep, as in the Detmold stages, ISO 18233:2006, B.5 has it
    discarded by windowing. The reading depends a little on the cut: the
    158 Hz T30 of the Brahmssaal from source position C2, forward, is 1.377 s
    cut at 4.70 s and 1.398 s cut at 3.5 s.
    """
    value, valid = _cut_reading_of_a_withheld(cell)
    assert valid
    assert abs(value / cell.before - 1.0) <= 0.05


@pytest.mark.parametrize("cell", _WITHHELD_ELSEWHERE, ids=_cell_id)
def test_a_record_cut_before_its_later_sound_can_read_another_decay_time(
    cell: _Withheld,
) -> None:
    """Five T30 the analysis before these rules misread, flagged valid.

    The 63 Hz one-third octave of the Konzerthaus with condition 7, from two
    sources, ends in the images of the sweep. With those images in it, it met
    a background they raised and its t1 came 3 s early: a least-squares line
    over the curve up to there read what that analysis read, 23 % to 27 %
    under the record cut before its images. It is read as the record cut
    before them, and the same line over the curve ``decay_curve`` gives, which
    says so, reads within 1 % of that record; the later floor still withholds the
    T30, for what the band holds after the cut. The 1.25 kHz one of source C2,
    forward, read 5.600 s with the images in it, 18.5 % over the cut record.
    """
    value, valid = _cut_reading_of_a_withheld(cell)
    assert valid
    assert abs(value / cell.before - 1.0) > 0.05
    if cell.analysis[0] != (50.0, 200.0):
        assert value < 0.85 * cell.before
        return
    assert value > 1.3 * cell.before
    dataset, path, _, _ = _SOUND_AGAIN[cell.record]
    samples, fs = rir_records.read_local(dataset, path)
    message = "The 63 Hz band ends in a later sound"
    with pytest.warns(room.RoomAcousticsWarning, match=message):
        curve = room.decay_curve(
            samples if samples.ndim == 1 else samples[0],
            fs,
            band=63.0,
            fraction=3,
            decay_filtering=cell.decay_filtering,
        )
    times, levels = np.asarray(curve.times), np.asarray(curve.levels)
    first, last = (int(np.argmax(levels <= level)) for level in (-5.0, -35.0))
    line = np.polyfit(times[first : last + 1], levels[first : last + 1], 1)
    np.testing.assert_allclose(-60.0 / line[0], cell.cut, rtol=1e-2)


def test_a_church_band_cut_before_its_later_sound_still_has_no_valid_t30() -> None:
    """The 63 Hz one-third octave of All Saints North Street, York, forward.

    The analysis before these rules read a T30 of 1.198 s, flagged valid. The
    record sounds again 14.436 s after its direct sound, and what the band
    holds from there, 38.06 dB under its start, withholds it. Cut at 14.40 s,
    before that sound, the record reads 1.108 s and flags it not valid: its
    curve starts 48.0 dB over its noise, over the 45 dB ISO 3382-1:2009, 5.3.2
    asks for T30, but the band is 14.5 Hz wide, a product of 16 with that
    decay time, for which the flag asks 52.9 dB. This T30 does not come back
    from the cut record.
    """
    value, valid = _cut_reading_of_a_withheld(_ALL_SAINTS_T30)
    assert not valid
    np.testing.assert_allclose(value, 1.1076, atol=1e-3)
    _, (cut, _) = _whole_and_cut(
        _ALL_SAINTS_T30.record,
        _ALL_SAINTS_T30.analysis,
        _ALL_SAINTS_T30.decay_filtering,
    )
    np.testing.assert_allclose(cut.truncation_level[1], -48.04, atol=0.02)
    assert cut.decay_range is not None
    np.testing.assert_allclose(cut.decay_range[1], 48.04, atol=0.02)
    asked = _decay_range_needed(_T30_RANGE, cut.bandwidth, cut.t30)
    np.testing.assert_allclose(asked[1], 52.9, atol=0.05)


@pytest.mark.parametrize(
    ("analysis", "name", "bands", "times"),
    [
        (((63.0, 8000.0), 1), "t30", [2], [34.522]),
        (((50.0, 10000.0), 3), "t20", [4, 6], [16.333, 29.677]),
        (((50.0, 10000.0), 3), "t30", [7], [10.196]),
    ],
    ids=["250 Hz octave", "125 Hz and 200 Hz thirds", "250 Hz third"],
)
def test_a_church_time_of_10_s_to_35_s_is_read_and_not_flagged_valid(
    analysis: tuple[tuple[float, float], int],
    name: str,
    bands: list[int],
    times: list[float],
) -> None:
    """The other bands of the same church read 0.6 s to 1.8 s.

    Each band has the range and the product of bandwidth and time its flag asks,
    and its curve is no line over that range: 422 to 562 permille, over the 300
    past which no reverberation time is specified from it (ISO 3382-1:2009,
    Clause 6). The values are kept. The 125 Hz one is read to where the level the
    band holds falls, and not to the end of the record, where it read 21.677 s. The
    250 Hz one shows no such fall of its own, and too few of the other bands show one
    for it to be read to theirs.
    """
    result, _ = _measured(
        oracle_data.RIR_OPENAIR_LOCAL, _ALL_SAINTS, *analysis, "time_reversed"
    )
    np.testing.assert_allclose(getattr(result, name)[bands], times, atol=2e-3)
    assert not np.any(getattr(result, f"{name}_valid")[bands])
    by_line = getattr(result, f"nonlinearity_{name}")[bands]
    assert np.all((by_line > 420.0) & (by_line < 565.0))
    alone = dataclasses.replace(result, nonlinearity_t20=None, nonlinearity_t30=None)
    assert np.all(getattr(alone, f"{name}_valid")[bands])


def test_a_coupled_room_short_of_45_db_whole_or_cut_reads_no_t30() -> None:
    """A BRAS coupled-room response, broadband, that its cut does not give back.

    The record of scene CR1, door 3, sounds again 3.243 s after its direct
    sound, and holds what follows 41.15 dB under its start, short of the
    45 dB of ISO 3382-1:2009, 5.3.3 for a T30. Cut at 3.20 s, before that
    sound, it is truncated 43.41 dB down, short of 45 dB itself, and reads
    none either; its T20 reads 3.824 s whole. The analysis before these rules
    read a T30 of 3.994 s, flagged valid, truncated at 46.36 dB.
    """
    samples, fs = rir_records.read(
        "bras/CR1_RIR_DoorAngle3_LS1_MP4_Genelec8020c_LSorientation-02.wav"
    )
    response = samples if samples.ndim == 1 else samples[0]
    readings = []
    for record in (response, response[: round(3.20 * fs)]):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", room.RoomAcousticsWarning)
            result = room.room_parameters(record, fs, limits=None)
        readings.append((result, [str(item.message) for item in caught]))
    (whole, advisories), (cut, silent) = readings
    assert _sounds_again_at(advisories) == pytest.approx(3.243, abs=0.001)
    assert not silent, silent
    for result, level in ((whole, -41.15), (cut, -43.41)):
        assert np.isnan(result.t30[0])
        assert not result.t30_valid[0]
        np.testing.assert_allclose(result.truncation_level[0], level, atol=0.02)
    assert whole.t20_valid[0]
    np.testing.assert_allclose(whole.t20[0], 3.8239, rtol=1e-3)


class _NotRead(NamedTuple):
    """A decay time of a band read as the record cut before its later sound.

    The receiver of the Sommertheater, the analysis and the band, the level in
    dB of what the band holds after the cut, and two readings in s, both
    flagged valid: that of the whole record with the later sound in the band,
    and that of the record cut there.
    """

    receiver: int
    limits: tuple[float, float]
    fraction: int
    band: int
    decay_filtering: str
    quantity: str
    level: float
    whole: float
    cut: float


_NOT_READ = (
    _NotRead(3, (63.0, 80.0), 3, 0, _REVERSED, "t30", -44.2, 1.0169, 1.0327),
    _NotRead(3, (63.0, 80.0), 3, 0, _FORWARD, "t30", -44.4, 1.1737, 1.1851),
    _NotRead(6, (63.0, 125.0), 1, 0, _REVERSED, "t20", -34.7, 0.9654, 0.9805),
    _NotRead(6, (63.0, 125.0), 1, 0, _FORWARD, "t20", -34.8, 0.9606, 0.9775),
    _NotRead(6, (250.0, 315.0), 3, 1, _REVERSED, "t30", -43.6, 1.1499, 1.1499),
    _NotRead(6, (250.0, 315.0), 3, 1, _FORWARD, "t30", -43.6, 1.1351, 1.1357),
    _NotRead(6, (250.0, 315.0), 3, 0, _FORWARD, "t30", -40.4, 1.3255, 1.3290),
)


@pytest.mark.parametrize(
    "cell",
    _NOT_READ,
    ids=[
        f"R{c.receiver} {c.limits[c.band]:g} Hz {c.decay_filtering}" for c in _NOT_READ
    ],
)
def test_a_stage_band_that_ends_in_the_sweep_images_reads_no_decay_time_near_them(
    cell: _NotRead,
) -> None:
    """Two T20 and five T30 of the Sommertheater, receivers R3 and R6.

    Each band ends in what the record sounds again with, and is read as the
    record cut before it. What it holds after the cut stands less than the
    evaluation range plus 15 dB under its energy (ISO 3382-1:2009, 5.3.3), and
    the record cannot tell whether that belongs to the response: the decay
    time is NaN. The record cut there reads all seven, flagged valid, within
    1.8 % of what the whole one read with the later sound in the band.
    """
    path = _SOMMERTHEATER_AT.format(cell.receiver)
    result, advisories = _measured(
        oracle_data.RIR_DETMOLD, path, cell.limits, cell.fraction, cell.decay_filtering
    )
    assert "ends in a later sound" in _read_as_cut(advisories), advisories
    assert np.isnan(getattr(result, cell.quantity)[cell.band])
    assert not getattr(result, f"{cell.quantity}_valid")[cell.band]
    level = float(result.truncation_level[cell.band])
    np.testing.assert_allclose(level, cell.level, atol=0.06)
    assert level > _DEPTHS[cell.quantity]
    cut = _measured_before_the_later_sound(
        oracle_data.RIR_DETMOLD, path, cell.limits, cell.fraction, cell.decay_filtering
    )
    assert getattr(cut, f"{cell.quantity}_valid")[cell.band]
    value = float(getattr(cut, cell.quantity)[cell.band])
    np.testing.assert_allclose(value, cell.cut, atol=5e-4)
    assert abs(value / cell.whole - 1.0) <= 0.018


@pytest.mark.parametrize(
    ("position", "decay_filtering", "whole", "ts"),
    [
        ("greathall/Omni/x05y10.wav", _REVERSED, 0.2996, 0.1925),
        ("greathall/Omni/x05y10.wav", _FORWARD, 0.2996, 0.1929),
        ("greathall/Omni/x05y11.wav", _REVERSED, 0.2507, 0.1566),
        ("greathall/Omni/x05y11.wav", _FORWARD, 0.2507, 0.1581),
        ("greathall/Omni/x07y10.wav", _REVERSED, 0.2819, 0.1973),
        ("greathall/Omni/x07y10.wav", _FORWARD, 0.1833, 0.1997),
        ("greathall/Omni/x08y08.wav", _REVERSED, 0.3062, 0.2028),
        ("greathall/Omni/x08y08.wav", _FORWARD, 0.3062, 0.2124),
        ("octagon/Omni/x06y08.wav", _REVERSED, 0.2457, 0.1656),
        ("octagon/Omni/x06y08.wav", _FORWARD, 0.2457, 0.1659),
        ("octagon/Omni/x09y10.wav", _REVERSED, 0.2938, 0.1561),
        ("octagon/Omni/x09y10.wav", _FORWARD, 0.2938, 0.1557),
    ],
)
def test_the_centre_time_of_a_hall_band_leaves_the_later_sound_out(
    position: str, decay_filtering: str, whole: float, ts: float
) -> None:
    """The one-third octave of 158 Hz of six records, under both filterings.

    Twelve of the thirteen readings of the measured records that move by more
    than one just noticeable difference of ISO 3382-1:2009, Table A.1, the
    10 ms of Ts: a later sound a second or more after the direct sound weighs
    on a centre time more than on a ratio of energies. ``whole`` is what the
    band read with that sound in it. The deposit publishes no centre time:
    this declares what the reading moves.
    """
    result, advisories = _measured(
        oracle_data.RIR_C4DM, position, (125.0, 200.0), 3, decay_filtering
    )
    assert _read_as_cut(advisories), advisories
    np.testing.assert_allclose(result.ts[1], ts, atol=1e-4)
    assert abs(ts - whole) > 0.010
    before = _measured_before_the_later_sound(
        oracle_data.RIR_C4DM, position, (125.0, 200.0), 3, decay_filtering
    )
    np.testing.assert_allclose(result.ts[1], before.ts[1], atol=1e-4)


def test_a_hall_octave_with_no_decay_line_leaves_the_later_sound_out() -> None:
    """The 125 Hz octave of the Great Hall, x05y11, the thirteenth reading.

    Over the whole record the octave shows no decay line; the record cut
    1.495 s after its direct sound gives it one, with its t1, and what it
    holds after the cut stands over twice the background there. Filtered in
    reverse it reads as that record: Ts 0.140 s for 0.369 s, C80 -1.388 dB for
    -1.739 dB, and ST_late 6.511 dB for 4.815 dB. Forward, what it holds
    after the cut stands 4.6 dB over that background, where 5.0 dB would show
    it: it is read whole, Ts 0.445 s and C80 -2.654 dB.
    """
    octave = (125.0, 250.0)
    result, advisories = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL_X05Y11, octave, 1, _REVERSED
    )
    assert _read_as_cut(advisories) == ["holds a later sound"], advisories
    before = _measured_before_the_later_sound(
        oracle_data.RIR_C4DM, _GREAT_HALL_X05Y11, octave, 1, _REVERSED
    )
    for name, value, tolerance in (
        ("c50", -5.478, 0.002),
        ("c80", -1.388, 0.002),
        ("d50", 0.2208, 1e-4),
        ("ts", 0.1400, 1e-4),
    ):
        read = getattr(result, name)[0]
        np.testing.assert_allclose(read, value, atol=tolerance)
        np.testing.assert_allclose(read, getattr(before, name)[0], atol=tolerance)
    np.testing.assert_allclose(result.truncation_level[0], -5.36, atol=0.01)

    samples, fs = rir_records.read_local(oracle_data.RIR_C4DM, _GREAT_HALL_X05Y11)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    support = room.stage_support(channel, fs, limits=octave)
    np.testing.assert_allclose(support.early[0], 4.575, atol=0.002)
    np.testing.assert_allclose(support.late[0], 6.511, atol=0.002)
    with pytest.warns(room.AuditoriumWarning, match="125 Hz band .* holds a later"):
        late = room.late_lateral_sound_level(
            channel, 0.5 * channel, fs=fs, reference_level=np.zeros(2), limits=octave
        )
    np.testing.assert_allclose(late.levels[0], 21.630, atol=0.002)

    forward, silent = _measured(
        oracle_data.RIR_C4DM, _GREAT_HALL_X05Y11, octave, 1, _FORWARD
    )
    assert not _read_as_cut(silent), silent
    np.testing.assert_allclose(forward.ts[0], 0.4450, atol=1e-4)
    np.testing.assert_allclose(forward.c80[0], -2.654, atol=0.002)


@pytest.mark.parametrize(
    ("dataset", "path", "limits", "band", "decay_filtering", "c80", "t30"),
    [
        pytest.param(
            oracle_data.RIR_OPENAIR,
            _KOLI,
            (50.0, 80.0),
            1,
            _FORWARD,
            27.011,
            1.2251,
            id="Koli 63 Hz",
        ),
        pytest.param(
            oracle_data.RIR_OPENAIR_LOCAL,
            _R19,
            (63.0, 80.0),
            1,
            _REVERSED,
            None,
            1.8006,
            id="r19 79 Hz",
        ),
    ],
)
def test_a_band_whose_cut_record_ends_in_a_dip_is_not_read_as_that_record(
    dataset: oracle_data.LocalDataset,
    path: str,
    limits: tuple[float, float],
    band: int,
    decay_filtering: str,
    c80: float | None,
    t30: float,
) -> None:
    """Two bands that end over the level their cut record ends at, and no more.

    The 63 Hz one-third octave of the fourth site of Koli National Park, and
    the 79 Hz one of St Margaret's Church, receiver 19. The last tenth of the
    record cut where it sounds again is a dip of what the band holds there:
    the whole record ends over twice that level but not over twice what the
    cut one holds after its decay, or over its last fifth where it shows no
    t1, and the band keeps the whole record and its T30, flagged valid. Cut at
    1.0, 1.5, 2.0, 2.5 and 3.0 s the Koli band reads C80 27.19, 27.94, 28.96,
    28.95 and 27.00 dB; only the cut at 3.438 s, where the record sounds
    again, reads 24.75 dB.
    """
    result, advisories = _measured(dataset, path, limits, 3, decay_filtering)
    assert _sounds_again_at(advisories) > 1.0
    assert not _read_as_cut(advisories), advisories
    assert result.t30_valid[band]
    np.testing.assert_allclose(result.t30[band], t30, atol=5e-4)
    if c80 is not None:
        np.testing.assert_allclose(result.c80[band], c80, atol=0.002)


@pytest.mark.parametrize(
    ("path", "limits", "fraction", "band", "says", "rests"),
    [
        pytest.param(
            _OCTAGON_X04Y12,
            (125.0, 200.0),
            3,
            "160 Hz",
            "shows no point where the decay of the band meets its background",
            None,
            id="Octagon x04y12 158 Hz",
        ),
        pytest.param(
            _GREAT_HALL_X05Y11,
            (125.0, 250.0),
            1,
            "125 Hz",
            "reads a band up to where its decay meets its background",
            "On that record the band decays 18 dB before its noise floor",
            id="Great Hall x05y11 125 Hz",
        ),
    ],
)
def test_the_warning_of_a_hall_band_says_what_its_cut_record_gives_it(
    path: str,
    limits: tuple[float, float],
    fraction: int,
    band: str,
    says: str,
    rests: str | None,
) -> None:
    """What a band is read with on the cut record is not always a t1 and 30 dB.

    The 158 Hz one-third octave of the Octagon, x04y12, shows no point on the
    record cut before the later sound where its decay meets its background, so
    ISO 3382-1:2009, 5.3.3 is not said to have read it up to one. The 125 Hz
    octave of the Great Hall, x05y11, has that point 18 dB down, and C, D and Ts
    rest on the tail continued from there.
    """
    _, advisories = _measured(oracle_data.RIR_C4DM, path, limits, fraction, _REVERSED)
    (text,) = (
        line
        for line in advisories
        if line.startswith(f"The {band} band") and "a later sound" in line
    )
    assert says in text
    if rests is not None:
        assert rests in text


def test_the_levels_of_a_library_band_with_a_line_down_to_the_later_sound() -> None:
    """The one-third octave of 158 Hz of the Octagon, position x04y12.

    The band draws a decay line over the whole record, down to the later
    sound, and read L_pE 18.013 dB, L_J 7.398 dB and ST_late -0.500 dB up to
    there. Read as the record cut before that sound it reads 18.352 dB,
    8.234 dB and 0.569 dB. No other one-third octave of the measured records
    moves its levels by more than 0.1 dB. The one of 125 Hz beside it is not
    shown to hold that sound and keeps it, which is what the advisory says.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_C4DM, _OCTAGON_X04Y12)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    response = auditorium._response(channel, fs)
    first = _decay.first_later_sound(response.verdict)
    assert first is not None
    cut = response.onset.index + round(first.time * fs)

    def read(record: NDArray[np.float64]) -> list[float]:
        limits = (125.0, 200.0)
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=r"'(lateral_)?ir' sounds again",
                category=room.AuditoriumWarning,
            )
            level = room.sound_pressure_exposure_level(
                record, fs, limits=limits, fraction=3
            )
            late = room.late_lateral_sound_level(
                record,
                0.5 * record,
                fs=fs,
                reference_level=np.zeros(3),
                limits=limits,
                fraction=3,
            )
            support = room.stage_support(record, fs, limits=limits, fraction=3)
        values = (np.asarray(level), late.levels, support.late)
        return [float(value[1]) for value in values]

    reading = read(channel)
    np.testing.assert_allclose(reading, [18.352, 8.234, 0.569], atol=0.002)
    np.testing.assert_allclose(reading, read(channel[:cut]), atol=0.05)
