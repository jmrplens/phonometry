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

import math

import numpy as np
import pytest

from phonometry import room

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
        # envelope. Measured mean error at 63, 125 and 250 Hz: -0.66, -0.10
        # and -0.41 dB early (deviation of one draw 2.5, 1.3 and 1.0 dB),
        # -0.25, -0.02 and -0.15 dB late. Filtered before windowing the same
        # draws read +21.5, +7.9 and +0.7 dB early.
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
        assert np.mean(early, axis=0) == pytest.approx(expected_early, abs=1.0)
        assert np.mean(late, axis=0) == pytest.approx(expected_late, abs=0.5)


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
