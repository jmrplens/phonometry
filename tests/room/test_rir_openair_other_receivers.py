#  Copyright (c) 2026. Jose Manuel Requena Plens
"""OpenAIR values that move against a table printed for another receiver.

OpenAIR prints one table of room parameters for each space, which names no
response. For Hendrix Hall it matches the response of receiver F1 (T30 within
0.4 % rms and C80 within 0.44 dB rms over the octaves from 125 Hz to 8 kHz),
for St. Margaret's Church receiver 17 (1.5 % and 0.20 dB) and for Koli
National Park in winter the four-way response of site 1 (C80 within 0.16 dB):
compared with the other responses of those spaces, the table is evidence of
the space, not of the response. Eight values of three of those other
responses move out of one just noticeable difference of the table, each
held here with what the record holds there:

- Hendrix Hall, receivers 1 and 2, and St. Margaret's Church, receivers 1
  and 4: the record sounds again after its decay has met its background,
  and a band whose decay holds a later level 10 dB over the line it
  followed keeps its decay times 10 dB clear of what it holds from there
  (ISO 3382-1:2009, 5.3.3 has no point where such a decay meets the noise);
- St. Margaret's Church, receiver 26, and Koli National Park, site 4: a band
  that no longer follows its line where the record ends adds no tail under
  it, and keeps the level it was truncated at.

The bands of St. Margaret's Church end in gates, one after another, and the
two values of receivers 1 and 4 belong to a class. Over its 78 responses, in
octaves and broadband under both filterings, 110 decay times that the
analysis that read each record as one decay flagged valid are withheld. 55
are T30 over 3 s, of the 63 Hz octave, read on the plateau the gates leave.
The other 55, under 3 s, are plausible: 21 T20 of the 63 Hz octave in 11
responses, and 34 T30, of that octave in 14, of the 125 Hz octave in three
and broadband in one. The 63 Hz T20 of receiver 9 stands here for the first
of those.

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
    ("decay_filtering", "t20", "level"),
    [("time_reversed", 1.6715, -42.678), ("forward", 1.6634, -42.671)],
)
def test_a_church_band_over_a_gated_tail_reads_no_t30(
    decay_filtering: str, t20: float, level: float
) -> None:
    """The 125 Hz octave of St. Margaret's Church, York, receiver 4.

    The record runs 16.8 s; its bands end in a gate one after another, the
    8 kHz octave near 3.7 s and the 125 Hz octave near 12.8 s, and its last
    tenth holds what the gates leave, 40 dB to 60 dB under the background the
    low octaves hold before them. Over that tenth the record sounds again
    7.942 s after its direct sound. What the 125 Hz octave holds from there
    lies 42.7 dB under its whole energy, short of 45 dB: no T30 is read, as
    for receiver 3 (``test_rir_band_sounds_again.py``). The analysis that
    read the record as one decay read 1.7947 s (1.7836 s forward), and the
    record read up to 12 s, before the gate of that octave, reads 1.745 s
    (1.734 s) on that analysis and on this one alike; OpenAIR prints 1.82 s
    for the space, the table of receiver 17.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r4_3rd_configuration"),
        (125.0, 250.0),
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(7.942, abs=0.001)
    assert np.isnan(result.t30[0])
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t20[0], t20, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "level"),
    [("time_reversed", -34.530), ("forward", -34.529)],
)
def test_a_church_band_over_a_gated_tail_reads_no_t20(
    decay_filtering: str, level: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 9.

    The record, of the church's third configuration, sounds again 4.717 s
    after its direct sound, over a last tenth its gates leave as receiver 4's
    does. What the 63 Hz octave holds from there lies 34.5 dB under its whole
    energy, short of the 35 dB a T20 keeps clear of (ISO 3382-1:2009, 5.3.3,
    the evaluation range plus 15 dB): neither T20 nor T30 is read. The
    analysis that read the record as one decay read T20 1.5974 s (1.5894 s
    forward), flagged valid, and a T30 of 38.9 s (37.8 s), flagged valid too,
    over the plateau the gates leave. The record read up to 12 s raises no
    warning and gives T20 1.560 s (1.546 s) and T30 1.582 s (1.617 s) on that
    analysis and on this one alike.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r9_3rd_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(4.717, abs=0.001)
    assert np.isnan(result.t20[0])
    assert np.isnan(result.t30[0])
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t30", "level"),
    [("time_reversed", 2.5547, -56.601), ("forward", 2.5650, -56.321)],
)
def test_a_church_band_over_a_gated_tail_keeps_its_t30_clear_of_it(
    decay_filtering: str, t30: float, level: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 1.

    The record sounds again 13.259 s after its direct sound, over a last
    tenth its gates leave as receiver 4's does. The 63 Hz octave keeps its
    T30 clear of what it holds from there and adds no tail under it: 2.5547 s
    time-reversed (2.5650 s forward), truncated 56.6 dB under its start,
    where the analysis that read the record as one decay read 2.5629 s
    (2.5698 s), truncated at 63.3 dB with a tail added under it. The value
    moves 0.3 %; OpenAIR's 2.69 s for the space is the table of receiver 17,
    whose own 63 Hz octave reads 29 % over it.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r1_1st_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert _sounds_again_at(advisories) == pytest.approx(13.259, abs=0.001)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


@pytest.mark.parametrize(
    ("decay_filtering", "t30", "level"),
    [("time_reversed", 2.1495, -48.889), ("forward", 2.1769, -48.565)],
)
def test_a_church_band_that_leaves_its_line_at_its_gate_adds_no_tail(
    decay_filtering: str, t30: float, level: float
) -> None:
    """The 63 Hz octave of St. Margaret's Church, York, receiver 26.

    The record does not sound again; its 125 Hz octave does, before it meets
    its background. The 63 Hz octave meets its background and ends in its
    gate near 14.3 s: where the record ends it no longer follows its line,
    and it adds no tail under it (ISO 3382-1:2009, 5.3.3, the correction of
    Equation (3) presumes the decay goes on along that line). Truncated
    48.9 dB (48.6 dB forward) under its start, as the analysis that added
    the tail truncated it, it reads T30 2.1495 s (2.1769 s) where that
    analysis read 2.4785 s (2.6006 s). Read up to
    13 s, before the gate, the record gives 1.573 s (1.623 s) on both
    analyses: the value moves toward that reading. OpenAIR's 2.69 s is the
    table of receiver 17.
    """
    result, advisories = _measured(
        oracle_data.RIR_OPENAIR_LOCAL,
        _ST_MARGARETS.format("r26_3rd_configuration"),
        (63.0, 125.0),
        decay_filtering,
    )
    assert not any("The response sounds again" in text for text in advisories)
    assert bool(result.t30_valid[0])
    np.testing.assert_allclose(result.t30[0], t30, atol=5e-4)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.005)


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
