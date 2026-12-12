#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Calibration-tone stability validation (IEC 60942:2017).

IEC 60942:2017 (EN IEC 60942:2018) 5.3.3: the short-term level fluctuation is
measured with time-weighting F over 60 s, sampling at least 30 times; the
absolute value of the difference between each of the maximum and minimum
levels and the mean level shall not exceed the Table 2 (p. 16) acceptance
limits, read from :data:`phonometry.metrology.FLUCTUATION_ACCEPTANCE_LIMITS_DB`.
Class 1: 0.20 dB in 31.5-63 Hz, 0.10 dB in >63-<160 Hz, 0.07 dB from 160 Hz up
(classes LS/2 are only specified in 160-1250 Hz: 0.03/0.15 dB).
"""

import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import numpy as np
import pytest

from phonometry import io, metrology

FS = 48000


def _cal_tone(seconds: float = 5.0, am_depth: float = 0.0) -> np.ndarray:
    """94 dB-style 1 kHz calibrator tone, optionally amplitude-modulated."""
    t = np.arange(int(FS * seconds)) / FS
    am = 1.0 + am_depth * np.sin(2 * np.pi * 2.0 * t)
    return 0.5 * am * np.sin(2 * np.pi * 1000 * t)


@contextmanager
def _assert_no_calibration_warning() -> Iterator[None]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", metrology.CalibrationWarning)
        yield


def test_stable_tone_no_warning() -> None:
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(_cal_tone(), fs=FS)
    assert factor > 0


def test_unstable_tone_warns() -> None:
    """5% AM -> ~0.4 dB fluctuation, far beyond the 0.10 dB class 1 limit."""
    unstable = _cal_tone(am_depth=0.05)

    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(unstable, fs=FS)


def test_validation_can_be_disabled() -> None:
    with _assert_no_calibration_warning():
        metrology.sensitivity(_cal_tone(am_depth=0.05), fs=FS, validate=False)


def test_validation_needs_fs_and_is_skipped_without_it() -> None:
    """`validate=True` alone buys nothing: the check is gated on `fs`.

    The same recording that warns with `fs` passes silently without it, and
    still returns the same factor. The guides now state that precondition
    on the `validate` row instead of only three lines above it.
    """
    unstable = _cal_tone(am_depth=0.05)
    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        with_fs = metrology.sensitivity(unstable, fs=FS, validate=True)
    with _assert_no_calibration_warning():
        without_fs = metrology.sensitivity(unstable, validate=True)
    assert without_fs == pytest.approx(with_fs, rel=1e-12)


def test_custom_fluctuation_limit() -> None:
    unstable = _cal_tone(am_depth=0.05)

    with pytest.warns(metrology.CalibrationWarning):
        metrology.sensitivity(unstable, fs=FS, max_fluctuation_db=0.1)
    with _assert_no_calibration_warning():
        metrology.sensitivity(unstable, fs=FS, max_fluctuation_db=1.0)


def test_empty_reference_raises() -> None:
    empty = np.array([])
    with pytest.raises(ValueError, match=r"Reference signal is empty"):
        metrology.sensitivity(empty, fs=FS)


def test_too_short_recording_warns() -> None:
    one_second = _cal_tone(seconds=1.0)

    with pytest.warns(metrology.CalibrationWarning, match="shorter than 2 s"):
        metrology.sensitivity(one_second, fs=FS)


def test_channels_at_different_levels_are_not_read_as_fluctuation() -> None:
    """A level offset between channels is its own advisory, not a fluctuation."""
    x = np.stack([_cal_tone(), 0.5 * _cal_tone()])
    with pytest.warns(
        metrology.CalibrationWarning, match="one factor cannot serve"
    ) as caught:
        metrology.sensitivity(x, fs=FS)
    assert len(caught) == 1


# ---------------------------------------------------------------------------
# A take of several channels. One factor serves them all only while they sit at
# one level; the expected factors are the closed form of a sine, whose RMS is
# its amplitude over the square root of two: 1.002 Pa (94 dB) divided by it.
# ---------------------------------------------------------------------------

_TARGET_PA = 2e-5 * 10 ** (94.0 / 20.0)


def _factor_of(amplitude: float) -> float:
    """The factor of a 94 dB sine of ``amplitude``, in closed form."""
    return _TARGET_PA / (amplitude / np.sqrt(2.0))


def _laid_out(channels: list[np.ndarray], layout: str) -> np.ndarray:
    """A take stacked ``(channels, samples)`` or ``(samples, channels)``."""
    return np.stack(channels, axis=0 if layout == "channels_first" else 1)


_LAYOUTS = pytest.mark.parametrize("layout", ["channels_first", "samples_first"])


@_LAYOUTS
@pytest.mark.parametrize(
    "options",
    [{}, {"fs": FS}, {"fs": FS, "narrowband": True}],
    ids=["bare", "rate", "narrowband"],
)
def test_equal_channels_keep_the_factor_of_one(
    layout: str, options: dict[str, Any]
) -> None:
    """Channels that hold one tone give the factor of either, and no advisory."""
    take = _laid_out([_cal_tone(), _cal_tone()], layout)
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(take, **options)
    assert factor == pytest.approx(_factor_of(0.5), rel=1e-6)


@_LAYOUTS
@pytest.mark.parametrize(
    "options",
    [{}, {"validate": False}, {"fs": FS}, {"fs": FS, "validate": False}],
    ids=["bare", "bare_unvalidated", "rate", "rate_unvalidated"],
)
def test_a_tone_in_one_channel_of_two_warns(
    layout: str, options: dict[str, Any]
) -> None:
    """Half the pooled power is silence, so the factor is 3.01 dB too high.

    The advisory needs neither the rate nor ``validate``: it asks what the one
    number can stand for, not whether the tone was steady.
    """
    take = _laid_out([_cal_tone(), np.zeros(_cal_tone().size)], layout)
    with pytest.warns(
        metrology.CalibrationWarning,
        match=r"one factor cannot serve.*silent.*"
        r"on the take in which the calibrator was coupled to it",
    ):
        factor = metrology.sensitivity(take, **options)
    assert 20 * np.log10(factor / _factor_of(0.5)) == pytest.approx(3.0103, abs=1e-4)


@_LAYOUTS
def test_two_capsules_of_different_sensitivity_warn(layout: str) -> None:
    """The pooled factor of amplitudes 0.1 and 0.2 is neither channel's own."""
    tone = 2.0 * _cal_tone()
    take = _laid_out([0.1 * tone, 0.2 * tone], layout)
    with pytest.warns(
        metrology.CalibrationWarning,
        match=r"differ by 6\.02 dB \(limit 0\.07 dB.*'fs' again",
    ):
        factor = metrology.sensitivity(take)
    # The pooled power is the mean of the two: amplitude sqrt(0.025).
    assert factor == pytest.approx(_factor_of(np.sqrt(0.025)), rel=1e-9)
    channels = take if layout == "channels_first" else take.T
    with _assert_no_calibration_warning():
        own = [metrology.sensitivity(channel, fs=FS) for channel in channels]
    assert own == pytest.approx([_factor_of(0.1), _factor_of(0.2)], rel=1e-9)


