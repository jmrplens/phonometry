#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What an analysis of a room response computes, counted and not timed.

The cost of reading a record is the number of samples its bands are smoothed,
filtered and turned into levels on, and that number is the same on every machine.
A band is read once, a question about the whole record is answered once, and the
record is transformed once for the bands whose filters are of about one length,
whatever asks for them: these tests count that on one synthetic record, a decay of
1 s in 3 s with a background 60 dB down, and on the same one with a second sound in
its last second, a noise that lasts to its end or a source that rings, and fail where a rule added later
reads them again. The questions of the record are counted each by itself, for one of
them asked again in every band is lost in the sum of the others.

The counts are taken through the private functions that do the work. Each is
required to be over zero where the analysis cannot do without it, so that a
function renamed or no longer called fails the test and does not pass it for free.
"""

from __future__ import annotations

import gc
import threading
import warnings
import weakref
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING, NamedTuple, TypedDict

import numpy as np
import pytest
from scipy import fft, signal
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


def ending_in_another_noise(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same with a noise from 2 s on, 10 dB down, that lasts to the end.

    Each band rises to it, and is read as that of the record cut before it.
    """
    second = 2 * FS
    noise = 0.3 * np.random.default_rng(5).standard_normal(x.size - second)
    return np.concatenate((x[:second], x[second:] + noise))


