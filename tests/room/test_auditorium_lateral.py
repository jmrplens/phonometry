#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for the lateral and binaural measures of ISO 3382-1:2009.

Validation strategy (closed forms, and the three characters the text layer
of the standard deletes):

- A single reflection at a known angle makes Equations (A.14) and (A.15)
  exact: J_LF is the square of the cosine times that reflection's share of
  the early energy, and J_LFC is the cosine itself times it.
- The modulus of (A.15) is printed. Two mirror-image reflections have
  figure-of-eight responses of opposite sign, so without it their
  contributions cancel to exactly zero; with it they add. The test pins the
  printed answer and states the other one.
- The 0.25 of (A.17) is one quarter, so four equal band values return that
  value unchanged, and an energy average of unequal ones sits above their
  arithmetic mean.
- The square root of (B.1) is printed: it is what makes two identical
  channels give exactly 1. The modulus of (B.2) is printed: it is what makes
  two anti-phase channels give 1 rather than -1.
"""

from __future__ import annotations

import math
import warnings
from typing import Literal

import numpy as np
import pytest

from phonometry import room

FS = 48000

#: 6*ln(10): decay-rate constant so that exp(-A60*t/T) falls 60 dB in T s.
A60 = 6.0 * np.log(10.0)

#: Sample the direct sound sits at, with more than the 1 ms the integrals
#: open before it ahead of it.
DIRECT = 100


def reflection_pair(
    angles_deg: list[float],
    amplitudes: list[float],
    times: list[float],
    seconds: float = 0.3,
    fs: int = FS,
) -> tuple[np.ndarray, np.ndarray]:
    """An omnidirectional and a figure-of-eight response of known geometry.

    The direct sound is a unit arrival that the figure-of-eight microphone
    does not see at all, because A.2.4 points its null at the source. Each
    reflection reaches the omnidirectional microphone at its own amplitude
    and the figure-of-eight one at that amplitude times the cosine of its
    angle of incidence.
    """
    n = round(seconds * fs)
    omni, lateral = np.zeros(n), np.zeros(n)
    omni[DIRECT] = 1.0
    for angle, amplitude, time in zip(angles_deg, amplitudes, times, strict=True):
        index = DIRECT + round(time * fs)
        omni[index] += amplitude
        lateral[index] += amplitude * np.cos(np.deg2rad(angle))
    return omni, lateral


def decaying_noise(t60: float, seconds: float, seed: int, fs: int = FS) -> np.ndarray:
    t = np.arange(round(seconds * fs)) / fs
    rng = np.random.default_rng(seed)
    return np.asarray(rng.standard_normal(t.size) * np.exp(-0.5 * A60 * t / t60))


class TestEarlyLateralEnergyFraction:
    """Equations (A.14) and (A.15)."""

    @pytest.mark.parametrize("angle", [0.0, 45.0, 60.0])
    def test_one_reflection_gives_the_squared_cosine_share(self, angle: float) -> None:
        # Total early energy is the direct 1 plus the reflection's 0.25; the
        # lateral numerator is that 0.25 times cos^2(theta).
        omni, lateral = reflection_pair([angle], [0.5], [0.020])
        share = 0.25 * np.cos(np.deg2rad(angle)) ** 2 / 1.25
        result = room.early_lateral_energy_fraction(omni, lateral, FS, limits=None)
        assert result.energy_fraction[0] == pytest.approx(share, abs=1e-12)
        assert result.weighting == "squared"

    @pytest.mark.parametrize("angle", [0.0, 45.0, 60.0])
    def test_the_cosine_weighting_gives_the_plain_cosine_share(
        self, angle: float
    ) -> None:
        omni, lateral = reflection_pair([angle], [0.5], [0.020])
        share = 0.25 * abs(np.cos(np.deg2rad(angle))) / 1.25
        result = room.early_lateral_energy_fraction(
            omni, lateral, FS, weighting="cosine", limits=None
        )
        assert result.energy_fraction[0] == pytest.approx(share, abs=1e-12)
        assert result.weighting == "cosine"

    def test_the_printed_modulus_stops_mirror_reflections_cancelling(self) -> None:
        # Two reflections of equal amplitude at +45 and -45 degrees. The
        # figure-of-eight sees them with opposite sign, so the numerator of
        # (A.15) without its printed modulus would be exactly zero.
        omni, lateral = reflection_pair([45.0, 135.0], [0.5, 0.5], [0.020, 0.030])
        result = room.early_lateral_energy_fraction(
            omni, lateral, FS, weighting="cosine", limits=None
        )
        total = 1.0 + 0.25 + 0.25
        with_modulus = 2.0 * 0.25 * np.cos(np.deg2rad(45.0)) / total
        assert result.energy_fraction[0] == pytest.approx(with_modulus, abs=1e-12)
        assert result.energy_fraction[0] > 0.2

        signed = (
            0.25 * np.cos(np.deg2rad(45.0)) + 0.25 * np.cos(np.deg2rad(135.0))
        ) / total
        assert signed == pytest.approx(0.0, abs=1e-15)

    def test_a_reflection_before_five_milliseconds_is_outside_the_numerator(
        self,
    ) -> None:
        # (A.14) integrates the lateral energy from 5 ms, not from 0: a
        # reflection at 3 ms adds to the denominator and to nothing else.
        early = reflection_pair([45.0], [0.5], [0.003])
        late = reflection_pair([45.0], [0.5], [0.020])
        assert room.early_lateral_energy_fraction(
            *early, FS, limits=None
        ).energy_fraction[0] == pytest.approx(0.0, abs=1e-15)
        assert (
            room.early_lateral_energy_fraction(*late, FS, limits=None).energy_fraction[
                0
            ]
            > 0.0
        )

    def test_a_reflection_after_eighty_milliseconds_counts_for_neither(self) -> None:
        inside = reflection_pair([45.0], [0.5], [0.070])
        outside = reflection_pair([45.0], [0.5], [0.090])
        assert room.early_lateral_energy_fraction(
            *outside, FS, limits=None
        ).energy_fraction[0] == pytest.approx(0.0, abs=1e-15)
        assert (
            room.early_lateral_energy_fraction(
                *inside, FS, limits=None
            ).energy_fraction[0]
            > 0.0
        )

    def test_it_refuses_a_weighting_the_standard_does_not_print(self) -> None:
        omni, lateral = reflection_pair([45.0], [0.5], [0.020])
        with pytest.raises(ValueError, match="'weighting' must be one of"):
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting="linear", limits=None
            )

    def test_it_refuses_two_responses_of_different_lengths(self) -> None:
        omni, lateral = reflection_pair([45.0], [0.5], [0.020])
        with pytest.raises(ValueError, match="share a time axis"):
            room.early_lateral_energy_fraction(omni, lateral[:-1], FS, limits=None)

    def test_it_refuses_a_response_too_short_for_the_early_window(self) -> None:
        # 50 ms of recording cannot carry an 80 ms integral, and a window
        # quietly shortened to what was recorded reports a larger fraction
        # than the printed one, because the missing tail is denominator only.
        omni, lateral = reflection_pair([45.0], [0.5], [0.020], seconds=0.05)
        with pytest.raises(ValueError, match="integrates to 0.08 s"):
            room.early_lateral_energy_fraction(omni, lateral, FS, limits=None)

    def test_it_returns_one_value_per_band(self) -> None:
        omni = decaying_noise(1.0, 2.0, 11)
        lateral = 0.5 * decaying_noise(1.0, 2.0, 12)
        result = room.early_lateral_energy_fraction(omni, lateral, FS)
        assert result.energy_fraction.shape == (6,)
        assert result.frequencies is not None


class TestLateLateralSoundLevel:
    """Equations (A.16) and (A.17)."""

    def test_it_is_the_level_of_the_energy_after_eighty_milliseconds(self) -> None:
        # One late arrival of amplitude a at 120 ms against a unit reference
        # impulse: L_J = 10 lg a^2 = 20 lg a exactly.
        omni, lateral = reflection_pair([90.0], [0.5], [0.020], seconds=0.5)
        lateral[DIRECT + round(0.120 * FS)] = 0.25
        reference = np.zeros(round(0.2 * FS))
        reference[480] = 1.0
        result = room.late_lateral_sound_level(
            omni, lateral, reference, FS, limits=None
        )
        assert result.levels[0] == pytest.approx(20.0 * np.log10(0.25), abs=1e-9)

    def test_energy_before_eighty_milliseconds_does_not_count(self) -> None:
        omni, lateral = reflection_pair([90.0], [0.5], [0.020], seconds=0.5)
        lateral[DIRECT + round(0.120 * FS)] = 0.25
        loud_early = lateral.copy()
        loud_early[DIRECT + round(0.050 * FS)] = 10.0
        reference = np.zeros(round(0.2 * FS))
        reference[480] = 1.0
        quiet = room.late_lateral_sound_level(omni, lateral, reference, FS, limits=None)
        noisy = room.late_lateral_sound_level(
            omni, loud_early, reference, FS, limits=None
        )
        assert noisy.levels[0] == pytest.approx(quiet.levels[0], abs=1e-12)

    def test_the_two_reference_routes_agree(self) -> None:
        omni = decaying_noise(1.0, 2.0, 21)
        lateral = 0.5 * decaying_noise(1.0, 2.0, 22)
        reference = np.zeros(round(0.2 * FS))
        reference[480] = 1.0
        from_ir = room.late_lateral_sound_level(omni, lateral, reference, FS)
        levels = room.sound_pressure_exposure_level(reference, FS)
        from_level = room.late_lateral_sound_level(
            omni, lateral, fs=FS, reference_level=levels
        )
        assert from_level.levels == pytest.approx(from_ir.levels, abs=1e-12)

    def test_a_response_that_ends_in_its_arrivals_has_no_late_level(self) -> None:
        # The lateral impulse sits five samples before the omnidirectional
        # one, so the live lateral response ends in that arrival and holds
        # nothing after 80 ms: its level is minus infinity, not an error.
        omni, lateral = np.zeros(9600), np.zeros(9600)
        omni[960] = 1.0
        lateral[955] = 1.0
        result = room.late_lateral_sound_level(
            omni, lateral, fs=FS, limits=None, reference_level=0.0
        )
        assert list(result.levels) == [-np.inf]

    def test_it_wants_the_reference_exactly_once(self) -> None:
        omni = decaying_noise(1.0, 2.0, 23)
        lateral = 0.5 * decaying_noise(1.0, 2.0, 24)
        with pytest.raises(ValueError, match="exactly once"):
            room.late_lateral_sound_level(omni, lateral, fs=FS)


class TestLateLateralAverage:
    """Equation (A.17), the one energy average in Table A.1."""

    def test_four_equal_values_return_that_value(self) -> None:
        assert room.late_lateral_average([-8.0] * 4) == pytest.approx(-8.0, abs=1e-12)

    def test_it_is_the_printed_quarter_and_nothing_else(self) -> None:
        # 0, 0, 0, 6.0206 dB: the energies are 1, 1, 1, 4, so the quarter of
        # their sum is 1.75 and the level is 10 lg 1.75.
        levels = [0.0, 0.0, 0.0, 20.0 * np.log10(2.0)]
        assert room.late_lateral_average(levels) == pytest.approx(
            10.0 * np.log10(1.75), abs=1e-12
        )
        assert room.late_lateral_average(levels) == pytest.approx(2.4304, abs=1e-4)

    def test_it_sits_above_the_arithmetic_mean_of_the_same_bands(self) -> None:
        levels = np.array([-14.0, -8.0, -5.0, 1.0])
        assert room.late_lateral_average(levels) > float(np.mean(levels))

    def test_it_refuses_any_count_but_four(self) -> None:
        with pytest.raises(ValueError, match="octave bands"):
            room.late_lateral_average([-8.0, -8.0, -8.0])
        with pytest.raises(ValueError, match="octave bands"):
            room.late_lateral_average([-8.0] * 5)


class TestInterauralCrossCorrelation:
    """Equations (B.1) and (B.2)."""

    def test_identical_channels_correlate_exactly_one(self) -> None:
        x = decaying_noise(1.0, 0.5, 31)
        result = room.interaural_cross_correlation(x, x, FS, limits=None)
        assert result.coefficient[0] == pytest.approx(1.0, abs=1e-12)
        assert result.delay[0] == pytest.approx(0.0, abs=1e-12)

    def test_the_printed_modulus_makes_anti_phase_channels_correlate_one(self) -> None:
        # Two ears that hear the same thing with opposite sign are as
        # dissimilar as two signals can be in sign alone, and (B.2) takes the
        # maximum of the magnitude, so the answer is 1 and not -1 or 0.
        x = decaying_noise(1.0, 0.5, 32)
        result = room.interaural_cross_correlation(x, -x, FS, limits=None)
        assert result.coefficient[0] == pytest.approx(1.0, abs=1e-12)
        # The function itself reaches -1, never +1: it is the modulus of
        # (B.2) that turns that into a coefficient of one.
        assert float(np.min(result.correlation[0])) == pytest.approx(-1.0, abs=1e-12)
        assert float(np.max(result.correlation[0])) < 0.5

    def test_the_printed_square_root_is_what_bounds_it_by_one(self) -> None:
        # Scale one ear by 4: the normalisation absorbs it exactly. Without
        # the root the denominator would be the plain product of the two
        # energies and the coefficient would collapse by that factor.
        x = decaying_noise(1.0, 0.5, 33)
        plain = room.interaural_cross_correlation(x, x, FS, limits=None)
        scaled = room.interaural_cross_correlation(x, 4.0 * x, FS, limits=None)
        assert scaled.coefficient[0] == pytest.approx(plain.coefficient[0], abs=1e-12)

    def test_it_finds_a_delay_the_search_window_can_reach(self) -> None:
        x = decaying_noise(1.0, 0.5, 34)
        shift = round(0.0005 * FS)
        delayed = np.concatenate([np.zeros(shift), x])[: x.size]
        result = room.interaural_cross_correlation(x, delayed, FS, limits=None)
        assert result.delay[0] == pytest.approx(0.0005, abs=0.5 / FS)
        assert result.coefficient[0] > 0.99

    def test_the_search_window_is_one_millisecond_either_side(self) -> None:
        x = decaying_noise(1.0, 0.5, 35)
        result = room.interaural_cross_correlation(x, x, FS, limits=None)
        assert result.lag[0] == pytest.approx(-0.001, abs=0.5 / FS)
        assert result.lag[-1] == pytest.approx(0.001, abs=0.5 / FS)
        assert result.correlation.shape == (1, result.lag.size)

    def test_a_delay_outside_the_window_is_not_found(self) -> None:
        x = decaying_noise(1.0, 0.5, 36)
        shift = round(0.004 * FS)
        delayed = np.concatenate([np.zeros(shift), x])[: x.size]
        result = room.interaural_cross_correlation(x, delayed, FS, limits=None)
        assert result.coefficient[0] < 0.5

    def test_the_early_window_and_the_late_one_differ(self) -> None:
        x = decaying_noise(1.0, 0.5, 37)
        y = decaying_noise(1.0, 0.5, 38)
        early = room.interaural_cross_correlation(
            x, y, FS, window=room.IACC_EARLY_WINDOW_S, limits=None
        )
        late = room.interaural_cross_correlation(
            x, y, FS, window=(room.IACC_LATE_START_S, None), limits=None
        )
        assert early.coefficient[0] != late.coefficient[0]

    def test_it_refuses_a_window_that_runs_backwards(self) -> None:
        x = decaying_noise(1.0, 0.5, 39)
        with pytest.raises(ValueError, match="forwards in time"):
            room.interaural_cross_correlation(x, x, FS, window=(0.2, 0.1), limits=None)

    def test_it_refuses_a_window_that_starts_before_the_direct_sound(self) -> None:
        # A negative start used to slice the tail of the response instead,
        # correlating a window nobody asked for and saying nothing about it.
        x = decaying_noise(1.0, 0.5, 41)
        with pytest.raises(ValueError, match="at a finite time of zero or more"):
            room.interaural_cross_correlation(
                x, x, FS, window=(-0.05, None), limits=None
            )

    def test_it_wants_none_for_the_open_end_b4_prints(self) -> None:
        x = decaying_noise(1.0, 0.5, 42)
        with pytest.raises(ValueError, match="t_2 = infinity"):
            room.interaural_cross_correlation(
                x, x, FS, window=(0.0, float("inf")), limits=None
            )

    def test_it_refuses_two_channels_of_different_lengths(self) -> None:
        x = decaying_noise(1.0, 0.5, 40)
        with pytest.raises(ValueError, match="share a time axis"):
            room.interaural_cross_correlation(x, x[:-1], FS, limits=None)


def noisy_pair(
    noise_db: float, seed: int, lead_s: float, fs: int = 16000, seconds: int = 3
) -> tuple[np.ndarray, np.ndarray]:
    """An omnidirectional and a lateral record of T = 1 s under white noise.

    Decaying noise ``seconds`` long, a direct sound of 30 on its first sample,
    the lateral record 0.577 of the omnidirectional decay, ``lead_s`` of
    digital silence before both, and white noise ``noise_db`` under the start
    of the decay added to each over the whole record. Infinitely far under,
    the noise is none.
    """
    rng = np.random.default_rng([seed, 77])
    n = seconds * fs
    envelope = 10.0 ** (-3.0 * np.arange(n) / fs)
    omni = rng.standard_normal(n) * envelope
    lateral = 0.577 * rng.standard_normal(n) * envelope
    omni[0] += 30.0
    lead = np.zeros(round(lead_s * fs))
    omni, lateral = np.concatenate([lead, omni]), np.concatenate([lead, lateral])
    noise = rng.standard_normal((2, omni.size)) * 10.0 ** (-noise_db / 20.0)
    return omni + noise[0], lateral + noise[1]


class TestNoiseInTheFraction:
    """Noise that moves J_LF by more than its 0.05 just noticeable difference.

    ISO 3382-1:2009, Table A.1, prints 0.05 for J_LF. With noise 7 dB under
    the start of the decay, the lowest octaves show no decay line, and J_LF
    reads up to 3.5 times that difference high with nothing before the direct
    sound and 5.2 times with 50 ms of it. Where the noise is known it is taken
    out; where it cannot be told it is left in. Either way the function says
    so, of each of six records. With noise 25 dB, 40 dB or 60 dB under, the
    worst band of any record is 0.4 times it off, and nothing is said.
    """

    LIMITS = (125.0, 4000.0)

    @pytest.mark.parametrize("lead_s", [0.0, 0.05])
    @pytest.mark.parametrize("seed", range(6))
    def test_noise_7_db_under_is_said(self, seed: int, lead_s: float) -> None:
        omni, lateral = noisy_pair(7.0, seed, lead_s)
        with pytest.warns(
            room.AuditoriumWarning,
            match=r"moves? the early lateral energy fraction by more than 0\.05",
        ):
            room.early_lateral_energy_fraction(
                omni, lateral, fs=16000, limits=self.LIMITS, fraction=1
            )

    @pytest.mark.parametrize("lead_s", [0.0, 0.05])
    @pytest.mark.parametrize("noise_db", [25.0, 40.0, 60.0])
    def test_noise_far_under_is_not(self, noise_db: float, lead_s: float) -> None:
        for seed in range(6):
            omni, lateral = noisy_pair(noise_db, seed, lead_s)
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                room.early_lateral_energy_fraction(
                    omni, lateral, fs=16000, limits=self.LIMITS, fraction=1
                )
            assert not [
                warning
                for warning in caught
                if "early lateral energy fraction" in str(warning.message)
            ]

    @staticmethod
    def octaves(
        noise_db: float, seed: int, weighting: room.LateralWeighting = "squared"
    ) -> tuple[np.ndarray, list[str]]:
        """The 1 kHz to 8 kHz fractions of a pair 6 s long, and what is said of them."""
        fs = 48000
        omni, lateral = noisy_pair(noise_db, seed, 0.05, fs, 6)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.early_lateral_energy_fraction(
                omni,
                lateral,
                fs=fs,
                weighting=weighting,
                limits=(1000.0, 8000.0),
                fraction=1,
                onset_time_s=0.05,
            )
        assert all(issubclass(item.category, room.AuditoriumWarning) for item in caught)
        return result.energy_fraction, [str(item.message) for item in caught]

    def test_noise_taken_from_a_band_that_lies_in_it_gives_its_fraction_back(
        self,
    ) -> None:
        """Both records of the 4 kHz and 8 kHz octaves lie in their noise.

        With noise 10 dB under the start of the decay neither octave has a
        line, and each record shows it lies in its noise. J_LF reads 0.213 and
        0.183 for the 0.220 and 0.187 of the pair without noise, where with
        the noise left in both windows it read 0.05 or more high, the just
        noticeable difference of ISO 3382-1:2009, Table A.1.
        """
        clean, silent = self.octaves(math.inf, 2)
        assert not silent
        read, said = self.octaves(10.0, 2)
        assert clean[2:] == pytest.approx([0.220, 0.187], abs=1e-3)
        assert read[2:] == pytest.approx([0.213, 0.183], abs=1e-3)
        assert any(
            text.startswith("The background noise of the 4k Hz band moves")
            and "Its power was taken from both windows" in text
            for text in said
        )

    @pytest.mark.parametrize(
        ("weighting", "expected"),
        [
            (
                "squared",
                [
                    ("The 1k Hz band shows no decay", "was left in."),
                    ("The background noise of the 2k Hz band", "was left in both."),
                    ("The background noise of the 4k Hz band", "nothing is left."),
                ],
            ),
            (
                "cosine",
                [
                    ("The 1k Hz band shows no decay", "was left in."),
                    ("The background noise of the 2k Hz band", "off and is left in."),
                ],
            ),
        ],
    )
    def test_each_case_of_the_noise_is_said_of_its_lowest_band(
        self, weighting: room.LateralWeighting, expected: list[tuple[str, str]]
    ) -> None:
        """A band whose noise was taken out does not hide one that keeps it.

        In this pair, noise 10 dB under, the 1 kHz octave cannot be told from
        its noise, the 2 kHz one shows its noise in the omnidirectional record
        only, and the 4 kHz one in both. With the noise taken out of it the
        last reads within 0.004 of the pair without noise; the other two keep
        theirs and read 0.139 and 0.111 high, over twice the just noticeable
        difference. One warning for each says what became of its noise, and
        with the cosine weighting, which has nothing taken out, the last two
        are one case.
        """
        read, said = self.octaves(10.0, 9, weighting)
        assert len(said) == len(expected)
        for text, (start, end) in zip(said, expected, strict=True):
            assert text.startswith(start)
            assert text.endswith(end)
        if weighting == "squared":
            clean, _ = self.octaves(math.inf, 9)
            assert read[:3] - clean[:3] == pytest.approx(
                [0.139, 0.111, 0.004], abs=1e-3
            )

    def test_noise_that_leaves_the_squared_fraction_can_move_the_cosine_one(
        self,
    ) -> None:
        """One decay in both records, the lateral one at 0.6 of it, and noise.

        Noise 7 dB under the start of the decay in each record, at 0.6 of its
        amplitude in the lateral one, holds much the same share of both
        windows: J_LF reads 0.298 at 1 kHz for 0.306 and nothing is said.
        J_LFC sums the products of two pressures that are no longer in
        proportion and reads 0.423 for 0.509, more than the 0.05 of Table
        A.1, and the warning says it.
        """
        fs = 16000
        rng = np.random.default_rng(8)
        decay = rng.standard_normal(2 * fs) * 10.0 ** (-1.5 * np.arange(2 * fs) / fs)
        clean = np.concatenate([np.zeros(fs // 20), decay])
        noise = 10.0 ** (-7.0 / 20.0) * rng.standard_normal((2, clean.size))

        def read(
            weighting: room.LateralWeighting, omni: np.ndarray, lateral: np.ndarray
        ) -> tuple[float, list[str]]:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                result = room.early_lateral_energy_fraction(
                    omni,
                    0.6 * lateral,
                    fs=fs,
                    weighting=weighting,
                    limits=(1000.0, 2000.0),
                    onset_time_s=0.05,
                )
            fraction = float(result.energy_fraction[0])
            return fraction, [str(warning.message) for warning in caught]

        for weighting, noisy, expected, warned in (
            ("squared", 0.298, 0.306, 0),
            ("cosine", 0.423, 0.509, 1),
        ):
            fraction, said = read(weighting, clean + noise[0], clean + noise[1])
            assert fraction == pytest.approx(noisy, abs=0.001)
            assert len(said) == warned
            assert all(
                text.startswith("The 1k Hz band shows no decay") for text in said
            )
            fraction, said = read(weighting, clean, clean)
            assert fraction == pytest.approx(expected, abs=0.001)
            assert not said

    def test_noise_in_the_omnidirectional_record_lowers_the_cosine_fraction(
        self,
    ) -> None:
        """The noise left in a cosine-weighted fraction can take it either way.

        Two equal decays of 1 s with nothing but the decay in them, and the
        same pair with noise 10 dB under the start of the decay in the
        omnidirectional record alone: the noise adds to the denominator and
        hardly to the product, the 1 kHz octave reads 0.722 for 0.858, and
        the warning gives no direction.
        """
        fs = 8000
        rng = np.random.default_rng(1)
        decay = rng.standard_normal(2 * fs) * 10.0 ** (-3.0 * np.arange(2 * fs) / fs)
        lateral = np.concatenate([np.zeros(fs // 10), decay])
        noise = 0.3 * rng.standard_normal(lateral.size)
        read = []
        for omni in (lateral, lateral + noise):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                result = room.early_lateral_energy_fraction(
                    omni,
                    lateral,
                    fs=fs,
                    weighting="cosine",
                    limits=(500.0, 2000.0),
                    onset_time_s=0.1,
                )
            read.append(float(result.energy_fraction[1]))
        assert read == pytest.approx([0.858, 0.722], abs=0.001)
        said = [str(item.message) for item in caught]
        assert any(
            text.startswith("The background noise of the 1k Hz band")
            and text.endswith("so it cannot be taken off and is left in.")
            for text in said
        )

    @pytest.mark.parametrize("weighting", ["squared", "cosine"])
    @pytest.mark.parametrize("cut_s", [0.12, 0.2, 0.3])
    def test_a_record_cut_over_its_background_says_nothing_of_noise(
        self, cut_s: float, weighting: room.LateralWeighting
    ) -> None:
        """An end that stands over the background before the sound is sound.

        The pair holds 0.25 s of background 80 dB under the start of the
        decay and stops 0.12 s to 0.3 s after the direct sound, 7 dB to 18 dB
        down. Its low octaves show no line, but the record ends far above the
        background it holds, so the level it ends at is its decay and no
        noise, and nothing is said of it.
        """
        fs = 16000
        omni, lateral = (
            channel[: fs // 4 + round(cut_s * fs)]
            for channel in noisy_pair(80.0, 0, 0.25)
        )
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            room.early_lateral_energy_fraction(
                omni,
                lateral,
                fs=fs,
                weighting=weighting,
                limits=self.LIMITS,
                fraction=1,
            )
        assert [str(item.message) for item in caught] == []


#: Source azimuth and elevation, and reflections as (azimuth, elevation,
#: pressure, delay), in degrees and seconds after the direct sound, of the
#: B-format record of :class:`TestBFormat`: a stage source 30 degrees to the
#: left, two early reflections from the sides and above, one late.
B_SOURCE_DEG = 30.0
B_REFLECTIONS = (
    (100.0, 0.0, 0.6, 0.012),
    (-75.0, 20.0, 0.5, 0.030),
    (30.0, 60.0, 0.4, 0.050),
    (-120.0, -10.0, 0.3, 0.120),
)

#: Gain of W and of X, Y and Z over the pressure, per convention.
B_GAINS = {
    "fuma": (1.0 / np.sqrt(2.0), 1.0),
    "sn3d": (1.0, 1.0),
    "n3d": (1.0, np.sqrt(3.0)),
}


def b_format(convention: str) -> tuple[np.ndarray, ...]:
    """W, X, Y and Z of plane waves recorded in a first-order Ambisonic convention."""
    n = round(0.3 * FS)
    w, x, y, z = (np.zeros(n) for _ in range(4))
    w_gain, xyz_gain = B_GAINS[convention]
    arrivals = ((B_SOURCE_DEG, 0.0, 1.0, 0.0), *B_REFLECTIONS)
    for azimuth, elevation, pressure, delay in arrivals:
        index = DIRECT + round(delay * FS)
        a, e = np.deg2rad(azimuth), np.deg2rad(elevation)
        w[index] += w_gain * pressure
        x[index] += xyz_gain * pressure * np.cos(a) * np.cos(e)
        y[index] += xyz_gain * pressure * np.sin(a) * np.cos(e)
        z[index] += xyz_gain * pressure * np.sin(e)
    return w, x, y, z


def b_format_closed_form() -> tuple[float, float]:
    """J_LF and J_LFC of the field itself, Equations (A.14) and (A.15).

    Each reflection reaches a figure-of-eight of unit gain whose axis lies
    in the horizontal plane at right angles to the source at its pressure
    times the cosine between its direction and that axis.
    """
    axis = np.array(
        [-np.sin(np.deg2rad(B_SOURCE_DEG)), np.cos(np.deg2rad(B_SOURCE_DEG)), 0.0]
    )
    total, squared, cosine = 1.0, 0.0, 0.0
    for azimuth, elevation, pressure, delay in B_REFLECTIONS:
        if delay >= 0.080:
            continue
        a, e = np.deg2rad(azimuth), np.deg2rad(elevation)
        direction = np.array([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)])
        gain = float(direction @ axis)
        total += pressure**2
        squared += (pressure * gain) ** 2
        cosine += pressure**2 * abs(gain)
    return squared / total, cosine / total


def as_documented(convention: str) -> tuple[np.ndarray, np.ndarray]:
    """The pressure and the steered figure-of-eight the docstring says to pass.

    The pressure and the dipoles brought to unit gain, the source azimuth
    read from the intensity of the first millisecond of the direct sound,
    and the dipole steered to put its null on it.
    """
    w, x, y, _ = b_format(convention)
    w_gain, xyz_gain = B_GAINS[convention]
    pressure, x, y = w / w_gain, x / xyz_gain, y / xyz_gain
    first = slice(DIRECT, DIRECT + FS // 1000)
    azimuth = np.arctan2(np.sum(w[first] * y[first]), np.sum(w[first] * x[first]))
    return pressure, -np.sin(azimuth) * x + np.cos(azimuth) * y


class TestBFormat:
    """The conversions the docstring of the lateral measures gives for B-format."""

    @pytest.mark.parametrize("convention", ["fuma", "sn3d", "n3d"])
    @pytest.mark.parametrize("weighting", ["squared", "cosine"])
    def test_the_documented_conversion_gives_the_fraction_of_the_field(
        self, convention: str, weighting: Literal["squared", "cosine"]
    ) -> None:
        pressure, lateral = as_documented(convention)
        result = room.early_lateral_energy_fraction(
            pressure, lateral, FS, weighting=weighting, limits=None
        )
        squared, cosine = b_format_closed_form()
        expected = squared if weighting == "squared" else cosine
        assert result.energy_fraction[0] == pytest.approx(expected, abs=1e-12)

    @pytest.mark.parametrize(
        ("convention", "squared", "cosine"),
        [("fuma", 2.0, np.sqrt(2.0)), ("n3d", 3.0, np.sqrt(3.0)), ("sn3d", 1.0, 1.0)],
    )
    def test_channels_passed_as_recorded_read_the_factor_documented(
        self, convention: str, squared: float, cosine: float
    ) -> None:
        w, *_ = b_format(convention)
        _, lateral = as_documented(convention)
        raw = lateral * B_GAINS[convention][1]
        truth = b_format_closed_form()
        weightings: tuple[tuple[Literal["squared", "cosine"], float, float], ...] = (
            ("squared", squared, truth[0]),
            ("cosine", cosine, truth[1]),
        )
        for weighting, factor, expected in weightings:
            result = room.early_lateral_energy_fraction(
                w, raw, FS, weighting=weighting, limits=None
            )
            assert result.energy_fraction[0] == pytest.approx(
                factor * expected, abs=1e-12
            )

    def test_fuma_w_reads_the_sound_strength_three_decibels_low(self) -> None:
        w, *_ = b_format("fuma")
        pressure, _ = as_documented("fuma")
        raw = room.sound_strength(w, fs=FS, reference_level=0.0, limits=None)
        right = room.sound_strength(pressure, fs=FS, reference_level=0.0, limits=None)
        assert right.strength - raw.strength == pytest.approx(
            10.0 * np.log10(2.0), abs=1e-9
        )

    def test_n3d_dipoles_read_the_late_lateral_level_high_by_ten_lg_three(self) -> None:
        w, *_ = b_format("n3d")
        pressure, lateral = as_documented("n3d")
        raw = room.late_lateral_sound_level(
            w, lateral * np.sqrt(3.0), fs=FS, reference_level=0.0, limits=None
        )
        right = room.late_lateral_sound_level(
            pressure, lateral, fs=FS, reference_level=0.0, limits=None
        )
        assert raw.levels - right.levels == pytest.approx(
            10.0 * np.log10(3.0), abs=1e-9
        )


class TestUnequalLobes:
    """A figure-of-eight whose two lobes differ in gain, turned through 180 degrees.

    ISO 3382-1:2009, Equations (A.14) to (A.16), read a dipole whose lobes
    differ in sign alone. With gains of ``1 + d`` and ``1 - d`` on them, the
    turn swaps the two. Of a sound from one side, the mean of the two readings
    holds ``((1 + d)^2 + (1 - d)^2) / 2 = 1 + d^2`` times the lateral energy,
    and the cosine-weighted one ``((1 + d) + (1 - d)) / 2 = 1`` times.

    Of sounds that arrive together from the two sides, ``a`` and ``b`` on equal
    lobes, the orientations record ``(a - b) + d (a + b)`` and
    ``-(a - b) + d (a + b)``: the mean of their squares is
    ``(a - b)^2 + d^2 (a + b)^2``, and that of their moduli the larger of
    ``|a - b|`` and ``d |a + b|``.
    """

    #: Lobes 20 lg(1.2 / 0.8) = 3.5 dB apart.
    MISMATCH = 0.2

    @classmethod
    def _turned(
        cls, angles_deg: list[float], times: list[float]
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """The pressure, the dipole and its two orientations with unequal lobes."""
        amplitudes = [0.5] * len(angles_deg)
        omni, dipole = reflection_pair(angles_deg, amplitudes, times)
        front = dipole * np.where(dipole > 0.0, 1.0 + cls.MISMATCH, 1.0 - cls.MISMATCH)
        back = -dipole * np.where(dipole > 0.0, 1.0 - cls.MISMATCH, 1.0 + cls.MISMATCH)
        return omni, dipole, front, back

    @pytest.mark.parametrize(
        ("weighting", "front_error", "back_error", "mean_error"),
        [("squared", 0.44, -0.36, 0.04), ("cosine", 0.2, -0.2, 0.0)],
    )
    def test_the_mean_of_two_orientations_leaves_the_square_of_the_mismatch(
        self,
        weighting: Literal["squared", "cosine"],
        front_error: float,
        back_error: float,
        mean_error: float,
    ) -> None:
        omni, *laterals = self._turned([30.0], [0.020])
        true, front, back = (
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting=weighting, limits=None
            ).energy_fraction[0]
            for lateral in laterals
        )
        assert front / true - 1.0 == pytest.approx(front_error, abs=1e-12)
        assert back / true - 1.0 == pytest.approx(back_error, abs=1e-12)
        assert (front + back) / 2.0 / true - 1.0 == pytest.approx(mean_error, abs=1e-12)

    @pytest.mark.parametrize(("weighting", "left"), [("squared", 1.04), ("cosine", 1)])
    def test_the_share_of_each_side_does_not_matter_where_they_do_not_overlap(
        self, weighting: Literal["squared", "cosine"], left: float
    ) -> None:
        # Three reflections, two of them from the side of the second lobe.
        omni, *laterals = self._turned([0.0, 150.0, 135.0], [0.010, 0.025, 0.060])
        true, front, back = (
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting=weighting, limits=None
            ).energy_fraction[0]
            for lateral in laterals
        )
        assert front != pytest.approx(back, rel=1e-3)
        assert (front + back) / 2.0 == pytest.approx(left * true)

    @classmethod
    def _both_sides(
        cls, a: np.ndarray, b: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """The same four responses, of the pressures ``a`` and ``b`` of the two sides."""
        d = cls.MISMATCH
        omni = a + b
        omni[DIRECT] += 1.0
        front = (1.0 + d) * a - (1.0 - d) * b
        back = (1.0 + d) * b - (1.0 - d) * a
        return omni, a - b, front, back

    @staticmethod
    def _arrival(amplitude: float, seconds: float) -> np.ndarray:
        x = np.zeros(round(0.3 * FS))
        x[DIRECT + round(seconds * FS)] = amplitude
        return x

    @pytest.mark.parametrize("second", [0.45, 0.2])
    @pytest.mark.parametrize("weighting", ["squared", "cosine"])
    def test_sounds_of_both_sides_at_one_instant_leave_the_mean_high(
        self, weighting: Literal["squared", "cosine"], second: float
    ) -> None:
        # Both side walls of a hall at a seat on its axis. The direct sound
        # holds 1, and the two reflections add in the pressure.
        first, d = 0.5, self.MISMATCH
        omni, *laterals = self._both_sides(
            self._arrival(first, 0.020), self._arrival(second, 0.020)
        )
        true, front, back = (
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting=weighting, limits=None
            ).energy_fraction[0]
            for lateral in laterals
        )
        difference, together = first - second, first + second
        total = 1.0 + together**2
        if weighting == "squared":
            wanted = difference**2 / total
            mean = (difference**2 + d**2 * together**2) / total
        else:
            wanted = together * difference / total
            mean = together * max(difference, d * together) / total
        assert true == pytest.approx(wanted, abs=1e-12)
        assert (front + back) / 2.0 == pytest.approx(mean, abs=1e-12)
        if second == 0.45:
            printed = {"squared": (0.001, 0.020), "cosine": (0.025, 0.095)}[weighting]
            fractions = (true, mean)
            assert fractions == pytest.approx(printed, abs=5e-4)

    def test_a_band_filter_makes_near_reflections_overlap(self) -> None:
        # 0.5 and 0.4 of the direct sound, 0.3 ms apart, in the 125 Hz octave.
        omni, *laterals = self._both_sides(
            self._arrival(0.5, 0.0200), self._arrival(0.4, 0.0203)
        )
        true, front, back = (
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting="cosine", limits=(125.0, 1000.0)
            ).energy_fraction[0]
            for lateral in laterals
        )
        assert true == pytest.approx(0.056, abs=5e-4)
        assert (front + back) / 2.0 == pytest.approx(0.091, abs=5e-4)

    def test_a_diffuse_decay_leaves_the_squared_mean_near_the_square(self) -> None:
        # Two sides of independent noise overlap at every instant. On average
        # they add no more than they cancel, so the energy keeps 1 + d^2, and
        # the modulus of (A.15) comes out high in the mean and in both
        # orientations, which the turn therefore does not take out.
        errors = {}
        for weighting in ("squared", "cosine"):
            rows = []
            for seed in range(20):
                a, b = (
                    0.03 * decaying_noise(1.0, 0.3, 2 * seed + side) for side in (0, 1)
                )
                a[: DIRECT + 1] = b[: DIRECT + 1] = 0.0
                omni, *laterals = self._both_sides(a, b)
                true, front, back = (
                    room.early_lateral_energy_fraction(
                        omni, lateral, FS, weighting=weighting, limits=None
                    ).energy_fraction[0]
                    for lateral in laterals
                )
                rows.append((front / true, back / true))
            errors[weighting] = np.mean(rows, axis=0) - 1.0
        assert errors["squared"].mean() == pytest.approx(0.04, abs=0.003)
        assert np.all(errors["cosine"] > 0.03)
        assert errors["cosine"].mean() == pytest.approx(0.04, abs=0.005)

    def test_the_late_level_is_averaged_as_an_energy(self) -> None:
        omni, *laterals = self._turned([30.0], [0.120])
        true, front, back = (
            float(
                room.late_lateral_sound_level(
                    omni, lateral, fs=FS, reference_level=0.0, limits=None
                ).levels[0]
            )
            for lateral in laterals
        )
        assert front - true == pytest.approx(20.0 * np.log10(1.2), abs=1e-9)
        assert back - true == pytest.approx(20.0 * np.log10(0.8), abs=1e-9)
        mean = 10.0 * np.log10((10.0 ** (front / 10.0) + 10.0 ** (back / 10.0)) / 2.0)
        assert mean - true == pytest.approx(10.0 * np.log10(1.04), abs=1e-9)

    @pytest.mark.parametrize("weighting", ["squared", "cosine"])
    def test_a_change_of_sign_of_one_record_turns_nothing(
        self, weighting: Literal["squared", "cosine"]
    ) -> None:
        omni, _, front, _ = self._turned([30.0], [0.020])
        as_recorded, negated = (
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting=weighting, limits=None
            ).energy_fraction[0]
            for lateral in (front, -front)
        )
        assert negated == as_recorded


class TestPlots:
    """The three renderers, checked for content rather than looked at."""

    @staticmethod
    def _responses() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        omni = decaying_noise(1.0, 1.0, 51)
        lateral = 0.5 * decaying_noise(1.0, 1.0, 52)
        reference = np.zeros(round(0.2 * FS))
        reference[480] = 1.0
        return omni, lateral, reference

    def test_the_lateral_plot_draws_the_fraction_and_the_range(self) -> None:
        pytest.importorskip("matplotlib")
        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, _ = self._responses()
        result = room.early_lateral_energy_fraction(omni, lateral, FS)
        ax = result.plot()
        curve = next(
            line
            for line in ax.get_lines()
            if np.size(line.get_ydata()) == result.energy_fraction.size
        )
        assert curve.get_ydata() == pytest.approx(result.energy_fraction)
        span = next(
            p for p in ax.patches if p.get_label().startswith(("Typical", "Rango"))
        )
        bottom = float(span.get_xy()[1])
        assert (bottom, bottom + float(span.get_height())) == (0.05, 0.35)
        plt.close("all")

    def test_the_lateral_plot_names_the_weighting_it_drew(self) -> None:
        pytest.importorskip("matplotlib")
        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, _ = self._responses()
        squared = room.early_lateral_energy_fraction(omni, lateral, FS).plot()
        cosine = room.early_lateral_energy_fraction(
            omni, lateral, FS, weighting="cosine"
        ).plot()
        assert any("{LF}" in line.get_label() for line in squared.get_lines())
        assert any("{LFm}" in line.get_label() for line in squared.get_lines())
        assert any("{LFC}" in line.get_label() for line in cosine.get_lines())
        assert any("{LFCm}" in line.get_label() for line in cosine.get_lines())
        plt.close("all")

    def test_the_late_lateral_plot_marks_the_energy_average(self) -> None:
        pytest.importorskip("matplotlib")
        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, reference = self._responses()
        result = room.late_lateral_sound_level(omni, lateral, reference, FS)
        ax = result.plot()
        expected = room.late_lateral_average(result.levels[:4])
        flat = [
            line
            for line in ax.get_lines()
            if len(set(np.round(line.get_ydata(), 9))) == 1
        ]
        assert any(
            float(line.get_ydata()[0]) == pytest.approx(expected, abs=1e-9)
            for line in flat
        )
        plt.close("all")

    @pytest.mark.parametrize(
        ("gaps", "average_lines"),
        [({1: np.nan, 3: -np.inf}, 0), ({4: np.nan, 5: -np.inf}, 1)],
        ids=["inside the four bands", "above the four bands"],
    )
    def test_the_late_lateral_plot_leaves_a_band_with_no_level_as_a_gap(
        self, gaps: dict[int, float], average_lines: int
    ) -> None:
        # L_J is NaN where the lateral band met its noise before 80 ms and
        # minus infinity where it holds nothing after 80 ms. Either is a gap
        # in the curve, and Equation (A.17) is drawn only when each of its
        # four octave bands, 125 Hz to 1 kHz, holds a level.
        pytest.importorskip("matplotlib")
        from dataclasses import replace

        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, reference = self._responses()
        measured = room.late_lateral_sound_level(omni, lateral, reference, FS)
        levels = measured.levels.copy()
        for band, value in gaps.items():
            levels[band] = value
        result = replace(measured, levels=levels)
        ax = result.plot()
        curve = next(
            line for line in ax.get_lines() if np.size(line.get_ydata()) == levels.size
        )
        drawn = np.asarray(curve.get_ydata(), dtype=np.float64)
        assert np.flatnonzero(np.isnan(drawn)).tolist() == sorted(gaps)
        kept = np.isfinite(levels)
        assert drawn[kept] == pytest.approx(levels[kept])
        averages = [line for line in ax.get_lines() if "avg" in line.get_label()]
        assert len(averages) == average_lines
        if average_lines:
            expected = room.late_lateral_average(levels[:4])
            assert float(averages[0].get_ydata()[0]) == pytest.approx(expected)
        plt.close("all")

    def test_the_correlation_plot_draws_one_curve_per_band(self) -> None:
        pytest.importorskip("matplotlib")
        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, _ = self._responses()
        result = room.interaural_cross_correlation(omni, lateral, FS)
        ax = result.plot()
        curves = [line for line in ax.get_lines() if line.get_ydata().size > 1]
        assert len(curves) == result.correlation.shape[0]
        assert curves[0].get_ydata() == pytest.approx(result.correlation[0])
        plt.close("all")

    def test_the_spanish_edition_translates_the_three_titles(self) -> None:
        pytest.importorskip("matplotlib")
        import matplotlib as mpl
        from matplotlib import pyplot as plt

        mpl.use("Agg")
        omni, lateral, reference = self._responses()
        assert (
            "lateral temprana"
            in room.early_lateral_energy_fraction(omni, lateral, FS)
            .plot(language="es")
            .get_title()
        )
        assert (
            "lateral tardío"
            in room.late_lateral_sound_level(omni, lateral, reference, FS)
            .plot(language="es")
            .get_title()
        )
        assert (
            "interaural"
            in room.interaural_cross_correlation(omni, lateral, FS)
            .plot(language="es")
            .get_title()
        )
        plt.close("all")
