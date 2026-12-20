#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Measured records that end under the background their decay met.

A record faded out or gated at its end holds no background in its last
tenth (ISO 3382-1:2009, 4.2.2.3), and the library reads it as the record
that ends before that fall: every band ends there, and earlier where its
own level falls the same way. Four records of the suite end so, each held
here with its witness:

- Terry's Factory Warehouse: the committed omnidirectional response holds
  its background from about 7 s to 18.5 s and then falls 40 dB under it;
  the W channel of the B-format response is its first 11.8 s, sample for
  sample, and read before the fall the response reads what that channel
  reads, which the record read as one decay left by up to 11 %;
- Creswell Crags from the boathouse: a record of 2.66 s faded from about
  1.73 s, whose low octaves are still decaying where it is read to end;
- the hallway of the MIT IR Survey (``h055``) and the second position of the
  Live Room of the University of York: short rooms whose last tenth lies
  under the background before it.

The B-format and hallway files are not committed: each test that reads one
reads the full set or skips and says where to get it, and in CI it skips by
design.
"""

from __future__ import annotations

import functools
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

_OMNI = "openair/terrys-factory-warehouse/terrys_warehouse_omni.wav"
_W = (
    "extracted/terrys-factory-warehouse/terrys-factory-warehouse/"
    "terrys-factory-warehouse/b-format/terrys_warehouse_b_format.wav"
)
_BOATHOUSE = (
    "extracted/creswell-crags/creswell-crags/creswell-crags/b-format/"
    "4_r_cragent_s_boathouse2.wav"
)
_HALLWAY = "Audio/h055_Hallway_House_3txts.wav"
_LIVE_ROOM = "extracted/LiveRoom_PEEB/B-Format/S2R3_LiveRoom_IR_1.wav"

#: The opening of the warning of a record that ends under its background.
_EDITED = "The record ends under the background its decay met"
OCTAVES = (63.0, 8000.0)


def _read(
    samples: NDArray[np.float64],
    fs: float,
    limits: tuple[float, float] | None,
    decay_filtering: str,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, limits, 1, decay_filtering=decay_filtering
        )
    return result, [str(item.message) for item in caught]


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


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_terrys_warehouse_read_before_its_fall_reads_its_ungated_channel(
    decay_filtering: str,
) -> None:
    """The omnidirectional response against its own first 11.8 s.

    The committed response runs 22.7 s: its broadband decay meets a level
    some 44 dB under its maximum about 7 s on, holds it to about 18.5 s,
    and then falls 40 dB under it to its end. The W channel of the B-format
    response of the space is its first 11.8 s, sample for sample, and ends
    before that fall. Read on the last tenth as the background, the
    response read T30 8.06 s to 10.58 s from 250 Hz to 2 kHz and 5.77 s at
    4 kHz, 5 % to 11 % over what the W channel reads, and a 125 Hz T20 of
    100.8 s and a broadband T30 of 30.6 s flagged valid, read on the level
    it holds. Read as the record that ends 16.922 s after its direct sound,
    before the fall, it reads the W channel within 0.3 % from 250 Hz to
    2 kHz and within 1.1 % at 4 kHz (T20 and T30), its EDT within 0.3 % in
    the octaves of 63 Hz and 125 Hz, its Ts within 1 ms and its C80 within
    0.01 dB there, and its broadband T20 within 0.3 %. The 8 kHz octave is
    left out: the octave is gated before 11.8 s, the response's band ends
    at that gate, and the W channel, whose broadband response holds no fall,
    reads it whole, T30 2.434 s where the response reads 2.232 s. The
    125 Hz T20 is no longer read, nor is it in the W channel.

    OpenAIR's table for the space, T30 8.19 s, 10.22 s, 8.09 s and 6.05 s at
    250 Hz, 500 Hz, 2 kHz and 4 kHz and EDT 4.67 s at 63 Hz, is what the
    response read as one decay gives (8.06 s, 10.22 s, 8.07 s, 5.77 s and
    4.61 s): read before its fall the response lies 7.3 %, 5.3 %, 5.1 % and
    15 % under those T30 and 8.9 % under that EDT (4.256 s), out of one just
    noticeable difference of a table its own fall wrote.
    """
    omni, fs = rir_records.read(_OMNI)
    w, w_fs = rir_records.read_local(oracle_data.RIR_OPENAIR, _W)
    assert w_fs == fs
    assert np.array_equal(omni[: w.shape[1]], w[0])
    edited, advisories = _read(omni, fs, OCTAVES, decay_filtering)
    witness, said = _read(w, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(16.922, abs=0.001)
    assert not any(_EDITED in text for text in said)
    tolerance = (0.003, 0.003, 0.003, 0.003, 0.011)
    for name in ("t20", "t30"):
        assert np.all(getattr(edited, f"{name}_valid")[2:7])
        assert np.all(getattr(witness, f"{name}_valid")[2:7])
        np.testing.assert_array_less(
            np.abs(getattr(edited, name)[2:7] / getattr(witness, name)[2:7] - 1.0),
            tolerance,
        )
    assert not bool(edited.t20_valid[1])
    assert not bool(witness.t20_valid[1])
    np.testing.assert_allclose(edited.edt[:2], witness.edt[:2], rtol=0.003)
    np.testing.assert_allclose(edited.ts[:2], witness.ts[:2], atol=0.001)
    np.testing.assert_allclose(edited.c80[:2], witness.c80[:2], atol=0.01)
    broadband, _ = _read(omni, fs, None, decay_filtering)
    ungated, _ = _read(w, fs, None, decay_filtering)
    assert bool(broadband.t20_valid[0])
    assert not bool(broadband.t30_valid[0])
    np.testing.assert_allclose(broadband.t20[0], ungated.t20[0], rtol=0.003)


@pytest.mark.parametrize(
    ("decay_filtering", "t20_500", "t30"),
    [
        ("time_reversed", 1.7452, (2.0734, 1.7929, 1.4320, 0.9364)),
        ("forward", 1.7122, (2.0732, 1.7927, 1.4321, 0.9365)),
    ],
)
def test_a_cave_record_faded_while_it_decays_reads_its_bands_to_the_fade(
    decay_filtering: str, t20_500: float, t30: tuple[float, ...]
) -> None:
    """Creswell Crags from the boathouse, read as the record before its fade.

    The record runs 2.66 s and fades from about 1.73 s; it is read as the
    record that ends 1.417 s after its direct sound, before that fall. Its
    octaves from 1 kHz to 8 kHz are still decaying there, and their T30 grow
    with the length read: the analysis before this reading gives 2.182 s,
    1.827 s, 1.483 s and 0.971 s for the file trimmed at 1.80 s, and 2.072 s,
    1.790 s, 1.432 s and 0.936 s for the file trimmed at 1.50 s, which this
    reading gives within 0.2 %. The analysis that read the record as one
    decay, over the fade, read 2.253 s, 1.860 s, 1.529 s and 1.037 s, 3.2 %,
    1.8 %, 3.1 % and 6.8 % over the reading at 1.80 s, where this one lies
    5.0 %, 1.9 %, 3.4 % and 3.6 % under it; the 500 Hz T20, 1.953 s, reads
    1.745 s (1.712 s forward). Five values that analysis flagged valid are
    not read, as the file trimmed at 1.50 s reads none of them: the EDT of
    the octaves of 63 Hz and 125 Hz (9.77 s and 2.05 s), the 250 Hz T20
    (6.51 s), the 500 Hz T30 (3.09 s, 1.58 times its T20; trimmed at 1.80 s
    the octave is truncated 44.7 dB under its start and reads none either),
    and the 125 Hz C80 time-reversed, 8.77 dB, whose band decays 30 dB
    before the end it is read to.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR, _BOATHOUSE)
    result, advisories = _read(samples, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(1.417, abs=0.001)
    assert not np.any(result.edt_valid[:2])
    assert not bool(result.t20_valid[2])
    assert not bool(result.t30_valid[3])
    assert bool(result.t20_valid[3])
    np.testing.assert_allclose(result.t20[3], t20_500, atol=5e-4)
    assert np.all(result.t30_valid[4:])
    np.testing.assert_allclose(result.t30[4:], t30, atol=5e-4)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_hallway_whose_record_ends_under_its_background(
    decay_filtering: str,
) -> None:
    """The hallway of the MIT IR Survey, read as the record before its fall.

    Read as the record that ends 0.756 s after its direct sound, it reads
    T20 and T30 from 125 Hz to 8 kHz within 0.5 % of the record read whole,
    and the EDT of its 63 Hz octave, 2.35 s on that reading, is not read:
    the octave decays 17 dB (19 dB forward) before the end it is read to.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_MIT, _HALLWAY)
    result, advisories = _read(samples, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(0.756, abs=0.001)
    assert not bool(result.edt_valid[0])
    expected = {
        "time_reversed": (
            (0.5292, 0.7799, 0.7817, 0.6081, 0.5636, 0.4641, 0.4112),
            (0.5350, 0.6870, 0.8569, 0.6543, 0.5971, 0.5322, 0.4573),
        ),
        "forward": (
            (0.5222, 0.7727, 0.7824, 0.6097, 0.5614, 0.4643, 0.4113),
            (0.5315, 0.6840, 0.8575, 0.6561, 0.5959, 0.5324, 0.4573),
        ),
    }[decay_filtering]
    np.testing.assert_allclose(result.t20[1:], expected[0], atol=5e-4)
    np.testing.assert_allclose(result.t30[1:], expected[1], atol=5e-4)


def test_a_live_room_whose_record_ends_under_its_background() -> None:
    """The second position of the Live Room, read as the record before its fall.

    Read as the record that ends 0.555 s after its direct sound, the 63 Hz
    octave reads T30 0.262 s time-reversed, beside the 0.265 s and 0.256 s of
    the octaves of 125 Hz and 250 Hz; read on its last tenth it read
    0.325 s, 23 % over the 125 Hz octave.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, _LIVE_ROOM)
    result, advisories = _read(samples, fs, (63.0, 250.0), "time_reversed")
    assert _edited_at(advisories) == pytest.approx(0.555, abs=0.001)
    assert np.all(result.t30_valid)
    np.testing.assert_allclose(result.t30, (0.2619, 0.2648, 0.2562), atol=5e-4)


