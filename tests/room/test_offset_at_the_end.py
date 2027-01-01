#  Copyright (c) 2026. Jose Manuel Requena Plens
"""An offset taken off a record that holds nothing before its direct sound.

The free-field reference of the sound strength is often cut at its direct sound.
It then holds no background to compare its end with, and what it stands on is read
from its end alone: a constant is the same wherever the record has gone quiet, and
the noise of wind, a slow drift or the end of a decay is not.

The standards print no example of it. The anchor is the record itself: a constant
added to every sample changes nothing of the sound, so the energy of each band is
that of the loudspeaker with nothing added, whose response is written here. The
size of what is said is read from the spectrum of the whole record, with no filter.
"""

from __future__ import annotations

import math
import warnings
from typing import TYPE_CHECKING

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

FS = 48000
OCTAVES = (63.0, 4000.0)
#: What every advisory of an offset taken off says.
TOLD = "holds no background before its direct sound and ends on a constant offset"


def loudspeaker(seconds: float) -> NDArray[np.float64]:
    """A loudspeaker in a free field from its direct sound on: a 50 Hz high-pass."""
    x = np.zeros(round(seconds * FS))
    x[0] = 1.0
    sos = signal.butter(2, 50.0, "highpass", fs=FS, output="sos")
    heard = np.asarray(signal.sosfilt(sos, x))
    return heard / np.max(np.abs(heard))


def noise(seconds: float, level_db: float, seed: int) -> NDArray[np.float64]:
    """White noise of an effective value in dB re the peak of the loudspeaker."""
    size = round(seconds * FS)
    return 10.0 ** (level_db / 20.0) * np.random.default_rng(seed).standard_normal(size)


def band_of_noise(
    seconds: float, edges: tuple[float, float], level_db: float, seed: int
) -> NDArray[np.float64]:
    """Noise between two frequencies, settled, of a given effective value."""
    size = round(seconds * FS)
    before = 20 * FS
    white = np.random.default_rng(seed).standard_normal(before + size)
    sos = signal.butter(2, edges, "bandpass", fs=FS, output="sos")
    x = np.asarray(signal.sosfilt(sos, white))[before:]
    return x * 10.0 ** (level_db / 20.0) / math.sqrt(float(np.mean(x**2)))


def taken_off(x: NDArray[np.float64]) -> float:
    """The offset the analysis takes from a record."""
    onset = _decay.broadband_onset(x, FS)
    return _decay.background_offset(_decay.GivenRecord(x, FS, onset))


