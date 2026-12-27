#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured bands that sound again before they meet their background.

A band that falls, then rises 10 dB or more over the lowest level it has
reached and over the line it followed, for longer than the window, before its
decay meets its background, has no point where ISO 3382-1:2009, 5.3.3 has the
decay meet the noise: no decay time is read within 10 dB of all it holds from
where it falls lowest, and a warning names the band
(``test_a_band_that_sounds_again_before_its_background_reads_no_decay_time``
in ``tests/room/test_no_decay_records.py``). The record cannot tell such a
sound from a slower second decay that takes over from the first, a few
decibels over a dip of the band, and the rule withholds both.

Over the 2346 measured records of the catalogue, read in octaves with each
filtering of the decay and once in broadband, which has no band filter to run
either way, and 143 of them also read in one-third octaves with each filtering
(those with published values in one-third octaves and those that sound again),
it withholds in 48 records 194 values the analysis before it read and flagged
valid: 171 in octaves, 9 broadband and 14 in one-third octaves. Where a
published value exists, six of them lay within one just noticeable
difference of it: the T20 of a gallery position of the St. Nicholas chapel
at 200 Hz (``test_rir_stnicholas_oracle.py``), and the two held here, each
under both filterings. The T30 of an ACE lecture room at 6.3 kHz, above the
bands its oracle compares, is held in ``test_rir_ace_oracle.py``.

Read to the end the fall of their record leaves
(``tests/room/test_rir_edited_end_local.py``), the records that end under
the background their decay met hold no band that sounds again: in octaves
and broadband the rule then withholds 116 of those values in 17 records,
111 in octaves and 5 broadband, where it withheld 180 in 45, and of the
six that lay within one just noticeable difference four remain, as the
church band held here reads its T30 once its gated end is left out.
"""

from __future__ import annotations

import re
import warnings

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

_ST_MARGARETS = (
    "extracted/st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/b-format/"
    "r3_1st_configuration.wav"
)


#: The opening of the warning of a record that ends under its background.
_EDITED = "The record ends under the background its decay met"


def _octaves(
    channel: np.ndarray, fs: float, limits: tuple[float, float], decay_filtering: str
) -> tuple[room.RoomAcousticsResult, list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, limits, 1, decay_filtering=decay_filtering
        )
    return result, [str(item.message) for item in caught]


def _falls_lowest(advisories: list[str], label: str) -> tuple[float, float]:
    """The time a band falls lowest and the level it holds from there, in s and dB."""
    found = [
        re.search(
            rf"The {label} Hz band sounds again before its decay meets its "
            r"background: it falls lowest ([0-9.]+) s after .* lies ([0-9.]+) dB "
            r"under its whole energy",
            text,
        )
        for text in advisories
    ]
    matches = [match for match in found if match]
    assert len(matches) == 1, advisories
    return float(matches[0].group(1)), -float(matches[0].group(2))


@pytest.mark.parametrize(
    ("decay_filtering", "lowest_s"),
    [("time_reversed", 0.447), ("forward", 0.449)],
)
def test_a_band_with_a_slower_second_decay_reads_no_t20_or_t30(
    decay_filtering: str, lowest_s: float
) -> None:
    """The 2 kHz octave of the second position of OpenAIR's P/L/001 (committed W).

    The band falls 53 dB under its maximum by 0.45 s after the direct sound
    and then holds between 38 dB and 57 dB under it for the next 0.6 s at
    least: a slower decay than the one it followed, 10 dB and more over the
    line of that first decay. The analysis before the rule
    read T20 0.465 s and T30 1.270 s time-reversed (1.267 s forward), with
    a curvature of 173 % and ξ30 of 144 ‰, past the 10 % and 10 ‰ of ISO
    3382-2:2008, Annex B; OpenAIR's page prints T30 1.23 s for the space
    (one table that names no position), and that T30 lay 0.64 just
    noticeable differences from it. What the band holds from 0.45 s on lies
    33.4 dB under its whole energy, so neither T20 nor T30 is read; its
    early decay time, 0.236 s, stays.
    """
    ir, fs = rir_records.read("openair/pl001/PL001F2_W.wav")
    result, advisories = _octaves(ir, fs, (1000.0, 4000.0), decay_filtering)
    when, level = _falls_lowest(advisories, "2k")
    assert when == pytest.approx(lowest_s)
    assert level == pytest.approx(-33.4)
    assert np.isnan(result.t20[1])
    assert np.isnan(result.t30[1])
    assert bool(result.edt_valid[1])
    np.testing.assert_allclose(result.edt[1], 0.2361, atol=5e-4)


@pytest.mark.parametrize(
    ("decay_filtering", "t30"),
    [("time_reversed", (1.7639, 1.7883)), ("forward", (1.7532, 1.7974))],
)
def test_a_church_band_that_rose_late_reads_its_t30_once_the_gated_end_is_left_out(
    decay_filtering: str, t30: tuple[float, float]
) -> None:
    """The 125 Hz octave of St. Margaret's Church, York, receiver 3.

    The record runs 16.8 s; its bands end in gates one after another, and its
    last tenth lies 40 dB to 60 dB under the background the low octaves hold
    before them: no background (ISO 3382-1:2009, 4.2.2.3). Read on that
    tenth, 3.9 s after the direct sound the band, 71 dB under its maximum,
    rose 10 dB or more over that level for longer than its window of 90 ms,
    and what it held from there lay 44.6 dB under its whole energy, 0.4 dB
    short of the 45 dB a T30 keeps clear of: no T30 was read. Read as the
    record that ends 12.635 s after its direct sound, before the fall, the
    band does not sound again and reads T30 1.7883 s time-reversed (1.7974 s
    forward), within one just noticeable difference of the 1.82 s the
    OpenAIR data tables print for the space (one table that names no
    response), as the file read up to 12 s reads on the analysis before this
    reading (1.788 s and 1.797 s). The 63 Hz octave reads 1.7639 s
    (1.7532 s), where the analysis that read the gated tenth as the
    background read 2.757 s (2.772 s) over the plateau the gates leave.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, _ST_MARGARETS)
    result, advisories = _octaves(samples[0], fs, (63.0, 250.0), decay_filtering)
    assert not any("band sounds again" in text for text in advisories)
    edited = [text for text in advisories if text.startswith(_EDITED)]
    assert len(edited) == 1
    assert "ends 12.635 s after its direct sound" in edited[0]
    assert np.all(result.t30_valid[:2])
    np.testing.assert_allclose(result.t30[:2], t30, atol=5e-4)