_CHURCH = (
    "extracted/st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/"
    "st-margarets-church-national-centre-early-music/b-format/"
    "{}_configuration.wav"
)

#: The one-third octaves of 50 Hz to 800 Hz the analysis read in these
#: records and flagged valid (decay times) or finite (C80) before it read
#: them to the end their fall leaves, each with the value it read then:
#: record, filtering, nominal third, quantity, value.
_THIRDS_NO_LONGER_READ: tuple[tuple[str, str, int, str, float], ...] = (
    ("h055", "time_reversed", 400, "t30", 0.973),
    ("h055", "forward", 400, "t30", 0.971),
    ("S2R3", "time_reversed", 125, "t30", 0.274),
    ("boathouse2", "time_reversed", 63, "edt", 8.846),
    ("boathouse2", "time_reversed", 80, "edt", 10.074),
    ("boathouse2", "time_reversed", 100, "edt", 10.369),
    ("boathouse2", "time_reversed", 160, "edt", 0.788),
    ("boathouse2", "time_reversed", 250, "edt", 0.41),
    ("boathouse2", "time_reversed", 200, "t20", 7.967),
    ("boathouse2", "time_reversed", 250, "t20", 6.297),
    ("boathouse2", "time_reversed", 315, "t20", 5.725),
    ("boathouse2", "time_reversed", 315, "t30", 4.879),
    ("boathouse2", "time_reversed", 400, "t30", 3.911),
    ("boathouse2", "time_reversed", 500, "t30", 2.973),
    ("boathouse2", "time_reversed", 630, "t30", 2.743),
    ("boathouse2", "time_reversed", 800, "t30", 2.668),
    ("boathouse2", "time_reversed", 200, "c80", 13.042),
    ("boathouse2", "forward", 63, "edt", 8.876),
    ("boathouse2", "forward", 80, "edt", 9.902),
    ("boathouse2", "forward", 100, "edt", 10.311),
    ("boathouse2", "forward", 160, "edt", 0.788),
    ("boathouse2", "forward", 250, "edt", 0.41),
    ("boathouse2", "forward", 160, "t20", 6.824),
    ("boathouse2", "forward", 200, "t20", 7.936),
    ("boathouse2", "forward", 250, "t20", 6.36),
    ("boathouse2", "forward", 315, "t20", 5.702),
    ("boathouse2", "forward", 315, "t30", 4.876),
    ("boathouse2", "forward", 400, "t30", 3.873),
    ("boathouse2", "forward", 500, "t30", 2.986),
    ("boathouse2", "forward", 630, "t30", 2.747),
    ("boathouse2", "forward", 800, "t30", 2.674),
    ("boathouse2", "forward", 125, "c80", 11.774),
    ("r11_1st", "time_reversed", 100, "t20", 2.468),
    ("r11_1st", "forward", 100, "t20", 2.485),
    ("r12_1st", "time_reversed", 63, "t30", 2.139),
    ("r12_2nd", "time_reversed", 50, "t30", 52.571),
    ("r12_2nd", "forward", 50, "t30", 51.263),
    ("r14_1st", "time_reversed", 50, "t20", 1.912),
    ("r14_1st", "forward", 50, "t20", 1.972),
    ("r14_1st", "forward", 50, "t30", 47.867),
    ("r15_2nd", "time_reversed", 50, "t20", 16.984),
    ("r15_2nd", "time_reversed", 50, "t30", 36.157),
    ("r15_2nd", "forward", 50, "edt", 1.721),
    ("r15_2nd", "forward", 50, "t20", 18.273),
    ("r15_2nd", "forward", 50, "t30", 37.218),
    ("r16_3rd", "forward", 50, "t30", 79.868),
    ("r17_2nd", "time_reversed", 50, "t20", 2.262),
    ("r17_2nd", "time_reversed", 50, "t30", 11.501),
    ("r17_2nd", "time_reversed", 63, "t30", 29.486),
    ("r17_2nd", "forward", 50, "t20", 2.48),
    ("r17_2nd", "forward", 50, "t30", 12.641),
    ("r17_2nd", "forward", 63, "t30", 29.519),
    ("r18_2nd", "forward", 50, "t30", 13.774),
    ("r19_2nd", "time_reversed", 50, "t30", 31.292),
    ("r19_2nd", "forward", 50, "t30", 30.466),
    ("r19_3rd", "forward", 50, "t30", 40.432),
    ("r1_2nd", "forward", 63, "t20", 1.126),
    ("r20_1st", "time_reversed", 50, "t30", 27.806),
    ("r20_1st", "time_reversed", 63, "t30", 10.59),
    ("r20_1st", "forward", 50, "t30", 27.161),
    ("r20_1st", "forward", 63, "t30", 10.27),
    ("r20_2nd", "forward", 50, "t30", 32.471),
    ("r24_1st", "time_reversed", 50, "t20", 2.338),
    ("r24_1st", "forward", 50, "t20", 2.285),
    ("r25_1st", "time_reversed", 50, "t20", 52.433),
    ("r25_1st", "time_reversed", 63, "t20", 1.586),
    ("r25_1st", "time_reversed", 63, "t30", 40.721),
    ("r25_1st", "forward", 50, "t20", 54.266),
    ("r25_1st", "forward", 63, "t20", 1.691),
    ("r25_1st", "forward", 63, "t30", 39.625),
    ("r25_2nd", "forward", 50, "t30", 45.547),
    ("r2_1st", "time_reversed", 50, "t20", 2.358),
    ("r2_1st", "time_reversed", 50, "t30", 40.684),
    ("r2_1st", "forward", 50, "t20", 2.441),
    ("r2_1st", "forward", 50, "t30", 40.555),
    ("r3_1st", "forward", 50, "t20", 2.264),
    ("r6_2nd", "time_reversed", 50, "t20", 11.828),
    ("r6_2nd", "time_reversed", 50, "t30", 36.805),
    ("r6_2nd", "time_reversed", 63, "t30", 21.822),
    ("r6_2nd", "time_reversed", 80, "t30", 2.12),
    ("r6_2nd", "forward", 50, "t20", 11.687),
    ("r6_2nd", "forward", 50, "t30", 36.725),
    ("r6_2nd", "forward", 63, "t30", 21.09),
    ("r6_2nd", "forward", 80, "t30", 2.047),
    ("r8_2nd", "time_reversed", 63, "t30", 26.601),
    ("r9_2nd", "time_reversed", 63, "t20", 1.897),
    ("r9_2nd", "forward", 63, "t20", 1.942),
    ("terrys", "forward", 80, "t20", 65.069),
)