def levels(x: NDArray[np.float64]) -> tuple[NDArray[np.float64], list[str]]:
    """The exposure levels of the octaves from 63 Hz to 4 kHz, and what is said."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        found = room.sound_pressure_exposure_level(x, FS, limits=OCTAVES)
    return np.asarray(found), [str(each.message) for each in caught]


# ---------------------------------------------------------------------------
# The offset is taken off
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("offset_db", [-60.0, -50.0, -40.0, -30.0])
@pytest.mark.parametrize("zeros", [0, 2400], ids=["cut", "padded"])
@pytest.mark.parametrize("seconds", [0.2, 0.3, 1.0])
def test_a_reference_reads_as_with_no_offset(
    seconds: float, zeros: int, offset_db: float
) -> None:
    """Every octave as with no offset, and as with no noise either.

    Within 0.02 dB of the same record with no offset, and, with this draw of the
    noise, within 0.1 dB of the loudspeaker alone. With the offset left in, the 63 Hz octave read 1.0 dB low at -60 dB and 2.0 dB
    low at -50 dB, and 4.1 dB and 15.2 dB high at -40 dB and -30 dB. Exact zeros put
    before the record never stood on the offset, and change nothing.
    """
    heard = loudspeaker(seconds)
    offset = 10.0 ** (offset_db / 20.0)
    x = heard + noise(seconds, -70.0, 3) + offset
    padded = np.concatenate((np.zeros(zeros), x))
    assert taken_off(padded) == pytest.approx(offset, rel=0.05)
    found, _ = levels(padded)
    without, _ = levels(
        np.concatenate((np.zeros(zeros), heard + noise(seconds, -70.0, 3)))
    )
    np.testing.assert_allclose(found, without, rtol=0.0, atol=0.02)
    alone, _ = levels(heard)
    np.testing.assert_allclose(found, alone, rtol=0.0, atol=0.1)


@pytest.mark.parametrize(("scatter", "read"), [(0.08, True), (0.12, False)])
def test_the_parts_of_an_offset_scatter_by_less_than_a_tenth(
    scatter: float, *, read: bool
) -> None:
    """An offset that steps up and down every 10 ms, by a share of itself.

    The ten parts of the last 0.1 s of a record of 1 s last 10 ms, and so does each
    part before them. Their means are then the offset raised and lowered in turn, and
    their standard deviation over their mean is that share.
    """
    steps = 1.0 + scatter * (-1.0) ** (np.arange(FS) // (FS // 100))
    x = loudspeaker(1.0) + noise(1.0, -90.0, 3) + 0.01 * steps
    assert taken_off(x) == pytest.approx(0.01 if read else 0.0, rel=0.05)


@pytest.mark.parametrize(("seconds", "read"), [(1.0, False), (3.0, True)])
def test_a_longer_record_shows_an_offset_under_more_noise(
    seconds: float, *, read: bool
) -> None:
    """The end that is read is a tenth of the record where that is over 0.1 s.

    The mean of ``n`` samples of white noise scatters by its effective value over the
    root of ``n``. For an offset 10 dB under the noise that is 0.14 of the offset over
    the 10 ms of each part of 0.1 s, and 0.08 over the 30 ms of each part of 0.3 s.
    """
    x = loudspeaker(seconds) + noise(seconds, -50.0, 3) + 10.0 ** (-60.0 / 20.0)
    share = 10.0 ** (10.0 / 20.0) / math.sqrt(max(seconds / 10.0, 0.1) * FS / 10.0)
    assert (share < 0.1) is read
    assert taken_off(x) == pytest.approx(1e-3 if read else 0.0, rel=0.1)


def test_the_sound_strength_does_not_take_the_offset_of_its_reference() -> None:
    """G by a reference on an offset is that by the reference with none.

    A constant 40 dB under the peak of a 0.3 s reference made the G of the 63 Hz
    octave 4 dB low.
    """
    hall = noise(1.5, -10.0, 8) * 10.0 ** (-3.0 * np.arange(round(1.5 * FS)) / FS)
    hall[0] = 1.0
    hall = np.concatenate((noise(0.05, -80.0, 9), hall + noise(1.5, -80.0, 10)))
    heard = loudspeaker(0.3) + noise(0.3, -70.0, 3)
    expected = room.sound_strength(hall, heard, FS, limits=OCTAVES).strength
    with pytest.warns(room.AuditoriumWarning, match=f"'reference_ir' {TOLD} 40 dB"):
        found = room.sound_strength(hall, heard + 0.01, FS, limits=OCTAVES).strength
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=0.01)


# ---------------------------------------------------------------------------
# What is no offset stays
# ---------------------------------------------------------------------------


def test_no_offset_is_read_in_a_decay_without_one() -> None:
    """0 of 400 decays of 0.2 s to 1.5 s with a background 40 dB to 80 dB down."""
    touched = []
    for seed in range(400):
        rng = np.random.default_rng([41, seed])
        seconds = float(rng.uniform(0.2, 1.5))
        times = np.arange(round(seconds * FS)) / FS
        fall = 10.0 ** (-3.0 * times / rng.uniform(0.2, 2.0))
        x = 0.3 * fall * rng.standard_normal(times.size)
        x[0] = 1.0
        x += noise(seconds, float(rng.uniform(-80.0, -40.0)), seed)
        if abs(taken_off(x)) > 0.0:
            touched.append(seed)
    assert not touched


@pytest.mark.parametrize("seconds", [0.1, 0.3])
def test_the_noise_of_wind_is_no_offset(seconds: float) -> None:
    """Noise between 1 Hz and 10 Hz is left alone in every one of 100 records.

    Over a tenth of 0.1 s that noise is a constant, and 68 of 200 passed for one by
    their end alone.
    """
    heard = loudspeaker(seconds) + noise(seconds, -70.0, 3)
    taken = [
        taken_off(heard + band_of_noise(seconds, (1.0, 10.0), -45.0, seed))
        for seed in range(100)
    ]
    assert not np.any(np.abs(taken) > 0.0)


def test_a_drift_that_is_a_constant_over_the_end_is_no_offset() -> None:
    """A drift of one cycle in 4 s, at its crest over the end of a record of 1 s.

    Its last 0.1 s changes by 0.3 % and passes for a constant. The parts before,
    just as quiet, lie on the rest of the cycle, from nothing up.
    """
    times = np.arange(FS) / FS
    drift = 0.01 * np.sin(2.0 * math.pi * times / 4.0)
    x = loudspeaker(1.0) + noise(1.0, -70.0, 3) + drift
    assert np.ptp(drift[-FS // 10 :]) < 0.02 * np.mean(drift[-FS // 10 :])
    assert not abs(taken_off(x)) > 0.0


def test_image_sources_cut_short_stand_on_nothing() -> None:
    """A computed response is all of one sign, and its end can be as steady as one.

    A shoebox of 5.7 m by 7.3 m by 3 m cut 0.3 s after its first arrival. Between its
    first arrivals it holds exact zeros, which no record on an offset does. With a
    value far under every arrival in their place its end passes for an offset.
    """
    computed = room.image_source_rir(
        (5.7, 7.3, 3.0), (3.2, 2.4, 2.2), (2.9, 3.7, 2.0), 0.08, fs=FS, max_order=40
    )
    x = np.asarray(computed.ir, dtype=np.float64)
    x = x[int(np.argmax(np.abs(x) > 0.0)) :][: round(0.3 * FS)]
    assert abs(taken_off(np.where(np.abs(x) > 0.0, x, 1e-15))) > 0.0
    assert not abs(taken_off(x)) > 0.0


def test_a_record_of_less_than_a_fifth_of_a_second_keeps_its_offset() -> None:
    """The limit: 0.1 s of end would reach past the middle of a record of 0.19 s.

    Of the same record with 20 ms of its background kept before the direct sound, the
    offset is taken off.
    """
    heard = loudspeaker(0.19) + noise(0.19, -70.0, 3)
    assert not abs(taken_off(heard + 0.01)) > 0.0
    kept = np.concatenate((noise(0.02, -70.0, 4), heard)) + 0.01
    assert taken_off(kept) == pytest.approx(0.01, rel=0.05)


@pytest.mark.parametrize(("offset_db", "read"), [(-15.0, False), (-25.0, True)])
def test_an_offset_near_the_peak_stays(offset_db: float, *, read: bool) -> None:
    """The limit: within 20 dB of the peak it is not told from the direct sound."""
    offset = 10.0 ** (offset_db / 20.0)
    x = loudspeaker(0.5) + noise(0.5, -70.0, 3) + offset
    assert taken_off(x) == pytest.approx(offset if read else 0.0, rel=0.05)


# ---------------------------------------------------------------------------
# What is said of it
# ---------------------------------------------------------------------------


def energy_between(x: NDArray[np.float64], low_hz: float, high_hz: float) -> float:
    """The energy of a record between two frequencies, by its Fourier transform."""
    size = 16 * x.size
    spectrum = np.abs(np.fft.rfft(x, size)) ** 2
    at = np.fft.rfftfreq(size, 1.0 / FS)
    return float(np.sum(spectrum[(at >= low_hz) & (at < high_hz)]))


def moved_at_63(heard: NDArray[np.float64], offset: float) -> float:
    """The decibels an offset adds to the 63 Hz octave of a record, by its spectrum."""
    edges = (63.0 / math.sqrt(2.0), 63.0 * math.sqrt(2.0))
    raised = energy_between(heard + offset, *edges)
    return 10.0 * math.log10(raised / energy_between(heard, *edges))


@pytest.mark.parametrize("offset_db", [-50.0, -40.0, -30.0])
def test_the_band_an_offset_would_move_is_told_with_its_size(offset_db: float) -> None:
    """The lowest octave, and what the offset adds to it or takes from it.

    The step at each end of the record is worth as much as its own sound at 63 Hz.
    Its spectrum says by how much, -2.0 dB, 4.2 dB and 15.3 dB, over the octave from
    44.5 Hz to 89.1 Hz with no filter and no noise taken off.
    """
    offset = 10.0 ** (offset_db / 20.0)
    heard = loudspeaker(0.5)
    _, said = levels(heard + noise(0.5, -70.0, 3) + offset)
    (text,) = [each for each in said if TOLD in each]
    assert text.startswith(f"'ir' {TOLD} {-offset_db:.0f} dB under its peak")
    shift = moved_at_63(heard, offset)
    way = "raise" if shift > 0.0 else "lower"
    assert f"would {way} the energy of the 63 Hz band by " in text
    told = float(text.split("63 Hz band by ")[1].split(" dB")[0])
    assert told == pytest.approx(abs(shift), abs=0.2)


@pytest.mark.parametrize(("offset_db", "told"), [(-64.0, True), (-68.0, False)])
def test_an_offset_is_told_from_half_a_decibel(offset_db: float, *, told: bool) -> None:
    """Both are taken off, and only the one worth over 0.5 dB at 63 Hz is told.

    By the spectrum of the loudspeaker the first takes 0.66 dB off that octave, and
    the second 0.42 dB.
    """
    offset = 10.0 ** (offset_db / 20.0)
    heard = loudspeaker(0.5)
    shift = moved_at_63(heard, offset)
    assert (abs(shift) > 0.6) if told else (abs(shift) < 0.45)
    x = heard + noise(0.5, -90.0, 3) + offset
    assert taken_off(x) == pytest.approx(offset, rel=0.05)
    _, said = levels(x)
    assert len([each for each in said if TOLD in each]) == int(told)


def test_an_offset_read_against_the_background_before_is_not_told() -> None:
    """The record says it better itself: 50 ms of it before the direct sound."""
    x = np.concatenate((np.zeros(2400), loudspeaker(0.5)))
    _, said = levels(x + noise(0.55, -70.0, 3) + 0.01)
    assert not [each for each in said if TOLD in each]


def hall(seed: int) -> NDArray[np.float64]:
    """A decay of 1 s in 2 s, cut at its direct sound, over a noise 80 dB down."""
    rng = np.random.default_rng(seed)
    x = 0.3 * 10.0 ** (-3.0 * np.arange(2 * FS) / FS) * rng.standard_normal(2 * FS)
    x[0] = 1.0
    return x + noise(2.0, -80.0, seed + 1)


def named(measure: Callable[[], object]) -> list[str]:
    """The records a measure says an offset was taken off, in order."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        measure()
    said = [str(each.message) for each in caught]
    return [each.split(" holds")[0] for each in said if TOLD in each]


