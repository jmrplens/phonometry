#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The search for a steady sound in a decay curve, and what lets it be skipped.

The backward integral of a constant power that starts at t0 and stops at tau is
10 lg((tau - t)/(tau - t0)) in dB, and a part of a decay curve that some such
curve fits better than its own straight line holds no decay time (ISO
3382-1:2009, 3.1 and Clause 6). The stop tau is searched for, and the search is
not made where a lower bound of what any steady sound misses the curve by is
already over what the line misses it by.

The oracle is the search itself, written out here over every curve: 61 stops
spaced evenly in their logarithm and a bounded minimisation about the best of
them. The curves are drawn at random, and some of them are mixed, by bisection,
until the line and the steady sound miss them by the same.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Literal

import numpy as np
import pytest
from scipy import optimize

from phonometry.room import _decay

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

type Origin = Literal["before", "at the start", "inside"]

ORIGINS: tuple[Origin, ...] = ("before", "at the start", "inside")
#: The stops searched, as gaps after the end of the curve in shares of its length.
SHORTEST, LONGEST, STOPS = 1e-6, 1e3, 61


def steady_levels(
    times: NDArray[np.float64], stop: float, origin: float
) -> NDArray[np.float64]:
    """The closed form: levels of a steady sound from ``origin`` that stops."""
    return np.asarray(10.0 * np.log10((stop - times) / (stop - origin)))


def straight_line(
    times: NDArray[np.float64], levels: NDArray[np.float64]
) -> tuple[float, float, float]:
    """Slope and intercept of the least-squares line, and the sum of its squares."""
    slope, intercept = np.polyfit(times, levels, 1)
    miss = levels - (intercept + slope * times)
    return float(slope), float(intercept), float(miss @ miss)


def searched(
    times: NDArray[np.float64], levels: NDArray[np.float64], origin: float
) -> float:
    """What the line misses the curve by less what the best steady sound does."""
    last = float(times[-1])
    span = last - origin

    def missed(log_gap: float) -> float:
        miss = levels - steady_levels(times, last + math.exp(log_gap), origin)
        return float(miss @ miss)

    grid = np.linspace(math.log(span * SHORTEST), math.log(span * LONGEST), STOPS)
    errors = [missed(float(gap)) for gap in grid]
    best = int(np.argmin(errors))
    around = (grid[max(best - 1, 0)], grid[min(best + 1, STOPS - 1)])
    refined = optimize.minimize_scalar(missed, bounds=around, method="bounded")
    return straight_line(times, levels)[2] - min(errors[best], float(refined.fun))


def told(
    times: NDArray[np.float64], levels: NDArray[np.float64], origin: float
) -> float:
    """What the library says of the same curve."""
    slope, intercept, _ = straight_line(times, levels)
    return _decay._steady_gain(times, levels, slope, intercept, origin)


def random_origin(
    rng: np.random.Generator, times: NDArray[np.float64], where: Origin
) -> float:
    """When the steady sound starts: before the curve, with it, or inside it."""
    if where == "before":
        return -float(rng.uniform(0.0, 0.5) * times[-1])
    if where == "inside":
        return float(times[int(rng.integers(1, int(0.9 * times.size)))])
    return 0.0


def random_curve(
    rng: np.random.Generator, times: NDArray[np.float64], origin: float, kind: str
) -> NDArray[np.float64]:
    """A curve of a kind, with scatter from 0.0001 dB to 1 dB on it."""
    last = float(times[-1])
    stop = last + (last - origin) * 10.0 ** rng.uniform(-6.0, 3.0)
    steady = steady_levels(times, stop, origin)
    line = -rng.uniform(0.5, 60.0) * times / last
    if kind == "a decay":
        levels = line
    elif kind == "a steady sound that stops":
        levels = steady
    elif kind == "both":
        share = rng.uniform(0.0, 1.0)
        levels = share * steady + (1.0 - share) * (steady[0] + line)
    elif kind == "two slopes":
        levels = 10.0 * np.log10(10.0 ** (line / 10.0) + 10.0 ** -rng.uniform(0.5, 3.0))
    elif kind == "noise":
        levels = line + 0.02 * np.cumsum(rng.standard_normal(times.size))
    else:
        cycles = 2.0 * math.pi * rng.uniform(0.2, 4.0) * times / last
        levels = steady + rng.uniform(0.0, 3.0) * np.sin(cycles + rng.uniform(0.0, 6.0))
    scatter = 10.0 ** rng.uniform(-4.0, 0.0)
    return np.asarray(levels + scatter * rng.standard_normal(times.size))