def test_the_channel_limit_is_the_fluctuation_limit() -> None:
    """The channels are held to the limit the steadiness of the tone is held to."""
    offset_db = 0.1  # over the 0.07 dB of class 1, under the 0.15 dB of class 2
    take = np.stack([_cal_tone(), 10 ** (offset_db / 20) * _cal_tone()])
    with pytest.warns(metrology.CalibrationWarning, match=r"differ by 0\.10 dB"):
        metrology.sensitivity(take, fs=FS)
    with _assert_no_calibration_warning():
        metrology.sensitivity(take, fs=FS, calibrator_class="2")
        metrology.sensitivity(take, fs=FS, max_fluctuation_db=0.2)


@pytest.mark.parametrize("offset_db", [0.05, 0.07, 0.1, 0.3, 3.0])
def test_channels_apart_by_the_limit_itself_do_not_warn(offset_db: float) -> None:
    """The limit is part of the tolerance, whatever the rounding of the levels."""
    tone = _cal_tone()
    take = np.stack([tone, 10 ** (offset_db / 20) * tone])
    with _assert_no_calibration_warning():
        metrology.sensitivity(take, max_fluctuation_db=offset_db)


def test_a_signal_of_two_unequal_channels_warns() -> None:
    """The object a read stereo file comes back as takes the same path."""
    take = io.Signal(np.stack([_cal_tone(), 0.5 * _cal_tone()]), FS)
    with pytest.warns(metrology.CalibrationWarning, match="one factor cannot serve"):
        metrology.sensitivity(take)
    with _assert_no_calibration_warning():
        second = metrology.sensitivity(take[1], fs=take.fs)
    assert second == pytest.approx(_factor_of(0.25), rel=1e-9)


