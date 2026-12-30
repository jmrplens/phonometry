#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What an analysis of a room response computes, counted and not timed.

The cost of reading a record is the number of samples its bands are smoothed,
filtered and turned into levels on, and that number is the same on every machine.
A band is read once and a question about the whole record is answered once,
whatever asks for them: these tests count both on one synthetic record, a decay of
1 s in 3 s with a background 60 dB down, and on the same one with a second sound in
its last second, and fail where a rule added later reads them again. The questions
of the record are counted each by itself, for one of them asked again in every band
is lost in the sum of the others.

The counts are taken through the private functions that do the work. Each is
required to be over zero where the analysis cannot do without it, so that a
function renamed or no longer called fails the test and does not pass it for free.
"""

from __future__ import annotations

import threading
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, NamedTuple, TypedDict

import numpy as np
import pytest
from signal_contract import assert_same

from phonometry import room
from phonometry.room import _decay, _shared

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

FS = 48000


def decaying(
    t60: float, seconds: float, fs: int = FS, seed: int = 11
) -> NDArray[np.float64]:
    """Noise that decays from a direct sound at 20 ms, 60 dB over its background."""
    rng = np.random.default_rng(seed)
    size, first = round(seconds * fs), round(0.02 * fs)
    times = np.arange(size - first) / fs
    x = 1e-3 * rng.standard_normal(size)
    x[first:] += 10.0 ** (-3.0 * times / t60) * rng.standard_normal(times.size)
    x[first] += 6.0
    return x


def sounding_again(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same with a second sound at 2 s, 20 dB down, that dies away in 0.3 s.

    Its bands are read again as those of the record cut before it.
    """
    rng = np.random.default_rng(5)
    second = 2 * FS
    times = np.arange(x.size - second) / FS
    later = 0.1 * 10.0 ** (-3.0 * times / 0.3) * rng.standard_normal(times.size)
    return np.concatenate((x[:second], x[second:] + later))


class _CountedNumpy:
    """numpy, but for ``log10``, which adds the samples it is given."""

    def __init__(self, done: Counter[str]) -> None:
        self._done = done

    def __getattr__(self, name: str) -> object:
        return getattr(np, name)

    def log10(
        self, values: NDArray[np.float64], out: NDArray[np.float64] | None = None
    ) -> NDArray[np.float64]:
        self._done["levels"] += np.size(values)
        return np.asarray(np.log10(values, out=out))