KINDS = (
    "a decay",
    "a steady sound that stops",
    "both",
    "two slopes",
    "noise",
    "one that rises",
)


@pytest.mark.parametrize("where", ORIGINS)
@pytest.mark.parametrize("kind", KINDS)
def test_no_steady_sound_misses_a_curve_by_less_than_the_bound(
    kind: str, where: Origin
) -> None:
    """Of every span of stops, sounds that stop at random inside it.

    The levels of a steady sound fall in time, and with its stop they rise after
    its start and fall before it: a bound that takes the ends of a span of stops the
    wrong way round holds only for the sounds that started before the curve.
    """
    rng = np.random.default_rng([KINDS.index(kind), ORIGINS.index(where)])
    for _ in range(12):
        times = np.arange(int(rng.integers(260, 3000))) / 48000.0
        origin = random_origin(rng, times, where)
        levels = random_curve(rng, times, origin, kind)
        bounds = _decay._least_steady_misses(times, levels, origin)
        last = float(times[-1])
        edges = np.linspace(math.log(SHORTEST), math.log(LONGEST), 2 * STOPS - 1)
        assert bounds.size == edges.size - 1
        for bound, low, high in zip(bounds, edges[:-1], edges[1:], strict=True):
            gap = (last - origin) * math.exp(rng.uniform(low, high))
            miss = levels - steady_levels(times, last + gap, origin)
            assert float(miss @ miss) >= bound * (1.0 - 1e-9)


@pytest.mark.parametrize("where", ORIGINS)
def test_the_bound_never_answers_for_the_search(where: Origin) -> None:
    """The library and the whole search tell the same curves from a decay."""
    rng = np.random.default_rng([99, ORIGINS.index(where)])
    steady = 0
    for index in range(20 * len(KINDS)):
        times = np.arange(int(rng.integers(260, 3000))) / 48000.0
        origin = random_origin(rng, times, where)
        levels = random_curve(rng, times, origin, KINDS[index % len(KINDS)])
        gain = searched(times, levels, origin)
        steady += gain > 0.0
        assert (told(times, levels, origin) > 0.0) == (gain > 0.0)
    assert 10 < steady < 110


def at_a_tie(of_share: Callable[[float], float]) -> tuple[float, float]:
    """Two shares of steady sound in a curve, either side of where it is told."""
    low, high = 0.0, 1.0
    for _ in range(22):
        middle = 0.5 * (low + high)
        if of_share(middle) > 0.0:
            high = middle
        else:
            low = middle
    return low, high


@pytest.mark.parametrize("where", ORIGINS)
def test_a_curve_at_a_tie_falls_on_the_same_side(where: Origin) -> None:
    """Part line and part steady sound, mixed until either misses it by the same."""
    rng = np.random.default_rng([7, ORIGINS.index(where)])
    for _ in range(12):
        times = np.arange(int(rng.integers(260, 1500))) / 48000.0
        origin = random_origin(rng, times, where)
        last = float(times[-1])
        stop = last + (last - origin) * 10.0 ** rng.uniform(-5.0, 1.0)
        steady = steady_levels(times, stop, origin)
        line = steady[0] - rng.uniform(0.5, 60.0) * times / last

        def mixed(
            share: float,
            steady: NDArray[np.float64] = steady,
            line: NDArray[np.float64] = line,
        ) -> NDArray[np.float64]:
            return np.asarray(share * steady + (1.0 - share) * line)

        def gain(
            share: float,
            times: NDArray[np.float64] = times,
            origin: float = origin,
            mixed: Callable[[float], NDArray[np.float64]] = mixed,
        ) -> float:
            return searched(times, mixed(share), origin)

        for share in at_a_tie(gain):
            expected = gain(share) > 0.0
            assert (told(times, mixed(share), origin) > 0.0) == expected


@pytest.mark.parametrize("fall_db", [5.0, 20.0, 60.0])
def test_a_decay_is_not_searched(fall_db: float) -> None:
    """A straight fall with 0.05 dB of scatter: no stop is tried."""
    times = np.arange(4800) / 48000.0
    scatter = 0.05 * np.random.default_rng(4).standard_normal(times.size)
    levels = scatter - fall_db * times / times[-1]
    assert searched(times, levels, 0.0) < 0.0
    assert told(times, levels, 0.0) == -math.inf
