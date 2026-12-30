#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Bands with no decay line: when the record shows they lie in their noise.

A band that stands too little over its noise to fit a decay line
(ISO 3382-1:2009, 5.3.3) holds that noise in every sample of its integrals.
Taken off, it gives the band its energy ratios back; taken off a band whose
record ends in its own decay, it takes away energy the band holds. So the
analysis reads a band as lying in its noise only where the record shows it,
and says what the level it ends at would do where the record cannot show it.

Validation strategy:

- The statistic that tells a level held from one that falls or rises is
  checked on its own: white noise of 30 000 samples keeps its level, a fall
  or a rise of 2 dB over the half does not, and a cell with no power is no
  level.
- A record with nothing before its direct sound and noise 7 dB under the
  start of its decay holds bands with no line: room_parameters says what C80
  would be were their end background noise, and early_lateral_energy_fraction
  what J_LF would be. With noise 25 dB under, every band has its line and
  neither says it; nor is it said of a band whose end would move C80 by less
  than its just noticeable difference, checked against the response without
  the noise.
- A band is not read as lying in a level that starts with its sound: the
  record holds a quieter background before it.
- The centre time of a band read as lying in its noise is no time where it
  falls outside the samples it is read from, worked by hand on five samples.
"""

from __future__ import annotations

import warnings

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay

FS = 16000

#: 6*ln(10): decay-rate constant so that exp(-A60*t/T) falls 60 dB in T s.
A60 = 6.0 * np.log(10.0)


class TestShownLevel:
    """The second half of a stretch keeps its level within a decibel, or not."""

    N = 60000

    @staticmethod
    def power(seed: int, n: int) -> np.ndarray:
        """Squared white noise of unit power."""
        return np.asarray(np.random.default_rng(seed).standard_normal(n) ** 2)

    @pytest.mark.parametrize("seed", range(4))
    def test_stationary_noise_keeps_its_level(self, seed: int) -> None:
        # Twenty cells of 1500 samples: each level scatters by
        # 4.34 * sqrt(2 / 1500) = 0.16 dB, and the line through them by
        # 0.06 dB over the half at one standard error.
        assert _decay._shown_level(self.power(seed, self.N), 0, self.N) < 0.5

    @pytest.mark.parametrize("change_db", [-2.0, 2.0])
    def test_a_level_that_moves_two_decibels_is_not_held(
        self, change_db: float
    ) -> None:
        power = self.power(0, self.N)
        half = self.N // 2
        ramp = 10.0 ** (change_db / 10.0 * np.linspace(0.0, 1.0, self.N - half))
        power[half:] *= ramp
        assert _decay._shown_level(power, 0, self.N) > 1.5

    def test_a_cell_with_no_power_is_no_level(self) -> None:
        power = self.power(0, self.N)
        power[-2000:] = 0.0
        assert _decay._shown_level(power, 0, self.N) == np.inf


def _no_pre_roll(noise_db: float, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """An omnidirectional and a lateral record that start at their direct sound.

    Decaying noise of T = 1 s, 3 s long, a direct sound of 30 on the first
    omnidirectional sample, the lateral record 0.577 of the omnidirectional
    decay, and white noise ``noise_db`` under the start of the decay in each.
    """
    rng = np.random.default_rng([seed, 77])
    n = 3 * FS
    envelope = 10.0 ** (-3.0 * np.arange(n) / FS)
    omni = rng.standard_normal(n) * envelope
    lateral = 0.577 * rng.standard_normal(n) * envelope
    omni[0] += 30.0
    noise = rng.standard_normal((2, n)) * 10.0 ** (-noise_db / 20.0)
    return omni + noise[0], lateral + noise[1]


def test_a_record_with_nothing_before_its_sound_says_what_its_end_would_do() -> None:
    """Noise 7 dB under the start of the decay, nothing before the direct sound.

    The four lowest octaves give no line and read C80 some 13 dB low. Nothing
    before the direct sound tells whether the level they end at is background
    noise, so neither function takes it off; both say what it would do were it
    noise: C80 off by more than its 1 dB just noticeable difference (ISO
    3382-1:2009, Table A.1), and J_LF by more than 0.05. The 2 kHz octave
    shows by itself that it lies in its noise and is read less it, which
    room_parameters says apart: it hides nothing of the lower octaves, nor
    they of it.
    """
    omni, lateral = _no_pre_roll(7.0)
    with (
        pytest.warns(
            room.RoomAcousticsWarning,
            match=(
                r"No decay could be told in the 125 Hz band, .*the record holds "
                r"nothing before its direct sound to tell whether that level is "
                r"background noise"
            ),
        ),
        pytest.warns(
            room.RoomAcousticsWarning,
            match=(
                r"No decay could be told from the background noise in the 2k Hz "
                r"band, .*a level its second half keeps within 1 dB"
            ),
        ),
    ):
        result = room.room_parameters(omni, FS, limits=(125.0, 4000.0), fraction=1)
    assert result.truncation_level is not None
    assert np.all(np.isposinf(result.truncation_level[:4]))
    with pytest.warns(
        room.AuditoriumWarning,
        match=(
            r"The 125 Hz band shows no decay, and the level it ends at, were it "
            r"background noise, would move the early lateral energy fraction by "
            r"more than 0\.05"
        ),
    ):
        room.early_lateral_energy_fraction(
            omni, lateral, fs=FS, limits=(125.0, 4000.0), fraction=1
        )


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize(("noise_db", "said"), [(50.0, True), (60.0, False)])
def test_an_end_that_would_not_move_the_clarity_is_not_said(
    noise_db: float, seed: int, *, said: bool
) -> None:
    """What the end would do is said over 1 dB of C80, and not under it.

    A direct sound on the first sample, one of 0.3 at 200 ms and white noise
    show no decay line at 1 kHz, and nothing before the sound tells the noise
    from it. C80 without the noise is 20 lg(1 / 0.3) = 10.46 dB. With the
    noise 50 dB under the direct sound the octave reads 3.6 dB to 4.3 dB low
    and the result says that it would; with it 60 dB under it reads 0.4 dB to
    0.7 dB low, within the 1 dB just noticeable difference of ISO
    3382-1:2009, Table A.1, and nothing is said of it.
    """
    record = np.zeros(FS)
    record[0], record[round(0.2 * FS)] = 1.0, 0.3
    noise = np.random.default_rng([seed, 3]).standard_normal(FS)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            record + noise * 10.0 ** (-noise_db / 20.0),
            FS,
            limits=(990.0, 1010.0),
            fraction=1,
        )
    assert np.isposinf(result.truncation_level[0])
    off = 20.0 * np.log10(1.0 / 0.3) - float(result.c80[0])
    assert (off > 1.0) == said
    texts = [str(item.message) for item in caught]
    assert any("holds nothing before its direct sound" in text for text in texts) == (
        said
    )


@pytest.mark.parametrize(("dip", "buried"), [(0.6, True), (0.5, False)])
def test_what_a_band_holds_after_its_noise_is_held_to_one_decibel_both_ways(
    dip: float, *, buried: bool
) -> None:
    """A loss of 1 dB is a smaller share of an energy than a gain of 1 dB.

    A record of squared samples 40, 122 of 1.5, 50 of ``dip`` and 827 of 1
    meets its noise, 1, where the dip starts, with 100 over it, and what follows
    is 50 (1 - ``dip``) short of the noise. Short by 20 it holds 0.97 dB less
    than up to there, within the 1 dB just noticeable difference of C80 (ISO
    3382-1:2009, Table A.1); short by 25, 1.25 dB less, though 25 is under
    the 25.9 that would add 1 dB.
    """
    squares = np.concatenate([[40.0], np.full(122, 1.5), np.full(50, dip)])
    squares = np.concatenate([squares, np.ones(827)])
    record = np.sqrt(squares)
    analysis = _decay.analyse_band(
        _decay.GivenRecord(record, 1000.0, _decay.broadband_onset(record, 1000.0))
    )
    assert analysis.integration.meeting in {123, 124}
    assert analysis.integration.noise == pytest.approx(1.0, rel=1e-12)
    assert analysis.buried == buried


def test_a_level_that_starts_with_the_sound_is_not_taken_for_its_noise() -> None:
    """A band must end in the background its record holds before the sound.

    Hiss 8 dB under the start of a 1 s decay begins with the direct sound and
    was 30 dB lower before it, under a rumble below 200 Hz that runs through
    the whole record. The record as a whole ends in its background, the
    rumble; the 4 kHz and 8 kHz octaves do not, and the level their second
    halves keep is not one the record shows to be their noise. Nothing is
    taken off them, and they hold the hiss of the whole record: C80 near
    -12 dB, for the 3.3 dB and 3.4 dB of the decay alone.
    """
    fs, lead = 48000, 4800
    rng = np.random.default_rng([2, 31])
    n = 6 * fs
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / fs)
    record = np.concatenate([np.zeros(lead), decay])
    low = signal.butter(4, 200.0, fs=fs, output="sos")
    rumble = signal.sosfilt(low, rng.standard_normal(record.size))
    hiss = rng.standard_normal(record.size) * 10.0 ** (-8.0 / 20.0)
    hiss[:lead] *= 10.0 ** (-30.0 / 20.0)
    record = record + hiss + 0.6 * rumble / np.std(rumble)
    with pytest.warns(
        room.RoomAcousticsWarning, match="No decay could be told"
    ) as caught:
        result = room.room_parameters(
            record, fs, limits=(4000.0, 8000.0), fraction=1, onset_time_s=0.1
        )
    assert not any("second half keeps" in str(item.message) for item in caught)
    assert np.all(np.isposinf(result.truncation_level))
    assert result.c80 == pytest.approx([-11.96, -11.54], abs=0.01)


@pytest.mark.parametrize(
    ("power", "expected"),
    [
        # Less the noise of 1: 3, 1, 0, 0. Energy 4, moment 1 * 1 sample.
        ([4.0, 2.0, 1.0, 1.0, 1.0], 0.25e-3),
        # Less it: 0, -1, 0, 2. Energy 1, moment -1 + 6 = 5 samples, past the
        # meeting at the fourth.
        ([1.0, 0.0, 1.0, 3.0, 1.0], None),
        # Less it: 3, 0, 0, -1. Energy 2, moment -3 samples, before the sound.
        ([4.0, 1.0, 1.0, 0.0, 1.0], None),
    ],
    ids=["within its samples", "after them", "before the direct sound"],
)
def test_a_centre_outside_the_samples_it_is_read_from_is_none(
    power: list[float], expected: float | None
) -> None:
    """The centre time of a band read up to where it meets its noise.

    ISO 3382-1:2009, Equation (A.13), of the samples before the meeting less
    the noise power, at 1 kHz: a centre of gravity of energies that are
    not all positive can fall outside them, and then it is no time.
    """
    increments = np.array(power)
    curve = _decay._buried_curve(
        increments, increments, 1000.0, _decay.Onset(0, 0, np.inf), 1.0, 4
    )
    assert curve.centre_time == pytest.approx(
        np.nan if expected is None else expected, nan_ok=True
    )


def test_a_record_whose_bands_meet_their_noise_says_nothing_of_it() -> None:
    """Noise 25 dB under the start of the decay: every band has its line."""
    omni, lateral = _no_pre_roll(25.0)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(omni, FS, limits=(125.0, 4000.0), fraction=1)
        room.early_lateral_energy_fraction(
            omni, lateral, fs=FS, limits=(125.0, 4000.0), fraction=1
        )
    assert result.truncation_level is not None
    assert np.all(np.isfinite(result.truncation_level))
    texts = [str(warning.message) for warning in caught]
    assert not [text for text in texts if "No decay could be told" in text]
    assert not [text for text in texts if "early lateral energy fraction" in text]


def test_the_stage_supports_take_out_the_noise_a_band_lies_in() -> None:
    """The late support of a band that lies in its noise is its own again.

    A direct sound of 30 on a 1 s decay 6 s long, 50 ms of silence before it,
    white noise 10 dB under the start of the decay: no octave from 1 kHz to
    8 kHz has a line, and each lies in its noise. ST_Late, whose window is
    0.9 s long, read 7.5 dB to 7.8 dB high with the noise left in and reads
    within 1.2 dB of the record without the noise; ST_Early read 0.3 dB to
    1.1 dB high and reads within 0.5 dB.
    """
    fs = 48000
    rng = np.random.default_rng([10, 5])
    n, lead = 6 * fs, np.zeros(2400)
    envelope = 10.0 ** (-3.0 * np.arange(n) / fs)
    decay = rng.standard_normal(n) * envelope
    rng.standard_normal(n)
    decay[0] += 30.0
    clean = np.concatenate([lead, decay])
    noise = rng.standard_normal(clean.size) * 10.0 ** (-10.0 / 20.0)

    def supports(record: np.ndarray) -> room.StageSupportResult:
        return room.stage_support(
            record, fs, limits=(1000.0, 8000.0), fraction=1, onset_time_s=0.05
        )

    alone, read = supports(clean), supports(clean + noise)
    assert read.late == pytest.approx(alone.late, abs=1.2)
    assert read.early == pytest.approx(alone.early, abs=0.5)
