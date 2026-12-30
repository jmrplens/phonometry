#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The two increments of a band, from one transform of the record.

The increments of the early curve of a band are each sample times the sum of the
kernel over the samples from it on, and those of the centre time the half-sum of
that and of the same sum over the samples behind it, with what precedes the start
of the integrals set to zero (ISO 3382-1:2009, A.3.4 and Equation (A.13)). Both
come out of one transform of the record, cut into blocks.

The oracle is the definition: the sum of the products, sample by sample, with no
transform in it (:func:`numpy.convolve`). A transform rounds to the last digit of
the largest thing it is given, so what is compared is the difference over the
largest product the samples and the kernel allow.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
import pytest

from phonometry.room import _decay

if TYPE_CHECKING:
    from numpy.typing import NDArray

SIZE = 9000


def record_of(size: int, seed: int) -> NDArray[np.float64]:
    """Noise that dies away over 1200 samples."""
    noise = np.random.default_rng(seed).standard_normal(size)
    return np.asarray(noise * np.exp(-np.arange(size) / 1200.0))


def kernel_of(lags: int, seed: int) -> NDArray[np.float64]:
    """A one-sided kernel of so many lags, no filter's in particular."""
    noise = np.random.default_rng(seed).standard_normal(lags)
    return np.asarray(noise * np.exp(-5.0 * np.arange(lags) / (lags + 5.0)))


