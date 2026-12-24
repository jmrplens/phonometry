#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for the time windows of the auditorium quantities, band by band.

ISO 3382-1:2009, A.3.4 asks that the broadband impulse response be windowed
before it is filtered and each window filtered on its own, so that the delay
of a band filter moves no energy across a window's limit. These tests put
energy at known times and read each quantity in bands, where a response that
is filtered first and windowed afterwards is wrong by whole decibels.

Validation strategy (closed forms, never self-consistency):

- A train of arrivals of known amplitude has, in every band, the energy
  ratios of its amplitudes: each window holds whole arrivals, and one filter
  scales them all alike. ST_Early, ST_Late, J_LF, J_LFC, L_J and the three
  IACC windows close in one line each.
- A band filter keeps of a unit impulse the energy 2 B' / fs^2, with B' the
  noise bandwidth of the filter: B (pi / 2n) / sin(pi / 2n) for a Butterworth
  band of order n and width B between its 3 dB edges.
- Gaussian noise under an exponential envelope has, in any band, an expected
  energy that is the sum of the envelope times the energy the band keeps of
  an impulse. The mean over independent draws meets the closed form of the
  envelope within what the draws scatter.
- Two ears with the same signal correlate fully; delay one and the maximum
  moves to that lag; independent noises do not correlate.
- A response made of a few arrivals of one waveform has, against that
  waveform alone, the strength 10 lg of the sum of its squared amplitudes in
  every band whose filter rings down between two arrivals, whether the
  record ends on its last arrival or in digital silence.

Tolerances are about twice the deviation measured on the day they were
written, which each test states.
"""

from __future__ import annotations

import inspect
import math
import warnings
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest

from phonometry import room
from phonometry.room import _decay

if TYPE_CHECKING:
    from collections.abc import Callable

FS = 48000

#: Sample of the direct sound: 50 ms of silence ahead of it.
DIRECT = 2400

#: 6*ln(10): decay-rate constant so that exp(-A60*t/T) falls 60 dB in T s.
A60 = 6.0 * math.log(10.0)

#: Reference sound pressure of ISO 3382-1:2009, A.2.1, in pascals.
P0 = 2e-5

#: Octave bands from 63 Hz to 4 kHz, and one-third-octave bands from 50 Hz
#: to 5 kHz: the range of ISO 3382-1:2009, 4.3 with a band below it.
OCTAVES = ((63.0, 4000.0), 1)
THIRDS = ((50.0, 5000.0), 3)
BAND_SETS = [OCTAVES, THIRDS]
BAND_SET_IDS = ["octaves", "thirds"]

#: Decay time of the noise ensembles, in seconds.
ENSEMBLE_T60 = 1.5


def train(
    arrivals: list[tuple[float, float]], seconds: float = 2.0, direct: int = DIRECT
) -> np.ndarray:
    """Impulses of the given amplitudes at the given times after ``direct``."""
    x = np.zeros(round(seconds * FS))
    for time, amplitude in arrivals:
        x[direct + round(time * FS)] += amplitude
    return x


def envelope(t60: float = ENSEMBLE_T60, seconds: float | None = None) -> np.ndarray:
    """Energy envelope that falls 60 dB in ``t60``, one value per sample.

    Three decay times long unless told otherwise: the whole of the decay.
    """
    samples = round((3.0 * t60 if seconds is None else seconds) * FS)
    return np.asarray(np.exp(-A60 * np.arange(samples) / FS / t60))


def after_silence(x: np.ndarray, samples: int = 4800) -> np.ndarray:
    """``x`` behind 100 ms of silence, as a measured response arrives."""
    return np.concatenate([np.zeros(samples), x])


def energy_between(start_s: float, stop_s: float) -> float:
    """Integral of the ensemble's envelope between two times, in seconds."""
    rate = A60 / ENSEMBLE_T60
    return (math.exp(-rate * start_s) - math.exp(-rate * stop_s)) / rate


def energy_mean(levels: np.ndarray) -> np.ndarray:
    """Mean of levels as energies, in dB, along the first axis."""
    return np.asarray(10.0 * np.log10(np.mean(10.0 ** (levels / 10.0), axis=0)))


