#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The rate two ears fall at, and the tail they lack, on exponentials of known rate.

What :mod:`phonometry.room._cut_decay` says of a record cut while it decays, asked of
powers whose rate, share and degrees of freedom are written down by hand. What it makes
of an interaural correlation is asked in ``test_cut_ears.py``.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
import pytest

from phonometry.room import _cut_decay

if TYPE_CHECKING:
    from numpy.typing import NDArray

FS = 16000


def decaying_power(
    rate: float, seconds: float, *, seed: int | None = None
) -> NDArray[np.float64]:
    """exp(-rate t) from 40 ms on, as it is or as the power of a noise that falls so."""
    t = np.arange(round(0.04 * FS), round((0.04 + seconds) * FS)) / FS
    power = np.exp(-rate * t)
    if seed is not None:
        power *= np.random.default_rng(seed).standard_normal(t.size) ** 2
    return np.concatenate((np.ones(round(0.04 * FS)), power))


@pytest.mark.parametrize("rate", [-5.0, 0.0, 3.45, 13.8, 60.0])
def test_the_rate_of_an_exponential_is_read_off_its_centre_of_gravity(
    rate: float,
) -> None:
    """The one rate that puts it in the middle of the stretch once undone."""
    power = decaying_power(rate, 0.5)
    cut = _cut_decay.CutDecay((power, 0.25 * power), 0, FS)
    rates = cut._rates(cut.power, power.size, FS / 2)
    assert rates is not None
    slack = 0.05 + 0.002 * abs(rate)
    assert rates.whole.found == pytest.approx(rate, abs=slack)
    assert rates.early.found == pytest.approx(rate, abs=slack)
    assert rates.late.found == pytest.approx(rate, abs=slack)


def test_the_rate_of_a_noise_scatters_as_its_degrees_of_freedom_say() -> None:
    """The root of 24 over them, over the length, as found over 400 noises.

    0.25 s of white noise at 16 kHz in two ears hold 4000 samples each, one degree of
    freedom a sample, in a bandwidth of 8 kHz.
    """
    found = []
    for seed in range(400):
        ears = tuple(decaying_power(7.0, 0.25, seed=2 * seed + k) for k in (0, 1))
        cut = _cut_decay.CutDecay((ears[0], ears[1]), 0, FS)
        rates = cut._rates(cut.power, ears[0].size, FS / 2)
        assert rates is not None
        found.append(rates.whole.found)
    expected = math.sqrt(24.0 / 8000.0) / 0.25
    assert _cut_decay._scatter(0.25, 8000.0, 2) == pytest.approx(expected)
    assert np.mean(found) == pytest.approx(7.0, abs=4.0 * expected / 20.0)
    assert np.std(found) == pytest.approx(expected, rel=0.15)


def test_the_share_of_a_tail_is_what_the_exponential_still_holds() -> None:
    """exp(-k D) of the energy of a decay of rate k lies past D after it starts."""
    rate, seconds = 6.9, 0.3
    power = decaying_power(rate, seconds)
    first = round(0.04 * FS)
    cut = _cut_decay.CutDecay((power, 4.0 * power), 0, FS)
    tail = cut.lost(cut.power, (first, power.size), 355.0)
    assert tail is not None
    left = math.exp(-rate * seconds)
    assert tail.lost == pytest.approx(left, rel=0.01)
    assert tail.held == pytest.approx(1.0 - left, rel=0.01)
    assert tail.held_dof == pytest.approx(2.0 * 355.0 * seconds)
    assert tail.tail_dof == pytest.approx(4.0 * 355.0 / rate, rel=0.01)


def test_a_response_that_keeps_a_level_is_not_read_as_decaying() -> None:
    """A decay that meets its noise half way goes on no longer; one that does not, does."""
    falling = [decaying_power(20.0, 0.8, seed=seed) for seed in (1, 2)]
    flat = [
        ear
        + math.exp(-8.0) * np.random.default_rng(seed).standard_normal(ear.size) ** 2
        for seed, ear in enumerate(falling, 3)
    ]
    for ears, goes_on in ((falling, True), (flat, False)):
        cut = _cut_decay.CutDecay((ears[0], ears[1]), 0, FS)
        assert cut.goes_on(ears, ears[0].size, FS / 2) is goes_on