def summed(
    x: NDArray[np.float64], kernel: NDArray[np.float64], start: int
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Both increments by their definition, the products summed one by one."""
    held = x.copy()
    held[:start] = 0.0
    last = kernel.size - 1
    early = x * np.convolve(x, kernel[::-1])[last:]
    ahead = np.convolve(held, kernel[::-1])[last:]
    behind = np.convolve(held, kernel)[: x.size]
    return early, held * 0.5 * (ahead + behind)


def assert_summed(
    x: NDArray[np.float64], kernel: NDArray[np.float64], start: int
) -> None:
    """Both increments of a record against their definition, to the rounding."""
    band = _decay.CentredRecord(x, start).band(kernel)
    largest = np.max(np.abs(x)) * math.sqrt((x @ x) * (kernel @ kernel))
    early, centre = summed(x, kernel, start)
    np.testing.assert_allclose(band.early, early, rtol=0.0, atol=1e-15 * largest)
    np.testing.assert_allclose(band.centre, centre, rtol=0.0, atol=1e-15 * largest)
    assert not np.any(band.centre[:start])


@pytest.mark.parametrize("start", [0, 1, 700, 4000])
@pytest.mark.parametrize("lags", [2, 3, 255, 1024, 1025, 3000, 9500])
def test_the_increments_are_the_sum_of_their_products(lags: int, start: int) -> None:
    """Of kernels from two samples to more than the record, and starts about them.

    The start of the integrals falls on the first sample, inside the reach of the
    kernel and past it.
    """
    assert_summed(record_of(SIZE, lags), kernel_of(lags, start), start)


@pytest.mark.parametrize("start", [0, 700])
@pytest.mark.parametrize("lags", [2, 600, 1024])
@pytest.mark.parametrize("parts", [2, 4, 8])
def test_the_increments_do_not_depend_on_the_blocks(
    monkeypatch: pytest.MonkeyPatch, parts: int, lags: int, start: int
) -> None:
    """The same in blocks of a half, three quarters and seven eighths of samples.

    The last lags of a kernel of 1024 reach all of the zeros the blocks leave.
    """
    blocks = _decay._Blocks(1024 * parts, 1024 * (parts - 1))
    monkeypatch.setattr(_decay._Blocks, "of", lambda _samples, _lags: blocks)
    assert_summed(record_of(SIZE, parts), kernel_of(lags, start), start)


def test_a_long_record_is_cut_into_blocks_that_cost_less() -> None:
    """Two seconds of 48 kHz with a kernel of 300 lags take blocks; 9000 samples, one."""
    assert _decay._Blocks.of(SIZE, 300).hop == SIZE
    blocks = _decay._Blocks.of(96000, 300)
    assert blocks.hop < 96000
    assert blocks.size - blocks.hop >= 300
    assert_summed(record_of(96000, 1), kernel_of(300, 2), 960)


@pytest.mark.parametrize("seconds", [1.2, 3.0, 10.0])
def test_the_bands_of_short_kernels_share_their_blocks(seconds: float) -> None:
    """Of 60, 300 and 1000 lags, the kernels of octaves from about 1 kHz up."""
    blocks = {
        _decay._Blocks.of(round(48000 * seconds), lags) for lags in (60, 300, 1000)
    }
    assert len(blocks) == 1


@pytest.mark.parametrize("seconds", [3.0, 10.0])
@pytest.mark.parametrize("lags", [3000, 6000])
def test_the_blocks_stay_in_the_cache_of_a_core(lags: int, seconds: float) -> None:
    """Where the record in one block, or in long ones, is less for a plain n log n.

    It costs less time only on a processor whose cache holds it. A transform of
    2**15 samples is of 256 kB, which fits in the second cache of a core.
    """
    assert _decay._Blocks.of(round(48000 * seconds), lags).size <= 2**15


def test_the_transform_of_a_kernel_goes_when_both_increments_are_made() -> None:
    """It is as long as the record in one block, and nothing asks for it again."""
    band = _decay.CentredRecord(record_of(SIZE, 9), 700).band(kernel_of(1024, 10))
    assert band.early.size == SIZE
    assert len(band.record.of_the_kernel) == 1
    assert band.centre.size == SIZE
    assert not band.record.of_the_kernel


def test_a_band_whose_early_increments_alone_were_asked_leaves_nothing() -> None:
    """The next band is convolved with its own kernel and not with the one before."""
    x, kernel = record_of(SIZE, 11), kernel_of(900, 12)
    record = _decay.CentredRecord(x, 700)
    assert record.band(kernel_of(1000, 13)).early.size == SIZE
    after, alone = record.band(kernel), _decay.CentredRecord(x, 700).band(kernel)
    np.testing.assert_array_equal(after.early, alone.early)


def test_a_transform_let_go_of_is_made_again_to_the_same_digits() -> None:
    """The increments of a band asked for after it are those of a record that kept it."""
    x, kernels = record_of(96000, 6), (kernel_of(3000, 7), kernel_of(2500, 8))
    kept, let_go = _decay.CentredRecord(x, 960), _decay.CentredRecord(x, 960)
    for kernel in kernels:
        expected, band = kept.band(kernel), let_go.band(kernel)
        np.testing.assert_array_equal(band.early, expected.early)
        let_go.without_its_transforms()
        np.testing.assert_array_equal(band.centre, expected.centre)


@pytest.mark.parametrize(
    ("size", "lags"), [(4000, 300), (4100, 300), (SIZE, 1)], ids=str
)
def test_a_short_record_is_convolved_as_it_is(size: int, lags: int) -> None:
    """Under 4096 samples after the start, or one lag, there is nothing to share.

    The increments are those of the plain convolutions, to the last bit.
    """
    x, kernel = record_of(size, 3), kernel_of(lags, 4)
    band = _decay.CentredRecord(x, 100).band(kernel)
    np.testing.assert_array_equal(band.early, _decay.early_increments(x, kernel))
    np.testing.assert_array_equal(band.centre, _decay.centre_increments(x, kernel, 100))


def test_the_broadband_increments_are_the_squared_samples() -> None:
    """No filter spreads a sample there, and the centre time starts at its start."""
    x = record_of(SIZE, 5)
    band = _decay.CentredRecord(x, 100).band(None)
    np.testing.assert_array_equal(band.early, x**2)
    np.testing.assert_array_equal(band.centre[100:], x[100:] ** 2)
    assert not np.any(band.centre[:100])