class TestStageSupport:
    """Equations (C.1) and (C.2): three windows cut from one response."""

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_a_reflection_in_each_window_closes_in_every_band(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # Direct sound of 1, a reflection of 0.2 at 50 ms and one of 0.1 at
        # 300 ms: ST_Early = 20 lg 0.2 and ST_Late = 20 lg 0.1 in every band,
        # because each window holds one whole arrival. Measured: within
        # 1.3e-13 dB in octaves and 3.1e-6 dB in thirds. A response filtered
        # before it is windowed reads +9.3 dB instead of -14.0 dB in the
        # 63 Hz octave, where the filter rings past 20 ms.
        ir = train([(0.0, 1.0), (0.050, 0.2), (0.300, 0.1)])
        result = room.stage_support(ir, FS, limits=limits, fraction=fraction)
        tolerance = 1e-9 if fraction == 1 else 1e-5
        assert result.early == pytest.approx(20.0 * math.log10(0.2), abs=tolerance)
        assert result.late == pytest.approx(20.0 * math.log10(0.1), abs=tolerance)

    def test_arrivals_outside_the_three_windows_do_not_count(self) -> None:
        # 15 ms is after the 10 ms of the direct sound and before the 20 ms
        # the early window opens at; 1.2 s is past the second the late one
        # closes at. Arrivals five times the direct sound there change
        # nothing, in the 63 Hz octave either. Measured: 1.3e-13 dB.
        ir = train([(0.0, 1.0), (0.015, 5.0), (0.050, 0.2), (0.300, 0.1), (1.200, 5.0)])
        result = room.stage_support(ir, FS, limits=OCTAVES[0])
        assert result.early == pytest.approx(20.0 * math.log10(0.2), abs=1e-9)
        assert result.late == pytest.approx(20.0 * math.log10(0.1), abs=1e-9)

    def test_the_low_bands_of_a_decay_meet_its_closed_form(self) -> None:
        # Forty stage responses: a direct sound 12 dB over the energy of the
        # 20 ms to 100 ms window, 12 ms of silence, then noise that decays
        # 60 dB in 1.5 s. The expected window energies are integrals of the
        # envelope, and the direct sound is the same in every draw, so the
        # closed form is the level of the mean energy ratio: the draws are
        # averaged as energies. Averaged as levels they read lower by the
        # spread of the draws alone (-0.66, -0.10 and -0.41 dB early). Measured
        # error of the energy mean at 63, 125 and 250 Hz: -0.06, +0.10 and
        # -0.31 dB early (standard error 0.35, 0.21 and 0.15 dB; one draw
        # deviates by 2.4, 1.3 and 1.0 dB), -0.12, +0.07 and -0.10 dB late
        # (standard error 0.17, 0.14 and 0.11 dB). Each band is held to three
        # of its standard errors. Filtered before windowing the same draws
        # read +21.5, +7.9 and +0.7 dB early.
        direct_energy = energy_between(0.020, 0.100) * 10.0**1.2
        shape = np.sqrt(envelope() / FS)
        early, late = [], []
        for draw in range(40):
            rng = np.random.default_rng(11 * draw + 1)
            ir = rng.standard_normal(shape.size) * shape
            ir[: round(0.012 * FS)] = 0.0
            ir[0] = math.sqrt(direct_energy)
            result = room.stage_support(after_silence(ir), FS, limits=(63.0, 250.0))
            early.append(result.early)
            late.append(result.late)
        expected_early = 10.0 * math.log10(energy_between(0.020, 0.100) / direct_energy)
        expected_late = 10.0 * math.log10(energy_between(0.100, 1.000) / direct_energy)
        early_error = energy_mean(np.array(early)) - expected_early
        late_error = energy_mean(np.array(late)) - expected_late
        assert np.all(np.abs(early_error) < (1.0, 0.6, 0.45))
        assert np.all(np.abs(late_error) < (0.5, 0.42, 0.33))


def platform(seed: int, noise_db: float | None = None) -> np.ndarray:
    """A platform response: direct sound, floor reflection, reverberation.

    A direct sound of 1, a reflection of 0.7 after 2.5 ms and, from 20 ms,
    noise of amplitude 0.02 that falls 60 dB in 2 s, over 1.6 s; optionally
    in stationary noise ``noise_db`` under the direct sound.
    """
    samples = DIRECT + round(1.6 * FS)
    rng = np.random.default_rng(seed)
    x = np.zeros(samples)
    x[DIRECT] = 1.0
    x[DIRECT + 120] = 0.7
    late = samples - DIRECT - 960
    x[DIRECT + 960 :] += (
        0.02 * rng.standard_normal(late) * np.sqrt(envelope(2.0, late / FS))
    )
    if noise_db is not None:
        background = np.random.default_rng(seed + 30).standard_normal(samples)
        x = x + background * 10.0 ** (-noise_db / 20.0)
    return x


class TestStageSupportInNoise:
    """Equations (C.1) and (C.2) with a background that runs through the record."""

    def test_the_noise_of_the_late_window_is_taken_out(self) -> None:
        # Twelve platform responses with stationary noise 50 dB under the
        # direct sound, against the same responses without it. The late
        # window is 0.9 s of that noise: left in, ST_Late reads +0.89, +1.00
        # and +1.04 dB in the 500 Hz, 1 kHz and 2 kHz octaves (mean of four
        # records). With the noise power of the band taken from each window
        # the mean is +0.013, -0.006 and +0.008 dB off, and ST_Early -0.031,
        # +0.038 and +0.018 dB.
        early, late = [], []
        for seed in range(12):
            clean = room.stage_support(platform(seed), FS, limits=(500.0, 2000.0))
            noisy = room.stage_support(platform(seed, 50.0), FS, limits=(500.0, 2000.0))
            early.append(noisy.early - clean.early)
            late.append(noisy.late - clean.late)
        assert np.mean(late, axis=0) == pytest.approx(0.0, abs=0.05)
        assert np.mean(early, axis=0) == pytest.approx(0.0, abs=0.1)

    def test_a_response_without_noise_is_read_as_it_is(self) -> None:
        # Digital silence follows the decay, so no band meets a noise floor
        # and nothing is taken from any window: the supports are the plain
        # energy ratios of Equations (C.1) and (C.2).
        ir = train([(0.0, 1.0), (0.050, 0.5), (0.300, 0.25)])
        result = room.stage_support(ir, FS)
        assert result.early == pytest.approx(20.0 * math.log10(0.5), abs=1e-9)
        assert result.late == pytest.approx(20.0 * math.log10(0.25), abs=1e-9)


class TestOnsetInNoise:
    """The start every window is counted from, against a loud background.

    ISO 3382-1:2009, A.3.4 finds the start of the direct sound on the
    broadband response. With the maximum 32 dB over the noise before it the
    search lands in the noise: on this record 386 ms before the direct
    sound, which sits at 0.5 s. Every measure counts its windows from there
    and says so.
    """

    @staticmethod
    def record(seed: int = 4, noise_db: float | None = 32.0) -> np.ndarray:
        """Noise that falls 60 dB in 1.2 s behind a direct sound of 30."""
        rng = np.random.default_rng(seed)
        decay = rng.standard_normal(round(1.5 * FS)) * np.sqrt(envelope(1.2, 1.5))
        decay[0] = 30.0
        x = np.concatenate([np.zeros(FS // 2), decay])
        if noise_db is not None:
            x = x + rng.standard_normal(x.size) * 30.0 * 10.0 ** (-noise_db / 20.0)
        return x

    #: The advisory for a response, which ends with the way to give its start.
    MATCH = (
        r"The start of the direct sound of '{}' could not be told from the"
        r".*counted from that start: pass onset_time_s\.$"
    )
    #: The one for a free-field reference, which ``onset_time_s`` does not time.
    REFERENCE = (
        r"The start of the direct sound of 'reference_ir' could not be told from the"
        r".*counted from that start: measure its level with "
        r"sound_pressure_exposure_level, which takes onset_time_s, over the limits "
        r"and fraction of this call, and pass it as reference_level\.$"
    )

    def test_each_measure_reports_a_start_it_cannot_trust(self) -> None:
        omni = self.record()
        lateral = 0.5 * self.record(seed=9)
        limits = (1000.0, 4000.0)
        with pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("ir")):
            room.stage_support(omni, FS)
        # Of the 125 Hz octave the lateral fraction cannot tell the noise, and
        # of a higher one it reads that of the omnidirectional record, which
        # meets it, and not that of the lateral one, which ends in its decay:
        # it says both too.
        with (
            pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("ir")),
            pytest.warns(
                room.AuditoriumWarning, match="The 125 Hz band shows no decay"
            ),
            pytest.warns(
                room.AuditoriumWarning, match="told in one of the two records only"
            ),
        ):
            room.early_lateral_energy_fraction(omni, lateral, FS)
        with pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("ir")):
            room.late_lateral_sound_level(
                omni, lateral, fs=FS, reference_level=0.0, limits=limits
            )
        with pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("ir")):
            room.sound_pressure_exposure_level(omni, FS, limits=limits)

    def test_the_strength_reports_the_start_of_each_response(self) -> None:
        # The record falls 32 dB to its noise, so the sound strength says
        # that as well, of the room response and of the reference.
        omni = self.record()
        reference = train([(0.0, 1.0)], seconds=0.3)
        limits = (1000.0, 4000.0)
        with (
            pytest.warns(room.AuditoriumWarning, match="'ir' has a band that decays"),
            pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("ir")),
        ):
            room.sound_strength(omni, fs=FS, reference_level=0.0, limits=limits)
        with (
            pytest.warns(
                room.AuditoriumWarning, match="'reference_ir' has a band that stands"
            ),
            pytest.warns(room.AuditoriumWarning, match=self.REFERENCE),
        ):
            room.sound_strength(reference, omni, FS, limits=limits)

    def test_the_ear_the_start_is_taken_from_is_named(self) -> None:
        # The search lands 386 ms early in the left ear and 228 ms early in
        # the right one, and the window is counted from the earlier of the two.
        left, right = self.record(), self.record(seed=9)
        with pytest.warns(room.AuditoriumWarning, match=self.MATCH.format("left")):
            room.interaural_cross_correlation(
                left, right, FS, window=room.IACC_EARLY_WINDOW_S
            )

    def test_a_start_40_db_over_the_noise_is_found_and_not_reported(self) -> None:
        # The same record with the noise 40 dB down: the start is the direct
        # sound, to the sample, and nothing is said of it.
        result = room.stage_support(self.record(noise_db=40.0), FS)
        assert np.all(np.isfinite(result.early))


