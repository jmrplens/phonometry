#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The hazards of the measured records, pinned so none goes unseen.

A real record carries what no synthetic one does: an integer format with
samples at full scale, a maximum long after the onset, a constant offset, a
tail that never reaches the noise. The committed files of ``tests/data/rir``
are pinned here by format, length and full-scale samples, and by the hazard
each was kept for, as :func:`rir_records.hazards` measures it, so that a
regenerated extract that lost one fails here first.


The MIT IR Survey (J. Traer and J. H. McDermott, PNAS 2016) states no
licence, so none of its audio is committed (``tests/data/rir/mit-ir-survey``
says where to get it). Six of its 271 responses carry the hazards of the
survey: the largest constant offsets (20.6 standard deviations of the tail
in ``h057``), the latest maximum, a level that holds before its maximum, the
shortest record; a seventh, a classroom, sounds again after its low bands
meet their background, and three more rooms after their decay has met
theirs (``test_rir_decay_to_t1.py``). What is committed is our own measurement of them,
``tests/data/rir/derived/mit_hazards.json`` (:func:`rir_records.hazards`),
and CI builds from it a seeded surrogate of ``h057``: a decay of the record's
length that reaches the record's tail level at its end, its maximum where the
record has it, and the record's offset added. The library must read the same
reverberation time with the offset as without it, and any other value the
offset moves by a just-noticeable difference must come with an advisory.

