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
import math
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


def test_the_level_of_an_edited_record_holds_no_background() -> None:
    """L_pE of the 100 Hz one-third octave of Terry's Factory Warehouse.

    Integrated whole the band holds 18 s of its background: 35.38 dB. Read
    before the record falls under that background, its mean power is taken
    off up to t1 (ISO 3382-1:2009, 5.3.3) and the band reads 34.62 dB,
    within 0.01 dB of what the same record cut 8 s, 11.8 s or 17 s after its
    first sample reads, where nothing falls.
    """
    omni, fs = rir_records.read(_OMNI)

    def level(record: NDArray[np.float64]) -> float:
        levels = room.sound_pressure_exposure_level(
            record, fs, limits=(90.0, 110.0), fraction=3
        )
        return float(np.asarray(levels)[0])

    with pytest.warns(room.AuditoriumWarning, match="17.572 s after its direct"):
        reading = level(omni)
    assert reading == pytest.approx(34.62, abs=0.005)
    cuts = [level(omni[: round(seconds * fs)]) for seconds in (8.0, 11.8, 17.0)]
    np.testing.assert_allclose(cuts, reading, atol=0.01)


def test_a_band_in_its_background_reads_no_late_level_before_a_fade() -> None:
    """The 63 Hz octave of Creswell Crags from the boathouse.

    The octave holds -63.7 dB before the direct sound and -61.5 dB from
    100 ms after it until the record fades: integrated whole it read L_pE
    35.14 dB and a late level of 34.31 dB, of which the noise alone holds
    34.12 dB. Read before the fade with that noise taken off, it reads
    26.11 dB for the arrival and no late level at all.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR, _BOATHOUSE)
    limits = (63.0, 125.0)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        level = room.sound_pressure_exposure_level(samples[0], fs, limits=limits)
        late = room.late_lateral_sound_level(
            samples[0], samples[0], fs=fs, reference_level=0.0, limits=limits
        )
    said = ["ends under the background its decay met" in str(w.message) for w in caught]
    assert said == [True, True]
    assert float(np.asarray(level)[0]) == pytest.approx(26.11, abs=0.005)
    assert math.isnan(late.levels[0])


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
    99.5 s flagged valid, read on the level it holds (4.1.0 read 101 s, and
    a broadband T30 of 30.6 s, flagged valid). Read as the record that ends 17.572 s after its direct sound,
    where the level it holds falls, it reads the W channel within 0.5 % from
    250 Hz to 2 kHz and within 1.0 % at 4 kHz (T20 within 0.3 %), its EDT
    within 0.5 % in the octaves of 63 Hz and 125 Hz, its Ts within 1 ms and
    its C80 within 0.01 dB there, and its broadband T20 within 0.3 %: the
    noise of each band is read on a later tenth of the same background. The 8 kHz octave is
    left out: the octave is gated before 11.8 s, the response's band ends
    at that gate, and the W channel, whose broadband response holds no fall,
    reads it whole, T30 2.434 s where the response reads 2.231 s. The
    125 Hz T20 is no longer read, nor is it in the W channel.

    OpenAIR's table for the space, T30 8.19 s, 10.22 s, 8.09 s and 6.05 s at
    250 Hz, 500 Hz, 2 kHz and 4 kHz and EDT 4.67 s at 63 Hz, is what the
    response read as one decay gives (8.06 s, 10.22 s, 8.07 s, 5.77 s and
    4.61 s): read before its fall the response lies 7.0 %, 5.3 %, 5.0 % and
    15 % under those T30 and 8.8 % under that EDT (4.258 s), out of one just
    noticeable difference of a table its own fall wrote.
    """
    omni, fs = rir_records.read(_OMNI)
    w, w_fs = rir_records.read_local(oracle_data.RIR_OPENAIR, _W)
    assert w_fs == fs
    assert np.array_equal(omni[: w.shape[1]], w[0])
    edited, advisories = _read(omni, fs, OCTAVES, decay_filtering)
    witness, said = _read(w, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(17.572, abs=0.001)
    assert not any(_EDITED in text for text in said)
    tolerance = (0.005, 0.005, 0.005, 0.005, 0.010)
    for name in ("t20", "t30"):
        assert np.all(getattr(edited, f"{name}_valid")[2:7])
        assert np.all(getattr(witness, f"{name}_valid")[2:7])
        np.testing.assert_array_less(
            np.abs(getattr(edited, name)[2:7] / getattr(witness, name)[2:7] - 1.0),
            tolerance,
        )
    assert not bool(edited.t20_valid[1])
    assert not bool(witness.t20_valid[1])
    np.testing.assert_allclose(edited.edt[:2], witness.edt[:2], rtol=0.005)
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
        ("time_reversed", 1.7507, (2.0908, 1.7994, 1.4400, 0.9660)),
        ("forward", 1.7349, (2.0891, 1.8004, 1.4397, 0.9661)),
    ],
)
def test_a_cave_record_faded_while_it_decays_reads_its_bands_to_the_fade(
    decay_filtering: str, t20_500: float, t30: tuple[float, ...]
) -> None:
    """Creswell Crags from the boathouse, read as the record before its fade.

    The record runs 2.66 s and fades from about 1.73 s; it is read as the
    record that ends 1.457 s after its direct sound, where the level it held
    falls. Its octaves from 1 kHz to 8 kHz are still decaying there, and
    their T30 grow with the length read: the file trimmed there reads
    2.089 s, 1.798 s, 1.439 s and 0.944 s on the analysis before this
    reading, the first three of which this reading gives within 0.1 %, and
    the file trimmed at 1.80 s reads 2.182 s, 1.827 s, 1.483 s and 0.971 s.
    The 8 kHz octave decays in two slopes, and where its line is drawn again
    through the slower one (ISO 3382-1:2009, 5.3.3) it reads 0.966 s. The analysis that
    read the record as one decay, over the fade, read 2.253 s, 1.860 s,
    1.529 s and 1.037 s, 3.2 %, 1.8 %, 3.1 % and 6.8 % over the reading at
    1.80 s, where this one lies 4.2 %, 1.5 %, 2.9 % and 0.5 % under it; the
    500 Hz T20, 1.953 s, reads 1.751 s (1.735 s forward). Five values that
    analysis flagged valid are not read, as the file trimmed where this
    reading ends reads none of them: the EDT of the octaves of 63 Hz and
    125 Hz (9.77 s and 2.05 s), the 250 Hz T20 (6.51 s), the 500 Hz T30
    (3.09 s, 1.58 times its T20; trimmed at 1.80 s the octave is truncated
    44.7 dB under its start and reads none time-reversed), and the 125 Hz C80
    time-reversed, 8.77 dB, whose band decays 30 dB before the end it is
    read to. Its C80 forward, and C50, D50 and Ts in both filterings, move
    and are held with the values that move (:data:`_MOVED`).
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR, _BOATHOUSE)
    result, advisories = _read(samples, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(1.457, abs=0.001)
    assert not np.any(result.edt_valid[:2])
    if decay_filtering == "time_reversed":
        assert np.isnan(result.c80[1])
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

    Read as the record that ends 0.766 s after its direct sound, it reads
    T20 and T30 from 125 Hz to 8 kHz within 0.5 % of the record read whole,
    and the EDT of its 63 Hz octave, 2.35 s on that reading, is not read:
    the octave decays 14 dB before the end it is read to.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_MIT, _HALLWAY)
    result, advisories = _read(samples, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(0.766, abs=0.001)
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

    Read as the record that ends 0.575 s after its direct sound, the 63 Hz
    octave reads T30 0.267 s time-reversed, beside the 0.266 s and 0.256 s of
    the octaves of 125 Hz and 250 Hz; read on its last tenth it read
    0.325 s, 22 % over the 125 Hz octave. The 63 Hz octave is not flagged
    valid: its product of bandwidth and decay time is 12, for which the flag
    asks 54.2 dB of decay range (ISO 3382-1:2009, 5.3.2, and what noise does to
    a band that narrow), and it holds 53.2 dB. Its T20, 0.087 s, says the
    decay is no straight line.
    """
    samples, fs = rir_records.read_local(oracle_data.RIR_OPENAIR_LOCAL, _LIVE_ROOM)
    result, advisories = _read(samples, fs, (63.0, 250.0), "time_reversed")
    assert _edited_at(advisories) == pytest.approx(0.575, abs=0.001)
    assert result.t30_valid.tolist() == [False, True, True]
    np.testing.assert_allclose(result.t30, (0.2667, 0.2662, 0.2563), atol=5e-4)
    assert result.decay_range is not None
    np.testing.assert_allclose(result.decay_range[0], 53.2, atol=0.1)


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
    ("h055", "forward", 400, "t30", 0.971),
    ("h055", "time_reversed", 63, "edt", 3.249),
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
    ("r1_2nd", "forward", 63, "t20", 1.126),
    ("r2_1st", "time_reversed", 50, "t20", 2.358),
    ("r2_1st", "time_reversed", 50, "t30", 40.684),
    ("r2_1st", "forward", 50, "t20", 2.441),
    ("r2_1st", "forward", 50, "t30", 40.555),
    ("r3_1st", "time_reversed", 50, "t20", 2.113),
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
    ("r11_1st", "time_reversed", 100, "t20", 2.468),
    ("r11_1st", "forward", 100, "t20", 2.485),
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
    ("r15_3rd", "forward", 63, "t30", 35.953),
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