#: The omnidirectional response of a point whose direct sound, 1 at 0.5 s, is
#: preceded by 0.2 at 0.2 s: 14 dB under the maximum, so the search stops on it.
OMNI = train([(0.2, 0.2), (0.5, 1.0), (0.52, 0.5), (0.62, 0.3)], seconds=1.0, direct=0)
#: The figure-of-eight response of the same point.
LATERAL = train([(0.52, 0.5), (0.62, 0.3)], seconds=1.0, direct=0)


def noisy_pair() -> tuple[np.ndarray, np.ndarray]:
    """Two seconds of decaying noise, a direct sound of 30 at 10 ms, noise 1e-5."""
    rng = np.random.default_rng(1)
    t = np.arange(2 * FS) / FS
    decay = np.sqrt(envelope(1.2, 2.0))
    omni = rng.standard_normal(t.size) * decay * (t > 0.01)
    omni[round(0.01 * FS)] = 30.0
    omni += 1e-5 * rng.standard_normal(t.size)
    lateral = 0.5 * rng.standard_normal(t.size) * decay * (t > 0.015)
    lateral += 1e-5 * rng.standard_normal(t.size)
    return omni, lateral


def lateral_fractions(
    omni: np.ndarray, lateral: np.ndarray, **keywords: Any
) -> list[np.ndarray]:
    """J_LF and J_LFC."""
    return [
        room.early_lateral_energy_fraction(
            omni, lateral, FS, weighting=weighting, **keywords
        ).energy_fraction
        for weighting in room.LATERAL_WEIGHTINGS
    ]


def late_lateral(
    omni: np.ndarray, lateral: np.ndarray, **keywords: Any
) -> list[np.ndarray]:
    """L_J against a reference of 0 dB."""
    return [
        room.late_lateral_sound_level(
            omni, lateral, fs=FS, reference_level=0.0, **keywords
        ).levels
    ]


def exposure(omni: np.ndarray, _: np.ndarray, **keywords: Any) -> list[np.ndarray]:
    """L_pE."""
    return [np.atleast_1d(room.sound_pressure_exposure_level(omni, FS, **keywords))]


def strength(omni: np.ndarray, _: np.ndarray, **keywords: Any) -> list[np.ndarray]:
    """G against a reference of 0 dB."""
    return [room.sound_strength(omni, fs=FS, reference_level=0.0, **keywords).strength]


def ears(left: np.ndarray, right: np.ndarray, **keywords: Any) -> list[np.ndarray]:
    """The interaural coefficient and the function it is the maximum of."""
    result = room.interaural_cross_correlation(left, right, FS, **keywords)
    return [result.coefficient, result.correlation]


def support(omni: np.ndarray, _: np.ndarray, **keywords: Any) -> list[np.ndarray]:
    """ST_Early and ST_Late."""
    result = room.stage_support(omni, FS, **keywords)
    return [result.early, result.late]


#: The six measures that count from the direct sound, each as a call on a pair
#: of records that returns its arrays.
COUNTED: dict[str, Callable[..., list[np.ndarray]]] = {
    "sound_pressure_exposure_level": exposure,
    "sound_strength": strength,
    "early_lateral_energy_fraction": lateral_fractions,
    "late_lateral_sound_level": late_lateral,
    "interaural_cross_correlation": ears,
    "stage_support": support,
}


