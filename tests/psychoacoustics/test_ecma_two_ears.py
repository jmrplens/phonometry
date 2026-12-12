#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The binaural combinations of ECMA-418-2:2025 (Formulae 112, 118 and 170).

The standard prints no value of a binaural sound. It prints the formula, the
quadratic mean of the time-dependent specific values of the two channels, and
one property of it: a negligible channel leaves the value of the other,
heard at both ears, times the square root of 0.5. These tests hold the library
to that property, to the formula itself, on the arrays a result of roughness
or fluctuation strength publishes and on the two halves of Clause 8.1.1 for
loudness, and to what the formula says of two equal channels.
"""

from __future__ import annotations

import dataclasses
import functools
from typing import Any

import numpy as np
import pytest
from scipy import signal

from phonometry import psychoacoustics
from phonometry.io import Signal
from phonometry.psychoacoustics.loudness import ecma

#: One worker runs them all, so that they share the analyses of `_heard`.
pytestmark = pytest.mark.xdist_group("ecma_two_ears")

FS = 48000
SECONDS = 1.0

METRICS = ["loudness", "roughness", "fluctuation_strength"]


def _modulated(carrier: float, rate: float, level: float) -> np.ndarray:
    """A tone of *carrier* modulated fully at *rate*, at *level* dB SPL overall."""
    t = np.arange(round(SECONDS * FS)) / FS
    amplitude = 2e-5 * 10.0 ** (level / 20.0) * np.sqrt(2.0 / 1.5)
    envelope = 1.0 + np.sin(2.0 * np.pi * rate * t)
    return np.asarray(amplitude * envelope * np.sin(2.0 * np.pi * carrier * t))


#: Both are rough and both fluctuate, each in its own bands and at its own times.
LEFT = _modulated(1000.0, 4.0, 60.0) + _modulated(1000.0, 70.0, 55.0)
RIGHT = _modulated(3000.0, 2.5, 62.0) + _modulated(3000.0, 50.0, 58.0)
SILENCE = np.zeros_like(LEFT)
SOUNDS = {"left": LEFT, "right": RIGHT, "silence": SILENCE}


# The metric decides which of the three records comes back.
@functools.cache
def _heard(metric: str, *channels: str) -> Any:  # noqa: ANN401
    """The result of *metric* for the named channels, computed once."""
    sounds = [SOUNDS[channel] for channel in channels]
    analyze = getattr(psychoacoustics, f"{metric}_ecma")
    return analyze(sounds[0] if len(sounds) == 1 else np.stack(sounds), FS)


@pytest.mark.parametrize("metric", METRICS)
def test_a_negligible_channel_leaves_the_square_root_of_one_half(metric: str) -> None:
    alone = getattr(_heard(metric, "left"), metric)
    assert alone > 0.0
    result = getattr(_heard(metric, "left", "silence"), metric)
    assert result == pytest.approx(np.sqrt(0.5) * alone, rel=1e-12)


@pytest.mark.parametrize("metric", METRICS)
def test_the_same_sound_in_both_channels_is_the_sound_in_one(metric: str) -> None:
    one = _heard(metric, "right")
    both = _heard(metric, "right", "right")
    assert one.left_ear is None
    assert one.right_ear is None
    assert getattr(both, metric) == pytest.approx(getattr(one, metric), rel=1e-12)
    np.testing.assert_allclose(
        getattr(both, f"specific_{metric}"),
        getattr(one, f"specific_{metric}"),
        rtol=1e-12,
    )


@pytest.mark.parametrize("metric", METRICS)
def test_each_ear_is_the_result_of_its_channel(metric: str) -> None:
    result = _heard(metric, "left", "right")
    for ear, channel in ((result.left_ear, "left"), (result.right_ear, "right")):
        alone = _heard(metric, channel)
        assert getattr(ear, metric) == getattr(alone, metric)
        np.testing.assert_array_equal(
            getattr(ear, f"{metric}_vs_time"), getattr(alone, f"{metric}_vs_time")
        )


@pytest.mark.parametrize("metric", METRICS[1:])
def test_the_quadratic_mean_is_taken_on_the_specific_values(metric: str) -> None:
    """Formulae 112 and 170, and the sums of Formulae 111 and 169 after them."""
    result = _heard(metric, "left", "right")
    specific = f"specific_{metric}_vs_time"
    left = getattr(result.left_ear, specific)
    right = getattr(result.right_ear, specific)
    expected = np.sqrt((left**2 + right**2) / 2.0)
    np.testing.assert_allclose(getattr(result, specific), expected, rtol=1e-12)
    np.testing.assert_allclose(
        getattr(result, f"{metric}_vs_time"), 0.5 * expected.sum(axis=1), rtol=1e-12
    )


def test_the_loudness_takes_the_mean_before_the_sum_over_the_bands() -> None:
    """Formula 118 on N'(l, z), and the sum of Formula 116 after it.

    The ears are 20 dB apart, so that no other mean comes near the quadratic.
    """
    pair = np.stack([LEFT, 0.1 * RIGHT])[:, : FS // 2]
    specific = [
        ecma._specific_loudness_vs_time(*ecma._tonal_noise_split(ear, "free")[:2])
        for ear in pair
    ]
    expected = np.sqrt((specific[0] ** 2 + specific[1] ** 2) / 2.0)
    result = psychoacoustics.loudness_ecma(pair, FS)
    np.testing.assert_allclose(
        result.loudness_vs_time, 0.5 * expected.sum(axis=1), rtol=1e-12
    )


@pytest.mark.parametrize("metric", METRICS)
def test_both_ears_are_resampled_to_the_rate_of_the_standard(metric: str) -> None:
    """At 32 kHz each ear is still its channel, and the pair is not one ear."""
    pair = np.stack([LEFT, RIGHT])[:, : FS // 2]
    pair = signal.resample(pair, pair.shape[1] * 2 // 3, axis=1)
    analyze = getattr(psychoacoustics, f"{metric}_ecma")
    result = analyze(pair, 32000)
    ears = [getattr(ear, metric) for ear in (result.left_ear, result.right_ear)]
    assert ears == [getattr(analyze(channel, 32000), metric) for channel in pair]
    assert ears[0] != pytest.approx(ears[1], rel=0.01)


@pytest.mark.parametrize("metric", METRICS)
def test_a_value_that_is_not_finite_is_refused_in_the_second_channel(
    metric: str,
) -> None:
    pair = np.zeros((2, 4800))
    pair[1, 100] = np.nan
    analyze = getattr(psychoacoustics, f"{metric}_ecma")
    with pytest.raises(ValueError, match="^'x' must contain only finite samples"):
        analyze(pair, FS)


def test_the_loudness_of_two_bands_far_apart_exceeds_both_ears() -> None:
    """The combination runs band by band, not on the single values.

    A quadratic mean of the two single values could not exceed the larger, and
    neither could their mean or their maximum.
    """
    result = _heard("loudness", "left", "right")
    ears = (result.left_ear.loudness, result.right_ear.loudness)
    assert result.loudness > max(ears)
    assert result.loudness < np.sqrt(0.5) * sum(ears) * (1.0 + 1e-12)


def test_the_basis_loudness_is_that_of_the_ear_that_hears_more() -> None:
    result = _heard("loudness", "left", "right")
    np.testing.assert_array_equal(
        result.basis_loudness_vs_time,
        np.maximum(
            result.left_ear.basis_loudness_vs_time,
            result.right_ear.basis_loudness_vs_time,
        ),
    )


def test_every_layout_of_two_channels_is_the_same_recording() -> None:
    pair = np.stack([LEFT, RIGHT])[:, : FS // 4]
    expected = psychoacoustics.loudness_ecma(pair, FS).loudness
    assert psychoacoustics.loudness_ecma(pair.T, FS).loudness == expected
    assert psychoacoustics.loudness_ecma(Signal(pair, FS)).loudness == expected


@pytest.mark.parametrize("metric", METRICS)
@pytest.mark.parametrize("shape", [(3, 4800), (1, 4800), (2, 2, 4800)])
def test_a_recording_of_neither_one_channel_nor_two_is_refused(
    metric: str, shape: tuple[int, ...]
) -> None:
    analyze = getattr(psychoacoustics, f"{metric}_ecma")
    with pytest.raises(ValueError, match="^'x' must be a 1-D time series, or a rec"):
        analyze(np.zeros(shape), FS)


@pytest.mark.parametrize("metric", METRICS)
def test_two_ears_that_are_not_of_one_recording_are_refused(metric: str) -> None:
    result = _heard(metric, "left", "right")
    ear = result.left_ear
    with pytest.raises(ValueError, match="must both be given, or neither"):
        dataclasses.replace(ear, left_ear=ear)
    later = dataclasses.replace(ear, times=ear.times + 1.0)
    diffuse = dataclasses.replace(ear, field="diffuse")
    for other in (later, diffuse):
        with pytest.raises(ValueError, match="^'right_ear' must have the 'times' and"):
            dataclasses.replace(ear, left_ear=ear, right_ear=other)
    for name, pair in (
        ("left_ear", {"left_ear": result, "right_ear": ear}),
        ("right_ear", {"left_ear": ear, "right_ear": result}),
    ):
        with pytest.raises(
            ValueError, match=f"^'{name}' must be the result of one ear"
        ):
            dataclasses.replace(ear, **pair)


@pytest.mark.parametrize("metric", METRICS)
def test_an_ear_of_another_kind_is_refused_by_its_type(metric: str) -> None:
    ear = _heard(metric, "left")
    other = _heard("roughness" if metric == "loudness" else "loudness", "left")
    kind = type(ear).__name__
    for wrong, given in ((other, type(other).__name__), (1.5, "float")):
        with pytest.raises(
            TypeError, match=f"^'right_ear' must be {kind}, not {given}"
        ):
            dataclasses.replace(ear, left_ear=ear, right_ear=wrong)
