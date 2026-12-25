#  Copyright (c) 2026. Jose Manuel Requena Plens
"""OpenAIR values that move against a table printed for another receiver.

OpenAIR prints one table of room parameters for each space, which names no
response. For Hendrix Hall it matches the response of receiver F1 (T30 within
0.4 % rms and C80 within 0.44 dB rms over the octaves from 125 Hz to 8 kHz),
for St. Margaret's Church receiver 17 (1.5 % and 0.20 dB) and for Koli
National Park in winter the four-way response of site 1 (C80 within 0.16 dB):
compared with the other responses of those spaces, the table is evidence of
the space, not of the response. The values held here move against the
table, or move across the edge of one just noticeable difference of it,
each with what the record holds there:

- Hendrix Hall, receivers 1 and 2: the record sounds again after its decay
  has met its background, and a band whose decay holds a later level 10 dB
  over the line it followed keeps its decay times 10 dB clear of what it
  holds from there (ISO 3382-1:2009, 5.3.3 has no point where such a decay
  meets the noise);
- Koli National Park, site 4: a band that no longer follows its line where
  the record ends adds no tail under it, and keeps the level it was
  truncated at;
- St. Margaret's Church: its bands end in gates, one after another, and its
  records end 40 dB to 60 dB under the background the low octaves hold
  before the gates. That last tenth is no background (4.2.2.3), and each
  record is read as the one that ends before the fall. Read on that tenth,
  as the background, the 63 Hz octave read the plateau the gates leave,
  T30 over 3 s or a value near the table's 2.69 s, and a later sound held
  back decay times the record cut before its gates reads.

Over the church's 78 responses, in octaves and broadband under both
filterings, the analysis that read each record as one decay flagged 83
decay times over 3 s valid, all T30, read on that plateau; read before the
fall, two remain, the 63 Hz octave of receiver 20 of the third
configuration, whose broadband response holds no fall to find (a strict
expected failure here). Of the values that analysis flagged valid, 41 are
withheld: 33 of those T30 over 3 s, and eight under 3 s, where the record
read before its fall sounds again and the band holds too little decay
before that sound (three receivers, held here, and the 63 Hz T20 of
receiver 14 of the second configuration, whose record does not end under
its background and which the analysis that read the gated tenth as the
background withheld already). The 63 Hz T30 of the others are read from
1.5 s to 2.1 s, the range the 125 Hz octaves of the church read.

None of these responses is committed: Koli is pinned in
``tests/data/rir/openair`` beside what it commits, Hendrix Hall and St.
Margaret's Church in ``tests/data/rir/openair-local``. Each test reads the
full set or skips and says where to get it; in CI they skip by design.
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

_HENDRIX = (
    "extracted/hendrix-hall/Hendrix-Hall-UoY/Hendrix-Hall-UoY/HH-Bformat/"
    "IR_Eigenmike{}_processed_Bformat.wav"
)
_ST_MARGARETS = (
    "extracted/st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/b-format/{}.wav"
)
_KOLI = (
    "extracted/koli-national-park-winter/koli-national-park-winter/"
    "koli-national-park-winter/b-format/koli_snow_site4_1way_bformat.wav"
)


def _measured(
    dataset: oracle_data.LocalDataset,
    path: str,
    limits: tuple[float, float],
    decay_filtering: str,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The first channel of ``path`` in octaves, and the text of each warning."""
    samples, fs = rir_records.read_local(dataset, path)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, limits, 1, decay_filtering=decay_filtering
        )
    return result, [str(item.message) for item in caught]


#: The opening of the warning of a record that ends under its background.
_EDITED = "The record ends under the background its decay met"