def holding_a_sound_that_stops(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same with a noise from 0.7 s to 1.3 s, 40 dB down, 20 dB over the background.

    Its broadband sound stops there, and each band is read to that noise, the
    background it met.
    """
    held = 0.01 * np.random.default_rng(5).standard_normal(round(0.6 * FS))
    first = round(0.7 * FS)
    last = first + held.size
    return np.concatenate((x[:first], x[first:last] + held, x[last:]))


def over_a_background_that_falls(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same with a noise 50 dB down up to 1.4 s, 10 dB over the background.

    The octaves at 125 Hz and 250 Hz, which show no fall of it, ask the others for it:
    those over them, which the same analysis has read by then.
    """
    louder = 10.0 ** (-50.0 / 20.0) * np.random.default_rng(5).standard_normal(x.size)
    louder[round(1.4 * FS) :] = 0.0
    return x + louder


def heard_through_a_resonance(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same 80 ms after a direct sound, through a source that rings at 1 kHz.

    With Q = 12 the direct sound rings 60 dB down in 26 ms: it is told from a decay
    in the octaves at 500 Hz, 2 kHz and 4 kHz, which are filtered for it, once each.
    """
    before, gap = round(0.1 * FS), round(0.08 * FS)
    y = np.zeros(before + x.size)
    y[before] = 30.0
    y[before + gap :] = x[: x.size - gap]
    numerator, denominator = signal.iirpeak(1000.0, 12.0, fs=FS)
    rung = 0.5 * y + signal.lfilter(numerator, denominator, y)
    return rung + 1e-3 * np.random.default_rng(5).standard_normal(y.size)


def cut_at_its_sound_on_an_offset(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """The same from its direct sound on, with a constant 26 dB down on every sample.

    It holds no background to read the constant against. What it would move is asked
    with the constant left in, which reads the energy of every band once more.
    """
    return x[round(0.02 * FS) :] + 0.3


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


class _CountedTransforms:
    """scipy.fft, but for its real transforms, which add the samples they are of."""

    def __init__(self, done: Counter[str]) -> None:
        self._done = done

    def __getattr__(self, name: str) -> object:
        return getattr(fft, name)

    def rfft(self, rows: NDArray[np.float64], size: int, axis: int = -1) -> object:
        self._done["samples transformed"] += size * rows.size // rows.shape[axis]
        return fft.rfft(rows, size, axis=axis)

    def irfft(self, rows: NDArray[np.complex128], size: int, axis: int = -1) -> object:
        self._done["samples transformed"] += size * rows.size // rows.shape[axis]
        return fft.irfft(rows, size, axis=axis)


class _CountedConvolutions:
    """scipy.signal, but for the convolutions, which are counted if of a whole record.

    The shortest of them, the free-field reference of the sound strength, is of 1.2 s.
    The samples before the direct sound, and a window, are of 1 s at most.
    """

    def __init__(self, done: Counter[str]) -> None:
        self._done = done

    def __getattr__(self, name: str) -> object:
        return getattr(signal, name)

    def oaconvolve(
        self, x: NDArray[np.float64], kernel: NDArray[np.float64], mode: str
    ) -> object:
        self._done["convolutions of a whole record"] += x.size > FS
        return signal.oaconvolve(x, kernel, mode=mode)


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
    monkeypatch.setattr(_decay, "fft", _CountedTransforms(counted))
    monkeypatch.setattr(_decay, "signal", _CountedConvolutions(counted))
    return counted


#: What is counted, in the order of the limits of :data:`WORK`. The levels are the
#: samples turned into dB for each sample of the record and band, the samples transformed
#: are those of each sample and band too, and the filterings those of each band; the
#: rest are of the whole call. Readings, questions, filterings, designs and convolutions
#: are limited to what they are; levels, lines, cells and samples transformed, which
#: follow the samples, to a tenth or more over it. A design past the bank of the call
#: is of an octave the direct sound of the record is looked for in.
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
    "samples transformed",
    "convolutions of a whole record",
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
        most=(4.0, 9, 2, 1, 1, 16, 270, 2, 1, 4.6, 0),
    ),
    "room parameters in thirds": _Work(
        lambda x, _: room.room_parameters(x, FS, **THIRDS),
        bands=24,
        most=(4.0, 25, 2, 1, 1, 44, 520, 2, 1, 4.7, 0),
    ),
    "room parameters, broadband": _Work(
        lambda x, _: room.room_parameters(x, FS, limits=None),
        bands=1,
        most=(6.0, 2, 2, 1, 1, 4, 0, 0, 0, 0, 0),
    ),
    "room parameters of a record that sounds again": _Work(
        lambda x, _: room.room_parameters(sounding_again(x), FS, **OCTAVES),
        bands=8,
        most=(4.0, 18, 3, 2, 2, 39, 430, 3, 1, 7.8, 0),
    ),
    "room parameters of a record that ends in another noise": _Work(
        lambda x, _: room.room_parameters(ending_in_another_noise(x), FS, **OCTAVES),
        bands=8,
        most=(14.0, 26, 10, 8, 9, 42, 440, 5, 1, 7.7, 0),
    ),
    "room parameters of a record that holds a sound that stops": _Work(
        lambda x, _: room.room_parameters(holding_a_sound_that_stops(x), FS, **OCTAVES),
        bands=8,
        most=(4.0, 17, 2, 1, 1, 35, 290, 2.5, 2, 4.6, 0),
    ),
    "room parameters of a record whose background falls": _Work(
        lambda x, _: room.room_parameters(
            over_a_background_that_falls(x), FS, **OCTAVES
        ),
        bands=8,
        most=(5.0, 17, 2, 1, 1, 35, 110, 2, 1, 4.6, 0),
    ),
    "room parameters of a hall heard through a resonance": _Work(
        lambda x, _: room.room_parameters(heard_through_a_resonance(x), FS, **OCTAVES),
        bands=8,
        most=(4.0, 10, 2, 1, 1, 33, 220, 2.5, 5, 4.7, 0),
    ),
    "room parameters of a record on an offset": _Work(
        lambda x, _: room.room_parameters(
            cut_at_its_sound_on_an_offset(x), FS, **OCTAVES
        ),
        bands=8,
        most=(4.7, 25, 3, 0, 1, 45, 660, 4.0, 1, 9.2, 0),
    ),
    "sound strength": _Work(
        lambda x, _: room.sound_strength(x, x[: round(1.2 * FS)], FS, **OCTAVES),
        bands=8,
        most=(4.0, 18, 4, 2, 2, 27, 670, 2, 2, 6.5, 0),
    ),
    "lateral energy fraction": _Work(
        lambda x, y: room.early_lateral_energy_fraction(y, x, FS, **OCTAVES),
        bands=8,
        most=(5.0, 19, 5, 3, 3, 32, 530, 3, 1, 9.2, 0),
    ),
    "interaural cross-correlation": _Work(
        lambda x, y: room.interaural_cross_correlation(x, y, FS, **OCTAVES),
        bands=8,
        most=(5.0, 20, 6, 4, 4, 34, 530, 3, 1, 9.2, 0),
    ),
    "stage support": _Work(
        lambda x, _: room.stage_support(x, FS),
        bands=4,
        most=(4.0, 5, 2, 1, 1, 12, 140, 2, 1, 4.8, 0),
    ),
}


@pytest.mark.parametrize("name", list(WORK))
@pytest.mark.filterwarnings(
    "ignore:The response sounds again",
    "ignore:.*band rises",
    "ignore:The record holds no background before its direct sound and ends on",
)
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
    did["samples transformed"] /= x.size * work.bands
    did["filterings"] /= work.bands
    outside = {
        kind: (least[kind], count, most[kind])
        for kind, count in did.items()
        if not least[kind] <= count <= most[kind]
    }
    assert not outside


def test_two_ears_cut_while_they_decay_ask_no_more_of_the_record(
    done: Counter[str],
) -> None:
    """Whether a band ends as it decays is told from what its analysis has read.

    The two ears are cut 0.3 s after their direct sound, after half a second of
    background. Each question of the record is asked once for an ear or a part of it,
    as of the whole one, and each band is filtered once more, for the correlation of
    the second half of its window.
    """
    x = decaying(1.0, 3.0)[: round(0.32 * FS)]
    before = 1e-3 * np.random.default_rng(3).standard_normal((2, FS // 2))
    left = np.concatenate((before[0], x))
    right = np.concatenate((before[1], 0.4 * np.roll(x, 5) + 0.1 * x))
    room.interaural_cross_correlation(left, right, FS, **OCTAVES)
    done.clear()
    room.interaural_cross_correlation(left, right, FS, **OCTAVES)
    assert 16 <= done["band readings"] <= 24
    assert done["questions of the background before"] <= 6
    assert done["questions of the offset"] <= 4
    assert done["questions of the arrivals"] <= 4
    assert done["filterings"] <= 6 * 8


def ending_where_each_low_band_starts_again(
    fs: int, seconds: float, seed: int
) -> NDArray[np.float64]:
    """A decay over a noise that stops and starts again, at another time in each band.

    Of the one-third octaves from 31.5 Hz to 1 kHz, over a steady noise from 1.5 kHz up:
    each of them rises to the noise it ends in, and is read as the record cut before it.
    """
    rng = np.random.default_rng(seed)
    at = np.arange(round(seconds * fs)) / (fs * seconds)
    x = rng.standard_normal(at.size) * 10.0 ** (-30.0 * at)
    for third in range(16):
        centre = 31.5 * 2.0 ** (third / 3.0)
        edges = np.array([centre / 2.0 ** (1 / 6), centre * 2.0 ** (1 / 6)])
        band = signal.butter(3, edges, "bandpass", fs=fs, output="sos")
        noise = signal.sosfilt(band, rng.standard_normal(x.size))
        quiet = (at > 0.3) & (at < 0.55 + 0.3 * rng.random())
        level = np.where(quiet, -52.0, -40.0) + 10.0 * np.log10(400.0 / centre)
        x += noise * 10.0 ** (level / 20.0)
    high = signal.butter(6, 1500.0, "highpass", fs=fs, output="sos")
    x += 1e-2 * signal.sosfilt(high, rng.standard_normal(x.size))
    before = 10.0 ** (-75.0 / 20.0) * rng.standard_normal(fs // 4)
    return np.concatenate((before, x))


def test_a_band_cut_for_itself_does_not_have_the_others_filtered(
    done: Counter[str],
) -> None:
    """The part of a record that one band is read on is read for that band alone.

    The low ones of 25 one-third octaves are cut at a sample of their own, some at two:
    four or five readings for each band of the record in all. To ask the others on each
    part where their background falls would read all of them on it, over 400 times.

    The bands are read from the highest down, and the warning names the lowest of those
    that rise all the same, the first of the analysis.
    """
    x = ending_where_each_low_band_starts_again(16000, 6.0, 3)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        room.room_parameters(x, 16000, limits=(25.0, 6300.0), fraction=3)
    assert str(caught[0].message).startswith("The 25 Hz band rises")
    assert 25 < done["band readings"] <= 122
    assert 25 < done["filterings"] <= 177


@pytest.mark.parametrize("held", [None, 0])
def test_the_bands_read_for_a_fall_are_those_whose_turn_comes_next(
    held: int | None, done: Counter[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A band asks those over it, which are read already, however long the record.

    The readings of the bands read ahead are kept up to 64 MB, which 24 one-third
    octaves of 48 kHz fill in 2.3 s of record. With none kept, as past that, no more
    bands are read than with all of them.
    """
    if held is not None:
        monkeypatch.setattr(_decay, "_BYTES_OF_BANDS_HELD", held)
    x = over_a_background_that_falls(decaying(1.0, 3.0))
    room.room_parameters(x, FS, **THIRDS)
    done.clear()
    room.room_parameters(x, FS, **THIRDS)
    assert 24 <= done["band readings"] <= 45


#: What holds the samples of a record, their transform and the products of its bands.
OF_A_RECORD = {"GivenRecord", "CentredRecord", "BandIncrements", "_RecordTransform"}


@pytest.mark.parametrize("name", list(WORK))
@pytest.mark.filterwarnings(
    "ignore:The response sounds again",
    "ignore:.*band rises",
    "ignore:The record holds no background before its direct sound and ends on",
)
@pytest.mark.usefixtures("collected_cycles")
def test_nothing_of_a_record_outlives_its_analysis(name: str) -> None:
    """What the analysis keeps of a record goes when it ends, with no collector.

    A record that its own increments point back to would stay until the garbage
    collector passes, with several times its size of arrays. The fixture sets aside
    what other tests left, so the objects listed are those of this analysis.
    """
    assert all(hasattr(_decay, kind) for kind in OF_A_RECORD)
    x = decaying(1.0, 3.0)
    gc.disable()
    try:
        WORK[name].analysis(x, 0.4 * np.roll(x, 5) + 0.1 * x)
        kinds = {type(each).__name__ for each in gc.get_objects()}
    finally:
        gc.enable()
    assert not kinds & OF_A_RECORD


class _Held:
    """How many of some objects were made, and the most of them alive at once."""

    def __init__(self) -> None:
        self._alive: list[weakref.ref[object]] = []
        self.made = 0
        self.most = 0

    def add(self, thing: object) -> None:
        """One more, just made."""
        self._alive = [each for each in self._alive if each() is not None]
        self._alive.append(weakref.ref(thing))
        self.made += 1
        self.most = max(self.most, len(self._alive))


@pytest.mark.filterwarnings("ignore:.*band rises")
def test_a_part_of_a_record_goes_when_the_next_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bands cut each at a sample of its own hold the arrays of one part at a time.

    Each of the eight octaves of a record that ends in another noise is read as the
    record cut at one or two samples of its own. The transforms of all those parts
    held together would take five times the memory of the analysis. Beside the whole
    record there are the part being read and the one before it, which the reading
    lets go of. The transforms, which take the most, are never those of two at once:
    the record lets go of its own while a part is read, and the part when it is.
    """
    records, transforms = _Held(), _Held()
    centred, transform = _decay.CentredRecord, fft.rfft

    def followed(
        x: NDArray[np.float64], start: int, offset: float
    ) -> _decay.CentredRecord:
        record = centred(x, start, offset)
        records.add(record)
        return record

    def followed_transform(
        rows: NDArray[np.float64], size: int, axis: int = -1
    ) -> NDArray[np.complex128]:
        spectra = np.asarray(transform(rows, size, axis=axis))
        if rows.ndim == 2:
            transforms.add(spectra)
        return spectra

    monkeypatch.setattr(_decay, "CentredRecord", followed)
    monkeypatch.setattr(fft, "rfft", followed_transform)
    room.room_parameters(ending_in_another_noise(decaying(1.0, 3.0)), FS, **OCTAVES)
    assert records.made > 8
    assert records.most <= 3
    assert transforms.made > 8
    assert transforms.most == 1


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
