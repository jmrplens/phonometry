#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Readings of a windowed response in a band that holds little beside the rest.

ISO 3382-1:2009, A.3.4 windows the broadband response before the band filter.
Each cut of the window puts a step into every band, and in a band the source
plays nothing in, that step is what the filter delivers. The takes here are
those of a source that rolls off: one decay of T = 1.8 s over a noise 60 dB
under its peak, as it is and through a low-pass filter of the eighth order at
250 Hz or 1 kHz, which takes a band out and leaves the room as it was. What
each band should read is what the take reads before that filter.
"""

from __future__ import annotations

import warnings
from dataclasses import replace
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from scipy import fft, signal

from phonometry import room
from phonometry.room import _decay, _window_cuts, acoustics, auditorium
from phonometry.room._shared import BandBank

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

#: Sample rate of the takes, Hz, and their reverberation time, s.
FS = 48000
T = 1.8
#: Samples of silence before the direct sound and of the decay after it.
PRE, SIZE = FS // 10, 4 * FS
#: ``6.9078``: the decay rate of an amplitude that falls 60 dB in one second.
A60 = 3.0 * np.log(10.0)
#: The octaves of the takes, Hz.
OCTAVES = (63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)
WIDE = (63.0, 8000.0)
#: The readings a window is cut for, with the field of their share.
SHARES = {
    "edt": "edt_cut_share",
    "c50": "c50_cut_share",
    "d50": "c50_cut_share",
    "c80": "c80_cut_share",
    "ts": "ts_cut_share",
}
NAN = float("nan")


def through(x: NDArray[np.float64], low_pass: float | None) -> NDArray[np.float64]:
    """A record through the low-pass filter at ``low_pass`` Hz, or as it is."""
    if low_pass is None:
        return x
    sos = signal.butter(8, low_pass, "low", fs=FS, output="sos")
    return np.asarray(signal.sosfilt(sos, x), dtype=np.float64)


def decay(low_pass: float | None = None, *, noise: float = 1e-3) -> NDArray[np.float64]:
    """One decay over a noise, 60 dB under its peak if not said, at 48 kHz."""
    rng = np.random.default_rng(1)
    t = np.arange(SIZE) / FS
    fall = rng.standard_normal(SIZE) * np.exp(-A60 * t / T)
    x = np.concatenate((np.zeros(PRE), fall / np.max(np.abs(fall))))
    return through(x + noise * rng.standard_normal(x.size), low_pass)


def two_channels(
    low_pass: float | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """An omnidirectional and a figure-of-eight response of one room.

    Two decays that share no sound, the second at half the amplitude with its
    first 5 ms 26 dB down, as a null at the source leaves them, each over a
    noise 60 dB under the peak of the first.
    """
    rng = np.random.default_rng(1)
    fall = np.exp(-A60 * np.arange(SIZE) / FS / T)
    omni = rng.standard_normal(SIZE) * fall
    lateral = 0.5 * rng.standard_normal(SIZE) * fall
    lateral[: round(0.005 * FS)] *= 0.05
    peak = np.max(np.abs(omni))
    first, second = (
        through(
            np.concatenate((np.zeros(PRE), x / peak))
            + 1e-3 * rng.standard_normal(PRE + SIZE),
            low_pass,
        )
        for x in (omni, lateral)
    )
    return first, second


def listened[R](call: Callable[[], R]) -> tuple[R, list[str]]:
    """What a call gives, and what it warns of the cuts of its windows."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        given = call()
    texts = [str(item.message) for item in caught]
    return given, [text for text in texts if "holds too little beside the" in text]


def heard(call: Callable[[], object]) -> list[str]:
    """What a call warns of the cuts of its windows."""
    return listened(call)[1]