def _edited_at(advisories: list[str]) -> float:
    """The time the warning of an edited end gives for where it is read to end."""
    found = [
        re.search(r"ends ([0-9.]+) s after its direct sound", text)
        for text in advisories
        if text.startswith(_EDITED)
    ]
    times = [float(match.group(1)) for match in found if match]
    assert len(times) == 1, advisories
    return times[0]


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
    ("decay_filtering", "t30", "level"),
    [("time_reversed", 2.2315, -48.563), ("forward", 2.1519, -47.154)],
)
def test_a_hall_band_of_a_record_that_sounds_again_keeps_its_t30_clear_of_it(
    decay_filtering: str, t30: float, level: float
) -> None:
    """The 63 Hz octave of Hendrix Hall, receiver 1.

    The record runs 3.0 s and sounds again 1.909 s after its direct sound.
    The band keeps its T30 10 dB clear of what it holds from there: 2.2315 s
    time-reversed (2.1519 s forward), truncated 48.6 dB under its start,
    where the analysis that read the record as one decay read 2.1496 s
    (2.0882 s) truncated at 54.0 dB. OpenAIR prints T30 2.08 s at 63 Hz for
    the space; receiver F1, whose response the table matches, reads it
    within 0.1 %. The record fades out over its last 0.1 s, and the fade is
    not what makes it sound again: read up to 2.85 s, before it, the record
    sounds again still, 1.683 s after its direct sound, and the band reads
    T20 1.221 s (1.027 s) and no T30, truncated 42.97 dB (41.79 dB) under its
    start. So read it gave 2.132 s (2.078 s) on the analysis that read the
    record as one decay: the value of the whole record moves 4.7 % (3.6 %)
    from that reading, within one just noticeable difference of it.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _HENDRIX.format("HHR1"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(1.909, abs=0.001)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "level"),
    [("time_reversed", 1.2590, -42.237), ("forward", 1.0559, -41.363)],
)
def test_a_hall_band_of_a_record_that_sounds_again_reads_no_t30(
    decay_filtering: str, t20: float, level: float
) -> None:
    """The 63 Hz octave of Hendrix Hall, receiver 2.

    The record sounds again 1.570 s after its direct sound. What the 63 Hz
    octave holds from there lies 42.2 dB (41.4 dB forward) under its whole
    energy, short of the 45 dB a T30 keeps clear of: no T30 is read; the T20
    stays. The record fades out over its last 0.1 s as receiver 1's does, and
    the fade is not what makes it sound again: read up to 2.85 s, before it,
    the record sounds again still, 1.476 s after its direct sound, and the
    band reads T20 1.251 s (1.055 s) and no T30, truncated 42.83 dB
    (40.67 dB) under its start. The analysis that read the record as one
    decay read 2.0651 s (1.9387 s), and the record read up to 2.85 s 1.874 s
    (1.751 s): the T30 the band gave moved 10 % with where the record was
    cut, and OpenAIR's 2.08 s is the table of receiver F1.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _HENDRIX.format("HHR2"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(1.570, abs=0.001)
    assert np.isnan(result.t30[0])
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t20[0], t20, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t30"),
    [("time_reversed", (1.5674, 1.7588)), ("forward", (1.6188, 1.7485))],
)
def test_a_church_band_read_before_its_gated_end_reads_its_t30(
    decay_filtering: str, t30: tuple[float, float]
) -> None:
    """The 63 Hz and 125 Hz octaves of St. Margaret's Church, York, receiver 4.

    The record runs 16.8 s; its bands end in a gate one after another, the
    8 kHz octave near 3.7 s and the 125 Hz octave near 12.8 s, and its last
    tenth holds what the gates leave, 40 dB to 60 dB under the background the
    low octaves hold before them: no background (ISO 3382-1:2009, 4.2.2.3).
    Read on that tenth, the record sounded again 7.942 s after its direct
    sound, and the 125 Hz octave read no T30. Each band is read as the record
    that ends 12.576 s after its direct sound, before the fall: the record
    does not sound again, and the 125 Hz octave reads T30 1.7588 s
    time-reversed (1.7485 s forward), within one just noticeable difference
    of the 1.82 s OpenAIR prints for the space, the table of receiver 17. The
    file read up to 12 s reads 1.745 s (1.734 s) on the analysis before this
    reading; the analysis that read the record as one decay read 1.7947 s
    (1.7836 s), and a T30 of 3.93 s (3.91 s) at 63 Hz over the plateau the
    gates leave, where this reads 1.5674 s (1.6188 s).
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r4_3rd_configuration"),
        (63.0, 250.0),
        decay_filtering,
    )
    assert _edited_at(advisories) == pytest.approx(12.576, abs=0.001)
    assert not any("sounds again" in text for text in advisories)
    assert np.all(result.t30_valid[:2])
    np.testing.assert_allclose(result.t30[:2], t30, atol=5e-4)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30"),
    [("time_reversed", 1.5591, 1.5793), ("forward", 1.5454, 1.6142)],
)
def test_a_church_band_read_before_its_gated_end_reads_its_t20(
    decay_filtering: str, t20: float, t30: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 9.

    The record, of the church's third configuration, ends over a tenth its
    gates leave under their background, as receiver 4's does. Read on that
    tenth it sounded again 4.717 s after its direct sound, and the octave
    held 34.5 dB of decay before that sound: no T20, no T30. Read as the
    record that ends 12.729 s after its direct sound, before the fall, it
    reads T20 1.5591 s time-reversed (1.5454 s forward) and T30 1.5793 s
    (1.6142 s), both valid, their decay 51.6 dB and 52.1 dB over the noise,
    as the file read up to 12 s does on the
    analysis before this reading: T20 1.560 s (1.546 s), T30 1.582 s
    (1.617 s). The analysis that read the record as one decay read T20
    1.5974 s (1.5894 s), and over the plateau the gates leave a T30 of
    38.9 s (37.8 s), both flagged valid.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r9_3rd_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _edited_at(advisories) == pytest.approx(12.729, abs=0.001)
    assert not any("sounds again" in text for text in advisories)
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t20[0], t20, atol=5e-4)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)


@pytest.mark.parametrize(
    ("decay_filtering", "t30", "level"),
    [("time_reversed", 1.9116, -55.557), ("forward", 1.9215, -55.517)],
)
def test_a_church_band_read_before_its_gated_end_keeps_its_t30_clear_of_a_later_sound(
    decay_filtering: str, t30: float, level: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 1.

    Read as the record that ends 12.591 s after its direct sound, before the
    fall its gates leave, the record sounds again 6.668 s after its direct
    sound. The 63 Hz octave keeps its T30 clear of what it holds from there:
    1.9116 s time-reversed (1.9215 s forward), truncated 55.6 dB under its
    start. Read on the gated tenth, the record sounded again 13.259 s after
    its direct sound and the octave read 2.5547 s (2.5650 s); the analysis
    that read the record as one decay read 2.5629 s (2.5698 s), truncated at
    63.3 dB with a tail added, over the plateau the gates leave. Those lay
    within one just noticeable difference of the 2.69 s OpenAIR prints for
    the space, the table of receiver 17, whose own 63 Hz octave reads 29 %
    over it; this reading lies 29 % under it, where the 125 Hz octaves of the
    church read 1.6 s to 1.9 s.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r1_1st_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _edited_at(advisories) == pytest.approx(12.591, abs=0.001)
    assert _sounds_again_at(advisories) == pytest.approx(6.668, abs=0.001)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t30", "level"),
    [("time_reversed", 1.5731, -58.474), ("forward", 1.6308, -55.850)],
)
def test_a_church_band_read_before_its_gate_reads_the_decay_under_its_plateau(
    decay_filtering: str, t30: float, level: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 26.

    The 63 Hz octave meets its background and ends in its gate near 14.3 s,
    and the record over a tenth its gates leave under their background. Read
    on that tenth, the octave no longer followed its line where the record
    ends and added no tail under it: T30 2.1495 s time-reversed (2.1769 s
    forward), where the analysis that added the tail read 2.4785 s
    (2.6006 s), the second within one just noticeable difference of the
    2.69 s OpenAIR prints for the space, the table of receiver 17. Read as
    the record that ends 12.743 s after its direct sound, before the fall, it
    reads 1.5731 s (1.6308 s), truncated 58.5 dB (55.9 dB) under its start,
    and the file read up to 13 s reads 1.573 s (1.623 s) on the analysis
    before this reading.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r26_3rd_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _edited_at(advisories) == pytest.approx(12.743, abs=0.001)
    assert not any("sounds again" in text for text in advisories)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("receiver", "limits", "band", "decay_filtering", "t30"),
    [
        ("r3_1st", (63.0, 125.0), 0, "time_reversed", 1.7639),
        ("r3_1st", (63.0, 125.0), 0, "forward", 1.7532),
        ("r20_2nd", (63.0, 125.0), 0, "time_reversed", 2.0682),
        ("r20_2nd", (63.0, 125.0), 0, "forward", 2.0774),
        ("r18_1st", (125.0, 250.0), 0, "forward", 1.7280),
        ("r26_2nd", (2000.0, 4000.0), 1, "forward", 1.0925),
    ],
)
def test_a_church_band_read_before_its_gated_end_leaves_the_table(
    receiver: str,
    limits: tuple[float, float],
    band: int,
    decay_filtering: str,
    t30: float,
) -> None:
    """Six more T30 of St. Margaret's Church that leave one JND of the table.

    Each record is read as the one that ends before the fall its gates
    leave (ISO 3382-1:2009, 4.2.2.3). The 63 Hz octaves of receivers 3 and
    20 read 1.7639 s and 2.0682 s time-reversed (1.7532 s and 2.0774 s
    forward), as the files read up to 12 s do on the analysis before this
    reading (1.762 s and 2.069 s; 1.756 s and 2.079 s). The analysis that
    read the gated tenth as the background read the plateau the gates leave,
    2.757 s and 2.714 s (2.772 s and 2.693 s), within one just noticeable
    difference of the 2.69 s OpenAIR prints for the space, the table of
    receiver 17; the analysis that read each as one decay read 3.208 s and
    2.768 s (3.353 s and 2.741 s). Two forward values move across the edge
    of that difference and no further: the 125 Hz octave of receiver 18,
    1.7318 s to 1.7280 s against 1.82 s, and the 4 kHz octave of the second
    configuration of receiver 26, 1.0927 s to 1.0925 s against 1.15 s.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format(f"{receiver}_configuration"),
        limits,
        decay_filtering,
    )
    assert any(_EDITED in text for text in advisories)
    assert bool(result.t30_valid[band])
    np.testing.assert_allclose(result.t30[band], t30, atol=5e-4)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("receiver", "band", "name", "again", "level"),
    [
        ("r11_1st", 1, "t30", 5.940, -38.66),
        ("r14_1st", 0, "t30", 2.424, -42.78),
        ("r25_1st", 0, "t20", 5.712, -32.60),
    ],
)
def test_a_church_band_of_a_record_that_sounds_again_before_its_gated_end(
    receiver: str,
    band: int,
    name: str,
    again: float,
    level: float,
    decay_filtering: str,
) -> None:
    """Three decay times under 3 s that the analysis of one decay read.

    Read as the record that ends before the fall its gates leave, each of
    these three records of St. Margaret's Church sounds again after its
    decay has met its background, and the band holds too little decay
    before that sound for the decay time (ISO 3382-1:2009, 5.3.3), as the
    file read up to 12 s holds on the analysis before this reading: the
    125 Hz T30 of receiver 11, which the analysis that read the record as
    one decay read 2.024 s time-reversed (2.028 s forward), the 63 Hz T30 of
    receiver 14, 2.064 s (2.062 s), and the 63 Hz T20 of receiver 25,
    1.958 s (1.985 s), all three of the first configuration.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format(f"{receiver}_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert any(_EDITED in text for text in advisories)
    assert _sounds_again_at(advisories) == pytest.approx(again, abs=0.001)
    assert np.isnan(getattr(result, name)[band])
    np.testing.assert_allclose(result.truncation_level[band], level, atol=0.02)


@pytest.mark.parametrize(
    ("receiver", "decay_filtering", "again", "level", "t20"),
    [
        ("r20_1st", "time_reversed", 3.827, -39.61, 2.1006),
        ("r20_1st", "forward", 3.827, -39.67, 2.0872),
        ("r24_1st", "time_reversed", 2.862, -39.30, 1.7499),
        ("r24_1st", "forward", 2.862, -39.30, 1.8420),
        ("r2_1st", "time_reversed", 5.030, -40.69, 1.9436),
        ("r2_1st", "forward", 5.030, -40.66, 1.9387),
        ("r2_3rd", "time_reversed", 2.298, -44.26, 1.8397),
        ("r2_3rd", "forward", 2.298, -44.46, 1.8221),
    ],
)
def test_a_church_t30_read_on_the_plateau_its_gates_leave_is_not_read(
    receiver: str, decay_filtering: str, again: float, level: float, t20: float
) -> None:
    """Four 63 Hz T30 over 3 s that the gated tenth read as the background.

    Read on the last tenth its gates leave, the 63 Hz octave of each of these
    records of St. Margaret's Church read a T30 on the plateau those gates
    leave, flagged valid: 7.736 s time-reversed (7.696 s forward) for
    receiver 20 and 36.47 s (36.06 s) for receiver 24 of the first
    configuration, 8.932 s (8.822 s) for receiver 2 of the first and
    19.56 s (18.97 s) for receiver 2 of the third, against T20 of 1.9 s to
    2.1 s, and the analysis that read each record as one decay read them
    alike. Read as the record that ends before the fall its gates leave, each
    sounds again after its decay has met its background, and the octave,
    truncated 39 dB to 45 dB under its start, holds too little decay before
    that sound for a T30 (ISO 3382-1:2009, 5.3.3): none is read, and its T20
    stays.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format(f"{receiver}_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert any(_EDITED in text for text in advisories)
    assert _sounds_again_at(advisories) == pytest.approx(again, abs=0.001)
    assert np.isnan(result.t30[0])
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t20[0], t20, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.01)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30", "nonlinearity"),
    [("time_reversed", 1.800, 8.385, 383.0), ("forward", 1.835, 8.454, 381.0)],
)
def test_a_church_band_over_a_plateau_with_no_fall_reads_no_long_t30(
    decay_filtering: str, t20: float, t30: float, nonlinearity: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, receiver 20, third configuration.

    The rule that reads a record before the fall it ends with finds none in
    this one, and the octave reads T30 8.385 s time-reversed (8.454 s
    forward) over the plateau the gates leave, against T20
    1.800 s (1.835 s); the analysis that read the record as one decay read
    12.79 s (13.58 s). The value is kept and is not flagged valid: its line
    leaves 383 permille (381), over the 300 past which no reverberation time is
    specified from it (ISO 3382-1:2009, Clause 6). T20 is valid.
    """
    result, _ = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r20_3rd_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    np.testing.assert_allclose(result.t20[0], t20, atol=5e-4)
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    assert not bool(result.t30_valid[0])
    assert result.nonlinearity_t30 is not None
    np.testing.assert_allclose(result.nonlinearity_t30[0], nonlinearity, atol=0.6)


@pytest.mark.parametrize(
    ("decay_filtering", "c80"),
    [("time_reversed", 21.028), ("forward", 21.024)],
)
def test_an_outdoor_band_held_until_the_record_sounds_again_adds_no_tail_to_c80(
    decay_filtering: str, c80: float
) -> None:
    """The 63 Hz octave of the fourth site of Koli National Park in winter.

    The band holds a fading plateau until the record sounds again 3.44 s
    after its direct sound and no longer follows its line where the record
    ends (``test_rir_decay_to_t1.py`` holds its decay times): it adds no tail,
    and its C80 reads 21.03 dB (21.02 dB forward). The analysis that read
    the record as one decay added a tail of 65 s past the end of the record
    and read 18.50 dB (19.58 dB). Read up to 2.9 s, before the later sound,
    the record gives 38.1 dB (34.4 dB) on both analyses, and the other sites
    of the space 34 dB to 49 dB; OpenAIR's 18.68 dB at 62.5 Hz is the table
    of the four-way response of site 1.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR, _KOLI, (63.0, 125.0), decay_filtering
    )
    assert _sounds_again_at(advisories) == pytest.approx(3.438, abs=0.001)
    np.testing.assert_allclose(result.c80[0], c80, atol=0.005)