With the full set in ``tests/data-local/mit-ir-survey/``, a further test
checks that the committed measurements still come out of the audio; without
it, that test skips and says where to get it.
"""

from __future__ import annotations

import json
import math
import struct
import warnings
from typing import TYPE_CHECKING

import numpy as np
import oracle_data
import pytest
import rir_records

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

HAZARDS: dict[str, dict[str, float]] = json.loads(
    (rir_records.DERIVED / "mit_hazards.json").read_text(encoding="utf-8")
)
OFFSET_RECORD = "h057_Outside_SuburbanDriveway_3txts.wav"

#: The advisory a response gives when its start cannot be found.
ONSET_ADVISORY = (
    "RoomAcousticsWarning: The start of the direct sound could not be told "
    "from the background"
)

#: The broadband quantities compared, with their just-noticeable difference:
#: ISO 3382-1:2009 Table A.1, ISO 3382-2:2008 4.3.4 for T20 and T30, C50
#: borrowing that of C80.
QUANTITIES = ("edt", "t20", "t30", "c80", "c50", "d50", "ts")


def _surrogate(
    seed: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64], float, float]:
    """The clean surrogate of :data:`OFFSET_RECORD`, the same offset, ``fs``, T."""
    record = HAZARDS[OFFSET_RECORD]
    rng = np.random.default_rng(seed)
    fs, frames = record["fs"], int(record["frames"])
    t = np.arange(frames) / fs
    onset = record["onset_s"]
    # The decay that reaches the record's tail level at the record's end.
    reverberation = 60.0 * (t[-1] - onset) / -record["tail_level_db"]
    envelope = np.exp(
        -3.0 * math.log(10.0) * np.maximum(t - onset, 0.0) / reverberation
    )
    decay = rng.standard_normal(frames) * envelope * (t >= onset)
    peak = round((onset + record["peak_after_onset_s"]) * fs)
    decay[peak] = 10.0 * np.abs(decay).max()
    floor = math.sqrt(decay[peak] ** 2 * 10.0 ** (record["tail_level_db"] / 10.0))
    noise = rng.standard_normal(frames) * floor
    clean = decay + noise
    return clean, clean + record["tail_mean_sigma"] * noise.std(), fs, reverberation


def _broadband(
    ir: NDArray[np.float64], fs: float
) -> tuple[dict[str, float], list[str]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(ir, fs, limits=None)
    values = {name: float(np.asarray(getattr(result, name))[0]) for name in QUANTITIES}
    return values, sorted({rir_records.warning_key(item.message) for item in caught})


def test_the_derived_file_holds_the_pinned_records() -> None:
    """Fifteen records, the offset one among them at 20.6 standard deviations."""
    assert len(HAZARDS) == 15
    assert HAZARDS[OFFSET_RECORD]["tail_mean_sigma"] == pytest.approx(20.6, abs=0.05)
    pinned = {path.split("/")[-1] for path in oracle_data.RIR_MIT.markers}
    assert set(HAZARDS) == pinned


@pytest.mark.parametrize("seed", range(8))
def test_a_constant_offset_leaves_the_reverberation_time(seed: int) -> None:
    """T20 and T30 within 1 % of themselves and one JND of the decay built."""
    clean, offset, fs, reverberation = _surrogate(seed)
    without, _ = _broadband(clean, fs)
    with_offset, _ = _broadband(offset, fs)
    for name in ("t20", "t30"):
        assert with_offset[name] == pytest.approx(without[name], rel=0.01)
        assert with_offset[name] == pytest.approx(reverberation, rel=0.05)


@pytest.mark.parametrize("seed", range(8))
def test_what_the_offset_moves_comes_with_an_advisory(seed: int) -> None:
    """Every value the offset moves by a JND or more, with the onset advisory."""
    clean, offset, fs, _ = _surrogate(seed)
    without, _ = _broadband(clean, fs)
    with_offset, advisories = _broadband(offset, fs)
    moved = [
        name
        for name in QUANTITIES
        if abs(rir_records.jnds(name, with_offset[name], without[name])) > 1.0
    ]
    if moved:
        assert ONSET_ADVISORY in advisories, moved


@pytest.mark.parametrize("name", sorted(HAZARDS))
def test_the_hazards_come_out_of_the_audio(name: str) -> None:
    """Each committed measurement recomputed from the full set, if at hand."""
    path = next(path for path in oracle_data.RIR_MIT.markers if path.endswith(name))
    ir, fs = rir_records.read_local(oracle_data.RIR_MIT, path)
    assert rir_records.hazards(ir if ir.ndim == 1 else ir[0], fs) == HAZARDS[name]


#: Every committed WAV: format tag (1 integer PCM, 3 float), channels, sample
#: rate, bits, frames, and the samples at digital full scale (single samples:
#: a record of an integer format peaks there once, which is no clipping).
FORMATS: dict[str, tuple[int, int, int, int, int, int]] = {
    "ace/Single_403a_1_RIR.wav": (1, 1, 48000, 16, 49871, 1),
    "ace/Single_403a_2_RIR.wav": (1, 1, 48000, 16, 52000, 0),
    "ace/Single_502_1_RIR.wav": (1, 1, 48000, 16, 150000, 0),
    "ace/Single_502_2_RIR.wav": (1, 1, 48000, 16, 25000, 0),
    "ace/Single_503_1_RIR.wav": (1, 1, 48000, 16, 30000, 0),
    "ace/Single_503_2_RIR.wav": (1, 1, 48000, 16, 29651, 0),
    "ace/Single_508_1_RIR.wav": (1, 1, 48000, 16, 29889, 0),
    "ace/Single_508_2_RIR.wav": (1, 1, 48000, 16, 32439, 1),
    "ace/Single_611_1_RIR.wav": (1, 1, 48000, 16, 27751, 0),
    "ace/Single_611_2_RIR.wav": (1, 1, 48000, 16, 27000, 0),
    "ace/Single_803_1_RIR.wav": (1, 1, 48000, 16, 26881, 0),
    "ace/Single_803_2_RIR.wav": (1, 1, 48000, 16, 25718, 0),
    "ace/Single_EE_lobby_1_RIR.wav": (1, 1, 48000, 16, 239861, 0),
    "ace/Single_EE_lobby_2_RIR.wav": (1, 1, 48000, 16, 239666, 1),
    "air/air_stairway_1_1_1_90_logsweep.wav": (1, 1, 48000, 24, 96000, 0),
    "air/air_stairway_1_1_1_90_mls.wav": (1, 1, 48000, 24, 65535, 0),
    "bras/CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav": (
        3,
        1,
        44100,
        32,
        198450,
        0,
    ),
    "bras/CR1_RIR_DoorAngle3_LS1_MP4_Genelec8020c_LSorientation-02.wav": (
        3,
        1,
        44100,
        32,
        198450,
        0,
    ),
    "bras/CR2_RIR_LS1_MP1_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS1_MP2_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS1_MP3_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS1_MP4_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS1_MP5_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS2_MP1_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS2_MP2_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS2_MP3_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS2_MP4_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR2_RIR_LS2_MP5_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS1_MP1_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS1_MP2_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS1_MP3_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS1_MP4_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS1_MP5_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS2_MP1_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS2_MP2_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS2_MP3_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS2_MP4_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "bras/CR4_RIR_LS2_MP5_Dodecahedron.wav": (3, 1, 44100, 32, 154350, 0),
    "churchir/SL_MC_OMNI_1.wav": (1, 1, 48000, 16, 336000, 0),
    "detmold/KH_C1S1R1_RevC1.wav": (3, 6, 48000, 32, 262144, 0),
    "detmold/S2R10_dummyhead.wav": (3, 2, 48000, 32, 72000, 0),
    "detmold/S2R10_fig8.wav": (3, 1, 48000, 32, 72000, 0),
    "detmold/S2R10_omni.wav": (3, 1, 48000, 32, 72000, 0),
    "openair/creswell-crags/6_r_pinholemouth_s_pinholepath.wav": (
        1,
        4,
        96000,
        16,
        95842,
        5,
    ),
    "openair/pl001/PL001F2_W.wav": (1, 1, 48000, 24, 144001, 0),
    "openair/terrys-factory-warehouse/terrys_warehouse_omni.wav": (
        1,
        1,
        48000,
        24,
        1088128,
        0,
    ),
    "openair/theatre41/C02_W.wav": (1, 1, 48000, 24, 240000, 1),
    "openair/theatre41/Sweep_20_to_20000_48000.wav": (1, 1, 48000, 24, 1017600, 0),
    "openair/theatre41/houseCenter02_W.wav": (1, 1, 48000, 24, 914865, 0),
    "stnicholas/S1-Do_R17_W.wav": (3, 1, 48000, 32, 480000, 0),
    "stnicholas/S1-Do_R1_Y.wav": (3, 1, 48000, 32, 480000, 0),
    "stnicholas/S1-Do_R2_W.wav": (3, 1, 48000, 32, 480000, 0),
    "stnicholas/S2-Do_R6_W.wav": (3, 1, 48000, 32, 288000, 0),
    "stnicholas/S3-Do_R11_W.wav": (3, 1, 48000, 32, 288000, 0),
    "stnicholas/S3-Do_R3_WXY.wav": (3, 3, 48000, 32, 24000, 0),
    "stnicholas/S3-Do_R4_WXY.wav": (3, 3, 48000, 32, 24000, 0),
    "stnicholas/S3-Do_R7_WY.wav": (3, 2, 48000, 32, 288000, 0),
    "stnicholas/S3-Do_R7_X.wav": (3, 1, 48000, 32, 24000, 0),
    "stnicholas/S3-Do_R8_W.wav": (3, 1, 48000, 32, 288000, 0),
    "stnicholas/S3-Do_R8_XY.wav": (3, 2, 48000, 32, 24000, 0),
}


def _format(path: str) -> tuple[int, int, int, int, int, int]:
    """:data:`FORMATS` of ``path``, read from its bytes, no sample decoded."""
    chunks = oracle_data.rirdata().riff_chunks((rir_records.RIR / path).read_bytes())
    tag, channels, fs, _, align, bits = struct.unpack("<HHIIHH", chunks[b"fmt "][:16])
    if tag == 0xFFFE:
        (tag,) = struct.unpack("<H", chunks[b"fmt "][24:26])
    data = chunks[b"data"]
    frames = len(data) // align
    if tag == 3:
        return tag, channels, fs, bits, frames, 0
    width = align // channels
    raw = np.frombuffer(data, np.uint8).reshape(-1, width).astype(np.int64)
    codes = sum(raw[:, i] << (8 * i) for i in range(width))
    codes = np.where(codes >= 1 << (8 * width - 1), codes - (1 << (8 * width)), codes)
    top = (1 << (8 * width - 1)) - 1
    return tag, channels, fs, bits, frames, int(np.sum(np.abs(codes) >= top))


def test_every_committed_record_is_pinned() -> None:
    """The table lists every WAV of ``tests/data/rir`` and no other."""
    found = {
        path.relative_to(rir_records.RIR).as_posix()
        for path in rir_records.RIR.rglob("*.wav")
    }
    assert found == set(FORMATS)


@pytest.mark.parametrize("path", sorted(FORMATS))
def test_the_format_and_full_scale_samples(path: str) -> None:
    """Format, length and full-scale samples as committed."""
    assert _format(path) == FORMATS[path]


#: The hazard each record was kept for: the field of :func:`rir_records.hazards`
#: (channel 0) and its value. Four maxima come long after the onset, 175.6 ms
#: in BRAS CR1 (loudspeaker orientation 4 of the coupled rooms), and 125.3,
#: 52.0 and 127.0 ms in St. Nicholas S3-Do_R7, S3-Do_R8 and S3-Do_R11, in the
#: gallery, whose onset their test takes from the distance IRIS detected for
#: that reason; ChurchIR's tail carries a constant offset of
#: 0.81 of its standard deviation; BRAS CR1 ends 51 dB below its maximum.
HAZARD_PINS: dict[tuple[str, str], float] = {
    (
        "bras/CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav",
        "peak_after_onset_s",
    ): 0.175578,
    ("stnicholas/S3-Do_R7_WY.wav", "peak_after_onset_s"): 0.12525,
    ("stnicholas/S3-Do_R8_W.wav", "peak_after_onset_s"): 0.052,
    ("stnicholas/S3-Do_R11_W.wav", "peak_after_onset_s"): 0.127042,
    ("churchir/SL_MC_OMNI_1.wav", "tail_mean_sigma"): -0.809,
    (
        "bras/CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav",
        "tail_level_db",
    ): -50.95,
}


@pytest.mark.parametrize(("path", "field"), sorted(HAZARD_PINS))
def test_the_hazard_each_record_was_kept_for(path: str, field: str) -> None:
    """Each pinned hazard, measured again."""
    samples, fs = rir_records.read(path)
    measured = rir_records.hazards(samples if samples.ndim == 1 else samples[0], fs)
    assert measured[field] == HAZARD_PINS[path, field]