def test_what_reads_the_decay_of_a_room_tells_it() -> None:
    """Of a hall cut at its direct sound, and once for each call."""
    x = hall(4)
    expected = room.room_parameters(x, FS, limits=OCTAVES)
    offset = 0.05
    with pytest.warns(room.RoomAcousticsWarning, match=f"^The record {TOLD}") as said:
        found = room.room_parameters(x + offset, FS, limits=OCTAVES)
    assert len([each for each in said if TOLD in str(each.message)]) == 1
    np.testing.assert_allclose(found.t20, expected.t20, rtol=1e-3)
    np.testing.assert_allclose(found.c80, expected.c80, rtol=0.0, atol=0.01)
    with pytest.warns(room.RoomAcousticsWarning, match=f"^The record {TOLD}"):
        room.decay_curve(x + offset, FS, band=63.0)
    with pytest.warns(room.RoomAcousticsWarning, match=f"^The record {TOLD}"):
        room.decay_time(x + offset, FS, limits=OCTAVES)


@pytest.mark.parametrize("samples", [12, 24, 40])
def test_the_ear_the_sound_reaches_last_stands_on_its_own_offset(samples: int) -> None:
    """Each ear cut at its own direct sound, and the later one put back with zeros.

    Both are timed from the first direct sound, and those zeros lie after it. 16 of
    them or more passed for the digital silence of a computed response: the offset of
    that ear alone stayed, and moved the coefficient at 125 Hz by up to 0.06.
    """
    ears = room.interaural_cross_correlation
    first, last = hall(4), hall(6)[: 2 * FS - samples]
    expected = ears(first, np.pad(last, (samples, 0)), FS, limits=OCTAVES).coefficient
    first, last = first + 0.05, np.pad(last + 0.05, (samples, 0))
    with pytest.warns(room.AuditoriumWarning, match=TOLD):
        found = ears(first, last, FS, limits=OCTAVES).coefficient
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=1e-3)
    assert named(lambda: ears(first, last, FS, limits=OCTAVES)) == ["'left'", "'right'"]
    assert named(lambda: ears(last, first, FS, limits=OCTAVES)) == ["'left'", "'right'"]


def test_every_record_of_a_measure_is_named() -> None:
    """The two ears, the figure-of-eight microphone and the stage, one by one."""
    omni, other = hall(4), hall(6)
    raised = other + 0.05
    ears = room.interaural_cross_correlation
    fraction = room.early_lateral_energy_fraction
    late = room.late_lateral_sound_level
    assert named(lambda: ears(omni, raised, FS, limits=OCTAVES)) == ["'right'"]
    assert named(lambda: ears(raised, omni, FS, limits=OCTAVES)) == ["'left'"]
    assert named(lambda: fraction(omni, raised, FS, limits=OCTAVES)) == ["'lateral_ir'"]
    assert named(lambda: fraction(raised, omni, FS, limits=OCTAVES)) == ["'ir'"]
    assert named(
        lambda: late(omni, raised, fs=FS, reference_level=0.0, limits=OCTAVES)
    ) == ["'lateral_ir'"]
    assert named(lambda: room.stage_support(raised, FS, limits=OCTAVES)) == ["'ir'"]
    assert named(lambda: ears(omni, other, FS, limits=OCTAVES)) == []
