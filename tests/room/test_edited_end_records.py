#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Records whose end lies under the background their decay met.

ISO 3382-1:2009, 4.2.2.3 asks the record of each decay to be long enough "to
enable determination of the final background level following the decay",
and 5.3.3 reads the noise a band is truncated at from that background,
which this library takes from the last tenth of the record. A record faded
out or gated at its end, by a noise gate or by whoever edited the file,
holds in that tenth what the edit left, 10 dB or more under the background
the decay met before it: read there, the noise is too low, the line meets it
late and T30 integrates the background as part of the decay.

The anchor is an invariance: an edited end reads as the record without the
edit. Each record here is built twice, once as recorded and once with its
end gated or faded, and the edited one is held to the unedited one. The
other half holds the records that must not be read as edited: a decay as
long as its record, two slopes whose slower one runs under a fade, a decay
gated before it meets its background, a steady sound that stops, later
sounds and digital silence. Each reads, value for value, as it did before
the rule, and raises no word of it.

Two cases are not reached and say so: a record whose bands are gated one
after another, so that its broadband response never falls under a level it
held (a strict expected failure here), and the tail a linear deconvolution
of a sweep leaves at the end of a response handed over as a bare array
(ISO 18233:2006, B.5), which fades as the end of the sweep does and holds
no level before it.
"""

from __future__ import annotations

import functools
import math
import re
import warnings

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay
from phonometry.room._shared import BandBank

#: Sample rate of every record here.
FS = 16000

#: The octaves every record is read in, unless it says otherwise.
OCTAVES = (125.0, 2000.0)

#: What the warning of an edited end says, and the time it names.
EDITED = re.compile(
    r"The record ends under the background its decay met.*ends ([0-9.]+) s after"
)


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


def noise(n: int, db: float, seed: int) -> np.ndarray:
    """White noise of ``n`` samples at ``db`` re unit power."""
    return 10.0 ** (db / 20.0) * np.random.default_rng(seed).standard_normal(n)


def decay(seconds_t: float, n: int, seed: int) -> np.ndarray:
    """Gaussian noise falling 60 dB in ``seconds_t``."""
    return np.random.default_rng(seed).standard_normal(n) * 10.0 ** (
        -3.0 * np.arange(n) / FS / seconds_t
    )


def gate(x: np.ndarray, at: float, depth_db: float, ramp: float = 0.05) -> np.ndarray:
    """``x`` gated ``depth_db`` down from ``at`` s on, over a ramp of ``ramp`` s."""
    t = np.arange(x.size) / FS
    gain = np.ones(x.size)
    ramping = (t >= at) & (t < at + ramp)
    gain[ramping] = 10.0 ** (-depth_db / 20.0 * (t[ramping] - at) / ramp)
    gain[t >= at + ramp] = 10.0 ** (-depth_db / 20.0)
    return x * gain


def fade(x: np.ndarray, fraction: float) -> np.ndarray:
    """``x`` faded out along a squared cosine over its last ``fraction``."""
    k = round(fraction * x.size)
    gain = np.ones(x.size)
    gain[-k:] = np.cos(np.linspace(0.0, np.pi / 2.0, k)) ** 2
    return x * gain


def band_gate(x: np.ndarray, depth_db: float, times: dict[float, float]) -> np.ndarray:
    """Each octave of ``x`` gated at its own time, as a multiband gate does."""
    out = np.zeros_like(x)
    rest = x.copy()
    for frequency, at in times.items():
        sos = signal.butter(
            4,
            [frequency / 2**0.5, min(frequency * 2**0.5, FS / 2 * 0.99)],
            btype="band",
            fs=FS,
            output="sos",
        )
        band = signal.sosfiltfilt(sos, x)
        rest -= band
        out += gate(band, at, depth_db)
    return out + gate(rest, min(times.values()), depth_db)


def hall(seconds_t: float, seconds: float, seed: int, db: float = -55.0) -> np.ndarray:
    """A decay over a white background ``db`` down, after 50 ms of that background."""
    rng = np.random.default_rng(seed)
    n = round(seconds * FS)
    t = np.arange(n) / FS
    body = rng.standard_normal(n) * 10.0 ** (-3.0 * t / seconds_t)
    background = rng.standard_normal(n)
    background *= 10.0 ** (db / 20.0) / np.sqrt(np.mean(background * background))
    pre = round(0.05 * FS)
    return np.concatenate((background[:pre], body + background))


def low_hall() -> np.ndarray:
    """A decay of T = 1 s over a background 45 dB down that a low-pass raises."""
    rng = np.random.default_rng(2)
    n = 8 * FS
    t = np.arange(n) / FS
    body = rng.standard_normal(n) * 10.0 ** (-3.0 * t)
    background = rng.standard_normal(n)
    sos = signal.butter(1, 200.0, btype="low", fs=FS, output="sos")
    background = background + 30.0 * signal.sosfilt(sos, background)
    background *= 10.0 ** (-45.0 / 20.0) / np.sqrt(np.mean(background * background))
    pre = round(0.05 * FS)
    return np.concatenate((background[:pre], body + background))


def two_slopes() -> tuple[np.ndarray, np.ndarray]:
    """T 0.5 s and 3 s, 20 dB apart, over a background 70 dB down, 8 s.

    And the same response cut at 5 s, after a background drawn again.
    """
    rng = np.random.default_rng(3)
    n = 8 * FS
    t = np.arange(n) / FS
    body = rng.standard_normal(n) * (
        10.0 ** (-3.0 * t / 0.5) + 10.0 ** (-1.0) * 10.0 ** (-3.0 * t / 3.0)
    ) + 10.0 ** (-70.0 / 20.0) * rng.standard_normal(n)
    whole = np.concatenate((10.0 ** (-70.0 / 20.0) * rng.standard_normal(800), body))
    cut = np.concatenate(
        (10.0 ** (-70.0 / 20.0) * rng.standard_normal(800), body[: 5 * FS])
    )
    return whole, cut


def with_noise_between(start: float, stop: float, seed: int) -> np.ndarray:
    """:func:`hall` with a noise 15 dB over its background from ``start`` to ``stop`` s."""
    x = hall(1.0, 8.0, 1)
    t = np.arange(x.size) / FS
    span = (t >= start) & (t < stop)
    x[span] += noise(int(span.sum()), -40.0, seed)
    return x


def gated_hall() -> np.ndarray:
    """T = 1 s over a background 55 dB down, 8 s, after 50 ms of it."""
    n = 8 * FS
    return np.concatenate(
        (noise(800, -55.0, 23), decay(1.0, n, 21) + noise(n, -55.0, 22))
    )


def slow_tail() -> np.ndarray:
    """T 0.5 s, then 15 s 30 dB under, 5 s: no background is reached."""
    n = 5 * FS
    body = (
        decay(0.5, n, 11)
        + 10.0 ** (-30.0 / 20.0) * decay(15.0, n, 12)
        + noise(n, -100.0, 13)
    )
    return np.concatenate((noise(800, -100.0, 14), body))


def steady_stop() -> np.ndarray:
    """A steady noise that stops at 5 s, 40 dB over the background after it."""
    n = 8 * FS
    held = noise(n, -30.0, 31)
    held[round(5.0 * FS) :] *= 10.0 ** (-40.0 / 20.0)
    return np.concatenate((noise(800, -70.0, 32), held))


def heard_again() -> np.ndarray:
    """T = 1 s over a background 55 dB down, and the response again at 5.6 s."""
    n = 8 * FS
    first = np.concatenate(
        (noise(800, -55.0, 43), decay(1.0, n, 41) + noise(n, -55.0, 42))
    )
    k = round(5.6 * FS)
    return first + np.concatenate(
        (np.zeros(k), 10.0 ** (-30.0 / 20.0) * decay(1.0, first.size - k, 44))
    )


@functools.cache
def records() -> dict[str, np.ndarray]:
    """Every record here, by the name the tests give it."""
    base = hall(1.0, 8.0, 1)
    low = low_hall()
    gated = gated_hall()
    whole, cut = two_slopes()
    pre = 800 / FS
    built = {
        "A0": base,
        "A1": gate(base, 6.5, 40.0),
        "A2": gate(base, 6.5, 20.0),
        "A3": gate(base, 6.5, 12.0),
        "A4": band_gate(
            base, 40.0, {2000.0: 3.0, 1000.0: 4.0, 500.0: 5.0, 250.0: 6.0, 125.0: 7.0}
        ),
        "A5": fade(base, 0.15),
        "A6": fade(base, 0.40),
        "A7": hall(1.0, 8.0, 1, db=-24.0),
        "A8": gate(hall(1.0, 8.0, 1, db=-24.0), 6.5, 40.0),
        "B0": low,
        "B1": gate(low, 6.5, 40.0),
        "C0": whole,
        "C1": fade(cut, 0.10),
        "D0": hall(6.0, 8.0, 4, db=-90.0),
        "D1": fade(hall(6.0, 8.0, 4, db=-90.0), 0.10),
        "E0": with_noise_between(3.0, 6.5, 5),
        "E1": with_noise_between(0.0, 6.5, 6),
        "F0": slow_tail(),
        "F1": fade(slow_tail(), 0.10),
        "F2": fade(slow_tail(), 0.03),
        "G0": gate(gated, 7.6 + pre, 40.0),
        "G1": gate(gated, 2.0 + pre, 40.0),
        "G2": gate(gated, 4.0 + pre, 40.0),
        "G3": np.concatenate(
            (
                gated[: 800 + round(6.5 * FS)],
                np.zeros(gated.size - 800 - round(6.5 * FS)),
            )
        ),
        "G4": np.concatenate((gate(gated, 6.5 + pre, 40.0), np.zeros(FS))),
        "H0": steady_stop(),
        "H1": heard_again(),
    }
    return {
        name: np.ascontiguousarray(x, dtype=np.float64) for name, x in built.items()
    }


def verdict(x: np.ndarray) -> _decay.Verdict:
    """What the broadband response of ``x`` says of its decay."""
    live = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(live, FS)
    record = _decay.GivenRecord(live, FS, onset)
    return _decay.record_verdict(record, _decay.background_offset(record))


def measured(
    x: np.ndarray,
    decay_filtering: str = "time_reversed",
    limits: tuple[float, float] = OCTAVES,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The room parameters of ``x`` and the text of every warning."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(x, FS, limits, 1, decay_filtering=decay_filtering)
    return result, [str(item.message) for item in caught]


def edited_at(advisories: list[str]) -> float:
    """The time the warning of an edited end names, in s."""
    times = [float(m.group(1)) for m in map(EDITED.search, advisories) if m]
    assert len(times) == 1, advisories
    return times[0]


_FIELDS = ("edt", "t20", "t30", "c80", "d50", "ts", "truncation_level")


def assert_reads_as(
    edited: room.RoomAcousticsResult,
    unedited: room.RoomAcousticsResult,
    atol: float,
    *,
    edt_atol: float | None = None,
    gained: tuple[int, ...] = (),
) -> None:
    """The same flags in every band, and decay times within ``atol`` s.

    EDT within ``edt_atol`` s where it is given; the T30 of the bands
    ``gained`` is left out, which the edited record reads and the unedited
    one does not.
    """
    for name in ("edt", "t20", "t30"):
        tolerance = atol if edt_atol is None or name != "edt" else edt_atol
        kept = np.ones(np.atleast_1d(edited.t30).size, dtype=bool)
        if name == "t30":
            kept[list(gained)] = False
        np.testing.assert_array_equal(
            np.atleast_1d(getattr(edited, f"{name}_valid"))[kept],
            np.atleast_1d(getattr(unedited, f"{name}_valid"))[kept],
            name,
        )
        np.testing.assert_allclose(
            np.atleast_1d(getattr(edited, name))[kept],
            np.atleast_1d(getattr(unedited, name))[kept],
            atol=tolerance,
            err_msg=name,
        )


# ---------------------------------------------------------------------------
# An edited end reads as the record without the edit
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "unedited", "seconds", "atol"),
    [
        ("A1", "A0", 6.46, 0.005),
        ("A2", "A0", 6.46, 0.005),
        ("A3", "A0", 5.85, 0.005),
        ("A5", "A0", 7.05, 0.005),
        ("A6", "A0", 5.65, 0.005),
        ("A8", "A7", 6.46, 0.007),
        ("B1", "B0", 6.46, 0.011),
        ("C1", "C0", 4.65, 0.005),
        ("G0", "G3", 7.6, 0.005),
        ("G2", "G3", 3.67, 0.005),
        ("G4", "G3", 6.51, 0.005),
    ],
)
def test_a_gated_or_faded_end_reads_as_the_record_without_it(
    name: str, unedited: str, seconds: float, atol: float
) -> None:
    """A decay of T = 1 s gated 12 dB to 40 dB, faded over 15 % or 40 %.

    Read on its last tenth, which the edit leaves 10 dB or more under the
    background, A1 read T30 5.67 s at 125 Hz and 17 % to 74 % long in the
    other octaves, flagged valid, on the analysis before the rule (3.91 s
    and 14 % to 40 % in 4.1.0). Every band is read as the record that ends
    ``seconds`` after the direct sound, where the level it held falls: at
    the gate of A1 and A2, 6.45 s after the direct sound, or short of it
    where a window of the background dips (A3), and 0.3 s or 0.9 s into a
    fade, 0.3 dB and 0.8 dB down (A5, A6). Each reads as the record does
    unedited: the 125 Hz T30 1.051 s to 1.053 s against 1.052 s. The low
    background of B is a background as any, and B1 reads as B0 within 1 %;
    its 1 kHz octave starts 45.1 dB over its noise where that of B0 starts
    44.7 dB over it, and reads the T30 of 1.028 s ISO 3382-1:2009, 5.3.2
    asks 45 dB for. The two slopes of C, cut at
    5 s and faded, read as the 8 s record; G is gated at 7.6 s (its last
    5 %), at 4.0 s, or at 6.5 s and followed by 1 s of digital silence, and
    reads as the same record ending in digital silence at 6.5 s. A8 is A1
    over a background 24 dB under the peak, which its decay meets 0.4 s
    after the direct sound: it reads as A7, its record ungated, EDT within
    7 ms.
    """
    every = records()
    result, advisories = measured(every[name])
    reference, _ = measured(every[unedited])
    assert verdict(every[name]).faded == pytest.approx(seconds, abs=1e-3)
    assert edited_at(advisories) == pytest.approx(seconds, abs=1e-3)
    gained = (3,) if name == "B1" else ()
    for index in gained:
        assert bool(result.t30_valid[index])
        assert not bool(reference.t30_valid[index])
        assert result.t30[index] == pytest.approx(1.028, abs=5e-4)
    assert_reads_as(result, reference, atol, gained=gained)


def test_a_background_that_stops_before_the_end_is_read_where_it_held() -> None:
    """E1: a decay of T = 1 s over a noise 40 dB down that stops at 6.5 s.

    The record ends 15 dB under that noise, and is read where the noise held
    it, 6.07 s after its direct sound: the noise the decay met, 37 dB to 40 dB
    under the start of its curve, leaves T20 in the octaves from 250 Hz up,
    and no T30 in any. The 125 Hz octave, whose B T is 98, is asked for
    39.1 dB for its T20 and holds 36.8 dB.
    """
    result, advisories = measured(records()["E1"])
    assert edited_at(advisories) == pytest.approx(6.07, abs=1e-3)
    np.testing.assert_array_equal(result.t20_valid, [False, True, True, True, True])
    np.testing.assert_allclose(
        result.t20[result.t20_valid], [1.029, 1.035, 0.993, 1.006], atol=5e-4
    )
    assert not np.any(result.t30_valid)


# ---------------------------------------------------------------------------
# What must not be read as an edited end
# ---------------------------------------------------------------------------


def _without_the_rule(
    monkeypatch: pytest.MonkeyPatch, x: np.ndarray, decay_filtering: str
) -> room.RoomAcousticsResult:
    """``x`` read with no end left out, as the library read it before the rule."""
    with monkeypatch.context() as patched:
        patched.setattr(_decay, "_edited_end", lambda *_: None)
        result, _ = measured(x, decay_filtering)
    return result


def assert_unchanged(
    monkeypatch: pytest.MonkeyPatch,
    x: np.ndarray,
    decay_filtering: str = "time_reversed",
) -> list[str]:
    """``x`` reads as it did before the rule, and no warning names an edit."""
    assert math.isnan(verdict(x).faded)
    result, advisories = measured(x, decay_filtering)
    before = _without_the_rule(monkeypatch, x, decay_filtering)
    for name in (*_FIELDS, "edt_valid", "t20_valid", "t30_valid"):
        np.testing.assert_array_equal(
            getattr(result, name), getattr(before, name), name
        )
    assert not any(EDITED.search(text) for text in advisories), advisories
    return advisories


@pytest.mark.parametrize(
    ("name", "kind", "seconds"),
    [
        ("A0", "decay", math.nan),
        ("A7", "decay", math.nan),
        ("B0", "decay", math.nan),
        ("C0", "decay", math.nan),
        ("D0", "decay", math.nan),
        ("D1", "decay", math.nan),
        ("E0", "resounds", 2.940),
        ("F0", "decay", math.nan),
        ("F1", "decay", math.nan),
        ("F2", "decay", math.nan),
        ("G1", "stopped", 2.056),
        ("G3", "decay", math.nan),
        ("H0", "steady", math.nan),
        ("H1", "resounds", 5.540),
    ],
)
def test_a_record_that_ends_in_its_background_or_on_its_decay_is_read_whole(
    monkeypatch: pytest.MonkeyPatch, name: str, kind: str, seconds: float
) -> None:
    """Unedited records, and edits that leave no background to fall under.

    A0, B0, C0 end in their background; D0 is a decay of 6 s as long as its
    record, D1 the same faded over its last 10 %, F0 to F2 a slope of 15 s
    30 dB under a fast one, unfaded or faded over its last 10 % or 3 %: no
    background is met before the fade, which falls along the decay. E0 holds
    a noise 15 dB over its background from 3.0 s to 6.5 s and sounds again
    2.940 s after its direct sound; G1 is gated at 2.0 s, before its decay
    meets its background, and stops there; G3 ends in digital silence; H0 is
    a steady sound that stops, H1 the response heard again 5.6 s after the
    first, 30 dB under it.
    """
    x = records()[name]
    assert_unchanged(monkeypatch, x)
    found = verdict(x)
    assert found.kind == kind
    if math.isnan(seconds):
        assert math.isnan(found.time)
    else:
        assert found.time == pytest.approx(seconds, abs=1e-3)


@pytest.mark.parametrize(
    ("slow_t", "level_db", "seconds"),
    [(15.0, -30.0, 5.0), (8.0, -30.0, 3.0), (10.0, -28.0, 4.0), (4.0, -30.0, 1.5)],
)
@pytest.mark.parametrize("pre_roll", [-100.0, "end", "end - 5", "end + 10"])
@pytest.mark.parametrize("faded", [0.0, 0.10])
def test_a_slow_second_slope_under_a_fade_is_no_edited_end(
    monkeypatch: pytest.MonkeyPatch,
    slow_t: float,
    level_db: float,
    seconds: float,
    pre_roll: float | str,
    faded: float,
) -> None:
    """A fast decay, a slow one under it that meets no background, a fade.

    The slow slope ends where the record does, at ``level_db - 60 seconds /
    slow_t`` dB, and the fade of its last 10 % falls 10 dB or more under that
    level. The 5.3.3 line of the record cut before the fade meets its noise
    after the start of what it held, not before: the record held no
    background, and is read whole whatever the noise before its direct
    sound, from 100 dB down to 10 dB over the level the slow slope ends at.
    """
    n = round(seconds * FS)
    body = (
        decay(0.5 if seconds > 2.0 else 0.25, n, 11)
        + 10.0 ** (level_db / 20.0) * decay(slow_t, n, 12)
        + noise(n, -100.0, 13)
    )
    end = round(level_db - 60.0 * seconds / slow_t)
    shift = {"end": 0, "end - 5": -5, "end + 10": 10}
    db = pre_roll if isinstance(pre_roll, float) else float(end + shift[pre_roll])
    x = np.concatenate((noise(800, db, 14), body))
    assert_unchanged(monkeypatch, fade(x, faded) if faded else x)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Not reached: bands gated one after another, 2 kHz at 3 s to 125 Hz at "
        "7 s, leave the broadband response no fall under a level it held, and "
        "the 125 Hz T30 reads 7.142 s, no longer flagged valid (471 permille), "
        "and the 250 Hz and 500 Hz T30 read 1.077 s and 1.142 s, flagged valid, "
        "for 0.949 s and 1.009 s"
    ),
)
def test_bands_gated_one_after_another_read_as_the_record_without_the_gates() -> None:
    """A4: the decay of A0 with each octave gated 40 dB at its own time."""
    result, _ = measured(records()["A4"])
    reference, _ = measured(records()["A0"])
    assert_reads_as(result, reference, 0.05)


# ---------------------------------------------------------------------------
# What sounds or stops before the edit is still read
# ---------------------------------------------------------------------------


@functools.cache
def sequels() -> dict[str, np.ndarray]:
    """A burst, the response again, a sound that stops; gated or faded or not."""
    pre = round(0.05 * FS)
    n = 8 * FS
    t = np.arange(n) / FS

    def recorded(body: np.ndarray) -> np.ndarray:
        return np.concatenate((noise(pre, -55.0, 40), body + noise(n, -55.0, 41)))

    first = decay(1.0, n, 42)
    burst = np.where((t >= 4.0) & (t < 4.3), 1.0, 0.0) * noise(n, -40.0, 43)
    again = np.zeros(n)
    k = round(4.0 * FS)
    again[k:] = 10.0 ** (-30.0 / 20.0) * decay(1.0, n - k, 44)
    stop = first * (t < 0.5)
    built = {
        "R0": recorded(first + burst),
        "R1": gate(recorded(first + burst), 6.5 + pre / FS, 40.0),
        "R2": fade(recorded(first + burst), 0.15),
        "Q0": recorded(first + again),
        "Q1": gate(recorded(first + again), 7.0 + pre / FS, 40.0),
        "S0": recorded(stop),
        "S1": gate(recorded(stop), 6.5 + pre / FS, 40.0),
    }
    return {
        name: np.ascontiguousarray(x, dtype=np.float64) for name, x in built.items()
    }


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("name", "unedited"), [("R1", "R0"), ("R2", "R0"), ("Q1", "Q0"), ("S1", "S0")]
)
def test_a_later_sound_or_a_stop_before_the_edit_reads_as_without_it(
    name: str, unedited: str, decay_filtering: str
) -> None:
    """A burst 15 dB over the background at 4.0 s, the response again at 4.0 s
    30 dB under the first, or the sound stopped at 0.5 s; then gated 40 dB at
    6.5 s or 7.0 s, or faded over the last 15 %.

    Read on the gated tenth, R1 stops at 6.55 s and reads T30 of 23 s valid in
    four octaves, Q1 T30 of 28 s to 31 s valid in three, and S1 T20 and T30
    where the unedited record reads none. Read to where the level it held
    falls, 6.08 s after its direct sound, or 7.01 s for Q1, each reads as
    the unedited record: it sounds again 3.977 s after its direct sound, or
    stops 0.503 s after it against 0.508 s, with the same flags in every band,
    T20 and T30 to three decimals, and EDT within 1 ms.
    """
    edited, unedited_x = sequels()[name], sequels()[unedited]
    before, after = verdict(edited), verdict(unedited_x)
    assert before.kind == after.kind
    assert before.time == pytest.approx(after.time, abs=0.006)
    assert before.faded == pytest.approx(7.01 if name == "Q1" else 6.08, abs=1e-3)
    result, _ = measured(edited, decay_filtering)
    reference, _ = measured(unedited_x, decay_filtering)
    assert_reads_as(result, reference, 6e-4, edt_atol=1e-3)


# ---------------------------------------------------------------------------
# A background only the low bands have met
# ---------------------------------------------------------------------------


def _rumble(n: int, db: float, seed: int) -> np.ndarray:
    sos = signal.butter(4, 100.0, btype="low", fs=FS, output="sos")
    y = signal.sosfilt(sos, np.random.default_rng(seed).standard_normal(n + FS))[FS:]
    return 10.0 ** (db / 20.0) * y / np.sqrt(np.mean(y * y))


def _over_a_rumble(seconds: float, *, two: bool) -> np.ndarray:
    """A decay above 180 Hz over a rumble under 100 Hz 30 dB down."""
    pre = round(0.05 * FS)
    n = round(seconds * FS)
    if two:
        body = decay(0.25, n, 55) + 10.0 ** (-17.0 / 20.0) * decay(2.6, n, 56)
    else:
        body = decay(2.5, n, 54)
    sos = signal.butter(4, 180.0, btype="high", fs=FS, output="sos")
    body = signal.sosfilt(sos, body)
    return np.concatenate(
        (
            _rumble(pre, -30.0, 50) + noise(pre, -95.0, 51),
            body + _rumble(n, -30.0, 52) + noise(n, -95.0, 53),
        )
    )


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("name", "slopes", "atol"), [("T1", 1, 0.002), ("T2", 1, 0.002), ("U1", 2, 0.003)]
)
def test_bands_still_decaying_at_an_edit_read_as_the_longer_record(
    name: str, slopes: int, atol: float, decay_filtering: str
) -> None:
    """T = 2.5 s above 180 Hz, and a rumble under 100 Hz all that the
    broadband response holds before the edit; 3 s, faded over its last 35 %
    (T1, and U1 of two slopes) or gated 40 dB at 2.5 s (T2).

    Read whole, T2 stops and reads no decay time, and T1 reads at 250 Hz a
    T30 of 3.44 s, flagged valid, over the faded end. Every band ends where
    the record is read to end, and from 500 Hz to 4 kHz reads the response
    recorded 12 s long, which meets its background in every band, within
    0.002 s, and U1 within 0.003 s, as its unfaded 3 s record does; the
    250 Hz octave of T1 and T2 reads its T20 within 0.6 % and no T30.
    """
    x = _over_a_rumble(3.0, two=slopes == 2)
    edited = fade(x, 0.35) if name != "T2" else gate(x, 2.5 + 0.05, 40.0)
    result, advisories = measured(edited, decay_filtering, (63.0, 4000.0))
    reference, _ = measured(
        _over_a_rumble(12.0, two=slopes == 2), decay_filtering, (63.0, 4000.0)
    )
    assert len([text for text in advisories if EDITED.search(text)]) == 1
    upper = slice(3, 7)
    for name_t in ("t20", "t30"):
        assert np.all(getattr(result, f"{name_t}_valid")[upper])
        np.testing.assert_allclose(
            getattr(result, name_t)[upper],
            getattr(reference, name_t)[upper],
            atol=atol,
        )
    if slopes == 1:
        assert not bool(result.t30_valid[2])
        np.testing.assert_allclose(result.t20[2], reference.t20[2], rtol=0.006)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize("name", ["T1", "T2"])
def test_a_band_that_meets_no_noise_ends_where_the_record_is_read_to(
    name: str, decay_filtering: str
) -> None:
    """The octaves of 63 Hz and 125 Hz of T1 and T2 hold the rumble alone.

    No line crosses its noise there, so nothing stops the curve of A.3.5 but
    the end the record is read to, 2.250 s after the direct sound, and those
    of the 250 Hz octave and up end there too or where they meet their noise.
    The curve ran on over the fade or the gate to 3.000 s, whose last tenth
    was then what the edit left of the rumble: a steady sound read an early
    decay time of 14 s to 17 s, not flagged valid, where it holds none and
    the unedited record reads none.
    """
    x = _over_a_rumble(3.0, two=False)
    edited = fade(x, 0.35) if name == "T1" else gate(x, 2.5 + 0.05, 40.0)
    result, advisories = measured(edited, decay_filtering, (63.0, 4000.0))
    ends = edited_at(advisories)
    unedited, _ = measured(x, decay_filtering, (63.0, 4000.0))
    assert np.isnan(result.edt[:2]).all()
    assert np.isnan(unedited.edt[:2]).all()
    np.testing.assert_allclose(result.edt[2:], unedited.edt[2:], rtol=0.002)
    for band in (63.0, 250.0, 4000.0):
        with pytest.warns(room.RoomAcousticsWarning) as caught:
            curve = room.decay_curve(
                edited,
                FS,
                band=band,
                quantity="early_decay",
                decay_filtering=decay_filtering,
            )
        assert edited_at([str(item.message) for item in caught]) == ends
        assert curve.times[-1] <= ends + 0.5e-3, band


def test_an_open_iacc_window_of_a_band_that_meets_no_noise_closes_there_too() -> None:
    """T2 at one ear, and at the other the same with a rumble of its own on top.

    The window of B.1 left open closes in the octave of 63 Hz, which meets no
    noise, where the record is read to end: the octave reads what a window
    closed at 2.250 s reads, 0.686, and not the 0.700 of one that runs over the
    gate.
    """
    x = _over_a_rumble(3.0, two=False)
    left = gate(x, 2.55, 40.0)
    right = gate(x + _rumble(x.size, -30.0, 77), 2.55, 40.0)

    def coefficient(stop: float | None) -> tuple[float, list[float]]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.interaural_cross_correlation(
                left, right, FS, window=(0.0, stop), limits=(60.0, 70.0)
            )
        found = [ANY_EDITED.search(str(item.message)) for item in caught]
        return float(result.coefficient[0]), [float(m.group(1)) for m in found if m]

    left_open, times = coefficient(None)
    assert times == [2.25, 2.25]
    assert left_open == pytest.approx(coefficient(2.25)[0], abs=1e-12)
    assert left_open == pytest.approx(0.6858, abs=5e-4)
    assert coefficient(2.95)[0] == pytest.approx(0.6997, abs=5e-4)


# ---------------------------------------------------------------------------
# The offset of a background an edit takes down with it
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("dc", [0.003, 0.01])
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_offset_of_an_edited_end_is_that_of_the_record_before_it(
    dc: float, decay_filtering: str
) -> None:
    """A0 on an offset of 0.003 or 0.01, gated 40 dB at 6.5 s.

    The gate takes the offset down with the background: its last tenth
    holds a hundredth of it, and read there the offset was 3e-5 for 3e-3
    and 0.0 for 0.01, which moved the 125 Hz EDT from 0.955 s to 0.945 s.
    The offset is that of the record read to where it is read to end, and
    the gated record reads as the record does ungated on its offset.
    """
    x = records()["A0"] + dc
    live = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(live, FS)
    given = _decay.GivenRecord(live, FS, onset)
    assert _decay.background_offset(given) == pytest.approx(dc, rel=0.02)
    edited = gate(x, 6.5, 40.0)
    found = verdict(edited)
    assert found.faded == pytest.approx(6.0, abs=1e-3)
    gated = _decay.GivenRecord(edited[: _decay.live_length(edited)], FS, onset)
    whole = _decay.background_offset(gated)
    assert abs(whole) < 0.02 * dc
    assert _decay.read_offset(gated, found, whole) == pytest.approx(dc, rel=0.02)
    result, _ = measured(edited, decay_filtering)
    reference, _ = measured(x, decay_filtering)
    assert_reads_as(result, reference, 0.002, edt_atol=1e-4)
    np.testing.assert_allclose(result.c80, reference.c80, atol=0.01)


# ---------------------------------------------------------------------------
# Every measure that reads the bands says where it read them to
# ---------------------------------------------------------------------------

#: The text of an edited end, in an advisory of any measure.
ANY_EDITED = re.compile(
    r"ends under the background its decay met.*ends ([0-9.]+) s after"
)


_MEASURES = {
    "decay_curve": lambda x: room.decay_curve(x, FS, band=125.0),
    "decay_time": lambda x: room.decay_time(x, FS, OCTAVES),
    "room_parameters": lambda x: room.room_parameters(x, FS, OCTAVES, 1),
    "sound_pressure_exposure_level": lambda x: room.sound_pressure_exposure_level(
        x, FS, limits=OCTAVES
    ),
    "sound_strength": lambda x: room.sound_strength(
        x, fs=FS, reference_level=np.zeros(5), limits=OCTAVES
    ),
    "early_lateral_energy_fraction": lambda x: room.early_lateral_energy_fraction(
        x, 0.5 * x, FS, limits=OCTAVES
    ),
    "late_lateral_sound_level": lambda x: room.late_lateral_sound_level(
        x, 0.5 * x, fs=FS, reference_level=np.zeros(5), limits=OCTAVES
    ),
    "stage_support": lambda x: room.stage_support(x, FS, limits=OCTAVES),
    "interaural_cross_correlation": lambda x: room.interaural_cross_correlation(
        x, 0.9 * x, FS, limits=OCTAVES
    ),
}


@pytest.mark.parametrize("measure", sorted(_MEASURES))
def test_every_measure_that_reads_an_edited_end_says_so(measure: str) -> None:
    """A1 read by each measure whose bands end where the record is read to.

    A decay curve and the auditorium measures read the bands of a record
    as :func:`phonometry.room.room_parameters` does, and end them where it
    does: the 125 Hz curve of A1 ends 6.5 s after the direct sound where it
    ended at 8.0 s, and G, J_LF, L_J, ST and IACC integrate the bands no
    further. Each says so once for each record it reads so, naming the time,
    and none says it of A0, the record ungated.
    """
    times = []
    for name in ("A0", "A1"):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            _MEASURES[measure](records()[name])
        found = [
            m for m in (ANY_EDITED.search(str(item.message)) for item in caught) if m
        ]
        times.append([float(m.group(1)) for m in found])
    assert times[0] == []
    every = {"early_lateral_energy_fraction": 2, "late_lateral_sound_level": 1}
    count = 2 if measure == "interaural_cross_correlation" else every.get(measure, 1)
    assert times[1] == pytest.approx([6.46] * count, abs=1e-3)


# ---------------------------------------------------------------------------
# A forward filter's ringing after the edit is not read
# ---------------------------------------------------------------------------


def test_no_band_is_integrated_past_where_the_record_is_read_to_end() -> None:
    """A response heard again 30 dB down at 4.0 s, low-passed at 700 Hz and
    gated 40 dB at 6.5 s, read through forward filters from 63 Hz to 4 kHz.

    The octave of 4 kHz holds only the background, and is read whole, with
    the ringing a forward filter adds after the record: of a record read to
    end before its fall, that ringing would read the fall and the gate after
    it, 339 samples past that end. No band is integrated past it.
    """
    pre = round(0.05 * FS)
    n = 8 * FS
    low = signal.butter(8, 700.0, btype="low", fs=FS, output="sos")
    body = signal.sosfilt(low, decay(1.0, n, 42))
    k = round(4.0 * FS)
    body[k:] += 10.0 ** (-30.0 / 20.0) * signal.sosfilt(low, decay(1.0, n - k, 44))
    x = gate(
        np.concatenate((noise(pre, -55.0, 40), body + noise(n, -55.0, 41))),
        6.5 + pre / FS,
        40.0,
    )
    live = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(live, FS)
    found = verdict(x)
    assert found.kind == "resounds"
    given = _decay.GivenRecord(live, FS, onset)
    offset = _decay.read_offset(given, found, _decay.background_offset(given))
    bank = BandBank(FS, (63.0, 4000.0), 1)
    ends = onset.index + round(found.faded * FS)
    for index in range(bank.bandwidths.size):
        integration = _decay.analyse_band(
            given,
            bank,
            index,
            time_reversed=False,
            early=False,
            offset=offset,
            verdict=found,
        ).integration
        assert integration.stop - integration.record_start <= ends, index


def test_a_band_left_with_too_few_samples_is_read_as_it_was_recorded() -> None:
    """An end three samples after the start leaves nothing to integrate.

    Four samples are the fewest a band is integrated on: read to an end that
    leaves them, the band ends there, with no ringing after it, and one sample
    earlier it keeps the end it was recorded with.
    """
    span = _decay.BandSpan(
        start=100,
        record_start=0,
        record_stop=1000,
        guard=0,
        smooth=8,
        origin=100,
        ringing=50,
    )
    q = np.ones(1000)
    longer, shorter = (
        _decay.SquaredBand(q, 1000.0, span, _decay.Verdict(faded=faded))
        for faded in (0.004, 0.003)
    )
    kept = _decay._ends_where_the_record_does(longer).span
    assert (kept.stop, kept.ringing) == (104, 0)
    assert _decay._ends_where_the_record_does(shorter) is shorter