def in_stretches(*stretches: tuple[float, float]) -> NDArray[np.float64]:
    """40 ms at a power of one, and then each rate for so many seconds."""
    rates = [np.zeros(round(0.04 * FS))]
    rates += [np.full(round(seconds * FS), rate) for rate, seconds in stretches]
    return np.exp(-np.cumsum(np.concatenate(rates)) / FS)


#: What a band does in the 0.8 s the response falls in at 10/s, over the 707 Hz of an
#: octave, and whether it has settled by then. By two standard deviations it has to be
#: shown to fall at less than 5/s from 0.4 s on, of 0.44 s in which the rate scatters by
#: 0.32/s, and over the 0.4 s of the second half to fall at less by its best estimate.
#: By one standard deviation it has to leave room for the 0.69/s of half a T of 10 s.
SETTLED = {
    "keeps its level": ([(30.0, 0.36), (0.0, 0.44)], True),
    "falls with the response": ([(30.0, 0.36), (10.0, 0.44)], False),
    "falls too fast to tell": ([(30.0, 0.36), (4.8, 0.44)], False),
    "falls as a slow decay": ([(30.0, 0.36), (3.0, 0.44)], False),
    "falls by one deviation": ([(30.0, 0.36), (1.2, 0.44)], False),
    "falls within one": ([(30.0, 0.36), (0.9, 0.44)], True),
    "rises and falls again": ([(30.0, 0.36), (-15.0, 0.16), (10.0, 0.28)], False),
}


@pytest.mark.parametrize(("band", "settled"), SETTLED.values(), ids=SETTLED.keys())
def test_a_band_settles_by_its_own_rate_while_the_response_falls(
    band: list[tuple[float, float]], *, settled: bool
) -> None:
    """A level met 0.4 s after the direct sound, in a response that decays on."""
    response, power = in_stretches((10.0, 0.8)), in_stretches(*band)
    cut = _cut_decay.CutDecay((response, response), 0, FS)
    stretch = round(0.4 * FS), power.size
    for early in (True, False):
        found = cut.has_settled((power, power), stretch, 707.0, early=early)
        assert found is settled


def test_a_band_is_not_said_to_settle_over_what_it_falls_through_before() -> None:
    """At 30/s up to the level and at none after it, it falls by 17/s over the record."""
    response = in_stretches((10.0, 0.8))
    power = in_stretches((30.0, 0.36), (0.0, 0.44))
    cut = _cut_decay.CutDecay((response, response), 0, FS)
    for met, settled in ((0.4, True), (0.0, False)):
        stretch = round(met * FS), power.size
        found = cut.has_settled((power, power), stretch, 707.0, early=True)
        assert found is settled


def test_a_level_met_early_is_held_against_the_rate_of_the_whole_record() -> None:
    """Early reflections make the first half of a response steeper than its decay.

    It falls at 24/s for 0.3 s and at 2/s for 0.5 s: at 20/s over its first half, and at
    just under 10/s over the whole. Over the last 0.2 s the rate of a band 89 Hz wide
    scatters by 2.9/s, so one that keeps its level is shown to fall less than half as
    fast as the first half, and not as the whole.
    """
    response = in_stretches((24.0, 0.3), (2.0, 0.5))
    power = in_stretches((0.0, 0.8))
    cut = _cut_decay.CutDecay((response, response), 0, FS)
    stretch = power.size - round(0.2 * FS), power.size
    assert cut.has_settled((power, power), stretch, 89.0, early=False)
    assert not cut.has_settled((power, power), stretch, 89.0, early=True)


def test_a_band_that_falls_at_the_end_has_not_settled() -> None:
    """Late reflections hold its level up, and it decays at 10/s once they are over.

    It rises at 10/s for as long as it falls, and is level over the two together.
    """
    response = in_stretches((10.0, 0.76))
    cut = _cut_decay.CutDecay((response, response), 0, FS)
    for falls, settled in ((10.0, False), (0.0, True)):
        power = in_stretches((-falls, 0.38), (falls, 0.38))
        stretch = round(0.04 * FS), power.size
        for early in (True, False):
            found = cut.has_settled((power, power), stretch, 707.0, early=early)
            assert found is settled


def test_a_stretch_too_short_to_tell_does_not_settle() -> None:
    """Ten samples after the level the band met."""
    response, power = in_stretches((10.0, 0.8)), in_stretches((0.0, 0.8))
    cut = _cut_decay.CutDecay((response, response), 0, FS)
    stretch = power.size - 10, power.size
    assert not cut.has_settled((power, power), stretch, 707.0, early=True)