@_LAYOUTS
def test_narrowband_reads_each_channel_in_either_layout(layout: str) -> None:
    """The detector runs along time, so it rejects the noise either way round.

    A ``(samples, 2)`` take used to be read as many channels of two samples,
    each too short for the detector, and came back as the full-band RMS.
    """
    tone = _cal_tone(seconds=3.0)
    rng = np.random.default_rng(0)
    # 10 dB below the tone, whose mean power is 0.125
    noise = np.sqrt(0.0125) * rng.standard_normal((2, tone.size))
    take = _laid_out([tone + noise[0], tone + noise[1]], layout)
    broadband = metrology.sensitivity(take, fs=FS, validate=False)
    narrow = metrology.sensitivity(take, fs=FS, validate=False, narrowband=True)
    # -10 lg(1 + 1/10) = -0.41 dB of bias in the full-band factor
    assert 20 * np.log10(broadband / _factor_of(0.5)) == pytest.approx(-0.414, abs=0.02)
    assert 20 * np.log10(narrow / _factor_of(0.5)) == pytest.approx(0.0, abs=0.02)


@_LAYOUTS
def test_narrowband_pools_the_power_of_unequal_channels(layout: str) -> None:
    """The narrowband factor is that of the pooled power, like the broadband one.

    Amplitudes 0.1 and 0.2 pool to sqrt((0.01 + 0.04) / 2) = sqrt(0.025), not
    to their mean, 0.15, which is 0.46 dB away.
    """
    tone = 2.0 * _cal_tone()
    take = _laid_out([0.1 * tone, 0.2 * tone], layout)
    with pytest.warns(metrology.CalibrationWarning, match=r"differ by 6\.02 dB"):
        factor = metrology.sensitivity(take, fs=FS, narrowband=True)
    assert factor == pytest.approx(_factor_of(np.sqrt(0.025)), rel=1e-6)


def test_the_channels_are_compared_at_the_level_the_factor_is_made_of() -> None:
    """One tone under unequal noise is one level to the detector, and two to the RMS."""
    tone = _cal_tone(seconds=3.0)
    noise = np.sqrt(0.0125) * np.random.default_rng(0).standard_normal(tone.size)
    take = np.stack([tone, tone + noise])  # 10 lg(1 + 1/10) = 0.41 dB apart
    with pytest.warns(metrology.CalibrationWarning, match=r"differ by 0\.4\d dB"):
        metrology.sensitivity(take, fs=FS, validate=False)
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(take, fs=FS, validate=False, narrowband=True)
    assert 20 * np.log10(factor / _factor_of(0.5)) == pytest.approx(0.0, abs=0.02)


@_LAYOUTS
@pytest.mark.parametrize("n_channels", [3, 4])
def test_one_channel_apart_from_the_rest_warns(layout: str, n_channels: int) -> None:
    """The widest difference decides, over however many channels there are."""
    rest = [_cal_tone()] * (n_channels - 1)
    apart = _laid_out([*rest, 0.5 * _cal_tone()], layout)
    level = _laid_out([*rest, _cal_tone()], layout)
    with pytest.warns(
        metrology.CalibrationWarning,
        match=rf"take has {n_channels} channels .*differ by 6\.02 dB",
    ):
        metrology.sensitivity(apart)
    with _assert_no_calibration_warning():
        metrology.sensitivity(level)


@pytest.mark.parametrize(
    "shape",
    [(2, 1, -1), (1, 2, -1), (-1, 2, 1), (-1, 1, 2)],
    ids=["channels-one-time", "one-channels-time", "time-channels-one", "time-one-two"],
)
def test_an_axis_of_one_hides_no_channel(shape: tuple[int, ...]) -> None:
    """Time is the longest axis wherever it sits, and the rest are channels."""
    layout = "channels_first" if shape[-1] == -1 else "samples_first"
    equal = _laid_out([_cal_tone(), _cal_tone()], layout).reshape(shape)
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(equal, fs=FS, narrowband=True)
    assert factor == pytest.approx(_factor_of(0.5), rel=1e-6)
    unequal = _laid_out([_cal_tone(), 0.5 * _cal_tone()], layout).reshape(shape)
    with pytest.warns(metrology.CalibrationWarning, match="take has 2 channels"):
        metrology.sensitivity(unequal, fs=FS)