def test_a_third_read_before_the_fall_with_the_range_a_t30_asks_is_valid() -> None:
    """A T30 the reading before the fall keeps, and flags valid.

    The 50 Hz third of St. Margaret's Church, receiver 17 of the third
    configuration, time-reversed, read 18.97 s on the level its gates leave;
    read before them, 1.926 s beside a T20 of 1.840 s. Its decay starts
    52.3 dB over the noise, more than the 51.5 dB the flag asks of its band
    (ISO 3382-1:2009, 5.3.2, asks for 45 dB); the peak of the band, 53.9 dB
    over it, fell short of 54 dB.
    """
    result, _ = _thirds("r17_3rd", "time_reversed")
    frequencies = np.asarray(result.frequencies)
    index = int(np.argmin(np.abs(np.log(frequencies / 50.0))))
    assert bool(result.t30_valid[index])
    assert result.t30[index] == pytest.approx(1.926, abs=1e-3)
    assert result.decay_range is not None
    assert result.decay_range[index] == pytest.approx(52.3, abs=0.1)


@pytest.mark.parametrize(
    ("name", "decay_filtering", "third", "quantity", "before"),
    _THIRDS_NO_LONGER_READ,
)
def test_a_third_read_past_the_fall_its_record_ends_with_is_no_longer_read(
    name: str, decay_filtering: str, third: int, quantity: str, before: float
) -> None:
    """The one-third octaves the edited end of 25 records gave a value.

    Read on the last tenth an edit leaves under the background, 87 values of
    the one-third octaves of these records were read and flagged valid; read
    to the end their fall leaves (ISO 3382-1:2009, 4.2.2.3), none is:

    - 28 of Creswell Crags from the boathouse, whose bands are still decaying
      where it is read to end, 1.457 s after its direct sound, and are
      truncated under the 35 dB and 45 dB the library flags EDT, T20 and T30
      from (ISO 3382-1:2009, 5.3.2), and more in a narrow band, or hold no
      decay to tell from that end: EDT of 0.41 s to 10.4 s, T20 of 5.7 s to 8.0 s, T30 of
      2.67 s to 4.88 s, where the octaves of 500 Hz and 1 kHz read T20 of
      1.7 s, and the C80 of its 200 Hz third time-reversed;
    - 36 decay times of St. Margaret's Church, 10.3 s to 79.9 s at 50 Hz and
      63 Hz, read on the level the gates leave in a room that reads 1.6 s to
      2.6 s: each third is now truncated under the level its value is flagged
      from, or keeps no decay time 10 dB clear of a sound its
      record holds after its decay has met its background (5.3.3);
    - 22 decay times under 3 s of eleven church records, a hallway of the
      MIT IR Survey and the Live Room of York: each third keeps no decay time
      10 dB clear of a later sound its record read before its gates holds
      (5.3.3), is truncated under the level its T20 or T30 is flagged from,
      or fails the B·T of ISO 3382-2:2008, 7.3 (receiver 1 of the second
      configuration, T20 1.086 s at 63 Hz);
    - the EDT of the 63 Hz third of that hallway time-reversed, 3.25 s beside
      the 0.51 s of its 125 Hz octave: the third meets no noise, and its curve
      is read to the end the record is read to, 19 dB down, where the file
      trimmed there reads no EDT either.

    The last 23 are the values this reading loses. The hallway's T30 at
    400 Hz still reads 0.969 s; read whole it lay 8 % under the 1.06 s its T20
    reads, and all the part before the fall shows is that its decay starts at
    least 44.1 dB over the background, of the 45.5 dB asked. The church values
    lay between 1.59 s and 2.49 s, but for the T20 of 1.126 s of receiver 1.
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


#: The band sets each record is read in for :data:`_MOVED`: the octaves of
#: 63 Hz to 8 kHz and the one-third octaves of 50 Hz to 10 kHz.
_BAND_SETS = {"octave": ((63.0, 8000.0), 1), "third": ((50.0, 10000.0), 3)}

#: The values of these records that move by more than one just noticeable
#: difference of ISO 3382-1:2009, Table A.1 (5 % for EDT, 1 dB for C50 and
#: C80, 0.05 for D50, 10 ms for Ts) once each record is read to where the
#: level it held falls, read before and after: record, band set, filtering,
#: nominal band, quantity, the value read on the last tenth, the value read
#: now.
_MOVED: tuple[tuple[str, str, str, int, str, float, float], ...] = (
    ("h055", "third", "forward", 63, "ts", 0.1217, 0.0939),
    ("terrys", "octave", "time_reversed", 63, "edt", 4.611, 4.258),
    ("terrys", "octave", "time_reversed", 63, "ts", 0.4747, 0.2782),
    ("terrys", "octave", "time_reversed", 125, "edt", 3.313, 3.108),
    ("terrys", "octave", "time_reversed", 125, "ts", 0.4407, 0.2645),
    ("terrys", "octave", "forward", 63, "edt", 4.611, 4.252),
    ("terrys", "octave", "forward", 63, "ts", 0.4747, 0.2779),
    ("terrys", "octave", "forward", 125, "edt", 3.313, 3.109),
    ("terrys", "octave", "forward", 125, "ts", 0.4407, 0.2647),
    ("terrys", "third", "time_reversed", 50, "ts", 0.5497, 0.1989),
    ("terrys", "third", "time_reversed", 63, "edt", 3.48, 3.258),
    ("terrys", "third", "time_reversed", 63, "ts", 0.4371, 0.3403),
    ("terrys", "third", "time_reversed", 80, "ts", 0.3908, 0.3055),
    ("terrys", "third", "time_reversed", 100, "ts", 1.8173, 0.321),
    ("terrys", "third", "forward", 50, "ts", 0.5497, 0.1976),
    ("terrys", "third", "forward", 63, "edt", 3.48, 3.274),
    ("terrys", "third", "forward", 63, "ts", 0.4371, 0.3423),
    ("terrys", "third", "forward", 80, "ts", 0.3908, 0.306),
    ("terrys", "third", "forward", 100, "ts", 1.8173, 0.32),
    ("boathouse2", "octave", "time_reversed", 63, "ts", 0.6818, 0.5948),
    ("boathouse2", "octave", "time_reversed", 125, "c50", 8.14, 19.01),
    ("boathouse2", "octave", "time_reversed", 125, "d50", 0.867, 0.988),
    ("boathouse2", "octave", "time_reversed", 125, "ts", 0.1121, 0.0192),
    ("boathouse2", "octave", "time_reversed", 250, "c50", 9.17, 10.26),
    ("boathouse2", "octave", "time_reversed", 250, "c80", 11.45, 13.39),
    ("boathouse2", "octave", "time_reversed", 250, "ts", 0.0488, 0.0292),
    ("boathouse2", "octave", "forward", 63, "ts", 0.6818, 0.5948),
    ("boathouse2", "octave", "forward", 125, "c50", 8.14, 17.48),
    ("boathouse2", "octave", "forward", 125, "c80", 8.77, 24.72),
    ("boathouse2", "octave", "forward", 125, "d50", 0.867, 0.982),
    ("boathouse2", "octave", "forward", 125, "ts", 0.1121, 0.0193),
    ("boathouse2", "octave", "forward", 250, "c50", 9.17, 10.26),
    ("boathouse2", "octave", "forward", 250, "c80", 11.45, 13.39),
    ("boathouse2", "octave", "forward", 250, "ts", 0.0488, 0.0292),
    ("boathouse2", "third", "time_reversed", 50, "ts", 0.7616, 0.6651),
    ("boathouse2", "third", "time_reversed", 63, "ts", 0.546, 0.4824),
    ("boathouse2", "third", "time_reversed", 80, "ts", 0.5188, 0.4422),
    ("boathouse2", "third", "time_reversed", 100, "ts", 0.1947, 0.1723),
    ("boathouse2", "third", "time_reversed", 125, "c50", 11.23, 20.72),
    ("boathouse2", "third", "time_reversed", 125, "c80", 11.77, 39.29),
    ("boathouse2", "third", "time_reversed", 125, "d50", 0.93, 0.992),
    ("boathouse2", "third", "time_reversed", 125, "ts", 0.0732, 0.0184),
    ("boathouse2", "third", "time_reversed", 160, "c50", 7.72, 13.76),
    ("boathouse2", "third", "time_reversed", 160, "c80", 8.52, 16.13),
    ("boathouse2", "third", "time_reversed", 160, "d50", 0.855, 0.96),
    ("boathouse2", "third", "time_reversed", 160, "ts", 0.1079, 0.0232),
    ("boathouse2", "third", "time_reversed", 200, "c50", 12.21, 19.98),
    ("boathouse2", "third", "time_reversed", 200, "ts", 0.0542, 0.02),
    ("boathouse2", "third", "time_reversed", 250, "c50", 6.48, 7.74),
    ("boathouse2", "third", "time_reversed", 250, "c80", 10.62, 14.11),
    ("boathouse2", "third", "time_reversed", 250, "ts", 0.0598, 0.0282),
    ("boathouse2", "third", "time_reversed", 315, "edt", 0.299, 0.328),
    ("boathouse2", "third", "time_reversed", 315, "ts", 0.0427, 0.032),
    ("boathouse2", "third", "forward", 50, "ts", 0.7613, 0.6651),
    ("boathouse2", "third", "forward", 63, "ts", 0.5485, 0.4824),
    ("boathouse2", "third", "forward", 80, "ts", 0.5051, 0.4422),
    ("boathouse2", "third", "forward", 100, "ts", 0.1919, 0.1723),
    ("boathouse2", "third", "forward", 125, "c50", 11.23, 19.41),
    ("boathouse2", "third", "forward", 125, "c80", 11.77, 24.71),
    ("boathouse2", "third", "forward", 125, "d50", 0.93, 0.989),
    ("boathouse2", "third", "forward", 125, "ts", 0.0732, 0.0187),
    ("boathouse2", "third", "forward", 160, "c50", 7.72, 14.12),
    ("boathouse2", "third", "forward", 160, "c80", 8.52, 16.67),
    ("boathouse2", "third", "forward", 160, "d50", 0.855, 0.963),
    ("boathouse2", "third", "forward", 160, "ts", 0.1079, 0.0232),
    ("boathouse2", "third", "forward", 200, "c50", 12.21, 19.32),
    ("boathouse2", "third", "forward", 200, "c80", 13.04, 29.31),
    ("boathouse2", "third", "forward", 200, "ts", 0.0542, 0.0202),
    ("boathouse2", "third", "forward", 250, "c50", 6.48, 7.74),
    ("boathouse2", "third", "forward", 250, "c80", 10.62, 14.1),
    ("boathouse2", "third", "forward", 250, "ts", 0.0598, 0.0283),
    ("boathouse2", "third", "forward", 315, "edt", 0.299, 0.327),
    ("boathouse2", "third", "forward", 315, "ts", 0.0427, 0.031),
    ("r1_1st", "third", "time_reversed", 50, "ts", 0.1917, 0.1766),
    ("r1_1st", "third", "forward", 50, "ts", 0.1917, 0.1767),
    ("r1_2nd", "third", "time_reversed", 50, "ts", 0.1902, 0.174),
    ("r1_2nd", "third", "forward", 50, "ts", 0.1902, 0.174),
    ("r2_3rd", "third", "time_reversed", 50, "ts", 0.2098, 0.1992),
    ("r2_3rd", "third", "forward", 50, "ts", 0.2098, 0.1992),
    ("r3_1st", "third", "time_reversed", 50, "ts", 0.2006, 0.1793),
    ("r3_1st", "third", "forward", 50, "ts", 0.2006, 0.1794),
    ("r3_3rd", "third", "time_reversed", 50, "ts", 0.1877, 0.1762),
    ("r3_3rd", "third", "forward", 50, "ts", 0.1877, 0.1764),
    ("r4_2nd", "third", "time_reversed", 50, "ts", 0.1911, 0.1696),
    ("r4_2nd", "third", "time_reversed", 63, "edt", 2.083, 1.921),
    ("r4_2nd", "third", "forward", 50, "ts", 0.1911, 0.1696),
    ("r4_2nd", "third", "forward", 63, "edt", 2.083, 1.921),
    ("r5_1st", "third", "time_reversed", 50, "ts", 0.1692, 0.1533),
    ("r5_1st", "third", "forward", 50, "ts", 0.1692, 0.1533),
    ("r5_2nd", "octave", "time_reversed", 63, "ts", 0.1172, 0.1035),
    ("r5_2nd", "octave", "forward", 63, "ts", 0.1172, 0.1035),
    ("r5_2nd", "third", "time_reversed", 50, "ts", 0.2595, 0.1485),
    ("r5_2nd", "third", "forward", 50, "ts", 0.2595, 0.1483),
    ("r6_1st", "third", "time_reversed", 50, "ts", 0.2113, 0.1789),
    ("r6_1st", "third", "forward", 50, "ts", 0.2113, 0.1789),
    ("r7_1st", "third", "time_reversed", 50, "ts", 0.221, 0.2041),
    ("r7_1st", "third", "forward", 50, "ts", 0.221, 0.2043),
    ("r7_2nd", "third", "time_reversed", 50, "ts", 0.2099, 0.1931),
    ("r7_2nd", "third", "forward", 50, "ts", 0.2099, 0.1931),
    ("r9_1st", "third", "time_reversed", 50, "ts", 0.2232, 0.1864),
    ("r9_1st", "third", "time_reversed", 63, "ts", 0.2102, 0.1924),
    ("r9_1st", "third", "forward", 50, "ts", 0.2232, 0.1863),
    ("r9_1st", "third", "forward", 63, "ts", 0.2102, 0.1924),
    ("r9_3rd", "third", "time_reversed", 50, "ts", 0.2139, 0.1829),
    ("r9_3rd", "third", "forward", 50, "ts", 0.2139, 0.1829),
    ("r10_1st", "third", "time_reversed", 50, "ts", 0.1108, 0.0782),
    ("r10_1st", "third", "forward", 50, "ts", 0.1108, 0.0782),
    ("r11_1st", "third", "time_reversed", 100, "ts", 0.1322, 0.1189),
    ("r11_1st", "third", "forward", 100, "ts", 0.1322, 0.1189),
    ("r11_3rd", "third", "time_reversed", 63, "ts", 0.1582, 0.1412),
    ("r11_3rd", "third", "forward", 63, "ts", 0.1582, 0.1411),
    ("r13_2nd", "third", "time_reversed", 50, "ts", 0.0933, 0.0818),
    ("r13_2nd", "third", "forward", 50, "ts", 0.0933, 0.0817),
    ("r13_3rd", "third", "time_reversed", 50, "ts", 0.0915, 0.0815),
    ("r13_3rd", "third", "forward", 50, "ts", 0.0915, 0.0814),
    ("r14_1st", "third", "time_reversed", 50, "ts", 0.1565, 0.1446),
    ("r14_1st", "third", "forward", 50, "ts", 0.1565, 0.1445),
    ("r15_2nd", "third", "time_reversed", 63, "ts", 0.1692, 0.1476),
    ("r15_2nd", "third", "forward", 50, "ts", 0.1198, 0.0987),
    ("r15_2nd", "third", "forward", 63, "ts", 0.1692, 0.1476),
    ("r15_3rd", "third", "forward", 50, "ts", 0.0988, 0.0887),
    ("r16_2nd", "third", "time_reversed", 50, "ts", 0.1823, 0.167),
    ("r16_2nd", "third", "forward", 50, "ts", 0.1823, 0.167),
    ("r19_1st", "third", "time_reversed", 50, "ts", 0.2119, 0.1773),
    ("r19_1st", "third", "time_reversed", 63, "ts", 0.1456, 0.1327),
    ("r19_1st", "third", "forward", 50, "ts", 0.2119, 0.1774),
    ("r19_1st", "third", "forward", 63, "ts", 0.1456, 0.1328),
    ("r19_2nd", "third", "time_reversed", 63, "ts", 0.1488, 0.1357),
    ("r19_2nd", "third", "forward", 63, "ts", 0.1488, 0.1357),
    ("r23_1st", "third", "time_reversed", 50, "edt", 2.488, 2.226),
    ("r23_1st", "third", "forward", 50, "edt", 2.488, 2.225),
    ("r24_1st", "third", "time_reversed", 50, "ts", 0.1459, 0.132),
    ("r24_1st", "third", "time_reversed", 63, "ts", 0.1421, 0.1213),
    ("r24_1st", "third", "forward", 50, "ts", 0.1467, 0.132),
    ("r24_1st", "third", "forward", 63, "ts", 0.1391, 0.1214),
    ("r24_3rd", "third", "time_reversed", 50, "ts", 0.1369, 0.1246),
    ("r24_3rd", "third", "forward", 50, "ts", 0.1369, 0.1246),
    ("r25_1st", "third", "time_reversed", 50, "ts", 0.1822, 0.1444),
    ("r25_1st", "third", "forward", 50, "ts", 0.1822, 0.1445),
    ("r26_1st", "third", "time_reversed", 50, "ts", 0.1178, 0.0849),
    ("r26_1st", "third", "forward", 50, "ts", 0.1178, 0.0848),
)

#: Each quantity's tolerance on the value read now: half its last digit and
#: the spread of the libraries this suite runs on.
_MOVED_TOLERANCE = {"edt": 2e-3, "c50": 0.01, "c80": 0.01, "d50": 1e-3, "ts": 2e-4}


@functools.cache
def _band_set(
    name: str, band_set: str, decay_filtering: str
) -> room.RoomAcousticsResult:
    """One record in one band set of :data:`_BAND_SETS`, read once."""
    samples, fs = _record(name)
    channel: NDArray[np.float64] = samples if samples.ndim == 1 else samples[0]
    limits, fraction = _BAND_SETS[band_set]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            channel, fs, limits, fraction, decay_filtering=decay_filtering
        )
    assert sum(str(item.message).startswith(_EDITED) for item in caught) == 1
    return result


#: The EDT of :data:`_MOVED` whose decay curve starts less over the noise than
#: the 35 dB of ISO 3382-1:2009, 5.3.2, or than the 38.7 dB a one-third octave
#: of 73 Hz and an EDT of 0.33 s is asked for: read, and not valid.
_EDT_SHORT_OF_RANGE = {
    ("terrys", "octave", 63),
    ("terrys", "octave", 125),
    ("boathouse2", "third", 315),
}


@pytest.mark.parametrize(
    ("name", "band_set", "decay_filtering", "band", "quantity", "before", "now"),
    _MOVED,
)
def test_a_value_the_edited_end_moved_reads_what_the_record_before_it_holds(
    name: str,
    band_set: str,
    decay_filtering: str,
    band: int,
    quantity: str,
    before: float,
    now: float,
) -> None:
    """The 141 values of 32 records that move by more than one JND.

    - 64 Ts of St. Margaret's Church, in the one-third octaves of 50 Hz to
      100 Hz and the 63 Hz octave, 0.092 s to 0.260 s read with the level
      its gates leave as part of the decay, 0.078 s to 0.204 s now, and four
      EDT of 2.08 s and 2.49 s at 50 Hz and 63 Hz, 8 % and 11 % shorter;
    - 18 values of Terry's warehouse: its EDT of 4.61 s and 3.31 s in the
      octaves of 63 Hz and 125 Hz, 4.26 s and 3.11 s now, not valid, since
      their early curves start 32.6 dB to 34.5 dB over the noise and ISO
      3382-1:2009, 5.3.2 asks 35 dB, and of 3.48 s in
      the 63 Hz third, 3.26 s and 3.27 s now, and its Ts, which
      read 0.39 s to 1.82 s from 50 Hz to 125 Hz with the 11 s its record
      holds its background for, 0.20 s to 0.34 s now;
    - 54 of Creswell Crags from the boathouse, from 50 Hz to 315 Hz, whose
      bands hold a background 30 dB under their peak from 0.25 s on: with
      that background, and not the faded end, taken off the late energy,
      C80 at 125 Hz reads 24.7 dB forward where it read 8.8 dB, as the file
      trimmed where the record is read to end reads it, and Ts falls from
      0.112 s to 0.019 s. Nine of them are the Ts of the octave of 63 Hz and
      the thirds of 50 Hz to 100 Hz, which meet no noise and end where the
      record is read to: the octave reads 0.595 s where it read 0.682 s over
      the fade, and the trimmed file reads 0.594 s;
    - the Ts of the 63 Hz one-third octave of the hallway of the MIT IR
      Survey, forward: 0.122 s, 0.094 s now, 0.098 s in the file trimmed
      there. Its 63 Hz octave moves back
      (:func:`test_a_hallway_octave_that_decays_little_reads_no_tail`).
    """
    result = _band_set(name, band_set, decay_filtering)
    frequencies = np.asarray(result.frequencies)
    index = int(np.argmin(np.abs(np.log(frequencies / band))))
    assert abs(np.log(frequencies[index] / band)) < 0.05
    value = float(np.asarray(getattr(result, quantity))[index])
    if quantity == "edt":
        valid = bool(np.asarray(result.edt_valid)[index])
        assert valid is ((name, band_set, band) not in _EDT_SHORT_OF_RANGE)
        assert abs(value - before) > 0.05 * before
    else:
        jnd = {"c50": 1.0, "c80": 1.0, "d50": 0.05, "ts": 0.010}[quantity]
        assert abs(value - before) > jnd
    assert value == pytest.approx(now, abs=_MOVED_TOLERANCE[quantity])


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_hallway_octave_that_decays_little_reads_no_tail(
    decay_filtering: str,
) -> None:
    """The 63 Hz octave of the hallway reads Ts from its samples, as trimmed.

    Read to the end its fall leaves, 0.766 s after its direct sound, the
    octave's early curve is truncated less than 15 dB under its energy, so
    its Ts is read from its samples with no tail added: 0.123 s in both
    filterings, as the file trimmed there reads it (0.123 s). With the tail
    it read 0.164 s and 0.156 s, and 0.159 s and 0.156 s trimmed; on the
    last tenth, before the record was read to that end, it read 0.129 s and
    0.130 s. Its line has not met the noise there, and the advisory gives both
    of the readings it is not given.
    """
    samples, fs = _record("h055")
    result, advisories = _read(samples, fs, OCTAVES, decay_filtering)
    assert _edited_at(advisories) == pytest.approx(0.766, abs=0.001)
    (text,) = (item for item in advisories if "no tail is added" in item)
    assert text.startswith(
        "The 63 Hz band decays 14 dB before the point the record is read to, where its "
        "decay line has not yet met the noise"
    )
    longer, shorter = (40, 10) if decay_filtering == "time_reversed" else (33, 9)
    assert f"C80 would read 0.4 dB lower and Ts {longer} ms higher." in text
    assert f"C80 would read 0.3 dB higher and Ts {shorter} ms lower." in text
    assert result.ts[0] == pytest.approx(0.1234, abs=2e-4)