def read(
    low_pass: float | None,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The room parameters of a take in its eight octaves, with the warning."""
    x = decay(low_pass)
    return listened(lambda: room.room_parameters(x, FS, limits=WIDE))


# ---------------------------------------------------------------------------
# What a cut delivers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("low_pass", [None, 250.0])
@pytest.mark.parametrize("band", [1, 4])
def test_a_cut_delivers_what_its_two_sides_hold_over_the_whole(
    band: int, low_pass: float | None
) -> None:
    """The leak read from the increments, against each side filtered apart.

    Half of what the band filter delivers of the response up to the cut and of
    it from the cut on, less what it delivers of the two together: at the
    start of the integrals, 5 ms, 50 ms and 80 ms and 1 s after the direct
    sound, in the octaves at 125 Hz and 1 kHz.
    """
    x = decay(low_pass)[: PRE + FS]
    bank = BandBank(FS, WIDE, 1)
    kernel = _decay.band_kernel(bank, band)

    def energy(part: NDArray[np.float64]) -> float:
        return float(np.sum(_decay.early_increments(part, kernel)))

    start = PRE - FS // 1000
    increments = (
        _decay.early_increments(x, kernel),
        _decay.centre_increments(x, kernel, start),
    )
    cuts = _decay.band_cuts(x, kernel, start, increments)
    whole = energy(x[start:])
    before = 0.5 * (energy(x[:start]) + whole - energy(x))
    assert cuts.leak[0] / whole == pytest.approx(before / whole, abs=1e-6)
    for after in (0.005, 0.05, 0.08, 0.9):
        at = PRE + round(after * FS)
        apart = 0.5 * (energy(x[start:at]) + energy(x[at:]) - whole) / whole
        assert cuts.share(at) == pytest.approx(max(apart, 0.0), abs=1e-6, rel=1e-6)


def test_a_cut_outside_the_record_delivers_nothing() -> None:
    cuts = _window_cuts.WindowCuts(
        start=10, held=np.array([4.0, 1.0]), leak=np.array([1.0, -2.0])
    )
    assert [cuts.share(at) for at in (9, 10, 11, 12)] == [0.0, 0.25, 0.0, 0.0]
    assert cuts.share_of_span(12, 20) == pytest.approx(0.0)


def test_a_band_that_holds_nothing_has_no_share() -> None:
    cuts = _window_cuts.WindowCuts(start=0, held=np.zeros(3), leak=np.ones(3))
    assert np.isnan(cuts.share(0))
    assert np.isnan(cuts.share_of_span(0, 2))
    empty = _window_cuts.WindowCuts(start=0, held=np.zeros(0), leak=np.zeros(0))
    assert np.isnan(empty.share(0))


def test_the_cuts_of_one_window_are_counted_together() -> None:
    """Two cuts of 0.3 each deliver 0.6 of what the window reads.

    So it is in the 500 Hz octave of a source that plays nothing from there up,
    where the cut at the start delivers 0.4 and the one at 50 ms as much: with
    the larger alone it would give a C50 beside a C80 withheld.
    """
    start, end = _window_cuts.Cut(0.0, 0.3), _window_cuts.Cut(0.05, 0.3)
    assert not _window_cuts.is_of_its_cuts((start,))
    assert _window_cuts.is_of_its_cuts((start, end))
    assert _window_cuts.leading_cuts([(start, end)]) == [0.0, 0.05]


# ---------------------------------------------------------------------------
# room_parameters
# ---------------------------------------------------------------------------


def test_a_source_that_plays_every_band_reads_as_it_did() -> None:
    """No share over 0.012, nothing withheld and no word of it."""
    result, texts = read(None)
    assert texts == []
    for field in SHARES.values():
        np.testing.assert_allclose(getattr(result, field), 0.0, atol=0.012)
    np.testing.assert_allclose(
        result.edt, [2.28, 1.67, 2.15, 1.80, 1.76, 1.79, 1.78, 1.78], atol=0.006
    )
    np.testing.assert_allclose(
        result.c80, [2.29, 1.62, -0.72, -1.12, -0.46, -0.85, -0.57, -0.67], atol=0.006
    )


def test_a_band_the_source_does_not_play_reads_nothing_of_the_window() -> None:
    """Low-passed at 250 Hz, five octaves up and the one that rolls off.

    From 1 kHz up the cut at 50 ms delivers thousands of times what the band
    holds and nothing is read. Ts is not either: in the 1 kHz octave, which
    shows a decay line, the cut at the start delivers 0.84 of what the octave
    holds, and the three over it show no line. In the 500 Hz octave the cut at
    50 ms delivers 3.4 times what the band holds and the one at 80 ms 0.32, so
    C80 is kept, at -0.29 dB for the -1.12 of the take not filtered, and so is
    EDT, whose curve is mostly the cut over 0.46 of its span: 1.93 s for 1.80.
    Ts asks the cut at the start alone there, which delivers 0.0005: 0.141 s for
    0.134. T20 is read from the band filtered whole.
    """
    result, texts = read(250.0)
    whole, _ = read(None)
    np.testing.assert_allclose(
        result.edt, [2.28, 1.67, 2.02, 1.93, NAN, NAN, NAN, NAN], atol=0.006
    )
    np.testing.assert_allclose(
        result.c80, [2.22, 1.67, 1.21, -0.29, NAN, NAN, NAN, NAN], atol=0.006
    )
    np.testing.assert_allclose(
        result.c50, [-0.16, -2.00, -2.59, *[NAN] * 5], atol=0.006
    )
    np.testing.assert_allclose(
        result.ts, [0.1065, 0.1056, 0.1263, 0.1410, *[NAN] * 4], atol=0.0005
    )
    assert whole.ts[3] == pytest.approx(0.1341, abs=0.0005)
    assert np.isposinf(result.truncation_level).tolist() == [False] * 5 + [True] * 3
    assert (result.ts_cut_share[4:] > _window_cuts.MAX_CUT_SHARE).all()
    assert np.isnan(result.d50).tolist() == [False] * 3 + [True] * 5
    assert result.edt_valid.tolist() == [True] * 4 + [False] * 4
    assert np.isnan(result.early_decay_span).tolist() == [False] * 4 + [True] * 4
    assert np.isnan(result.early_decay_range).tolist() == [False] * 4 + [True] * 4
    np.testing.assert_allclose(
        result.t20[:5], [1.76, 1.80, 1.87, 1.55, 1.81], atol=0.006
    )
    assert result.t20_valid[:5].tolist() == [True] * 5
    # The readings of the bands the filter leaves are those of the take.
    np.testing.assert_allclose(result.edt[:2], whole.edt[:2], atol=0.005)

    np.testing.assert_allclose(
        [result.c50_cut_share[3], result.c80_cut_share[3], result.edt_cut_share[3]],
        [3.40, 0.32, 0.46],
        atol=0.006,
    )
    (text,) = texts
    assert text.startswith("The 500 Hz band holds too little beside the rest")
    assert "to read C50 and D50: what the cut of the window 50 ms after" in text
    assert "values of 4 more bands are NaN for that reason" in text
    assert text.endswith(
        "T20 and T30 are read from the band filtered whole. The 2k Hz band shows "
        "no decay a line can be fitted to, so its EDT, T20 and T30 are NaN as well."
    )


def test_a_reading_that_came_right_by_chance_is_withheld_with_the_rest() -> None:
    """Low-passed at 1 kHz, the 2 kHz octave loses its C80 alone.

    The cut at 80 ms delivers 0.94 of what the octave holds. C80 would read
    -0.58 dB there, 0.27 dB from the -0.85 of the take not filtered: near by
    chance, and withheld. C50 and D50 rest on the cut at 50 ms, which delivers
    0.1, and are kept, and so is Ts, in which what the cut at 80 ms delivers
    cancels: 0.1303 s for the 0.1308 of the take not filtered.
    """
    result, texts = read(1000.0)
    two_khz = OCTAVES.index(2000.0)
    assert np.isnan(result.c80[two_khz])
    assert result.ts[two_khz] == pytest.approx(0.1303, abs=0.0005)
    assert result.c80_cut_share[two_khz] == pytest.approx(0.94, abs=0.006)
    assert result.c50[two_khz] == pytest.approx(-2.68, abs=0.006)
    assert result.d50[two_khz] == pytest.approx(0.35, abs=0.006)
    assert result.edt[two_khz] == pytest.approx(1.70, abs=0.006)
    assert result.edt_valid[two_khz]
    for values in (result.c50, result.d50, result.c80, result.ts):
        assert np.isnan(values[two_khz + 1 :]).all()
    (text,) = texts
    assert "The 2k Hz band" in text
    assert "to read C80: what the cut of the window 80 ms after" in text


@pytest.mark.parametrize("low_pass", [250.0, 1000.0])
def test_a_reading_is_withheld_exactly_where_its_share_says(low_pass: float) -> None:
    """Over 0.5 no reading, and under it none taken for the cuts."""
    result, _ = read(low_pass)
    withheld = 0
    for reading, field in SHARES.items():
        over = getattr(result, field) > _window_cuts.MAX_CUT_SHARE
        absent = np.isnan(getattr(result, reading))
        assert absent[over].all(), reading
        if reading != "edt":
            assert not absent[~over].any(), reading
        withheld += int(np.sum(over))
    assert withheld > 0


def test_each_reading_has_a_share_of_its_own() -> None:
    """The 2 kHz octave low-passed at 1 kHz: EDT 0.09, C50 0.10, C80 0.94, Ts none.

    Ts rests on the cut at the start alone in a band that shows a decay line.
    """
    result, _ = read(1000.0)
    band = OCTAVES.index(2000.0)
    np.testing.assert_allclose(
        [result.edt_cut_share[band], result.c50_cut_share[band]],
        [0.089, 0.105],
        atol=0.002,
    )
    assert result.c80_cut_share[band] == pytest.approx(0.94, abs=0.006)
    assert result.ts_cut_share[band] == pytest.approx(0.0, abs=1e-6)


def test_ts_is_the_centre_of_the_band_filtered_whole_with_no_phase() -> None:
    """What the cuts at 50 ms and 80 ms deliver is not in Ts.

    The take with its noise 100 dB down, low-passed at 250 Hz, in the four
    octaves given: Ts against the centre of gravity of the response set to zero
    before the start of the integrals and filtered with the modulus of the band
    filter. The cut at 50 ms delivers 3.4 times what the 500 Hz octave holds, and
    the two agree there to a microsecond as they do in the octaves where it
    delivers nothing.
    """
    x = decay(250.0, noise=1e-5)
    result, _ = listened(lambda: room.room_parameters(x, FS, limits=WIDE))
    onset = acoustics._record(x, FS, WIDE, 1, "time_reversed", None).onset
    held = np.concatenate((np.zeros(onset.start), x[onset.start :]))
    bank = BandBank(FS, WIDE, 1)
    around = 2 * FS
    size = fft.next_fast_len(x.size + 2 * around, real=True)
    # What the filter with no phase delivers before the record wraps to the end.
    times = (np.arange(size) + around) % size - around - onset.index
    centres = []
    for band in range(4):
        response = bank.filter(band, np.ones(1), lead=bank.pad(band), trail=around)
        modulus = np.abs(fft.rfft(response, size))
        energy = fft.irfft(fft.rfft(held, size) * modulus, size) ** 2
        centres.append(np.sum(times * energy) / np.sum(energy) / FS)
    assert result.c50_cut_share[3] == pytest.approx(3.39, abs=0.01)
    np.testing.assert_allclose(result.ts[:4], centres, rtol=0.0, atol=1e-6)


def test_ts_asks_every_cut_where_the_one_at_the_start_is_not_small() -> None:
    """The take through a low-pass filter at 500 Hz run both ways, at 1 kHz.

    The octave shows a decay line, and the cut at the start delivers 0.34 of what
    it holds. Asked alone at one half, that cut would leave a Ts of 0.085 s for
    the 0.126 of the take not filtered; over a tenth the cuts at 50 ms and 80 ms
    are asked with it, and Ts is withheld.
    """
    low_pass = signal.butter(8, 500.0, "low", fs=FS, output="sos")
    x = np.asarray(signal.sosfiltfilt(low_pass, decay()), dtype=np.float64)
    result, texts = listened(lambda: room.room_parameters(x, FS, limits=WIDE))
    band = OCTAVES.index(1000.0)
    assert result.truncation_level[band] == pytest.approx(-44.6, abs=0.1)
    assert np.isnan(result.ts[band])
    assert result.ts_cut_share[band] == pytest.approx(17.8, abs=0.1)
    (text,) = texts
    assert text.startswith("The 1k Hz band holds too little beside the rest")
    assert "to read EDT, C50, C80, D50 and Ts: " in text


def stopped(
    low_pass: float | None, seconds: float, fallen: float, *, before: str = "noise"
) -> NDArray[np.float64]:
    """A record that stops while its decay still sounds, a noise 80 dB under its peak.

    :param low_pass: Where the source stops playing, Hz; ``None`` for nowhere.
    :param seconds: Its reverberation time.
    :param fallen: How far its decay has fallen where it stops, in dB.
    :param before: What it holds before its direct sound: 0.12 s of the
        ``"noise"``, as long of digital ``"silence"``, or ``"nothing"``.
    """
    rng = np.random.default_rng(13)
    pre, size = round(0.12 * FS), round(1.2 * seconds * FS)
    fall = rng.standard_normal(size) * np.exp(-A60 * np.arange(size) / FS / seconds)
    noise = 1e-4 * rng.standard_normal(pre + size)
    x = through(np.concatenate((np.zeros(pre), fall)), low_pass)
    x /= np.max(np.abs(x))
    if before == "silence":
        noise[:pre] = 0.0
    x += noise
    first = pre if before == "nothing" else 0
    return x[first : pre + round(seconds * fallen / 60.0 * FS)]


@pytest.mark.parametrize("before", ["noise", "silence", "nothing"])
def test_ts_is_not_read_from_the_step_a_record_ends_on(before: str) -> None:
    """Low-passed at 250 Hz and stopped 30 dB down, in the third at 630 Hz.

    Filtered forward the band shows a decay line, and the cut at the start
    delivers 0.0004 of what it holds: asked alone it would leave a Ts of 0.186 s,
    just before the record ends at 0.2 s, where the record not filtered reads
    0.044 s. The band holds the step the record ends on, which delivers 1.5 times
    as much, so the cuts at 50 ms and 80 ms are asked as well. What the record
    holds before its direct sound has no part in it.
    """
    result, texts = listened(
        lambda: room.room_parameters(
            stopped(250.0, 0.4, 30.0, before=before),
            FS,
            limits=(630.0, 640.0),
            fraction=3,
            decay_filtering="forward",
        )
    )
    assert np.isfinite(result.truncation_level).all()
    assert np.isnan(result.ts).all()
    assert result.ts_cut_share == pytest.approx(np.array([3.44]), abs=0.01)
    (text,) = texts
    assert "D50 and Ts: what the cuts of the window 50 ms" in text


def test_ts_is_read_in_a_record_that_stops_where_its_end_delivers_little() -> None:
    """Low-passed at 500 Hz and stopped 30 dB down, in the octave at 1 kHz.

    The step the record ends on delivers 0.024 of what the octave holds. C50 is of
    its cuts there and Ts is not: 0.032 s for the 0.028 s of the record not
    filtered. In the 2 kHz octave the step delivers six times what the octave
    holds, and Ts is withheld.
    """
    record, whole = (
        listened(
            lambda low_pass=low_pass: room.room_parameters(
                stopped(low_pass, 0.4, 30.0), FS, limits=(1000.0, 2000.0)
            )
        )[0]
        for low_pass in (500.0, None)
    )
    assert np.isnan(record.c50).all()
    assert record.ts[0] == pytest.approx(whole.ts[0], abs=0.005)
    assert record.ts_cut_share[0] == pytest.approx(0.0, abs=1e-3)
    assert np.isnan(record.ts[1])


def test_ts_asks_every_cut_in_a_band_that_stops_with_no_line() -> None:
    """Low-passed at 250 Hz and cut to silence 30 dB down, over a noise 60 dB down.

    The record sounds for 0.2 s of a decay of 0.4 s and then holds its background,
    so its bands have a level they stop at, 34 dB under the whole. The octave at
    2 kHz holds the steps of the window and no decay to draw a line through. The
    cuts at its two ends deliver 0.05 and 0.001 of what it holds and that at 50 ms
    73 times as much: asked at the start alone, as in a band that decays, it would
    read a Ts of -0.134 s for the 0.030 s of the record not filtered.
    """
    rng = np.random.default_rng(1)
    pre, size = FS // 5, FS // 5
    x = np.zeros(pre + size + FS // 2)
    fall = np.exp(-A60 * np.arange(size) / FS / 0.4)
    x[pre : pre + size] = rng.standard_normal(size) * fall
    x = through(x, 250.0)
    x = x / np.max(np.abs(x)) + 1e-3 * rng.standard_normal(x.size)
    result, texts = listened(
        lambda: room.room_parameters(x, FS, limits=(1990.0, 2000.0))
    )
    assert result.truncation_level[0] == pytest.approx(-34.1, abs=0.1)
    assert np.isnan(result.ts).all()
    assert result.ts_cut_share[0] == pytest.approx(72.95, abs=0.05)
    (text,) = texts
    assert "D50 and Ts: what the cuts of the window 50 ms" in text


def test_the_end_of_a_record_delivers_what_the_cuts_just_before_it_do() -> None:
    """The most of the last tenth, over what the band holds; NaN for nothing."""
    held, leak = np.linspace(2.0, 0.1, 20), np.zeros(20)
    leak[[3, 18]] = 1.8, 0.4
    cuts = _window_cuts.WindowCuts(start=5, held=held, leak=leak)
    assert cuts.share_at_the_end == pytest.approx(0.2)
    leak[18:] = -0.4
    assert _window_cuts.WindowCuts(5, held, leak).share_at_the_end <= 0.0
    nothing = _window_cuts.WindowCuts(5, np.zeros(0), np.zeros(0))
    assert np.isnan(nothing.share_at_the_end)


@pytest.mark.parametrize(
    ("start", "end", "lined", "asked"),
    [
        (0.1, 0.1, True, (0.0,)),
        (0.1000001, 0.0, True, (0.0, 0.08)),
        (0.0, 0.1000001, True, (0.0, 0.08)),
        (0.0, 0.0, False, (0.0, 0.08)),
    ],
)
def test_ts_asks_the_cut_at_the_start_alone_up_to_a_tenth_and_with_a_line(
    start: float, end: float, *, lined: bool, asked: tuple[float, ...]
) -> None:
    """Up to a tenth at each end, included, in a band that shows a decay line."""
    shares = (start, 0.2, 0.9, 0.0)
    first, *others = map(_window_cuts.Cut, acoustics._CUT_TIMES_S, shares)
    cuts = acoustics._ReadingCuts(first, *others, end=end, lined=lined)
    assert tuple(cut.at for cut in cuts.of("Ts")) == asked


def test_the_cut_at_the_start_may_reach_the_early_decay_and_no_other_reading() -> None:
    """The other way round: an EDT share of 0.215 and none for C80.

    The take through a high-pass filter of the fourth order at 2.2 kHz, in the
    one-third octave at 800 Hz: the cut at the start of the integrals delivers
    a fifth of what its early decay rests on and the one at 80 ms nothing. A
    single share for the band would hide one of the two.
    """
    sos = signal.butter(4, 2200.0, "high", fs=FS, output="sos")
    x = signal.sosfilt(sos, decay())
    result = room.room_parameters(x, FS, limits=(750.0, 850.0), fraction=3)
    assert result.edt_cut_share is not None
    assert result.c80_cut_share is not None
    assert result.edt_cut_share == pytest.approx(np.array([0.215]), abs=2e-3)
    assert result.c80_cut_share == pytest.approx(np.array([0.0]), abs=5e-3)
    assert bool(result.edt_valid[0])


def test_a_broadband_reading_has_no_cut_to_speak_of() -> None:
    result = room.room_parameters(decay(), FS, limits=None)
    for field in SHARES.values():
        assert np.isnan(getattr(result, field)).all(), field
    assert np.isfinite(
        [result.edt[0], result.c50[0], result.c80[0], result.ts[0]]
    ).all()


def warned(x: NDArray[np.float64], limits: tuple[float, float]) -> list[str]:
    """Every warning of the room parameters of a record."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        room.room_parameters(x, FS, limits=limits)
    return [str(item.message) for item in caught]


#: What the warning of the cuts says of T20 and T30 where the band has either.
WHOLE = "T20 and T30 are read from the band filtered whole."


@pytest.mark.parametrize(
    ("low_pass", "limits", "noise", "rest"),
    [
        # The band named has both, and the lowest with neither is another.
        (250.0, WIDE, 0.0, f"{WHOLE} The 2k Hz band shows no decay a line can be "),
        # Every band with a value withheld has both, or keeps a C or a D.
        (1000.0, (500.0, 2000.0), 0.0, WHOLE),
        # The band named has neither, for it shows no decay line.
        (1000.0, (4000.0, 8000.0), 0.0, "The 4k Hz band shows no decay a line can be "),
        # It has a line, and falls 11 dB before a noise added after the filter.
        (
            250.0,
            (1000.0, 8000.0),
            1e-6,
            "The 1k Hz band has no EDT, T20 or T30 either.",
        ),
    ],
)
def test_the_warning_says_which_decay_times_a_band_with_no_readings_has(
    low_pass: float, limits: tuple[float, float], noise: float, rest: str
) -> None:
    """One warning, which says of T20 and T30 what the bands give.

    A band with no C, D or Ts is not said to hold its noise in them, nor to
    rest on a tail: the warnings that say so are not given of it, and they were
    the ones that said why it has no decay time.
    """
    x = decay(low_pass)
    x += noise * np.random.default_rng(3).standard_normal(x.size)
    (text,) = warned(x, limits)
    assert f"for that reason. {rest}" in text or f"NaN there. {rest}" in text
    assert text.count(WHOLE) == rest.count(WHOLE)
    if rest.endswith("."):
        assert text.endswith(rest)
    else:
        assert text.endswith("so its EDT, T20 and T30 are NaN as well.")


def test_a_band_left_with_its_ts_alone_is_said_to_have_no_decay_time() -> None:
    """The one-third octave at 1 kHz of the take low-passed at 500 Hz, over a noise.

    It falls 23 dB before the noise: a line stands for that decay and it keeps
    its Ts, but the noise leaves no room for T20 or T30. The warning on the tail
    its Ts rests on says nothing of them, and the warning of the cuts does.
    """
    x = decay(500.0)
    x += 1e-4 * np.random.default_rng(3).standard_normal(x.size)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(x, FS, limits=(990.0, 1010.0), fraction=3)
    assert np.isnan([result.edt, result.t20, result.t30, result.c80, result.c50]).all()
    assert result.ts == pytest.approx(np.array([0.127]), abs=0.001)
    tail, cuts = (str(item.message) for item in caught)
    assert "decays 23 dB before its noise floor" in tail
    assert "to read EDT, C50, C80 and D50: " in cuts
    assert cuts.endswith(" The 1k Hz band has no T20 or T30 either.")


def test_only_a_value_the_cuts_took_is_said_to_be_taken_by_them() -> None:
    """The 4 kHz octave low-passed at 1 kHz has no EDT for want of a decay.

    Its share is over 0.5 as well, and the warning says what the cuts took, the
    four values that could be read, and leaves the EDT to the decay times that
    the band does not show.
    """
    (text,) = warned(decay(1000.0), (4000.0, 8000.0))
    assert "to read C50, C80, D50 and Ts: what the cuts of the window " in text
    assert text.endswith("so its EDT, T20 and T30 are NaN as well.")


def test_a_band_with_no_early_decay_time_alone_keeps_its_cautions() -> None:
    """The cuts empty a band where they take a C, a D or a Ts, and leave none."""
    record = acoustics._record(
        decay()[: PRE + FS], FS, (500.0, 4000.0), 1, "time_reversed", None
    )
    record.causes.cut.extend(
        [(0, ["EDT"], [0.0]), (1, ["C80"], [0.08]), (2, ["Ts"], [0.05])]
    )
    c80, ts = np.array([NAN, NAN, NAN, NAN]), np.array([NAN, 0.1, NAN, NAN])
    emptied = acoustics._without_energies(record, (c80, ts))
    assert emptied.tolist() == [False, False, True, False]


def test_a_c80_the_cuts_took_is_not_said_to_be_off() -> None:
    """A record with nothing before its sound, over noise 20 dB under it.

    Its octaves show no decay line, and the level each ends at, were it noise,
    would move C80 by more than 1 dB: the warning says by how much of the lowest
    band. At 80 ms it holds a click and its opposite, which the cut there parts,
    so three of the four octaves have no C80, and 125 Hz, where it is given, is
    the band named. From 250 Hz up there is none to name.
    """
    rng, t = np.random.default_rng(1), np.arange(FS) / FS
    x = rng.standard_normal(FS) * np.exp(-A60 * t / 0.2)
    x[0] = 4.0
    x += 0.1 * rng.standard_normal(FS)
    at = round(0.08 * FS)
    x[at - 2] += 30.0
    x[at + 2] -= 30.0
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(x, FS, limits=(250.0, 1000.0), onset_time_s=0.0)
    assert np.isposinf(result.truncation_level).all()
    assert np.isfinite(result.c50[[0, 2]]).all()
    assert np.isnan(result.c80).all()
    assert not any("C80 there is" in str(item.message) for item in caught)


@pytest.mark.parametrize(
    ("cuts", "text"),
    [
        (
            [0.0],
            "what the cut of the window at the start of the direct sound delivers "
            "by itself is more than half of what the band holds of the response",
        ),
        (
            [0.0, 0.05, 0.08],
            "what the cuts of the window at the start of the direct sound and "
            "50 ms and 80 ms after it deliver by themselves is more than half of "
            "what the band holds of the response",
        ),
        (
            [_window_cuts.OVER_THE_EARLY_DECAY],
            "over most of the span of the early decay the cut at each sample "
            "delivers more than half of what the band holds from there on",
        ),
        (
            [0.05, _window_cuts.OVER_THE_EARLY_DECAY],
            "what the cut of the window 50 ms after the direct sound delivers by "
            "itself is more than half of what the band holds of the response, and "
            "over most of the span of the early decay the cut at each sample "
            "delivers more than half of what the band holds from there on",
        ),
    ],
)
def test_the_warning_holds_each_cut_against_what_it_is_measured_against(
    cuts: list[float], text: str
) -> None:
    """The cuts over the early decay have a clause of their own.

    Each is held against what the band holds from there on, which falls 10 dB
    along the span, and not against what it holds of the response: none of them
    need deliver half of that.
    """
    assert _window_cuts.delivery_text(cuts) == f"{text} (ISO 3382-1:2009, A.3.4)"


def test_a_computed_room_needs_a_high_pass_filter_under_its_lowest_octaves() -> None:
    """The arrivals of an image-source response all have one sign.

    So it holds 30 dB more under 44 Hz, where a loudspeaker plays nothing, than
    in the octave at 63 Hz, and the cuts of the window lead there: a room of 7 m
    by 5 m by 3 m reads no EDT, C50 or C80 in it. Through a high-pass filter
    of the second order at 20 Hz the octave reads all of them, and the one at
    125 Hz, whose EDT was given with a share of 0.33, reads 1.22 s for 1.87. T20
    is that of the room both times. So is Ts, which holds nothing of the cuts at
    50 ms and 80 ms, and the cut at the start delivers nothing with only silence
    before it.
    """
    response = room.image_source_rir(
        (7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=FS, max_order=60
    ).ir
    power = np.abs(np.fft.rfft(response)) ** 2
    frequency = np.fft.rfftfreq(response.size, 1.0 / FS)
    octave = (frequency >= 44.0) & (frequency < 89.0)
    under = 10.0 * np.log10(np.sum(power[frequency < 44.0]) / np.sum(power[octave]))
    assert under == pytest.approx(30.4, abs=0.1)
    high_pass = signal.butter(2, 20.0, "high", fs=FS, output="sos")
    played = np.asarray(signal.sosfilt(high_pass, response), dtype=np.float64)
    limits = (63.0, 250.0)
    raw, texts = listened(lambda: room.room_parameters(response, FS, limits=limits))
    result, silent = listened(lambda: room.room_parameters(played, FS, limits=limits))
    np.testing.assert_allclose(raw.edt, [NAN, 1.866, 1.258], atol=0.002)
    np.testing.assert_allclose(raw.c80, [NAN, 0.048, 3.006], atol=0.01)
    assert np.isnan([raw.c50[0], raw.d50[0]]).all()
    np.testing.assert_allclose(raw.ts, [0.1212, 0.1014, 0.0671], atol=0.0005)
    np.testing.assert_allclose(raw.ts, result.ts, atol=0.002)
    np.testing.assert_allclose(raw.ts_cut_share, 0.0, atol=1e-9)
    np.testing.assert_allclose(result.edt, [1.674, 1.219, 0.995], atol=0.002)
    np.testing.assert_allclose(result.c80, [0.601, -0.522, 4.094], atol=0.01)
    np.testing.assert_allclose(result.t20, raw.t20, rtol=0.015)
    (text,) = texts
    assert text.startswith("The 63 Hz band holds too little beside the rest")
    assert "to read EDT, C50, C80 and D50: " in text
    assert text.endswith(WHOLE)
    assert silent == []


def test_the_shares_of_a_result_are_one_per_band() -> None:
    result, _ = read(None)
    with pytest.raises(ValueError, match="c50_cut_share"):
        replace(result, c50_cut_share=np.zeros(3))
    bare = replace(result, **dict.fromkeys(SHARES.values()))
    assert bare.edt_cut_share is None


# ---------------------------------------------------------------------------
# decay_time and decay_curve
# ---------------------------------------------------------------------------


def test_a_decay_time_from_0_db_is_withheld_as_the_early_decay_time_is() -> None:
    x = decay(250.0)
    with pytest.warns(
        room.RoomAcousticsWarning, match=r"1k Hz band .* to read the decay time: "
    ):
        found = room.decay_time(x, FS, evaluation_range=(0.0, -10.0), limits=WIDE)
    expected, _ = read(250.0)
    np.testing.assert_array_equal(found.times, expected.edt)
    np.testing.assert_array_equal(found.valid, expected.edt_valid)
    # With the time go the level its curve starts at and the time it took.
    np.testing.assert_array_equal(found.decay_range, expected.early_decay_range)
    np.testing.assert_array_equal(found.early_decay_span, expected.early_decay_span)
    assert np.isnan(found.decay_range).tolist() == [False] * 4 + [True] * 4
    # A range from -5 dB is read from the band filtered whole.
    later = room.decay_time(x, FS, evaluation_range=(-5.0, -25.0), limits=WIDE)
    np.testing.assert_array_equal(later.times, expected.t20)


def test_an_early_decay_curve_of_the_cuts_is_given_with_a_warning() -> None:
    x = decay(250.0)
    with pytest.warns(
        room.RoomAcousticsWarning,
        match=r"curve of the 1k Hz band is more of the window",
    ):
        curve = room.decay_curve(x, FS, 1000.0, quantity="early_decay")
    assert np.isfinite(curve.levels[: FS // 100]).all()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        room.decay_curve(x, FS, 250.0, quantity="early_decay")
        room.decay_curve(x, FS, 1000.0)


# ---------------------------------------------------------------------------
# The measures of Annexes A, B and C
# ---------------------------------------------------------------------------


def lateral_fraction(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.early_lateral_energy_fraction(omni, side, FS).energy_fraction


def cosine_fraction(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.early_lateral_energy_fraction(
        omni, side, FS, weighting="cosine"
    ).energy_fraction


def coherence(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.interaural_cross_correlation(omni, side, FS).coefficient


def early_coherence(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.interaural_cross_correlation(
        omni, side, FS, window=(0.0, 0.08)
    ).coefficient


def early_support(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.stage_support(omni, FS, limits=(125.0, 4000.0)).early


def late_support(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.stage_support(omni, FS, limits=(125.0, 4000.0)).late


def exposure_level(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.sound_pressure_exposure_level(omni, FS)


def strength(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.sound_strength(omni, None, FS, reference_level=0.0).strength


def late_lateral(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.late_lateral_sound_level(
        omni, side, None, FS, reference_level=0.0
    ).levels


#: Each measure in the octaves from 125 Hz to 4 kHz: what it reads of the take
#: as it is, and of the one low-passed at 250 Hz and at 1 kHz.
MEASURES = [
    pytest.param(
        lateral_fraction,
        [0.339, 0.293, 0.255, 0.224, 0.233, 0.236],
        [0.341, 0.178, NAN, NAN, NAN, NAN],
        [0.339, 0.296, 0.260, 0.244, NAN, NAN],
        0.002,
        id="J_LF",
    ),
    pytest.param(
        cosine_fraction,
        [0.423, 0.336, 0.335, 0.309, 0.305, 0.311],
        [0.426, 0.276, NAN, NAN, NAN, NAN],
        [0.423, 0.340, 0.340, 0.313, NAN, NAN],
        0.002,
        id="J_LFC",
    ),
    pytest.param(
        coherence,
        [0.155, 0.112, 0.083, 0.103, 0.062, 0.040],
        [0.155, 0.074, 0.125, NAN, NAN, NAN],
        [0.155, 0.112, 0.083, 0.120, 0.056, 0.044],
        0.002,
        id="IACC",
    ),
    pytest.param(
        early_coherence,
        [0.482, 0.195, 0.187, 0.214, 0.120, 0.090],
        [0.485, 0.177, NAN, NAN, NAN, NAN],
        [0.485, 0.196, 0.194, 0.235, NAN, NAN],
        0.002,
        id="IACC-early",
    ),
    pytest.param(
        early_support,
        [5.643, 11.722, 7.640, 14.562, 8.491, 9.590],
        [5.595, 11.676, NAN, NAN, NAN, NAN],
        [5.042, 11.268, 7.852, 15.212, 4.393, NAN],
        0.01,
        id="ST-early",
    ),
    pytest.param(
        late_support,
        [6.413, 11.625, 9.314, 14.163, 9.289, 9.944],
        [6.335, 10.071, NAN, NAN, NAN, NAN],
        [5.770, 11.155, 9.519, 15.223, 4.520, NAN],
        0.01,
        id="ST-late",
    ),
    pytest.param(
        exposure_level,
        [49.973, 52.228, 55.616, 59.142, 61.671, 64.898],
        [49.969, 48.879, 20.964, NAN, NAN, NAN],
        [49.973, 52.228, 55.613, 55.440, 28.102, -16.996],
        0.01,
        id="L_pE",
    ),
    pytest.param(
        strength,
        [49.973, 52.228, 55.616, 59.142, 61.671, 64.898],
        [49.969, 48.879, 20.964, NAN, NAN, NAN],
        [49.973, 52.228, 55.613, 55.440, 28.102, -16.996],
        0.01,
        id="G",
    ),
    pytest.param(
        late_lateral,
        [41.399, 44.465, 47.424, 49.802, 53.657, 56.309],
        [41.329, 40.074, NAN, NAN, NAN, NAN],
        [41.395, 44.472, 47.421, 45.392, 20.852, NAN],
        0.01,
        id="L_J",
    ),
]


@pytest.mark.parametrize(("measure", "whole", "at_250", "at_1000", "atol"), MEASURES)
def test_an_auditorium_measure_reads_nothing_of_its_cuts(
    measure: Callable[..., object],
    whole: list[float],
    at_250: list[float],
    at_1000: list[float],
    atol: float,
) -> None:
    """Not filtered, each reads as it did; filtered, NaN where its cuts lead.

    Low-passed at 250 Hz the lateral fraction would read 1.15 at 500 Hz and
    14.8 to 38.6 above, the correlation 0.51 to 0.92 from 1 kHz up, and the
    supports -1 dB to -10 dB. What stays under the level is given, and can be
    off: low-passed at 1 kHz the early support at 2 kHz reads 4.39 dB for the
    8.49 of the take not filtered, with 0.18 of the band from the cut at 20 ms
    alone, and low-passed at 250 Hz the correlation at 500 Hz 0.12 for 0.08.
    """
    for low_pass, expected in ((None, whole), (250.0, at_250), (1000.0, at_1000)):
        omni, side = two_channels(low_pass)
        found, texts = listened(lambda omni=omni, side=side: measure(omni, side))
        np.testing.assert_allclose(found, expected, atol=atol, err_msg=str(low_pass))
        assert len(texts) == int(np.isnan(expected).any())


def test_the_warning_of_a_measure_names_the_channel_and_the_cut() -> None:
    omni, side = two_channels(250.0)
    (text,) = heard(lambda: room.early_lateral_energy_fraction(omni, side, FS))
    assert text.startswith("The 500 Hz band of 'lateral_ir' holds too little")
    assert "values of 3 more bands are NaN for that reason" in text
    (text,) = heard(lambda: room.stage_support(omni, FS))
    assert "of 'ir' holds too little" in text
    assert "to read the early support and the late support" in text
    texts = heard(lambda: room.sound_strength(omni, omni, FS))
    assert ["of 'ir'" in texts[0], "of 'reference_ir'" in texts[1]] == [True, True]


def fraction(
    omni: NDArray[np.float64], side: NDArray[np.float64], weighting: str
) -> NDArray[np.float64]:
    return room.early_lateral_energy_fraction(
        omni, side, FS, weighting=weighting, **THIRD
    ).energy_fraction


#: One one-third octave, timed from the direct sound of :func:`two_channels`.
THIRD: dict[str, Any] = {
    "limits": (250.0, 251.0),
    "fraction": 3,
    "onset_time_s": PRE / FS,
}
#: Each measure in that band, by its symbol.
IN_A_THIRD: dict[str, Callable[..., NDArray[np.float64]]] = {
    "J_LF": lambda omni, side: fraction(omni, side, "squared"),
    "J_LFC": lambda omni, side: fraction(omni, side, "cosine"),
    "IACC": lambda omni, side: (
        room.interaural_cross_correlation(omni, side, FS, **THIRD).coefficient
    ),
    "IACC_E": lambda omni, side: (
        room.interaural_cross_correlation(
            omni, side, FS, window=(0.0, 0.08), **THIRD
        ).coefficient
    ),
    "ST_early": lambda omni, _: room.stage_support(omni, FS, **THIRD).early,
    "ST_late": lambda omni, _: room.stage_support(omni, FS, **THIRD).late,
    "L_pE": lambda omni, _: room.sound_pressure_exposure_level(omni, FS, **THIRD),
    "L_J": lambda omni, side: (
        room.late_lateral_sound_level(
            omni, side, None, FS, reference_level=0.0, **THIRD
        ).levels
    ),
}
EVERY_OPEN_START = {"J_LF", "J_LFC", "IACC", "IACC_E", "ST_early", "ST_late", "L_pE"}


@pytest.mark.parametrize(
    ("channel", "at_ms", "withheld"),
    [
        (0, -1, EVERY_OPEN_START),
        (0, 5, {"J_LFC"}),
        (0, 10, {"ST_early", "ST_late"}),
        (0, 20, {"ST_early"}),
        (0, 80, {"J_LF", "J_LFC", "IACC_E"}),
        (0, 100, {"ST_early", "ST_late"}),
        (0, 1000, {"ST_late"}),
        (1, -1, {"IACC", "IACC_E"}),
        (1, 5, {"J_LF", "J_LFC"}),
        (1, 20, set()),
        (1, 80, {"J_LF", "J_LFC", "IACC_E", "L_J"}),
        (1, 1000, set()),
    ],
)
def test_a_measure_is_asked_each_cut_of_its_own_windows_and_no_other(
    channel: int, at_ms: int, withheld: set[str]
) -> None:
    """One cut at a time leads in one channel, and takes what is cut there.

    Two samples before a limit of a window one channel holds a click, and two
    after it its opposite: the band filter hears next to nothing of the pair,
    and the step of either alone once the cut parts them. The integrals open 1 ms
    before the direct sound. The other limits are those of ISO 3382-1:2009: 5 ms
    and 80 ms (Equations (A.14) to (A.16)), 80 ms (B.4) and 10 ms, 20 ms, 100 ms
    and 1 s (Equations (C.1) and (C.2)).
    """
    pair = two_channels()
    at = PRE + round(at_ms * FS / 1000)
    pair[channel][at - 2] += 200.0
    pair[channel][at + 2] -= 200.0
    lost = set()
    for name, measure in IN_A_THIRD.items():
        found, texts = listened(lambda measure=measure: measure(*pair))
        absent = bool(np.isnan(found).all())
        if absent:
            lost.add(name)
            assert len(texts) == 1, name
    assert lost == withheld


def test_the_cuts_of_a_closed_window_are_read_up_to_where_its_band_ends() -> None:
    """A record gated at 3 s, under the background its decay met.

    What each cut delivers is held against the band as it is read, up to before
    that fall, as :func:`phonometry.room.room_parameters` holds it, and not
    against what the gate left after it. It is asked of every sample of the record.
    """
    x = two_channels()[0]
    x[PRE + 3 * FS :] *= 10.0**-1.5
    response = auditorium._response(x, FS, PRE / FS)
    bank = auditorium._bands(FS, (1000.0, 1001.0), 1)
    assert bank is not None
    analysis = auditorium._analysed(response, FS, bank, 0)
    assert analysis is not None
    assert analysis.ends is not None
    assert analysis.ends < x.size - FS // 2
    (cuts,) = auditorium._band_cuts((response,), bank, 0, (analysis,))
    assert cuts is not None
    assert cuts.start + cuts.held.size == analysis.ends
    integral = auditorium._open_integral(response, FS, bank, 0)
    assert integral.cuts is not None
    np.testing.assert_array_equal(integral.cuts.held, cuts.held)
    asked = cuts.leak[: cuts.held.size]
    np.testing.assert_allclose(integral.cuts.leak, asked, atol=1e-12 * cuts.whole)
    # A window that closes later is cut from the samples past that end.
    assert cuts.start + cuts.leak.size == x.size


def test_the_product_of_two_channels_asks_the_cuts_of_both() -> None:
    """J_LFC takes the sound from 5 ms on of the omnidirectional response too.

    Equation (A.15) multiplies the two channels from 5 ms to 80 ms. The
    omnidirectional one holds a click 0.2 ms before 5 ms and its opposite 0.2 ms
    after, which all but cancel in the one-third octaves of 200 Hz to 315 Hz and
    are parted by the cut: 0.74 to 0.76 of what each band holds. J_LF takes that
    channel from the start on, and is given.
    """
    omni, side = two_channels()
    omni[PRE + 230] += 30.0
    omni[PRE + 250] -= 30.0
    cosine, texts = listened(
        lambda: room.early_lateral_energy_fraction(
            omni,
            side,
            FS,
            weighting="cosine",
            limits=(200.0, 500.0),
            fraction=3,
            onset_time_s=PRE / FS,
        )
    )
    np.testing.assert_allclose(
        cosine.energy_fraction, [NAN, NAN, NAN, 0.086, 0.081], atol=0.002
    )
    (text,) = texts
    assert "The 200 Hz band of 'ir'" in text
    assert "5 ms after the direct sound" in text
    squared, texts = listened(
        lambda: room.early_lateral_energy_fraction(
            omni, side, FS, limits=(200.0, 500.0), fraction=3, onset_time_s=PRE / FS
        )
    )
    assert np.isfinite(squared.energy_fraction).all()
    assert texts == []


def test_the_values_of_a_broadband_measure_are_not_asked() -> None:
    omni, side = two_channels(250.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        found = room.early_lateral_energy_fraction(omni, side, FS, limits=None)
    assert np.isfinite(found.energy_fraction).all()