@_LAYOUTS
def test_the_stability_check_runs_along_time_in_either_layout(layout: str) -> None:
    """A wobbling tone is called unstable, not too short, in both layouts."""
    unstable = _cal_tone(am_depth=0.05)
    take = _laid_out([unstable, unstable], layout)
    with pytest.warns(
        metrology.CalibrationWarning, match="Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(take, fs=FS)


def _framed(tone: np.ndarray, length: int, hop: int) -> np.ndarray:
    """The take cut into frames of ``length`` samples, ``hop`` apart."""
    return np.lib.stride_tricks.sliding_window_view(tone, length)[::hop]


@pytest.mark.parametrize("narrowband", [False, True])
@pytest.mark.parametrize(
    ("seconds", "length", "hop"),
    [
        (2.0, 240, 240),
        (2.0, 48, 48),
        (60.0, 480, 240),
        (30.0, 512, 256),
        (2.0, 100, 100),
    ],
)
def test_a_framed_take_is_read_along_its_frames(
    seconds: float, length: int, hop: int, *, narrowband: bool
) -> None:
    """The rows are one take cut up, not channels and not instants.

    Read down the columns each would hold one phase of the tone, at a level of
    its own, and the detector would find no tone in it. The frames need not hold
    whole periods, so their levels differ a little without being channels.
    """
    frames = _framed(_cal_tone(seconds), length, hop)
    assert frames.shape[0] > frames.shape[1]
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(
            frames, fs=FS, narrowband=narrowband, validate=False
        )
    assert factor == pytest.approx(_factor_of(0.5), rel=0.02)


def test_frames_of_few_samples_are_not_instants() -> None:
    """Three periods of the tone in each row, at a rate of eight samples a period."""
    fs = 8000
    tone = 0.5 * np.sin(2 * np.pi * 1000 * np.arange(2 * fs) / fs)
    frames = _framed(tone, 24, 24)
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(frames, fs=fs, narrowband=True, validate=False)
    assert factor == pytest.approx(_factor_of(0.5), rel=0.02)


@pytest.mark.parametrize("noise_rms", [0.05, 0.35, 1.0])
@pytest.mark.parametrize(("length", "hop"), [(48, 48), (100, 100), (256, 128)])
def test_the_noise_of_a_framed_take_does_not_make_channels_of_it(
    noise_rms: float, length: int, hop: int
) -> None:
    """The weakest of many noisy frames is far down, and nine in ten are not.

    Noise also leaves the tone as unexplained along the rows as down the columns.
    """
    noise = np.random.default_rng(1).normal(scale=noise_rms, size=2 * FS)
    frames = _framed(_cal_tone(2.0) + noise, length, hop)
    with _assert_no_calibration_warning():
        metrology.sensitivity(frames, fs=FS, validate=False)


@pytest.mark.parametrize("narrowband", [False, True])
@pytest.mark.parametrize("levels", [(1.0, 1.0, 0.0, 0.0), (1.0, 1.0, 0.1, 0.1)])
def test_channels_in_quadrature_are_not_frames(
    levels: tuple[float, ...], *, narrowband: bool
) -> None:
    """A sine and a cosine add up to one level at every instant, as frames do."""
    phase = 2 * np.pi * 1000 * np.arange(FS) / FS
    tones = [np.sin(phase), np.cos(phase), np.sin(phase), np.cos(phase)]
    take = np.array(levels)[:, np.newaxis] * np.stack(tones)
    expected = _TARGET_PA / np.sqrt(np.mean(take**2))
    for laid_out in (take, take.T):
        with pytest.warns(metrology.CalibrationWarning, match="has 4 channels"):
            factor = metrology.sensitivity(
                laid_out, fs=FS, narrowband=narrowband, validate=False
            )
        assert factor == pytest.approx(expected, rel=1e-6)


def test_two_framed_channels_at_different_levels_still_warn() -> None:
    frames = _framed(_cal_tone(2.0), 100, 100)
    take = np.stack([frames, 0.5 * frames])
    with pytest.warns(metrology.CalibrationWarning, match=r"2 channels.*6\.02 dB"):
        metrology.sensitivity(take)


def test_a_short_array_take_by_columns_is_read_along_time() -> None:
    take = _laid_out([_cal_tone(0.1)] * 64, "samples_first")
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(take, fs=FS, narrowband=True, validate=False)
    assert factor == pytest.approx(_factor_of(0.5), rel=1e-6)


def test_an_array_of_64_microphones_by_columns_is_read_along_time() -> None:
    """More channels than the shortest frame, and far more samples than them."""
    take = _laid_out([_cal_tone()] * 64, "samples_first")
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(take, fs=FS, narrowband=True)
    assert factor == pytest.approx(_factor_of(0.5), rel=1e-6)


def test_a_column_is_one_channel() -> None:
    """``(samples, 1)``, as a mono file read with a channel axis comes."""
    with _assert_no_calibration_warning():
        factor = metrology.sensitivity(_cal_tone()[:, np.newaxis], fs=FS)
    assert factor == pytest.approx(_factor_of(0.5), rel=1e-9)


def test_default_limit_follows_iec_60942_2017_table2() -> None:
    """~0.13 dB fluctuation: over the 0.07 dB class 1 limit at 1 kHz, but
    within the 0.20 dB limit for a 31.5-63 Hz nominal frequency (Table 2).
    """
    x = _cal_tone(am_depth=0.015)
    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(x, fs=FS)
    with _assert_no_calibration_warning():
        metrology.sensitivity(x, fs=FS, frequency=50.0)


def test_asymmetric_fluctuation_uses_max_min_vs_mean() -> None:
    """A one-sided dip must be judged by |min - mean|, not (max - min) / 2."""
    x = _cal_tone(seconds=5.0)
    dip = np.ones_like(x)
    # 200 ms one-sided level dip of ~0.2 dB in the settled region
    i0, i1 = int(3.0 * FS), int(3.2 * FS)
    dip[i0:i1] = 10 ** (-0.2 / 20)
    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(x * dip, fs=FS)


def test_narrowband_rejects_broadband_noise() -> None:
    """A noisy calibrator take biases the broadband-RMS factor low by
    ``-10*lg(1 + 1/SNR)``; the narrowband tone estimator recovers it.
    """
    tone = _cal_tone(seconds=3.0)
    tone_power = float(np.mean(tone**2))
    rng = np.random.default_rng(0)
    noise = rng.standard_normal(tone.size)
    # 10 dB SNR broadband noise: broadband RMS inflates ~0.42 dB.
    noise *= np.sqrt(tone_power / 10 ** (10 / 10)) / np.sqrt(np.mean(noise**2))
    noisy = tone + noise

    clean = metrology.sensitivity(tone, fs=FS, validate=False)
    broadband = metrology.sensitivity(noisy, fs=FS, validate=False)
    narrow = metrology.sensitivity(noisy, fs=FS, validate=False, narrowband=True)

    broadband_bias_db = 20 * np.log10(broadband / clean)
    narrow_bias_db = 20 * np.log10(narrow / clean)
    assert broadband_bias_db < -0.3  # broadband under-reads the sensitivity
    assert abs(narrow_bias_db) < 0.05  # narrowband stays within 0.05 dB


def test_narrowband_locks_to_off_nominal_tone() -> None:
    """A calibrator a few Hz off 1 kHz is still estimated exactly."""
    t = np.arange(int(FS * 3.0)) / FS
    tone = 0.5 * np.sin(2 * np.pi * 1003.0 * t)
    clean = metrology.sensitivity(tone, fs=FS, validate=False)
    narrow = metrology.sensitivity(tone, fs=FS, validate=False, narrowband=True)
    assert 20 * np.log10(narrow / clean) == pytest.approx(0.0, abs=0.01)


def test_narrowband_requires_fs() -> None:
    tone = _cal_tone()
    with pytest.raises(ValueError, match="requires 'fs'"):
        metrology.sensitivity(tone, narrowband=True)


def test_the_limit_follows_the_calibrator_class() -> None:
    """IEC 60942:2017 Table 2 at 1 kHz: 0.03 dB for LS, 0.07 for 1, 0.15 for 2.

    A 0.8 % modulation fluctuates by about 0.04 dB, over the class LS limit and
    inside the class 1 one; a 2.5 % one by about 0.12 dB, well over class 1
    and well inside class 2. The limit is read from the published table rather
    than from a class 1 copy of it.
    """
    small = _cal_tone(am_depth=0.008)
    larger = _cal_tone(am_depth=0.025)
    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(small, fs=FS, calibrator_class="LS")
    with _assert_no_calibration_warning():
        metrology.sensitivity(small, fs=FS, calibrator_class="1")
    with pytest.warns(
        metrology.CalibrationWarning, match=r"Calibration tone level fluctuation is"
    ):
        metrology.sensitivity(larger, fs=FS, calibrator_class="1")
    with _assert_no_calibration_warning():
        metrology.sensitivity(larger, fs=FS, calibrator_class="2")


def test_an_unknown_calibrator_class_is_refused() -> None:
    tone = _cal_tone()
    with pytest.raises(ValueError, match="calibrator_class"):
        metrology.sensitivity(tone, fs=FS, calibrator_class="0")


def test_sensitivity_rejects_non_finite_samples() -> None:
    """NaN samples propagated silently to a NaN factor before; now rejected."""
    import numpy as np
    import pytest

    sig = np.sin(2 * np.pi * 1000.0 * np.arange(4800) / 48000.0)
    sig[100] = np.nan
    with pytest.raises(
        ValueError, match=r"'reference_signal' must contain only finite samples"
    ):
        metrology.sensitivity(sig, fs=48000)
    sig[100] = np.inf
    with pytest.raises(
        ValueError, match=r"'reference_signal' must contain only finite samples"
    ):
        metrology.sensitivity(sig, fs=48000)
