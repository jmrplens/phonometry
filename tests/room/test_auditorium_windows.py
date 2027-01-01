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
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay, auditorium
from phonometry.room._shared import BandBank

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


#: The Nikolauskapelle response committed beside the tests, its direct sound,
#: and where the records below cut it: 0.51 s after it, before its decay has
#: met any noise.
NIKOLAUSKAPELLE = (
    Path(__file__).parent.parent
    / "data"
    / "audio"
    / "nikolauskapelle"
    / "s1_do_r1_w.npz"
)
CHAPEL_DIRECT, CHAPEL_HELD = 361, 24323

#: White noise in those records, 46 dB under the direct sound.
CHAPEL_NOISE_RMS = 0.005038248

#: What the advisory of a band read whole says of it.
READ_WHOLE = "taken for the band's own sound and not for background noise"

#: A low sample rate, for records whose length counts in tenths of a second.
LOW_FS = 16000


def cut_chapel(seed: int, before_s: float, held: int = CHAPEL_HELD) -> np.ndarray:
    """The chapel cut after its direct sound, ``before_s`` of noise ahead.

    :param held: Samples kept from its direct sound on, 0.51 s of them.
    """
    with np.load(NIKOLAUSKAPELLE) as data:
        response = np.ascontiguousarray(data["w"], dtype=np.float64)
    ahead = round(before_s * FS)
    record = CHAPEL_NOISE_RMS * np.random.default_rng(seed).standard_normal(
        ahead + response.size
    )
    record[ahead:] += response
    return record[: ahead + CHAPEL_DIRECT + held]