def _record(name: str) -> tuple[NDArray[np.float64], float]:
    """The samples and the rate of one record of the table above."""
    if name == "terrys":
        return rir_records.read(_OMNI)
    if name == "h055":
        return rir_records.read_local(oracle_data.RIR_MIT, _HALLWAY)
    if name == "boathouse2":
        return rir_records.read_local(oracle_data.RIR_OPENAIR, _BOATHOUSE)
    path = _LIVE_ROOM if name == "S2R3" else _CHURCH.format(name)
    return rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, path)


@functools.cache
def _thirds(
    name: str, decay_filtering: str
) -> tuple[room.RoomAcousticsResult, tuple[str, ...]]:
    """One record in one-third octaves of 50 Hz to 800 Hz, read once."""
    samples, fs = _record(name)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, (50.0, 800.0), 3, decay_filtering=decay_filtering
        )
    return result, tuple(str(item.message) for item in caught)


@pytest.mark.parametrize(
    ("name", "decay_filtering", "third", "quantity", "before"),
    _THIRDS_NO_LONGER_READ,
)
def test_a_third_read_past_the_fall_its_record_ends_with_is_no_longer_read(
    name: str, decay_filtering: str, third: int, quantity: str, before: float
) -> None:
    """The one-third octaves the edited end of 25 records gave a value.

    Read on the last tenth an edit leaves under the background, 88 values of
    the one-third octaves of these records were read and flagged valid; read
    to the end their fall leaves (ISO 3382-1:2009, 4.2.2.3), none is:

    - 29 of Creswell Crags from the boathouse, whose bands are still decaying
      where it is read to end, 1.417 s after its direct sound, and are
      truncated 28 dB to 43 dB under their start, short of the 35 dB, 46 dB
      and 54 dB the library flags EDT, T20 and T30 from (ISO 3382-1:2009,
      5.3.3), or hold no decay to tell from that end: EDT of 0.41 s to
      10.4 s, T20 of 5.7 s to 8.0 s, T30 of 2.67 s to 4.88 s, where the
      octaves of 500 Hz and 1 kHz read T20 of 1.7 s, and two C80;
    - 35 decay times of St. Margaret's Church, 10.3 s to 79.9 s at 50 Hz and
      63 Hz, and a T20 of 65.1 s at 80 Hz of Terry's warehouse, read on the
      level the gates leave in a room that reads 1.6 s to 2.6 s: each third
      is now truncated under the 46 dB or 54 dB its value is flagged from,
      or keeps no decay time 10 dB clear of a sound its record holds after
      its decay has met its background (5.3.3);
    - 23 decay times under 3 s of twelve church records, a hallway of the MIT
      IR Survey and the Live Room of York: in nine of the church records the
      record read before its gates sounds again 1.9 s to 5.9 s after its
      direct sound, and the third keeps no decay time 10 dB clear of it
      (5.3.3); the others are truncated 40 dB to 52 dB down, under the 46 dB
      of a T20 or the 54 dB of a T30, or fail the B·T of ISO 3382-2:2008, 7.3
      (receiver 1 of the second configuration, T20 1.087 s at 63 Hz).

    Those 23 are the values this reading loses. Read whole, the hallway's
    T30 at 400 Hz lay 8 % under the 1.06 s its T20 reads, and the church
    values between 1.59 s and 2.49 s, but for the T20 of 1.126 s of
    receiver 1.
    """
    result, advisories = _thirds(name, decay_filtering)
    assert any(text.startswith(_EDITED) for text in advisories)
    frequencies = np.asarray(result.frequencies)
    index = int(np.argmin(np.abs(np.log(frequencies / third))))
    assert abs(np.log(frequencies[index] / third)) < 0.05
    value = float(np.asarray(getattr(result, quantity))[index])
    if quantity == "c80":
        assert np.isnan(value), value
    else:
        valid = bool(np.asarray(getattr(result, f"{quantity}_valid"))[index])
        assert np.isnan(value) or not valid, (value, before)