@pytest.mark.parametrize(
    ("first", "then", "keeps", "falls"),
    [
        (20.0, 0.0, True, False),
        (20.0, -10.0, False, False),
        (10.0, 10.0, False, True),
        (-10.0, -10.0, True, False),
    ],
    ids=["meets a level", "rises again", "falls on", "never falls"],
)
def test_what_a_response_does_in_its_second_half_says_if_it_keeps_a_level(
    first: float, then: float, *, keeps: bool, falls: bool
) -> None:
    """Half a second at one rate and half a second at another, in both ears.

    One that rises again holds a sound that came late, a reflection where the record
    is short, and no steady background.
    """
    at_first = [decaying_power(first, 0.5, seed=seed) for seed in (1, 2)]
    later = [
        math.exp(-0.54 * first)
        * np.exp(-then * np.arange(FS // 2) / FS)
        * np.random.default_rng(seed).standard_normal(FS // 2) ** 2
        for seed in (3, 4)
    ]
    ears = [np.concatenate(both) for both in zip(at_first, later, strict=True)]
    cut = _cut_decay.CutDecay((ears[0], ears[1]), 0, FS)
    assert cut.keeps_a_level is keeps
    assert cut.is_shown_to_fall is falls


def test_a_stretch_too_short_to_tell_shows_nothing() -> None:
    """Ten samples past the 40 ms: no level kept, no fall shown, and no tail told."""
    ears = decaying_power(7.0, 10.0 / FS), decaying_power(7.0, 10.0 / FS)
    cut = _cut_decay.CutDecay(ears, 0, FS)
    assert cut.goes_on(ears, ears[0].size, FS / 2)
    assert not cut.keeps_a_level
    assert not cut.is_shown_to_fall
    assert cut.lost(ears, (0, ears[0].size), FS / 2) is None


def test_a_band_takes_the_rate_of_the_response_where_its_own_says_little() -> None:
    """The mean of the two weighted by the inverse of each variance, by hand.

    A band of 4/s and 3/s of scatter in a response of 6/s, half of which is its spread:
    (4/9 + 6/9) / (1/9 + 1/9) = 5/s. A response that does not fall says nothing.
    """
    assert _cut_decay._between(4.0, 3.0, 6.0) == pytest.approx(5.0)
    assert _cut_decay._between(4.0, 3.0, -6.0) == pytest.approx(4.0)


def test_a_rate_is_read_up_to_the_last_sample_both_ears_hold() -> None:
    """An ear that ends before the other says nothing of the rate after its end."""
    power = decaying_power(6.9, 0.5)
    for short in (round(0.2 * FS), power.size - round(0.3 * FS) - 1):
        ears = power, power[:short]
        both = power[:short], power[:short]
        expected = _cut_decay.CutDecay(both, 0, FS)._rates(both, short, FS / 2)
        for held in (ears, ears[::-1]):
            cut = _cut_decay.CutDecay((held[0], held[1]), 0, FS)
            assert cut._rates(held, power.size, FS / 2) == expected


def test_two_ears_that_lack_different_shares_lose_correlation_to_it() -> None:
    """Of one ear a tenth is missing and of the other a half, by hand.

    The window weighs the root of 0.9 x 0.5 and the tail that of 0.1 x 0.5: 0.6708 and
    0.2236. With a tail of the coefficient of the window, 0.6, the whole reads 0.5367, and
    not 0.6. Where both lack one share the two weights make one and nothing moves.
    """
    endless = math.inf
    apart = _cut_decay.LostTail(math.sqrt(0.45), math.sqrt(0.05), endless, endless)
    assert apart.joined(0.6, 0.6) == pytest.approx(0.53666, abs=1e-5)
    assert apart.expected(0.6, 0.6) == pytest.approx(0.06334, abs=1e-5)
    assert apart.bound(0.6, 0.6) == pytest.approx(0.06334, abs=1e-5)
    alike = _cut_decay.LostTail(0.7, 0.3, endless, endless)
    assert alike.expected(0.6, 0.6) == pytest.approx(0.0, abs=1e-12)
    assert alike.bound(0.6, 0.4) == pytest.approx(0.3 * 0.2)