def told(
    x: np.ndarray, fs: float, limits: tuple[float, float], fraction: int = 1
) -> tuple[np.ndarray, list[str]]:
    """The exposure levels of ``x``, and what is said of the bands it names."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        levels = room.sound_pressure_exposure_level(
            x, fs, limits=limits, fraction=fraction
        )
    return np.asarray(levels), [
        text for text in (str(warning.message) for warning in caught) if " band" in text
    ]


def click(seconds: float, at_s: float) -> np.ndarray:
    """Three samples of direct sound in digital silence, at the low sample rate."""
    x = np.zeros(round(seconds * LOW_FS))
    start = round(at_s * LOW_FS)
    x[start : start + 3] = [0.5, 1.0, -0.3]
    return x


def low_noise_under_a_decay(
    seed: int,
    grows: Callable[[np.ndarray], np.ndarray],
    *,
    over_db: float,
    decay_s: float = 0.4,
    before_s: float = 0.2,
) -> tuple[np.ndarray, np.ndarray]:
    """A decay over a white floor 45 dB down, and a low noise that comes up.

    :param grows: The amplitude of the low noise against the share of the
        record gone by, from 0 to 1.
    :return: The decay alone, with silence after it, and the record.
    """
    rng = np.random.default_rng(seed)
    start = round(before_s * LOW_FS)
    size = start + round(1.6 * LOW_FS)
    clean = np.zeros(size)
    clean[start] = 1.0
    t = np.arange(size - start) / LOW_FS
    clean[start:] += (
        0.1 * rng.standard_normal(t.size) * np.exp(-0.5 * A60 * t / decay_s)
    )
    x = clean + 10.0 ** (-45.0 / 20.0) * rng.standard_normal(size)
    low = signal.butter(4, [80.0, 400.0], "bandpass", fs=LOW_FS, output="sos")
    x += (
        10.0 ** ((over_db - 45.0) / 20.0)
        * grows(np.arange(size) / size)
        * signal.sosfilt(low, rng.standard_normal(size))
    )
    return np.concatenate([clean, np.zeros(LOW_FS // 2)]), x


#: How far the noise before the direct sound lies under the noise after it in
#: the records whose pre-roll was cleaned, or whose noise starts with the
#: source: less than the 10 dB over which the whole record would show it.
QUIETER_BEFORE_DB = 8.0


def arrival_over_louder_noise(
    rng: np.random.Generator,
    seconds: float,
    *,
    decay_s: float = 0.0,
    under_db: float = 45.0,
) -> tuple[np.ndarray, np.ndarray]:
    """An arrival, and its decay if any, over noise that is quieter before it.

    Half a second of noise :data:`QUIETER_BEFORE_DB` quieter comes first.

    :return: The sound alone, to the end of its decay, and the record.
    """
    start = LOW_FS // 2
    size = start + round(seconds * LOW_FS)
    clean = click(0.5 + seconds + max(1.5 * decay_s, 0.5), 0.5)
    if decay_s > 0.0:
        t = np.arange(clean.size - start) / LOW_FS
        clean[start:] += (
            0.1 * rng.standard_normal(t.size) * np.exp(-0.5 * A60 * t / decay_s)
        )
    noise = 10.0 ** (-under_db / 20.0) * rng.standard_normal(size)
    noise[: start - 16] *= 10.0 ** (-QUIETER_BEFORE_DB / 20.0)
    return clean, clean[:size] + noise


class TestWhatABandEndsAt:
    """The level a band with no decay line ends at, asked before it is taken off.

    ISO 3382-1:2009, 5.3.3 takes the background off a band up to t1, and
    4.2.2.3 asks the record to hold "the final background level following
    the decay". A record that ends in its background says nothing of a band
    that does not. The level a band ends at is taken for a sound of its own
    where it is shown to stand over twice what the band holds before the
    direct sound, with 99 % confidence on the scatter of the two; the truth
    of each record here is the level of the same sound without its noise.
    """

    LIMITS = (125.0, 250.0)

    @pytest.mark.parametrize(
        ("seed", "expected"),
        [
            (0, (43.452, 40.740)),
            (1, (43.500, 40.723)),
            (2, (43.506, 40.620)),
            (3, (43.406, 40.669)),
        ],
    )
    def test_a_decay_cut_over_its_background_keeps_what_it_ends_at(
        self, seed: int, expected: tuple[float, float]
    ) -> None:
        # Cut 0.51 s after its direct sound, the chapel ends in the decay of
        # these two octaves, and too soon to draw a line through it. Taken
        # off every sample, that end read them 1.85 to 2.32 dB and 1.19 to
        # 1.40 dB low; with nothing taken off they lie 0.39 to 0.51 dB under
        # the whole response, which is the decay past the cut.
        with np.load(NIKOLAUSKAPELLE) as data:
            whole, _ = told(np.ascontiguousarray(data["w"]), FS, self.LIMITS)
        np.testing.assert_allclose(whole, (43.898, 41.130), atol=0.005)
        levels, advisories = told(cut_chapel(seed, 0.5), FS, self.LIMITS)
        np.testing.assert_allclose(levels, expected, atol=0.005)
        np.testing.assert_allclose(levels, whole, atol=0.6)
        (text,) = advisories
        assert text.startswith("The 125 Hz band of 'ir' shows no decay to fit")
        assert READ_WHOLE in text

    @pytest.mark.parametrize(
        ("seed", "held", "told_of"), [(2, CHAPEL_HELD, 0), (15, round(0.6 * FS), 1)]
    )
    def test_a_line_that_met_nothing_leaves_a_decay_what_it_ends_at(
        self, seed: int, held: int, told_of: int
    ) -> None:
        # The line of the 500 Hz octave comes out so flat that it meets nothing in a
        # record that ends in its background, and the octave is asked what it ends at
        # as one with no line. It decays to that end over the noise before the direct
        # sound and keeps its samples, 0.4 dB under the whole response, where it read
        # 4.8 dB high with the tail of that line. It is named where the level it ends
        # at, taken off, would move it by more than 1 dB.
        limits = (490.0, 510.0)
        with np.load(NIKOLAUSKAPELLE) as data:
            whole, _ = told(np.ascontiguousarray(data["w"]), FS, limits)
        levels, advisories = told(cut_chapel(seed, 0.5, held), FS, limits)
        np.testing.assert_allclose(levels, whole, atol=0.6)
        assert len(advisories) == told_of
        assert all(READ_WHOLE in text for text in advisories)

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "Known limit. A record that holds nothing before its direct sound "
            "has no background to ask a band against: what the 125 Hz octave "
            "of the cut chapel ends at is taken off every sample, and the "
            "octave reads 2.08 to 2.41 dB low, with nothing said. A background "
            "recorded apart and put in front of the record tells the band its level."
        ),
    )
    @pytest.mark.parametrize("seed", range(4))
    def test_a_decay_cut_with_nothing_before_it_keeps_what_it_ends_at(
        self, seed: int
    ) -> None:
        levels, _ = told(cut_chapel(seed, 0.0), FS, self.LIMITS)
        np.testing.assert_allclose(levels, (43.898, 41.130), atol=1.0)

    @pytest.mark.parametrize("seed", range(4))
    def test_a_background_recorded_apart_and_put_in_front_gives_it_back(
        self, seed: int
    ) -> None:
        # Half a second of another draw of the same noise, joined to the start of
        # the record that holds nothing before its direct sound. Without it the two
        # octaves read 2.1 to 2.4 dB and 1.4 to 1.7 dB under the whole response. The
        # 500 Hz octave, 4.0 to 4.5 dB low, and those over it do not move with it:
        # what they lost went with the cut.
        background = CHAPEL_NOISE_RMS * np.random.default_rng(
            1000 + seed
        ).standard_normal(round(0.5 * FS))
        record = np.concatenate([background, cut_chapel(seed, 0.0)])
        levels, _ = told(record, FS, self.LIMITS)
        np.testing.assert_allclose(levels, (43.898, 41.130), atol=0.6)

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "Known limit: a decay cut where it stands at the level of what the "
            "record holds before it is read with the line of its direct sound and "
            "its last tenth taken off as noise. Its bands end 5 to 18 dB over what "
            "each holds before the direct sound, and that says the level is not "
            "that background; not whether it is the decay going on or a louder "
            "background. A warning says how little the band decays."
        ),
    )
    @pytest.mark.parametrize("seed", range(4))
    @pytest.mark.parametrize("before_s", [0.0, 0.5])
    def test_a_decay_cut_at_the_level_of_its_background_keeps_its_clarity(
        self, before_s: float, seed: int
    ) -> None:
        # The 1 kHz octave of the cut chapel holds C80 2.13 to 2.42 dB in its own
        # samples (1.19 dB in the whole response) and reads 4.83 to 5.48 dB with
        # nothing before its direct sound, 5.16 to 7.68 dB with 0.5 s of noise.
        record = cut_chapel(seed, before_s)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.room_parameters(
                record, FS, limits=(990.0, 1010.0), fraction=1
            )
        assert all(item.category is room.RoomAcousticsWarning for item in caught)
        # The two windows are cut before the filter, 1 ms ahead of the arrival.
        bank = BandBank(FS, (990.0, 1010.0), 1)
        direct = round(before_s * FS) + CHAPEL_DIRECT
        limit, pad = direct + round(0.080 * FS), bank.pad(0)
        early, late = (
            float(np.sum(bank.filter(0, part, lead=pad, trail=pad) ** 2))
            for part in (record[direct - 48 : limit], record[limit:])
        )
        own = 10.0 * math.log10(early / late)
        assert own == pytest.approx(2.27, abs=0.2)
        np.testing.assert_allclose(result.c80, [own], atol=1.0)

    @pytest.mark.parametrize("before_s", [0.0, 0.5])
    def test_the_strength_of_a_cut_decay_names_the_lowest_band_cut_short(
        self, before_s: float
    ) -> None:
        # The exposure level of the same record says nothing of its range: it
        # reads whatever it is given, a free-field reference too.
        record, limits = cut_chapel(0, before_s), (125.0, 4000.0)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            room.sound_strength(
                record, fs=FS, reference_level=np.zeros(6), limits=limits
            )
        short = [
            text for text in map(str, (w.message for w in caught)) if "30 dB" in text
        ]
        assert len(short) == 1
        assert short[0].endswith(": the 125 Hz band, the lowest of 6 such bands.")
        _, advisories = told(record, FS, limits)
        assert not [text for text in advisories if "30 dB" in text]

    def test_a_band_of_stationary_noise_under_a_later_sound_is_still_buried(
        self,
    ) -> None:
        # The record sounds again above 1 kHz only, and both octaves end in
        # the noise they started in. The 20 ms before the sound hold 1.7 and
        # 3.5 degrees of freedom of it: there the 125 Hz octave lies 12.9 dB
        # under its own end by chance, more than the flat 10 dB that
        # room_parameters compares with. Taken for a sound of its own, that
        # end would leave the octave 4.3 dB high, at 38.31 dB.
        rng = np.random.default_rng([29, 20, 40, 15])
        clean = click(1.5, 0.02)
        x = clean.copy()
        again, length = round((0.02 + 0.7 * 1.48) * LOW_FS), round(0.02 * LOW_FS)
        high = signal.butter(4, 1000.0, "highpass", fs=LOW_FS, output="sos")
        x[again : again + length] += 10.0**-0.9 * signal.sosfilt(
            high, rng.standard_normal(length)
        )
        x += 10.0**-2.0 * rng.standard_normal(x.size)
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        np.testing.assert_allclose(levels, (33.486, 35.876), atol=0.005)
        np.testing.assert_allclose(
            levels, told(clean, LOW_FS, self.LIMITS)[0], atol=1.3
        )
        assert not advisories, advisories

    @pytest.mark.parametrize("over_db", [12.0, 18.0])
    @pytest.mark.parametrize("seed", range(4))
    def test_a_band_that_holds_no_more_than_it_ends_at_has_no_level(
        self, seed: int, over_db: float
    ) -> None:
        # A low noise comes up 1.0 s after the arrival, 12 or 18 dB over the
        # white one, and the broadband response does not show it: the record
        # reads as one decay. Both octaves are shown to end over what they
        # hold before the arrival, but less that end nothing is left of
        # them: read whole they would hold the low noise alone, 5 to 10 dB
        # over the arrival. They stay with no level.
        rng = np.random.default_rng([11, seed])
        x = click(1.8, 0.4) + 10.0**-2.25 * rng.standard_normal(round(1.8 * LOW_FS))
        low = signal.butter(4, [80.0, 400.0], "bandpass", fs=LOW_FS, output="sos")
        late = signal.sosfilt(low, rng.standard_normal(x.size))
        late[: round(1.4 * LOW_FS)] = 0.0
        x += 10.0 ** ((over_db - 45.0) / 20.0) * late
        for limits, fraction in ((self.LIMITS, 1), ((100.0, 315.0), 3)):
            levels, advisories = told(x, LOW_FS, limits, fraction)
            assert np.all(np.isnan(levels)), levels
            assert not advisories, advisories

    def test_a_band_is_read_whole_only_where_it_holds_more_than_it_ends_at(
        self,
    ) -> None:
        # The cut chapel with its increments set by hand: a band that falls by
        # 13 dB to its end keeps every sample, and one level to its end holds
        # nothing less it.
        fs = float(FS)
        response = auditorium._response(cut_chapel(0, 0.5), fs)
        bank = auditorium._bands(fs, self.LIMITS, 1)
        analysis = auditorium._band_decay(response, bank, 0)
        level = np.full(response.live.size, analysis.integration.noise)
        falling = level.copy()
        held = falling[response.onset.start :]
        held *= np.exp(np.linspace(2.85, -0.15, held.size))
        asked = (response, fs, bank, 0, analysis)
        assert auditorium._without_what_it_ends_at(*asked, falling) is None
        taken_off = auditorium._without_what_it_ends_at(*asked, level)
        assert taken_off is not None
        assert taken_off.buried
        # One that falls from the first half to the second and comes up again
        # at its end holds, in all, less than that end.
        tenth = held.size // 10
        shares = [0.0, 2.3, 2.3, 2.3, 2.3, 0.85, 0.85, 0.85, 0.85, 1.6]
        dipping = level.copy()
        dipping[response.onset.start :] *= np.repeat(
            np.divide(shares, 1.6), [tenth] * 9 + [held.size - 9 * tenth]
        )
        assert _decay.decays_to_its_end(dipping, fs, response.onset, analysis)
        taken_off = auditorium._without_what_it_ends_at(*asked, dipping)
        assert taken_off is not None
        assert taken_off.energy[0] <= 0.0

    def test_a_short_later_sound_a_buried_band_keeps_is_named(self) -> None:
        # Both octaves end in the noise they started in, and 50 ms of louder
        # noise 0.79 s after the arrival lies between: neither background
        # shows the band to end in it, so the 125 Hz octave keeps it, 5 dB
        # over the arrival alone, and the advisory says so. The 250 Hz octave
        # meets its noise before it and leaves it out.
        rng = np.random.default_rng([17, 0])
        clean = click(1.5, 0.4)
        x = clean.copy()
        again, length = round(1.2 * LOW_FS), round(0.05 * LOW_FS)
        x[again : again + length] += (
            3.0 * 10.0 ** (-35.0 / 20.0) * rng.standard_normal(length)
        )
        x += 10.0**-2.25 * rng.standard_normal(x.size)
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        np.testing.assert_allclose(levels, (39.073, 37.163), atol=0.005)
        (text,) = advisories
        assert text.startswith("'ir' sounds again 0.790 s after its direct sound")
        assert "The 125 Hz band was integrated past that sound" in text

    @pytest.mark.parametrize(("seed", "band"), [(26, 1), (28, 0)])
    def test_a_background_that_comes_up_is_not_a_sound_of_the_band(
        self, seed: int, band: int
    ) -> None:
        # A decay of 0.4 s over a floor 45 dB down, and a low noise 8 dB over
        # that floor from 60 % of the record on. The octave ends over what it
        # held before the arrival, but between the two it had fallen under
        # its end, which a decay cannot do. With that end taken off, the two
        # octaves read 0.81 and 0.87 dB low, within the 1 dB of the just
        # noticeable difference of G (Table A.1); read whole, for a sound of
        # their own, they would read 2.24 and 1.60 dB high.
        def step(share: np.ndarray) -> np.ndarray:
            return np.where(share > 0.6, 1.0, 0.0)

        clean, x = low_noise_under_a_decay(seed, step, over_db=8.0)
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        truth, _ = told(clean, LOW_FS, self.LIMITS)
        assert levels[band] == pytest.approx(truth[band], abs=1.0)
        assert not advisories, advisories

    def test_a_background_that_grows_through_the_record_is_taken_off(self) -> None:
        # It stands over what the band holds before the direct sound, but the
        # band is not shown to fall to it: read whole, for a sound of its own,
        # the 125 Hz octave would read 1.07 dB high.
        clean, x = low_noise_under_a_decay(
            15, np.square, over_db=9.0, decay_s=0.8, before_s=0.5
        )
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        truth, _ = told(clean, LOW_FS, self.LIMITS)
        assert levels[0] == pytest.approx(truth[0], abs=1.0)
        assert not advisories, advisories

    def test_a_reference_over_noise_louder_than_before_it_is_still_buried(
        self,
    ) -> None:
        # Four free-field references with 3 s of noise 45 dB down after the
        # arrival, 8 dB louder than before it. The noise stands over the
        # background before the arrival and keeps its level to the end. Read
        # whole for a sound of the band, it would leave the one-third
        # octaves of 200, 250 and 315 Hz 2.4 to 3.1 dB high in the mean of
        # the four, and G as much too low. Taken off, they scatter about the
        # arrival alone: 0.17 to 0.43 dB under it in the mean.
        gains = []
        for seed in range(4):
            rng = np.random.default_rng([23, seed])
            clean, reference = arrival_over_louder_noise(rng, 3.0)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                result = room.sound_strength(
                    clean, reference, LOW_FS, limits=(200.0, 315.0), fraction=3
                )
            gains.append(result.strength)
            assert not [w for w in caught if READ_WHOLE in str(w.message)]
        np.testing.assert_allclose(np.mean(gains, axis=0), 0.0, atol=0.5)

    @pytest.mark.parametrize(("seed", "band"), [(25, 2), (31, 0)])
    def test_a_later_sound_outside_the_band_does_not_shorten_it(
        self, seed: int, band: int
    ) -> None:
        # A decay of 0.3 s over noise 8 dB louder than before it, and 20 ms
        # of noise above 1 kHz 1.3 s after the direct sound: the one-third
        # octaves of 158 Hz and 100 Hz end in the noise they ended in before
        # that sound, louder only than what came before the direct one. Cut
        # there, they would read 1.9 dB and 4.3 dB high, and be said to end
        # in a later sound they do not hold.
        rng = np.random.default_rng([8, seed])
        clean, x = arrival_over_louder_noise(rng, 2.0, decay_s=0.3)
        again = round(1.8 * LOW_FS)
        high = signal.butter(4, 1000.0, "highpass", fs=LOW_FS, output="sos")
        x[again : again + 320] += 0.12 * signal.sosfilt(high, rng.standard_normal(320))
        levels, advisories = told(x, LOW_FS, (100.0, 315.0), 3)
        truth, _ = told(clean, LOW_FS, (100.0, 315.0), 3)
        assert levels[band] == pytest.approx(truth[band], abs=0.5)
        assert not advisories, advisories

    @pytest.mark.parametrize("seed", [5, 11])
    def test_a_band_of_a_record_with_no_one_decay_has_none_to_end_in(
        self, seed: int
    ) -> None:
        # An arrival and a white burst 0.45 s after it, over noise louder
        # than before them: the record reads as arrivals and not as one
        # decay. The burst leaves the first half of the band over the second,
        # as a decay would, and the noise it ends in is still noise.
        rng = np.random.default_rng([23, seed])
        _, x = arrival_over_louder_noise(rng, 1.0)
        again = round(0.95 * LOW_FS)
        x[again : again + 320] += 0.15 * rng.standard_normal(320)
        fs = float(LOW_FS)
        response = auditorium._response(x, fs)
        assert response.verdict.kind == "arrivals"
        bank = auditorium._bands(fs, self.LIMITS, 1)
        integral = auditorium._open_integral(response, fs, bank, 0)
        assert integral.buried
        assert integral.own_power <= 0.0

    def test_a_band_cut_before_a_later_sound_says_it_keeps_its_own_end(self) -> None:
        # A low decay of 6 s, still falling when a noise comes 0.8 s after
        # the direct sound. Both octaves are read up to that noise, and the
        # record cut there reads them whole: 0.6 dB under what the decay
        # holds to 1.3 s. Each is worth more than 1 dB, and each is said.
        rng = np.random.default_rng([3, 1])
        start, size = LOW_FS // 2, LOW_FS // 2 + round(1.3 * LOW_FS)
        t = np.arange(size - start) / LOW_FS
        low = signal.butter(4, [80.0, 400.0], "bandpass", fs=LOW_FS, output="sos")
        clean = click(size / LOW_FS, 0.5)
        clean[start : start + 3] = [1.0, 0.0, 0.0]
        clean[start:] += (
            0.05 * rng.standard_normal(t.size) * np.exp(-0.5 * A60 * t / 0.15)
        )
        clean[start:] += (
            0.06
            * signal.sosfilt(low, rng.standard_normal(t.size))
            * np.exp(-0.5 * A60 * t / 6.0)
        )
        x = clean + 10.0**-2.5 * rng.standard_normal(size)
        again = start + round(0.8 * LOW_FS)
        x[again : again + 4800] += 0.1 * rng.standard_normal(4800)
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        np.testing.assert_allclose(levels, (45.139, 48.898), atol=0.005)
        truth, _ = told(clean[: again - 288], LOW_FS, self.LIMITS)
        np.testing.assert_allclose(levels, truth, atol=0.1)
        left_out, own = advisories
        assert "the band ends in a later sound" in left_out
        assert READ_WHOLE in own
        assert "The 125 Hz band of 'ir'" in left_out
        assert "The 125 Hz band of 'ir'" in own

    @pytest.mark.xfail(
        strict=True,
        reason=(
            "Known limit. A decay that meets a background louder than the one "
            "before the direct sound, and is not shown to have gone flat "
            "there, passes for a decay to the end of the record: the 125 Hz "
            "octave is read whole, 2.42 dB high, where with its end taken off "
            "it read 0.66 dB high."
        ),
    )
    def test_a_decay_that_meets_a_louder_background_has_it_taken_off(self) -> None:
        rng = np.random.default_rng([23, 1])
        clean, x = arrival_over_louder_noise(rng, 0.8, decay_s=0.8, under_db=35.0)
        levels, _ = told(x, LOW_FS, self.LIMITS)
        truth, _ = told(clean, LOW_FS, self.LIMITS)
        assert levels[0] == pytest.approx(truth[0], abs=1.0)

    @pytest.mark.parametrize(
        ("seed", "expected"),
        [(0, (33.768, 36.992)), (1, (33.677, 36.824)), (2, (34.382, 37.109))],
    )
    def test_an_arrival_over_stationary_noise_is_still_buried(
        self, seed: int, expected: tuple[float, float]
    ) -> None:
        rng = np.random.default_rng([13, seed])
        x = click(1.5, 0.5)
        x += 10.0**-2.25 * rng.standard_normal(x.size)
        levels, advisories = told(x, LOW_FS, self.LIMITS)
        np.testing.assert_allclose(levels, expected, atol=0.005)
        assert not advisories, advisories


class TestShownOver:
    """The statistic that tells a sound at the end of a band from its background.

    The ratio of the mean powers of two stretches of one Gaussian noise
    follows the F distribution of their degrees of freedom. For 2 and 2 its
    quantile p is p / (1 - p), 99 at p = 0.99; for 10 and 10 the tables of
    the distribution print 4.85 at the 1 % point.
    """

    @pytest.mark.parametrize(
        ("dof", "quantile", "tolerance"), [(2.0, 99.0, 0.005), (10.0, 4.85, 0.005)]
    )
    def test_the_ratio_asked_is_twice_the_printed_quantile(
        self, dof: float, quantile: float, tolerance: float
    ) -> None:
        over, under = 2.0 * (quantile + tolerance), 2.0 * (quantile - tolerance)
        assert _decay.shown_over(3.0 * over, dof, 3.0, dof)
        assert not _decay.shown_over(3.0 * under, dof, 3.0, dof)

    def test_long_stretches_ask_little_over_twice(self) -> None:
        # 1.598 is the 99 % point for 100 and 100 degrees of freedom.
        assert _decay.shown_over(3.20, 100.0, 1.0, 100.0)
        assert not _decay.shown_over(3.19, 100.0, 1.0, 100.0)

    def test_a_level_of_no_power_shows_nothing(self) -> None:
        assert not _decay.shown_over(1.0, 100.0, 0.0, 100.0)
        assert not _decay.shown_over(0.0, 100.0, 1.0, 100.0)
        assert not _decay.shown_over(math.nan, 100.0, 1.0, 100.0)

    @pytest.mark.parametrize("held_s", [0.02, 1.0])
    def test_stationary_noise_is_not_shown_over_itself(self, held_s: float) -> None:
        # Two hundred draws of the noise of one octave, its end compared with
        # a stretch before it: never shown to stand over twice it.
        rng = np.random.default_rng(5)
        dof = 2.0 * 88.0 * held_s
        ratios = rng.f(20.0, dof, size=200)
        assert not any(
            _decay.shown_over(float(ratio), 20.0, 1.0, dof) for ratio in ratios
        )

    def analysed(self, x: np.ndarray, band_hz: float | None) -> tuple[Any, ...]:
        live = np.ascontiguousarray(x, dtype=np.float64)
        onset = _decay.broadband_onset(live, FS)
        bank = None if band_hz is None else BandBank(FS, (band_hz, 1.5 * band_hz), 1)
        return (
            live,
            onset,
            bank,
            _decay.analyse_band(_decay.GivenRecord(live, FS, onset), bank, early=False),
        )

    def test_the_end_of_a_band_holds_a_tenth_of_its_record(self) -> None:
        x = np.random.default_rng(8).standard_normal(2 * FS) * 1e-3
        x[FS] = 1.0
        live, onset, _, analysis = self.analysed(x, 125.0)
        held = (live.size - onset.start) / FS
        expected = 2.0 * analysis.bandwidth * 0.1 * held
        assert _decay.tail_dof(analysis, live.size, FS, onset) == pytest.approx(
            expected
        )
        # A band read to an earlier end holds a tenth of what is read of it.
        halved = replace(analysis, ends=onset.start + round(0.5 * held * FS))
        assert _decay.tail_dof(halved, live.size, FS, onset) == pytest.approx(
            0.5 * expected, rel=1e-4
        )
        # And never less than one sample of its envelope.
        short = replace(analysis, ends=onset.start + 48)
        assert _decay.tail_dof(short, live.size, FS, onset) == 2.0

    @pytest.mark.parametrize(
        ("before_s", "band_hz", "expected"),
        [
            pytest.param(0.5, 125.0, [True], id="half a second before"),
            pytest.param(0.02, 125.0, [False], id="under four degrees of freedom"),
            pytest.param(0.0, 125.0, [False], id="nothing before"),
            pytest.param(0.5, None, [False], id="broadband"),
        ],
    )
    def test_a_band_20_db_over_its_background_is_shown_where_it_can_be_asked(
        self, before_s: float, band_hz: float | None, expected: list[bool]
    ) -> None:
        ahead = round(before_s * FS)
        noise = np.random.default_rng(9).standard_normal(ahead + FS)
        noise[:ahead] *= 1e-4
        noise[ahead:] *= 1e-3
        noise[ahead] = 1.0
        live, onset, bank, analysis = self.analysed(noise, band_hz)
        shown = [
            _decay.stands_over_its_background(
                _decay.GivenRecord(live, FS, onset),
                bank,
                0,
                offset=0.0,
                analysis=analysis,
            )
        ]
        assert shown == expected

    @pytest.mark.parametrize(
        ("shape", "expected"),
        [
            pytest.param(lambda t: np.exp(-3.0 * t), [True], id="a decay"),
            pytest.param(np.ones_like, [False], id="a level"),
            pytest.param(
                lambda t: np.exp(-20.0 * t) + 0.02, [False], id="a decay gone flat"
            ),
            pytest.param(
                lambda t: np.exp(-3.0 * t) + 0.03, [True], id="a decay over a floor"
            ),
            pytest.param(
                lambda t: np.where(t > 0.6, 1.0, 0.1), [False], id="a level come up"
            ),
            pytest.param(
                lambda t: np.where((t > 0.05) & (t < 0.95), 0.0, 1.0),
                [False],
                id="nothing for a time",
            ),
            pytest.param(
                lambda t: np.where(t < 0.3, 3.0, np.where(t < 0.6, 0.2, 1.0)),
                [False],
                id="a dip before its end",
            ),
            pytest.param(
                lambda t: np.where(t < 0.35, 3.0, np.where(t < 0.75, 0.0, 0.2)),
                [False],
                id="a silence before its end",
            ),
        ],
    )
    def test_a_band_decays_to_its_end_only_by_falling_all_the_way(
        self, shape: Callable[[np.ndarray], np.ndarray], expected: list[bool]
    ) -> None:
        x = np.random.default_rng(10).standard_normal(3 * FS) * 1e-3
        x[FS] = 1.0
        live, onset, _, analysis = self.analysed(x, 125.0)
        power = np.zeros(live.size)
        power[onset.start :] = shape(np.linspace(0.0, 1.0, live.size - onset.start))
        end = float(np.mean(power[-power[onset.start :].size // 10 :]))
        integration = replace(analysis.integration, noise=end)
        decays = [
            _decay.decays_to_its_end(
                power, FS, onset, replace(analysis, integration=integration)
            )
        ]
        assert decays == expected

    def test_a_record_too_short_for_its_tenths_decays_to_nothing(self) -> None:
        x = np.random.default_rng(10).standard_normal(3 * FS) * 1e-3
        x[FS] = 1.0
        _, onset, _, analysis = self.analysed(x, 125.0)
        short = np.ones(onset.start + 5)
        assert not _decay.decays_to_its_end(short, FS, onset, analysis)

    @pytest.mark.parametrize(
        ("powers", "dof", "flat"),
        [
            # 100, 10 and 1 over a steady 2: the band ends at 3, not twice it.
            pytest.param((102.0, 12.0, 3.0), 100.0, [True], id="at its floor"),
            # The same shares, whose products underflow.
            pytest.param((102e-200, 12e-200, 3e-200), 100.0, [True], id="in silence"),
            # The same bend on 8 degrees of freedom a stretch: ln(102 * 3 /
            # 144) = 0.754 against 1.645 * sqrt(6 * 0.2838) = 2.15.
            pytest.param((102.0, 12.0, 3.0), 8.0, [False], id="by chance"),
            # Over a steady 0.4 the band ends at 1.4, over three times it.
            pytest.param((100.4, 10.4, 1.4), 2000.0, [False], id="still over it"),
            pytest.param((100.0, 10.0, 1.0), 50.0, [False], id="no floor"),
            pytest.param((10.0, 9.0, 1.0), 50.0, [False], id="falling faster"),
            pytest.param((10.0, 1.0, 0.0), 50.0, [False], id="no power"),
            # Shares whose square, or whose product, is no float.
            pytest.param((1.0, 1e-200, 1.0), 50.0, [True], id="a hole"),
            pytest.param((1e-200, 1.0, 1e-200), 50.0, [False], id="a peak"),
        ],
    )
    def test_a_decay_goes_flat_at_a_steady_power(
        self, powers: tuple[float, float, float], dof: float, flat: list[bool]
    ) -> None:
        gone_flat = [_decay._has_gone_flat(*powers, dof, powers[-1])]
        assert gone_flat == flat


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