@pytest.fixture
def done(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """What the analyses made in a test compute, by the kind of work."""
    counted: Counter[str] = Counter()

    def count(owner: object, name: str, kind: str) -> None:
        inner = getattr(owner, name)

        def outer(*args: object, **options: object) -> object:
            counted[kind] += 1
            return inner(*args, **options)

        monkeypatch.setattr(owner, name, outer)

    count(_decay, "_read_band", "band readings")
    count(_decay, "_median_power", "questions of the background before")
    count(_decay._AboutItsOffset, "of", "questions of the offset")
    count(_decay, "ends_in_arrivals", "questions of the arrivals")
    count(_decay, "_decay_line", "decay lines")
    count(_decay, "_levels_that_fall_at", "cells searched for a fall")
    count(_shared.BandBank, "filter", "filterings")
    count(_shared, "OctaveFilterBank", "designs")
    monkeypatch.setattr(_decay, "np", _CountedNumpy(counted))
    return counted


#: What is counted, in the order of the limits of :data:`WORK`. The levels are the
#: samples turned into dB for each sample of the record and band, and the filterings
#: those of each band; the rest are of the whole call. Readings, questions,
#: filterings and designs are limited to what they are; levels, lines and cells, which
#: follow the samples, to a tenth or more over it.
KINDS = (
    "levels",
    "band readings",
    "questions of the background before",
    "questions of the offset",
    "questions of the arrivals",
    "decay lines",
    "cells searched for a fall",
    "filterings",
    "designs",
)


class _Work(NamedTuple):
    """One analysis, its bands and the most it may do of each of :data:`KINDS`."""

    analysis: Callable[[NDArray[np.float64], NDArray[np.float64]], object]
    bands: int
    most: tuple[float, ...]


class Bands(TypedDict):
    """The bands an analysis is asked for."""

    limits: tuple[float, float]
    fraction: int


OCTAVES: Bands = {"limits": (63.0, 8000.0), "fraction": 1}
THIRDS: Bands = {"limits": (50.0, 10000.0), "fraction": 3}

WORK = {
    "room parameters in octaves": _Work(
        lambda x, _: room.room_parameters(x, FS, **OCTAVES),
        bands=8,
        most=(4.0, 9, 2, 1, 1, 16, 270, 2, 1),
    ),
    "room parameters in thirds": _Work(
        lambda x, _: room.room_parameters(x, FS, **THIRDS),
        bands=24,
        most=(4.0, 25, 2, 1, 1, 44, 520, 2, 1),
    ),
    "room parameters, broadband": _Work(
        lambda x, _: room.room_parameters(x, FS, limits=None),
        bands=1,
        most=(6.0, 2, 2, 1, 1, 4, 0, 0, 0),
    ),
    "room parameters of a record that sounds again": _Work(
        lambda x, _: room.room_parameters(sounding_again(x), FS, **OCTAVES),
        bands=8,
        most=(4.0, 18, 3, 2, 2, 39, 350, 3, 1),
    ),
    "sound strength": _Work(
        lambda x, _: room.sound_strength(x, x[: round(1.2 * FS)], FS, **OCTAVES),
        bands=8,
        most=(4.0, 18, 4, 2, 2, 27, 670, 2, 2),
    ),
    "lateral energy fraction": _Work(
        lambda x, y: room.early_lateral_energy_fraction(y, x, FS, **OCTAVES),
        bands=8,
        most=(5.0, 19, 5, 3, 3, 32, 530, 3, 1),
    ),
    "interaural cross-correlation": _Work(
        lambda x, y: room.interaural_cross_correlation(x, y, FS, **OCTAVES),
        bands=8,
        most=(5.0, 20, 6, 4, 4, 34, 530, 3, 1),
    ),
    "stage support": _Work(
        lambda x, _: room.stage_support(x, FS),
        bands=4,
        most=(4.0, 5, 2, 1, 1, 12, 140, 2, 1),
    ),
}


@pytest.mark.parametrize("name", list(WORK))
@pytest.mark.filterwarnings("ignore:The response sounds again")
def test_a_band_and_a_record_are_read_once(name: str, done: Counter[str]) -> None:
    """The second call, with the filters of the first at hand, does no more than this."""
    work = WORK[name]
    x = decaying(1.0, 3.0)
    lateral = 0.4 * np.roll(x, 5) + 0.1 * x
    work.analysis(x, lateral)
    done.clear()
    work.analysis(x, lateral)
    most = dict(zip(KINDS, work.most, strict=True))
    least = {kind: min(limit, 1) for kind, limit in most.items()}
    least |= {"band readings": work.bands, "designs": most["designs"]}
    did = {kind: float(done[kind]) for kind in KINDS}
    did["levels"] /= x.size * work.bands
    did["filterings"] /= work.bands
    outside = {
        kind: (least[kind], count, most[kind])
        for kind, count in did.items()
        if not least[kind] <= count <= most[kind]
    }
    assert not outside


#: The analyses that filter a response into bands, asked for one of 8 kHz and up
#: where the rate is 16 kHz.
AT_16_KHZ: dict[str, Callable[[NDArray[np.float64], float], object]] = {
    "room_parameters": lambda x, fs: room.room_parameters(
        x, fs, limits=(63.0, 16000.0)
    ),
    "decay_time": lambda x, fs: room.decay_time(x, fs, limits=(63.0, 16000.0)),
    "sound_pressure_exposure_level": lambda x, fs: room.sound_pressure_exposure_level(
        x, fs, limits=(125.0, 8000.0)
    ),
    "sound_strength": lambda x, fs: room.sound_strength(
        x, x, fs, limits=(125.0, 8000.0)
    ),
    "early_lateral_energy_fraction": lambda x, fs: room.early_lateral_energy_fraction(
        0.4 * x, x, fs, limits=(125.0, 8000.0)
    ),
    "late_lateral_sound_level": lambda x, fs: room.late_lateral_sound_level(
        x, 0.4 * x, x, fs, limits=(125.0, 8000.0)
    ),
    "interaural_cross_correlation": lambda x, fs: room.interaural_cross_correlation(
        x, 0.9 * x, fs, limits=(125.0, 8000.0)
    ),
}


@pytest.mark.parametrize("name", list(AT_16_KHZ))
def test_a_band_the_rate_cannot_hold_is_told_of_at_every_call(name: str) -> None:
    """What a design warns of is said again when the design is at hand.

    The filter of a band is kept for the next analysis at the same rate. The set of
    bands is laid out each time, for it is there that the 8 kHz octave of a response
    sampled at 16 kHz is left out and named.
    """
    x = decaying(0.5, 1.0, 16000)
    said = []
    for _ in range(2):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            AT_16_KHZ[name](x, 16000)
        said.append([str(item.message) for item in caught])
    assert any("cannot hold" in message for message in said[0]), said[0]
    assert said[1] == said[0]


#: Those and the two whose bands are not asked for as limits.
IN_BANDS = AT_16_KHZ | {
    "stage_support": room.stage_support,
    "decay_curve": lambda x, fs: room.decay_curve(x, fs, band=1000.0),
}


@pytest.mark.parametrize("name", list(IN_BANDS))
@pytest.mark.filterwarnings("ignore:.*cannot hold")
def test_a_rate_in_an_array_of_no_dimension_reads_as_the_number(name: str) -> None:
    """The rate of a response kept with numpy.savez comes back as ``array(16000)``."""
    x = decaying(0.5, 1.2, 16000)
    assert_same(IN_BANDS[name](x, np.array(16000)), IN_BANDS[name](x, 16000))


def test_responses_analysed_at_once_read_as_one_after_another(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Six responses at three rates in four threads, with no filter kept before."""
    rates = (48000, 44100, 16000)
    responses = [
        (decaying(0.2 + 0.1 * index, 0.8, rates[index % 3], seed=index), index)
        for index in range(6)
    ]

    def analysed(response: tuple[NDArray[np.float64], int]) -> object:
        x, index = response
        return room.room_parameters(x, rates[index % 3], limits=(125.0, 4000.0))

    one_by_one = [analysed(response) for response in responses]
    _shared._one_band_bank.cache_clear()
    monkeypatch.setattr(_decay, "_BAND_KERNELS", _shared.ArrayCache(32_000_000))
    with ThreadPoolExecutor(4) as pool:
        at_once = list(pool.map(analysed, responses, timeout=100.0))
    for alone, together in zip(one_by_one, at_once, strict=True):
        assert_same(together, alone)


def test_the_kernel_of_a_band_is_kept_for_its_rate_and_width() -> None:
    """One array for the same band of two banks, and another at another rate.

    It is shared, so nobody can write in it.
    """
    octaves, again = (_shared.BandBank(48000, (125.0, 4000.0), 1) for _ in range(2))
    kernel = _decay.band_kernel(octaves, 3)
    assert _decay.band_kernel(again, 3) is kernel
    assert not kernel.flags.writeable
    third = _shared.BandBank(48000, (950.0, 1050.0), 3)
    assert third.frequencies[0] == pytest.approx(octaves.frequencies[3])
    assert _decay.band_kernel(third, 0).size > 2 * kernel.size
    slower = _shared.BandBank(44100, (125.0, 4000.0), 1)
    assert _decay.band_kernel(slower, 3) is not kernel


def test_the_arrays_kept_are_the_last_used_up_to_their_size() -> None:
    """Of arrays of 80 bytes, three fit in 250, and one of 800 is not kept."""
    computed: list[str] = []

    def ask(key: str, size: int = 10) -> NDArray[np.float64]:
        def compute() -> NDArray[np.float64]:
            computed.append(key)
            return np.zeros(size)

        return kept.get(key, compute)

    kept = _shared.ArrayCache(250)
    for key in ("a", "b", "c", "a", "d", "a", "c", "b"):
        ask(key)
    assert computed == ["a", "b", "c", "d", "b"]
    assert ask("long", 100).size == 100
    assert ask("long", 100).size == 100
    ask("b")
    assert computed == ["a", "b", "c", "d", "b", "long", "long"]


def test_an_array_two_threads_miss_together_is_kept_once() -> None:
    """Both compute it, and it takes its 80 bytes of the 250 once.

    Two more of 80 bytes fit beside it, which they would not if it were counted
    twice.
    """
    kept = _shared.ArrayCache(250)
    both = threading.Barrier(2)

    def missed_by_both() -> NDArray[np.float64]:
        both.wait(timeout=10.0)
        return np.zeros(10)

    with ThreadPoolExecutor(2) as pool:
        asked = [pool.submit(kept.get, "a", missed_by_both) for _ in range(2)]
        first, second = (answer.result(timeout=20.0) for answer in asked)
    np.testing.assert_array_equal(first, second)
    for key in ("b", "c"):
        kept.get(key, lambda: np.zeros(10))
    assert kept.get("a", lambda: np.ones(10))[0] < 0.5


def test_the_arrays_kept_are_looked_up_under_their_lock() -> None:
    """The key is asked for its hash by every reading and change of the arrays."""
    kept = _shared.ArrayCache(250)
    held: list[bool] = []

    class Key:
        """A key that notes whether the lock was held when it was looked up."""

        def __hash__(self) -> int:
            held.append(kept._lock.locked())
            return 1

    key = Key()
    for _ in range(2):
        kept.get(key, lambda: np.zeros(10))
    assert held
    assert all(held)