class TestOnsetGiven:
    """``onset_time_s``: t = 0 of A.2.1, B.4 and C.2.1 where the caller gives it.

    A.3.4 determines the start from the broadband response with a "should",
    so an operator who knows where the direct sound is can supply it. Every
    expected value is the closed form of a few impulses read broadband.
    """

    @pytest.mark.parametrize("weighting", room.LATERAL_WEIGHTINGS)
    def test_the_lateral_fraction_counts_from_it(
        self, weighting: room.LateralWeighting
    ) -> None:
        found = room.early_lateral_energy_fraction(
            OMNI, LATERAL, FS, weighting=weighting, limits=None
        )
        given = room.early_lateral_energy_fraction(
            OMNI, LATERAL, FS, weighting=weighting, limits=None, onset_time_s=0.5
        )
        # From 0.2 s the 5 ms to 80 ms hold nothing of the lateral record.
        assert found.energy_fraction[0] == pytest.approx(0.0, abs=0.0)
        # From 0.5 s: 0.5^2 / (1 + 0.5^2), and 0.5 * 0.5 over the same.
        assert given.energy_fraction[0] == pytest.approx(0.2, rel=1e-12)

    def test_the_late_lateral_level_counts_from_it(self) -> None:
        found = late_lateral(OMNI, LATERAL, limits=None)[0]
        given = late_lateral(OMNI, LATERAL, limits=None, onset_time_s=0.5)[0]
        # After 0.28 s both lateral arrivals, 0.34; after 0.58 s the last, 0.09.
        assert found[0] - given[0] == pytest.approx(
            10.0 * math.log10(0.34 / 0.09), abs=1e-9
        )

    def test_the_exposure_level_and_the_strength_count_from_it(self) -> None:
        found = exposure(OMNI, LATERAL, limits=None)[0]
        given = exposure(OMNI, LATERAL, limits=None, onset_time_s=0.5)[0]
        # 0.04 + 1 + 0.25 + 0.09 against 1 + 0.25 + 0.09.
        assert found[0] - given[0] == pytest.approx(
            10.0 * math.log10(1.38 / 1.34), abs=1e-9
        )
        g = strength(OMNI, LATERAL, limits=None, onset_time_s=0.5)[0]
        np.testing.assert_array_equal(g, given)

    def test_the_stage_support_counts_from_it(self) -> None:
        x = train(
            [(0.2, 0.2), (0.5, 1.0), (0.55, 0.5), (0.8, 0.25)], seconds=1.8, direct=0
        )
        found = room.stage_support(x, FS, limits=None)
        given = room.stage_support(x, FS, limits=None, onset_time_s=0.5)
        # From 0.5 s: 0.5 between 20 ms and 100 ms, 0.25 from there to 1 s,
        # over the direct sound of 1.
        assert given.early[0] == pytest.approx(20.0 * math.log10(0.5), abs=1e-9)
        assert given.late[0] == pytest.approx(20.0 * math.log10(0.25), abs=1e-9)
        # From 0.2 s: nothing between 20 ms and 100 ms, and the three later
        # arrivals over the 0.2 taken for the direct sound.
        assert found.early[0] == -math.inf
        assert found.late[0] == pytest.approx(
            10.0 * math.log10((1.0 + 0.25 + 0.0625) / 0.04), abs=1e-9
        )

    def test_the_correlation_counts_from_it(self) -> None:
        left = train([(0.2, 0.2), (0.5, 1.0), (0.52, 0.5)], seconds=1.0, direct=0)
        right = train([(0.2, 0.2), (0.5, -1.0), (0.52, 0.5)], seconds=1.0, direct=0)
        early = room.IACC_EARLY_WINDOW_S
        found = ears(left, right, window=early, limits=None)[0]
        given = ears(left, right, window=early, limits=None, onset_time_s=0.5)[0]
        # From 0.2 s the 80 ms hold the first arrival alone, alike in both ears.
        assert found[0] == pytest.approx(1.0, rel=1e-12)
        # From 0.5 s: |-1 + 0.5^2| / (1 + 0.5^2).
        assert given[0] == pytest.approx(0.6, rel=1e-12)

    @pytest.mark.parametrize("name", list(COUNTED))
    def test_the_start_it_finds_given_back_changes_nothing(self, name: str) -> None:
        # In octave bands, on a record in noise, with no advisory (a stray one
        # fails the test): one start, whichever way it reaches the measure.
        omni, lateral = noisy_pair()
        onset = _decay.broadband_onset(omni, FS).index / FS
        assert onset == pytest.approx(0.01)
        found = COUNTED[name](omni, lateral)
        given = COUNTED[name](omni, lateral, onset_time_s=onset)
        for automatic, supplied in zip(found, given, strict=True):
            np.testing.assert_array_equal(automatic, supplied)

    @pytest.mark.parametrize("name", list(COUNTED))
    @pytest.mark.parametrize("bad", [-1e-6, 2.0, 1e305, math.nan, math.inf])
    def test_a_start_outside_the_record_is_refused(self, name: str, bad: float) -> None:
        omni, lateral = noisy_pair()
        with pytest.raises(ValueError, match="'onset_time_s' must"):
            COUNTED[name](omni, lateral, onset_time_s=bad)

    def test_a_start_past_every_float_is_refused_at_a_numpy_rate(self) -> None:
        # The product with a NumPy scalar warns of its overflow, and a stray
        # warning fails the test before the refusal is read.
        omni, _ = noisy_pair()
        with pytest.raises(ValueError, match="'onset_time_s' must"):
            room.room_parameters(omni, np.float64(FS), onset_time_s=1e305)

    @pytest.mark.parametrize("name", list(COUNTED))
    @pytest.mark.parametrize("bad", ["0.5", [0.5, 0.6]])
    def test_a_start_that_is_no_number_is_refused(self, name: str, bad: object) -> None:
        omni, lateral = noisy_pair()
        with pytest.raises(TypeError, match="'onset_time_s' must be one number"):
            COUNTED[name](omni, lateral, onset_time_s=bad)

    @pytest.mark.parametrize("name", list(COUNTED))
    def test_the_refusal_is_the_one_room_parameters_gives(self, name: str) -> None:
        omni, lateral = noisy_pair()
        with pytest.raises(ValueError, match="'onset_time_s'") as theirs:
            room.room_parameters(omni, FS, onset_time_s=2.0)
        with pytest.raises(ValueError, match="'onset_time_s'") as ours:
            COUNTED[name](omni, lateral, onset_time_s=2.0)
        assert str(ours.value) == str(theirs.value)

    def test_an_ear_that_ends_before_it_is_refused_against_its_own_end(self) -> None:
        left = train([(0.5, 1.0), (0.52, 0.5)], seconds=1.0, direct=0)
        right = train([(0.2, 1.0), (0.3, 0.5)], seconds=1.0, direct=0)
        with pytest.raises(ValueError, match=r"last non-zero sample at 0\.3 s"):
            ears(left, right, limits=None, onset_time_s=0.5)

    @pytest.mark.parametrize("name", list(COUNTED))
    def test_the_advisory_names_it_and_a_start_given_raises_none(
        self, name: str
    ) -> None:
        omni = TestOnsetInNoise.record()
        keywords: dict[str, Any] = (
            {} if name == "stage_support" else {"limits": (1000.0, 4000.0)}
        )
        # The lateral fraction is measured twice, once in each weighting.
        calls = 2 if name == "early_lateral_energy_fraction" else 1
        with pytest.warns(room.AuditoriumWarning) as caught:
            COUNTED[name](omni, 0.5 * omni, **keywords)
        said = [str(warning.message) for warning in caught]
        starts = [text for text in said if text.startswith("The start of the")]
        assert len(starts) == calls
        assert all(
            text.endswith("counted from that start: pass onset_time_s.")
            for text in starts
        )
        # The record falls 32 dB to its noise, which the strength says with
        # the start found and with the start given; nothing else is said.
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            COUNTED[name](omni, 0.5 * omni, onset_time_s=0.5, **keywords)
        said = [str(warning.message) for warning in caught]
        assert len(said) == (1 if name == "sound_strength" else 0), said
        assert all("has a band that decays less than 30 dB" in text for text in said)

    def test_the_reference_keeps_the_start_found_on_it(self) -> None:
        # onset_time_s is the start of 'ir'. The free-field record, whose only
        # arrival comes at 2 ms, is timed by itself, and its level from the
        # start the caller gives goes in as reference_level.
        reference = train([(0.002, 1.0)], seconds=0.5, direct=0)
        level = room.sound_pressure_exposure_level(reference, FS, limits=None)
        by_record = room.sound_strength(
            OMNI, reference, FS, limits=None, onset_time_s=0.5
        )
        by_level = room.sound_strength(
            OMNI, fs=FS, reference_level=level, limits=None, onset_time_s=0.5
        )
        np.testing.assert_array_equal(by_record.strength, by_level.strength)
        # 1 + 0.25 + 0.09 over the one arrival of 1.
        assert by_record.strength[0] == pytest.approx(10.0 * math.log10(1.34), abs=1e-9)
        given = room.sound_pressure_exposure_level(
            reference, FS, limits=None, onset_time_s=0.002
        )
        assert given == pytest.approx(level, abs=0.0)
        late = room.late_lateral_sound_level(
            OMNI, LATERAL, reference, FS, limits=None, onset_time_s=0.5
        )
        assert late.levels[0] == pytest.approx(10.0 * math.log10(0.09), abs=1e-9)

    @pytest.mark.parametrize(
        "bands",
        [
            {"limits": (63.0, 2000.0)},
            {"limits": (500.0, 1000.0), "fraction": 3},
            {"limits": None},
        ],
    )
    def test_a_reference_level_is_read_in_the_bands_of_the_call(
        self, bands: dict[str, Any]
    ) -> None:
        # The level of a free-field record from a given start, in the bands
        # of the call it goes into, is the one the call reads of the record.
        reference = train([(0.01, 1.0)], seconds=1.0, direct=0)
        level = room.sound_pressure_exposure_level(
            reference, FS, onset_time_s=0.01, **bands
        )
        np.testing.assert_array_equal(
            room.sound_strength(OMNI, fs=FS, reference_level=level, **bands).strength,
            room.sound_strength(OMNI, reference, FS, **bands).strength,
        )
        np.testing.assert_array_equal(
            room.late_lateral_sound_level(
                OMNI, LATERAL, fs=FS, reference_level=level, **bands
            ).levels,
            room.late_lateral_sound_level(OMNI, LATERAL, reference, FS, **bands).levels,
        )

    def test_six_levels_of_other_octaves_are_taken_as_they_are(self) -> None:
        # Why the documentation asks for the limits of the call: six octaves
        # from 125 Hz fit a call of six from 63 Hz, each level an octave, and
        # 3 dB, too high, and no shape can tell. This is the hazard, pinned.
        reference = train([(0.01, 1.0)], seconds=1.0, direct=0)
        level = room.sound_pressure_exposure_level(reference, FS, onset_time_s=0.01)
        limits = (63.0, 2000.0)
        off = (
            room.sound_strength(
                OMNI, fs=FS, reference_level=level, limits=limits
            ).strength
            - room.sound_strength(OMNI, reference, FS, limits=limits).strength
        )
        assert off == pytest.approx(-3.0, abs=0.05)

    def test_only_a_reference_record_is_held_against_its_noise(self) -> None:
        # A level carries no noise to look at: the same buried reference, with
        # the same strength, is named as a record and not as its own level.
        rng = np.random.default_rng(1)
        reference = 0.01 * rng.standard_normal(FS)
        reference[FS // 10] += 1.0
        limits = (1000.0, 4000.0)
        onset = _decay.broadband_onset(reference, FS).index / FS
        with pytest.warns(
            room.AuditoriumWarning, match="'reference_ir' has a band that stands"
        ):
            by_record = room.sound_strength(OMNI, reference, FS, limits=limits)
        # No advisory here: a stray one fails the test.
        level = room.sound_pressure_exposure_level(
            reference, FS, limits=limits, onset_time_s=onset
        )
        by_level = room.sound_strength(
            OMNI, fs=FS, reference_level=level, limits=limits
        )
        np.testing.assert_array_equal(by_record.strength, by_level.strength)

    @pytest.mark.parametrize("name", ["sound_strength", "late_lateral_sound_level"])
    def test_the_advisory_of_the_reference_names_its_own_way(self, name: str) -> None:
        omni, reference = OMNI, TestOnsetInNoise.record()
        records = (omni,) if name == "sound_strength" else (omni, LATERAL)
        measure = getattr(room, name)
        with (
            pytest.warns(
                room.AuditoriumWarning, match="'reference_ir' has a band that stands"
            ),
            pytest.warns(room.AuditoriumWarning, match=TestOnsetInNoise.REFERENCE),
        ):
            measure(*records, reference, FS, limits=(1000.0, 4000.0), onset_time_s=0.5)

    @pytest.mark.parametrize("name", list(COUNTED))
    def test_it_is_taken_by_keyword_only(self, name: str) -> None:
        measure = getattr(room, name)
        parameter = inspect.signature(measure).parameters["onset_time_s"]
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
        assert parameter.default is None
        with pytest.raises(TypeError, match="positional argument"):
            measure(OMNI, LATERAL, LATERAL, FS, 0.5)


class TestEarlyLateralFraction:
    """Equations (A.14) and (A.15): 5 ms to 80 ms over 0 ms to 80 ms."""

    @pytest.mark.parametrize(
        ("weighting", "expected"), [("squared", 0.05), ("cosine", 0.10)]
    )
    def test_one_lateral_reflection_closes_in_every_octave(
        self, weighting: str, expected: float
    ) -> None:
        # Direct sound of 1 from the front and a reflection of 0.5 at 60 ms
        # from 60 degrees: the figure-of-eight microphone hears 0.25 of it.
        # J_LF = 0.25^2 / (1 + 0.5^2) = 0.05 and J_LFC = 0.25 * 0.5 / 1.25 =
        # 0.10. The lateral microphone also carries 3 at 3 ms and 3 at 90 ms,
        # outside the window, which count for nothing. Measured from 250 Hz
        # to 4 kHz: within 2.0e-5 and 4.0e-5. Filtered before windowing the
        # 250 Hz octave reads 6.1 and 0.97.
        omni = train([(0.0, 1.0), (0.060, 0.5), (0.090, 3.0)])
        lateral = train([(0.003, 3.0), (0.060, 0.25), (0.090, 3.0)])
        result = room.early_lateral_energy_fraction(
            omni, lateral, FS, weighting=weighting, limits=(250.0, 4000.0)
        )
        assert result.energy_fraction == pytest.approx(expected, abs=1e-4)

    def test_the_low_octaves_of_a_decay_meet_its_closed_form(self) -> None:
        # Forty pairs of independent decays, the lateral one at half the
        # amplitude, the omnidirectional one with a direct sound of the
        # energy of its first 80 ms. J_LF = 0.25 R(5 ms, 80 ms) /
        # (2 R(0, 80 ms)) = 0.1142 in expectation. Measured mean error at
        # 250 Hz, 500 Hz and 1 kHz: +0.014, +0.005 and -0.001 (deviation of
        # one draw 0.042, 0.025 and 0.020).
        direct_energy = energy_between(0.0, 0.080)
        shape = np.sqrt(envelope() / FS)
        fractions = []
        for draw in range(40):
            rng = np.random.default_rng(13 * draw + 2)
            omni = rng.standard_normal(shape.size) * shape
            lateral = 0.5 * rng.standard_normal(shape.size) * shape
            omni[0] += math.sqrt(direct_energy)
            result = room.early_lateral_energy_fraction(
                after_silence(omni), after_silence(lateral), FS, limits=(250.0, 1000.0)
            )
            fractions.append(result.energy_fraction)
        expected = 0.25 * energy_between(0.005, 0.080) / (2.0 * direct_energy)
        error = np.mean(fractions, axis=0) - expected
        assert abs(error[0]) < 0.03
        assert np.max(np.abs(error[1:])) < 0.015

    def test_the_noise_of_both_windows_is_taken_out_of_the_squared_fraction(
        self,
    ) -> None:
        # Twelve pairs of decays behind a direct sound, with stationary noise
        # 50 dB under it in both microphones, against the same pairs without
        # it. In the 2 kHz and 4 kHz octaves both responses are seen to meet
        # their noise in 11 and 12 of the pairs, and the noise power of each
        # is taken from its window: the mean of J_LF is +0.0010 and +0.0004
        # off, where with the noise left in it reads +0.0047 and +0.0044.
        shape = np.sqrt(envelope(1.2, 1.5))
        shifts = []
        for seed in range(12):
            rng = np.random.default_rng(seed)
            omni = 0.05 * rng.standard_normal(shape.size) * shape
            omni[0] = 1.0
            lateral = 0.025 * rng.standard_normal(shape.size) * shape
            lateral[:240] = 0.0
            omni, lateral = after_silence(omni), after_silence(lateral)
            clean = room.early_lateral_energy_fraction(
                omni, lateral, FS, limits=(2000.0, 4000.0)
            )
            gain = 10.0 ** (-50.0 / 20.0)
            noisy = room.early_lateral_energy_fraction(
                omni + gain * rng.standard_normal(omni.size),
                lateral + gain * rng.standard_normal(lateral.size),
                FS,
                limits=(2000.0, 4000.0),
            )
            shifts.append(noisy.energy_fraction - clean.energy_fraction)
        assert np.mean(shifts, axis=0) == pytest.approx(0.0, abs=0.002)


class TestImpulseLevel:
    """Equation (A.2) in bands: what a band keeps of the reference arrival."""

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_a_unit_impulse_has_the_energy_of_the_noise_bandwidth(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # A band-pass Butterworth of order n between 3 dB edges B apart has
        # the noise bandwidth B (pi / 2n) / sin(pi / 2n), and a unit sample
        # has the energy density 1 / fs^2 on both sides of the spectrum: the
        # band keeps 2 B' / fs^2. Measured: within 0.0003 dB up to 1 kHz,
        # 0.0012 dB at 2 kHz and 0.0046 dB at 4 kHz in octaves (the top
        # bands bend towards half the sample rate), 0.0008 dB in thirds.
        # Filtered as recorded, with no silence behind it for the filter to
        # ring into, the 63 Hz third of this record reads 0.82 dB high once
        # its tail is extrapolated.
        reference = train([(0.0, 1.0)], seconds=0.3)
        levels = np.asarray(
            room.sound_pressure_exposure_level(
                reference, FS, limits=limits, fraction=fraction
            )
        )
        centres = room.sound_strength(
            reference, reference, FS, limits=limits, fraction=fraction
        ).frequencies
        assert centres is not None
        step = 10.0 ** (0.3 / (2 * fraction))
        width = centres * (step - 1.0 / step)
        order = 6
        noise_width = width * (math.pi / (2 * order)) / math.sin(math.pi / (2 * order))
        expected = 10.0 * np.log10(2.0 * noise_width / (FS**2 * P0**2))
        assert levels == pytest.approx(expected, abs=0.01 if fraction == 1 else 0.002)

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_the_length_of_the_record_does_not_change_it(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # The same arrival in a record of 0.5 ms, of 6 ms and of 300 ms: the
        # band has all of it each time, because the filter rings into
        # silence added behind the record and not into nothing. Measured:
        # 5.3e-15 dB. Filtered as recorded, the 6 ms record is 43 dB short
        # in the 63 Hz octave and 95 dB short in the 50 Hz third.
        levels = [
            np.asarray(
                room.sound_pressure_exposure_level(
                    train([(0.0, 1.0)], seconds=seconds, direct=direct),
                    FS,
                    limits=limits,
                    fraction=fraction,
                )
            )
            for seconds, direct in ((0.0005, 5), (0.006, 24), (0.3, DIRECT))
        ]
        assert levels[0] == pytest.approx(levels[2], abs=1e-9)
        assert levels[1] == pytest.approx(levels[2], abs=1e-9)


def noisy_reference(seconds: float, noise_db: float, seed: int) -> np.ndarray:
    """A three-sample arrival after 20 ms, in noise ``noise_db`` under its peak."""
    samples = round(seconds * FS)
    noise = np.random.default_rng(seed).standard_normal(samples)
    return arrival(seconds) + noise * 10.0 ** (-noise_db / 20.0)


def arrival(seconds: float) -> np.ndarray:
    """The arrival of :func:`noisy_reference` alone, in digital silence."""
    x = np.zeros(round(seconds * FS))
    x[960:963] = [0.5, 1.0, -0.3]
    return x


class TestReferenceInNoise:
    """Equation (A.2) on a free-field reference that noise runs through.

    The truth is the level of the arrival alone, which a record of digital
    silence gives exactly. With the noise 45 dB under the peak of the
    broadband record, the 125 Hz and 250 Hz octaves of the arrival stand
    22 dB and 24 dB over their noise: too little for a decay to be found,
    so nothing can be truncated.
    """

    LIMITS = (125.0, 250.0)

    def test_a_band_its_noise_buries_is_named(self) -> None:
        # The reference decides G and L_J in every band, so a band of it
        # that the noise buries is reported whatever the room response is.
        room_ir = after_silence(
            np.random.default_rng(3).standard_normal(3 * FS) * np.sqrt(envelope(1.0))
        )
        reference = noisy_reference(0.5, 45.0, 1)
        with pytest.warns(
            room.AuditoriumWarning,
            match="'reference_ir' has a band that stands less than 30 dB above",
        ):
            room.sound_strength(room_ir, reference, FS, limits=self.LIMITS)
        with pytest.warns(
            room.AuditoriumWarning,
            match="'reference_ir' has a band that stands less than 30 dB above",
        ):
            room.late_lateral_sound_level(
                room_ir, 0.5 * room_ir, reference, FS, limits=self.LIMITS
            )

    @pytest.mark.parametrize("seconds", [0.5, 2.0])
    def test_the_noise_of_a_buried_band_is_taken_from_its_level(
        self, seconds: float
    ) -> None:
        # Sixteen records with the noise 45 dB down. Integrated whole, each
        # band holds the noise of the whole record: +1.7 dB in both bands in
        # 0.5 s and +4.9 dB and +4.8 dB in 2 s. With the noise power taken
        # from every sample, the energy mean is +0.16 dB and -0.00 dB off in
        # 0.5 s and +0.25 dB and +0.02 dB in 2 s. One record scatters about
        # it with a standard deviation of 0.6 dB to 1.8 dB and by up to
        # 4.4 dB, which is what the warning says.
        truth = np.asarray(
            room.sound_pressure_exposure_level(arrival(0.5), FS, limits=self.LIMITS)
        )
        levels = np.array(
            [
                room.sound_pressure_exposure_level(
                    noisy_reference(seconds, 45.0, seed), FS, limits=self.LIMITS
                )
                for seed in range(16)
            ]
        )
        assert energy_mean(levels) == pytest.approx(truth, abs=0.5)

    def test_a_reference_30_db_over_its_noise_does_not_follow_its_length(
        self,
    ) -> None:
        # With the noise 55 dB down the two bands stand 32 dB and 34 dB over
        # it, a decay is found and the integral is truncated: records of
        # 0.5 s and of 2 s agree within 0.018 dB over sixteen draws, each is
        # within 0.35 dB of the arrival alone, and nothing is reported.
        truth = np.asarray(
            room.sound_pressure_exposure_level(arrival(0.5), FS, limits=self.LIMITS)
        )
        room_ir = arrival(0.5)
        for seed in range(16):
            short, long = (
                room.sound_strength(
                    room_ir,
                    noisy_reference(seconds, 55.0, seed),
                    FS,
                    limits=self.LIMITS,
                ).reference_level
                for seconds in (0.5, 2.0)
            )
            assert short == pytest.approx(long, abs=0.04)
            assert short == pytest.approx(truth, abs=0.7)


@pytest.fixture(scope="module")
def decays() -> tuple[np.ndarray, np.ndarray]:
    """G and L_J of twenty pairs of decays against a unit impulse, in octaves.

    The omnidirectional response is noise under the ensemble's envelope and
    the lateral one independent noise at half the amplitude.
    """
    shape = np.sqrt(envelope())
    reference = train([(0.0, 1.0)], seconds=0.3)
    level = room.sound_pressure_exposure_level(reference, FS, limits=OCTAVES[0])
    strengths, lateral_levels = [], []
    for draw in range(20):
        rng = np.random.default_rng(17 * draw + 4)
        omni = after_silence(rng.standard_normal(shape.size) * shape)
        lateral = after_silence(0.5 * rng.standard_normal(shape.size) * shape)
        strengths.append(
            room.sound_strength(
                omni, fs=FS, reference_level=level, limits=OCTAVES[0]
            ).strength
        )
        lateral_levels.append(
            room.late_lateral_sound_level(
                omni, lateral, fs=FS, reference_level=level, limits=OCTAVES[0]
            ).levels
        )
    return np.array(strengths), np.array(lateral_levels)


class TestStrengthAndLateLateralLevel:
    """Equations (A.1) and (A.16): integrals that run to the end of the decay."""

    def test_the_strength_of_a_decay_is_the_sum_of_its_envelope(
        self, decays: tuple[np.ndarray, np.ndarray]
    ) -> None:
        # Against a unit impulse the expected energy ratio is the sum of the
        # envelope, in every band: 37.17 dB. Measured error of the energy
        # mean of twenty draws, 63 Hz to 4 kHz: -0.11, -0.31, -0.36, -0.10,
        # -0.05, -0.05 and +0.01 dB (deviation of one draw 1.3 dB at 63 Hz,
        # 0.15 dB at 4 kHz).
        strengths, _ = decays
        expected = 10.0 * math.log10(float(np.sum(envelope())))
        assert energy_mean(strengths) == pytest.approx(expected, abs=0.7)

    def test_the_late_lateral_level_is_the_envelope_from_80_ms(
        self, decays: tuple[np.ndarray, np.ndarray]
    ) -> None:
        # L_J is the lateral energy from 80 ms on over that of the unit
        # impulse: a quarter of the envelope's sum from 80 ms, 27.95 dB.
        # Measured error of the energy mean, 63 Hz to 4 kHz: -0.10, -0.09,
        # +0.08, -0.08, +0.02, -0.09 and +0.04 dB. A band filtered first and
        # cut at 80 ms afterwards reads +0.81 dB at 63 Hz and +0.26 dB at
        # 250 Hz on the same draws: its filter brings early energy past the
        # limit.
        _, lateral_levels = decays
        late = float(np.sum(envelope()[round(0.080 * FS) :]))
        expected = 10.0 * math.log10(0.25 * late)
        assert energy_mean(lateral_levels) == pytest.approx(expected, abs=0.2)

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_a_lateral_arrival_after_80_ms_is_read_whole(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # One lateral arrival of 0.25 at 120 ms against a unit impulse:
        # L_J = 20 lg 0.25 in every band. Measured: 5.3e-15 dB.
        omni = train([(0.0, 1.0), (0.070, 4.0)])
        lateral = train([(0.120, 0.25)])
        reference = train([(0.0, 1.0)], seconds=0.3)
        result = room.late_lateral_sound_level(
            omni, lateral, reference, FS, limits=limits, fraction=fraction
        )
        assert result.levels == pytest.approx(20.0 * math.log10(0.25), abs=1e-9)

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_a_lateral_arrival_before_80_ms_leaves_no_late_energy(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # A lateral arrival of 4 at 70 ms and nothing after it: no band has
        # late energy, the 50 Hz third included, whose filter would carry
        # the arrival well past 80 ms if it were filtered before the cut.
        omni = train([(0.0, 1.0)])
        lateral = train([(0.070, 4.0)])
        reference = train([(0.0, 1.0)], seconds=0.3)
        result = room.late_lateral_sound_level(
            omni, lateral, reference, FS, limits=limits, fraction=fraction
        )
        assert np.all(np.isneginf(result.levels))

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_lateral_arrivals_on_both_sides_of_80_ms_count_the_late_one_only(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # Lateral arrivals of 1 at 70 ms and of 0.5 at 120 ms against a unit
        # impulse: L_J = 20 lg 0.5 in every band. Measured: 6.2e-15 dB. The
        # record holds two arrivals and digital silence, so it has no noise
        # and no decay: a line fitted through the two, and a tail continued
        # along it, read the 2 kHz octave 20.3 dB high.
        omni = train([(0.0, 1.0), (0.050, 0.5)])
        lateral = train([(0.070, 1.0), (0.120, 0.5)])
        reference = train([(0.0, 1.0)], seconds=0.3)
        result = room.late_lateral_sound_level(
            omni, lateral, reference, FS, limits=limits, fraction=fraction
        )
        assert result.levels == pytest.approx(20.0 * math.log10(0.5), abs=1e-9)


def burst(milliseconds: float) -> np.ndarray:
    """A loudspeaker's own response: noise that falls 43 dB over its length.

    The same burst on every call, so that a room response made of arrivals
    of it and a reference made of one share the waveform.
    """
    samples = round(milliseconds * 1e-3 * FS)
    noise = np.random.default_rng(5).standard_normal(samples)
    return np.asarray(noise * np.exp(-5.0 * np.arange(samples) / samples))


class TestResponsesOfAFewArrivals:
    """Equation (A.1) on a record with no noise in it and no decay to fit."""

    @pytest.mark.parametrize(
        ("limits", "fraction", "tolerance"),
        [((500.0, 4000.0), 1, 0.003), ((1250.0, 5000.0), 3, 0.003)],
        ids=BAND_SET_IDS,
    )
    def test_the_strength_of_three_arrivals_is_the_sum_of_their_energies(
        self, limits: tuple[float, float], fraction: int, tolerance: float
    ) -> None:
        # 1, 0.5 at 30 ms and 0.5 at 100 ms against a unit impulse:
        # G = 10 lg 1.5 = 1.76 dB where the band filter has rung down in
        # 30 ms. Measured: 0.0014 dB in the 500 Hz octave and 0.0015 dB in
        # the 1.25 kHz third, 0.00001 dB above them. A tail continued past
        # the last arrival read the 500 Hz octave 6.6 dB high.
        room_ir = train([(0.0, 1.0), (0.030, 0.5), (0.100, 0.5)])
        reference = train([(0.0, 1.0)], seconds=0.3)
        result = room.sound_strength(
            room_ir, reference, FS, limits=limits, fraction=fraction
        )
        assert result.strength == pytest.approx(10.0 * math.log10(1.5), abs=tolerance)

    @pytest.mark.parametrize(
        ("limits", "fraction", "tolerance"),
        [((125.0, 4000.0), 1, 0.003), ((400.0, 5000.0), 3, 0.001)],
        ids=BAND_SET_IDS,
    )
    def test_a_record_that_ends_on_its_last_arrival_is_read_whole(
        self, limits: tuple[float, float], fraction: int, tolerance: float
    ) -> None:
        # 1, 0.5 at 100 ms and 0.25 at 300 ms, and the record stops on the
        # third arrival: G = 10 lg 1.3125 all the same, since the band filter
        # rings into silence added behind the record. Measured: 0.0014 dB in
        # the 125 Hz octave, 0.0004 dB in the 400 Hz third, less above.
        # Filtered as recorded, the last arrival is lost and every band reads
        # 0.21 dB low.
        room_ir = train([(0.0, 1.0), (0.100, 0.5), (0.300, 0.25)])
        room_ir = room_ir[: DIRECT + round(0.300 * FS) + 1]
        reference = train([(0.0, 1.0)], seconds=0.3)
        result = room.sound_strength(
            room_ir, reference, FS, limits=limits, fraction=fraction
        )
        expected = 10.0 * math.log10(1.3125)
        assert result.strength == pytest.approx(expected, abs=tolerance)

    @pytest.mark.parametrize(
        ("milliseconds", "limits", "fraction", "tolerance"),
        [
            (3.0, (125.0, 4000.0), 1, 5e-5),
            (3.0, (400.0, 5000.0), 3, 5e-6),
            (30.0, (125.0, 4000.0), 1, 0.012),
            (30.0, (400.0, 5000.0), 3, 5e-6),
        ],
        ids=["3 ms, octaves", "3 ms, thirds", "30 ms, octaves", "30 ms, thirds"],
    )
    def test_arrivals_of_a_loudspeaker_response_add_their_energies(
        self,
        milliseconds: float,
        limits: tuple[float, float],
        fraction: int,
        tolerance: float,
    ) -> None:
        # Each arrival is the loudspeaker's own response, a burst of 3 ms or
        # of 30 ms, at 1, at 0.5 after 200 ms and at 0.25 after 500 ms, and
        # the reference is that burst alone: G = 10 lg 1.3125. The last tenth
        # of the record with the 3 ms burst is digital silence up to its last
        # arrival. That of the 30 ms burst lies inside the burst, which then
        # passes for a noise floor that the silence around the bursts
        # refutes: taken for one, the 500 Hz octave reads 1.39 dB low and the
        # 1.6 kHz third 1.30 dB low. Measured: 0.00002 dB and 0.000001 dB
        # with the 3 ms burst; 0.0057 dB in the 1 kHz octave with the 30 ms
        # one, whose own decay is cut where it meets its end, and
        # 0.000003 dB in thirds.
        arrivals = [(0.0, 1.0), (0.200, 0.5), (0.500, 0.25)]
        room_ir = np.convolve(train(arrivals), burst(milliseconds))[: 2 * FS]
        reference = np.convolve(train([(0.0, 1.0)], seconds=0.5), burst(milliseconds))
        result = room.sound_strength(
            room_ir, reference, FS, limits=limits, fraction=fraction
        )
        expected = 10.0 * math.log10(1.3125)
        assert result.strength == pytest.approx(expected, abs=tolerance)


class TestInterauralCorrelation:
    """Equations (B.1) and (B.2) in bands, for the three windows of B.4."""

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_identical_ears_correlate_fully(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # The same decay at both ears, whole (0.5 s of decay time in a
        # record of 1 s): the coefficient is 1 at no lag. Measured: exactly
        # 1 in every band.
        rng = np.random.default_rng(31)
        shape = np.sqrt(envelope(0.5, 1.0))
        ear = after_silence(rng.standard_normal(shape.size) * shape)
        result = room.interaural_cross_correlation(
            ear, ear, FS, limits=limits, fraction=fraction
        )
        assert result.coefficient == pytest.approx(1.0, abs=1e-12)
        assert result.delay == pytest.approx(0.0, abs=1e-12)

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_an_ear_half_a_millisecond_late_correlates_fully_at_that_lag(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # The right ear is the left one 0.5 ms later, inside the 1 ms of
        # lag (B.2) searches: the maximum is 1 and sits at 0.5 ms. Measured:
        # within 2.4e-13 of 1, the lag exact.
        rng = np.random.default_rng(31)
        shape = np.sqrt(envelope(0.5, 1.0))
        left = after_silence(rng.standard_normal(shape.size) * shape)
        shift = round(0.0005 * FS)
        right = np.concatenate([np.zeros(shift), left])[: left.size]
        result = room.interaural_cross_correlation(
            left, right, FS, limits=limits, fraction=fraction
        )
        assert result.coefficient == pytest.approx(1.0, abs=1e-9)
        assert result.delay == pytest.approx(0.0005, abs=1e-12)

    @pytest.mark.parametrize(("limits", "fraction"), BAND_SETS, ids=BAND_SET_IDS)
    def test_a_closed_window_cannot_take_the_coefficient_past_one(
        self, limits: tuple[float, float], fraction: int
    ) -> None:
        # The same pair in the early window. Both ears are cut to the same
        # 80 ms, so the right one lacks the last 0.5 ms the left one holds:
        # the coefficient falls short of 1 by that and cannot pass it, since
        # the energies under the root are those of the two signals that are
        # multiplied. Measured: from 0.99960 to 0.99993. A window laid over
        # filtered responses reads 1.04, 1.07 and 1.05 in the 50, 63 and
        # 80 Hz thirds.
        rng = np.random.default_rng(31)
        shape = np.sqrt(envelope(0.5, 1.0))
        left = after_silence(rng.standard_normal(shape.size) * shape)
        shift = round(0.0005 * FS)
        right = np.concatenate([np.zeros(shift), left])[: left.size]
        result = room.interaural_cross_correlation(
            left, right, FS, window=(0.0, 0.08), limits=limits, fraction=fraction
        )
        assert np.max(result.coefficient) <= 1.0
        assert np.min(result.coefficient) > 0.999
        # A sample either side in three of the thirds, whose maximum is flat.
        assert result.delay == pytest.approx(0.0005, abs=1.01 / FS)

    @pytest.mark.parametrize(
        ("window", "expected"),
        [((0.0, 0.08), 0.6), ((0.08, None), 1.0), ((0.0, None), 1.0 / 3.0)],
        ids=["early", "late", "whole"],
    )
    def test_each_window_holds_its_own_arrivals(
        self, window: tuple[float, float | None], expected: float
    ) -> None:
        # Both ears hear a direct sound of 1 and an arrival of 1 at 200 ms;
        # at 78 ms the left ear hears 2 and the right ear -2. Early window:
        # |1 - 4| / 5 = 0.6. Late window: 1. Whole response: |1 - 4 + 1| / 6
        # = 1/3. Measured from 125 Hz to 4 kHz: within 3.9e-8, 0 and 2.2e-6.
        # Filtered before windowing, the 125 Hz octave reads 1.00 early and
        # 0.60 late: the arrival at 78 ms is heard on both sides of 80 ms.
        left = train([(0.0, 1.0), (0.078, 2.0), (0.200, 1.0)])
        right = train([(0.0, 1.0), (0.078, -2.0), (0.200, 1.0)])
        result = room.interaural_cross_correlation(
            left, right, FS, window=window, limits=(125.0, 4000.0)
        )
        assert result.coefficient == pytest.approx(expected, abs=1e-5)

    def test_independent_noises_do_not_correlate(self) -> None:
        # Ten pairs of independent decays of 2 s in the 1 kHz octave: the
        # coefficient is what chance leaves in a band 707 Hz wide. Measured:
        # between 0.05 and 0.12.
        shape = np.sqrt(envelope(2.0, 4.0))
        coefficients = []
        for pair in range(10):
            left, right = (
                after_silence(
                    np.random.default_rng(seed).standard_normal(shape.size) * shape
                )
                for seed in (100 + 2 * pair, 101 + 2 * pair)
            )
            result = room.interaural_cross_correlation(
                left, right, FS, limits=(990.0, 1010.0)
            )
            coefficients.append(float(result.coefficient[0]))
        assert max(coefficients) < 0.3
