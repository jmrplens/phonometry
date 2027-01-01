#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Records that hold no decay to read, and the sound decays that must not move.

ISO 3382-1:2009, 3.1 defines the decay curve as the decay of the sound
pressure level "after the sound source has stopped", and 4.2.2.3 asks the
record to run on into "the final background level following the decay". A
record of tone bursts, of a steady sound that stops, of a decay followed by
a second sound, or of a decay gated before it reaches its background holds
no such decay, or not only one, and a line fitted to it gives a number that
is no decay time.

The standards print no example of such a record. The anchors are closed
forms and invariances:

- the backward integral of a steady sound of length L is
  10 lg((L - t)/L), whatever the sound, so its early decay time is a
  property of L alone (6.34 L), and its C80 is -10.6 dB for any L of a
  second;
- the energy ratios of a train of bursts are those of their energies:
  1, 0.25 and 0.0625 give D50 = 1/1.3125;
- a decay gated into its background reads what the same record ending at
  the gate reads, and a sound decay with a dropout, a click or a gap reads
  what it reads without the record-level reading of its broadband response.
"""

from __future__ import annotations

import math
import re
import warnings
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from scipy import signal
from signal_contract import assert_same

from phonometry import room
from phonometry.room import _decay, acoustics, auditorium

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

FS = 48000

#: Samples of background before the direct sound: 50 ms.
PRE = 2400

#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)

OCTAVES = ((125.0, 4000.0), 1)
THIRDS = ((50.0, 5000.0), 3)
BROADBAND = (None, 1)
ANALYSES = [OCTAVES, THIRDS, BROADBAND]
ANALYSIS_IDS = ["octaves", "thirds", "broadband"]

CHAPEL = Path(__file__).parent.parent / "data" / "audio" / "nikolauskapelle"
XL2 = Path(__file__).parent.parent / "data" / "audio" / "xl2"

#: What each warning of a record with no decay to read says.
STEADY = "holds no decay: from the start of its direct sound"
ARRIVALS = "holds separate arrivals and no decay"
EDITED = re.compile(
    r"The record ends under the background its decay met.*ends ([0-9.]+) s after"
)
RESOUNDS = "The response sounds again"
BAND_RESOUNDS = "sounds again before its decay meets its background"
STOPPED = "stops .* after its direct sound"
STEADY_BAND = "holds a steady sound that stops"


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


def white(n: int, power: float, seed: int) -> np.ndarray:
    return math.sqrt(power) * np.random.default_rng(seed).standard_normal(n)


def response(
    *,
    t60: float = 1.0,
    seconds: float = 2.5,
    dr_db: float = -6.0,
    gap_ms: float = 10.0,
    seed: int = 1,
) -> np.ndarray:
    """A direct impulse after exact zeros, a gap of exact zeros, a diffuse tail.

    The tail is Gaussian noise falling 60 dB in ``t60``, holding 10^(-dr/10)
    times the energy of the direct sound.
    """
    n = round(seconds * FS)
    x = np.zeros(n)
    x[PRE] = 1.0
    start = PRE + round(gap_ms * 1e-3 * FS)
    t = np.arange(n - start) / FS
    power = 10.0 ** (-dr_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / FS))
    x[start:] = white(t.size, power, seed) * np.exp(-A60 * t / t60)
    return x


def tail_power(t60: float = 1.0, dr_db: float = -6.0) -> float:
    """Power of the tail of :func:`response` where it starts."""
    return 10.0 ** (-dr_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / FS))


def with_floor(x: np.ndarray, db: float, seed: int = 99) -> np.ndarray:
    """White noise ``db`` under the peak power of ``x``, over the whole record."""
    return x + white(x.size, float(np.max(x * x)) * 10.0 ** (db / 10.0), seed)


def noise_burst(ms: float, seed: int = 5) -> np.ndarray:
    """Noise falling 43 dB over its length."""
    n = round(ms * 1e-3 * FS)
    return white(n, 1.0, seed) * np.exp(-5.0 * np.arange(n) / n)


def tone(ms: float, frequency: float = 1000.0) -> np.ndarray:
    return np.sin(2.0 * np.pi * frequency * np.arange(round(ms * 1e-3 * FS)) / FS)


def train(
    wave: np.ndarray, arrivals: list[tuple[float, float]], seconds: float = 2.0
) -> np.ndarray:
    """``wave`` at each ``(time, amplitude)`` after the pre-roll."""
    x = np.zeros(round(seconds * FS))
    for time, amplitude in arrivals:
        start = PRE + round(time * FS)
        x[start : start + wave.size] += amplitude * wave[: x.size - start]
    return x


#: Three bursts at 0, 0.2 and 0.5 s, of amplitudes 1, 0.5 and 0.25.
THREE = [(0.0, 1.0), (0.2, 0.5), (0.5, 0.25)]


def bursts() -> np.ndarray:
    """Three 30 ms bursts of noise: energies 1, 0.25 and 0.0625."""
    return train(noise_burst(30.0), THREE)


def stopped_tone(seconds: float = 1.0) -> np.ndarray:
    """A 1 kHz tone of ``seconds``, then a second of exact zeros."""
    return np.concatenate([np.zeros(PRE), tone(1e3 * seconds), np.zeros(FS)])


def calibrator() -> np.ndarray:
    """Two seconds of the 1 kHz tone of a sound calibrator, recorded."""
    sf = pytest.importorskip("soundfile")
    data, _ = sf.read(XL2 / "calibration_113_7dB.wav")
    return np.asarray(data[: 2 * FS], dtype=np.float64)


def passing_van() -> np.ndarray:
    """A van passing a microphone at 60 km/h, recorded: no decay at all."""
    sf = pytest.importorskip("soundfile")
    data, _ = sf.read(XL2 / "passby_0566_van_60kmh.wav")
    return np.asarray(data, dtype=np.float64)


def chapel() -> tuple[np.ndarray, int]:
    """The omnidirectional response of a measured chapel."""
    data = np.load(CHAPEL / "s1_do_r1_w.npz")
    return np.asarray(data["w"], dtype=np.float64).ravel(), int(data["fs"])


def steady_in_room(seconds: float, t60: float, seed: int = 31) -> np.ndarray:
    """Noise of ``seconds`` heard through a room of ``t60``, read from its start.

    The interrupted-noise record of ISO 3382-1:2009, 5.2 before the source
    stops, and its decay after, in a floor 60 dB under the steady level.
    """
    n = round(seconds * FS)
    source = white(n, 1.0, seed)
    t = np.arange(round(2.2 * t60 * FS)) / FS
    room_response = white(t.size, 1.0, seed + 1) * np.exp(-A60 * t / t60)
    heard = signal.fftconvolve(source, room_response)
    x = np.concatenate([np.zeros(PRE), heard, np.zeros(FS // 2)])
    level = float(np.mean(heard[n // 2 : n] ** 2))
    return x + white(x.size, level * 1e-6, seed + 2)


def flat_direct(ms: float, amplitude: float = 1.0) -> np.ndarray:
    """A direct sound held flat for ``ms``, then a gap and a tail of T = 1 s."""
    x = response(dr_db=-6.0, gap_ms=ms + 13.0, seed=7)
    x[PRE : PRE + round(ms * 1e-3 * FS)] = amplitude
    return x


def gated(
    depth_db: float, *, floor_db: float = -70.0
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A decay of T = 1 s gated ``depth_db`` down, in a floor ``floor_db`` down.

    :return: The record gated, its floor running on after the gate; the
        decay alone, ending at the gate; and the decay never gated, in the
        same floor.
    """
    decay = response(
        seconds=PRE / FS + depth_db / 60.0 + 1.0, dr_db=6.0, gap_ms=0.0, seed=21
    )
    floor = white(decay.size, tail_power(dr_db=6.0) * 10.0 ** (floor_db / 10.0), 22)
    cut = PRE + round(depth_db / 60.0 * FS)
    x = decay.copy()
    x[cut:] = 0.0
    return x + floor, decay[:cut], decay + floor


def analysed(
    x: np.ndarray, analysis: tuple[Any, int], fs: float = FS, **options: Any
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """``room_parameters`` of ``x``, and the text of each warning it gave."""
    limits, fraction = analysis
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", room.RoomAcousticsWarning)
        result = room.room_parameters(
            x, fs, limits=limits, fraction=fraction, **options
        )
    return result, [str(warning.message) for warning in caught]


def decay_times(result: room.RoomAcousticsResult) -> np.ndarray:
    return np.concatenate(
        [
            np.atleast_1d(result.edt),
            np.atleast_1d(result.t20),
            np.atleast_1d(result.t30),
        ]
    )


def flags(result: room.RoomAcousticsResult) -> np.ndarray:
    """The three flags of every band, EDT, T20 and T30, one row each."""
    return np.array([result.edt_valid, result.t20_valid, result.t30_valid])


def said(advisories: list[str], pattern: str) -> bool:
    import re

    return any(re.search(pattern, text) for text in advisories)


def without_the_verdict(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read every record as one decay, as the analysis did before it read its response."""
    monkeypatch.setattr(_decay, "record_verdict", lambda *_, **__: _decay.Verdict())


# ---------------------------------------------------------------------------
# Records with no decay: no decay time, and the cause
# ---------------------------------------------------------------------------

NO_DECAY = {
    "three noise bursts": (bursts, RESOUNDS),
    "three noise bursts, floor 60 dB down": (
        lambda: with_floor(bursts(), -60.0),
        RESOUNDS,
    ),
    "three tone bursts, floor 60 dB down": (
        lambda: with_floor(train(tone(30.0), THREE), -60.0),
        ARRIVALS,
    ),
    "two noise bursts, floor 60 dB down": (
        lambda: with_floor(train(noise_burst(30.0), THREE[:2]), -60.0),
        RESOUNDS,
    ),
    "bursts with 0.5 ms gaps, floor 60 dB down": (
        lambda: with_floor(
            train(white(240, 1.0, 3), [(k * 0.0055, 1.0) for k in range(55)]),
            -60.0,
        ),
        STEADY,
    ),
    "a tone stopped into a floor 60 dB down": (
        lambda: with_floor(stopped_tone(), -60.0),
        STEADY,
    ),
    "a noise stopped into a floor 60 dB down": (
        lambda: with_floor(
            np.concatenate([np.zeros(PRE), white(FS, 1.0, 8), np.zeros(FS - PRE)]),
            -60.0,
        ),
        STEADY,
    ),
    "a calibrator tone": (calibrator, STEADY),
    "a van passing by": (passing_van, RESOUNDS),
}


@pytest.mark.parametrize("analysis", ANALYSES, ids=ANALYSIS_IDS)
@pytest.mark.parametrize("name", list(NO_DECAY))
def test_a_record_with_no_decay_reads_no_decay_time(
    name: str, analysis: tuple[Any, int]
) -> None:
    """Every decay time is NaN, never a number flagged valid, and the cause is named.

    Before the broadband response was read for a decay, three noise bursts
    read EDT up to 14 s in octave bands, a tone stopped into its background
    read EDT 6.34 s, T20 1.56 s and T30 1.47 s broadband, and a calibrator
    tone read EDT in 18 one-third-octave bands.
    """
    make, cause = NO_DECAY[name]
    result, advisories = analysed(make(), analysis)
    assert np.all(np.isnan(decay_times(result)))
    assert not np.any(result.edt_valid | result.t20_valid | result.t30_valid)
    assert said(advisories, cause), advisories


def test_a_steady_tone_that_stops_falls_as_its_closed_form() -> None:
    """The broadband curve of a stopped tone is 10 lg((L - t)/L), and no line.

    A line fitted to it from 0 dB to -10 dB reads 6.34 L, whatever the tone:
    the early decay time a stopped tone of 1 s read, flagged valid. The
    curve is kept as it is; the time read off it is not.
    """
    length = 1.0
    x = stopped_tone(length)
    curve = room.decay_curve(x, FS, quantity="early_decay")
    held = (curve.times > 0.0) & (curve.times < 0.95 * length)
    closed = 10.0 * np.log10((length - curve.times[held]) / length)
    np.testing.assert_allclose(curve.levels[held], closed, atol=0.02)
    reach = curve.times[held][curve.levels[held] >= -10.0]
    slope = np.polyfit(reach, curve.levels[held][: reach.size], 1)[0]
    assert -60.0 / slope == pytest.approx(6.34 * length, rel=0.01)
    result, advisories = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, STEADY)


def test_the_closed_form_of_a_steady_sound_beats_a_line() -> None:
    """A curve that is the stop of a steady sound is told from a line, and back."""
    times = np.linspace(0.0, 0.9, 200)
    stop = 1.0
    steady = 10.0 * np.log10((stop - times) / stop)
    slope, intercept = np.polyfit(times, steady, 1)
    assert _decay._steady_gain(times, steady, slope, intercept, 0.0) > 0.0
    line = -60.0 * times
    noisy = line + 0.1 * np.random.default_rng(3).standard_normal(times.size)
    slope, intercept = np.polyfit(times, noisy, 1)
    assert _decay._steady_gain(times, noisy, slope, intercept, 0.0) < 0.0


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_the_ratios_of_bursts_are_their_own(analysis: tuple[Any, int]) -> None:
    """C, D and Ts of three bursts are the record's own integrals.

    The first burst ends 30 ms after its start and the others come at
    200 ms and 500 ms, so D50 is the first burst's share of the energy,
    1/1.3125, and Ts the energy-weighted mean of their times, whatever the
    band. With a floor 60 dB down the noise is taken off.
    """
    clean = bursts()
    noisy = with_floor(clean, -60.0)
    onset = _decay.broadband_onset(clean, FS)
    start = onset.start
    power = clean[start:] ** 2
    times = (np.arange(start, clean.size) - onset.index) / FS
    centre = float(np.sum(times * power) / np.sum(power))
    for x in (clean, noisy):
        result, _ = analysed(x, analysis)
        np.testing.assert_allclose(result.d50, 1.0 / 1.3125, atol=0.01)
        if analysis == BROADBAND:
            np.testing.assert_allclose(result.ts, centre, atol=0.002)


def test_a_steady_sound_reads_its_own_clarity() -> None:
    """A steady sound of a second has C80 = 10 lg(0.080/0.920) = -10.6 dB."""
    result, _ = analysed(stopped_tone(1.0), BROADBAND)
    closed = 10.0 * math.log10(0.080 / (1.0 - 0.080))
    assert float(result.c80[0]) == pytest.approx(closed, abs=0.05)


@pytest.mark.parametrize(
    ("seconds", "t60"), [(0.3, 0.3), (1.0, 1.0), (3.0, 2.0)], ids=["0.3s", "1s", "3s"]
)
def test_a_steady_sound_heard_in_a_room_reads_no_decay_time(
    seconds: float, t60: float
) -> None:
    """Noise heard through a room from its start holds its level, then decays.

    The decay after it stops is the interrupted-noise method (ISO 3382-1:2009,
    5.2), to be read from the stop; read from the start of the sound, T20
    and T30 start inside the level it holds and run past its stop. Read
    with only the early decay time withheld, T20 of the 3 s sound in a room
    of T = 2 s came out 85 % long, flagged valid.
    """
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(steady_in_room(seconds, t60), analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STEADY)


def test_a_flat_direct_sound_reads_no_decay_time() -> None:
    """A direct sound held flat for 12 ms is a steady sound that stops.

    No measured direct sound is flat for 12 ms. Its T20 and T30 are lost
    with its early decay time: in octave bands they read 80 % and 42 %
    short where the record holds them.
    """
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(flat_direct(12.0), analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STEADY)


# ---------------------------------------------------------------------------
# A second sound, and clicks
# ---------------------------------------------------------------------------


def second_sound() -> np.ndarray:
    """A decay of T = 1 s, and a second one at 0.3 of it 1.5 s later."""
    first = response(seconds=3.5)
    second = response(seconds=2.0, seed=7)
    x = first.copy()
    start = round(1.5 * FS)
    x[start : start + second.size] += 0.3 * second[: x.size - start]
    return x + white(x.size, tail_power() * 10.0**-4.5, 99)


@pytest.mark.parametrize("analysis", ANALYSES, ids=ANALYSIS_IDS)
def test_a_second_sound_keeps_decay_times_clear_of_its_energy(
    analysis: tuple[Any, int],
) -> None:
    """The record cannot tell whether a later sound belongs to the response.

    No decay time is read within 10 dB of the energy it holds, which in a
    second response at 0.3 of the first leaves none; the record read EDT up
    to 26 s and T20 up to 14.5 s before.
    """
    result, advisories = analysed(second_sound(), analysis)
    assert said(advisories, RESOUNDS)
    assert np.all(np.isnan(decay_times(result)))
    assert np.all(result.truncation_level > -20.0)


def cut_before_the_later_sound(x: np.ndarray, advisories: list[str]) -> np.ndarray:
    """``x`` up to 50 ms before the instant its warning gives for the later sound."""
    found = [
        re.search(rf"{RESOUNDS} ([0-9.]+) s after its direct sound", text)
        for text in advisories
    ]
    (seconds,) = [float(match.group(1)) for match in found if match]
    return x[: PRE + round((seconds - 0.05) * FS)]


#: What the warning of a later sound says of the record cut before it.
CUT_IS_NO_REMEDY = (
    "If that sound is not part of the response, as a distortion image of a swept "
    "sine or a second shot is not, the record can be cut before it and read again. "
    "The cut record need not read the decay times withheld here, can lose some that "
    "are read here, as in a band that still decays at the cut, and can sound again "
    "itself."
)


def test_a_record_cut_before_a_later_sound_reads_the_first_sound_alone() -> None:
    """T = 1 s over a background 80 dB down, and a second shot 2 s on.

    The record cannot tell whether that sound belongs to the response, and
    reads no T30 in any octave (ISO 3382-1:2009, 5.3.3); the warning says
    under which condition to cut it. Cut 50 ms before the instant the
    warning gives, it says nothing and reads the T30 of the first sound with
    no second one, every octave valid.
    """
    alone = with_floor(response(seconds=4.0), -80.0)
    x = alone.copy()
    start = round(2.0 * FS)
    x[start:] += 0.05 * response(t60=0.3, seconds=2.0, seed=2)
    result, advisories = analysed(x, OCTAVES)
    assert [text for text in advisories if text.endswith(CUT_IS_NO_REMEDY)]
    assert np.all(np.isnan(result.t30))
    cut, silent = analysed(cut_before_the_later_sound(x, advisories), OCTAVES)
    clean, _ = analysed(alone, OCTAVES)
    assert silent == []
    assert np.all(cut.t30_valid)
    np.testing.assert_allclose(cut.t30, clean.t30, rtol=0.005)


def test_a_band_still_decaying_at_the_cut_loses_its_decay_time() -> None:
    """T = 2 s under 300 Hz and 0.5 s over it, and a treble sound 1.2 s on.

    Whole, the record reads T20 in the octaves of 125 Hz and 250 Hz, which
    still decay when it sounds again and hold none of the later sound, and
    none from 1 kHz up, which do. Cut before the later sound, those four
    octaves read it, and the two low ones end before their decay has fallen
    the 35 dB a T20 asks (ISO 3382-1:2009, 5.3.2 and 5.3.3) and lose theirs.
    """
    low, high = (
        signal.sosfilt(
            signal.butter(4, 300.0, kind, fs=FS, output="sos"),
            response(t60=t60, seconds=4.0, seed=seed),
        )
        for kind, t60, seed in (("lowpass", 2.0, 1), ("highpass", 0.5, 2))
    )
    x = low + high
    start = round(1.2 * FS)
    x[start:] += 0.1 * signal.sosfilt(
        signal.butter(4, 1000.0, "highpass", fs=FS, output="sos"),
        response(t60=0.2, seconds=2.8, seed=3),
    )
    x = with_floor(x, -70.0)
    result, advisories = analysed(x, OCTAVES)
    assert said(advisories, re.escape(CUT_IS_NO_REMEDY))
    assert np.isfinite(result.t20[:2]).all()
    assert result.t20_valid[:2].all()
    assert np.isnan(result.t20[3:]).all()
    cut, _ = analysed(cut_before_the_later_sound(x, advisories), OCTAVES)
    assert np.isnan(cut.t20[:2]).all()
    assert cut.t20_valid[3:].all()
    np.testing.assert_allclose(cut.t20[3:], 0.5, rtol=0.05)


def test_a_band_on_its_background_at_the_cut_can_lose_its_flag() -> None:
    """T = 0.5 s over a background 68 dB down, and a treble sound 2 s on.

    The 63 Hz octave has met its background long before the later sound,
    which it does not hold, and reads one T20, 0.44 s, whole and cut. Whole,
    the record has no decay range, and the T20 is valid by the dynamic range
    of its band. Cut, or recorded without the later sound, it has one, 43 dB
    or 45 dB, for the 46.1 dB that so short a decay in so narrow a band asks,
    and the flag is false: a cut does not lose only what still decays there.
    """
    alone = with_floor(response(t60=0.5, seconds=4.0), -68.0)
    x = alone.copy()
    start = round(2.0 * FS)
    x[start:] += 0.1 * signal.sosfilt(
        signal.butter(4, 1000.0, "highpass", fs=FS, output="sos"),
        response(t60=0.3, seconds=2.0, seed=2),
    )
    octaves = ((63.0, 8000.0), 1)
    result, advisories = analysed(x, octaves)
    assert said(advisories, re.escape(CUT_IS_NO_REMEDY))
    assert np.isnan(result.decay_range[0])
    assert result.t20_valid[0]
    cut, _ = analysed(cut_before_the_later_sound(x, advisories), octaves)
    clean, _ = analysed(alone, octaves)
    for shorter in (cut, clean):
        assert shorter.t20[0] == pytest.approx(result.t20[0], rel=0.005)
        assert 35.0 < shorter.decay_range[0] < 46.0
        assert not shorter.t20_valid[0]


def test_a_record_cut_before_a_later_sound_can_sound_again() -> None:
    """A faint sound 1.5 s on hides under a later one while the record is whole.

    Cut before the louder sound at 2.5 s, the record sounds again 1.49 s
    after its direct sound.
    """
    x = response(t60=0.5, seconds=5.0)
    for at, level, t60, seed in ((1.5, 0.003, 0.1, 4), (2.5, 0.5, 4.0, 8)):
        start = round(at * FS)
        later = response(t60=t60, seconds=5.0 - at, seed=seed)
        x[start:] += level * later[: x.size - start]
    x = with_floor(x, -90.0)
    _, advisories = analysed(x, OCTAVES)
    assert said(advisories, rf"{RESOUNDS} 2\.490 s"), advisories
    _, again = analysed(cut_before_the_later_sound(x, advisories), OCTAVES)
    assert said(again, rf"{RESOUNDS} 1\.490 s"), again


def clicked(amplitude: float, length: int) -> tuple[np.ndarray, np.ndarray, int]:
    """The chapel with two clicks in its tail, and the chapel."""
    x0, fs = chapel()
    x = x0.copy()
    peak = float(np.max(np.abs(x0)))
    if length == 1:
        click = np.array([1.0])
    else:
        k = np.arange(length) - (length - 1) / 2
        click = np.sinc(k / 2.5) * np.hanning(length + 2)[1:-1]
    for at in (round(0.75 * x.size), round(0.85 * x.size)):
        x[at : at + length] += amplitude * peak * click
    return x, x0, fs


def assert_reads_as(result: Any, clean: Any) -> None:  # noqa: ANN401
    """A record with clicks reads as the chapel without them.

    Every decay time within a twentieth of its difference limen of 5 %, and
    C80 within a twentieth of its 1 dB (ISO 3382-1:2009, Table A.1). A band's
    5.3.3 line ends where the band meets its background before a sound
    that rises 10 dB over it once the decay of the record has met its own
    noise (:func:`_decay._meets_background`): what a band filter rings of a
    click there is left out of it. Read as one decay with no verdict, the
    line passes through it, and the click of -39 dB moved T30 of the octave
    at 250 Hz by 0.9 %.
    """
    for field in ("edt", "t20", "t30"):
        np.testing.assert_allclose(
            getattr(result, field), getattr(clean, field), rtol=0.05 / 20.0
        )
    np.testing.assert_allclose(result.c80, clean.c80, rtol=0.0, atol=1.0 / 20.0)


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_a_one_sample_click_is_one_arrival(analysis: tuple[Any, int]) -> None:
    """A click of one sample in the tail is one arrival, not a later sound.

    It stays 10 dB over the noise no longer than the window around it.
    """
    x, x0, fs = clicked(0.03, 1)
    result, advisories = analysed(x, analysis, fs)
    assert not said(advisories, RESOUNDS)
    clean, _ = analysed(x0, analysis, fs)
    assert_reads_as(result, clean)


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_two_clicks_of_five_samples_are_a_later_sound(
    analysis: tuple[Any, int],
) -> None:
    """Two clicks of five samples, -39 dB of the energy, sound after the decay.

    A click of two samples or more lasts longer than the window around one
    sample, so it is a sound, and its energy is what a decay time keeps
    clear of: T30 is lost, T20 stays within 2 % of the chapel without them.
    """
    x, x0, fs = clicked(0.03, 5)
    result, advisories = analysed(x, analysis, fs)
    reference, _ = analysed(x0, analysis, fs)
    assert said(advisories, RESOUNDS)
    assert np.all(np.isnan(result.t30))
    np.testing.assert_allclose(result.t20, reference.t20, rtol=0.02)


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_weak_clicks_change_nothing(analysis: tuple[Any, int]) -> None:
    """The same clicks at a tenth of their height, -59 dB, are no later sound."""
    x, x0, fs = clicked(0.003, 5)
    result, advisories = analysed(x, analysis, fs)
    assert not said(advisories, RESOUNDS)
    clean, _ = analysed(x0, analysis, fs)
    assert_reads_as(result, clean)


# ---------------------------------------------------------------------------
# A decay that stops above its background
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("depth_db", [20.0, 30.0, 35.0, 45.0, 50.0])
def test_a_gated_decay_reads_as_a_record_that_ends_at_the_gate(
    depth_db: float,
) -> None:
    """A decay gated into its background is read as one that ends there.

    The decay of T = 1 s is gated ``depth_db`` down into a floor 70 dB down.
    Its integral runs to the gate less the noise, and the tail C continues
    the line from there (5.3.3), as for the decay alone ending at the gate;
    no decay time is read within 10 dB of the decay it lacks. T20 needs
    35 dB above the gate and T30 50 dB, and where they are read they lie
    within 1 % of the same decay never gated. Integrated to where the floor
    meets its line instead, the floor after a gate 20 dB down is read as
    decay: T20 24 % and T30 31 % short.
    """
    x, at_the_gate, never_gated = gated(depth_db)
    result, advisories = analysed(x, BROADBAND)
    ending, _ = analysed(at_the_gate, BROADBAND)
    reference, _ = analysed(never_gated, BROADBAND)
    for field, needs_db in (("t20", 35.0), ("t30", 50.0)):
        read = float(getattr(result, field)[0])
        if depth_db < needs_db:
            assert math.isnan(read)
        else:
            assert read == pytest.approx(float(getattr(reference, field)[0]), rel=0.01)
        alone = float(getattr(ending, field)[0])
        if not (math.isnan(read) or math.isnan(alone)):
            assert read == pytest.approx(alone, rel=0.005)
    assert said(advisories, STOPPED) == (depth_db < 35.0)


def test_bursts_that_stop_above_their_background_read_no_decay_time() -> None:
    """A train of bursts, each 0.5 ms from the next, stops 12 dB down.

    Read as a record that ends there, every decay time lies within 10 dB of
    the decay it lacks after the stop.
    """
    arrivals = [(k * 0.0055, 0.98**k) for k in range(55)]
    x = with_floor(train(noise_burst(5.0), arrivals), -60.0)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STOPPED)


def test_a_band_with_no_line_before_the_stop_names_the_stop() -> None:
    """A band of a gated burst that shows no decay before the stop names the stop.

    A burst of noise falling 43 dB over 30 ms, gated there into a floor
    60 dB down. A band with no decay line before the stop is integrated to
    the stop with nothing added, and its curve falls to nothing there as
    the curve of a steady sound does, whatever the band holds. Its decay
    times stay NaN, and the warning names the stop: the 250 Hz one-third
    octave read forward, that said it held a steady sound, holds a burst.
    """
    x = with_floor(train(noise_burst(30.0), [(0.0, 1.0)]), -60.0)
    result, advisories = analysed(x, THIRDS, decay_filtering="forward")
    assert math.isnan(float(result.t20[7]))
    assert said(advisories, STOPPED)
    assert not said(advisories, STEADY_BAND)


# ---------------------------------------------------------------------------
# Sound decays that must not move
# ---------------------------------------------------------------------------


def two_reflections() -> np.ndarray:
    """A direct sound and two reflections with exact zeros between, then a tail."""
    n = round(2.5 * FS)
    x = np.zeros(n)
    x[PRE] = 1.0
    x[PRE + round(0.020 * FS)] = 0.7
    x[PRE + round(0.045 * FS)] = 0.5
    start = PRE + round(0.070 * FS)
    t = np.arange(n - start) / FS
    power = 1.2 * (1.0 - math.exp(-2.0 * A60 / 1.2 / FS))
    x[start:] = white(t.size, power, 1) * np.exp(-A60 * t / 1.2)
    return x


def dropouts(x: np.ndarray, at: tuple[float, ...], start: int = PRE) -> np.ndarray:
    """``x`` with 15 ms of exact zeros at each time after ``start``."""
    y = x.copy()
    for time in at:
        first = start + round(time * FS)
        y[first : first + round(0.015 * FS)] = 0.0
    return y


def image_hall() -> np.ndarray:
    """A hall of 30 m x 20 m x 12 m from image sources, in a floor 80 dB down."""
    ir = room.image_source_rir(
        (30.0, 20.0, 12.0), (8.0, 6.0, 1.5), (20.0, 12.0, 1.2), 0.15, fs=FS, max_order=8
    )
    padded = np.concatenate([np.zeros(PRE), np.asarray(ir.ir), np.zeros(FS)])
    return with_floor(padded, -80.0)


def band_limited_direct() -> np.ndarray:
    """A direct pulse through a 4 kHz low-pass, 20 ms of zeros, a tail."""
    x = response(gap_ms=20.0)
    pulse = signal.firwin(31, 4000.0, fs=FS)
    x[PRE - 15 : PRE + 16] = pulse / np.max(pulse)
    return x


def short_decay(
    t60: float = 0.03, floor_db: float = -60.0, seed: int = 4
) -> np.ndarray:
    """A decay of ``t60``, 30 ms by default, in a floor 60 dB down."""
    t = np.arange(round(0.3 * FS)) / FS
    tail = white(t.size, 1.0, seed) * np.exp(-A60 * t / t60)
    padded = np.concatenate([np.zeros(PRE), tail, np.zeros(FS // 2)])
    return with_floor(padded, floor_db)


SOUND_DECAYS = {
    "two reflections with exact zeros between": two_reflections,
    "two 15 ms dropouts": lambda: dropouts(response(), (0.3, 0.5)),
    "two 15 ms dropouts, floor 60 dB down": lambda: dropouts(
        response(gap_ms=0.0) + white(round(2.5 * FS), tail_power() * 1e-6, 99),
        (0.3, 0.5),
    ),
    "a hall from image sources in a floor 80 dB down": image_hall,
    "a weak direct sound before 10 ms of exact zeros": lambda: response(dr_db=24.0),
    "a band-limited direct pulse before 20 ms of exact zeros": band_limited_direct,
    "a decay of T = 30 ms in a floor 60 dB down": short_decay,
}


@pytest.mark.parametrize("analysis", ANALYSES, ids=ANALYSIS_IDS)
@pytest.mark.parametrize("name", list(SOUND_DECAYS))
def test_a_sound_decay_reads_as_one_decay(
    name: str, analysis: tuple[Any, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gaps, dropouts and arrivals inside one decay leave its reading alone.

    A run of exact zeros the record resumes from within 10 dB of where it
    left off is a dropout inside one sound; a stretch that stands over the
    background before the decay's line meets it is part of the response.
    Each record reads what it reads as one decay.
    """
    x = SOUND_DECAYS[name]()
    result, advisories = analysed(x, analysis)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, analysis)
    assert_same(result, as_one_decay)


@pytest.mark.parametrize("seed", range(4))
def test_a_decay_in_a_narrow_band_of_white_noise_is_a_decay(seed: int) -> None:
    """A mode buried in broadband white noise is read in its band.

    A mode of T = 1 s at 100 Hz under white noise of 0.47 of its amplitude
    stands 35 dB over the noise in its one-third octave and a few decibels
    over it in broadband, where its curve is the background, which keeps its
    level to the end of the record. That background holds more of the
    broadband curve than its first 10 dB can be read clear of, so the curve
    is not asked whether it is a steady sound: the band reads its early
    decay time.
    """
    t = np.arange(3 * FS) / FS
    mode = np.concatenate([np.zeros(PRE), np.sin(2.0 * np.pi * 100.0 * t) * 10.0**-t])
    x = mode + 0.47 * np.random.default_rng(seed).standard_normal(mode.size)
    result, advisories = analysed(x, ((99.0, 101.0), 3), onset_time_s=PRE / FS)
    assert not said(advisories, STEADY), advisories
    assert np.isfinite(result.edt[0])


@pytest.mark.parametrize("t60", [0.005, 0.010, 0.015, 0.020, 0.030, 0.050])
@pytest.mark.parametrize("floor_db", [-50.0, -60.0, -80.0])
def test_a_short_decay_reads_its_decay_time(
    t60: float, floor_db: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A decay that falls within the 10 ms window is a decay, and is read.

    The window averages the samples ahead of it, and the mean of an
    exponential over a window is the same exponential: one sound that keeps
    its rate as it falls is a decay however short. Read as separate
    arrivals because it fell from 5 dB under its peak to 10 dB over its
    background within the window, T of 5 ms to 20 ms over a background
    60 dB down lost every decay time. The early decay time of one record
    of T = 5 ms, whose energy falls by half in 12 samples, lies 18 % from
    it; from 10 ms up it lies within 10 %.
    """
    x = short_decay(t60, floor_db)
    result, advisories = analysed(x, BROADBAND)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    assert bool(result.edt_valid[0])
    assert float(result.edt[0]) == pytest.approx(t60, rel=0.20)
    if t60 >= 0.010:
        assert float(result.edt[0]) == pytest.approx(t60, rel=0.10)
        if floor_db <= -60.0:
            assert float(result.t20[0]) == pytest.approx(t60, rel=0.10)
            assert bool(result.t20_valid[0])
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, BROADBAND)
    assert_same(result, as_one_decay)


def mode_in_a_floor(bt: float, bandwidth: float, floor_db: float) -> np.ndarray:
    """A damped mode at 1 kHz whose T is ``bt`` reciprocal bandwidths, in a floor."""
    t60 = bt / bandwidth
    t = np.arange(FS) / FS
    mode = np.sin(2.0 * np.pi * 1000.0 * t) * 10.0 ** (-3.0 * t / t60)
    return with_floor(np.concatenate([np.zeros(PRE), mode]), floor_db)


#: Bandwidths of the 1 kHz octave and one-third octave, in Hz.
OCTAVE_1K = 1000.0 * (2.0**0.5 - 2.0**-0.5)
THIRD_1K = 1000.0 * (2.0 ** (1.0 / 6.0) - 2.0 ** (-1.0 / 6.0))


@pytest.mark.parametrize("bt", [4.2, 6.0, 8.0, 12.0, 16.0])
@pytest.mark.parametrize(
    ("bandwidth", "fraction"), [(OCTAVE_1K, 1), (THIRD_1K, 3)], ids=["octave", "third"]
)
def test_a_damped_mode_reads_its_decay_time(
    bt: float, bandwidth: float, fraction: int
) -> None:
    """A mode with B T from 4 up, in a floor 60 dB down, reads T20 in its band.

    T is 6 ms to 23 ms in the octave and 18 ms to 69 ms in the one-third
    octave: the shorter ones fall within the 10 ms window, and read as
    separate arrivals they lost every decay time.
    """
    x = mode_in_a_floor(bt, bandwidth, -60.0)
    result, advisories = analysed(x, ((990.0, 1010.0), fraction))
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED, STEADY_BAND):
        assert not said(advisories, cause), advisories
    assert float(result.t20[0]) == pytest.approx(bt / bandwidth, rel=0.10)
    assert bool(result.t20_valid[0])


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_dropouts_in_a_measured_chapel_leave_it_alone(
    analysis: tuple[Any, int],
) -> None:
    """Two 15 ms dropouts in the chapel's decay change no decay time read there."""
    x0, fs = chapel()
    peak = int(np.argmax(np.abs(x0)))
    x = x0.copy()
    for time in (0.3, 0.6):
        first = peak + round(time * fs)
        x[first : first + round(0.015 * fs)] = 0.0
    result, advisories = analysed(x, analysis, fs)
    reference, _ = analysed(x0, analysis, fs)
    assert not said(advisories, RESOUNDS)
    np.testing.assert_allclose(result.t30, reference.t30, rtol=0.03)


def plain_decay(t60: float, noise_db: float | None, *, seconds: float) -> np.ndarray:
    """Noise falling 60 dB in ``t60`` after 50 ms of background, or of zeros."""
    rng = np.random.default_rng(10)
    t = np.arange(round(seconds * FS)) / FS
    x = np.concatenate(
        [np.zeros(PRE), rng.standard_normal(t.size) * np.exp(-A60 * t / t60)]
    )
    if noise_db is not None:
        x += 10.0 ** (noise_db / 20.0) * rng.standard_normal(x.size)
    return x


def damped_mode(frequency: float, t60: float) -> np.ndarray:
    t = np.arange(round(3.0 * t60 * FS + 2 * PRE)) / FS
    decay = np.sin(2.0 * np.pi * frequency * t) * 10.0 ** (-3.0 * t / t60)
    return np.concatenate([np.zeros(PRE), decay])


def image_room(order: int, floor_db: float | None = None) -> np.ndarray:
    """A room of 7 m x 5 m x 3 m from image sources, alone or in a floor."""
    ir = room.image_source_rir(
        (7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=FS, max_order=order
    )
    if floor_db is None:
        return np.asarray(ir.ir)
    padded = np.concatenate([np.zeros(PRE), np.asarray(ir.ir), np.zeros(FS)])
    return with_floor(padded, floor_db)


def strong_direct() -> np.ndarray:
    x = plain_decay(1.0, -60.0, seconds=2.5)
    x[PRE] += 30.0 * float(np.max(np.abs(x)))
    return x


OUT_OF_CLASS: dict[str, Any] = {
    **{
        f"T = {t60} s, noise {noise_db} dB": (
            lambda t60=t60, noise_db=noise_db: plain_decay(
                t60, noise_db, seconds=max(2.0, 2.5 * t60)
            )
        )
        for t60 in (0.3, 1.0, 2.5)
        for noise_db in (-25.0, -35.0, -45.0, -60.0, -80.0, None)
    },
    **{
        f"T = {t60} s cut at {share} T": (
            lambda t60=t60, share=share: plain_decay(t60, None, seconds=3.0 * t60)[
                : PRE + round(share * t60 * FS)
            ]
        )
        for t60 in (0.5, 1.5)
        for share in (0.2, 0.4, 0.7, 1.0)
    },
    "a direct sound 30 times the tail": strong_direct,
    **{
        f"a mode at {frequency:g} Hz, T = {t60} s": (
            lambda frequency=frequency, t60=t60: damped_mode(frequency, t60)
        )
        for frequency, t60 in ((125.0, 0.2), (1000.0, 0.05), (100.0, 0.5))
    },
    **{
        f"image sources to order {order}": (lambda order=order: image_room(order))
        for order in (3, 12, 30, 60)
    },
    **{
        f"image sources to order {order}, floor {floor_db:g} dB": (
            lambda order=order, floor_db=floor_db: image_room(order, floor_db)
        )
        for order in (2, 4, 6, 8, 10, 12, 14, 16, 20)
        for floor_db in (-40.0, -60.0, -80.0, -100.0)
    },
    **{
        f"T = {1e3 * t60:g} ms, floor {floor_db:g} dB": (
            lambda t60=t60, floor_db=floor_db: short_decay(t60, floor_db)
        )
        for t60 in (0.005, 0.010, 0.020, 0.030, 0.050)
        for floor_db in (-40.0, -60.0, -80.0)
    },
    **{
        f"a mode at 1 kHz, B T = {bt:g} in its {name}, floor -60 dB": (
            lambda bt=bt, bandwidth=bandwidth: mode_in_a_floor(bt, bandwidth, -60.0)
        )
        for bt in (4.2, 8.0, 16.0)
        for name, bandwidth in (("octave", OCTAVE_1K), ("one-third octave", THIRD_1K))
    },
}


def read_as_one_decay(monkeypatch: pytest.MonkeyPatch) -> None:
    """Switch off every rule for a record or a band that holds no decay to read."""
    without_the_verdict(monkeypatch)
    monkeypatch.setattr(_decay, "holds_steady_sound", lambda *_, **__: False)
    monkeypatch.setattr(_decay, "_follows_line", lambda *_, **__: True)
    monkeypatch.setattr(_decay, "_last_tenth_level", lambda *_, **__: -math.inf)


@pytest.mark.parametrize("name", list(OUT_OF_CLASS))
def test_a_sound_decay_keeps_every_valid_decay_time(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The rules for records with no decay take nothing flagged valid from a decay.

    Decays of T = 0.3 s to 2.5 s with noise 25 dB to 80 dB under their peak
    or none, cut part way down, with a strong direct sound, damped modes and
    image-source responses: every decay time flagged valid reads the same
    with the rules switched off, and none is gained. So do the responses of
    2 and 4 to 20 orders of image sources heard over a background 40 dB to
    100 dB down, whose reflections are no steady sound and no decay that stops,
    decays of T = 5 ms to 50 ms and modes with B T from 4, which fall within
    the 10 ms window and are no separate arrivals. What the rules do take is
    a value already flagged invalid: an early decay time read within 10 dB
    of what a band holds in the last tenth with no line to tell a decay by,
    or past a tail the band no longer follows.
    """
    x = OUT_OF_CLASS[name]()
    read = []
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED, STEADY_BAND):
            assert not said(advisories, cause), advisories
        read.append(result)
    read_as_one_decay(monkeypatch)
    for analysis, result in zip(ANALYSES, read, strict=True):
        plain, _ = analysed(x, analysis)
        for field in ("edt", "t20", "t30"):
            valid = np.atleast_1d(getattr(result, f"{field}_valid"))
            np.testing.assert_array_equal(
                valid, np.atleast_1d(getattr(plain, f"{field}_valid"))
            )
            np.testing.assert_array_equal(
                np.atleast_1d(getattr(result, field))[valid],
                np.atleast_1d(getattr(plain, field))[valid],
            )


def test_the_rules_take_early_decay_times_flagged_invalid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A decay cut a fifth of its T after its direct sound loses early decay times.

    Its bands end 12 dB down, short of their line's meeting with any noise,
    and read early decay times that the 10 dB of the tail they lack leaves
    no room for; every one of them was flagged invalid.
    """
    x = OUT_OF_CLASS["T = 1.5 s cut at 0.2 T"]()
    result, _ = analysed(x, THIRDS)
    read_as_one_decay(monkeypatch)
    plain, _ = analysed(x, THIRDS)
    taken = np.isfinite(plain.edt) & np.isnan(result.edt)
    assert np.count_nonzero(taken) >= 10
    assert not np.any(plain.edt_valid[taken])


# ---------------------------------------------------------------------------
# One sound inside the window, and trains of arrivals
# ---------------------------------------------------------------------------


def test_an_image_source_response_reads_the_same_over_a_background() -> None:
    """Twelve orders of image sources read their decay with or without a floor.

    The reflections hold their level over the first 88 ms, so the broadband
    curve falls its first 10 dB as that of a steady sound that stops does,
    and read as one the response lost every decay time once a background
    80 dB down was added to it. A steady sound fills every sample; here the
    record is at its background in four samples of five.
    """
    alone, _ = analysed(image_room(12), BROADBAND)
    result, advisories = analysed(image_room(12, -80.0), BROADBAND)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    assert float(result.edt[0]) == pytest.approx(0.552, abs=0.001)
    assert float(result.t20[0]) == pytest.approx(0.286, abs=0.001)
    assert float(result.t30[0]) == pytest.approx(0.275, abs=0.001)
    assert bool(result.edt_valid[0] and result.t20_valid[0] and result.t30_valid[0])
    assert float(result.edt[0]) == pytest.approx(float(alone.edt[0]), rel=0.005)
    assert float(result.t20[0]) == pytest.approx(float(alone.t20[0]), rel=0.005)


def gated_image_room(order: int, gate_s: float, floor_db: float) -> np.ndarray:
    """:func:`image_room` set to exact zeros ``gate_s`` after its first arrival."""
    ir = image_room(order).copy()
    ir[int(np.flatnonzero(ir)[0]) + round(gate_s * FS) :] = 0.0
    return with_floor(np.concatenate([np.zeros(PRE), ir, np.zeros(FS)]), floor_db)


@pytest.mark.parametrize(("order", "gate_s"), [(8, 0.08), (12, 0.12), (20, 0.18)])
@pytest.mark.parametrize("floor_db", [-70.0, -90.0])
def test_an_image_source_response_gated_over_a_background_stops(
    order: int, gate_s: float, floor_db: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reflections gated while their line stands over the background stop there.

    The gate leaves the background alone between the stop and where the
    line meets it, which the reflections of a response that goes on never
    do. Read as one decay, 8, 12 and 20 orders gated at 80 ms, 120 ms and
    180 ms read T20 0.115 s, 0.193 s and 0.322 s and T30 0.110 s, 0.174 s
    and 0.303 s broadband, flagged valid, for the 0.202 s, 0.286 s and
    0.443 s and the 0.200 s, 0.275 s and 0.432 s of the responses never
    gated; without the background they read neither.
    """
    x = gated_image_room(order, gate_s, floor_db)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert said(advisories, STOPPED), advisories
        for field in ("t20", "t30"):
            read = np.isfinite(getattr(result, field))
            assert not np.any(read & np.asarray(getattr(result, f"{field}_valid")))
    monkeypatch.setattr(_decay, "_holds_nothing", lambda *_: False)
    as_one_decay, _ = analysed(x, BROADBAND)
    assert bool(as_one_decay.t20_valid[0])
    assert float(as_one_decay.t20[0]) < 0.75 * float(
        analysed(image_room(order, floor_db), BROADBAND)[0].t20[0]
    )


@pytest.mark.parametrize("floor_db", [-60.0, -80.0, -100.0])
def test_three_orders_of_image_sources_stop_above_their_background(
    floor_db: float,
) -> None:
    """Three orders end on their last reflection, far over a background.

    Nothing follows that reflection, as nothing follows a gate: the record
    stops there, and reads with the background what it reads without it,
    the early decay time and no T20 or T30, none of which is read within
    10 dB of the last arrival. 4.1.0 read T20 0.110 s to 0.112 s and T30
    0.108 s to 0.111 s broadband with the background, flagged valid.
    """
    alone, _ = analysed(image_room(3), BROADBAND)
    result, advisories = analysed(image_room(3, floor_db), BROADBAND)
    assert said(advisories, STOPPED), advisories
    assert bool(result.edt_valid[0])
    assert float(result.edt[0]) == pytest.approx(float(alone.edt[0]), rel=0.02)
    for read in (alone, result):
        assert np.isnan(read.t20[0])
        assert np.isnan(read.t30[0])


def test_what_follows_a_stop_is_told_from_the_background_by_its_sum() -> None:
    """The background alone sums to its mean within 10.44 of its deviations.

    That is the normal quantile of the chance, 8.2e-26, that the smoothed
    power of a noise stands 10 dB over its mean over 16 degrees of freedom;
    n squared samples of a Gaussian noise of power N vary by N (2 n)^(1/2).
    """
    from scipy import stats

    z = float(stats.norm.isf(stats.chi2.sf(160.0, 16)))
    assert z == pytest.approx(_decay._NOTHING_AFTER_STOP_Z, abs=0.005)
    noise = 1e-6
    rng = np.random.default_rng(8)
    for n in (1, 48, 4800, 48000):
        assert _decay._holds_nothing(noise * rng.standard_normal(n) ** 2, noise)
    assert _decay._holds_nothing(np.zeros(0), noise)
    later = noise * rng.standard_normal(4800) ** 2
    later[::480] += 1e-3
    assert not _decay._holds_nothing(later, noise)


def uneven_clicks(period_ms: float, seconds: float, seed: int = 3) -> np.ndarray:
    """Clicks every ``period_ms`` for ``seconds``, of heights 0.5 to 1.5."""
    x = np.zeros(round(seconds * FS))
    x[:: round(period_ms * 1e-3 * FS)] = 1.0
    heights = 0.5 + np.random.default_rng(seed).random(int(np.count_nonzero(x)))
    x[x > 0.0] = heights
    return x


@pytest.mark.parametrize("period_ms", [1.0, 3.0, 7.0])
@pytest.mark.parametrize("floor_db", [-60.0, -80.0])
def test_a_held_train_of_uneven_clicks_reads_no_decay_time(
    period_ms: float, floor_db: float
) -> None:
    """Clicks of uneven height held for 0.3 s and stopped are no decay.

    The train falls 5 dB under its top at its first low click, long before
    it stops; from its last click near the top it falls within the window.
    Asked from the first, clicks every 7 ms read a broadband EDT of 1.89 s
    over a background 60 dB down and 1.95 s over one 80 dB down, flagged
    valid.
    """
    x = with_floor(train(uneven_clicks(period_ms, 0.3), [(0.0, 1.0)]), floor_db)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STEADY), advisories


def clicks(period_ms: float, seconds: float) -> np.ndarray:
    """One sample at 1 every ``period_ms``, for ``seconds``."""
    x = np.zeros(round(seconds * FS))
    x[:: round(period_ms * 1e-3 * FS)] = 1.0
    return x


def band_limited_arrival() -> np.ndarray:
    """An impulse through a 20 kHz low-pass: 401 samples of its ringing."""
    k = np.arange(-200, 201)
    return np.sinc(2.0 * 20000.0 / FS * k)


def falling_noise(t60: float) -> np.ndarray:
    """A tenth of a second of noise falling 60 dB in ``t60``."""
    t = np.arange(round(0.1 * FS)) / FS
    return white(t.size, 1.0, 4) * np.exp(-A60 * t / t60)


SEPARATE_ARRIVALS = {
    "one impulse": lambda: train(np.ones(1), [(0.0, 1.0)]),
    "two impulses 5 ms apart": lambda: train(np.ones(1), [(0.0, 1.0), (0.005, 0.4)]),
    "two impulses 40 ms apart": lambda: train(np.ones(1), [(0.0, 1.0), (0.04, 0.4)]),
    "one band-limited arrival": lambda: train(band_limited_arrival(), [(0.01, 1.0)]),
    "two band-limited arrivals 5 ms apart": lambda: train(
        band_limited_arrival(), [(0.01, 1.0), (0.015, 0.4)]
    ),
    "two band-limited arrivals 40 ms apart": lambda: train(
        band_limited_arrival(), [(0.01, 1.0), (0.05, 0.4)]
    ),
    "two decays of T = 10 ms, 0.2 s apart": lambda: train(
        falling_noise(0.010), [(0.0, 1.0), (0.2, 0.5)]
    ),
}


@pytest.mark.parametrize("floor_db", [-60.0, -80.0])
@pytest.mark.parametrize("name", list(SEPARATE_ARRIVALS))
def test_arrivals_that_fall_within_the_window_read_no_decay_time(
    name: str, floor_db: float
) -> None:
    """What falls within the window and is not one decay stays separate arrivals.

    One impulse offers no line. Two sounds with the background between them
    hold no decay from one to the next, whatever each of them is. One
    arrival and what rings after it, and two inside one window the first of
    which holds most of their energy, fall their first 5 dB in a sample and
    the rest many times slower: no rate is kept, as a decay keeps it.
    """
    x = with_floor(SEPARATE_ARRIVALS[name](), floor_db)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, ARRIVALS), advisories


@pytest.mark.parametrize(
    ("period_ms", "seconds"), [(0.5, 0.05), (2.0, 0.05), (0.5, 0.5), (2.0, 0.5)]
)
def test_a_train_of_arrivals_that_stops_is_a_steady_sound(
    period_ms: float, seconds: float
) -> None:
    """A buzz, one sample every 0.5 ms or 2 ms, holds its level and stops.

    The record is at its background between its samples, as it is between
    the reflections of a response, but the train does not go on to decay:
    it stops within the window. It reads no decay time, as the steady sound
    it is, where a line through its curve read 6.34 times its length.
    """
    x = with_floor(train(clicks(period_ms, seconds), [(0.0, 1.0)]), -60.0)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STEADY), advisories


def test_image_source_responses_in_a_row_sound_again() -> None:
    """Three responses of image sources, 0.4 s and 0.5 s apart, are no one decay.

    Each falls for longer than the window and meets the background before
    the next starts: the record cannot tell the later ones from part of the
    response, whatever they are made of.
    """
    one = image_room(8)
    one = one[int(np.flatnonzero(one)[0]) :]
    arrivals = [(0.0, 1.0), (0.4, 0.5), (0.9, 0.25)]
    x = with_floor(train(one, arrivals, seconds=2.5), -80.0)
    for analysis in ANALYSES:
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


#: Every analysis a record with no decay is read in: octaves, one-third
#: octaves filtered in reverse and forward, and broadband.
EVERY_ANALYSIS: list[tuple[tuple[Any, int], dict[str, Any]]] = [
    (OCTAVES, {}),
    (THIRDS, {}),
    (THIRDS, {"decay_filtering": "forward"}),
    (BROADBAND, {}),
]


@pytest.mark.parametrize(
    ("period_ms", "seconds", "seed", "floor_db"),
    [
        (7.0, 0.05, 3, -60.0),
        (7.0, 0.05, 3, -80.0),
        (7.0, 0.05, 4, -60.0),
        (7.0, 0.05, 4, -80.0),
        (7.0, 0.1, 3, -60.0),
        (10.0, 0.1, 3, -60.0),
        (10.0, 0.1, 3, -80.0),
        (10.0, 0.1, 4, -60.0),
        (10.0, 0.1, 4, -80.0),
    ],
)
def test_a_train_that_offers_no_decay_line_is_separate_arrivals(
    period_ms: float, seconds: float, seed: int, floor_db: float
) -> None:
    """Uneven clicks 7 ms or 10 ms apart, held 50 ms or 100 ms, are no decay.

    The train stands 35 dB or more over its background, room for a 5.3.3
    line, and offers none: after its tallest click it holds its level and
    stops, and a decay that stands that far over its noise always offers
    one. It falls 5 dB at its first low click, long before it stops, so it
    falls for longer than the window and was read as the decay: these nine
    trains read a broadband EDT of 0.29 s to 0.79 s in 4.1.0, flagged
    valid. The
    other trains of the same periods and lengths read as a steady sound, a
    sound that stops or separate arrivals already.
    """
    x = with_floor(
        train(uneven_clicks(period_ms, seconds, seed), [(0.0, 1.0)]), floor_db
    )
    for analysis, options in EVERY_ANALYSIS:
        result, advisories = analysed(x, analysis, **options)
        assert np.all(np.isnan(decay_times(result)))
        assert not np.any(result.edt_valid | result.t20_valid | result.t30_valid)
        assert said(advisories, ARRIVALS), advisories


def held_decays(t60: float, gap_ms: float, *, seconds: float = 2.0) -> np.ndarray:
    """Four decays of noise of ``t60``, each of peak 1, ``gap_ms`` apart."""
    x = np.zeros(round(seconds * FS))
    for k in range(4):
        start = PRE + round(k * gap_ms * 1e-3 * FS)
        t = np.arange(round(0.2 * FS)) / FS
        decay = white(t.size, 1.0, 50 + k) * np.exp(-A60 * t / t60)
        x[start : start + t.size] += decay / np.max(np.abs(decay))
    return x


#: The band-pass of a measuring chain: 40 Hz to 16 kHz, fourth order each side.
CHAIN_LOW, CHAIN_HIGH, CHAIN_ORDER = 40.0, 16000.0, 4


def through_the_chain(x: np.ndarray) -> np.ndarray:
    """``x`` through the band-pass of the chain, after 0.1 s of zeros."""
    b, a = signal.butter(CHAIN_ORDER, [CHAIN_LOW, CHAIN_HIGH], "band", fs=FS)
    return np.concatenate([np.zeros(round(0.1 * FS)), signal.lfilter(b, a, x)])


def measured_like(
    t60: float,
    gap_ms: float,
    floor_db: float,
    *,
    dr_db: float = 0.0,
    band_pass: bool = True,
) -> np.ndarray:
    """A response with a gap after its direct sound, as a hall gives it, in a floor.

    Through the band-pass of a measuring chain (:func:`through_the_chain`)
    unless ``band_pass`` is false; ``dr_db`` is the energy of the direct
    sound over that of the tail.
    """
    y = response(
        t60=t60,
        seconds=max(2.0, 1.6 * t60),
        dr_db=dr_db,
        gap_ms=gap_ms,
        seed=round(10 * t60) + round(gap_ms),
    )
    if band_pass:
        y = through_the_chain(y)
    return with_floor(y, floor_db, seed=round(gap_ms) + 7)


def test_a_decay_under_25_db_over_its_noise_keeps_its_reading() -> None:
    """A stretch with no line that stands under 25 dB over its noise is not arrivals.

    Under 25 dB a decay leaves no room for the 5 dB start, the 10 dB of fall
    and the 10 dB of clearance of a 5.3.3 line, and having none says nothing
    of it. A response of T = 2 s through a band-pass, 40 ms of zeros after
    its direct sound, in a background 50 dB down that it does not decay
    into within the record, has its decay stand 13.9 dB over the noise of
    its last tenth and offers no line: it stays one decay.
    """
    x = measured_like(2.0, 40.0, -50.0)
    xs = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(xs, FS)
    record = _decay.GivenRecord(xs, FS, onset)
    verdict = _decay.record_verdict(record, _decay.background_offset(record))
    assert math.isnan(verdict.decay_slope)
    over_db = 10.0 * math.log10(verdict.decay_over_noise)
    assert over_db == pytest.approx(13.9, abs=0.1)
    assert verdict.kind == "decay"


def image_then_burst(later_db: float, lag_s: float) -> np.ndarray:
    """A room of 8 orders of image sources, then a 30 ms burst ``later_db`` over its peak."""
    one = image_room(8)
    one = one[int(np.flatnonzero(one)[0]) :]
    burst = noise_burst(30.0)
    peak = float(np.max(np.abs(one))) * 10.0 ** (later_db / 20.0)
    return train(one, [(0.0, 1.0)]) + train(
        burst / np.max(np.abs(burst)) * peak, [(lag_s, 1.0)]
    )


def response_then_burst(later_db: float, lag_s: float) -> np.ndarray:
    """A dense response of T = 0.3 s, then a 30 ms burst ``later_db`` over its tail."""
    x = response(t60=0.3, seconds=2.0, dr_db=0.0, gap_ms=5.0, seed=9)
    peak = float(np.max(np.abs(x[PRE + 300 :]))) * 10.0 ** (later_db / 20.0)
    burst = noise_burst(30.0)
    return x + train(burst / np.max(np.abs(burst)) * peak, [(lag_s, 1.0)])


LOUDER_LATER: dict[str, Any] = {
    **{
        f"image sources, a burst {later_db:+g} dB at {lag_s} s, floor {floor_db} dB": (
            lambda later_db=later_db, lag_s=lag_s, floor_db=floor_db: with_floor(
                image_then_burst(later_db, lag_s), floor_db
            )
        )
        for later_db in (0.0, 20.0)
        for lag_s in (0.3, 0.8)
        for floor_db in (-60.0, -80.0)
    },
    **{
        f"T = 0.3 s, a burst +20 dB at {lag_s} s, floor {floor_db} dB": (
            lambda lag_s=lag_s, floor_db=floor_db: with_floor(
                response_then_burst(20.0, lag_s), floor_db
            )
        )
        for lag_s in (0.7, 1.2)
        for floor_db in (-60.0, -80.0)
    },
}


@pytest.mark.parametrize("name", list(LOUDER_LATER))
def test_a_later_sound_louder_than_the_response_sounds_again(name: str) -> None:
    """A sound that holds more energy than the response is a later sound too.

    The decay is the sound that holds the most energy; a response followed,
    long after it has met its background, by a louder burst made that burst
    the decay and the response its early part: 4.1.0 read a broadband EDT
    of 10 s to 400 s, flagged valid. The record cannot tell
    which of the two is the response, whichever is louder.
    """
    x = LOUDER_LATER[name]()
    for analysis, options in EVERY_ANALYSIS:
        result, advisories = analysed(x, analysis, **options)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


@pytest.mark.parametrize("lag_s", [0.7, 1.2])
@pytest.mark.parametrize("floor_db", [-60.0, -80.0])
def test_a_weaker_later_sound_keeps_the_first_decay(
    lag_s: float, floor_db: float
) -> None:
    """A burst 20 dB under the response leaves the response the decay.

    Over a background 80 dB down the record sounds again; 60 dB down the
    burst stands too little over the background to be a sound. Either way
    the early decay time of the response, read clear of the burst, stays:
    0.32 s broadband for T = 0.3 s. It is valid over the lower background;
    over the higher the decay curve starts 33.1 dB above it, and ISO
    3382-1:2009, 5.3.2 asks 35 dB.
    """
    x = with_floor(response_then_burst(-20.0, lag_s), floor_db)
    result, advisories = analysed(x, BROADBAND)
    for cause in (STEADY, ARRIVALS, STOPPED):
        assert not said(advisories, cause), advisories
    assert said(advisories, RESOUNDS) is (floor_db < -60.0), advisories
    assert bool(result.edt_valid[0]) is (floor_db < -60.0)
    assert result.early_decay_range is not None
    if floor_db > -80.0:
        assert result.early_decay_range[0] == pytest.approx(33.1, abs=0.1)
    assert float(result.edt[0]) == pytest.approx(0.3, rel=0.10)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_an_early_decay_time_keeps_clear_of_a_level_on_its_own_curve(
    decay_filtering: str,
) -> None:
    """The 200 Hz one-third octave of the weaker burst, 0.7 s on, 80 dB down.

    What the band holds of the burst lies 19.99 dB under the whole energy of
    its backward integral and 20.02 dB under that of its early curve, which
    starts at the direct sound and holds none of what the filter rings
    before it. An early decay time ends 10 dB down on that curve and keeps
    10 dB clear of the burst there (ISO 3382-1:2009, 5.3.2), so it is read:
    0.585 s, what the response without the burst reads, within 1 %.
    """
    x = with_floor(response_then_burst(-20.0, 0.7), -80.0)
    alone = with_floor(
        response(t60=0.3, seconds=2.0, dr_db=0.0, gap_ms=5.0, seed=9), -80.0
    )
    result, _ = analysed(x, THIRDS, decay_filtering=decay_filtering)
    expected, _ = analysed(alone, THIRDS, decay_filtering=decay_filtering)
    assert -20.0 < float(result.truncation_level[6]) < -19.98
    assert result.edt_valid[6]
    np.testing.assert_allclose(result.edt[6], expected.edt[6], rtol=0.01)


def direct_gap_tail(gap_s: float) -> np.ndarray:
    """A 3 ms direct sound, ``gap_s`` at the background, then a tail of T = 0.8 s."""
    n = round(0.003 * FS)
    direct = np.random.default_rng(2).standard_normal(n) * np.hanning(n)
    t = np.arange(round(2.5 * FS)) / FS
    tail = white(t.size, 1.0, 6) * np.exp(-A60 * t / 0.8)
    x = np.zeros(PRE + round(3.2 * FS))
    x[PRE : PRE + n] += direct / np.max(np.abs(direct))
    start = PRE + round(gap_s * FS)
    x[start : start + t.size] += 0.2 * tail / np.max(np.abs(tail))
    return x


@pytest.mark.parametrize("gap_s", [0.02, 0.05])
@pytest.mark.parametrize("floor_db", [-60.0, -80.0])
def test_a_direct_sound_before_a_gap_is_no_earlier_decay(
    gap_s: float, floor_db: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A direct sound that falls within the window is not a decay the tail follows.

    A 3 ms direct sound, 20 ms or 50 ms of background and a tail of
    T = 0.8 s: the direct sound falls within the window and stands at its
    background most of the time, so it is never the earlier decay the tail
    would sound again after. The record reads as one decay.
    """
    x = with_floor(direct_gap_tail(gap_s), floor_db)
    result, advisories = analysed(x, OCTAVES)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, OCTAVES)
    assert_same(result, as_one_decay)


#: Halls: T in seconds, the gap after the direct sound in ms, the energy of
#: the direct sound over that of the tail in dB, the background under the
#: peak in dB, and whether the record went through the measuring chain.
HALLS = [
    (1.0, 80.0, 0.0, -80.0, True),
    (1.0, 80.0, 10.0, -80.0, True),
    (1.0, 200.0, 0.0, -90.0, True),
    (2.0, 120.0, 10.0, -70.0, True),
    (0.5, 200.0, 0.0, -80.0, True),
    (1.0, 80.0, -10.0, -80.0, True),
    (2.0, 200.0, -10.0, -90.0, True),
    (1.0, 120.0, -20.0, -70.0, False),
    (0.5, 40.0, -20.0, -60.0, False),
    (2.0, 80.0, 10.0, -60.0, False),
    (3.0, 120.0, 10.0, -60.0, True),
    (1.0, 20.0, 0.0, -80.0, True),
    (1.0, 10.0, -10.0, -60.0, False),
]


@pytest.mark.parametrize("hall", HALLS, ids=str)
def test_a_direct_sound_a_gap_and_a_tail_are_one_response(
    hall: tuple[float, float, float, float, bool], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The initial time delay gap of a hall is part of its response.

    80 ms are 27 m of path difference, and halls, theatres and large
    workshops have such gaps. A direct sound, 10 ms to 200 ms at the
    background and a tail that holds a tenth to a hundred times its energy,
    through the band-pass of a measuring chain or not, over a background
    60 dB to 90 dB down: the record reads as one decay, every value as
    without the reading of its broadband response. Before the direct sound
    was told from a decay, those through the chain with a gap of 80 ms or
    more sounded again, as the chain rings for longer than the window and
    meets the background before the tail arrives; those whose tail holds
    ten times the direct sound or more, after 40 ms or more, were a steady
    sound that stops, as their curve keeps its level through the gap; and a
    tail under 15 dB over the background after a strong direct sound left
    separate arrivals.
    """
    t60, gap_ms, dr_db, floor_db, band_pass = hall
    x = measured_like(t60, gap_ms, floor_db, dr_db=dr_db, band_pass=band_pass)
    read = {}
    for analysis in (OCTAVES, BROADBAND):
        read[analysis], advisories = analysed(x, analysis)
        for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
            assert not said(advisories, cause), advisories
    without_the_verdict(monkeypatch)
    for analysis in (OCTAVES, BROADBAND):
        as_one_decay, _ = analysed(x, analysis)
        assert_same(read[analysis], as_one_decay)


def test_a_hall_with_a_gap_of_80_ms_reads_its_decay_time() -> None:
    """T = 1 s through the chain, 80 ms after the direct sound: T20 is 1.0 s.

    The record the reading of its broadband response once took for a sound
    that starts again. 4.1.0 read broadband T20 1.02 s.
    """
    result, advisories = analysed(measured_like(1.0, 80.0, -80.0), BROADBAND)
    assert not said(advisories, RESOUNDS), advisories
    assert bool(result.t20_valid[0])
    assert float(result.t20[0]) == pytest.approx(1.02, abs=0.005)
    octaves, _ = analysed(measured_like(1.0, 80.0, -80.0), OCTAVES)
    assert np.all(octaves.t20_valid)
    assert np.asarray(octaves.t20) == pytest.approx(1.0, rel=0.12)


#: Large rooms from image sources, source and receiver 3 m to 4 m apart in
#: the middle of them: dimensions, source, receiver, absorption, orders.
LARGE_ROOMS = {
    "60 m x 40 m x 20 m": (
        (60.0, 40.0, 20.0),
        (30.0, 20.0, 1.5),
        (33.0, 21.0, 1.2),
        0.35,
        35,
    ),
    "80 m x 50 m x 25 m": (
        (80.0, 50.0, 25.0),
        (40.0, 25.0, 10.0),
        (44.0, 26.0, 9.0),
        0.4,
        30,
    ),
}


@pytest.mark.parametrize("name", list(LARGE_ROOMS))
def test_a_large_room_from_image_sources_is_one_response(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first reflections of a large room come long after its direct sound.

    Through the chain and over a background 80 dB down, the direct sound of
    the first room rings into the background 46 ms before the reflection of
    its ceiling, and it sounded again; in the second the direct sound and
    the two reflections that follow it 34 ms and 69 ms later hold the most
    energy and offer no decay line, and it read as separate arrivals. Each
    is one response, read as without the reading of its broadband response.
    """
    dimensions, source, receiver, absorption, order = LARGE_ROOMS[name]
    ir = room.image_source_rir(
        dimensions, source, receiver, absorption, fs=FS, max_order=order
    )
    padded = np.concatenate([np.zeros(PRE), np.asarray(ir.ir), np.zeros(FS)])
    x = with_floor(through_the_chain(padded), -80.0, seed=7)
    result, advisories = analysed(x, OCTAVES)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    assert np.all(result.t20_valid)
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, OCTAVES)
    assert_same(result, as_one_decay)


@pytest.mark.parametrize("later_db", [0.0, 10.0])
@pytest.mark.parametrize("lag_s", [0.7, 1.2])
def test_a_louder_sound_after_a_response_through_the_chain_sounds_again(
    later_db: float, lag_s: float
) -> None:
    """What a chain rings does not make a response the direct sound of a burst.

    A response of T = 0.3 s and, once it has met its background, a burst as
    loud as it or 10 dB louder, both through the band-pass of the chain:
    the response falls along its own line from its maximum and slower than
    the burst does, so it is a decay of its own and the record sounds
    again. So does the same response repeated 10 dB louder, which falls at
    the rate of the first.
    """
    x = with_floor(through_the_chain(response_then_burst(later_db, lag_s)), -80.0)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories
    once = response(t60=0.3, seconds=3.0, dr_db=0.0, gap_ms=5.0, seed=9)
    twice = once + 10.0**0.5 * np.roll(once, round(lag_s * FS))
    result, advisories = analysed(
        with_floor(through_the_chain(twice), -90.0), BROADBAND
    )
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories


def stretches(
    power: np.ndarray, noise: float
) -> tuple[list[Any], np.ndarray, np.ndarray, int]:
    """The stretches of a squared response over ``noise``, as the verdict reads them."""
    window = round(_decay.MIN_SMOOTH_S * FS)
    segment = np.concatenate([power, np.zeros(FS // 2)]) + noise
    running = np.concatenate((np.cumsum(segment[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    parts = _decay._sound_parts(
        smoothed, segment, window, FS, noise, segment.size - FS // 20
    )
    return parts, smoothed, segment, window


def read_stretches(x: np.ndarray) -> tuple[list[Any], np.ndarray, float, int, Any]:
    """The stretches of the broadband response of a record, as its verdict reads them.

    With the smoothed squared response they were read from, its noise power,
    the samples of its window and the octaves of the record.
    """
    xs = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(xs, FS)
    held = xs - _decay.background_offset(_decay.GivenRecord(xs, FS, onset))
    power = held[onset.index :] ** 2
    tail = power.size // 10
    noise = float(np.mean(power[-tail:]))
    window = round(_decay.MIN_SMOOTH_S * FS)
    running = np.concatenate((np.cumsum(power[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    parts = _decay._sound_parts(smoothed, power, window, FS, noise, power.size - tail)
    return parts, smoothed, noise, window, _decay._MidOctave(held, FS, onset, window)


def over_a_floor(wave: np.ndarray, floor: float) -> np.ndarray:
    """``wave`` after the pre-roll and before half a second, in noise of power ``floor``."""
    x = np.concatenate([np.zeros(PRE), wave, np.zeros(FS // 2)])
    return x + white(x.size, floor, 3)


def first_stretch(x: np.ndarray) -> tuple[float, bool, bool]:
    """What the direct sound test reads of the first stretch of a record.

    How far its 5.3.3 line passes under its maximum, in dB, whether it holds
    arrivals alone in the octave at 1 kHz, and whether it is a direct sound.
    """
    parts, smoothed, noise, window, octave = read_stretches(x)
    part = parts[0]
    line = _decay._decay_line(smoothed[: part.stop], window, FS, noise, first=part.peak)
    assert line is not None
    top = 10.0 * math.log10(float(smoothed[part.peak]))
    under = top - (line[1] + line[0] * (part.peak + 0.5 * window) / FS)
    return (
        under,
        _decay._arrivals_in_the_octave(part, FS, window, octave, 1000.0),
        _decay._is_direct_sound(part, line, smoothed, FS, window, octave),
    )


def rung(power: float, t60: float, frequency: float) -> np.ndarray:
    """One sample of 1, then a ring at ``frequency`` of mean ``power`` falling 60 dB in ``t60``."""
    n = np.arange(FS // 2)
    ring = math.sqrt(2.0 * power) * np.exp(-A60 * n / FS / t60)
    return np.concatenate([[1.0], ring * np.cos(2.0 * np.pi * frequency * n / FS)])


def test_an_arrival_stands_over_the_line_of_what_it_rings() -> None:
    """The line of a decay starts at its maximum; that of a ring passes under it.

    An arrival of energy 1 whose ring starts at a power a and falls 60 dB
    in T holds 1 + a S in the window at its maximum and a S once the window
    has left it, S the sum of the ring over the window: its line passes
    10 lg((1 + a S)/(a S)) under its maximum, 11.8 dB for a = 0.001 and
    T = 20 ms. A decay falls along its line from its maximum, T = 20 ms as
    T = 0.3 s, and is never a direct sound; so does a response whose direct
    sound holds what its tail holds.
    """
    window = round(_decay.MIN_SMOOTH_S * FS)
    rate = 2.0 * A60 / FS / 0.020
    held = float(np.sum(1e-3 * np.exp(-rate * np.arange(window))))
    closed = 10.0 * math.log10((1.0 + held) / held)
    assert closed == pytest.approx(11.8, abs=0.1)
    under, _, direct = first_stretch(over_a_floor(rung(1e-3, 0.020, 16000.0), 1e-9))
    assert under == pytest.approx(closed, abs=0.1)
    assert direct
    n = np.arange(FS // 2)
    for t60 in (0.020, 0.3):
        decay = white(n.size, 1.0, 5) * np.exp(-A60 * n / FS / t60)
        under, _, direct = first_stretch(over_a_floor(decay, 1e-9))
        assert under < 1.0
        assert not direct
    under, _, direct = first_stretch(over_a_floor(direct_and_tail(0.0), 1e-9))
    assert under == pytest.approx(5.8, abs=0.5)
    assert not direct


def direct_and_tail(dr_db: float) -> np.ndarray:
    """One sample of 1, then noise falling 60 dB in 0.3 s that holds 10^(-dr/10)."""
    n = np.arange(FS // 2)
    tail = white(n.size, 1.0, 6) * np.exp(-A60 * n / FS / 0.3)
    tail *= math.sqrt(10.0 ** (-dr_db / 10.0) / float(np.sum(tail * tail)))
    return np.concatenate([[1.0], tail])


@pytest.mark.parametrize(("dr_db", "under_db"), [(10.0, 14.6), (20.0, 24.5)])
def test_a_strong_direct_sound_before_its_reverberation_is_no_arrival_alone(
    dr_db: float, under_db: float
) -> None:
    """A room decays in the octave at 1 kHz, however strong its direct sound.

    A direct sound that holds 10 or 100 times what the reverberation of
    T = 0.3 s after it holds stands 14.6 dB and 24.5 dB over the line of
    that reverberation, as an arrival stands over what it rings; but the
    reverberation falls in the octave at 1 kHz as in every band, where what
    a chain rings at 40 Hz or at 16 kHz does not reach. The stretch is a
    response of its own, and what follows it once it has met its background
    is a later sound.
    """
    under, arrivals, direct = first_stretch(over_a_floor(direct_and_tail(dr_db), 1e-9))
    assert under == pytest.approx(under_db, abs=0.5)
    assert not arrivals
    assert not direct


@pytest.mark.parametrize(
    ("power", "t60", "frequency"), [(1e-3, 0.020, 16000.0), (1e-4, 0.072, 40.0)]
)
def test_what_a_chain_rings_stays_out_of_the_octave_at_1_khz(
    power: float, t60: float, frequency: float
) -> None:
    """An arrival that rings at an edge of the chain is an arrival at 1 kHz.

    A ring at 16 kHz that falls 60 dB in 20 ms, or one at 40 Hz that falls
    them in 72 ms as the fourth order rings there, 30 dB or 40 dB under the
    arrival: in the octave at 1 kHz the stretch is one arrival, which stops
    within the window, and it is a direct sound.
    """
    under, arrivals, direct = first_stretch(
        over_a_floor(rung(power, t60, frequency), 1e-9)
    )
    assert under > 10.0
    assert arrivals
    assert direct


def test_an_octave_too_low_over_its_noise_tells_no_direct_sound() -> None:
    """Under 25 dB over its own noise the octave at 1 kHz shows no decay.

    The arrival that rings at 16 kHz, over a background 60 dB under it and
    then 50 dB under it: the octave stands 33 dB and then 23 dB over its
    noise in the window of the arrival. Under 25 dB a decay would have no
    room to show there, the question cannot be answered, and the stretch is
    taken for no direct sound.
    """
    under, arrivals, direct = first_stretch(
        over_a_floor(rung(1e-3, 0.020, 16000.0), 1e-6)
    )
    assert under > 10.0
    assert arrivals
    assert direct
    under, arrivals, direct = first_stretch(
        over_a_floor(rung(1e-3, 0.020, 16000.0), 1e-5)
    )
    assert under > 10.0
    assert not arrivals
    assert not direct


def test_a_sample_rate_without_the_octave_at_1_khz_tells_no_direct_sound() -> None:
    """Under 2825 Hz a record does not hold the octave at 1 kHz.

    Its upper edge, 1413 Hz, lies over half the sample rate: the band is
    not there to ask, and no stretch is taken for a direct sound.
    """
    samples = np.random.default_rng(1).standard_normal(4000)
    onset = _decay.Onset(10, 10, math.inf)
    assert _decay._MidOctave(samples, 2000.0, onset, 20).response(1000.0) is None
    assert _decay._MidOctave(samples, 3000.0, onset, 30).response(1000.0) is not None


@pytest.mark.parametrize("floor_db", [-80.0, -90.0])
def test_a_direct_sound_rings_at_the_rate_of_its_chain(floor_db: float) -> None:
    """What an arrival rings through a filter is the filter's own decay.

    The slowest poles of a Butterworth high-pass of order n at f lie
    2 pi f sin(pi/(2 n)) from the imaginary axis, so what it rings falls
    60 dB in 3 ln(10) over that: 72 ms for the fourth order at 40 Hz. The
    5.3.3 line of the direct sound of a hall measured through it has that
    rate to within a tenth, over 13 times that of a tail of T = 1 s, and
    the stretch is the direct sound of that tail: an arrival alone in the
    octave at 1 kHz.
    """
    closed = A60 / (2.0 * math.pi * CHAIN_LOW * math.sin(math.pi / (2.0 * CHAIN_ORDER)))
    assert closed == pytest.approx(0.0718, abs=0.0001)
    parts, smoothed, noise, window, octave = read_stretches(
        measured_like(1.0, 80.0, floor_db)
    )
    direct, tail = parts
    lines = [
        _decay._decay_line(smoothed[: part.stop], window, FS, noise, first=part.peak)
        for part in (direct, tail)
    ]
    assert lines[0] is not None
    assert lines[1] is not None
    assert -60.0 / lines[0][0] == pytest.approx(closed, rel=0.10)
    assert -60.0 / lines[1][0] == pytest.approx(1.0, rel=0.05)
    assert direct.stop < tail.start
    assert _decay._is_direct_sound(direct, lines[0], smoothed, FS, window, octave)
    assert not _decay._is_direct_sound(tail, lines[1], smoothed, FS, window, octave)


#: The high-pass filters of three interfaces, with the low-pass at 20 kHz
#: each is measured through: cut-off in Hz, order, and the seconds in which
#: what it rings falls 60 dB.
INTERFACES = [(20.0, 8, 0.282), (10.0, 4, 0.287), (5.0, 2, 0.311)]


def through_an_interface(x: np.ndarray, low: float, order: int) -> np.ndarray:
    """``x`` through a band-pass from ``low`` to 20 kHz, after 0.1 s of zeros."""
    sos = signal.butter(order, [low, 20000.0], "band", fs=FS, output="sos")
    return np.concatenate([np.zeros(round(0.1 * FS)), signal.sosfilt(sos, x)])


@pytest.mark.parametrize("interface", INTERFACES, ids=str)
@pytest.mark.parametrize("gap_ms", [150.0, 200.0, 300.0])
@pytest.mark.parametrize("dr_db", [0.0, 10.0])
def test_a_direct_sound_that_rings_up_to_the_reflections_is_one_response(
    interface: tuple[float, int, float],
    gap_ms: float,
    dr_db: float,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The high-pass filter of an interface rings as slowly as a small room decays.

    A Butterworth high-pass of order n at f rings 60 dB down in
    3 ln(10)/(2 pi f sin(pi/(2 n))): 0.28 s for the eighth order at 20 Hz,
    0.29 s for the fourth at 10 Hz and 0.31 s for the second at 5 Hz. A
    response of T = 0.5 s measured through one, 150 ms to 300 ms after its
    direct sound and over a background 90 dB down, reads as one decay, as
    without the reading of its broadband response. What the direct sound
    rings does not fall twice as fast as the room, and with 150 ms or
    200 ms it does not meet the background before the reverberation
    arrives: the stretch that holds the three is divided where it rises
    10 dB, the direct sound is set aside as an arrival alone in the octave
    at 1 kHz, and the line is that of the reverberation, 120 dB a second.
    Before, a line through the three fell 19 dB to 49 dB a second and
    still stood 15 dB to 19 dB over the noise where the stretch ended, and
    the record read as a decay that stops.
    """
    low, order, rings = interface
    closed = A60 / (2.0 * math.pi * low * math.sin(math.pi / (2.0 * order)))
    assert closed == pytest.approx(rings, abs=0.001)
    y = response(t60=0.5, seconds=2.5, dr_db=dr_db, gap_ms=gap_ms, seed=round(gap_ms))
    x = with_floor(through_an_interface(y, low, order), -90.0, seed=21)
    xs = x[: _decay.live_length(x)]
    onset = _decay.broadband_onset(xs, FS)
    record = _decay.GivenRecord(xs, FS, onset)
    verdict = _decay.record_verdict(record, _decay.background_offset(record))
    assert verdict.kind == "decay"
    assert verdict.decay_slope == pytest.approx(-120.0, rel=0.03)
    result, advisories = analysed(x, OCTAVES)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, OCTAVES)
    assert_same(result, as_one_decay)


def strong_then_slow(
    t60: float, dr_db: float, later_db: float, *, band_pass: bool
) -> np.ndarray:
    """A response with a strong direct sound, then T = 1 s once it has met its background.

    The response falls 60 dB in ``t60`` and its direct sound holds ``dr_db``
    over its reverberation; 0.3 s after those 60 dB a decay of noise of
    T = 1 s starts, its peak ``later_db`` over that of the response. Over a
    background 90 dB under the direct sound, through the band-pass of the
    chain or not.
    """
    first = response(
        t60=t60, seconds=1.2 * t60 + 0.05, dr_db=dr_db, gap_ms=3.0, seed=61
    )[PRE:]
    t = np.arange(round(2.0 * FS)) / FS
    slow = white(t.size, 1.0, 71) * np.exp(-A60 * t / 1.0)
    peak = float(np.max(np.abs(first))) * 10.0 ** (later_db / 20.0)
    x = train(first, [(0.0, 1.0)], t60 + 2.9) + train(
        slow / np.max(np.abs(slow)) * peak, [(t60 + 0.3, 1.0)], t60 + 2.9
    )
    if band_pass:
        x = through_the_chain(x)
    return x + white(x.size, 1e-9, 19)


@pytest.mark.parametrize(("t60", "dr_db"), [(0.2, 10.0), (0.4, 6.0), (0.6, 20.0)])
@pytest.mark.parametrize("later_db", [0.0, 10.0])
@pytest.mark.parametrize("band_pass", [False, True])
def test_a_response_with_a_strong_direct_sound_is_no_direct_sound_of_a_later_one(
    t60: float, dr_db: float, later_db: float, *, band_pass: bool
) -> None:
    """A response close to its source, then a slower sound: the record sounds again.

    Close to the source of a small room the direct sound holds 4 to 100
    times what the reverberation does, and stands 10 dB or more over what
    follows it within the window from a ratio of 6 dB at T = 0.4 s. Its
    line passes that far under its maximum, as the line of what an arrival
    rings does, and falls over twice as fast as a later decay of T = 1 s:
    while the direct sound was told by those two, the later decay was read
    as the response, T20 1.00 s for a room of 0.4 s, with an early decay
    time of 3 s to 15 s, flagged valid. In the octave at 1 kHz the
    reverberation falls for longer than the window, and the response is a
    decay of its own.
    """
    x = strong_then_slow(t60, dr_db, later_db, band_pass=band_pass)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


def hall_then(kind: str, low: float, order: int, gap_ms: float) -> np.ndarray:
    """A hall of T = 0.5 s through an interface, then a second sound.

    0.2 s after the reverberation has fallen 78 dB: the same hall 10 dB
    louder, or a decay of noise of T = 1 s as loud as it. Over a background
    90 dB under the direct sound.
    """
    first = response(
        t60=0.5, seconds=0.7 + gap_ms * 1e-3, dr_db=0.0, gap_ms=gap_ms, seed=5
    )[PRE:]
    lag = first.size / FS + 0.2
    if kind == "same":
        second, gain = first, 10.0**0.5
    else:
        t = np.arange(round(2.0 * FS)) / FS
        second = white(t.size, 1.0, 71) * np.exp(-A60 * t / 1.0)
        gain = float(np.max(np.abs(first)) / np.max(np.abs(second)))
    seconds = lag + second.size / FS + 0.8
    x = train(first, [(0.0, 1.0)], seconds) + train(second, [(lag, gain)], seconds)
    y = through_an_interface(x, low, order)
    return y + white(y.size, float(np.max(y * y)) * 1e-9 / gain**2, 19)


@pytest.mark.parametrize("kind", ["same", "slow"])
@pytest.mark.parametrize("gap_ms", [150.0, 200.0])
def test_a_sound_after_a_hall_through_an_interface_sounds_again(
    kind: str, gap_ms: float
) -> None:
    """A hall whose direct sound rings up to its reverberation, then another sound.

    Through the eighth order at 20 Hz the direct sound, what it rings and
    the reverberation of T = 0.5 s lie in one stretch, and a line through
    the three falls 60 dB in 2 s: it met the noise over a second after the
    reverberation had, so that a sound which started in between was taken
    for part of the response, and the same hall 10 dB louder read as the
    decay, or as a decay that stops. With the direct sound set aside the
    line is that of the reverberation, and the record sounds again.
    """
    x = hall_then(kind, 20.0, 8, gap_ms)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


def arrival_then(
    click_ms: float,
    sound: np.ndarray,
    later_db: float,
    lag_s: float,
    *,
    band_pass: bool,
    floor_db: float = -80.0,
) -> np.ndarray:
    """One arrival, then ``lag_s`` later a sound ``later_db`` over its peak.

    The arrival is one sample, or a click of ``click_ms``, a Hann window of
    unit energy. Through the band-pass of the chain or not, over a
    background ``floor_db`` under the arrival.
    """
    click = np.ones(1)
    if click_ms > 0.0:
        shape = np.hanning(round(click_ms * 1e-3 * FS))
        click = shape / math.sqrt(float(np.sum(shape * shape)))
    peak = float(np.max(np.abs(click)))
    seconds = PRE / FS + lag_s + sound.size / FS + 0.8
    later = sound / np.max(np.abs(sound)) * peak * 10.0 ** (later_db / 20.0)
    x = train(click, [(0.0, 1.0)], seconds) + train(later, [(lag_s, 1.0)], seconds)
    if band_pass:
        x = through_the_chain(x)
    return x + white(x.size, peak * peak * 10.0 ** (floor_db / 10.0), 14)


def slow_decay(t60: float = 1.0, seconds: float = 2.5, seed: int = 34) -> np.ndarray:
    """Noise falling 60 dB in ``t60``."""
    t = np.arange(round(seconds * FS)) / FS
    return white(t.size, 1.0, seed) * np.exp(-A60 * t / t60)


def test_a_decay_belongs_to_an_arrival_within_its_reverberation_time() -> None:
    """The bound is the 60 dB of the decay's own line, to the sample.

    Sabine's formula gives a room a reverberation time of 13.8 mean free
    times over its mean absorption coefficient, 24 ln(10) V / (c A) with a
    mean free path of 4 V / S, and its first reflection reaches a receiver
    within twice the distance to the nearest surface, 1.5 mean free times
    at the most in a convex room: a gap is a ninth of the reverberation
    time or less. A decay whose line falls 120 dB a second, T = 0.5 s, is
    the reverberation of an arrival up to 0.5 s before it and of none
    earlier. The gap is that between their maxima: the stretch the decay
    lies in may start with what the arrival still rings, long before the
    decay does.
    """
    assert 24.0 * math.log(10.0) / 4.0 == pytest.approx(13.8, abs=0.02)
    arrival = _decay._Part(start=0, stop=480, peak=0, excess=1.0, sound=False)
    for gap, within in ((FS // 2, True), (FS // 2 + 1, False), (FS // 20, True)):
        for start in (gap, 480):
            tail = _decay._Part(
                start=start, stop=gap + FS, peak=gap, excess=1.0, sound=True
            )
            assert _decay._within_its_time(arrival, tail, -120.0, FS) is within


@pytest.mark.parametrize("click_ms", [0.0, 1.0])
@pytest.mark.parametrize("later_db", [0.0, 15.0])
@pytest.mark.parametrize("lag_s", [0.3, 1.2])
@pytest.mark.parametrize("band_pass", [False, True])
def test_a_burst_long_after_an_arrival_is_no_reverberation_of_it(
    click_ms: float, later_db: float, lag_s: float, *, band_pass: bool
) -> None:
    """A click and a burst 0.3 s or 1.2 s after it are two sounds.

    One sample, or a click of 1 ms, and then the 30 ms burst as loud as it
    or 15 dB louder, over a background 80 dB under the click. The burst
    falls 60 dB in 42 ms, and no room of that reverberation time sends its
    first reflections 0.3 s after the direct sound, 103 m further: the
    burst is a later sound, through the band-pass of a measuring chain or
    not. Through the chain the click rings into the background and was the
    direct sound of whatever followed it, at any distance; without it the
    click falls within the window and was the early part of the burst.
    Either way the record read a broadband early decay time of 28 s to
    660 s and T20 of 0.042 s, flagged valid; 4.1.0 read that early decay
    time too, and that T20 in 15 of these 16 records.
    """
    x = arrival_then(click_ms, noise_burst(30.0), later_db, lag_s, band_pass=band_pass)
    for analysis, options in EVERY_ANALYSIS:
        result, advisories = analysed(x, analysis, **options)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


@pytest.mark.parametrize("click_ms", [0.0, 1.0])
@pytest.mark.parametrize("band_pass", [False, True])
def test_a_decay_past_its_reverberation_time_after_an_arrival_sounds_again(
    click_ms: float, *, band_pass: bool
) -> None:
    """A decay of T = 1 s is the reverberation of a click up to 1 s before it.

    0.9 s after the click the record is that of a hall whose first
    reflections come 0.9 s after its direct sound, which it cannot be told
    from: T20 is 1.00 s, and the early decay time, read through the gap,
    15.5 s to 16.4 s. 1.2 s after it the decay is no reverberation of the
    click, and the record sounds again.
    """
    x = arrival_then(click_ms, slow_decay(), 0.0, 0.9, band_pass=band_pass)
    result, advisories = analysed(x, BROADBAND)
    assert not said(advisories, RESOUNDS), advisories
    assert bool(result.t20_valid[0])
    assert float(result.t20[0]) == pytest.approx(1.0, abs=0.005)
    assert 15.0 < float(result.edt[0]) < 17.0
    x = arrival_then(click_ms, slow_decay(), 0.0, 1.2, band_pass=band_pass)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


@pytest.mark.parametrize("band_pass", [False, True])
def test_a_tail_past_its_reverberation_time_is_another_sound(
    monkeypatch: pytest.MonkeyPatch, *, band_pass: bool
) -> None:
    """A direct sound and a tail of T = 0.5 s: one response up to 0.5 s apart.

    0.4 s after the direct sound, 137 m of path difference, which no room
    of T = 0.5 s has, the tail still starts within its own reverberation
    time and the record reads as one decay, as without the reading of its
    broadband response; 0.65 s after it the record sounds again.
    """
    x = measured_like(0.5, 650.0, -80.0, band_pass=band_pass)
    result, advisories = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories
    x = measured_like(0.5, 400.0, -80.0, band_pass=band_pass)
    result, advisories = analysed(x, BROADBAND)
    for cause in (STEADY, ARRIVALS, RESOUNDS, STOPPED):
        assert not said(advisories, cause), advisories
    assert float(result.t20[0]) == pytest.approx(0.5, rel=0.02)
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, BROADBAND)
    assert_same(result, as_one_decay)


def artefact_before(times: float, *, band_pass: bool) -> tuple[np.ndarray, float]:
    """A hall of T = 1 s, and a click 10 dB under its direct sound ``times`` s before.

    :return: The record, over a background 80 dB down, and the time of the
        direct sound of the hall in it.
    """
    hall = response(t60=1.0, seconds=2.6, dr_db=0.0, gap_ms=20.0, seed=13)
    lead = round(times * FS)
    x = np.concatenate([np.zeros(lead), hall])
    x[PRE] += 10.0**-0.5
    start = (PRE + lead) / FS
    if band_pass:
        x, start = through_the_chain(x), start + 0.1
    return with_floor(x, -80.0, seed=21), start


@pytest.mark.parametrize("band_pass", [False, True])
def test_an_artefact_long_before_the_response_is_an_earlier_sound(
    *, band_pass: bool
) -> None:
    """A click 10 dB under the direct sound, before the response of a hall.

    Within 20 dB of the maximum the click is where the response starts
    (A.3.4). Half a reverberation time before the direct sound the record
    is that of a hall with such a gap, and reads T20 1.00 s with an early
    decay time of 6.2 s, as 4.1.0 did. One and a half before it, no room
    of T = 1 s is that slow to answer: the record sounds again and reads
    no decay time, where 4.1.0 read an early decay time of 37 s and T20 of
    1.00 s, flagged valid. Given the start of the direct sound, it reads
    the hall.
    """
    x, _ = artefact_before(0.5, band_pass=band_pass)
    result, advisories = analysed(x, BROADBAND)
    assert not said(advisories, RESOUNDS), advisories
    assert float(result.t20[0]) == pytest.approx(1.0, abs=0.01)
    assert float(result.edt[0]) == pytest.approx(6.2, abs=0.05)
    x, start = artefact_before(1.5, band_pass=band_pass)
    result, advisories = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories
    result, advisories = analysed(x, BROADBAND, onset_time_s=start)
    assert not said(advisories, RESOUNDS), advisories
    assert float(result.t20[0]) == pytest.approx(1.0, abs=0.01)
    assert float(result.edt[0]) == pytest.approx(1.05, abs=0.02)


@pytest.mark.parametrize("lag_s", [0.3, 0.8, 1.2])
def test_a_weak_response_long_before_a_louder_burst_sounds_again(lag_s: float) -> None:
    """A response too weak to offer a line is still an earlier sound.

    8 orders of image sources, then the burst 15 dB louder, over a
    background 50 dB under the burst and 35 dB under the response's peak:
    the response does not fall through the part a 5.3.3 line is fitted to,
    and was the early part of the burst, with a broadband early decay time
    of 26 s to 394 s and T20 of 0.042 s, flagged valid. The burst starts
    more than its 42 ms after the reflections of the response, and is a
    later sound.
    """
    x = with_floor(image_then_burst(15.0, lag_s), -50.0)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


def clicks_through_the_chain(
    period_ms: float, held_ms: float, seed: int, floor_db: float
) -> np.ndarray:
    """Clicks of 0.5 to 1.5 every ``period_ms`` for ``held_ms``, through the chain."""
    heights = np.random.default_rng(seed)
    x = np.zeros(PRE + round(2.0 * FS))
    for k in range(int(held_ms // period_ms) + 1):
        x[PRE + round(k * period_ms * 1e-3 * FS)] = heights.uniform(0.5, 1.5)
    return with_floor(through_the_chain(x), floor_db, seed=31)


@pytest.mark.parametrize(
    ("period_ms", "held_ms"), [(60.0, 300.0), (60.0, 120.0), (15.0, 120.0)]
)
@pytest.mark.parametrize("seed", [3, 4])
@pytest.mark.parametrize("floor_db", [-60.0, -80.0])
def test_arrivals_that_ring_through_the_chain_are_no_decay(
    period_ms: float, held_ms: float, seed: int, floor_db: float
) -> None:
    """Clicks heard through a measuring chain are a train, and their rings no decay.

    Each click rings 60 dB down in 72 ms at the 40 Hz edge of the chain, for
    longer than the window, so that no stretch of the train is an arrival
    by its fall, and each is the direct sound of the next by the test that
    tells the direct sound of a hall. The last of them is no decay for
    that: it is itself an arrival with what it rings, after another one, and
    a direct sound is that of a decay. The record holds arrivals and no
    decay. Read as one decay, three clicks 60 ms apart over a background
    80 dB down gave a broadband early decay time of 3.9 s and T20 of 11 ms,
    flagged valid.
    """
    x = clicks_through_the_chain(period_ms, held_ms, seed, floor_db)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, ARRIVALS), advisories


def test_a_silence_inside_the_first_10_db_is_no_part_of_a_steady_sound() -> None:
    """A steady sound holds its power in every window; a gap holds none of it.

    An arrival, 80 ms of background and a constant power: the windows of
    the gap stand far under the mean power of the samples the first 10 dB
    of the curve fall in, and the sound starts within a tenth of a window
    of where they end, the samples that sound needs to lift a window to
    a tenth of that mean. A constant power from the first sample has no
    such window.
    """
    window = round(_decay.MIN_SMOOTH_S * FS)
    gap, length = round(0.080 * FS), FS
    power = np.full(gap + length, 1e-9)
    power[0] = 1.0
    power[gap:] = 1e-2
    running = np.concatenate((np.cumsum(power[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    span = gap + round(0.9 * length)
    sounding = _decay._after_silence(power, smoothed, window, 0, span)
    assert gap <= sounding <= gap + window // 10 + 1
    steady = np.full(length, 1e-2)
    running = np.concatenate((np.cumsum(steady[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    assert _decay._after_silence(steady, smoothed, window, 0, round(0.9 * length)) == 0


@pytest.mark.parametrize("gap_s", [0.05, 0.2])
def test_a_steady_sound_after_a_gap_is_still_a_steady_sound(gap_s: float) -> None:
    """A click, a gap and a tone of 1 s that stops hold no decay.

    The curve from the click keeps its level through the gap because
    nothing sounds there; asked again from where the tone starts, it is
    that of a steady sound that stops.
    """
    x = np.zeros(3 * FS)
    x[PRE] = 1.0
    start = PRE + round(gap_s * FS)
    x[start : start + FS] += 0.3 * tone(1000.0)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(with_floor(x, -70.0), analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, STEADY), advisories


def test_a_low_sound_is_no_arrival() -> None:
    """A stretch too low to show a fall is an arrival only if one window holds it.

    Over a noise of power N, an arrival whose window stands 12 dB over it
    holds nothing outside that window. A sound of 0.5 s at that level holds
    14.8 N a sample in every window: outside the one at its maximum, over a
    thousand standard deviations of the sum of as many samples of the
    background, where 10.44 is the most it may reach by chance. A stretch
    that stands 15 dB or more over the noise shows its fall, and is not
    asked.
    """
    noise = 1e-6
    window = round(_decay.MIN_SMOOTH_S * FS)
    level = noise * (10.0**1.2 - 1.0)
    arrival = np.zeros(FS)
    arrival[FS // 4] = level * window
    parts, smoothed, segment, _ = stretches(arrival, noise)
    assert _decay._beside_arrivals(segment, smoothed, parts, noise) == pytest.approx(
        0.0, abs=1e-6
    )
    length = FS // 2
    sound = np.zeros(FS)
    sound[FS // 4 : FS // 4 + length] = level
    parts, smoothed, segment, _ = stretches(sound, noise)
    (part,) = parts
    beside = _decay._beside_arrivals(segment, smoothed, parts, noise)
    outside = part.stop - part.start - 1
    closed = level / noise * (length - window) / math.sqrt(2.0 * outside)
    assert beside == pytest.approx(closed, rel=1e-6)
    assert beside > 100.0 * _decay._NOTHING_AFTER_STOP_Z
    tall = np.zeros(FS)
    tall[FS // 4 : FS // 4 + length] = noise * 10.0**1.6
    parts, smoothed, segment, _ = stretches(tall, noise)
    assert _decay._beside_arrivals(segment, smoothed, parts, noise) == 0.0


def test_a_held_train_before_a_weaker_burst_is_still_separate_arrivals() -> None:
    """A train that holds its level is not the direct sound of what follows it.

    Uneven clicks every 7 ms for 50 ms offer no decay line and stop within
    the window after their last click near the top; a burst of a third of
    their height 0.4 s later, which falls along a line, does not make them
    its direct sound and early reflections, which fall for longer than the
    window after their top.
    """
    clicked = train(uneven_clicks(7.0, 0.05), [(0.0, 1.0)])
    burst = noise_burst(30.0)
    x = with_floor(
        clicked + train(0.3 * burst / np.max(np.abs(burst)), [(0.4, 1.0)]), -60.0
    )
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, ARRIVALS), advisories


def test_a_stretch_between_arrivals_is_told_by_its_median() -> None:
    """Most samples at the background, and the energy elsewhere: separate arrivals.

    A sound that fills its stretch is not, however little it stands over
    the background, nor is a decay, whose mean lies
    10 lg(10^(S/20) (1 - 10^(-S/10)) / (0.23 S)) over its median after
    falling S dB: 3.3 dB at 20 dB, where its median leaves the 10 dB over
    the noise.
    """
    rng = np.random.default_rng(6)
    noise = 1e-6
    background = noise * rng.standard_normal(4800) ** 2
    arrivals = background.copy()
    arrivals[::20] += 1e-2
    assert _decay._between_arrivals(arrivals, noise)
    assert not _decay._between_arrivals(background, noise)
    for over_db in (5.0, 30.0):
        filled = noise * 10.0 ** (over_db / 10.0) * rng.standard_normal(4800) ** 2
        assert not _decay._between_arrivals(filled + background, noise)
    for fall_db in (20.0, 40.0, 60.0):
        envelope = 10.0 ** (fall_db * (1.0 - np.arange(4800) / 4800) / 10.0)
        decay = noise * envelope * rng.standard_normal(4800) ** 2
        assert not _decay._between_arrivals(decay + background, noise)
    closed = 10.0 * math.log10(10.0 * (1.0 - 0.01) / (0.1 * math.log(10.0) * 20.0))
    assert closed == pytest.approx(3.3, abs=0.05)


def kept_rate(power: np.ndarray, noise: float) -> float:
    """``_rate_kept`` of the one stretch of a squared response over ``noise``."""
    window = round(_decay.MIN_SMOOTH_S * FS)
    segment = np.concatenate([power, np.zeros(FS // 2)]) + noise
    running = np.concatenate((np.cumsum(segment[::-1])[::-1], [0.0]))
    smoothed = (running[:-window] - running[window:]) / window
    (part,) = _decay._sound_parts(
        smoothed, segment, window, FS, noise, segment.size - FS // 20
    )
    return _decay._rate_kept(part, smoothed, segment, window, FS, noise)


def test_a_decay_keeps_its_rate_under_the_window() -> None:
    """The mean of an exponential over a window is the same exponential.

    Its line has the rate of its first 5 dB whatever its length: the ratio
    is 1 for T = 5 ms as for T = 40 ms. A level held for 5 ms and stopped
    falls its first 5 dB over two thirds of its length and the rest at
    once, over five times as fast; an arrival whose tail holds 7 % of its
    energy falls them in a sample, and the tail a hundred times slower.
    """
    n = np.arange(FS // 4)
    for t60 in (0.005, 0.040):
        decay = np.exp(-2.0 * A60 * n / FS / t60)
        assert kept_rate(decay, 1e-6) == pytest.approx(1.0, abs=0.05)
    held = np.where(n < round(0.005 * FS), 1.0, 0.0)
    assert kept_rate(held, 1e-6) == pytest.approx(5.36, abs=0.05)
    rung = 1e-3 * np.exp(-2.0 * A60 * n / FS / 0.020)
    rung[0] = 1.0
    assert kept_rate(rung, 1e-8) < 0.01
    assert not _decay._keeps_its_rate(kept_rate(held, 1e-6))
    assert not _decay._keeps_its_rate(kept_rate(rung, 1e-8))
    assert not _decay._keeps_its_rate(math.nan)


def test_a_steady_sound_in_a_band_starts_with_the_direct_sound() -> None:
    """The curve of a band filtered in reverse starts 6/B before the sound.

    A steady sound set to start there, and not with the direct sound, held
    its level over that lead whatever followed. A decay of T = 30 ms in the
    1.25 kHz one-third octave, whose lead of 6/B is 21 ms, read as one, and
    lost T20 and T30 where a floor 70 dB down leaves both: the T20 valid,
    and the T30 0.2 dB short of the 56.6 dB of decay range a band whose
    B T is 7 is asked for. Set to start at time zero, the steady sound that does hold its level and stop is still
    told: 10 lg((0.1 - t)/0.1) after the same lead.
    """
    x = short_decay(0.030, -70.0, seed=3)
    result, advisories = analysed(x, ((1250.0, 1260.0), 3))
    assert not said(advisories, STEADY_BAND), advisories
    assert bool(result.t20_valid[0])
    assert not bool(result.t30_valid[0])
    assert result.decay_range is not None
    assert result.decay_range[0] == pytest.approx(56.3, abs=0.1)
    for value in (result.t20[0], result.t30[0]):
        assert float(value) == pytest.approx(0.030, rel=0.25)
    lead = 6.0 / (1259.0 * (2.0 ** (1.0 / 6.0) - 2.0 ** (-1.0 / 6.0)))
    times = np.arange(-round(lead * FS), round(0.2 * FS)) / FS
    after = np.maximum(times, 0.0)
    steady = 10.0 * np.log10(np.maximum(0.1 - after, 1e-12) / 0.1)
    assert _decay.holds_steady_sound(times, steady, -80.0, ((-5.0, -25.0),))


# ---------------------------------------------------------------------------
# The tail C, band by band
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("under_db", "supported"), [(10.5, False), (9.0, True)])
def test_a_tail_continues_only_a_band_that_follows_its_line(
    under_db: float, *, supported: bool
) -> None:
    """C continues "an exponential decay of energy" (5.3.3): where the band does.

    A band whose last smoothed window lies 10 dB or more under its line at
    the end of the record has stopped decaying along it, and no tail is
    added; 9 dB under, it is.
    """
    window, fs = 48, float(FS)
    slope, intercept = -60.0, 0.0
    n = 4800
    times = (np.arange(n) + 0.5 * window) / fs
    smoothed = 10.0 ** ((intercept + slope * times) / 10.0)
    last = n - window
    smoothed[last] *= 10.0 ** (-under_db / 10.0)
    cut = _decay._truncate(
        (slope, intercept),
        smoothed,
        window,
        fs,
        1e-12,
        start=0,
        stop=n,
        tail=480,
        integration_limit=None,
        origin=0,
    )
    assert not cut.seen
    assert cut.supported is supported


# ---------------------------------------------------------------------------
# decay_time and the auditorium measures read the same floors
# ---------------------------------------------------------------------------


def test_decay_time_reads_no_decay_where_room_parameters_reads_none() -> None:
    for x, cause in (
        (with_floor(stopped_tone(), -60.0), STEADY),
        (second_sound(), RESOUNDS),
    ):
        for evaluation_range in ((-5.0, -25.0), (0.0, -10.0)):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", room.RoomAcousticsWarning)
                result = room.decay_time(x, FS, evaluation_range=evaluation_range)
            assert np.all(np.isnan(result.times))
            assert said([str(w.message) for w in caught], cause)


@pytest.mark.parametrize("depth_db", [20.0, 35.0])
def test_the_strength_of_a_gated_decay_is_that_of_the_decay(depth_db: float) -> None:
    """The auditorium measures integrate a gated decay as the decay times read it.

    Its band is integrated to the gate less its noise and continued along
    its line, so the sound strength is that of the decay never gated, to a
    hundredth of a decibel, and the background after the gate adds nothing.
    """
    x, _, never_gated = gated(depth_db)
    with warnings.catch_warnings():
        # A gate 20 dB down leaves less than the 30 dB of decay A.2.1 asks
        # the integral to reach, which the strength says.
        warnings.filterwarnings("ignore", message="'ir' has a band that decays less")
        strength = room.sound_strength(x, fs=FS, reference_level=0.0, limits=None)
        reference = room.sound_strength(
            never_gated, fs=FS, reference_level=0.0, limits=None
        )
    np.testing.assert_allclose(strength.strength, reference.strength, atol=0.01)


@pytest.mark.parametrize("evaluation_range", [(-5.0, -20.0), (0.0, -15.0)])
def test_an_integration_limit_before_the_gate_ends_the_integral_there(
    evaluation_range: tuple[float, float],
) -> None:
    """A decay gated 45 dB down, read with the -30 dB limit of ISO 17497-1.

    The limit comes before the gate: the integral stops at it with nothing
    added (ISO 17497-1:2004, 7.5), as that of the decay never gated does, and
    what the record lacks after the gate is no part of it. A limit past the
    gate leaves the record read to the gate, with its tail continued.
    """
    x, _, never_gated = gated(45.0)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="The sound of the response stops")
        limited, reference, past, unlimited = (
            room.decay_time(
                ir,
                FS,
                limits=None,
                evaluation_range=evaluation_range,
                integration_limit=limit,
            )
            for ir, limit in (
                (x, -30.0),
                (never_gated, -30.0),
                (x, -50.0),
                (x, None),
            )
        )
    assert limited.truncation_level[0] == -math.inf
    np.testing.assert_allclose(limited.times, reference.times, rtol=2e-3)
    assert_same(past, unlimited)
    assert past.times[0] > 1.003 * limited.times[0]


def test_an_integration_limit_holds_in_a_band_that_sounds_again_before_it() -> None:
    """A limit ends the early curve too where the band sounds again before it.

    The 1 kHz octave falls lowest 0.57 s after the direct sound and rises
    over its line before it meets its background, so its decay times keep
    clear of all it holds from there on. The limit, 45 dB, 40 dB or 30 dB
    down its line, still ends the integral of both curves: the range from 0
    dB reads what it reads of the record cut at the same sample, and the
    level it keeps clear of falls with the limit.
    """
    x = band_sounds_before_its_background(13.0)
    levels, times = [], []
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="The 1k Hz band sounds again")
        for limit in (None, -45.0, -40.0, -30.0):
            result = room.decay_time(
                x,
                FS,
                limits=(900.0, 1100.0),
                evaluation_range=(0.0, -10.0),
                integration_limit=limit,
            )
            levels.append(float(result.truncation_level[0]))
            times.append(float(result.times[0]))
    assert np.all(np.isfinite([*levels, *times]))
    assert levels == sorted(levels, reverse=True)
    assert times == sorted(times, reverse=True)
    assert times[-1] < 0.998 * times[0]
    assert levels[-1] < levels[0] - 0.5


def test_an_open_correlation_window_closes_only_where_a_band_meets_its_noise() -> None:
    """Two ears of a steady sound are correlated to the end of their records.

    A band of a record with no decay is integrated to its end less its
    noise, and meets that noise nowhere: the open window of ISO 3382-1:2009,
    B.4 runs to the last sample, as a closed one that long does, and not to
    where the analysis stops for the ringing of a reversed filter.
    """
    sound = stopped_tone(0.3)
    left, right = (with_floor(sound, -60.0, seed) for seed in (41, 42))
    direct = min(_decay.broadband_onset(ear, FS).index for ear in (left, right))
    end = (left.size - direct) / FS
    opened, closed = (
        room.interaural_cross_correlation(left, right, FS, window=(0.0, stop))
        for stop in (None, end)
    )
    np.testing.assert_array_equal(opened.correlation, closed.correlation)


def exact_impulses(
    arrivals: list[tuple[int, float]], *, edge_fraction: float = 0.0
) -> np.ndarray:
    """Impulses at ``(sample, height)`` of a system, deconvolved from a sweep.

    The plain division (``edge_fraction=0``) by default: it gives back the
    system numerically exact, impulses and all, which is what these records
    are built to be. The default division limits them to the sweep's range,
    as ``method="farina"`` does.
    """
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 1.0)
    system = np.zeros(FS)
    for sample, height in arrivals:
        system[sample] = height
    recorded = signal.fftconvolve(sweep, system)
    return np.asarray(
        room.impulse_response(recorded, sweep, FS, edge_fraction=edge_fraction)
    )


def exact_pair() -> np.ndarray:
    """Two impulses, 1.0 and 0.4, 39.6 ms apart, deconvolved from a sweep."""
    return exact_impulses([(100, 1.0), (2000, 0.4)])


def test_a_numerically_exact_pair_reads_no_decay_time() -> None:
    """Two impulses deconvolved from a sweep with no noise are arrivals.

    Band-limited to 20 Hz to 20 kHz by the sweep, the impulses leave
    -27.4 dB of the energy between the two arrivals and -35.9 dB after the
    second within 20 samples, a fall no threshold of digital silence
    reaches: the pair is one stretch, and read as one decay it gave
    broadband EDT 14.48 s, T20 11.59 s and T30 2.08 s, flagged valid. The
    stretch rises 10 dB at the second impulse; the first is an arrival
    alone in the octave at 1 kHz, with what the band limits ring after it,
    and so is the second: an arrival after another one, and no decay.
    """
    ir = exact_pair()
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(ir, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, ARRIVALS), advisories


@pytest.mark.parametrize(
    "arrivals",
    [[(100, 1.0), (2000, 0.4)], [(100, 1.0), (2000, 0.4), (5000, 0.3)]],
    ids=["pair", "triple"],
)
def test_impulses_limited_to_the_sweep_read_no_decay_time(
    arrivals: list[tuple[int, float]],
) -> None:
    """Impulses by the default division are arrivals over their own floor.

    Limited to the sweep's range, the impulses ring on after the last of
    them, 74 dB and 71 dB under the peak 10 ms after it where the plain
    division leaves 134 dB, and the pair and the triple alike read no decay
    time in any octave or broadband: no decay is told from that background and
    the arrivals are named.
    """
    ir = exact_impulses(arrivals, edge_fraction=0.05)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(ir, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, ARRIVALS), advisories
        assert said(advisories, "No decay could be told from the background"), (
            advisories
        )


@pytest.mark.parametrize(
    ("arrivals", "advisory"),
    [
        ([(100, 1.0), (2000, 0.4), (5000, 0.3)], ARRIVALS),
        ([(100, 1.0), (2000, 0.7), (9000, 0.5), (20000, 0.4)], "sounds again"),
        ([(100, 1.0), (4900, 0.5)], ARRIVALS),
        ([(100, 1.0), (18772, 0.69)], "sounds again"),
    ],
    ids=["three", "four", "two 0.1 s apart", "two 0.39 s apart"],
)
def test_numerically_exact_impulses_read_no_decay_time(
    arrivals: list[tuple[int, float]], advisory: str
) -> None:
    """What the plain division leaves after impulses falls, and is no decay.

    Three impulses 39.6 ms and 62.5 ms apart, four up to 0.41 s apart and two,
    deconvolved with no noise. What the arithmetic leaves after the last lies
    150 dB and more under the peak, some 96 dB over where the record ends, and
    falls. Taken for the decay of the record, it gave the three a broadband T20
    of 0.96 s and the four T20 of 3.7 s to 3.9 s and EDT of 3.2 s, flagged valid.
    A system of a few impulses has no reverberation, and no decay time is read.

    Its clarity and its centre time are those of the impulses: with E the square
    of the height of each, C80 is 10 lg of the E before 80 ms over the E after
    it, and Ts the mean of their times weighted by E (ISO 3382-1:2009, A.10 and
    A.13).
    """
    ir = exact_impulses(arrivals)
    first = arrivals[0][0]
    at = np.array([(sample - first) / FS for sample, _ in arrivals])
    held = np.array([height**2 for _, height in arrivals])
    late = float(np.sum(held[at > 0.08]))
    clarity = 10.0 * math.log10(float(np.sum(held[at <= 0.08])) / late)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(ir, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, advisory), advisories
        np.testing.assert_allclose(result.c80, clarity, atol=0.05)
        np.testing.assert_allclose(
            result.ts, np.sum(held * at) / np.sum(held), atol=3e-4
        )


@pytest.mark.parametrize("after_s", [0.0, 0.5], ids=["to its end", "with silence"])
@pytest.mark.parametrize("before", [0, 4800], ids=["at once", "after 0.1 s"])
def test_a_computed_decay_reads_the_same_with_no_floor_under_it(
    before: int, after_s: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The 140 dB decide what a record holds, and take nothing off a decay.

    A direct sound and a decay of T = 0.3 s that falls 400 dB in 2 s, computed
    with no noise, with and without silence before and after it. Its times, its
    levels and its energy ratios are to the last bit those of the same
    analysis with nothing said to be left by the arithmetic, and T30 is the
    0.3 s it was made with.
    """
    response = slow_decay(0.3, 2.0, seed=23)
    response[0] = 4.0 * float(np.max(np.abs(response)))
    x = np.concatenate([np.zeros(before), response, np.zeros(round(after_s * FS))])
    floored = [analysed(x, analysis) for analysis in (OCTAVES, BROADBAND)]
    monkeypatch.setattr(_decay, "_ARITHMETIC_UNDER_PEAK_DB", math.inf)
    for (result, advisories), analysis in zip(
        floored, (OCTAVES, BROADBAND), strict=True
    ):
        bare, said_bare = analysed(x, analysis)
        assert_same(result, bare)
        assert advisories == said_bare
        assert np.all(result.t30_valid)
        np.testing.assert_allclose(result.t30, 0.3, rtol=0.05)


def high_passed(ir: np.ndarray, *, twice: bool = False) -> np.ndarray:
    """A response through the second-order 20 Hz high-pass a computed one asks for."""
    sections = signal.butter(2, 20.0, "highpass", fs=FS, output="sos")
    if twice:
        return np.asarray(signal.sosfiltfilt(sections, ir))
    return np.asarray(signal.sosfilt(sections, ir))


def uneven_room() -> np.ndarray:
    """A room of 9.1 m by 9 m by 3.9 m with two hard walls, and 2 s of silence."""
    ir = room.image_source_rir(
        (9.1, 9.0, 3.9),
        (3.9, 2.2, 2.8),
        (7.5, 2.3, 1.0),
        [0.03, 0.03, 0.82, 0.63, 0.48, 0.73],
        fs=FS,
        max_order=40,
    ).ir
    return high_passed(np.concatenate([ir.ravel(), np.zeros(2 * FS)]))


def low_room() -> np.ndarray:
    """A room of 12 m by 9.5 m by 3 m under an absorbent ceiling, over 2 s."""
    ir = room.image_source_rir(
        (12.0, 9.5, 3.0),
        (3.0, 2.5, 1.5),
        (9.0, 6.0, 1.2),
        [0.05, 0.05, 0.05, 0.05, 0.07, 0.9],
        fs=FS,
        max_order=15,
        duration_s=2.0,
    ).ir
    return high_passed(ir.ravel(), twice=True)


def absorbent_room() -> np.ndarray:
    """A room of 15.8 m by 15.7 m by 3.1 m, one hard wall, and 1 s of silence."""
    ir = room.image_source_rir(
        (15.8, 15.7, 3.1),
        (9.4, 9.3, 2.4),
        (5.9, 10.1, 1.6),
        [0.01, 0.9, 0.99, 0.99, 0.99, 0.9],
        fs=FS,
        max_order=25,
    ).ir
    return high_passed(np.concatenate([ir.ravel(), np.zeros(FS)]))


@pytest.mark.parametrize(
    ("computed", "analysis", "filtering"),
    [
        pytest.param(
            uneven_room, ((1500.0, 1700.0), 3), "forward", id="last orders held"
        ),
        pytest.param(
            low_room, ((125.0, 8000.0), 1), "time_reversed", id="where it stops"
        ),
        pytest.param(absorbent_room, BROADBAND, "time_reversed", id="late images"),
    ],
)
def test_a_room_computed_without_noise_keeps_its_own_decay(
    computed: Callable[[], np.ndarray],
    analysis: tuple[Any, int],
    filtering: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What ends a computed room is not a background it held, nor a later sound.

    Image sources through the high-pass their range starts at, all of them far
    under 140 dB down where the record ends. The reverberation the last orders
    leave stands 24 dB to 33 dB down for 0.8 s in the one-third octave at
    1.6 kHz of the first room: taken for a background, its T20 and T30 were lost
    and C80 read 11.9 dB for the 10.4 dB that the same samples give integrated
    through a Butterworth band of the test's own. The record of the second,
    read over a background 140 dB under its peak, stopped earlier, and its
    octaves at 1 kHz and 2 kHz lost EDT, T20 and T30. The last images of the
    third stand apart 100 dB down, 0.76 s after its direct sound, and were named
    a later sound. All read as with nothing said to be left by the arithmetic.
    """
    x = computed()
    limits, fraction = analysis
    read, advisories = analysed(x, analysis, decay_filtering=filtering)
    monkeypatch.setattr(_decay, "_ARITHMETIC_UNDER_PEAK_DB", math.inf)
    bare, said_bare = analysed(x, analysis, decay_filtering=filtering)
    assert_same(read, bare)
    assert advisories == said_bare
    assert not said(advisories, "sounds again")
    assert np.all(read.t20_valid)
    if fraction == 3:
        edge = 2.0 ** (1.0 / 6.0)
        centre = float(read.frequencies[0])
        band = signal.butter(
            3, (centre / edge, centre * edge), "bandpass", fs=FS, output="sos"
        )
        power = signal.sosfilt(band, x) ** 2
        direct = int(np.argmax(np.abs(x) > 0.1 * np.max(np.abs(x))))
        split = direct + round(0.08 * FS)
        own = 10.0 * math.log10(np.sum(power[direct:split]) / np.sum(power[split:]))
        np.testing.assert_allclose(read.c80, own, atol=0.3)


# ---------------------------------------------------------------------------
# What the analysis cannot tell
# ---------------------------------------------------------------------------


def flat_direct_over_a_decay(ms: float) -> np.ndarray:
    """:func:`flat_direct` in a decay of T = 1 s that began 50 ms before it.

    The decay holds a tenth of the energy of the response, over a background
    80 dB under the direct sound.
    """
    direct = flat_direct(ms)
    decay = slow_decay()
    decay *= math.sqrt(0.1 * float(np.sum(direct**2)) / float(np.sum(decay**2)))
    size = PRE + min(decay.size, direct.size)
    x = np.zeros(size)
    x[PRE:] = decay[: size - PRE] + direct[: size - PRE]
    return with_floor(x, -80.0)


def reverberation_in_a_band(
    band: float | tuple[float, float], t60: float, dr_db: float, floor_db: float
) -> np.ndarray:
    """A direct sound, a reverberation in one band, then a decay of T = 1 s.

    The reverberation, of ``t60`` under ``band`` or between its two edges,
    holds ``dr_db`` less than the direct sound; the decay starts 0.3 s after
    it has fallen 60 dB, as loud as the direct sound.
    """
    n = round(1.2 * t60 * FS)
    fall = np.exp(-A60 * np.arange(n) / FS / t60)
    if isinstance(band, tuple):
        sos = signal.butter(4, band, "band", fs=FS, output="sos")
        lead = round(0.05 * FS)
        tail = signal.sosfilt(sos, white(n + lead, 1.0, 61))[lead:] * fall
    else:
        sos = signal.butter(4, band, "low", fs=FS, output="sos")
        tail = signal.sosfilt(sos, white(n, 1.0, 61) * fall)
    tail *= math.sqrt(10.0 ** (-dr_db / 10.0) / float(np.sum(tail * tail)))
    first = np.concatenate([[1.0], np.zeros(143), tail])
    slow = slow_decay(1.0, 2.0, seed=71)
    x = train(first, [(0.0, 1.0)], 3.3) + train(
        slow / np.max(np.abs(slow)), [(t60 + 0.3, 1.0)], 3.3
    )
    return x + white(x.size, 10.0 ** (floor_db / 10.0), 19)


def low_reverberation_then_slow() -> np.ndarray:
    """A direct sound, T = 0.4 s under 250 Hz 10 dB under it, then T = 1 s as loud.

    The slower decay starts 0.3 s after the first has fallen 60 dB, over a
    background 70 dB under the direct sound.
    """
    return reverberation_in_a_band(250.0, 0.4, 10.0, -70.0)


@pytest.mark.parametrize(
    ("record", "edt", "nonlinearity"),
    [
        (lambda: with_floor(weak_then_slow(0.3), -50.0), 3.470, 368.0),
        (lambda: with_floor(weak_then_slow(0.8), -50.0), 12.863, 655.0),
        (low_reverberation_then_slow, 10.319, 611.0),
    ],
    ids=["a weak response, 0.3 s", "a weak response, 0.8 s", "a low reverberation"],
)
def test_the_early_decay_before_a_later_sound_is_not_flagged_valid(
    record: Callable[[], np.ndarray], edt: float, nonlinearity: float
) -> None:
    """T20 is that of the later sound, and the EDT beside it has no flag.

    Two sounds are read as one response, and nothing says so. 8 orders of image
    sources 35 dB over their background, 0.3 s or 0.8 s before a decay of 1 s
    15 dB louder, fall too little for a line of 5.3.3 to be told from the early part
    of what follows within its own reverberation time. A reverberation of 0.4 s
    under 250 Hz does not reach the octave at 1 kHz over its noise, as what a
    measuring chain rings at its low edge does not.

    The record holds a second decay of 1 s, and that is the T20, right and flagged
    valid: it is no time of the first sound. The first 10 dB run over the end of
    that one and the start of the second, 3.5 to 13 times the T20, and no line
    stands for them. An EDT that long with no flag beside a T20 that has one is a
    reason to look at the record, and no proof of two sounds: one hall with a gap
    after its direct sound shows it too. C80 and Ts count from the first sound: the
    later decay is all after 80 ms, and C80 is under -20 dB.
    """
    result, advisories = analysed(record(), BROADBAND)
    assert not said(advisories, RESOUNDS)
    assert float(result.c80[0]) < -20.0
    assert result.nonlinearity_edt is not None
    assert float(result.edt[0]) == pytest.approx(edt, rel=0.01)
    assert float(result.nonlinearity_edt[0]) == pytest.approx(nonlinearity, abs=5.0)
    assert float(result.t20[0]) == pytest.approx(1.0, rel=0.01)
    assert result.t20_valid[0]
    assert not result.edt_valid[0]


#: What the advisory of a T20 too long for its T30 says.
STEEPENS = "the decay curve falls faster further down"


@pytest.mark.parametrize(
    ("lag_s", "edt", "t20", "t30", "t20_nonlinearity"),
    [(0.3, 181.8, 2.02, 1.466, 234.0), (0.6, 726.7, 4.40, 2.542, 453.0)],
    ids=["0.3 s", "0.6 s"],
)
def test_a_click_before_a_hall_leaves_no_valid_decay_time(
    lag_s: float, edt: float, t20: float, t30: float, t20_nonlinearity: float
) -> None:
    """No time of a hall of 1 s read over the gap after a click is flagged valid.

    A click of 1 ms holds more energy than the hall that follows it, and the
    first 10 dB of either record run over the gap between them. T20 runs over it
    too and T30 less: 0.6 s apart T20 leaves over 300 permille and has no flag of
    its own, and neither the EDT of 727 s nor the T30 of 2.54 s, both of them
    valid by themselves, may stand beside it. The values are given.
    """
    hall = response(t60=1.0, seconds=2.5, dr_db=0.0, gap_ms=3.0, seed=5)[PRE:]
    record = arrival_then(1.0, hall, 0.0, lag_s, band_pass=False)
    result, advisories = analysed(record, BROADBAND)
    assert result.nonlinearity_t20 is not None
    assert result.nonlinearity_t30 is not None
    assert float(result.edt[0]) == pytest.approx(edt, rel=0.02)
    assert float(result.t20[0]) == pytest.approx(t20, rel=0.02)
    assert float(result.t30[0]) == pytest.approx(t30, rel=0.02)
    assert float(result.nonlinearity_t20[0]) == pytest.approx(t20_nonlinearity, abs=5.0)
    assert float(result.nonlinearity_t30[0]) < 300.0
    assert not flags(result).any()
    assert said(advisories, f"T20 in the broadband response .*{STEEPENS}")
    octaves, advisories = analysed(record, OCTAVES)
    wrong = np.abs(octaves.t30 - 1.0) > 0.1
    assert wrong.tolist() == [True] * 4 + [False] * 2
    assert not flags(octaves)[:, wrong].any()
    assert octaves.t20_valid.tolist() == octaves.t30_valid.tolist() == (~wrong).tolist()
    # T30 of the 1 kHz octave has its range and its line 0.3 s after the click
    # alone, and only a flag that is taken off is told.
    assert said(advisories, f"1k Hz band .*{STEEPENS}") == (lag_s < 0.5)


def test_a_hall_cut_at_its_arrival_reads_its_own_decay_after_a_click() -> None:
    """What the advisory says to do, 0.2 s after a click over a hall of 1 s.

    The octaves from 125 Hz to 1 kHz read T30 over a fifth too long, beside a T20
    longer still. One message counts them, and the record cut 5 ms before the
    hall reads the hall.
    """
    hall = response(t60=1.0, seconds=2.5, dr_db=0.0, gap_ms=3.0, seed=5)[PRE:]
    record = arrival_then(1.0, hall, 0.0, 0.2, band_pass=False)
    result, advisories = analysed(record, OCTAVES)
    long = result.t30 > 1.2
    assert long.tolist() == [True] * 4 + [False] * 2
    assert not flags(result)[1:, long].any()
    assert flags(result)[1:, ~long].all()
    assert said(advisories, f"T20 in the 125 Hz band .*{STEEPENS}")
    assert said(advisories, r"The same holds in 3 more bands\.")
    assert said(advisories, "A band that keeps its flags can hold the same")
    cut = record[PRE + round(0.195 * FS) :]
    result, advisories = analysed(cut, OCTAVES)
    assert flags(result)[1:].all()
    np.testing.assert_allclose(result.t30, 1.0, rtol=0.06)
    assert not said(advisories, STEEPENS)


def test_a_click_0_2_s_before_a_hall_leaves_wrong_broadband_times_flagged() -> None:
    """A limit that is declared: T20 1.47 s and T30 1.20 s of a hall of 1 s, both valid.

    The gap is too short to lengthen T20 past 1.25 times T30, and nothing is
    said. Both are what a plain backward integral of the record with no
    background gives, so that it is the curve that holds them, and its curvature
    of -18 % is under the -3 % that two rooms fed one by the other reach.
    """
    hall = response(t60=1.0, seconds=2.5, dr_db=0.0, gap_ms=3.0, seed=5)[PRE:]
    record = arrival_then(1.0, hall, 0.0, 0.2, band_pass=False)
    result, advisories = analysed(record, BROADBAND)
    silent = arrival_then(1.0, hall, 0.0, 0.2, band_pass=False, floor_db=-300.0)
    energy = np.cumsum(silent[PRE:][::-1] ** 2)[::-1]
    level = 10.0 * np.log10(energy / energy[0])
    plain = []
    for lower in (-25.0, -35.0):
        part = np.flatnonzero((level <= -5.0) & (level >= lower))
        plain.append(-60.0 / np.polyfit(part / FS, level[part], 1)[0])
    assert plain == pytest.approx([1.47, 1.20], abs=0.01)
    assert float(result.t20[0]) == pytest.approx(plain[0], rel=0.01)
    assert float(result.t30[0]) == pytest.approx(plain[1], rel=0.01)
    assert flags(result)[:, 0].tolist() == [False, True, True]
    assert float(result.curvature[0]) == pytest.approx(-18.0, abs=1.0)
    assert not advisories


@pytest.mark.parametrize(
    ("ms", "edt"), [(6.0, 32.5), (11.0, 339.0)], ids=["6 ms", "11 ms"]
)
def test_a_flat_direct_sound_leaves_no_valid_early_decay_in_a_low_octave(
    ms: float, edt: float
) -> None:
    """An EDT of 32 s and of 339 s at 125 Hz beside decays of 1 s, given, not valid.

    The octave rings for as long as the direct sound is held, and its T20 is that
    of the ringing, too short for the band to resolve: the EDT has no valid T20
    to be compared with.
    """
    result, _ = analysed(flat_direct_over_a_decay(ms), OCTAVES)
    assert float(result.edt[0]) == pytest.approx(edt, rel=0.02)
    assert not result.t20_valid[0]
    assert not result.edt_valid[0]


def test_a_flat_direct_sound_leaves_a_short_t20_beside_a_right_t30() -> None:
    """A limit that is declared: at 250 Hz T20 is 0.03 s and T30 0.94 s, both valid.

    The direct sound, held for 3 ms, stands 25 dB over what follows it there and
    T20 reads its fall. A T30 much longer than its T20 is what a small room does
    as well, so no flag is taken: ``curvature`` shows it.
    """
    result, _ = analysed(flat_direct_over_a_decay(3.0), OCTAVES)
    assert float(result.t20[1]) == pytest.approx(0.027, abs=2e-3)
    assert float(result.t30[1]) == pytest.approx(0.94, abs=0.01)
    assert result.t20_valid[1]
    assert result.t30_valid[1]
    assert float(result.curvature[1]) > 1000.0


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit, of a class: clicks heard through a measuring chain 30 ms "
        "apart or closer, over a background 80 dB or more under them. The "
        "octave filter rings before each click, run backwards, and over such a "
        "background that fills the octave at 1 kHz between the clicks, which "
        "are then no arrivals alone there: 32 of 240 trains of clicks every "
        "7 ms to 60 ms, held 50 ms to 300 ms, through four chains, read decay "
        "times flagged valid, none of those 60 ms apart and one over a "
        "background 60 dB down. Four clicks 15 ms apart through the 40 Hz to "
        "16 kHz band-pass, over a background 90 dB down, read broadband EDT "
        "0.78 s, flagged valid, and T20 1.29 s and T30 0.089 s, not flagged "
        "valid (952 and 710 permille)."
    ),
)
def test_clicks_through_the_chain_over_a_low_background_are_no_decay() -> None:
    x = clicks_through_the_chain(15.0, 50.0, 4, -90.0)
    result, _ = analysed(x, BROADBAND)
    assert not flags(result).any()


def test_a_long_train_through_the_chain_is_no_reverberation_of_its_first_click() -> (
    None
):
    """Clicks every 15 ms held 0.3 s: the last falls long after the first.

    Through the 40 Hz to 16 kHz band-pass, over a background 90 dB down,
    the train is one stretch of the response, whose first click is set
    aside as a direct sound. What follows reaches its maximum later than
    the 60 dB of the line it ends along after that click, and is no
    reverberation of it: the record sounds again, where it read a
    broadband early decay time of 1.97 s, T20 of 0.305 s and T30 of
    0.303 s, flagged valid.
    """
    x = clicks_through_the_chain(15.0, 300.0, 3, -90.0)
    result, advisories = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories


def held_image_response() -> np.ndarray:
    """A room of 4 orders of image sources, repeated every 3 ms for 0.3 s."""
    one = image_room(4)
    one = one[int(np.flatnonzero(one)[0]) :]
    period = round(0.003 * FS)
    return train(
        one, [(k * period / FS, 1.0) for k in range(round(0.3 * FS) // period)]
    )


@pytest.mark.parametrize(
    ("record", "values"),
    [
        ("held images", (1.98, 0.370, 0.277)),
        ("decays 40 ms", (0.392, 0.109, 0.079)),
    ],
)
def test_a_sound_held_or_repeated_that_stops_reads_no_valid_decay_time(
    record: str, values: tuple[float, float, float]
) -> None:
    """The broadband times of both records are given, and none is flagged valid.

    A response of image sources repeated every 3 ms for 0.3 s, and four decays of
    T = 40 ms that begin 20 ms apart. The curve of either falls the steeper the
    further down it is read, as that of a held sound that stops does and that of
    a decay does not: T20 is 1.34 and 1.38 times T30, and EDT over three times
    T20. The advisory names both times.
    """
    x = (
        with_floor(held_image_response(), -60.0)
        if record == "held images"
        else with_floor(held_decays(0.040, 20.0), -80.0)
    )
    result, advisories = analysed(x, BROADBAND)
    np.testing.assert_allclose(decay_times(result), values, rtol=0.01)
    assert not flags(result).any()
    assert said(advisories, f"T20 in the broadband response is .*{STEEPENS}")


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit, of a class and not of this record: a response of "
        "separate impulses repeated and stopped. Repeated every 3 ms for "
        "0.3 s over a background 60 dB down it reads T20 0.371 s and T30 "
        "0.295 s in the 250 Hz octave, 0.379 s and 0.297 s at 1 kHz, all four "
        "flagged valid: 1.25 to 1.28 times, within the scatter of the two in "
        "those bands. Its first 10 dB are a plateau at its background "
        "between the impulses, as those of a response of image sources that "
        "goes on to decay are, and no measured quantity tells the two apart "
        "without a threshold fitted to them. A sound that fills its samples "
        "reads as the steady sound it is."
    ),
)
def test_a_held_image_source_response_reads_no_valid_time_in_any_octave() -> None:
    x = with_floor(held_image_response(), -60.0)
    result, _ = analysed(x, OCTAVES)
    assert not flags(result).any()


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit, of a class and not of these records: decays of T = 15 "
        "to 40 ms, 20 to 50 ms apart. Less than one 10 ms window of "
        "background separates them, so they read as one decay, or as a decay "
        "that stops, and in an octave the scatter of times so short is wider "
        "than what the second holds under the first. Four of T = 40 ms, "
        "20 ms apart, over a background 80 dB down read a valid T20 of 0.10 s "
        "to 0.21 s in the six octaves. Those of T = 20 ms, 30 ms apart, over "
        "one 60 dB down read a valid EDT of 0.40 s to 0.67 s in three, beside "
        "no valid T20."
    ),
)
@pytest.mark.parametrize(
    ("t60", "gap_ms", "floor_db"), [(0.040, 20.0, -80.0), (0.020, 30.0, -60.0)]
)
def test_decays_closer_than_a_window_read_no_valid_time_in_any_octave(
    t60: float, gap_ms: float, floor_db: float
) -> None:
    x = with_floor(held_decays(t60, gap_ms), floor_db)
    result, _ = analysed(x, OCTAVES)
    assert not flags(result).any()


def weak_then_slow(lag_s: float) -> np.ndarray:
    """8 orders of image sources, then a decay of T = 1 s 15 dB over their peak."""
    one = image_room(8)
    one = one[int(np.flatnonzero(one)[0]) :]
    slow = slow_decay()
    peak = float(np.max(np.abs(one))) * 10.0**0.75
    seconds = lag_s + 3.4
    return train(one, [(0.0, 1.0)], seconds) + train(
        slow / np.max(np.abs(slow)) * peak, [(lag_s, 1.0)], seconds
    )


def test_a_weak_response_past_the_time_of_a_slower_sound_sounds_again() -> None:
    """1.2 s before a decay of T = 1 s the weak response is an earlier sound."""
    x = with_floor(weak_then_slow(1.2), -50.0)
    result, advisories = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories


def through_resonances(
    x: np.ndarray, quality: float, *centres: float, fs: float = FS
) -> np.ndarray:
    """``x`` through a chain that rings at each of ``centres``, one after another.

    At each, half of what comes in plus what a peak filter of ``quality``
    passes of it, as a loudspeaker or a microphone that rings there gives it.
    """
    for centre in centres:
        b, a = signal.iirpeak(centre, quality, fs=fs)
        x = 0.5 * x + signal.lfilter(b, a, x)
    return x


def hall_through(
    gap_ms: float, quality: float, *centres: float, draw: int = 10
) -> np.ndarray:
    """A hall of T = 1 s heard through resonances, over a background 80 dB down.

    Its reverberation holds the energy of its direct sound; ``draw`` seeds the
    noise of the background.
    """
    y = response(t60=1.0, seconds=2.5, dr_db=0.0, gap_ms=gap_ms, seed=round(gap_ms))
    return with_floor(through_resonances(y, quality, *centres), -80.0, seed=draw)


def ring_time(quality: float, centre: float) -> float:
    """Seconds in which a resonance rings 60 dB down."""
    return A60 * quality / (centre * math.pi)


@pytest.mark.parametrize("gap_ms", [80.0, 150.0])
@pytest.mark.parametrize(
    ("quality", "centres"),
    [
        (12.0, (1000.0,)),
        (24.0, (1000.0,)),
        (12.0, (1000.0, 2000.0)),
        (12.0, (1000.0, 4000.0)),
    ],
)
def test_a_hall_heard_through_a_resonance_at_1_khz_reads_its_decay_time(
    quality: float, centres: tuple[float, ...], gap_ms: float
) -> None:
    """What a chain rings inside the octave at 1 kHz is no decay before the hall's.

    A resonance of Q = 12 at 1 kHz rings 60 dB down in 26 ms, and one of
    Q = 24 in 53 ms: the direct sound is no arrival in that octave, and it
    is one in those at 500 Hz, 2 kHz and 4 kHz. So it is with a second
    resonance, at 2 kHz or 4 kHz, that rings no longer than the window and a
    third. The hall reads the T = 1 s it was made with, as it does heard
    through no resonance, whatever the draw of the background: what the skirt of
    the resonance leaves in the octaves beside it is about what the noise there
    scatters, and must not decide.
    """
    assert ring_time(12.0, 1000.0) == pytest.approx(0.0264, abs=0.0001)
    assert ring_time(24.0, 1000.0) == pytest.approx(0.0528, abs=0.0001)
    assert ring_time(12.0, 2000.0) == pytest.approx(0.0132, abs=0.0001)
    for draw in range(1, 11):
        x = hall_through(gap_ms, quality, *centres, draw=draw)
        result, advisories = analysed(x, BROADBAND)
        assert not said(advisories, RESOUNDS), (draw, advisories)
        assert result.t20_valid[0]
        assert result.t30_valid[0]
        assert float(result.t20[0]) == pytest.approx(1.0, abs=0.02)
        assert float(result.t30[0]) == pytest.approx(1.0, abs=0.02)


@pytest.mark.parametrize("quality", [12.0, 24.0])
def test_a_hall_heard_through_a_resonance_keeps_the_energy_of_its_reverberation(
    quality: float,
) -> None:
    """G, C80, D50 and Ts of the hall count the sound after its direct sound.

    The reverberation holds as much energy as the direct sound and starts 80 ms
    after it. Against the direct sound alone, heard through the same resonance,
    G is 10 lg 2 = 3.01 dB; the first 80 ms hold half of the energy, C80 0 dB
    and D50 0.5, for the reverberation starts past the first 50 ms too; and the
    centre time of exp(-2 a t), a = 3 ln 10 / T, is 1/(2 a) = 72.4 ms after it
    starts, so that Ts = (80 + 72.4)/2 = 76.2 ms. Read as a decay of its own, the
    direct sound gave G 0.00 dB with no warning, Ts 0.04 ms, and no C80 nor D50.
    """
    x = hall_through(80.0, quality, 1000.0)
    direct = np.zeros(round(0.5 * FS))
    direct[PRE] = 1.0
    reference = through_resonances(direct, quality, 1000.0)
    given = room.sound_strength(x, reference, FS, limits=None)
    assert float(given.strength[0]) == pytest.approx(10.0 * math.log10(2.0), abs=0.05)
    result, _ = analysed(x, BROADBAND)
    assert float(result.c80[0]) == pytest.approx(0.0, abs=0.05)
    assert float(result.d50[0]) == pytest.approx(0.5, abs=0.005)
    assert float(result.ts[0]) == pytest.approx(0.5 * (0.080 + 0.5 / A60), abs=0.001)


def reads_as_one_response(x: np.ndarray) -> bool:
    """Whether a record of two sounds reads a decay time, and says nothing of them."""
    result, advisories = analysed(x, BROADBAND)
    given = bool(np.any(np.isfinite(decay_times(result))))
    assert given != bool(said(advisories, RESOUNDS)), advisories
    return given


#: Edges of the third of an octave at 1 kHz, in Hz.
THIRD_AT_1_KHZ = (1000.0 / 2.0 ** (1.0 / 6.0), 1000.0 * 2.0 ** (1.0 / 6.0))


@pytest.mark.parametrize(
    ("band", "at_most"),
    [
        (250.0, 5),
        ((1000.0 / math.sqrt(2.0), 1000.0 * math.sqrt(2.0)), 0),
        ((1600.0 / 2.0 ** (1.0 / 6.0), 1600.0 * 2.0 ** (1.0 / 6.0)), 0),
        (THIRD_AT_1_KHZ, 0),
    ],
    ids=[
        "under 250 Hz",
        "in the octave at 1 kHz",
        "in a third at 1.6 kHz",
        "in a third at 1 kHz",
    ],
)
def test_a_reverberation_in_a_few_octaves_is_not_what_a_resonance_rings(
    band: float | tuple[float, float], at_most: int
) -> None:
    """A room that decays in part of the spectrum is still a sound of its own.

    A reverberation under 250 Hz reaches the octave at 1 kHz with its skirt
    and stays out of those at 2 kHz and 4 kHz: only the octave at 500 Hz
    tells it from what a resonance rings. One in the octave at 1 kHz alone
    reaches the two octaves beside it with its skirts, and in the thirds of
    an octave at 1 kHz and 1.6 kHz one of 0.2 s or more falls slower at
    1 kHz than a resonance of Q = 24 rings. What follows any of them is a
    later sound, but where the background covers the skirts: 5 of 18 under
    250 Hz, and none of the others.
    """
    read = [
        reads_as_one_response(reverberation_in_a_band(band, t60, dr_db, floor_db))
        for t60 in (0.2, 0.3, 0.5)
        for dr_db in (0.0, 10.0, 20.0)
        for floor_db in (-70.0, -80.0)
    ]
    assert sum(read) <= at_most


@pytest.mark.parametrize(
    ("t60", "dr_db", "floor_db"),
    [(0.3, 10.0, -60.0), (0.12, 10.0, -60.0), (0.1, 20.0, -70.0)],
)
def test_a_reverberation_in_the_third_of_an_octave_at_1_khz_is_no_resonance(
    t60: float, dr_db: float, floor_db: float
) -> None:
    """What falls slower than a resonance of Q = 24 at 1 kHz is a sound of its own.

    A direct sound, a reverberation in that third and, 0.3 s after it has
    fallen 60 dB, a decay of T = 1 s as loud as the direct sound, over a
    background that covers the skirts of the reverberation in the octaves
    beside it. A resonance of Q = 24 falls 60 dB in 53 ms there, and one of
    Q = 48, for which the last of them would pass, in 106 ms.
    """
    assert not reads_as_one_response(
        reverberation_in_a_band(THIRD_AT_1_KHZ, t60, dr_db, floor_db)
    )


@pytest.mark.parametrize("floor_db", [-70.0, -80.0])
def test_a_short_reverberation_reaches_the_octave_at_2_khz(floor_db: float) -> None:
    """In the third at 1.6 kHz, T = 0.05 s falls as fast as a resonance of Q = 24.

    What it holds of the octave at 1 kHz is as short as what a resonance rings
    there, and the ones at 500 Hz and 4 kHz are too far for its skirts: the
    octave at 2 kHz alone tells it from an arrival.
    """
    third = (1600.0 / 2.0 ** (1.0 / 6.0), 1600.0 * 2.0 ** (1.0 / 6.0))
    assert not reads_as_one_response(
        reverberation_in_a_band(third, 0.05, 20.0, floor_db)
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit: a reverberation in one third of an octave around 1 kHz that "
        "falls as fast as a resonance of Q = 24 does, 60 dB in 53 ms, is what that "
        "resonance rings where the background covers its skirts in the octaves "
        "beside it, and a decay that follows it is read as the reverberation of "
        "the whole. One of T = 0.05 s with a hundredth of the energy of its direct "
        "sound, 0.3 s before a decay of T = 1 s, over a background 70 dB down, "
        "reads broadband T20 1.00 s, flagged valid."
    ),
)
def test_a_reverberation_as_fast_as_a_resonance_is_told_from_it() -> None:
    assert not reads_as_one_response(
        reverberation_in_a_band(THIRD_AT_1_KHZ, 0.05, 20.0, -70.0)
    )


def test_uneven_clicks_through_a_resonance_read_no_decay_time() -> None:
    """Arrivals that each ring at 1 kHz are a train, not a decay.

    Clicks of uneven height every 30 ms for 0.1 s: heard through a resonance
    of Q = 12 the record holds nothing but arrivals and what each rings, and
    an EDT of 0.87 s through them is no time of a room.
    """
    clicks = train(uneven_clicks(30.0, 0.1), [(0.0, 1.0)])
    x = with_floor(through_resonances(clicks, 12.0, 1000.0), -80.0)
    result, _ = analysed(x, BROADBAND)
    assert np.all(np.isnan(decay_times(result)))


def test_a_record_without_the_octave_at_4_khz_does_not_tell_a_resonance() -> None:
    """Under 11.25 kHz the octave at 4 kHz is not there to ask.

    Its upper edge, 5623 Hz, lies over half the sample rate. A hall sampled
    at 11025 Hz and heard through a resonance of Q = 12 at 1 kHz sounds
    again after its direct sound; through none it reads its T = 1 s.
    """
    fs = 11025.0
    start = round(0.080 * fs)
    fall = np.exp(-A60 * np.arange(round(2.0 * fs)) / fs)
    power = 1.0 - math.exp(-2.0 * A60 / fs)
    pre = round(0.05 * fs)
    y = np.concatenate(
        [np.zeros(pre), [1.0], np.zeros(start - 1), white(fall.size, power, 4) * fall]
    )
    plain, _ = analysed(with_floor(y, -80.0, seed=10), BROADBAND, fs)
    assert float(plain.t20[0]) == pytest.approx(1.0, abs=0.03)
    rung_at_1_khz = through_resonances(y, 12.0, 1000.0, fs=fs)
    result, advisories = analysed(
        with_floor(rung_at_1_khz, -80.0, seed=10), BROADBAND, fs
    )
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories


def test_a_hall_heard_through_a_damped_resonance_reads_its_decay_time() -> None:
    """A resonance of Q = 3 at 1 kHz rings 60 dB down in 6.6 ms, inside the window."""
    assert ring_time(3.0, 1000.0) == pytest.approx(0.0066, abs=0.0001)
    for gap_ms in (80.0, 150.0):
        result, advisories = analysed(hall_through(gap_ms, 3.0, 1000.0), BROADBAND)
        assert not said(advisories, RESOUNDS), advisories
        assert float(result.t20[0]) == pytest.approx(1.0, abs=0.02)


def sweep_phase(seconds: float, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """An exponential sweep from 20 Hz to 20 kHz, faded over 50 ms, and its envelope."""
    t = np.arange(round(seconds * fs)) / fs
    rate = seconds / math.log(1000.0)
    envelope = np.minimum(1.0, np.minimum(t / 0.05, (seconds - t) / 0.05))
    sweep = envelope * np.sin(2.0 * np.pi * 20.0 * rate * (np.exp(t / rate) - 1.0))
    return sweep, envelope


def distorted(distortion_db: float, seconds: float) -> np.ndarray:
    """That sweep as a loudspeaker plays it, with its second and third harmonics.

    The second is ``distortion_db`` under the sweep and the third 6 dB lower. They
    are computed at four times the sample rate: what an interface records of a
    loudspeaker holds no harmonic over half its rate, and one computed at that
    rate folds back into the range of the sweep instead.
    """
    sweep, envelope = sweep_phase(seconds, 4.0 * FS)
    second = 2.0 * 10.0 ** (distortion_db / 20.0)
    third = 4.0 * 10.0 ** ((distortion_db - 6.0) / 20.0)
    played = sweep + second * (sweep**2 - 0.5 * envelope**2) + third * sweep**3
    return np.asarray(signal.resample_poly(played, 1, 4, window=("kaiser", 14.0)))


def swept(h: np.ndarray, distortion_db: float, seconds: float = 4.0) -> np.ndarray:
    """The response ``h`` as an exponential sweep that distorts measures it.

    The sweep of :func:`distorted`, heard through ``h`` and deconvolved with the
    inverse sweep: each harmonic leaves a copy of the response ahead of it, the
    second ``seconds`` ln(2)/ln(1000) before it, whose tail runs on under the
    direct sound.
    """
    sweep, _ = sweep_phase(seconds, FS)
    rate = seconds / math.log(1000.0)
    inverse = sweep[::-1] * np.exp(-np.arange(sweep.size) / FS / rate)
    ir = signal.fftconvolve(
        signal.fftconvolve(distorted(distortion_db, seconds), h), inverse
    )
    peak = int(np.argmax(np.abs(ir)))
    lead = round((rate * math.log(4.0) + 0.1) * FS)
    return np.asarray(ir[max(0, peak - lead) : peak + h.size])


def gap_then_hall() -> np.ndarray:
    """A hall of T = 1 s from its direct sound on, with 200 ms after it."""
    return response(t60=1.0, seconds=2.15, dr_db=0.0, gap_ms=200.0, seed=95)[PRE:]


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit: what the harmonic distortion of a sweep leaves in the "
        "gap after the direct sound. A hall of T = 1 s with 200 ms after its "
        "direct sound, measured with a sweep of 4 s whose second harmonic "
        "lies 30 dB under it, over a background 90 dB down: the tail of the "
        "copy the harmonic leaves fills the gap 9 dB to 14 dB over the "
        "background, the direct sound, the gap and the reverberation are one "
        "stretch that offers a flat line, and the record reads as a decay that "
        "stops: T30 is withheld. The early decay time and T20 are read. A sweep "
        "of 8 s or more puts the copy further ahead and reads T30, and so does "
        "impulse_response with the sweep of 4 s where the recording starts with it."
    ),
)
def test_a_hall_measured_with_a_sweep_that_distorts_reads_its_t30() -> None:
    measured = np.concatenate([np.zeros(PRE), swept(gap_then_hall(), -30.0)])
    result, _ = analysed(with_floor(measured, -90.0, seed=12), BROADBAND)
    assert float(result.t20[0]) == pytest.approx(1.0, abs=0.02)
    assert bool(result.t30_valid[0])
    assert float(result.t30[0]) == pytest.approx(1.006, abs=0.02)


def plain_t30(ir: np.ndarray) -> float:
    """T30 of the backward integral of a response with no background, from its peak."""
    energy = np.cumsum(ir[int(np.argmax(np.abs(ir))) :][::-1] ** 2)[::-1]
    level = 10.0 * np.log10(energy / energy[0])
    part = np.flatnonzero((level <= -5.0) & (level >= -35.0))
    return float(-60.0 / np.polyfit(part / FS, level[part], 1)[0])


@pytest.mark.parametrize("distortion_db", [-20.0, -30.0])
def test_a_longer_sweep_that_distorts_reads_the_t30_of_the_hall(
    distortion_db: float,
) -> None:
    """The same hall with a sweep of 12 s: the copy lies 1.2 s ahead, not 0.4 s.

    The T of the copy is that of the hall, 1 s, so its tail is 48 dB lower under
    the direct sound than with 4 s. The plain backward integral of the hall itself
    gives the T30 to read, 1.006 s.
    """
    hall = gap_then_hall()
    own = plain_t30(hall)
    assert own == pytest.approx(1.006, abs=0.002)
    measured = np.concatenate([np.zeros(PRE), swept(hall, distortion_db, 12.0)])
    result, _ = analysed(with_floor(measured, -90.0, seed=12), BROADBAND)
    assert result.t20_valid[0]
    assert result.t30_valid[0]
    assert float(result.t20[0]) == pytest.approx(1.0, abs=0.01)
    assert float(result.t30[0]) == pytest.approx(own, abs=0.01)


@pytest.mark.parametrize(
    ("seconds", "before_s"),
    [
        (4.0, 0.0),
        pytest.param(
            4.0,
            0.5,
            marks=pytest.mark.xfail(
                strict=True,
                reason=(
                    "Known limit: a recording that starts 0.5 s before a sweep of "
                    "4 s holds the copy the second harmonic leaves 0.4 s ahead of "
                    "the response, whose tail fills the gap after the direct sound, "
                    "and no T30 is read. T20 is, and nothing is said."
                ),
            ),
        ),
        (8.0, 0.5),
        (12.0, 0.5),
    ],
)
def test_a_sweep_that_distorts_deconvolved_by_the_library_reads_its_t30(
    seconds: float, before_s: float
) -> None:
    """The same take by ``impulse_response``, on a recording that starts before it.

    What a sweep that rises in frequency plays too early comes back ahead of the
    direct sound, and the function leaves out what comes back before the first
    sample of the recording (ISO 18233:2006, B.5): the copies, where the recording
    starts with the sweep. One that starts half a second before it holds that of a
    sweep of 4 s, and not those of one of 8 s, 0.8 s ahead. The noise of the
    recording lies 50 dB under the sweep in it.
    """
    hall = gap_then_hall()
    played = distorted(-30.0, seconds)
    heard = signal.fftconvolve(
        np.concatenate([np.zeros(round(before_s * FS)), played]),
        np.concatenate([hall, np.zeros(FS // 2)]),
    )
    power = float(np.mean(played**2)) * float(np.sum(hall**2)) * 1e-5
    recorded = heard + white(heard.size, power, 12)
    response_read = room.impulse_response(recorded, sweep_phase(seconds, FS)[0], FS)
    result, _ = analysed(response_read, BROADBAND)
    assert result.t30_valid[0]
    assert float(result.t30[0]) == pytest.approx(plain_t30(hall), abs=0.01)


def click_ring_burst(low: float, order: int, later_db: float) -> np.ndarray:
    """A click of 1 ms through an interface, then the 30 ms burst 0.3 s later.

    Over a background 90 dB under the click, which what the high-pass
    filter rings after the click has not met when the burst starts.
    """
    shape = np.hanning(48)
    click = shape / math.sqrt(float(np.sum(shape * shape)))
    peak = float(np.max(click)) * 10.0 ** (later_db / 20.0)
    burst = noise_burst(30.0)
    x = train(click, [(0.0, 1.0)], 1.5) + train(
        burst / np.max(np.abs(burst)) * peak, [(0.3, 1.0)], 1.5
    )
    y = through_an_interface(x, low, order)
    return y + white(y.size, float(np.max(click)) ** 2 * 1e-9, 14)


@pytest.mark.parametrize(("low", "order"), [(5.0, 2), (20.0, 8)])
@pytest.mark.parametrize("later_db", [0.0, 15.0])
def test_a_burst_before_the_ring_of_a_click_has_met_the_background_sounds_again(
    low: float, order: int, later_db: float
) -> None:
    """A burst 0.3 s after a click lies in one stretch with what the click rings.

    The high-pass filter of an interface, of the second order at 5 Hz or
    the eighth at 20 Hz, rings 60 dB down in 0.31 s and 0.28 s, and over a
    background 90 dB under the click the ring has not met it when the
    burst starts: the click, its ring and the burst are one stretch of the
    response, divided where it rises. The click is set aside as a direct
    sound, and the burst, which falls 60 dB in 42 ms, reaches its maximum
    0.3 s after it: it is no reverberation of the click, and the record
    sounds again. It read a broadband early decay time of 28 s to 42 s and
    T20 of 0.042 s to 0.044 s, flagged valid, as 4.1.0 did.
    """
    x = click_ring_burst(low, order, later_db)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


def response_then_burst_before_the_floor(later_db: float) -> np.ndarray:
    """A response of T = 0.6 s, then the 30 ms burst 0.1 s after it has fallen 60 dB.

    The burst as loud as the direct sound or ``later_db`` over it, over a
    background 90 dB under the direct sound, which the response has not
    met when the burst starts.
    """
    first = response(t60=0.6, seconds=PRE / FS + 0.72, dr_db=0.0, gap_ms=3.0, seed=61)
    burst = noise_burst(30.0)
    seconds = PRE / FS + 1.33
    x = train(first[PRE:], [(0.0, 1.0)], seconds) + train(
        burst / np.max(np.abs(burst)) * 10.0 ** (later_db / 20.0),
        [(0.7, 1.0)],
        seconds,
    )
    return x + white(x.size, 1e-9, 19)


@pytest.mark.parametrize("later_db", [0.0, 10.0])
def test_a_burst_before_a_response_has_met_the_background_sounds_again(
    later_db: float,
) -> None:
    """A burst 0.7 s after a direct sound is no reverberation of that response.

    The response falls 60 dB in 0.6 s and, over a background 90 dB down,
    has not met it 0.1 s later, when the burst starts: one stretch of the
    broadband response holds both, and its maximum is the burst's. What
    the stretch holds before it rises is an earlier stretch of the burst,
    which falls 60 dB in 42 ms and reaches its maximum 0.7 s after the
    direct sound: the record sounds again. It read as a decay that stops,
    with a broadband early decay time of 135 s and 145 s and T20 of
    0.042 s, flagged valid; 4.1.0 read 135 s and 146 s, and that T20.
    """
    x = response_then_burst_before_the_floor(later_db)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert np.all(np.isnan(decay_times(result)))
        assert said(advisories, RESOUNDS), advisories


def fast_then_slow(later_db: float) -> np.ndarray:
    """T = 0.15 s with its direct sound 10 dB over its tail, then T = 1 s at 0.5 s."""
    first = response(t60=0.15, seconds=4.0, dr_db=10.0, gap_ms=5.0, seed=9)
    t = np.arange(round(2.5 * FS)) / FS
    slow = white(t.size, 1.0, 34) * np.exp(-A60 * t / 1.0)
    peak = float(np.max(np.abs(first[PRE + 300 :]))) * 10.0 ** (later_db / 20.0)
    later = train(slow / np.max(np.abs(slow)) * peak, [(0.5, 1.0)], seconds=4.0)
    return with_floor(first + later, -80.0)


@pytest.mark.parametrize("later_db", [10.0, -10.0])
def test_a_fast_response_before_a_slower_sound_reads_no_decay_time(
    later_db: float,
) -> None:
    """T = 0.15 s with a strong direct sound, then T = 1 s: no decay time.

    While a direct sound was told by the rate of its line, twice that of
    the decay after it, this response was the direct sound of the slower
    decay: with that decay 10 dB louder the record read broadband EDT 7.6 s,
    T20 1.00 s and T30 1.01 s, flagged valid, and with it 10 dB weaker EDT
    0.61 s and T20 5.5 s.
    """
    result, advisories = analysed(fast_then_slow(later_db), BROADBAND)
    assert np.all(np.isnan(decay_times(result)))
    assert said(advisories, RESOUNDS), advisories


# ---------------------------------------------------------------------------
# What a measured record holds after its decay
# ---------------------------------------------------------------------------


def faded(x: np.ndarray, fraction: float) -> np.ndarray:
    """``x`` with its last ``fraction`` faded out by a half cosine."""
    n = round(fraction * x.size)
    y = x.copy()
    y[-n:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(n) / n))
    return y


def test_a_decay_faded_out_at_its_end_keeps_its_decay_times() -> None:
    """T = 1 s 90 dB over its floor, its last 30 % faded out, reads T = 1 s.

    The fade takes the band under its line where the record ends, and no
    tail C is added there (5.3.3). The truncation level is then the level
    of the tail that is not added, the decay the record lacks after its
    end; it was ``+inf``, and every T20 and T30 was NaN, as in 12 of the 24
    octave values of a measured warehouse and in every T20 and T30 of a
    measured studio that ends in a cut to digital silence.

    The decay meets its floor 1.5 s after the direct sound and the fade
    takes the record 10 dB and more under it: the record ends under the
    background its decay met, and is read up to 1.875 s after its direct
    sound, where that fall starts (ISO 3382-1:2009, 4.2.2.3). Each band is
    then truncated 60 dB to 63 dB under its start, where it was truncated
    80 dB to 83 dB down inside the fade, and its T30 moves by 0.4 % at most
    (broadband 1.001 s to 0.997 s).
    """
    x = faded(with_floor(response(t60=1.0, seconds=2.55), -90.0), 0.3)
    for analysis in (OCTAVES, BROADBAND):
        result, advisories = analysed(x, analysis)
        assert len(advisories) == 1, advisories
        found = EDITED.search(advisories[0])
        assert found is not None, advisories
        assert float(found.group(1)) == pytest.approx(1.875, abs=0.001)
        assert np.all(np.atleast_1d(result.truncation_level) > -64.0)
        for field in ("t20", "t30"):
            assert np.all(np.atleast_1d(getattr(result, f"{field}_valid")))
            np.testing.assert_allclose(getattr(result, field), 1.0, rtol=0.11)
    result, _ = analysed(x, BROADBAND)
    assert float(result.t20[0]) == pytest.approx(1.0, rel=0.01)
    assert float(result.t30[0]) == pytest.approx(1.0, rel=0.01)


def led(seed: int) -> np.ndarray:
    """A record that starts 3 ms before its direct sound, with sound in them.

    The sound before it stands 20 dB under the direct sound, which stands
    20 dB over the energy of a tail of T = 0.5 s, over a floor 80 dB down.
    """
    n = round(1.5 * FS)
    lead = round(0.003 * FS)
    x = np.zeros(n)
    x[:lead] = white(lead, 4.0 * 0.01, seed)
    x[lead] = 2.0
    t = np.arange(n - lead - 48) / FS
    power = 4.0 * 0.01 * (1.0 - math.exp(-2.0 * A60 / 0.5 / FS))
    x[lead + 48 :] = white(t.size, power, seed + 100) * np.exp(-A60 * t / 0.5)
    return with_floor(x, -80.0, seed=seed + 200)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_sound_a_few_milliseconds_before_the_direct_sound_is_no_steady_sound(
    seed: int,
) -> None:
    """The curve of a direct sound led by 3 ms of sound falls within the window.

    The curve keeps its level over the 3 ms, as that of a steady sound
    does, and then falls 10 dB with the direct sound: an arrival and what
    leads it, which the 10 ms window does not resolve. It read as a steady
    sound that stops, and every decay time was NaN, in 7 measured rooms of
    the MIT survey whose records start a few milliseconds before the
    direct sound.
    """
    result, advisories = analysed(led(seed), BROADBAND)
    assert not said(advisories, STEADY), advisories
    assert bool(result.t20_valid[0] and result.t30_valid[0])
    assert float(result.t30[0]) == pytest.approx(0.5, rel=0.06)


def treble_sounds_again(later_db: float) -> np.ndarray:
    """T = 1.5 s, then 3 kHz to 6 kHz of noise ``later_db`` from 2.5 s on.

    Under a low-passed background 55 dB down, which the broadband response
    meets first: the later sound stands over the background of the octaves
    it is in, and under the broadband one.
    """
    x = response(t60=1.5, seconds=5.0, dr_db=-10.0)
    peak = float(np.max(x * x))
    low = signal.sosfilt(
        signal.butter(4, 300.0, "lowpass", fs=FS, output="sos"), white(x.size, 1.0, 11)
    )
    x = x + low * math.sqrt(peak * 10.0**-5.5) / np.std(low)
    x = x + white(x.size, peak * 10.0**-9.5, 12)
    band = signal.sosfilt(
        signal.butter(4, [3000.0, 6000.0], "bandpass", fs=FS, output="sos"),
        white(x.size, 1.0, 13),
    )
    band *= math.sqrt(float(np.max(x * x)) * 10.0 ** (later_db / 10.0)) / np.std(band)
    band[: round(2.5 * FS)] = 0.0
    return x + band


@pytest.mark.parametrize("later_db", [-50.0, -40.0])
def test_a_band_that_sounds_again_after_its_decay_reads_the_decay(
    later_db: float,
) -> None:
    """The 5.3.3 line of a band ends where its decay meets its background.

    A sound that rises 10 dB over the background of a band for longer than
    its window, once the decay of the record has met its own noise, is no
    part of the decay of the band. The line passed through it: in a
    measured chapel T30 read 15 s at 4 kHz and 20 s at 5 kHz, flagged
    valid, where its authors read 2.0 s and 1.6 s. Here the octaves at
    1 kHz and 2 kHz read T = 1.5 s.
    """
    result, _ = analysed(treble_sounds_again(later_db), OCTAVES)
    for band in (3, 4):
        for field in ("t20", "t30"):
            assert bool(getattr(result, f"{field}_valid")[band])
            assert float(getattr(result, field)[band]) == pytest.approx(1.5, rel=0.05)


@pytest.mark.parametrize("later_db", [-50.0, -40.0])
def test_the_onset_the_analysis_finds_given_changes_nothing(later_db: float) -> None:
    """A record read from the start of its direct sound, given or found.

    The noise before that start is the background its decay meets, whoever
    says where it starts. Read from a start its authors gave with no
    background, a gallery position of a chapel ran its lines at 500 Hz and
    630 Hz through a sound that rose after their decay: T20 at 630 Hz read
    4.79 s and T30 at 500 Hz and 630 Hz none, where its authors read
    4.44 s, 4.48 s and 4.45 s; with the noise before that start, 4.52 s,
    4.61 s and 4.67 s.
    """
    x = treble_sounds_again(later_db)
    found = _decay.broadband_onset(x, FS)
    assert math.isfinite(found.snr)
    result, _ = analysed(x, OCTAVES)
    given, _ = analysed(x, OCTAVES, onset_time_s=found.index / FS)
    assert_same(given, result)


def band_sounds_at_the_end(later_db: float) -> np.ndarray:
    """T = 1 s, a burst at 3 s, and 0.5 s of the 1 kHz octave from 4.4 s on.

    Over a low-passed background 80 dB under the direct sound, which the
    burst stands 15 dB over and the sound in the 1 kHz octave does not: it
    holds ``later_db`` of the energy of the record, and the last tenth of
    that octave.
    """
    x = response(seconds=5.0)
    total = float(np.sum(x * x))
    low = signal.sosfilt(
        signal.butter(4, 200.0, "lowpass", fs=FS, output="sos"), white(x.size, 1.0, 21)
    )
    x = x + low * math.sqrt(10.0**-8.0) / np.std(low) + white(x.size, 1e-11, 22)
    start = 3 * FS
    x[start : start + FS // 10] += white(FS // 10, 10.0**-6.5, 23)
    band = signal.sosfilt(
        signal.butter(4, [800.0, 1250.0], "bandpass", fs=FS, output="sos"),
        white(x.size, 1.0, 24),
    )
    band[: round(4.4 * FS)] = 0.0
    band[round(4.9 * FS) :] = 0.0
    band *= math.sqrt(total * 10.0 ** (later_db / 10.0) / float(np.sum(band * band)))
    return x + band


@pytest.mark.parametrize("later_db", [-45.0, -40.0])
def test_a_band_keeps_clear_of_what_it_holds_after_the_record_sounds_again(
    later_db: float,
) -> None:
    """The 1 kHz octave meets its background before the record sounds again.

    The burst makes the record sound again, and no decay time is read
    within 10 dB of the energy of the later sounds. The 1 kHz octave meets
    its background before the burst, so it has its own t1 of
    ISO 3382-1:2009, 5.3.3, and is integrated up to it: what follows t1
    enters neither its integral nor its clarity. Its decay times still keep
    10 dB clear of the energy it holds of the record's later sounds, and
    the share of the burst at 3 s in that octave lies 35 dB to 36 dB under
    its start, whatever the sound at 4.4 s holds: its T20 reads the decay
    and its T30 is withheld. With
    the background under its last tenth taken for its noise, that sound
    held the curve of the octave 25 dB to 30 dB under its start: 4.1.0 read
    T30 12.4 s to 12.8 s in octaves from 500 Hz to 4 kHz, flagged valid, and
    a reading that kept clear of the later sounds the broadband response
    holds, and of no other, the 1 kHz octave T20 1.13 s and 26.7 s.
    """
    result, advisories = analysed(band_sounds_at_the_end(later_db), OCTAVES)
    assert said(advisories, RESOUNDS), advisories
    assert result.t20_valid[3]
    np.testing.assert_allclose(result.t20[3], 1.0, rtol=0.11)
    assert not result.t30_valid[3]
    assert math.isnan(result.t30[3])
    assert -36.0 < float(result.truncation_level[3]) < -35.0
    valid = np.concatenate((result.t20[result.t20_valid], result.t30[result.t30_valid]))
    np.testing.assert_allclose(valid, 1.0, rtol=0.11)


#: The 1 kHz octave the decays of two slopes below are read in.
OCTAVE_1K = signal.butter(4, [710.0, 1420.0], "bandpass", fs=FS, output="sos")


def bent_decay(
    *, draw: int = 0, bend_db: float = -25.0, slower: float = 4.0
) -> np.ndarray:
    """A decay of two slopes in a record of 6 s, with no background.

    The tail falls at T = 1 s and, from ``bend_db`` down, ``slower`` times as
    slowly. ``draw`` draws its noise again.
    """
    x = np.zeros(6 * FS)
    x[PRE] = 1.0
    start = PRE + round(0.010 * FS)
    t = np.arange(x.size - start) / FS
    bent = np.exp(-2.0 * A60 * t)
    bent += 10.0 ** (bend_db / 10.0) * np.exp(-2.0 * A60 * t / slower)
    x[start:] = white(t.size, tail_power(), 7 * draw + 1) * np.sqrt(bent)
    return x


def bent_decay_then_two_sounds(
    later_db: float,
    sounds_at: tuple[float, ...] = (4.6, 5.6),
    *,
    draw: int = 0,
    bend_db: float = -25.0,
    slower: float = 4.0,
) -> tuple[np.ndarray, np.ndarray]:
    """A decay of two slopes, then a sound before its last tenth and one inside it.

    :func:`bent_decay` over a floor 110 dB down. Bursts of white noise of
    50 ms, ``sounds_at`` seconds after the direct sound, hold together
    ``later_db`` of the energy of the 1 kHz octave.

    :return: The record, and the same record without the sounds.
    """
    x = bent_decay(draw=draw, bend_db=bend_db, slower=slower)
    x = x + white(6 * FS, 1e-11, 22 + draw)
    later = white(x.size, 1.0, 100 * draw + 24)
    kept = np.zeros(x.size, dtype=bool)
    for at in sounds_at:
        begins = PRE + round(at * FS)
        kept[begins : begins + round(0.05 * FS)] = True
    later[~kept] = 0.0
    total, held = (float(np.sum(signal.sosfilt(OCTAVE_1K, y) ** 2)) for y in (x, later))
    return x + later * math.sqrt(total * 10.0 ** (later_db / 10.0) / held), x


def bent_decay_over_steady_noise(
    later_db: float, *, draw: int = 0, bend_db: float = -25.0, slower: float = 4.0
) -> np.ndarray:
    """:func:`bent_decay` over a steady white noise, as strong as one later sound.

    The noise puts in the last tenth of the record, in the 1 kHz octave, the
    energy a sound in that tenth holding ``later_db`` of the octave puts
    there (:func:`bent_decay_then_two_sounds` with one sound at 5.6 s).
    """
    x = bent_decay(draw=draw, bend_db=bend_db, slower=slower)
    noise = white(x.size, 1.0, 100 * draw + 23)
    tenth = slice(x.size - round(0.1 * x.size), x.size)
    in_band = float(np.mean(signal.sosfilt(OCTAVE_1K, noise)[tenth] ** 2))
    total = float(np.sum(signal.sosfilt(OCTAVE_1K, x) ** 2))
    power = total * 10.0 ** (later_db / 10.0) / (0.1 * x.size)
    return x + noise * math.sqrt(power / in_band)


OCTAVE_AT_1K = ((900.0, 1100.0), 1)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("build", "t30", "level"),
    [
        (
            lambda: bent_decay_then_two_sounds(-42.0, sounds_at=(5.6,))[0],
            (1.93737, 1.93818),
            -75.5,
        ),
        (lambda: bent_decay_over_steady_noise(-42.0), (1.8890, 1.8935), -45.5),
        (lambda: bent_decay_over_steady_noise(-45.0), (1.9040, 1.9046), -48.65),
    ],
    ids=["one-sound-42-db", "steady-noise-42-db", "steady-noise-45-db"],
)
def test_a_decay_of_two_slopes_over_a_noise_in_its_last_tenth_reads_its_t30(
    build: Callable[[], np.ndarray],
    t30: tuple[float, float],
    level: float,
    decay_filtering: str,
) -> None:
    """t1 is where a line through the slower part meets the noise.

    ISO 3382-1:2009, 5.3.3 takes t1 where the noise meets "a sloping line
    through a representative part of the squared impulse response". The line
    fitted from 5 dB under the maximum follows the first slope and meets the
    noise at 1.18 s, where the 1 kHz octave stands 6 dB over its last tenth:
    truncated there, the three records read T30 1.634 s, 1.688 s and 1.781 s
    (1.633 s, 1.687 s and 1.782 s forward), flagged valid, 15.7 %, 12.9 % and
    8.1 % under the 1.937 s of the record without the noise. The clause
    bounds the underestimation a background leaves at 5 %.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    _, quiet = bent_decay_then_two_sounds(-42.0)
    result, _ = analysed(build(), OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert not result.t30_valid[0] or (abs(result.t30[0] / without.t30[0] - 1.0) < 0.05)
    read = t30[decay_filtering == "forward"]
    np.testing.assert_allclose(result.t30[0], read, rtol=1e-3)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.3)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30"),
    [("time_reversed", 1.218, 1.937), ("forward", 1.218, 1.938)],
)
def test_a_band_that_holds_its_later_sounds_in_the_range_of_t30_reads_none(
    decay_filtering: str, t20: float, t30: float
) -> None:
    """The later floor withholds the T30 of a curve that is read to its own t1.

    The record sounds again 4.6 s after its direct sound, and the sound in
    its last tenth raises the background the 1 kHz octave is read against.
    Its line, drawn again through the slower part of the decay
    (ISO 3382-1:2009, 5.3.3), meets that background past 3.6 s, and the curve
    ``decay_curve`` gives up to there reads 1.937 s (1.938 s forward) over the
    range of T30, as the record without the two sounds and the record cut
    0.1 s before the first of them. The first slope met it at 1.18 s and read
    1.634 s. T30 is withheld all the same: the octave holds the later sounds
    42.11 dB under its start, less than 45 dB.
    """
    x, quiet = bent_decay_then_two_sounds(-39.0)
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    result, advisories = analysed(x, OCTAVE_AT_1K, **options)
    assert said(advisories, r"The response sounds again 4\.591 s"), advisories
    assert math.isnan(result.t30[0])
    assert not result.t30_valid[0]
    np.testing.assert_allclose(result.truncation_level[0], -42.11, atol=0.05)
    assert result.t20_valid[0]
    np.testing.assert_allclose(result.t20[0], t20, rtol=1e-3)

    curve = room.decay_curve(x, FS, band=1000.0, fraction=1, **options)
    times, levels = np.asarray(curve.times), np.asarray(curve.levels)
    np.testing.assert_allclose(times[-1], 3.68, atol=0.05)
    first, last = (int(np.argmax(levels <= level)) for level in (-5.0, -35.0))
    line = np.polyfit(times[first : last + 1], levels[first : last + 1], 1)
    np.testing.assert_allclose(-60.0 / float(line[0]), t30, rtol=1e-3)

    cut, silent = analysed(x[: PRE + round(4.5 * FS)], OCTAVE_AT_1K, **options)
    assert not silent, silent
    assert cut.t30_valid[0]
    np.testing.assert_allclose(cut.t30[0], t30, rtol=1e-3)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    np.testing.assert_allclose(cut.t30[0], without.t30[0], rtol=2e-3)


def test_later_sounds_45_db_down_leave_the_t30_of_a_decay_of_two_slopes() -> None:
    """The record of the test above, its two sounds 3 dB weaker.

    The 1 kHz octave holds them 45.11 dB under its start, clear of the range
    of T30, and meets its background where its slower part has been read:
    1.937 s, flagged valid, within 0.1 % of the record without them.
    """
    x, quiet = bent_decay_then_two_sounds(-42.0)
    octave = ((900.0, 1100.0), 1)
    result, advisories = analysed(x, octave)
    assert said(advisories, RESOUNDS), advisories
    assert result.t30_valid[0]
    np.testing.assert_allclose(result.truncation_level[0], -45.11, atol=0.05)
    without, _ = analysed(quiet, octave)
    np.testing.assert_allclose(result.t30[0], without.t30[0], rtol=1e-3)


@pytest.mark.parametrize(
    ("decay_filtering", "t30"), [("time_reversed", 1.93737), ("forward", 1.93818)]
)
def test_one_sound_45_db_down_in_the_last_tenth_leaves_the_t30_of_two_slopes(
    decay_filtering: str, t30: float
) -> None:
    """The decay of two slopes with one sound alone, 5.6 s on, inside its last tenth.

    The sound holds 45 dB of the energy of the 1 kHz octave, all of it in
    the last tenth the background is read from. The octave reads T30
    1.937 s, flagged valid, within 0.1 % of the record without it. With the
    line of its first slope alone it read 1.933 s, and the analysis that took
    the mean of that tenth for a background over the whole record read
    1.709 s, flagged valid as well.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x, quiet = bent_decay_then_two_sounds(-45.0, sounds_at=(5.6,))
    octave = ((900.0, 1100.0), 1)
    result, _ = analysed(x, octave, **options)
    without, _ = analysed(quiet, octave, **options)
    assert result.t30_valid[0]
    np.testing.assert_allclose(result.t30[0], t30, rtol=1e-3)
    np.testing.assert_allclose(result.t30[0], without.t30[0], rtol=1e-3)


@pytest.mark.parametrize(
    ("decay_filtering", "t30"), [("time_reversed", 1.9241), ("forward", 1.9306)]
)
def test_steady_noise_48_db_down_reads_the_t30_of_two_slopes_within_1_percent(
    decay_filtering: str, t30: float
) -> None:
    """The decay of two slopes over a steady noise, as strong as one sound 48 dB down.

    ISO 3382-1:2009, 5.3.3 bounds the underestimation a background leaves
    at 5 %. The octave reads T30 1.924 s (1.931 s forward), flagged valid,
    0.7 % (0.4 %) under the record without the noise; truncated where its
    first slope meets the noise it read 1.862 s (1.863 s), 3.9 % under.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    _, quiet = bent_decay_then_two_sounds(-48.0)
    octave = ((900.0, 1100.0), 1)
    result, _ = analysed(bent_decay_over_steady_noise(-48.0), octave, **options)
    without, _ = analysed(quiet, octave, **options)
    assert result.t30_valid[0]
    np.testing.assert_allclose(result.t30[0], t30, rtol=1e-3)
    assert abs(result.t30[0] / without.t30[0] - 1.0) < 0.01


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("draw", "bend_db", "slower", "later_db"),
    [(10, -25.0, 4.0, -42.0), (1, -25.0, 4.0, -42.0), (0, -30.0, 6.0, -39.0)],
    ids=["draw-10", "draw-1", "six-times-as-slow"],
)
def test_one_sound_in_the_last_tenth_leaves_the_t30_of_other_decays_of_two_slopes(
    draw: int,
    bend_db: float,
    slower: float,
    later_db: float,
    decay_filtering: str,
) -> None:
    """Other draws of the noise, and a slower part six times as slow.

    On draw 1 lines drawn one between the t0 and the t1 of another alternate
    without end, 1.6 dB apart, and from the third line on a line is drawn
    between the means of the t0 and of the t1 of the last two. On the last
    record, and on draw 10, the first line drawn is that of all the band
    holds over the noise, the stretch between t0 and t1 of the first slope
    holding little more than the bend. Read to where that slope meets the
    noise, the T30 of these records was 16 %, 19 % and 45 % under that of the
    record without the sound, flagged valid. The record ends over what it holds
    before its direct sound and the octave goes on falling after that point, so
    the level is not taken for its noise: read so, the octave would be told to
    sound again, and T30 would not be valid.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x, quiet = bent_decay_then_two_sounds(
        later_db, sounds_at=(5.6,), draw=draw, bend_db=bend_db, slower=slower
    )
    result, _ = analysed(x, OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert result.t30_valid[0]
    np.testing.assert_allclose(result.t30[0], without.t30[0], rtol=1e-3)
    assert not truncated_on_its_first_slope(x, **options).t30_valid[0]


def truncated_on_its_first_slope(
    x: np.ndarray, **options: Any
) -> room.RoomAcousticsResult:
    """The 1 kHz octave read to where its line from 5 dB down meets the noise."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_representative_line", lambda line, *_, **__: line)
        return analysed(x, OCTAVE_AT_1K, **options)[0]


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_decay_of_two_slopes_too_near_its_noise_reads_no_t30(
    decay_filtering: str,
) -> None:
    """Read to its own t1, a band shows how little of its decay is over the noise.

    Steady noise as strong as one sound 39 dB down leaves the 1 kHz octave
    42 dB of decay over the tail it is compensated with, less than T30 asks:
    none is read. The line of the first slope put that tail 46.5 dB down, and
    read 1.60 s (1.58 s forward), flagged valid, for the 2.05 s of the record
    without the noise.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = bent_decay_over_steady_noise(-39.0, draw=2)
    result, _ = analysed(x, OCTAVE_AT_1K, **options)
    assert not result.t30_valid[0]
    np.testing.assert_allclose(result.truncation_level[0], -41.85, atol=0.1)
    assert result.t20_valid[0]
    first_slope = truncated_on_its_first_slope(x, **options)
    assert first_slope.t30_valid[0]
    assert first_slope.t30[0] < 1.61


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_record_of_3_s_of_a_decay_of_two_slopes_reads_its_t30(
    decay_filtering: str,
) -> None:
    """The slower part falls 10 dB under the noise before the last tenth begins.

    The record over steady noise as strong as one sound 45 dB down, cut 3 s
    after its direct sound: T30 1.903 s (1.904 s forward), within 1.8 % of the
    record without the noise, where the line of the first slope gave 1.777 s
    (1.778 s), 8.3 % under.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = bent_decay_over_steady_noise(-45.0)[: PRE + round(3.0 * FS)]
    _, quiet = bent_decay_then_two_sounds(-45.0)
    result, _ = analysed(x, OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert result.t30_valid[0]
    assert abs(result.t30[0] / without.t30[0] - 1.0) < 0.02


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit. ISO 3382-1:2009, 4.2.2.3 asks the record to hold the "
        "final background level following the decay. Where it ends before the "
        "slower part of a decay of two slopes is 10 dB under the noise, or "
        "soon after, the record does not show that part meeting the noise, and "
        "the line of the first slope gives t1. Cut 1.6 s, 2.0 s and 2.5 s after "
        "its direct sound, the record over steady noise as strong as one sound "
        "45 dB down reads T30 1.442 s, 1.638 s and 1.747 s (1.441 s, 1.648 s and "
        "1.752 s forward), flagged valid, 25.6 %, 15.5 % and 9.8 % under the "
        "1.937 s of the record without the noise. Cut at 3 s it reads 1.903 s."
    ),
)
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize("seconds", [1.6, 2.0, 2.5])
def test_a_record_that_ends_with_its_slower_part_near_the_noise_reads_its_t30(
    seconds: float, decay_filtering: str
) -> None:
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = bent_decay_over_steady_noise(-45.0)[: PRE + round(seconds * FS)]
    _, quiet = bent_decay_then_two_sounds(-45.0)
    result, _ = analysed(x, OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert not result.t30_valid[0] or (abs(result.t30[0] / without.t30[0] - 1.0) < 0.05)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit. A slower part that holds, near the noise, less than "
        "twice what the line of the first slope holds there is not told from "
        "the scatter of a decay of one slope. With the slower part from 30 dB "
        "down at four times the first decay time, 8 of 96 records over noise or "
        "a sound 39 dB to 48 dB down read a valid T30 6 % to 13 % short, all over "
        "noise 39 dB down. Draw 1 over steady noise as strong as a sound 39 dB down reads "
        "1.098 s (1.097 s) for 1.219 s."
    ),
)
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_slower_part_that_stands_little_over_the_noise_reads_its_t30(
    decay_filtering: str,
) -> None:
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    _, quiet = bent_decay_then_two_sounds(
        -39.0, sounds_at=(5.6,), draw=1, bend_db=-30.0
    )
    x = bent_decay_over_steady_noise(-39.0, draw=1, bend_db=-30.0)
    result, _ = analysed(x, OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert not result.t30_valid[0] or (abs(result.t30[0] / without.t30[0] - 1.0) < 0.05)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_slower_part_that_stands_little_over_a_sound_in_the_end_reads_no_t30(
    decay_filtering: str,
) -> None:
    """The line of the first slope meets the level of that sound, and no noise.

    The record ends over what it holds before its direct sound, and the octave
    falls on after that point, so nothing is taken off: it is told to sound again
    before its decay meets a background, and no decay time comes within 10 dB of
    the sound. With the level taken for its noise it read T30 1.068 s for 1.237 s
    (1.236 s forward), flagged valid.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x, quiet = bent_decay_then_two_sounds(
        -39.0, sounds_at=(5.6,), draw=9, bend_db=-30.0
    )
    result, advisories = analysed(x, OCTAVE_AT_1K, **options)
    without, _ = analysed(quiet, OCTAVE_AT_1K, **options)
    assert not result.t30_valid[0]
    assert result.truncation_level[0] == pytest.approx(-38.90, abs=0.01)
    assert result.c80[0] == pytest.approx(float(without.c80[0]), abs=0.002)
    assert said(advisories, BAND_RESOUNDS), advisories


@pytest.mark.parametrize(
    ("later_db", "whole", "level", "limited"),
    [
        (-42.0, 1.8890, -45.51, {-40.0: 1.7659, -36.0: 1.6297}),
        (-45.0, 1.9040, -48.68, {-40.0: 1.8163, -36.0: 1.7136}),
    ],
    ids=["steady-noise-42-db", "steady-noise-45-db"],
)
def test_an_integration_limit_under_the_noise_is_not_reached_on_two_slopes(
    later_db: float, whole: float, level: float, limited: dict[float, float]
) -> None:
    """The limit is counted down the line the band is cut with.

    A limit the band reaches only under its noise leaves the truncation to
    the noise, as on a decay of one slope. Counted down the line of the first
    slope, a limit of -45 dB is met at 1.2 s, before the slower part has been
    read: the integral stopped there with no tail, and T30 read 1.681 s,
    flagged valid with no level to keep clear of. A limit the band reaches
    over its noise stops the integral, and nothing is added.
    """
    x = bent_decay_over_steady_noise(later_db)
    for limit in (None, -45.0, -50.0, -60.0, -70.0):
        result = room.decay_time(
            x,
            FS,
            (900.0, 1100.0),
            evaluation_range=(-5.0, -35.0),
            integration_limit=limit,
        )
        np.testing.assert_allclose(result.times[0], whole, rtol=1e-3)
        np.testing.assert_allclose(result.truncation_level[0], level, atol=0.1)
    for limit, stopped in limited.items():
        result = room.decay_time(
            x,
            FS,
            (900.0, 1100.0),
            evaluation_range=(-5.0, -35.0),
            integration_limit=limit,
        )
        np.testing.assert_allclose(result.times[0], stopped, rtol=1e-3)
        assert np.isneginf(result.truncation_level[0])


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_decay_of_two_slopes_can_lose_the_flags_its_first_slope_gave_it(
    decay_filtering: str,
) -> None:
    """A band read to its own t1 can start its decay under the 35 dB of 5.3.2.

    A decay of T = 1 s and, from 25 dB down, of T = 8 s, its 1 kHz octave over
    a noise that stands 33.6 dB under the start of the decay where the slower
    part meets it. Read up to the t1 of the first slope the decay stood 39 dB
    over that noise, and EDT 0.996 s and T20 1.95 s were flagged valid; with
    no noise the octave reads 1.004 s and 3.49 s. The EDT of 1.005 s is given
    without its flag, and no T20 is read. Over a noise 3 dB weaker the flags
    are those of ISO 3382-1:2009, 5.3.2 again and T20 reads 3.44 s, where it
    read 2.65 s.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    noisier, _ = analysed(
        bent_decay_over_steady_noise(-33.0, slower=8.0), OCTAVE_AT_1K, **options
    )
    assert noisier.decay_range is not None
    assert noisier.decay_range[0] == pytest.approx(33.6, abs=0.1)
    np.testing.assert_allclose(noisier.edt[0], 1.005, rtol=1e-3)
    assert not noisier.edt_valid[0]
    assert np.isnan(noisier.t20[0])
    weaker, _ = analysed(
        bent_decay_over_steady_noise(-36.0, slower=8.0), OCTAVE_AT_1K, **options
    )
    assert weaker.edt_valid[0]
    assert weaker.t20_valid[0]
    np.testing.assert_allclose(weaker.t20[0], 3.4385, rtol=1e-3)
    np.testing.assert_allclose(weaker.t20[0], 3.489, rtol=0.05)


def bent_decay_then_a_sound_over_noise(
    later_db: float,
    sound_at: float,
    noise_db: float,
    *,
    bend_db: float,
    slower: float,
) -> tuple[np.ndarray, np.ndarray]:
    """:func:`bent_decay_over_steady_noise` and one burst of 50 ms, ``sound_at`` s on.

    :return: The record, and the same record without the sound.
    """
    bent = {"bend_db": bend_db, "slower": slower}
    noisy = bent_decay_over_steady_noise(noise_db, **bent)
    sounding, quiet = bent_decay_then_two_sounds(later_db, (sound_at,), **bent)
    return noisy + (sounding - quiet), noisy


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30", "level"),
    [
        ("time_reversed", 1.9207, 2.5385, -49.0),
        ("forward", 1.9195, 2.5407, -49.0),
    ],
)
def test_a_later_sound_under_the_line_is_not_drawn_as_the_slower_part(
    decay_filtering: str, t20: float, t30: float, level: float
) -> None:
    """The line drawn again is given up where the band holds more than it does.

    A burst 2 s after the direct sound, before the 2 kHz octave of a decay of
    two slopes has met its noise, lifts the band over any line through its
    slower part. A line drawn through it meets the noise 2.2 dB higher, and
    read up to there T30 was 3.111 s, flagged valid, against 2.387 s for the
    record without the burst; the line drawn again holds 2.98 times less than
    the band where the two meet the noise, so the band is read up to the t1
    of the line it came with, at 2.539 s.
    """
    x, without = bent_decay_then_a_sound_over_noise(
        -38.0, 2.0, -45.0, bend_db=-15.0, slower=3.0
    )
    octave_2k = ((1900.0, 2100.0), 1)
    result, _ = analysed(x, octave_2k, decay_filtering=decay_filtering)
    alone, _ = analysed(without, octave_2k, decay_filtering=decay_filtering)
    np.testing.assert_allclose(result.t20[0], t20, rtol=1e-3)
    np.testing.assert_allclose(result.t30[0], t30, rtol=1e-3)
    np.testing.assert_allclose(result.truncation_level[0], level, atol=0.1)
    np.testing.assert_allclose(alone.t30[0], 2.387, rtol=1e-3)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_line_is_drawn_again_before_the_record_sounds_again(
    decay_filtering: str,
) -> None:
    """A band read before a later sound reads what it reads without that sound.

    The record sounds again 2 s after its direct sound. The line through the
    slower part of its 500 Hz octave is drawn from what the band holds before
    that sound, and T20 is the 1.272 s (1.278 s forward) of the record without
    it; drawn through the sound as well, the band read 1.261 s (1.267 s).
    """
    x, without = bent_decay_then_a_sound_over_noise(
        -38.0, 2.0, -42.0, bend_db=-20.0, slower=3.0
    )
    octave_500 = ((450.0, 550.0), 1)
    result, advisories = analysed(x, octave_500, decay_filtering=decay_filtering)
    alone, _ = analysed(without, octave_500, decay_filtering=decay_filtering)
    assert any("sounds again" in text for text in advisories)
    assert bool(result.t20_valid[0])
    np.testing.assert_allclose(result.t20[0], alone.t20[0], rtol=1e-4)


def bent_decay_over_a_noise_of_a_few_steps(*, zeros: float) -> np.ndarray:
    """:func:`bent_decay` stored in steps of the size of its noise.

    The noise has the power of :func:`bent_decay_over_steady_noise` at
    -42 dB. For 88 % of the record it is two steps high, either sign, in the
    share of the samples ``zeros`` leaves, and none in the others; after it,
    white noise rounded to the step.
    """
    x = bent_decay()
    rng = np.random.default_rng(5)
    rms = math.sqrt(np.mean((bent_decay_over_steady_noise(-42.0) - x) ** 2))
    step = rms / math.sqrt((1.0 - zeros) * 4.0)
    held = rng.random(x.size) >= zeros
    noise = np.where(held, 2.0 * rng.choice([-1.0, 1.0], x.size), 0.0)
    dense = round(0.88 * x.size)
    noise[dense:] = np.round(rng.standard_normal(x.size - dense) * rms / step)
    return (np.round(x / step) + noise) * step


@pytest.mark.parametrize(
    ("decay_filtering", "t30"), [("time_reversed", 1.9223), ("forward", 1.9225)]
)
def test_a_later_t1_does_not_turn_a_noise_of_a_few_steps_into_silence(
    decay_filtering: str, t30: float
) -> None:
    """Whether arrivals follow t1 is asked where the first line meets the noise.

    A band is integrated whole, its noise in, where most of the samples after
    the point it meets its noise at are exact zeros. Here 49 % of them are
    from 1.18 s on, where the first slope meets the noise, and 52 % from
    1.6 s on: asked from where the line drawn again meets it, the 1 kHz octave
    read its noise as decay and no T30. The building lobby 2 of the ACE corpus
    is such a record, and its 800 Hz one-third octave read T30 2.76 s for the
    1.03 s and 1.20 s of its neighbours.
    """
    x = bent_decay_over_a_noise_of_a_few_steps(zeros=0.62)
    after = [float(np.mean(x[PRE + round(at * FS) :] == 0.0)) for at in (1.18, 1.6)]
    assert after[0] < 0.49 < 0.51 < after[1]
    result, _ = analysed(x, OCTAVE_AT_1K, decay_filtering=decay_filtering)
    assert float(result.t30[0]) == pytest.approx(t30, abs=0.0005)
    assert bool(result.t30_valid[0])
    assert np.isfinite(result.dynamic_range[0])


def louder_before_its_last_tenth(
    t60: float, shape: str
) -> tuple[np.ndarray, np.ndarray]:
    """A decay of one slope over a noise louder while it decays than where it ends.

    At 16 kHz, noise 50 dB under the start of the decay in the last tenth of
    the record and 6 dB louder before it: to a step at 85 % of the record, or
    fading over 40 % to 95 % of it.

    :return: The record, and the decay alone.
    """
    fs = 16000
    n = int((max(3.0 * t60, 2.0) + 2.0) * fs)
    pre = 800
    t = np.arange(n - pre) / fs
    clean = np.zeros(n)
    clean[pre:] = np.random.default_rng(0).standard_normal(t.size)
    clean[pre:] *= 10.0 ** (-3.0 * t / t60)
    louder_db = np.zeros(n)
    if shape == "step":
        louder_db[: int(0.85 * n)] = 6.0
    else:
        louder_db += 6.0 * np.clip((0.95 * n - np.arange(n)) / (0.55 * n), 0.0, 1.0)
    noise = np.random.default_rng(10000).standard_normal(n)
    return clean + noise * 10.0 ** ((louder_db - 50.0) / 20.0), clean


@pytest.mark.parametrize(
    ("t60", "shape", "band", "decay_filtering", "name", "read", "clean", "before"),
    [
        (1.0, "step", 125.0, "time_reversed", "t30", 1.0637, 1.0422, 1.0637),
        (1.0, "step", 125.0, "forward", "t30", 1.1468, 1.0415, 1.0708),
        (1.0, "fade", 125.0, "time_reversed", "t30", math.nan, 1.0422, 1.0633),
        (1.0, "fade", 125.0, "forward", "t30", 1.1463, 1.0415, 1.0705),
        (0.5, "step", 500.0, "time_reversed", "t30", 0.5421, 0.5022, 0.5205),
        (0.5, "step", 125.0, "time_reversed", "t20", 0.5800, 0.5187, 0.5532),
        (0.5, "step", 125.0, "forward", "t20", 0.5770, 0.5210, 0.5701),
    ],
)
def test_a_noise_louder_while_the_band_decays_can_pass_for_a_slower_part(
    t60: float,
    shape: str,
    band: float,
    decay_filtering: str,
    name: str,
    read: float,
    clean: float,
    before: float,
) -> None:
    """Declared: a level over the last tenth that falls as a slower part would.

    5.3.3 takes the background as steady. Noise 6 dB louder while the band
    decays than where the record ends leaves the band standing over the noise
    read there, and where it wanders down to it, a line through what the band
    holds can fall and settle as that of a slower part does. The decay times
    below are then read 8 % to 12 % long, or withheld, where the line of the
    one slope read them within 10 %. A louder noise, or one that fades for
    longer, reads longer still
    (:func:`test_a_noise_that_fades_for_seconds_is_read_as_a_slower_part`). A
    level that stands does not pass for one: the line through all the band
    holds over the noise must fall and meet it before the last tenth, and a
    level that stands and then steps down is told from a slower part
    (:func:`test_a_noise_that_steps_down_is_not_drawn_as_a_slower_part`). Each octave
    is analysed alone: with the others, the fall they show is asked of it
    (:func:`test_a_step_of_6_db_the_other_octaves_show_is_not_a_slower_part`).
    """
    x, alone = louder_before_its_last_tenth(t60, shape)
    octave = ((0.9 * band, 1.1 * band), 1)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, _ = analysed(x, octave, **options)
    without, _ = analysed(alone, octave, **options)
    np.testing.assert_allclose(getattr(result, name), read, rtol=2e-3)
    np.testing.assert_allclose(getattr(without, name), clean, rtol=2e-3)
    assert getattr(result, f"{name}_valid")[0] == (not math.isnan(read))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_representative_line", lambda line, *_, **__: line)
        one_slope, _ = analysed(x, octave, **options)
    np.testing.assert_allclose(getattr(one_slope, name), before, rtol=2e-3)


@pytest.mark.parametrize(
    ("t60", "decay_filtering"),
    [(0.5, "time_reversed"), (0.5, "forward"), (1.0, "forward")],
)
def test_a_step_of_6_db_the_other_octaves_show_is_not_a_slower_part(
    t60: float, decay_filtering: str
) -> None:
    """The records of the test above whose noise steps down, in six octaves at once.

    The upper octaves show the step, at 85 % of the record, and the lower ones are
    read to it. Alone, or in 4.2.0, the 125 Hz one read T20 11 % or 12 % long at
    T = 0.5 s and, filtered forward, T30 10 % long at 1 s, and the 500 Hz one T30 8 %
    long.
    """
    x, alone = louder_before_its_last_tenth(t60, "step")
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, _ = analysed(x, FROM_125_HZ, **options)
    without, _ = analysed(alone, FROM_125_HZ, **options)
    for name in ("t20", "t30"):
        read = getattr(result, f"{name}_valid")
        np.testing.assert_allclose(
            getattr(result, name)[read], getattr(without, name)[read], rtol=0.05
        )
    assert np.count_nonzero(result.t20_valid) >= 5


def decay_over_a_changing_noise(
    t60: float, noise_db: np.ndarray, *, draw: int = 0
) -> tuple[np.ndarray, np.ndarray]:
    """A decay of one slope at 16 kHz over a noise of the level ``noise_db`` each sample.

    :return: The record, and the decay alone.
    """
    fs, pre = 16000, 800
    t = np.arange(noise_db.size - pre) / fs
    clean = np.zeros(noise_db.size)
    clean[pre:] = np.random.default_rng(draw).standard_normal(t.size)
    clean[pre:] *= 10.0 ** (-3.0 * t / t60)
    noise = np.random.default_rng(10000 + draw).standard_normal(noise_db.size)
    return clean + noise * 10.0 ** (noise_db / 20.0), clean


@pytest.mark.parametrize(
    ("draw", "decay_filtering", "t30", "kept", "clean", "drawn"),
    [
        (0, "time_reversed", 1.6707, 1.6707, 1.6273, 1.804),
        (0, "forward", 1.6706, 1.6706, 1.6273, 1.804),
        (1, "time_reversed", 1.6136, 1.6504, 1.6127, 1.749),
        (1, "forward", 1.6136, 1.6504, 1.6127, 1.749),
        (2, "time_reversed", 1.6224, 1.6710, 1.6229, 1.788),
        (2, "forward", 1.6226, 1.6710, 1.6229, 1.788),
        (3, "time_reversed", 1.5992, 1.6452, 1.6017, 1.745),
        (3, "forward", 1.6458, 1.6458, 1.6017, 1.745),
    ],
)
def test_a_noise_that_steps_down_is_not_drawn_as_a_slower_part(
    draw: int,
    decay_filtering: str,
    t30: float,
    kept: float,
    clean: float,
    drawn: float,
) -> None:
    """A band that rests on a background that stops is read to where it stops.

    A decay of T = 1.6 s over a noise 54 dB under its start, 7 dB louder until
    2.45 s of a record of 9 s, as a machine that stops while the record runs.
    The 4 kHz one-third octave rests on the louder noise from 1.5 s on and
    falls to the other at once. A line from that level to the noise past the
    step meets it at 2.7 s, and read up to there T30 was 9 % to 11 % long,
    flagged valid. Read to the step, with the louder noise as its background,
    it is within 0.3 % of the decay with no noise. In three of the eight the
    step is not shown to be of 5 dB, and the band keeps the line of its decay
    where that meets the noise of the last tenth, 2.7 % long. The 8 kHz
    one-third octave of the Ely Lady Chapel is such a band
    (``tests/room/test_rir_two_slopes.py``).

    :param kept: What the band reads on the line of its decay, not read to the
        step.
    :param drawn: What it reads with the line drawn through the level.
    """
    louder = np.arange(9 * 16000) < 2.45 * 16000
    x, alone = decay_over_a_changing_noise(1.6, -54.0 + 7.0 * louder, draw=draw)
    third = ((3900.0, 4100.0), 3)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, _ = analysed(x, third, **options)
    without, _ = analysed(alone, third, **options)
    assert result.t30_valid[0]
    np.testing.assert_allclose(result.t30[0], t30, rtol=1e-3)
    np.testing.assert_allclose(without.t30[0], clean, rtol=1e-3)
    within = 0.003 if abs(t30 / kept - 1.0) > 0.01 else 0.03
    assert abs(result.t30[0] / without.t30[0] - 1.0) < within
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_background_falls", lambda *_: None)
        to_its_end, _ = analysed(x, third, **options)
        np.testing.assert_allclose(to_its_end.t30[0], kept, rtol=1e-3)
        patch.setattr(_decay, "_stops_as_a_level", lambda *_: False)
        through_the_level, _ = analysed(x, third, **options)
    assert through_the_level.t30_valid[0]
    np.testing.assert_allclose(through_the_level.t30[0], drawn, rtol=2e-3)


#: The octaves of the records of a background that falls, and the 500 Hz one.
FROM_125_HZ = ((125.0, 4000.0), 1)
AT_500_HZ = 2


def noise_until(
    t60: float, noise_db: float, louder_db: float, until_s: float, seconds: float
) -> tuple[np.ndarray, np.ndarray]:
    """:func:`decay_over_a_changing_noise`, louder up to ``until_s``."""
    before = np.arange(round(seconds * 16000)) < until_s * 16000
    return decay_over_a_changing_noise(t60, noise_db + louder_db * before)


@pytest.mark.parametrize(
    ("decay_filtering", "t20", "t30", "clean"),
    [
        ("time_reversed", 0.5133, 0.5059, (0.5098, 0.5022)),
        ("forward", 0.5117, 0.5057, (0.5084, 0.5021)),
    ],
)
def test_a_band_is_read_to_where_the_background_it_met_falls(
    decay_filtering: str, t20: float, t30: float, clean: tuple[float, float]
) -> None:
    """A machine that stops while the record runs is the background of the decay.

    T = 0.5 s over a noise 60 dB under its start, 10 dB louder until 3.4 s of a
    record of 4 s. ISO 3382-1:2009, 5.3.3 meets the decay with "a horizontal
    line through the background noise", and the noise the decay of the 500 Hz
    octave meets is the louder one: with that of the last tenth of the record
    it read T20 0.537 s and T30 10.39 s (10.55 s forward), and Ts 30.3 ms for
    the 28.8 ms of the decay alone.
    """
    x, alone = noise_until(0.5, -60.0, 10.0, 3.4, 4.0)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, advisories = analysed(x, FROM_125_HZ, **options)
    without, _ = analysed(alone, FROM_125_HZ, **options)
    assert not advisories
    assert result.t20_valid[AT_500_HZ]
    assert result.t30_valid[AT_500_HZ]
    np.testing.assert_allclose(result.t20[AT_500_HZ], t20, rtol=2e-3)
    np.testing.assert_allclose(result.t30[AT_500_HZ], t30, rtol=2e-3)
    np.testing.assert_allclose(without.t20[AT_500_HZ], clean[0], rtol=2e-3)
    np.testing.assert_allclose(without.t30[AT_500_HZ], clean[1], rtol=2e-3)
    np.testing.assert_allclose(result.t20, without.t20, rtol=0.05)
    np.testing.assert_allclose(result.t30, without.t30, rtol=0.05)
    np.testing.assert_allclose(result.ts, without.ts, atol=2e-4)


def test_the_broadband_response_is_not_read_to_where_its_background_falls() -> None:
    """Declared: the same record read broadband takes the noise of its last tenth.

    A broadband background is not white, and its level scatters more than the
    degrees of freedom of its bandwidth say: the decay of a hall can pass for a
    level that fell. The T30 of 11.77 s of a decay of 0.5 s stands, with a
    non-linearity that takes its flag.
    """
    x, _ = noise_until(0.5, -60.0, 10.0, 3.4, 4.0)
    result = room.room_parameters(x, 16000, limits=None)
    np.testing.assert_allclose(result.t20, 0.523854, atol=1e-5)
    np.testing.assert_allclose(result.t30, 11.768234, atol=1e-4)
    np.testing.assert_allclose(result.ts, 0.037912, atol=1e-5)
    assert not np.any(result.t30_valid)


def test_a_background_that_falls_inside_the_last_tenth_is_read_with_it() -> None:
    """Declared: louder until 3.8 s of 4 s, the band is read to its end.

    What follows the fall is too short to be the level a band ends at, and the
    mean of the last tenth is already near that of the louder noise.
    """
    x, _ = noise_until(0.5, -60.0, 10.0, 3.8, 4.0)
    for decay_filtering, t20, t30 in (
        ("time_reversed", 0.5138, 0.5078),
        ("forward", 0.5122, 0.5076),
    ):
        result, _ = analysed(x, FROM_125_HZ, fs=16000, decay_filtering=decay_filtering)
        np.testing.assert_allclose(result.t20[AT_500_HZ], t20, rtol=1e-3)
        np.testing.assert_allclose(result.t30[AT_500_HZ], t30, rtol=1e-3)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_background_that_falls_15_db_is_found_from_the_peak_of_the_band(
    decay_filtering: str,
) -> None:
    """A fall of over 10 dB lies before the point where the decay stands 10 dB up.

    T = 1 s over a noise 55 dB under its start, 15 dB louder until 3 s of a
    record of 9 s. The line of the decay stands 10 dB over the noise of the
    last tenth after the fall, so that the level is looked for from the peak
    of the band. T20 read 1.61 s to 2.82 s and T30 9.0 s to 9.8 s, all twelve
    flagged valid; T20 now lies within 1.5 % of the decay alone, and no T30 is
    read, for the curve starts less than 45 dB over the background it met.
    """
    x, alone = noise_until(1.0, -55.0, 15.0, 3.0, 9.0)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, _ = analysed(x, FROM_125_HZ, **options)
    without, _ = analysed(alone, FROM_125_HZ, **options)
    np.testing.assert_allclose(result.t20, without.t20, rtol=0.016)
    np.testing.assert_allclose(result.ts, without.ts, atol=6e-4)
    assert np.all(result.t20_valid[1:])
    assert np.isnan(result.t30).all()
    assert not result.t30_valid.any()
    broadband = room.room_parameters(
        x, 16000, limits=None, decay_filtering=decay_filtering
    )
    np.testing.assert_allclose(broadband.t20, 1.711779, atol=1e-5)
    np.testing.assert_allclose(broadband.t30, 9.633582, atol=1e-4)


@pytest.mark.parametrize(
    ("t60", "noise", "falls"),
    [
        pytest.param(1.0, (-55.0, 15.0, 3.0, 9.0), "bands", id="the bands fall"),
        pytest.param(0.6, (-37.0, 12.0, 2.05, 5.05), "record", id="the record falls"),
    ],
)
def test_the_silence_after_a_record_does_not_bring_a_fallen_background_back(
    t60: float, noise: tuple[float, float, float, float], falls: str
) -> None:
    """A band read to where its background falls ends in it, zeros or no zeros.

    Two records whose background before the direct sound is as low as after
    the fall, as where the machine starts with the measurement: the one
    above, and a noise 25 dB under a decay of 0.6 s that falls 12 dB, where
    the broadband response shows the fall too and every band is read to it.
    Digital silence after a record asks whether its bands end in the
    background it holds before the sound, and the louder noise stands over
    that one: with zeros after them every sample counted, and Ts read 70.2 ms
    for 64.5 ms at 500 Hz in the first, and 110 ms for 43 ms at 1 kHz in the
    second.
    """
    x, alone = noise_until(t60, *noise)
    x[:800] *= 10.0 ** (-noise[1] / 20.0)
    verdict = auditorium._response(x, 16000.0).verdict
    assert math.isnan(verdict.faded) is (falls == "bands")
    result, _ = analysed(x, FROM_125_HZ, fs=16000)
    silent, _ = analysed(np.r_[x, np.zeros(16000)], FROM_125_HZ, fs=16000)
    without, _ = analysed(alone, FROM_125_HZ, fs=16000)
    for name in ("t20", "edt", "c80", "d50", "ts"):
        np.testing.assert_allclose(getattr(silent, name), getattr(result, name))
    np.testing.assert_allclose(result.ts[2:], without.ts[2:], atol=2e-3)


def test_a_band_with_no_line_read_to_a_fall_ends_in_its_background_too() -> None:
    """A noise loud enough to leave a band no decay line ends it all the same.

    T = 0.6 s over a noise 14 dB under its start that falls 6 dB at 1.45 s, and
    is as low before the direct sound, with 0.5 s of zeros after the record.
    The 2 kHz and the 4 kHz octaves show the fall and no line. With every
    sample counted their exposure level stood 3.7 dB and 3.6 dB over that of
    the decay alone; it is the level of the record without the zeros.
    """
    fs, lead = 16000, 800
    x, alone = noise_until(0.6, -20.0, 6.0, 1.45, 4.0)
    x[:lead] *= 10.0 ** (-6.0 / 20.0)
    silent = np.r_[x, np.zeros(fs // 2)]
    bank = auditorium._bands(float(fs), *FROM_125_HZ)
    for index in (4, 5):
        band = auditorium._analysed(
            auditorium._response(silent, float(fs)), bank, index
        )
        assert band is not None
        assert band.ends is not None
        assert not band.integration.seen
        assert not band.recorded
    zeros, none, clean = (
        room.sound_pressure_exposure_level(
            record, fs, limits=FROM_125_HZ[0], fraction=1, onset_time_s=lead / fs
        )[4:]
        for record in (silent, x, alone)
    )
    np.testing.assert_allclose(zeros, none, rtol=1e-9)
    np.testing.assert_allclose(zeros, clean, atol=0.4)


@pytest.mark.parametrize(
    ("fade_s", "show_it"), [(0.0, 5), (0.15, 5), (0.4, 5), (0.6, 2)]
)
def test_a_noise_that_fades_within_some_cells_is_read_to_its_fall(
    fade_s: float, show_it: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fall is told by the levels before and after it, however long the cells.

    T = 0.5 s over a noise 10 dB louder until 3 s of a record of 4 s, that
    then fades. The octaves from 250 Hz up show the fall up to a fade
    of 0.4 s, some 9 to 15 cells, and two of them at 0.6 s; the rest, and the
    125 Hz octave, whose cells are 94 ms long, read a T30 over 7 s by themselves.
    Two are enough to say when it falls to the others: together the six read the
    T30 of the decay alone.
    """
    at = np.arange(4 * 16000) / 16000.0
    noise = np.interp(at, [3.0, 3.0 + max(fade_s, 1e-5)], [-50.0, -60.0])
    x, alone = decay_over_a_changing_noise(0.5, noise)
    result, _ = analysed(x, FROM_125_HZ, fs=16000)
    without, _ = analysed(alone, FROM_125_HZ, fs=16000)
    np.testing.assert_allclose(result.t30, without.t30, rtol=0.05)
    assert np.count_nonzero(result.t30_valid) == 5
    monkeypatch.setattr(_decay._ReadToItsEnd, "may_hide_a_fall", lambda _: False)
    by_itself, _ = analysed(x, FROM_125_HZ, fs=16000)
    right = np.abs(by_itself.t30 / 0.5 - 1.0) < 0.05
    assert np.count_nonzero(right) == show_it
    assert by_itself.t30[~right].min() > 7.0


#: The 125 Hz octave alone, the first of those from 125 Hz up.
THE_125_HZ_OCTAVE = ((110.0, 140.0), 1)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize("draw", [0, 1, 2])
@pytest.mark.parametrize("louder_db", [8.0, 10.0, 15.0])
def test_a_band_is_read_to_the_fall_of_the_background_the_others_show(
    louder_db: float, draw: int, decay_filtering: str
) -> None:
    """A machine that is switched off is heard to stop in the upper octaves.

    T = 1 s over a noise 50 dB under its start, louder until 1.6 s of a record of
    3.55 s. The lower octaves hold too few cells of the louder noise, or their line is
    bent by it, and show no fall. Read down to the noise of the end of the record, the
    125 Hz one gave a T30 1.26 to 3.8 times that of the decay alone, flagged valid,
    in 13 of these 18 analyses, and a T20 up to 2.9 times; the 250 Hz and 500 Hz
    ones up to 2.2 times. No octave holds the 45 dB a T30 asks for over the louder
    noise.
    """
    until, seconds = 1.6, 3.55
    before = np.arange(round(seconds * 16000)) < until * 16000
    x, alone = decay_over_a_changing_noise(1.0, -50.0 + louder_db * before, draw=draw)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    result, _ = analysed(x, FROM_125_HZ, **options)
    without, _ = analysed(alone, FROM_125_HZ, **options)
    assert not np.any(result.t30_valid)
    read = result.t20_valid
    assert np.count_nonzero(read) >= 2
    np.testing.assert_allclose(result.t20[read], without.t20[read], rtol=0.05)
    np.testing.assert_allclose(result.ts, without.ts, atol=1.6e-3)


def test_the_fall_of_the_others_leaves_a_band_whose_noise_goes_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A hum that stays on when the machine stops is the background of its band.

    The noise of the record over 250 Hz falls 15 dB at 1.6 s, and the one under it,
    as loud, goes on to the end. The octaves from 500 Hz up show the fall; the
    125 Hz one is asked too, and reads the 5.3.3 line to the noise it does end in,
    as it reads it alone.
    """
    fs, size, t60 = 16000, round(3.55 * 16000), 1.0
    _, decay = decay_over_a_changing_noise(t60, np.full(size, -200.0))
    noise = 10.0 ** (-35.0 / 20.0) * np.random.default_rng(4).standard_normal(size)
    low, high = (
        signal.sosfilt(signal.butter(8, 250.0, kind, fs=fs, output="sos"), noise)
        for kind in ("lowpass", "highpass")
    )
    high[round(1.6 * fs) :] *= 10.0 ** (-15.0 / 20.0)
    monkeypatch.setattr(_decay._ReadToItsEnd, "may_hide_a_fall", lambda _: True)
    alone, _ = analysed(decay + low + high, THE_125_HZ_OCTAVE, fs=fs)
    result, _ = analysed(decay + low + high, FROM_125_HZ, fs=fs)
    kept, _ = analysed(decay + noise, FROM_125_HZ, fs=fs)
    for name in ("edt", "t20", "ts", "c80", "truncation_level"):
        np.testing.assert_array_equal(getattr(result, name)[0], getattr(alone, name)[0])
    # The noise that goes on is the level the band is read to, as where all of it does.
    assert result.dynamic_range[0] == pytest.approx(kept.dynamic_range[0], abs=0.5)


def test_a_band_analysed_alone_has_no_other_to_ask() -> None:
    """The fall is found in the bands of one call: one of them alone keeps its reading.

    The first record of the table above, 10 dB: the 125 Hz octave alone reads a
    T30 over twice that of the decay alone, flagged valid, and with the others none.
    """
    x, alone = noise_until(1.0, -50.0, 10.0, 1.6, 3.55)
    by_itself, _ = analysed(x, THE_125_HZ_OCTAVE, fs=16000)
    without, _ = analysed(alone, THE_125_HZ_OCTAVE, fs=16000)
    assert by_itself.t30_valid[0]
    assert by_itself.t30[0] > 2.0 * without.t30[0]
    together, _ = analysed(x, FROM_125_HZ, fs=16000)
    assert not together.t30_valid[0]
    assert together.t20[0] == pytest.approx(without.t20[0], rel=0.05)


@pytest.mark.parametrize(
    ("louder_db", "draw"), [(20.0, 4), (22.0, 10), (25.0, 0), (25.0, 8), (28.0, 10)]
)
def test_a_band_with_little_range_is_read_to_the_fall_the_others_show(
    louder_db: float, draw: int
) -> None:
    """A noise far louder than what follows it leaves a short line, and is found too.

    T = 0.6 s from the first sample, over a noise 50 dB under its start and louder
    until 0.87 s of 2.15 s. The 125 Hz octave holds 22 dB to 30 dB over the louder noise.
    Read down to the noise of the end it gave a T20 3.8 to 7.7 times that of the decay
    alone, flagged valid, with no warning that names it.
    """
    before = np.arange(35200) < 0.924 * 16000
    noise = -50.0 + louder_db * before
    x, alone = (
        each[800:] for each in decay_over_a_changing_noise(0.6, noise, draw=draw)
    )
    result, _ = analysed(x, FROM_125_HZ, fs=16000)
    without, _ = analysed(alone, FROM_125_HZ, fs=16000)
    for name in ("t20", "t30"):
        valid = getattr(result, f"{name}_valid")
        read, clean = getattr(result, name)[valid], getattr(without, name)[valid]
        np.testing.assert_allclose(read, clean, rtol=0.05)
    assert not result.t20_valid[0]


def in_bands(
    x: np.ndarray, *edges: tuple[float, float], fs: float = 16000.0
) -> np.ndarray:
    """What a signal holds in some bands, 48 dB an octave down outside them."""
    parts = [
        signal.sosfilt(signal.butter(8, each, "bandpass", fs=fs, output="sos"), x)
        for each in edges
    ]
    return np.asarray(np.sum(parts, axis=0))


#: All but the 125 Hz octave of the response, and the rest of it.
OVER_300_HZ, UNDER_300_HZ = (300.0, 7600.0), (20.0, 300.0)


@pytest.mark.parametrize(
    ("slower_s", "under_db", "draw"),
    [(3.0, -20.0, 3), (4.0, -25.0, 1), (5.0, -30.0, 3), (5.0, -30.0, 5)],
)
def test_a_second_slope_is_not_cut_where_the_others_lose_their_background(
    slower_s: float, under_db: float, draw: int
) -> None:
    """A low octave that decays on is not one whose machine stopped.

    Under 300 Hz a decay of 1 s and then a slower one, as in two coupled rooms, over a
    steady noise 60 dB down. Over 300 Hz a decay of 1 s, with a hiss 15 dB louder until
    1.6 s. The octaves over 300 Hz show the hiss fall. The 125 Hz one always lies
    lower after 1.6 s than before, for it goes on decaying, and cut there it read a T30
    of 1.45 s for 1.72 s, 1.11 s for 1.71 s and 1.09 s for 1.80 s, valid, or none. It
    reads what it does under the same hiss with no fall, whose T30 is that of both
    slopes.
    """
    fs, at = 16000, np.arange(4 * 16000) / 16000.0
    rng = np.random.default_rng(draw)
    decays, noise, high, hiss = rng.standard_normal((4, at.size))
    low = 10.0 ** (-6.0 * at) + 10.0 ** (under_db / 10.0 - 6.0 * at / slower_s)
    x = in_bands(decays * np.sqrt(low) + 1e-3 * noise, UNDER_300_HZ)
    x += in_bands(high * 10.0 ** (-3.0 * at), OVER_300_HZ)
    hiss = in_bands(hiss * 10.0 ** (-50.0 / 20.0), OVER_300_HZ)
    louder = np.where(at < 1.6, 10.0 ** (15.0 / 20.0), 1.0)
    steady, _ = analysed(x + hiss, FROM_125_HZ, fs=fs)
    result, _ = analysed(x + hiss * louder, FROM_125_HZ, fs=fs)
    assert steady.t30_valid[0]
    assert result.t30_valid[0]
    assert result.t20[0] == pytest.approx(steady.t20[0], rel=0.02)
    assert result.t30[0] == pytest.approx(steady.t30[0], rel=0.02)


@pytest.mark.parametrize(
    ("limits", "at_125_hz", "over_db"),
    [
        pytest.param((125.0, 4000.0), 0, 10.0, id="two of six"),
        pytest.param((31.5, 4000.0), 2, 0.0, id="two of eight"),
    ],
)
def test_a_third_of_the_bands_have_to_show_the_fall(
    limits: tuple[float, float],
    at_125_hz: int,
    over_db: float,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two of six octaves say when the background falls, and two of eight do not.

    A noise 17 dB over that of the record in the 125 Hz octave and in the middle of
    those at 2 kHz and 4 kHz, until 1.6 s: the last two show it fall, and the first
    does not. The noise a band is read to is what its dynamic range counts from: the
    125 Hz octave loses over 10 dB of it where it is read to the louder one, and no
    octave any where it is not.
    """
    at = np.arange(round(3.55 * 16000)) / 16000.0
    decays, noise, louder = np.random.default_rng(4).standard_normal((3, at.size))
    louder = in_bands(louder, (88.0, 177.0), (1900.0, 2300.0), (3600.0, 4400.0))
    x = decays * 10.0 ** (-3.0 * at) + 1e-3 * noise
    x += 10.0 ** (-43.0 / 20.0) * louder * (at < 1.6)
    asked, _ = analysed(x, (limits, 1), fs=16000)
    monkeypatch.setattr(_decay._ReadToItsEnd, "may_hide_a_fall", lambda _: False)
    not_asked, _ = analysed(x, (limits, 1), fs=16000)
    lost = not_asked.dynamic_range - asked.dynamic_range
    if over_db > 0.0:
        assert lost[at_125_hz] > over_db
    else:
        np.testing.assert_array_equal(lost, 0.0)


@pytest.mark.parametrize("draw", [1, 9])
def test_a_record_that_sounds_again_is_read_to_the_fall_the_others_show(
    draw: int,
) -> None:
    """A quiet second sound over 1 kHz does not keep a low octave from asking.

    T = 1 s over a noise 12 dB louder until 1.6 s, with a sound that dies away
    in 0.3 s from 2.6 s on. The bands it sounds again in are read as the record cut
    before it, and the octaves under it to its end: that at 63 Hz read a T20 of 1.31 s
    and 1.40 s, flagged valid, for the 0.92 s and 0.87 s of the decay alone.
    """
    fs, size, later = 16000, round(3.55 * 16000), round(2.6 * 16000)
    at = np.arange(size) / fs
    rng = np.random.default_rng(draw)
    alone = rng.standard_normal(size) * 10.0 ** (-3.0 * at)
    noise = rng.standard_normal(size) * 10.0 ** ((-50.0 + 12.0 * (at < 1.6)) / 20.0)
    x = alone + noise
    after = at[: size - later]
    sound = rng.standard_normal(after.size) * 10.0 ** (-3.0 * after / 0.3)
    high = signal.butter(6, 1000.0, "highpass", fs=fs, output="sos")
    x[later:] += 10.0 ** (-32.0 / 20.0) * signal.sosfilt(high, sound)
    assert auditorium._response(x, float(fs)).verdict.kind == "resounds"
    octaves = ((63.0, 4000.0), 1)
    result, _ = analysed(x, octaves, fs=fs)
    without, _ = analysed(alone, octaves, fs=fs)
    assert result.t20[0] == pytest.approx(without.t20[0], rel=0.03)
    assert not result.t20_valid[0]
    assert result.ts[0] == pytest.approx(without.ts[0], rel=0.02)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize(
    ("apart_s", "together"),
    [
        pytest.param(0.0, 1.6, id="switched off together"),
        pytest.param(0.2, None, id="one after another"),
    ],
)
def test_bands_whose_noises_end_one_after_another_share_no_fall(
    apart_s: float,
    together: float | None,
    decay_filtering: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What a deconvolution leaves in each band ends at another time in each.

    A noise 60 dB under a decay of 0.5 s in each octave from 250 Hz to 4 kHz, which ends
    in the middle one at 1.6 s and in each of the others 0.2 s after that of the
    octave above it, as the noise under a sweep of some 2 s to the octave does
    (ISO 18233:2006, B.5). The 125 Hz octave holds no such noise and asks them. One
    after another they show no fall together, and every value is that of a band that
    asks nothing.
    """
    fs, size = 16000, 4 * 16000
    rng = np.random.default_rng(8)
    x, _ = decay_over_a_changing_noise(0.5, np.full(size, -75.0))
    for index, centre in enumerate((250.0, 500.0, 1000.0, 2000.0, 4000.0)):
        edges = np.array([centre / 2**0.5, centre * 2**0.5])
        noise = signal.sosfilt(
            signal.butter(6, edges, "bandpass", fs=fs, output="sos"),
            1e-3 * rng.standard_normal(size),
        )
        noise[round((1.6 + (2 - index) * apart_s) * fs) :] = 0.0
        x += noise
    found: list[list[int]] = []
    ask = _decay._BandsTogether._falls_together

    def spied(
        bands: _decay._BandsTogether, record: _decay._BandRecord, count: int
    ) -> Iterator[int]:
        found.append(list(ask(bands, record, count)))
        yield from found[-1]

    monkeypatch.setattr(_decay._BandsTogether, "_falls_together", spied)
    monkeypatch.setattr(_decay._ReadToItsEnd, "may_hide_a_fall", lambda _: True)
    options: dict[str, Any] = {"fs": fs, "decay_filtering": decay_filtering}
    asked, _ = analysed(x, FROM_125_HZ, **options)
    monkeypatch.setattr(_decay._ReadToItsEnd, "may_hide_a_fall", lambda _: False)
    not_asked, _ = analysed(x, FROM_125_HZ, **options)
    assert found
    if together is not None:
        # The one fall, once to each band that asks.
        assert {len(falls) for falls in found} == {1}
        times = np.array(found) / fs
        np.testing.assert_allclose(times, together, atol=0.01)
        return
    assert not any(found)
    for name in ("edt", "t20", "t30", "ts", "c80", "truncation_level"):
        np.testing.assert_array_equal(getattr(asked, name), getattr(not_asked, name))


@pytest.mark.parametrize(
    ("machines", "draw"),
    [
        pytest.param(
            [(2828.0, 7000.0, 1.6), (1414.0, 2828.0, 2.2), (707.0, 1414.0, 2.6)],
            2,
            id="three octaves each at a time of its own",
        ),
        pytest.param([(1414.0, 7000.0, 1.8)], 1, id="two octaves together"),
        pytest.param([(1414.0, 7000.0, 1.8)], 4, id="two octaves together, again"),
    ],
)
def test_machines_that_stop_earlier_in_other_bands_hide_no_later_fall(
    machines: Sequence[tuple[float, float, float]], draw: int
) -> None:
    """The bands that fall together say so whatever the rest of them show.

    A decay of 1 s over a noise 50 dB under it, and machines 12 dB louder that stop one
    after another: one in the octaves under the others at 3 s, and those of the upper
    octaves before it. The 125 Hz octave shows no fall, and its Ts was 17 % to 23 % long
    where its background was not read up to the 3 s that two octaves and more show.
    """
    fs, size = 16000, 5 * 16000
    at = np.arange(size) / fs
    rng = np.random.default_rng(draw)
    alone = rng.standard_normal(size) * 10.0 ** (-3.0 * at)
    x = alone + 10.0 ** (-50.0 / 20.0) * rng.standard_normal(size)
    for low, high, until_s in [*machines, (60.0, min(m[0] for m in machines), 3.0)]:
        octave = signal.butter(6, [low, high], "bandpass", fs=fs, output="sos")
        machine = signal.sosfiltfilt(octave, rng.standard_normal(size))
        x += 10.0 ** (-38.0 / 20.0) * machine * (at < until_s)
    result, _ = analysed(x, FROM_125_HZ, fs=fs)
    without, _ = analysed(alone, FROM_125_HZ, fs=fs)
    assert result.ts[0] == pytest.approx(without.ts[0], rel=0.02)


@pytest.mark.parametrize(
    ("falls", "enough", "middle"),
    [
        pytest.param([100], 2, None, id="too few"),
        pytest.param([100, 300, 301], 2, 300, id="an earlier one"),
        pytest.param([10, 20, 25, 30, 32], 2, 31, id="the closest two"),
        pytest.param([0, 41, 42, 500, 540, 580], 3, 540, id="closest to the middle"),
        pytest.param([100, 139, 179], 3, 139, id="40 ms from the middle one"),
        pytest.param([100, 139, 179], 2, 120, id="two of them"),
        pytest.param([100, 139, 180], 3, None, id="41 ms from the middle one"),
    ],
)
def test_the_falls_of_enough_bands_are_one_within_40_ms_of_the_middle_one(
    falls: list[int], enough: int, middle: int | None
) -> None:
    """In samples at 1 kHz: what the other bands show at other times does not count."""
    found = _decay._one_fall(falls, enough, 40.0)
    assert found == middle


def test_a_record_read_with_another_offset_reads_its_bands_again() -> None:
    """What one band has the others read for it is of the offset it was asked with.

    The 125 Hz octave asks the others where their background falls, and their readings
    are kept for their turn. Read with the offset left in, each is what a record asked
    nothing before gives.
    """
    x, _ = noise_until(1.0, -50.0, 10.0, 1.6, 3.55)
    bank = auditorium._bands(16000.0, *FROM_125_HZ)
    kept = auditorium._response(x + 0.01, 16000.0)
    assert kept.offset == pytest.approx(0.01, abs=1e-4)
    assert auditorium._analysed(kept, bank, 0) is not None
    left_in = replace(kept, offset=0.0)
    fresh = replace(auditorium._response(x + 0.01, 16000.0), offset=0.0)
    for index in range(6):
        band = auditorium._analysed(left_in, bank, index)
        alone = auditorium._analysed(fresh, bank, index)
        assert band is not None
        assert alone is not None
        assert band.ends == alone.ends
        np.testing.assert_array_equal(band.integration.energy, alone.integration.energy)


@pytest.mark.parametrize("order", [(True, False, True), (False, True, False)])
def test_the_part_cut_for_one_band_is_not_the_one_its_bands_are_read_on(
    order: Sequence[bool],
) -> None:
    """A record cut at one sample for a band alone and for all of them, in either order."""
    x, _ = noise_until(1.0, -50.0, 10.0, 1.6, 3.55)
    record = auditorium._response(x, 16000.0).given
    for alone in order:
        part = record.cut_at(3 * 16000, of_one_band=alone)
        assert part.of_one_band is alone
        assert part is record.cut_at(3 * 16000, of_one_band=alone)
        assert part.x.size == 3 * 16000


@pytest.mark.parametrize("order", [range(6), range(5, -1, -1), (2, 0, 5, 1, 4, 3)])
def test_what_a_band_is_read_to_does_not_hang_on_the_bands_read_before(
    order: Sequence[int],
) -> None:
    """The bands of a record give each other one answer, whichever asks first.

    Against each band read from the record by itself, with nothing kept.
    """
    x, _ = noise_until(1.0, -50.0, 10.0, 1.6, 3.55)
    bank = auditorium._bands(16000.0, *FROM_125_HZ)
    kept = auditorium._response(x, 16000.0)
    for index in order:
        band = auditorium._analysed(kept, bank, index)
        fresh = auditorium._analysed(auditorium._response(x, 16000.0), bank, index)
        assert band is not None
        assert fresh is not None
        assert band.ends == fresh.ends
        np.testing.assert_array_equal(band.integration.energy, fresh.integration.energy)


def test_a_record_of_separate_arrivals_is_not_read_to_where_they_thin_out() -> None:
    """Arrivals with silence between them hold no background that could fall.

    A direct sound, 214 arrivals of one level, and from 1 s on a quarter as
    many weaker ones, the last of them the last sample. Read to where the
    level falls the 250 Hz octave has a Ts of 181 ms for 192 ms.
    """
    rng = np.random.default_rng(7)
    x = np.zeros(2 * 16000)
    x[800] = 1.0
    x[800 + rng.integers(1, 16000, 214)] += 0.05 * rng.choice([-1.0, 1.0], 214)
    x[800 + rng.integers(16000, 31000, 53)] += 0.007 * rng.choice([-1.0, 1.0], 53)
    x[-1] = 0.0025
    assert _decay.ends_in_arrivals(x, _decay.broadband_onset(x, 16000.0))
    for decay_filtering in ("time_reversed", "forward"):
        options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
        result, _ = analysed(x, FROM_125_HZ, **options)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(_decay, "_background_falls", lambda *_: None)
            before, _ = analysed(x, FROM_125_HZ, **options)
        for name in ("edt", "t20", "t30", "c80", "ts"):
            np.testing.assert_array_equal(getattr(result, name), getattr(before, name))


@pytest.mark.parametrize(
    ("fade_s", "depth_db"),
    [
        pytest.param(0.0, -200.0, id="gated"),
        pytest.param(0.05, -40.0, id="faded over 50 ms"),
        pytest.param(0.3, -40.0, id="faded over 300 ms"),
    ],
)
def test_a_decay_cut_over_its_background_is_no_level_that_falls(
    fade_s: float, depth_db: float
) -> None:
    """A decay of 1 s cut at 0.9 s of 1.2 s, 90 dB over its noise, is as it was."""
    n = round(1.2 * 16000)
    x, _ = decay_over_a_changing_noise(1.0, np.full(n, -90.0))
    along = (np.arange(n) - 0.75 * n) / max(fade_s * 16000, 1.0)
    x *= 10.0 ** (depth_db / 20.0 * np.clip(along, 0.0, 1.0))
    octaves = ((250.0, 4000.0), 1)
    result, _ = analysed(x, octaves, fs=16000)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_background_falls", lambda *_: None)
        before, _ = analysed(x, octaves, fs=16000)
    for name in ("edt", "t20", "t30", "c80", "ts"):
        np.testing.assert_array_equal(getattr(result, name), getattr(before, name))


def cells_of(levels: Sequence[float], draw: int | None = 0) -> _decay._Band:
    """A band of 64 cells of the given levels, in dB, each of 400 samples.

    Of noise of 2 B T = 100 in a cell, or with no scatter where ``draw`` is
    ``None``. Smoothed over one sample, so that its cells are those of the
    test, with a tail of a tenth.
    """
    power = np.repeat(10.0 ** (np.asarray(levels) / 10.0), 400)
    if draw is not None:
        scatter = np.random.default_rng(draw).chisquare(100, len(levels)) / 100.0
        power *= np.repeat(scatter, 400)
    size = power.size
    span = _decay.BandSpan(
        start=0, record_start=0, record_stop=size, guard=0, smooth=1, origin=0
    )
    smoothed = np.append(power, power[-1])
    return _decay._Band(
        q=power,
        fs=8000.0,
        span=span,
        smoothed=smoothed,
        levels=_decay._levels_of(smoothed),
        window=1,
        tail=size // 10,
        noise=float(np.mean(power[-(size // 10) :])),
        after=None,
        dynamic_range=60.0,
    )


def signal_of(band: _decay._Band) -> _decay.SquaredBand:
    """The squared signal of a band already read, for the rules that cut it."""
    return _decay.SquaredBand(band.q, band.fs, band.span, known=band)


def falls_found(
    levels: Sequence[float], draw: int | None = 0, **asked: Any
) -> set[int]:
    """The cells at which :func:`_decay._held_levels` finds a level to fall."""
    options: dict[str, Any] = {"fall_db": 5.0, "least": 4, "steady": False, **asked}
    found = _decay._held_levels(cells_of(levels, draw), 1000.0, 0, **options)
    return {round(held.sample / 400) for held in found}


def test_a_level_falls_where_it_stood_and_what_follows_lies_under_it() -> None:
    """Each condition of the rule, on cells of 100 degrees of freedom.

    A level of 40 cells that falls 8 dB is found at its fall, and one that
    falls 4 dB is not, nor one that comes back within half of its fall, one
    that dipped before to under half of it, one that falls inside the last
    tenth, a decay that keeps its rate, or a noise that fades over 12 cells.
    """
    stood = [0.0] * 40
    assert 40 in falls_found([*stood, *[-8.0] * 24])
    assert falls_found([*stood, *[-8.0] * 24]) <= {38, 39, 40}
    assert not falls_found([*stood, *[-4.0] * 24])
    assert not falls_found([*stood, *[-8.0] * 10, *[-2.0] * 6, *[-8.0] * 8])
    assert not falls_found([*[0.0] * 10, *[-8.0] * 6, *[0.0] * 24, *[-8.0] * 24])
    assert not falls_found([*[0.0] * 60, *[-8.0] * 4])
    assert not falls_found([-0.5 * cell for cell in range(64)])
    fading = np.interp(np.arange(64), [26, 52], [0.0, -10.0])
    assert not falls_found(list(fading), fall_db=10.0)


def test_a_level_holds_the_fewest_cells_it_is_asked_for() -> None:
    """Of four cells that fall 12 dB, and of three that do."""
    for size, found in ((4, {4}), (3, set())):
        levels = [*[0.0] * size, *[-12.0] * (64 - size)]
        assert falls_found(levels, None) == found
    assert not falls_found([*[0.0] * 4, *[-12.0] * 60], None, least=8)


def test_a_steady_level_moves_no_more_than_3_db() -> None:
    """A level that rises 4 dB over its cells, one that slopes 4 dB, and one of 2 dB."""
    for drift, steady in ((4.0, False), (-4.0, False), (2.0, True), (-2.0, True)):
        moving = np.linspace(0.0, drift, 40)
        levels = [*moving, *[moving[-1] - 15.0] * 24]
        asked = {"fall_db": 10.0, "least": 30}
        assert 40 in falls_found(levels, None, **asked)
        assert bool(falls_found(levels, None, steady=True, **asked)) is steady


def test_a_steady_level_spans_the_last_tenth_of_the_band_read_to_its_fall() -> None:
    """Ten cells of a level after 116 of a decay are less than a tenth of the 126.

    The band read to the fall takes its noise from its last tenth, and that
    tenth has to be the level and not the decay.
    """
    falling = np.arange(116.0, 0.0, -1.0) * 3.0
    band = cells_of([*falling, *[0.0] * 10, *[-15.0] * 34], None)
    asked: dict[str, Any] = {"fall_db": 10.0, "least": 8}
    found = _decay._held_levels(band, 1000.0, 96 * 400, steady=False, **asked)
    assert max(held.sample for held in found) == 126 * 400 - 1
    assert not _decay._held_levels(band, 1000.0, 96 * 400, steady=True, **asked)


def test_a_burst_is_no_level_that_falls() -> None:
    """One cell 12 dB over the others of the level, or 12 dB under them."""
    for step in (12.0, -12.0):
        levels = [0.0] * 40
        levels[37] = step
        burst = [*levels, *[-20.0] * 24]
        assert 40 not in falls_found(burst, None, fall_db=10.0, least=8)
        assert not _decay._holds_a_level(10.0 ** (np.array(levels) / 10.0), 100.0)
    assert _decay._holds_a_level(np.ones(8), 100.0)


def test_a_level_that_climbs_before_it_falls_is_no_level() -> None:
    """The line of a level never rises: 40 cells that climb by 14 dB stand out of it.

    Those that climb by 4 dB do not.
    """
    for climb, held in ((14.0, False), (4.0, True)):
        levels = [*np.linspace(0.0, climb, 40), *[-40.0] * 24]
        assert (40 in falls_found(levels, None, least=40)) is held


def test_what_the_filter_moves_across_a_fall_is_left_out_of_its_levels() -> None:
    """A noise that steps down 3.5 dB in the band 0.1 s before the others, or after.

    A reversed filter brings the fall forward by the samples it leaves unused at the
    end of a record, and one that rings holds it back by up to a smoothing window. The
    levels are read over 0.38 s and 0.4 s on each side, and 0.1 s of the other level
    in one of them would leave under 3 dB of the step.
    """
    fell = np.array([round(2.0 * 8000)])
    for falls_s, moved in ((1.9, {"guard": 800}), (2.1, {"smooth": 800})):
        noise = over_a_noise(3.5, falls_s)
        assert decay_held_over_a_level(noise, **moved).falls_at(fell)[0]
        assert not decay_held_over_a_level(noise, guard=0).falls_at(fell)[0]


def test_a_band_is_read_to_a_level_its_decay_lies_10_db_under() -> None:
    """A decay of 40 dB a second that meets a level 50 dB down, cut some time after.

    Where its line lies 5 dB under the level the last tenth before the cut
    is still part decay, and the level is no background yet. The line is read
    at the middle of a smoothing window that starts at the cut, 50 ms after it:
    8 dB under the level at the cut, it lies 10.8 dB under the noise there and
    8.8 dB at the cut.
    """
    fs, at = 8000, np.arange(64 * 400) / 8000.0
    band = cells_of(10.0 * np.log10(10.0 ** (-4.0 * at[::400]) + 1e-5), None)
    span = replace(band.span, smooth=800)
    band = replace(band, q=10.0 ** (-4.0 * at) + 1e-5, window=800, span=span)
    for under_db, is_under in ((5.0, False), (8.0, True), (15.0, True)):
        cut = signal_of(band).read_to(round((50.0 + under_db) / 40.0 * fs))
        assert _decay._decay_is_under(cut.band) is is_under


def decay_held_over_a_level(
    levels: Callable[[np.ndarray], np.ndarray],
    *,
    bandwidth: float = 1000.0,
    guard: int = 50,
    smooth: int = 80,
    verdict: _decay.Verdict | None = None,
) -> _decay._ReadToItsEnd:
    """A band of 4 s of a given power at 8 kHz, with no scatter, that shows no fall.

    It leads its record by 100 samples, and its filter leaves ``guard`` of the end
    unused.
    """
    fs, lead = 8000, 100
    q = levels(np.arange(4 * fs) / fs)
    span = _decay.BandSpan(
        start=0,
        record_start=0,
        record_stop=q.size,
        guard=guard,
        smooth=smooth,
        origin=0,
    )
    setup = _decay._BandSetup(
        bandwidth=bandwidth, lead=lead, guard=guard, start=0, smooth=smooth, kernel=None
    )
    read = _decay.SquaredBand(q, fs, span, verdict or _decay.Verdict())
    return _decay._ReadToItsEnd(setup, read, read, None)


def over_a_noise(
    fall_db: float,
    until_s: float,
    decays: Sequence[tuple[float, float]] = ((0.0, 1.0),),
) -> Callable[[np.ndarray], np.ndarray]:
    """Decays of a level and a time each, over a noise 60 dB down, louder at first."""

    def power(at: np.ndarray) -> np.ndarray:
        falling = [10.0 ** (db / 10.0 - 6.0 * at / t60) for db, t60 in decays]
        noise = 1e-6 * 10.0 ** (fall_db * (at < until_s) / 10.0)
        return np.asarray(np.sum(falling, axis=0) + noise)

    return power


EVERY_10_MS = np.arange(800, 32000, 80)


@pytest.mark.parametrize(
    "decays",
    [
        pytest.param([(0.0, 1.0)], id="one slope"),
        pytest.param([(0.0, 1.0), (-20.0, 3.0)], id="two slopes"),
        pytest.param([(0.0, 0.5), (-25.0, 5.0)], id="two slopes far apart"),
        pytest.param([(0.0, 0.3), (-15.0, 1.0), (-35.0, 6.0)], id="three slopes"),
    ],
)
def test_a_decay_falls_nowhere_by_more_than_it_was_falling(
    decays: list[tuple[float, float]],
) -> None:
    """A sum of decays over a steady background is convex in level."""
    band = decay_held_over_a_level(over_a_noise(0.0, 0.0, decays))
    assert not band.falls_at(EVERY_10_MS).any()
    assert not band.may_hide_a_fall()


def test_a_band_falls_where_its_background_loses_3_db() -> None:
    """A noise that steps down 4 dB and one that steps 2 dB, and the same 4 dB hidden.

    By a decay of 5 s that still stands 9 dB over the louder noise, by the last
    tenth of the band, and by the chance scatter of a band 8 Hz wide: its level over
    the 0.48 s compared stands on 8 degrees of freedom, and moves by over 2 dB.
    """
    fell = np.array([round(2.4 * 8000)])
    assert decay_held_over_a_level(over_a_noise(4.0, 2.4)).falls_at(fell)[0]
    assert decay_held_over_a_level(over_a_noise(4.0, 2.4)).may_hide_a_fall()
    assert not decay_held_over_a_level(over_a_noise(2.0, 2.4)).falls_at(fell)[0]
    hidden = over_a_noise(4.0, 2.4, [(0.0, 1.0), (-18.0, 5.0)])
    assert not decay_held_over_a_level(hidden).falls_at(fell)[0]
    narrow = decay_held_over_a_level(over_a_noise(4.0, 2.4), bandwidth=8.0)
    assert not narrow.falls_at(fell)[0]
    late = decay_held_over_a_level(over_a_noise(20.0, 3.7))
    assert not late.falls_at(np.array([round(3.7 * 8000)]))[0]


def test_a_band_is_read_to_the_fall_of_the_others_less_the_end_of_its_filter() -> None:
    """The sample they fall at, 100 later in the signal of the band, less 50.

    A reversed filter brings what follows the fall forward by the samples it leaves
    unused at the end of a record.
    """
    at = round(1.6 * 8000) - 100
    band = decay_held_over_a_level(over_a_noise(10.0, 1.6))
    short = band.to_the_fall_of_others(at)
    assert short is not None
    assert short.span.stop == at + 100 - 50
    # The level it then ends at is the noise it stood on, 50 dB down.
    assert 10.0 * math.log10(short.band.noise) == pytest.approx(-50.0, abs=0.01)


def test_a_band_its_decay_has_not_left_is_not_read_to_the_fall_of_the_others() -> None:
    """A decay of 60 dB a second, over a noise 40 dB down that stops soon after it.

    At 0.75 s the decay lies 5 dB under the noise and at 1.1 s 26 dB. The band falls
    by more than 3 dB at both, and only the second is the background its decay met.
    """
    for until_s, met in ((0.75, False), (1.1, True)):
        band = decay_held_over_a_level(over_a_noise(20.0, until_s))
        fell = round(until_s * 8000)
        assert band.falls_at(np.array([fell]))[0]
        assert (band.to_the_fall_of_others(fell - 100) is not None) is met


def test_a_band_of_a_record_that_stops_is_read_to_the_fall_as_one_decay() -> None:
    """What is read of a band up to the fall holds one decay, and it is read as one."""
    stops = _decay.Verdict(lacking=-30.0, stops=3.0)
    assert stops.kind == "stopped"
    band = decay_held_over_a_level(over_a_noise(10.0, 1.6), verdict=stops)
    short = band.to_the_fall_of_others(round(1.6 * 8000) - 100)
    assert short is not None
    assert short.verdict.kind == "decay"


@pytest.mark.parametrize("why", ["read to a stop", "cut for one band"])
def test_a_band_read_by_itself_does_not_ask_the_others(why: str) -> None:
    """A band read to a stop of its own, and one a part of the record is cut for.

    The first record of the table above, 10 dB, cut at 3 s: the 125 Hz octave of it is
    read to the fall of the others, 1.6 s, unless the record is cut for it alone or
    its recording goes on past the cut.
    """
    x, _ = noise_until(1.0, -50.0, 10.0, 1.6, 3.55)
    bank = auditorium._bands(16000.0, *FROM_125_HZ)
    whole = auditorium._response(x, 16000.0).given
    cut = whole.cut_at(3 * 16000)
    how = _decay._HowRead(
        bank, time_reversed=True, verdict=_decay.Verdict(), offset=0.0
    )

    def read_to(given: _decay.GivenRecord, source: _decay.GivenRecord) -> float:
        record = _decay._BandRecord(given, source.centred(0.0), bank, 0)
        band = _decay._BandsTogether(how).read(record)
        return (band.squared.span.stop - band.setup.lead) / 16000.0

    assert read_to(cut, cut) == pytest.approx(1.6, abs=0.05)
    if why == "read to a stop":
        assert read_to(cut, whole) == pytest.approx(3.0, abs=0.05)
    else:
        alone = replace(cut, of_one_band=True)
        assert read_to(alone, alone) == pytest.approx(3.0, abs=0.05)


def test_a_level_is_looked_for_from_the_peak_of_the_band() -> None:
    """What the band holds before its peak is no dip of the level after it."""
    levels = [*[-60.0] * 8, *[0.0] * 4, *[-20.0] * 28, *[-40.0] * 24]
    band = cells_of(levels)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay._Band, "line", None)
        patch.setattr(_decay, "_decay_is_under", lambda *_: True)
        fell = _decay._background_falls(signal_of(band), 1000.0)
    assert fell is not None
    assert abs(fell.span.stop / 400 - 40) < 2


def test_a_level_scatters_as_noise_or_more() -> None:
    """The levels about their line, against noise of the same bandwidth."""
    fall = [*[0.0] * 40, *[-20.0] * 24]
    ripple = [*[1.2 * (-1.0) ** cell for cell in range(40)], *[-20.0] * 24]
    for levels, draw, as_noise in ((fall, 0, True), (ripple, None, False)):
        band = cells_of(levels, draw)
        found = _decay._held_levels(
            band, 1000.0, 0, fall_db=10.0, least=30, steady=True
        )
        assert found
        assert {held.as_noise for held in found} == {as_noise}


def test_a_level_near_the_peak_is_a_background_only_where_it_scatters_as_noise() -> (
    None
):
    """A steady tone 25 dB under the start that stops, and a noise that does.

    T = 1 s over a noise 65 dB down. The 1 kHz octave holds a noise 25 dB
    under the start until 3 s of 9 s, and is read to there; a train of clicks
    of the same power, which a level of the band's noise does not scatter as,
    is part of the response and leaves the band as it was.
    """
    n = 9 * 16000
    clean = decay_over_a_changing_noise(1.0, np.full(n, -200.0))[1]
    floor = np.random.default_rng(10000).standard_normal(n) * 10.0 ** (-65.0 / 20.0)
    noise = np.random.default_rng(4).standard_normal(n)
    clicks = np.zeros(n)
    rng = np.random.default_rng(7)
    clicks[rng.integers(0, 3 * 16000, size=90)] = rng.standard_normal(90)
    bank = auditorium._bands(16000.0, (900.0, 1100.0), 1)
    assert bank is not None
    for added, cut in ((noise, True), (clicks, False)):
        level = added.copy()
        level[3 * 16000 :] = 0.0
        level *= 10.0 ** (-25.0 / 20.0) / np.sqrt(np.mean(level[: 3 * 16000] ** 2))
        x = clean + floor + level
        onset = _decay.broadband_onset(x, 16000.0)
        band = _decay.analyse_band(_decay.GivenRecord(x, 16000.0, onset), bank, 0)
        assert (band.ends is not None) is cut


@pytest.mark.parametrize(
    ("levels", "scatters", "falls"),
    [
        pytest.param(
            [*[-17.0] * 36, *[-30.0] * 24], "as noise", "found", id="17 dB under"
        ),
        pytest.param(
            [*[-13.0] * 36, *[-26.0] * 24], "as noise", "not found", id="13 dB under"
        ),
        pytest.param(
            [*[-37.0] * 36, *[-60.0] * 24], "as a hum", "found", id="37 dB, a hum"
        ),
        pytest.param(
            [*[-33.0] * 36, *[-60.0] * 24], "as a hum", "not found", id="33 dB, a hum"
        ),
        pytest.param(
            [*[-40.0] * 36, *[-48.5] * 24], "as noise", "not found", id="8.5 dB down"
        ),
        pytest.param(
            [*[-40.0] * 12, *[-60.0] * 48], "as noise", "found", id="12 cells"
        ),
        pytest.param(
            [*[-40.0] * 6, *[-60.0] * 54], "as noise", "not found", id="6 cells"
        ),
    ],
)
def test_a_level_is_a_background_by_where_it_stands_and_how_it_falls(
    monkeypatch: pytest.MonkeyPatch,
    levels: list[float],
    scatters: str,
    falls: str,
) -> None:
    """What is asked of a level found from the peak, four cells at 0 dB.

    It falls by 10 dB or more, holds eight cells or more, and stands 35 dB
    under the peak, or 15 dB and scatters as noise does. The band has no
    decay line of its own here, so that nothing is asked from where one meets
    the noise, and its decay lies under the level.
    """
    ripple = np.zeros(4 + len(levels))
    if scatters == "as a hum":
        ripple[4:] = 1.2 * (-1.0) ** np.arange(len(levels))
    band = cells_of(
        np.array([*[0.0] * 4, *levels]) + ripple, 0 if scatters == "as noise" else None
    )
    monkeypatch.setattr(_decay._Band, "line", None)
    monkeypatch.setattr(_decay, "_decay_is_under", lambda *_: True)
    fell = _decay._background_falls(signal_of(band), 1000.0)
    assert ("found" if fell is not None else "not found") == falls
    monkeypatch.setattr(_decay, "_decay_is_under", lambda *_: False)
    assert _decay._background_falls(signal_of(band), 1000.0) is None


def later_noise_after_a_background_that_fell() -> tuple[np.ndarray, int]:
    """T = 0.5 s, a louder noise that falls at 1.6 s, and one that starts at 2.5 s.

    The noise is 60 dB under the start, 12 dB louder until 1.6 s. At 2.5 s a
    burst of 50 ms sounds, and a noise in the 1 kHz octave runs from there to
    the end of the 4 s, 35 dB under the start.

    :return: The record, and the sample 10 ms before the burst.
    """
    fs, again = 16000, round(2.5 * 16000)
    x, _ = noise_until(0.5, -60.0, 12.0, 1.6, 4.0)
    burst = round(0.05 * fs)
    x[again : again + burst] += 0.1 * np.random.default_rng(5).standard_normal(burst)
    octave = signal.butter(4, [707.0, 1414.0], "bandpass", fs=fs, output="sos")
    low = signal.sosfilt(octave, np.random.default_rng(7).standard_normal(x.size))
    low[:again] = 0.0
    low *= 10.0 ** (-35.0 / 20.0) / np.sqrt(np.mean(low[again:] ** 2))
    return x + low, again - round(0.01 * fs)


def test_a_band_cut_at_a_later_sound_ends_where_its_background_fell_before_it() -> None:
    """The record cut before a later sound holds a background that falls of its own.

    The 2 kHz octave ends in the later noise, and is read as the record cut
    before it, whose louder noise falls 0.9 s before that cut. It is read to
    that fall: C80 and Ts are those of the decay alone in the three octaves,
    where with the level after the fall as background Ts read 0.5 ms long. The
    cuts of a closed window are held against the same samples.
    """
    x, cut = later_noise_after_a_background_that_fell()
    alone = noise_until(0.5, -60.0, 12.0, 1.6, 4.0)[1]
    octaves = ((500.0, 2000.0), 1)
    result, advisories = analysed(x, octaves, fs=16000)
    without, _ = analysed(alone, octaves, fs=16000)
    assert said(advisories, READ_AS_CUT), advisories
    np.testing.assert_allclose(result.ts, without.ts, atol=1e-4)
    np.testing.assert_allclose(result.c80, without.c80, atol=0.02)
    response = auditorium._response(x, 16000.0)
    bank = auditorium._bands(16000.0, *octaves)
    band = auditorium._analysed(response, bank, 2)
    assert band is not None
    assert band.later is not None
    assert abs(band.later.cut - cut) <= 160
    assert band.ends is not None
    assert abs(band.ends / 16000.0 - 1.6) < 0.1
    (cuts,) = auditorium._band_cuts((response,), bank, 2, (band,))
    assert cuts is not None
    assert cuts.start + cuts.held.size == band.ends


def test_a_record_that_sounds_again_does_not_count_a_noise_that_fell_before() -> None:
    """The same, over a noise that the clarity of a room of 0.3 s can hear.

    The noise is 34 dB under the start until 1.6 s and 46 dB from there to a
    burst at 2.1 s, which a noise 22 dB under the start follows. The octaves
    from 1 kHz to 4 kHz are read as the record cut before the burst: with the
    level it ends in there as background, 12 dB under the one the decay met,
    Ts read 47 ms to 61 ms for the 20 ms to 23 ms of the decay alone, and C80
    3.2 dB to 3.5 dB low.
    """
    fs, again = 16000, round(2.1 * 16000)
    x, alone = noise_until(0.3, -46.0, 12.0, 1.6, 3.6)
    x[:800] *= 0.1
    burst = again + round(0.05 * fs)
    x[again:burst] += 0.5 * np.random.default_rng(5).standard_normal(burst - again)
    x[again:] += 10.0 ** (-22.0 / 20.0) * np.random.default_rng(7).standard_normal(
        x.size - again
    )
    octaves = ((1000.0, 4000.0), 1)
    without, _ = analysed(alone, octaves, fs=fs)
    for decay_filtering in ("time_reversed", "forward"):
        options: dict[str, Any] = {"fs": fs, "decay_filtering": decay_filtering}
        result, _ = analysed(x, octaves, **options)
        np.testing.assert_allclose(result.ts, without.ts, atol=5e-4)
        np.testing.assert_allclose(result.c80, without.c80, atol=0.1)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(_decay, "_background_falls", lambda *_: None)
            before, _ = analysed(x, octaves, **options)
        assert np.all(before.ts > 2.0 * without.ts)
        assert np.all(before.c80 < without.c80 - 3.0)


def test_what_a_cut_band_holds_after_its_decay_ends_where_its_background_fell() -> None:
    """The level a later sound is asked to stand over is not diluted by the fall.

    The 1 kHz tone of the cut record drops 20 dB at 0.75 s, where the band is
    read to: after its decay it holds the power it had up to there, and not
    the mean of the two.
    """
    held = np.ones(2 * FS)
    held[round(0.75 * FS) : FS] = 0.1
    readings = readings_that_end_at(1.0, 1.0, held, met=True)
    (whole, _), met = readings.held_after_decay
    assert met
    ends = round(0.75 * FS)
    to_the_fall = replace(readings, before=replace(readings.before, ends=ends))
    (level, dof), _ = to_the_fall.held_after_decay
    np.testing.assert_allclose(level, 1.0, rtol=0.02)
    np.testing.assert_allclose(whole, 0.505, rtol=0.02)
    assert dof < to_the_fall._dof(FS // 2)


@pytest.mark.parametrize(
    ("draw", "band", "decay_filtering", "read", "clean", "before"),
    [
        (0, 4000.0, "time_reversed", 0.6705, 0.4904, 0.5147),
        (0, 4000.0, "forward", 0.6703, 0.4905, 0.5147),
        (2, 250.0, "time_reversed", 1.0909, 0.5033, 0.5712),
        (2, 250.0, "forward", 1.0727, 0.5067, 0.5710),
    ],
)
def test_a_noise_that_fades_for_seconds_is_read_as_a_slower_part(
    draw: int,
    band: float,
    decay_filtering: str,
    read: float,
    clean: float,
    before: float,
) -> None:
    """Declared: a noise that falls steadily in decibels is a slower part to the record.

    A decay of T = 0.5 s over a noise 60 dB under its start, 10 dB louder at
    first and fading from 0.6 s to 3.6 s of a record of 6 s. The noise falls
    3.3 dB a second, along a line that meets the background before the last
    tenth, as the slower part of two coupled rooms does, and T30 is flagged
    valid 37 % long at 4 kHz and at twice its value at 250 Hz, where the line
    of the one slope read it 5 % and 13 % long. Only a record of the
    background alone tells the two apart.
    """
    fading = np.clip((3.6 - np.arange(6 * 16000) / 16000) / 3.0, 0.0, 1.0)
    x, alone = decay_over_a_changing_noise(0.5, -60.0 + 10.0 * fading, draw=draw)
    octaves = ((125.0, 4000.0), 1)
    options: dict[str, Any] = {"fs": 16000, "decay_filtering": decay_filtering}
    at = [125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0].index(band)
    result, _ = analysed(x, octaves, **options)
    without, _ = analysed(alone, octaves, **options)
    assert result.t30_valid[at]
    np.testing.assert_allclose(result.t30[at], read, rtol=2e-3)
    np.testing.assert_allclose(without.t30[at], clean, rtol=2e-3)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay, "_representative_line", lambda line, *_, **__: line)
        one_slope, _ = analysed(x, octaves, **options)
    assert one_slope.t30_valid[at]
    np.testing.assert_allclose(one_slope.t30[at], before, rtol=2e-3)


def smoothed_decay(
    *parts: tuple[float, float], noise_db: float, seconds: float = 6.0
) -> np.ndarray:
    """Smoothed windows of a decay with no scatter: ``parts`` as (level in dB, T in s)."""
    t = np.arange(round(seconds * 1000)) / 1000.0
    power = np.full(t.size, 10.0 ** (noise_db / 10.0))
    for level_db, t60 in parts:
        power += 10.0 ** ((level_db - 60.0 * t / t60) / 10.0)
    return power


def drawn_again(
    line: tuple[float, float], smoothed: np.ndarray, noise_db: float
) -> tuple[float, float]:
    """:func:`_decay._representative_line` at 1 kHz with windows of 1 ms."""
    return _decay._representative_line(
        line,
        smoothed,
        1,
        1000.0,
        10.0 ** (noise_db / 10.0),
        usable=smoothed.size,
        tail=smoothed.size // 10,
    )


def test_the_line_of_a_decay_of_two_slopes_is_drawn_through_its_slower_part() -> None:
    """From 5 dB down at T = 1 s, and from 25 dB down at T = 4 s, over noise 45 dB down.

    The slower part, alone, meets the noise at (45 - 25) 4/60 = 1.333 s and
    falls 15 dB a second. The line of the first slope meets it at 0.75 s.
    """
    smoothed = smoothed_decay((0.0, 1.0), (-25.0, 4.0), noise_db=-45.0)
    slope, intercept = drawn_again((-60.0, 0.0), smoothed, -45.0)
    assert (-45.0 - intercept) / slope == pytest.approx(4.0 / 3.0, rel=0.02)
    assert slope == pytest.approx(-15.0, rel=0.08)


@pytest.mark.parametrize(
    ("parts", "seconds"),
    [
        pytest.param([(0.0, 1.0)], 6.0, id="one-slope"),
        pytest.param([(0.0, 1.0), (-42.0, math.inf)], 6.0, id="level-that-stands"),
        pytest.param([(0.0, 1.0), (-25.0, 4.0)], 1.4, id="ends-near-the-noise"),
        pytest.param([(0.0, 1.0), (-25.0, 4.0)], 0.8, id="ends-over-the-noise"),
    ],
)
def test_the_line_of_the_first_slope_is_kept_as_it_came(
    parts: list[tuple[float, float]], seconds: float
) -> None:
    """The same object where the band shows no slower part meeting the noise.

    A decay of one slope holds what its line holds. A level that stands 3 dB
    over the noise has no line that falls. A record cut before the slower
    part is 10 dB under the noise, at 2 s, does not show it there.
    """
    smoothed = smoothed_decay(*parts, noise_db=-45.0, seconds=seconds)
    line = (-60.0, 0.0)
    assert drawn_again(line, smoothed, -45.0) is line


def level_that_stops(
    *, over_db: float, stops_at: float, falls: float = 0.0
) -> np.ndarray:
    """Smoothed windows of a band that rests over a noise 45 dB down, then meets it.

    From the start of a record of 6 s, ``over_db`` over the noise and falling
    ``falls`` dB a second, to a step at ``stops_at`` s. Ripples of 0.5 dB, up
    and down in turn, keep it from fitting either of the two models exactly.
    """
    t = np.arange(6000) / 1000.0
    levels = np.where(t < stops_at, -45.0 + over_db - falls * t, -45.0)
    ripple = np.where(np.arange(t.size) // 25 % 2 == 0, 0.5, -0.5)
    return np.asarray(10.0 ** ((levels + ripple) / 10.0))


@pytest.mark.parametrize(
    ("built", "stops"),
    [
        pytest.param({"over_db": 7.0, "stops_at": 1.6}, True, id="level-that-stops"),
        pytest.param({"over_db": 5.5, "stops_at": 1.6}, True, id="over-5-db"),
        pytest.param({"over_db": 4.5, "stops_at": 1.6}, False, id="under-5-db"),
        pytest.param(
            {"over_db": 9.0, "stops_at": 1.6, "falls": 3.0}, True, id="falls-a-little"
        ),
        pytest.param(
            {"over_db": 14.0, "stops_at": 1.6, "falls": 6.0}, False, id="falls-as-half"
        ),
        pytest.param({"over_db": 7.0, "stops_at": 0.84}, False, id="stops-at-once"),
    ],
)
def test_a_level_that_stops_is_told_from_the_slower_part_of_a_decay(
    built: dict[str, float],
    *,
    stops: bool,
) -> None:
    """Two levels with a step, against a line of 12 dB a second over the noise.

    The line of the first slope meets the noise at 0.75 s and the one drawn
    again at 1.75 s, and the band is compared from the first to 2.58 s, where
    the second is 10 dB under the noise. A level that stands there and drops
    by more than 5 dB is a background that stops. One that drops by less, or
    falls at half the rate of the line, or shows only the end of the level,
    is not told from a slower part.
    """
    smoothed = level_that_stops(**built)
    first, again = (-60.0, 0.0), (-12.0, -24.0)
    noise = 10.0**-4.5
    assert _decay._stops_as_a_level(first, again, smoothed, 1, 1000.0, noise) is stops


def test_a_slower_part_is_not_a_level_that_stops() -> None:
    """The slower part of a decay of two slopes, met by its own line.

    Nor is one that stands 8 dB over the noise for its first half second and
    then follows its line down: a step fits it no better than the line does.
    """
    first, again = (-60.0, 0.0), (-12.0, -24.0)
    noise = 10.0**-4.5
    smoothed = smoothed_decay((0.0, 1.0), (-24.0, 5.0), noise_db=-45.0)
    assert not _decay._stops_as_a_level(first, again, smoothed, 1, 1000.0, noise)
    slow = smoothed_decay((-24.0, 5.0), noise_db=-45.0)
    slow[:1250] = 10.0**-3.7
    assert not _decay._stops_as_a_level(first, again, slow, 1, 1000.0, noise)


def test_six_smoothing_windows_do_not_tell_a_level_that_stops() -> None:
    """Over windows of 0.3 s the stretch compared holds six, too few to tell."""
    stopping = level_that_stops(over_db=7.0, stops_at=1.9)
    first, again = (-60.0, 0.0), (-12.0, -24.0)
    noise = 10.0**-4.5
    assert _decay._stops_as_a_level(first, again, stopping, 1, 1000.0, noise)
    assert not _decay._stops_as_a_level(first, again, stopping, 300, 1000.0, noise)


def band_sounds_before_its_background(rise_db: float | None) -> np.ndarray:
    """T = 1 s cut at 1.5 s, and a sound in the 1 kHz octave from 0.6 s on.

    Over a floor 70 dB under the start of the tail, which no band reaches
    before the record ends. The sound starts ``rise_db`` over the decay of
    that octave and falls at the same rate to the end of the record, so
    the octave sounds again before it meets its background; ``None`` leaves
    it out.
    """
    seconds = 1.5
    x = response(seconds=seconds) + white(round(seconds * FS), tail_power() * 1e-7, 99)
    if rise_db is None:
        return x
    band = signal.butter(4, [800.0, 1250.0], "bandpass", fs=FS, output="sos")
    start, size = PRE + round(0.6 * FS), round(0.8 * FS)
    fall = np.exp(-A60 * np.arange(size) / FS)
    sound = signal.sosfilt(band, white(size + FS // 10, 1.0, 24))[FS // 10 :] * fall
    octave = signal.sosfilt(band, x)[start - FS // 20 : start + FS // 20]
    held = float(np.mean(octave**2)) * 10.0 ** (rise_db / 10.0)
    x[start : start + size] += sound * math.sqrt(
        held / float(np.mean(sound[: FS // 10] ** 2))
    )
    return x


def test_a_band_that_sounds_again_before_its_background_reads_no_decay_time() -> None:
    """The 1 kHz octave rises 13 dB over its decay before it meets its background.

    ISO 3382-1:2009, 5.3.3 integrates a band up to the point where its decay
    meets the background, and this octave has none before the sound: the
    record cannot tell whether that sound belongs to the response. No decay
    time is read within 10 dB of all the octave holds from where it falls
    lowest before it, and the warning names the band, that time and the
    level there. The record without the sound reads the octave's T20 and
    T30 within 5 % of 1 s; with it, the analysis before this rule read T20
    2.15 s and T30 1.91 s there, flagged valid. The T20 of the octaves
    the sound does not reach reads within 1 % of what it reads without it,
    and the early decay time of the 1 kHz octave within 5 %. The warning says
    nothing of cutting the record there, as that of a record that sounds
    again does: the other octaves still decay then, and cut before the sound
    the record reads no valid T20 in any.
    """
    clean, quiet = analysed(band_sounds_before_its_background(None), OCTAVES)
    assert not said(quiet, BAND_RESOUNDS), quiet
    assert clean.t20_valid[3]
    assert clean.t30_valid[3]
    np.testing.assert_allclose([clean.t20[3], clean.t30[3]], 1.0, rtol=0.05)
    result, advisories = analysed(band_sounds_before_its_background(13.0), OCTAVES)
    assert not said(advisories, RESOUNDS), advisories
    named = [text for text in advisories if BAND_RESOUNDS in text]
    assert len(named) == 1, advisories
    assert re.search(r"The 1k Hz band .* falls lowest 0\.5\d\d s after", named[0]), (
        named
    )
    assert math.isnan(result.t20[3])
    assert math.isnan(result.t30[3])
    assert float(result.truncation_level[3]) > -35.0
    others = [0, 1, 4, 5]
    np.testing.assert_allclose(result.t20[others], clean.t20[others], rtol=0.01)
    np.testing.assert_allclose(result.edt[3], clean.edt[3], rtol=0.05)
    assert "can be cut" not in named[0]
    assert result.t20_valid[others].all()
    before = band_sounds_before_its_background(13.0)[: PRE + round(0.5 * FS)]
    cut, _ = analysed(before, OCTAVES)
    assert not cut.t20_valid.any()


def response_with_clicks(*, gap_ms: float) -> tuple[np.ndarray, np.ndarray]:
    """T = 1 s over a floor 45 dB under its tail, without and with two clicks.

    The clicks, 0.03 of the direct sound, come 1.6 s and 1.9 s after it.
    """
    x = response(gap_ms=gap_ms) + white(round(2.5 * FS), tail_power() * 10.0**-4.5, 99)
    clicked = x.copy()
    clicked[PRE + round(1.6 * FS)] += 0.03
    clicked[PRE + round(1.9 * FS)] += 0.03
    return x, clicked


def test_a_band_that_two_clicks_follow_reads_the_t20_it_reads_without_them() -> None:
    """Two clicks after the 250 Hz octave of a decay with no gap meets its background.

    Each click rises over the octave's background for less than the
    smoothing window, and a rise of any length after the band meets its
    background ends its decay there (ISO 18233:2006, B.5 places the
    distortion products of a sweep in the noise of a response, "where they
    can be safely discarded by windowing"). Every octave reads what the same
    record without the clicks reads, T20 1.093 s and 1.100 s at 250 Hz, and
    no band is said to sound again. The analysis before the rule of
    ``test_a_band_that_sounds_again_before_its_background_reads_no_decay_time``
    read that T20 1.210 s and 1.211 s, flagged valid, about two JNDs long;
    the branch before this reading took the clicks for a band that sounds
    again before its background and withheld it.
    """
    plain, clicked = response_with_clicks(gap_ms=0.0)
    for decay_filtering, expected in (("time_reversed", 1.0928), ("forward", 1.1005)):
        clean, quiet = analysed(plain, OCTAVES, decay_filtering=decay_filtering)
        assert not said(quiet, BAND_RESOUNDS), quiet
        assert clean.t20_valid[1]
        np.testing.assert_allclose(clean.t20[1], expected, atol=5e-5)
        result, advisories = analysed(clicked, OCTAVES, decay_filtering=decay_filtering)
        assert not said(advisories, BAND_RESOUNDS), advisories
        assert all(result.t20_valid)
        np.testing.assert_allclose(result.t20, clean.t20, rtol=1e-6)
        np.testing.assert_allclose(
            result.truncation_level, clean.truncation_level, atol=1e-6
        )


def sweep_measurement(distortion_db: float | None) -> np.ndarray:
    """T = 1 s measured with an exponential sweep through a distorting system.

    The sweep runs 4 s from 20 Hz to 20 kHz through a memoryless system with
    second-order distortion ``distortion_db`` and third-order distortion
    6 dB under it, then through the room; it is deconvolved by the inverse
    sweep and laid over a floor 90 dB under its peak. The harmonics of the
    sweep's last second fold over 24 kHz into a falling sweep, which the
    inverse sweep spreads after the direct sound.
    """
    t60, seconds = 1.0, 4.0
    room_samples = round((1.8 * t60 + 0.3) * FS)
    h = white(room_samples, 1.0, 3) * np.exp(-A60 * np.arange(room_samples) / FS / t60)
    h[0] = 30.0
    time = np.arange(round(seconds * FS)) / FS
    rate = seconds / math.log(1000.0)
    sweep = np.sin(2.0 * np.pi * 20.0 * rate * (np.exp(time / rate) - 1.0))
    sweep *= np.minimum(1.0, np.minimum(time / 0.05, (seconds - time) / 0.05))
    distorted = sweep.copy()
    if distortion_db is not None:
        distorted += 2.0 * 10.0 ** (distortion_db / 20.0) * sweep**2
        distorted += 4.0 * 10.0 ** ((distortion_db - 6.0) / 20.0) * sweep**3
    measured = signal.fftconvolve(distorted, h)
    ir = signal.fftconvolve(measured, sweep[::-1] * np.exp(-time / rate))
    peak = int(np.argmax(np.abs(ir)))
    ir = ir[peak - round((rate * math.log(4.0) + 0.1) * FS) : peak + room_samples]
    x = np.concatenate([np.zeros(PRE), ir / np.max(np.abs(ir))])
    return x + white(x.size, 1e-9, 12)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_the_folded_harmonics_of_a_sweep_sound_again_in_their_bands(
    decay_filtering: str,
) -> None:
    """A sweep measured through 20 dB of distortion: two one-third octaves sound again.

    The harmonics folded over half the sample rate rise in the 1 kHz and
    1.6 kHz one-third octaves 25 dB and more over the lowest level the band
    has fallen to, 1.6 s and 1.3 s after the direct sound, before the band
    meets its floor: the record holds a later sound there, which no decay
    time is read near. The analysis before the rule of
    ``test_a_band_that_sounds_again_before_its_background_reads_no_decay_time``
    read T30 1.054 s and 1.028 s there under either filtering, flagged valid.
    With 30 dB of distortion no band sounds again; with none, the four
    one-third octaves from 800 Hz to 1.6 kHz read T30 within 5 % of 1 s, and
    with 20 dB the T20 of each band reads within 1 % of what it reads with
    none.
    """
    thirds = ((800.0, 1600.0), 3)
    clean, quiet = analysed(
        sweep_measurement(None), thirds, decay_filtering=decay_filtering
    )
    assert not said(quiet, BAND_RESOUNDS), quiet
    assert all(clean.t30_valid)
    np.testing.assert_allclose(clean.t30, 1.0, rtol=0.05)
    _, light = analysed(
        sweep_measurement(-30.0), thirds, decay_filtering=decay_filtering
    )
    assert not said(light, BAND_RESOUNDS), light
    result, advisories = analysed(
        sweep_measurement(-20.0), thirds, decay_filtering=decay_filtering
    )
    named = sorted(
        text.split(" Hz band")[0] for text in advisories if BAND_RESOUNDS in text
    )
    assert named == ["The 1.6k", "The 1k"], advisories
    assert math.isnan(result.t30[1])
    assert math.isnan(result.t30[3])
    assert all(result.t20_valid)
    np.testing.assert_allclose(result.t20, clean.t20, rtol=0.01)


def corridor(order: int, floor_db: float) -> np.ndarray:
    """The image sources of a corridor of 20 m by 2.5 m by 3 m, with a floor."""
    computed = room.image_source_rir(
        (20.0, 2.5, 3.0), (1.5, 1.2, 1.5), (15.0, 1.3, 1.5), 0.1, fs=FS, max_order=order
    )
    x = np.concatenate(
        [np.zeros(PRE), np.asarray(computed.ir, dtype=float), np.zeros(FS)]
    )
    return x + white(x.size, float(np.max(x * x)) * 10.0 ** (floor_db / 10.0), 7)


#: The four one-third octaves of the corridor of 7 orders 50 dB over its
#: background that read up to their t1 leave its echo out of, by filtering:
#: band index, then C50 (dB), C80 (dB), D50 and Ts (s) read here and read on
#: the record without the background.
CORRIDOR_ECHO_BANDS = {
    "time_reversed": (
        (8, (17.508, 17.616, 0.98256, 0.01790), (9.691, 9.691, 0.90304, 0.03177)),
        (9, (35.859, 31.510, 0.99974, 0.01141), (12.190, 12.190, 0.94305, 0.02161)),
    ),
    "forward": (
        (9, (20.721, 20.490, 0.99160, 0.01246), (12.190, 12.190, 0.94305, 0.02161)),
        (10, (17.183, 17.163, 0.98123, 0.01857), (13.192, 13.192, 0.95424, 0.02425)),
    ),
}
#: One just noticeable difference of C50, C80, D50 and Ts.
CLARITY_JNDS = (1.0, 1.0, 0.05, 0.010)


@pytest.mark.parametrize("decay_filtering", list(CORRIDOR_ECHO_BANDS))
def test_a_band_read_up_to_its_t1_leaves_out_a_later_echo_of_its_response(
    decay_filtering: str,
) -> None:
    """The flutter echo of a corridor of 7 orders, 50 dB over its background.

    The 315 Hz to 500 Hz one-third octaves fall into the background between
    the first arrivals and the echo that comes back along the corridor, with
    which the record sounds again 0.136 s after the direct sound. Read up to
    the t1 of ISO 3382-1:2009, 5.3.3, each such band leaves the echo out of
    its late energy. Of its 16 values of C50, C80, D50 and Ts, 12 lie beyond
    one just noticeable difference of the record without the background:

    - time-reversed, 315 Hz: C50 17.51 dB, C80 17.62 dB, D50 0.983, Ts
      17.9 ms, against 9.69 dB, 9.69 dB, 0.903 and 31.8 ms without the
      background (all four beyond);
    - time-reversed, 400 Hz: 35.86 dB, 31.51 dB, 1.000 and 11.4 ms, against
      12.19 dB, 12.19 dB, 0.943 and 21.6 ms (all four beyond);
    - forward, 400 Hz: 20.72 dB, 20.49 dB, 0.992 and 12.5 ms, against the
      same 12.19 dB, 12.19 dB, 0.943 and 21.6 ms (C50 and C80 beyond);
    - forward, 500 Hz: 17.18 dB, 17.16 dB, 0.981 and 18.6 ms, against
      13.19 dB, 13.19 dB, 0.954 and 24.2 ms (C50 and C80 beyond).

    The analysis before these rules read C50 9.31 dB and 11.30 dB
    time-reversed and 11.34 dB and 12.25 dB forward, within a decibel of the
    record without the background, as did this reading before a band that
    met its background was read up to its t1. The record cannot tell an echo
    of its response from a later sound, which the same reading leaves out of
    a response heard before it.
    """
    noisy, advisories = analysed(
        corridor(7, -50.0), THIRDS, decay_filtering=decay_filtering
    )
    assert said(advisories, r"The response sounds again 0\.136 s"), advisories
    clean, _ = analysed(corridor(7, -400.0), THIRDS, decay_filtering=decay_filtering)
    beyond = 0
    for band, here, without in CORRIDOR_ECHO_BANDS[decay_filtering]:
        read = [
            float(getattr(noisy, name)[band]) for name in ("c50", "c80", "d50", "ts")
        ]
        free = [
            float(getattr(clean, name)[band]) for name in ("c50", "c80", "d50", "ts")
        ]
        np.testing.assert_allclose(read[:2], here[:2], atol=0.005)
        np.testing.assert_allclose(read[2:], here[2:], atol=1e-5)
        np.testing.assert_allclose(free[:2], without[:2], atol=0.005)
        np.testing.assert_allclose(free[2:], without[2:], atol=1e-5)
        beyond += sum(
            abs(r - f) > jnd for r, f, jnd in zip(read, free, CLARITY_JNDS, strict=True)
        )
    assert beyond == {"time_reversed": 8, "forward": 4}[decay_filtering]


def test_a_corridor_band_of_separate_clusters_reads_no_early_decay_time() -> None:
    """The 1.6 kHz one-third octave of a corridor of 7 orders, 90 dB over its background.

    Time-reversed, the band is a train of separate clusters of images, at
    74 dB, 81 dB, 95 dB and 103 dB under the peak of the record 0, 0.10 s,
    0.22 s and 0.33 s after the direct sound, with gaps under its background
    between them. The record sounds again 0.223 s after its direct sound;
    cut there, the band holds no decay line (ISO 3382-1:2009, 3.1 defines
    the decay of one response), so no decay time is read, its early decay
    time included. The analysis before these rules, and the branch before a
    rise shorter than the window ended a band's decay, read EDT 1.074 s,
    flagged valid; the corridor without the background reads 1.074 s too,
    the decay of its clusters, not of a room.
    """
    result, advisories = analysed(
        corridor(7, -90.0), THIRDS, decay_filtering="time_reversed"
    )
    assert said(advisories, r"The response sounds again 0\.223 s"), advisories
    assert result.frequencies[15] == pytest.approx(1600.0, rel=0.02)
    assert math.isnan(result.edt[15])
    assert not result.edt_valid[15]
    assert math.isnan(result.t20[15])
    assert math.isnan(result.t30[15])
    clean, _ = analysed(corridor(7, -400.0), THIRDS, decay_filtering="time_reversed")
    np.testing.assert_allclose(clean.edt[15], 1.0737, atol=5e-4)


#: The records of image sources that sound again over a background (the
#: corridor of 20 m by 2.5 m by 3 m, and a hall of 30 m by 20 m by 12 m
#: heard near its centre): orders, floor in dB, and the early decay times
#: read here over octaves, one-third octaves and broadband, both filterings.
ECHOING_IMAGE_SOURCES = {
    "corridor of 7 orders, 50 dB": ("corridor", 7, -50.0, 9),
    "corridor of 7 orders, 70 dB": ("corridor", 7, -70.0, 6),
    "corridor of 7 orders, 90 dB": ("corridor", 7, -90.0, 19),
    "corridor of 11 orders, 50 dB": ("corridor", 11, -50.0, 0),
    "corridor of 11 orders, 70 dB": ("corridor", 11, -70.0, 0),
    "corridor of 11 orders, 90 dB": ("corridor", 11, -90.0, 2),
    "corridor of 20 orders, 70 dB": ("corridor", 20, -70.0, 23),
    "corridor of 20 orders, 90 dB": ("corridor", 20, -90.0, 25),
    "hall centre of 2 orders, 50 dB": ("hall", 2, -50.0, 0),
}
#: The analyses those counts are of: octaves from 63 Hz and one-third
#: octaves from 50 Hz under both filterings, and broadband.
ECHO_ANALYSES: list[tuple[tuple[Any, int], dict[str, Any]]] = [
    (((63.0, 4000.0), 1), {}),
    (((63.0, 4000.0), 1), {"decay_filtering": "forward"}),
    (THIRDS, {}),
    (THIRDS, {"decay_filtering": "forward"}),
    (BROADBAND, {}),
]
#: The span of each decay time's evaluation range, and its margin over the
#: background (ISO 3382-1:2009, 5.3.2), in dB under the start of the curve.
EVALUATION_SPANS = {"edt": 20.0, "t20": 35.0, "t30": 45.0}


def echoing_image_sources(room_name: str, order: int, floor_db: float) -> np.ndarray:
    """The corridor of :func:`corridor`, or a hall heard near its centre."""
    if room_name == "corridor":
        return corridor(order, floor_db)
    computed = room.image_source_rir(
        (30.0, 20.0, 12.0),
        (8.0, 6.0, 1.5),
        (20.0, 12.0, 1.2),
        0.15,
        fs=FS,
        max_order=order,
    )
    x = np.concatenate(
        [np.zeros(PRE), np.asarray(computed.ir, dtype=float), np.zeros(FS)]
    )
    return x + white(x.size, float(np.max(x * x)) * 10.0 ** (floor_db / 10.0), 7)


@pytest.mark.parametrize("name", list(ECHOING_IMAGE_SOURCES))
def test_an_image_source_echo_after_the_background_withholds_the_decay_times(
    name: str,
) -> None:
    """Image sources whose echo comes back after their bands meet their background.

    Each of these records sounds again: its echo, or its next cluster of
    images, comes back after the response has met its background, and the
    record cannot tell it from a later sound (ISO 3382-1:2009, 3.1 and 5.3.3
    define the decay of one response). No decay time is read within 10 dB
    of what a band holds from there: where a band's curve does not reach the
    evaluation range of a decay time and 10 dB more under its start, that
    decay time is NaN. Over the nine records, in octaves and one-third
    octaves under both filterings and broadband, no T20 and no T30 is read,
    and 84 early decay times are; the analysis before these rules read
    424 EDT, 317 T20 and 281 T30 there, flagged valid (none of the T20 and T30 on the
    three records 50 dB over their background). The same records without
    their background read 473 EDT, 74 T20 and no T30, so most of the T20
    and all of the T30 that analysis read of the noisy records rest on the
    echo heard over the background.
    """
    room_name, order, floor_db, edts = ECHOING_IMAGE_SOURCES[name]
    x = echoing_image_sources(room_name, order, floor_db)
    read = 0
    for analysis, options in ECHO_ANALYSES:
        result, advisories = analysed(x, analysis, **options)
        assert said(advisories, RESOUNDS), advisories
        assert not np.any(result.t20_valid)
        assert not np.any(result.t30_valid)
        read += int(np.count_nonzero(result.edt_valid))
        level = np.asarray(result.truncation_level, dtype=float)
        for quantity, span in EVALUATION_SPANS.items():
            short = ~(level <= -span)
            assert np.all(np.isnan(np.asarray(getattr(result, quantity))[short]))
    assert read == edts


def short_decay_then_a_burst() -> np.ndarray:
    """A decay of T = 20 ms, then a 30 ms burst 26 dB under it 0.4 s on, 80 dB down."""
    t = np.arange(FS // 4) / FS
    decay = white(t.size, 1.0, 3) * np.exp(-A60 * t / 0.02)
    record = train(decay, [(0.0, 1.0)]) + train(noise_burst(30.0), [(0.4, 0.05)])
    return with_floor(record, -80.0)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_short_decay_read_up_to_its_t1_keeps_a_later_burst_out_of_its_clarity(
    decay_filtering: str,
) -> None:
    """A decay of T = 20 ms, then a burst, over a background 80 dB down.

    The record sounds again with the burst 0.390 s after its direct sound.
    Its bands from 200 Hz up meet their background 50 ms or 80 ms after the
    direct sound and, read up to their t1 (ISO 3382-1:2009, 5.3.3), lie
    under their noise by then: their C50, C80 and D50 are NaN, or read the
    decay alone, over 40 dB and 0.9999, under either filtering. Time-reversed,
    the branch before a rise shorter than the window ended a band's decay
    read C50 13.4 dB to 27.1 dB in the one-third octaves from 200 Hz to
    1.25 kHz, out of the burst, and the analysis before these rules 13.4 dB
    to 29.7 dB in both filterings; forward, that branch already read them
    so. The same holds of the record with a 30 ms tone at 1 kHz in place of
    the burst and of two and three such decays: 45 C50, 49 C80 and 45 D50
    of octaves and one-third octaves, time-reversed, that the branch read
    out of the later sound.
    """
    x = short_decay_then_a_burst()
    for analysis, first in ((THIRDS, 6), (OCTAVES, 1)):
        result, advisories = analysed(x, analysis, decay_filtering=decay_filtering)
        assert said(advisories, r"The response sounds again 0\.390 s"), advisories
        for name, least in (("c50", 40.0), ("c80", 40.0), ("d50", 0.9999)):
            values = np.asarray(getattr(result, name), dtype=float)[first:]
            assert np.all(np.isnan(values) | (values > least)), (name, values)
    if decay_filtering == "time_reversed":
        thirds, _ = analysed(x, THIRDS, decay_filtering=decay_filtering)
        assert np.isnan(thirds.c50[[6, 7, 8, 10, 11, 12, 13, 14, 15]]).all()


def a_response_heard_twice() -> tuple[np.ndarray, np.ndarray]:
    """T = 0.15 s with no gap, heard again 1.2 s on, over a background 60 dB down.

    With the same response alone over the same background.
    """
    first = response(t60=0.15, seconds=2.0, dr_db=0.0, gap_ms=5.0, seed=9)[PRE:]
    seconds = 1.2 + max(2.0, first.size / FS + 0.5)
    peak = float(np.max(np.abs(first)))
    alone = train(first, [(0.0, 1.0)], seconds)
    floor = white(alone.size, peak**2 * 1e-6, 99)
    return alone + train(first, [(1.2, 1.0)], seconds) + floor, alone + floor


def test_a_response_heard_twice_reads_the_clarity_of_the_first_alone() -> None:
    """The 250 Hz one-third octave of a response of T = 0.15 s heard twice.

    The record sounds again 1.175 s after its direct sound. Time-reversed,
    read up to its t1 (ISO 3382-1:2009, 5.3.3), the band reads C50 24.82 dB
    and no C80, what the first response alone over the same background
    reads: its late part after 80 ms lies under the noise. The branch before
    a rise shorter than the window ended a band's decay read C80 -0.17 dB,
    and the analysis before these rules -0.16 dB, out of the second
    response; forward, that branch already read no C80. The same response
    heard again 0.8 s on, band-passed, read C80 -0.01 dB on that branch and
    reads none here, as the first alone reads none.
    """
    twice, alone = a_response_heard_twice()
    result, advisories = analysed(twice, THIRDS, decay_filtering="time_reversed")
    assert said(advisories, r"The response sounds again 1\.175 s"), advisories
    first, _ = analysed(alone, THIRDS, decay_filtering="time_reversed")
    assert result.frequencies[7] == pytest.approx(250.0, rel=0.02)
    assert math.isnan(result.c80[7])
    assert math.isnan(first.c80[7])
    np.testing.assert_allclose(result.c50[7], 24.819, atol=0.005)
    np.testing.assert_allclose(result.c50[7], first.c50[7], atol=1e-6)


def dropped_out() -> np.ndarray:
    """T = 1 s with no gap, a floor 60 dB under its tail, two dropouts of 15 ms."""
    x = response(gap_ms=0.0) + white(round(2.5 * FS), tail_power() * 1e-6, 99)
    for at in (0.3, 0.5):
        x[PRE + round(at * FS) : PRE + round((at + 0.015) * FS)] = 0.0
    return x


@pytest.mark.parametrize(
    "x",
    [
        pytest.param(dropped_out, id="two dropouts of 15 ms"),
        pytest.param(
            lambda: response_with_clicks(gap_ms=10.0)[1], id="two clicks after a gap"
        ),
        *(
            pytest.param(
                lambda floor_db=floor_db: corridor(15, floor_db),
                id=f"corridor of 15 orders, floor {floor_db} dB",
            )
            for floor_db in (-50.0, -70.0, -90.0)
        ),
    ],
)
@pytest.mark.parametrize("analysis", [OCTAVES, THIRDS], ids=["octaves", "thirds"])
def test_what_falls_back_to_its_decay_does_not_sound_again(
    x: Callable[[], np.ndarray], analysis: tuple[tuple[float, float], int]
) -> None:
    """A dropout, clicks heard after a gap, the echoes of a corridor: no band sounds again.

    A dropout falls under the decay and the band comes back to its line; two
    clicks 45 dB under the decay of a response with a gap after its direct
    sound, and the flutter of a corridor of image sources, never stand 10 dB
    over the line a band follows for longer than the window.
    """
    _, advisories = analysed(x(), analysis)
    assert not said(advisories, BAND_RESOUNDS), advisories


def test_a_band_that_falls_through_its_background_does_not_sound_again() -> None:
    """Six decaying tones with no noise, cut 5 s on: no band sounds again.

    The 5 kHz one-third octave holds the edges of the 4 kHz tone, which
    falls 60 dB in 0.85 s. Time-reversed, it falls 364 dB under its maximum,
    28 dB under the noise the analysis reads for it, and then rises 110 dB
    over that in the last 30 ms, where the step the record ends on rings in
    the reversed filter. A band 10 dB or more under its background has met
    it: it reads T20 0.85 s, flagged valid, as it did before the rule.
    """
    time = np.arange(5 * FS) / FS
    x = sum(
        np.sin(2.0 * np.pi * f * time) * np.exp(-A60 * time / t)
        for f, t in zip(
            (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0),
            (1.40, 1.30, 1.20, 1.10, 1.00, 0.85),
            strict=True,
        )
    )
    result, advisories = analysed(
        np.asarray(x), ((100.0, 5000.0), 3), decay_filtering="time_reversed"
    )
    assert not said(advisories, BAND_RESOUNDS), advisories
    assert result.t20_valid[-1]
    np.testing.assert_allclose(result.t20[-1], 0.85, rtol=0.01)


#: A smoothed band for the tests of :func:`_decay._meets_background`, in dB
#: over its noise: a direct sound that falls to the noise, a gap at it, the
#: reverberation from 40 dB falling to it again at sample 169, then three
#: windows at the noise.
_MEETING_NOISE, _MEETING_WINDOW = 1.0, 10
_MEETING_DB = np.concatenate(
    [
        np.linspace(60.0, 0.0, 50),
        np.zeros(20),
        np.linspace(40.0, 0.0, 100),
        np.zeros(30),
    ]
)
#: Where the reverberation of :data:`_MEETING_DB` meets the noise.
_MEETING_AT = 169


def _smoothed(levels_db: np.ndarray) -> np.ndarray:
    """``levels_db`` as powers, exactly at the noise where it reads 0 dB."""
    smoothed = 10.0 ** (levels_db / 10.0) * (1.0 + 1e-9)
    smoothed[np.flatnonzero(levels_db == 0.0)] = _MEETING_NOISE
    return smoothed


def _meets(levels_db: np.ndarray, after: int, **cut: bool) -> int:
    levels = _decay._levels_of(_smoothed(levels_db))
    return _decay._meets_background(
        levels, 0, _MEETING_WINDOW, _MEETING_NOISE, after, **cut
    )


def test_a_decay_meets_its_background_only_after_the_record_does() -> None:
    """A band's fall to its noise ends its line only past the record's own.

    In the gap after a direct sound the band falls to its noise and rises
    again with the reverberation, before the decay of the record has met
    its noise: that is no meeting. After it, a rise that stays 10 dB over
    the noise for longer than the window is a later sound.
    """
    later = np.concatenate([_MEETING_DB, np.full(_MEETING_WINDOW + 1, 20.0)])
    assert _meets(later, 300) == later.size
    assert _meets(later, 100) == _MEETING_AT


def test_a_short_rise_before_the_last_half_window_ends_the_decay() -> None:
    """A click after the band meets its background is no part of its decay.

    A rise 20 dB over the noise for one window, then the noise again: the
    distortion products of a sweep and a click are such rises
    (ISO 18233:2006, B.5). The line ends where the band met its noise, at
    sample 169, not at sample 210 past the click, where the analysis read
    through any rise no longer than the window.
    """
    click = np.concatenate(
        [_MEETING_DB, np.full(_MEETING_WINDOW, 20.0), np.zeros(_MEETING_WINDOW)]
    )
    assert _meets(click, 100) == _MEETING_AT


def test_a_short_rise_in_the_last_half_window_of_a_record_is_read_through() -> None:
    """A rise that starts under ``window // 2`` samples from the end is read.

    There a reversed band filter starts on the record's last sample. The
    rise that starts ``window // 2`` samples before the end still ends the
    decay where the band met its noise; one sample later it is read through,
    to the end of the band.
    """
    half = _MEETING_WINDOW // 2
    at_the_edge = np.concatenate([_MEETING_DB, np.full(half, 20.0)])
    assert _meets(at_the_edge, 100) == _MEETING_AT
    inside = np.concatenate([_MEETING_DB, np.full(half - 1, 20.0)])
    assert _meets(inside, 100) == inside.size
    assert _meets(inside, 100, cut=False) == inside.size


def test_a_band_cut_where_the_record_sounds_again_ends_at_its_last_rise() -> None:
    """Cut short of the record, a rise in its last half window is the later sound.

    The band a record that sounds again holds before it does is cut there,
    and a rise at the cut is that sound: the same rise the uncut record
    reads through ends the decay where the band met its noise.
    """
    inside = np.concatenate([_MEETING_DB, np.full(_MEETING_WINDOW // 2 - 1, 20.0)])
    assert _meets(inside, 100, cut=True) == _MEETING_AT


@pytest.mark.parametrize(
    ("at", "length"),
    [
        pytest.param(205, _MEETING_WINDOW, id="at once, for a window"),
        pytest.param(227, _MEETING_WINDOW // 2 - 1, id="at the cut"),
    ],
)
def test_a_continued_decay_is_not_drawn_through_a_rise_after_its_background(
    at: int, length: int
) -> None:
    """The decay a band still holds is fitted before any rise after its meeting.

    A band falls 60 dB over its noise along one line and meets it, and then
    rises 30 dB over it, for a window, or for less at the end of what it
    holds before the later sound, where the record is cut. Its continued
    decay is that of the band that never rises: 300 dB/s, 69.1 1/s.
    """
    fs, resume = 1000.0, 240
    levels = np.concatenate([np.linspace(60.0, 0.0, 201), np.zeros(200)])
    risen = levels.copy()
    risen[at : at + length] = 30.0
    assert at + length <= resume - _MEETING_WINDOW + 1
    size = levels.size + _MEETING_WINDOW - 1
    span = _decay.BandSpan(
        start=0, record_start=0, record_stop=size, guard=0, smooth=1, origin=0
    )
    drawn = []
    for smoothed in (_smoothed(risen), _smoothed(levels)):
        band = _decay._Band(
            q=np.ones(size),
            fs=fs,
            span=span,
            smoothed=smoothed,
            levels=_decay._levels_of(smoothed),
            window=_MEETING_WINDOW,
            tail=size // 10,
            noise=_MEETING_NOISE,
            after=200,
            dynamic_range=60.0,
        )
        line = band.line_before(resume)
        assert line is not None
        drawn.append(_decay._continued_decay(band, line, resume))
    found, expected = drawn
    assert found is not None
    assert expected is not None
    np.testing.assert_allclose(found, expected, rtol=1e-12)
    np.testing.assert_allclose(found[1], 30.0 * math.log(10.0), rtol=1e-3)


def test_a_sample_two_later_sounds_share_is_counted_once() -> None:
    """Two later sounds less than a smoothing window apart overlap.

    Each is the stretch its smoothed windows span, so the samples between
    two close sounds can lie in both. What a band holds of them is what it
    holds of the one stretch they cover, its noise and its own decay taken
    off once too.
    """
    increments = np.random.default_rng(8).standard_normal(500) ** 2
    for continued in ((0.0, math.nan, 0), (0.4, 30.0, 90)):
        parts, covered, inside = (
            _decay._later_energy(increments, FS, spans, 0.1, continued=continued)
            for spans in (
                ((100, 220), (210, 400)),
                ((100, 400),),
                ((100, 400), (210, 300)),
            )
        )
        np.testing.assert_allclose([parts, inside], covered, rtol=1e-12)


def plateau_until_it_sounds_again(plateau_db: float) -> np.ndarray:
    """T = 0.3 s, then the 125 Hz octave held until a burst 3.4 s on.

    Over white noise 60 dB under the start of the tail. From 50 ms after the
    direct sound the 125 Hz octave holds a noise ``plateau_db`` under the
    start of the tail, fading 1 dB/s, which ends with the burst: under the
    broadband background, and over the share of it that octave holds.
    """
    x = response(t60=0.3, seconds=5.0)
    power = tail_power(0.3)
    x = x + white(x.size, power * 1e-6, 22)
    band = signal.sosfilt(
        signal.butter(4, [90.0, 180.0], "bandpass", fs=FS, output="sos"),
        white(x.size, 1.0, 24),
    )
    first, last = PRE + round(0.05 * FS), round(3.4 * FS)
    envelope = np.zeros(x.size)
    envelope[first:last] = 10.0 ** (-np.arange(last - first) / FS / 20.0)
    edge = round(0.02 * FS)
    envelope[first : first + edge] *= np.hanning(2 * edge)[:edge]
    envelope[last - edge : last] *= np.hanning(2 * edge)[edge:]
    band *= math.sqrt(power * 10.0 ** (plateau_db / 10.0)) / np.std(band)
    x = x + band * envelope
    x[last : last + round(0.03 * FS)] += white(round(0.03 * FS), power * 10**-4.5, 25)
    return x


@pytest.mark.parametrize("plateau_db", [-72.0, -66.0])
def test_a_band_that_sounds_again_is_read_to_where_the_noise_it_held_falls(
    plateau_db: float,
) -> None:
    """The 125 Hz octave meets the noise it holds, which stops with the burst.

    That noise is the background its decay meets (ISO 3382-1:2009, 5.3.3), and
    the octave reads as the record that ends in it, which is the same record cut
    in the middle of the burst: T20, T30 and the level of the tail C. At -66 dB
    that level leaves no T30 in either. Read to the background after the burst, a
    tail 43.2 dB under the whole energy withheld the T30 at -72 dB, and T20 read
    1.04 s at -66 dB for T = 0.3 s.
    """
    x = plateau_until_it_sounds_again(plateau_db)
    result, advisories = analysed(x, OCTAVES)
    cut, _ = analysed(x[: PRE + round(3.33 * FS)], OCTAVES)
    assert said(advisories, RESOUNDS), advisories
    assert result.t20_valid[0]
    assert cut.t20_valid[0]
    np.testing.assert_allclose(result.t20[0], cut.t20[0], rtol=2e-3)
    assert result.t30_valid[0] == cut.t30_valid[0] == (plateau_db < -70.0)
    np.testing.assert_allclose(result.t30[0], 0.3, rtol=0.01)
    np.testing.assert_allclose(
        result.truncation_level[0], cut.truncation_level[0], atol=0.1
    )


def test_a_band_held_until_the_record_sounds_again_keeps_clear_of_its_tail() -> None:
    """The 125 Hz octave falls through its line and holds a plateau to the burst.

    The record sounds again, and the octave, which is not shown to meet its noise
    before the burst, is integrated whole to its last sample. Read as one
    decay of the whole record, as 5.3.3 reads a record that does not sound
    again, its line meets its noise and adds a tail C 38.4 dB under its whole
    energy, and its T30 keeps 10 dB clear of it: none is read. Integrated whole
    with no such floor, it read the plateau as its decay, T30 14.76 s for
    T = 0.3 s, flagged valid, as an outdoor site of OpenAIR's Koli National Park
    read T30 17.7 s in its 63 Hz octave where OpenAIR prints 0.18 s.
    """
    result, advisories = analysed(plateau_until_it_sounds_again(-68.0), OCTAVES)
    assert said(advisories, RESOUNDS), advisories
    assert math.isnan(result.t30[0])
    assert not result.t30_valid[0]
    np.testing.assert_allclose(result.truncation_level[0], -38.4, atol=0.1)
    assert result.t20_valid[0]
    np.testing.assert_allclose(result.t20[0], 0.3, rtol=0.1)


def held_until_it_stops(
    t60: float, first_t: float, held_db: float, seed: int
) -> tuple[np.ndarray, np.ndarray]:
    """A decay over a background 70 dB down, and a noise held for part of it.

    :param t60: Reverberation time in s; the noise lasts to 2.4 times it.
    :param first_t: Where the noise starts, in reverberation times.
    :param held_db: Its level re the start of the decay. It enters
        ``held_db + 60 first_t`` dB over the decay.
    :return: The record, and the same draw of the decay and the background with no
        held noise.
    """
    rng = np.random.default_rng(300 + seed)
    pre, size = round(0.25 * FS), round((3.0 * t60 + 2.0) * FS)
    x = np.zeros(pre + size)
    x[pre:] = rng.standard_normal(size) * np.exp(-A60 * np.arange(size) / FS / t60)
    x[pre] = 3.0
    x += white(x.size, 1e-7, 600 + seed)
    first, last = pre + round(first_t * t60 * FS), pre + round(2.4 * t60 * FS)
    held = np.zeros(x.size)
    held[first:last] = white(last - first, 10.0 ** (held_db / 10.0), 900 + seed)
    return x + held, x


@pytest.mark.parametrize("held_db", [-60.0, -50.0, -40.0])
@pytest.mark.parametrize("first_t", [0.8, 1.0, 1.2])
@pytest.mark.parametrize("t60", [0.6, 2.0])
def test_a_sound_held_after_the_decay_is_not_read_as_its_tail(
    t60: float, first_t: float, held_db: float
) -> None:
    """A noise that enters over the decay, keeps its level and stops.

    No octave from 125 Hz to 8 kHz of this draw reads a valid T20 or T30 more than
    5 % from those of the same draw without the noise. The 5.3.3 line of
    ISO 3382-1:2009 meets the background each octave shows, the held noise where it is
    over the one of the record. Integrated to the stop as a decay the record cuts
    there, T20 read up to 2.9 times and T30 1.7 times as long, flagged valid and with
    no advisory. Other draws leave the 125 Hz T20 long
    (:func:`test_a_held_sound_that_bends_the_line_of_a_low_octave_leaves_no_long_t20`).
    """
    x, alone = held_until_it_stops(t60, first_t, held_db, 0)
    octaves = ((125.0, 8000.0), 1)
    result, _ = analysed(x, octaves)
    truth, _ = analysed(alone, octaves)
    assert truth.t20_valid.all()
    assert truth.t30_valid.all()
    for name in ("t20", "t30"):
        valid = getattr(result, f"{name}_valid")
        np.testing.assert_allclose(
            getattr(result, name)[valid], getattr(truth, name)[valid], rtol=0.05
        )
        # 10 dB over the background, what is held leaves the T30 range clear.
        assert valid.all() or held_db > -60.0


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Not reached: a noise that enters 32 dB over a decay of 0.6 s bends the line "
        "of the 125 Hz octave, and the shortest gap before a later sound is read from "
        "that line: the octave is not shown to sound again, and its T20 reads 17 % "
        "long, flagged valid, in a record whose six other octaves are named"
    ),
)
def test_a_held_sound_that_bends_the_line_of_a_low_octave_leaves_no_long_t20() -> None:
    """The next draw of a record above, with the noise at 1.2 T, 40 dB down."""
    x, alone = held_until_it_stops(0.6, 1.2, -40.0, 1)
    result, _ = analysed(x, OCTAVES)
    truth, _ = analysed(alone, OCTAVES)
    long = abs(result.t20[0] / truth.t20[0] - 1.0) > 0.05
    assert not (result.t20_valid[0] and long)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_a_stop_no_band_was_read_to_is_not_said_to_shorten_them(seed: int) -> None:
    """A noise held 30 dB down from 0.5 T of a decay of 0.6 s on, that stops.

    It is the background every octave meets, 26 dB to 30 dB under its peak: the
    range is what each lacks, and an advisory says so. None is read to the stop, so
    nothing says that the response stops there.
    """
    x, _ = held_until_it_stops(0.6, 0.5, -30.0, seed)
    result, advisories = analysed(x, ((125.0, 8000.0), 1))
    assert not result.t30_valid.any()
    assert said(advisories, "before its noise floor"), advisories
    assert not said(advisories, STOPPED), advisories


@pytest.mark.parametrize(("gated_t", "seed"), [(0.7, 1), (0.9, 2)])
def test_a_decay_gated_over_its_background_keeps_that_background(
    gated_t: float, seed: int
) -> None:
    """The level that falls at a gate can be the decay itself.

    T = 2 s, gated by 60 dB over a noise that lies 6 dB under the decay there in the
    4 kHz octave and 30 dB in the others. The level of that octave falls at the gate,
    but its decay does not lie under it. Its background is what follows (ISO
    3382-1:2009, 5.3.3), and T20 and the dynamic range are those of the same decay
    over the same noise with no gate. Read to the gate, the octave took the end of
    its own decay for its background, and the range fell 10 dB short.
    """
    t60, octaves = 2.0, ((1000.0, 5000.0), 1)
    n, rng = round(1.4 * t60 * FS), np.random.default_rng(seed)
    x = np.zeros(PRE + n)
    x[PRE:] = rng.standard_normal(n) * np.exp(-A60 * np.arange(n) / FS / t60)
    x[PRE] = 3.0
    at_the_gate = 10.0 ** (-3.0 * gated_t)
    noise = 10.0 ** (-30.0 / 20.0) * rng.standard_normal(x.size)
    octave = signal.butter(4, (2800.0, 5700.0), "band", fs=FS, output="sos")
    loud = signal.sosfiltfilt(octave, rng.standard_normal(x.size))
    noise = at_the_gate * (noise + 10.0 ** (-6.0 / 20.0) * loud)
    gated = x.copy()
    gated[PRE + round(gated_t * t60 * FS) :] *= 1e-3
    result, _ = analysed(gated + noise, octaves)
    whole, _ = analysed(x + noise, octaves)
    np.testing.assert_allclose(result.t20, whole.t20, rtol=2e-3)
    np.testing.assert_allclose(
        result.dynamic_range[2], whole.dynamic_range[2], atol=1.0
    )


def decay_that_stands_and_falls_on(
    stands_s: float, background: float, rumble_rms: float, seed: int
) -> tuple[np.ndarray, float]:
    """A decay with a slower part that fluctuates, and a rumble long after it.

    T = 0.8 s to 46 dB down, then a level whose power moves 3 dB up and down every
    40 ms, more than noise of an octave scatters, and from 14 dB under it the first
    rate again. The rumble starts at 2 s and holds nothing of the 4 kHz octave.

    :param stands_s: How long the level stands, in s.
    :param background: Power of a steady noise over that the decay starts with.
    :param rumble_rms: Its rms value over that the decay starts with.
    :return: The record, and the T30 of the squared response this envelope
        integrates to, in s.
    """
    n = round(2.6 * FS)
    at = np.arange(n) / FS
    first = 46.0 / 60.0 * 0.8
    last = first + stands_s
    swing = np.where(np.floor((at - first) / 0.04) % 2 > 0.5, 3.0, -3.0)
    after = -60.0 - 60.0 * (at - last) / 0.8
    level = np.where(at < last, -46.0 + swing, after)
    level = np.where(at < first, -60.0 * at / 0.8, level)
    power = 10.0 ** (level / 10.0)
    curve = 10.0 * np.log10(np.cumsum(power[::-1])[::-1] / np.sum(power))
    read = (curve <= -5.0) & (curve >= -35.0)
    t30 = -60.0 / np.polyfit(at[read], curve[read], 1)[0]
    rng = np.random.default_rng(seed)
    x = np.zeros(PRE + n)
    x[PRE:] = np.sqrt(power + background) * rng.standard_normal(n)
    x[PRE] = 3.0
    low = signal.butter(4, 200.0, "low", fs=FS, output="sos")
    rumble = signal.sosfiltfilt(low, rng.standard_normal(round(0.3 * FS)))
    rumble *= np.hanning(rumble.size)
    begins = PRE + round(2.0 * FS)
    x[begins : begins + rumble.size] += rumble_rms * rumble / np.std(rumble)
    return x, float(t30)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_a_slower_part_that_fluctuates_is_not_taken_for_a_background(seed: int) -> None:
    """A level that stood for less than the decay takes to fall 60 dB is part of it.

    It stands for 0.44 s of the 0.8 s, far over the background: read to where it
    falls, T30 read 0.77 s to 0.79 s or none, for 0.877 s.
    """
    x, t30 = decay_that_stands_and_falls_on(0.44, 1e-10, 0.01, seed)
    result, advisories = analysed(x, ((2000.0, 5000.0), 1))
    assert said(advisories, RESOUNDS), advisories
    assert result.t30_valid[1]
    np.testing.assert_allclose(result.t30[1], t30, rtol=0.03)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_nor_is_one_that_falls_near_the_background_of_the_record(seed: int) -> None:
    """Nor where the line of the decay stands 10 dB over the background by then.

    The level stands for 0.6 s and the background lies 12 dB under it: read to where
    it falls, T30 was 21 % to 23 % short, flagged valid.
    """
    x, t30 = decay_that_stands_and_falls_on(0.6, 10.0**-5.8, 0.03, seed)
    result, advisories = analysed(x, ((2000.0, 5000.0), 1))
    assert said(advisories, RESOUNDS), advisories
    assert result.t30_valid[1]
    np.testing.assert_allclose(result.t30[1], t30, rtol=0.05)


@pytest.mark.parametrize("seed", [0, 12, 13])
def test_nor_is_one_read_to_the_fall_the_other_octaves_show(seed: int) -> None:
    """Nor where other octaves take the level for a background and fall with it.

    The level falls in every octave at once. Of the four, those at 2 kHz and 4 kHz
    pass it over as a part of their decay: read to the fall the other two show, T30
    was 10 % to 12 % short in both, flagged valid in one of them or in both.
    """
    x, t30 = decay_that_stands_and_falls_on(0.44, 10.0**-5.8, 0.03, seed)
    result, advisories = analysed(x, ((500.0, 4000.0), 1))
    assert said(advisories, RESOUNDS), advisories
    assert np.all(result.t30_valid[2:])
    np.testing.assert_allclose(result.t30[2:], t30, rtol=0.05)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
@pytest.mark.parametrize("limit", [None, -40.0])
def test_a_band_with_its_own_background_is_not_integrated_to_the_stop(
    limit: float | None, decay_filtering: str
) -> None:
    """Whatever its filters and wherever its integration stops.

    The noise held 50 dB under the start of a decay of 0.6 s from 0.48 s on is the
    background of the octaves from 500 Hz to 2 kHz: T30 is that of the same draw
    without it, integrated the same way. An integral that stops at a limit has no
    tail, and T30 read to -40 dB is 2 % short in both.
    """
    x, alone = held_until_it_stops(0.6, 0.8, -50.0, 0)
    read, truth = (
        room.decay_time(
            record,
            FS,
            limits=(500.0, 2000.0),
            evaluation_range=(-5.0, -35.0),
            integration_limit=limit,
            decay_filtering=decay_filtering,
        ).times
        for record in (x, alone)
    )
    np.testing.assert_allclose(read, truth, rtol=0.02)


def test_the_sound_that_withholds_a_decay_time_is_named_and_not_the_stop() -> None:
    """One cause gives one advisory in each band, and it is the one that applies.

    A noise that enters 32 dB over the decay and stops leaves no octave a T20: each
    keeps 10 dB clear of what it holds of that noise, more than the record lacks
    after the stop. The octaves that sound again are named for it, at each call,
    and nothing says that the stop took their times away.
    """
    x, _ = held_until_it_stops(0.6, 1.2, -40.0, 0)
    for _ in range(2):
        result, advisories = analysed(x, ((250.0, 8000.0), 1))
        assert not result.t20_valid.any()
        assert not result.t30_valid.any()
        assert len(advisories) == 6
        assert all(BAND_RESOUNDS in text for text in advisories)


def rumble_while_it_decays() -> np.ndarray:
    """T = 2 s, and a rumble in the 125 Hz octave 1.5 s on, while the decay goes on.

    Over a background low-passed at 200 Hz, 38 dB under the start of the
    tail, which the broadband response meets 1.34 s after the direct
    sound, and white noise 120 dB under the tail. The rumble, a Hann-shaped
    sixth of a second of noise from 90 Hz to 180 Hz, stands 20 dB over that
    background; the octaves from 500 Hz up hold none of it and still fall
    along their line when it starts, 45 dB under their start.
    """
    x = response(t60=2.0, seconds=4.0)
    low = signal.sosfilt(
        signal.butter(4, 200.0, "lowpass", fs=FS, output="sos"), white(x.size, 1.0, 21)
    )
    x = x + low * math.sqrt(1e-7) / np.std(low) + white(x.size, 1e-12, 22)
    span = FS // 6
    rumble = signal.sosfilt(
        signal.butter(4, [90.0, 180.0], "bandpass", fs=FS, output="sos"),
        white(x.size, 1.0, 23),
    )[:span]
    rumble *= math.sqrt(1e-5) / np.std(rumble) * np.hanning(span)
    start = round(1.5 * FS)
    x[start : start + span] += rumble
    return x


def test_a_band_still_decaying_when_the_record_sounds_again_keeps_its_t30() -> None:
    """The octaves from 500 Hz up hold none of the rumble that follows the decay.

    The record sounds again, and no decay time is read within 10 dB of what
    a band holds from there; but what the octaves from 500 Hz to 4 kHz hold
    from there is their own decay, which still follows its line, less 45 dB
    under their start: the decay continued holds it all, and none of it is
    the later sound. Taken for the later sound, it withheld their T30, read
    2.00 s within 2 % here and by the analysis that read the record as one
    decay (1.963 s at 500 Hz); a measured hall, C4DM's Great Hall, lost its
    T30 at 500 Hz to 2 kHz the same way to a rumble 1.5 s on in its 125 Hz
    octave. The 125 Hz and 250 Hz octaves, which hold the rumble, read none.
    """
    result, advisories = analysed(rumble_while_it_decays(), OCTAVES)
    assert said(advisories, RESOUNDS), advisories
    assert result.t30_valid[2:].all()
    np.testing.assert_allclose(result.t30[2:], 2.0, rtol=0.02)
    assert np.isnan(result.t30[:2]).all()


def decay_at(fs: float, t60: float, seconds: float, seed: int) -> np.ndarray:
    """A direct impulse 50 ms in and a diffuse tail 5 ms later, at ``fs``."""
    n = round(seconds * fs)
    x = np.zeros(n)
    onset = round(0.05 * fs)
    x[onset] = 1.0
    start = onset + round(0.005 * fs)
    t = np.arange(n - start) / fs
    power = 10.0**0.6 * (1.0 - math.exp(-2.0 * A60 / t60 / fs))
    x[start:] = (
        math.sqrt(power)
        * np.random.default_rng(seed).standard_normal(t.size)
        * np.exp(-A60 * t / t60)
    )
    return x


def test_an_early_decay_time_keeps_clear_of_the_decay_a_band_lacks() -> None:
    """A band that leaves its line at the end of the record adds no tail.

    Under a 50 Hz hum 50 dB under the peak of a decay of T = 1 s, the
    one-third octaves of 100 Hz and 126 Hz lie 10 dB or more under their
    line at the end of the record, and add no tail C: the tail they would
    have added is the decay the record lacks, and no EDT is read within
    10 dB of it, as no T20 or T30 is. With no floor in its place the early
    curve read EDT 2.030 s and 0.838 s there, flagged valid, for the 1.390 s
    and 0.721 s the record reads without the hum; so did the 100 Hz
    one-third octave of OpenAIR's Terry's Factory Warehouse, 94.1 s, and
    Creswell Crags across the water, 5.86 s at 63 Hz where OpenAIR prints
    1.02 s for the space.
    """
    fs = 96000.0
    x = decay_at(fs, 1.0, 2.5, 3)
    time = np.arange(x.size) / fs
    hum = math.sqrt(2.0) * np.sin(2.0 * np.pi * 50.0 * time) + white(x.size, 0.01, 99)
    hum *= math.sqrt(float(np.max(x * x)) * 1e-5) / np.std(hum)
    result, _ = analysed(x + hum, ((100.0, 5000.0), 3), fs=fs)
    assert not result.edt_valid[:2].any()
    assert np.isnan(result.edt[:2]).all()
    assert np.isnan(result.t20[:2]).all()


def faded_and_stopped() -> tuple[np.ndarray, np.ndarray]:
    """T = 0.5 s over a background 70 dB down, faded out from 0.25 s, and whole.

    The fade is the second half of a 100 ms Hann window, ending the record
    0.30 s in with no zeros after it.
    """
    x = decay_at(FS, 0.5, 2.5, 3)
    x = x + math.sqrt(float(np.max(x * x)) * 1e-7) * np.random.default_rng(
        99
    ).standard_normal(x.size)
    start, length = round(0.25 * FS), round(0.05 * FS)
    faded = x[: start + length].copy()
    faded[start:] *= 0.5 * (1.0 + np.cos(np.pi * np.arange(length) / length))
    return np.trim_zeros(faded, "b"), x


def test_a_stopped_band_that_does_not_end_in_its_background_keeps_its_noise() -> None:
    """The last tenth of a low band of a faded record is its own sound.

    The broadband response ends in its background, so the record reads as
    a decay that stops; the one-third octaves of 100 Hz and 126 Hz end in
    the window and in their own ringing, 15 dB to 22 dB under their peak,
    not in the background 70 dB down. That last tenth is no noise to take
    off: their noise lies more than 10 dB over what they hold before the
    direct sound. Taken off every sample to the stop, it read C50 12.28 dB
    at 100 Hz, and C50, C80 and D50 NaN at 126 Hz, where the record whole
    reads 6.51 dB, and 9.44 dB, 11.28 dB and 0.898.
    """
    faded, whole = faded_and_stopped()
    cut, advisories = analysed(faded, ((100.0, 5000.0), 3))
    full, _ = analysed(whole, ((100.0, 5000.0), 3))
    assert said(advisories, STOPPED), advisories
    for name, tolerance in (("c50", 0.1), ("c80", 0.1), ("d50", 0.003)):
        np.testing.assert_allclose(
            getattr(cut, name)[:2], getattr(full, name)[:2], atol=tolerance
        )
    np.testing.assert_allclose(cut.ts[:2], full.ts[:2], atol=0.001)


def low_band_to_the_end() -> np.ndarray:
    """T = 1 s that sounds again 2 s on, and a noise in its 125 Hz octave from there.

    The tail falls from 10 ms after the direct sound over a white
    background 43 dB under its start, in a record of 3 s; 2.0 s after the
    direct sound come a burst of white noise of 50 ms, 25 dB under the
    start of the tail, and from there to the end of the record a noise in
    the 125 Hz octave, 12 dB under the mean power that octave holds of the
    first 50 ms of the tail. The record ends in its background; the octave
    ends in that noise.
    """
    n = 3 * FS
    x = np.zeros(n)
    x[PRE] = 1.0
    start = PRE + round(0.010 * FS)
    t = np.arange(n - start) / FS
    x[start:] = white(t.size, tail_power(), 1) * np.exp(-A60 * t)
    again, burst = PRE + 2 * FS, round(0.05 * FS)
    x[again : again + burst] += white(burst, tail_power() * 10.0**-2.5, 5)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    first = signal.sosfilt(octave, x)[start : start + burst]
    low = signal.sosfilt(octave, white(n, 1.0, 7))
    low[:again] = 0.0
    low *= math.sqrt(
        float(np.mean(first**2)) * 10.0**-1.2 / float(np.mean(low[again:] ** 2))
    )
    return x + low + white(n, tail_power() * 5e-5, 3)


def without_what_comes_before(x: np.ndarray) -> np.ndarray:
    """``x`` with the background before its direct sound set to exact zeros.

    With nothing to compare its end with, the record is not said to end in
    its background, and no band of it has its last tenth taken off.
    """
    zeroed = x.copy()
    zeroed[:PRE] = 0.0
    return zeroed


def recorded(
    measure: Callable[..., Any], *args: object, **options: object
) -> tuple[Any, list[str]]:
    """``measure(*args, **options)``, and the text of each warning it gave."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        value = measure(*args, **options)
    return value, [str(warning.message) for warning in caught]


#: Where the records above that sound again 2 s on are cut before they do.
BEFORE_IT = PRE + round(1.99 * FS)

#: What the warning of a band read as the record cut before a later sound says
#: of each thing that shows the band holds it.
ENDS_IN_IT = r"The {band} band ends in a later sound: .* record cut {time} s after"
HOLDS_IT = (
    r"The {band} band holds a later sound and shows no decay over the whole "
    r"record: on the record cut {time} s after"
)
READ_AS_CUT = r"It is read as that cut record reads it"
#: What it says of a band whose decay meets its background on the cut record,
#: and of one that shows no such point there.
UP_TO_ITS_T1 = r"5\.3\.3 reads a band up to where its decay meets its background"
NO_T1 = r"which shows no point where the decay of the band meets its background"


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_band_that_ends_in_a_later_sound_reads_as_the_record_cut_before_it(
    decay_filtering: str,
) -> None:
    """The record ends in its background; its 125 Hz octave ends in a later sound.

    The record sounds again 1.991 s after its direct sound. Its 125 Hz octave
    has decayed into its background by then, and ends in a noise of the later
    sound, 20 dB under its maximum: the level it ends at is not the background
    its decay meets, which ISO 3382-1:2009, 5.3.3 reads a band up to. It is
    read as the record cut at that sound reads it: C80 6.680 dB and Ts
    0.0515 s, where every sample counted read 0.179 dB and 0.967 s. No decay
    time is read within 10 dB of what it holds from there on, 2.18 dB under
    its energy. The octave reads the same with the first 50 ms of the record
    set to zeros, and the 1 kHz octave, which ends in the background, keeps
    its reading.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = low_band_to_the_end()
    bands = ((125.0, 1000.0), 1)
    result, advisories = analysed(x, bands, **options)
    zeroed, _ = analysed(without_what_comes_before(x), bands, **options)
    before, _ = analysed(x[:BEFORE_IT], bands, **options)
    assert said(advisories, r"The response sounds again 1\.991 s"), advisories
    shown = ENDS_IN_IT.format(band="125 Hz", time=r"1\.991")
    assert said(advisories, shown), advisories
    assert said(advisories, r"2\.2 dB under the energy it is read with"), advisories
    assert not said(advisories, r"No decay could be told"), advisories
    assert not said(advisories, r"dB before its noise floor"), advisories
    for name, value, tolerance in (
        ("c50", 2.0670, 0.003),
        ("c80", 6.6798, 0.003),
        ("d50", 0.61675, 1e-4),
        ("ts", 0.051540, 3e-4),
    ):
        read = getattr(result, name)[0]
        np.testing.assert_allclose(read, value, atol=tolerance)
        np.testing.assert_allclose(getattr(before, name)[0], read, atol=tolerance)
        np.testing.assert_allclose(getattr(zeroed, name)[0], read, atol=tolerance)
    assert math.isnan(result.edt[0])
    assert math.isfinite(before.edt[0])
    np.testing.assert_allclose(result.truncation_level[0], -2.18, atol=0.01)
    np.testing.assert_allclose(result.c80[3], 3.6761, atol=0.002)
    np.testing.assert_allclose(result.ts[3], 0.065348, atol=2e-5)


@pytest.mark.parametrize(
    ("decay_filtering", "clarity"),
    [
        ("time_reversed", [8.944, 7.399, 3.394, 8.096]),
        ("forward", [8.946, 7.402, 3.394, 8.095]),
    ],
)
def test_the_thirds_that_hold_a_later_sound_read_as_the_record_cut_before_it(
    decay_filtering: str, clarity: list[float]
) -> None:
    """The one-third octaves of 100 Hz to 200 Hz, whole and cut.

    With the later sound in them they read C80 2.322, 0.499 and -2.587 dB,
    and the 200 Hz band, whose line ran down to that sound and stopped at
    0.15 s, 12.722 dB.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = low_band_to_the_end()
    result, advisories = analysed(x, LOW_THIRDS, **options)
    before, _ = analysed(x[:BEFORE_IT], LOW_THIRDS, **options)
    assert said(advisories, READ_AS_CUT), advisories
    np.testing.assert_allclose(result.c80, clarity, atol=0.003)
    np.testing.assert_allclose(result.c80, before.c80, atol=0.003)
    np.testing.assert_allclose(result.ts, [0.0336, 0.0546, 0.0744, 0.0556], atol=1e-4)
    np.testing.assert_allclose(result.ts, before.ts, atol=5e-5)


@pytest.mark.parametrize(
    ("analysis", "band", "center", "ends"),
    [
        pytest.param(((125.0, 1000.0), 1), 0, 125.0, 0.7078, id="125 Hz octave"),
        pytest.param(((100.0, 200.0), 3), 3, 200.0, 0.7688, id="200 Hz third"),
    ],
)
def test_every_measure_reads_a_band_that_holds_a_later_sound_the_same_way(
    analysis: tuple[Any, int], band: int, center: float, ends: float
) -> None:
    """One band has one curve, and C, D, Ts, G, L_J and the supports read it.

    ISO 3382-1:2009, A.2.1 integrates G to infinity and A.3.5 calculates the
    other measures from the same decay curves, so one band cannot have two
    ends. The octave has no decay line over the whole record and the
    one-third octave has one, down to the later sound: both are read as the
    record cut before it, by every measure, and the decay curve ends where
    that record's does, where it ended 2.905 s and 0.153 s after the direct
    sound.
    """
    x = low_band_to_the_end()
    limits, fraction = analysis
    options: dict[str, Any] = {"limits": limits, "fraction": fraction}

    def read(record: np.ndarray) -> tuple[list[float], float]:
        measured = levels_of(record, analysis)
        parameters, _ = analysed(record, analysis)
        support, _ = recorded(room.stage_support, record, FS, **options)
        curve, _ = recorded(room.decay_curve, record, FS, center, fraction)
        values = [measured[name][0][band] for name in ("L_pE", "G", "L_J")]
        values += [parameters.c80[band], support.early[band], support.late[band]]
        return [*values, 1e2 * parameters.ts[band]], float(curve.times[-1])

    (whole, whole_ends), (before, before_ends) = read(x), read(x[:BEFORE_IT])
    np.testing.assert_allclose(whole, before, atol=0.003)
    np.testing.assert_allclose(whole_ends, before_ends, atol=0.001)
    np.testing.assert_allclose(whole_ends, ends, atol=0.001)


@pytest.mark.parametrize("silence", [round(0.010 * FS), FS // 2])
@pytest.mark.parametrize("background", ["before", "none before"])
def test_zeros_after_a_record_do_not_bring_a_later_sound_back(
    background: str, silence: int
) -> None:
    """Ten milliseconds of digital silence changed C80 by 6.5 dB.

    Digital silence after a record says that it was recorded whole, so a band
    of it holds the energy of every sample unless it ends in its background.
    The 125 Hz octave ends in a later sound, and the record cut before that
    sound ends in the background of the octave: it is read as that record
    reads it, with the zeros or without them. It read C80 0.179 dB, Ts 0.967 s
    and L_pE 32.598 dB with them.
    """
    x = low_band_to_the_end()
    if background == "none before":
        x = without_what_comes_before(x)
    padded = np.concatenate((x, np.zeros(silence)))
    bands = ((125.0, 1000.0), 1)
    options: dict[str, Any] = {"limits": bands[0], "fraction": bands[1]}
    result, _ = analysed(x, bands)
    with_zeros, advisories = analysed(padded, bands)
    assert said(advisories, ENDS_IN_IT.format(band="125 Hz", time=r"1\.991"))
    np.testing.assert_allclose(with_zeros.c80[0], 6.680, atol=0.003)
    np.testing.assert_allclose(with_zeros.c80, result.c80, atol=1e-6)
    np.testing.assert_allclose(with_zeros.ts, result.ts, atol=1e-8)
    measure = room.sound_pressure_exposure_level
    exposure, _ = recorded(measure, x, FS, **options)
    padded_exposure, _ = recorded(measure, padded, FS, **options)
    np.testing.assert_allclose(padded_exposure[0], 30.541, atol=0.005)
    np.testing.assert_allclose(padded_exposure, exposure, atol=1e-6)


def test_an_echo_of_a_computed_response_is_kept_with_zeros_after_it() -> None:
    """A response with no background, followed by zeros, holds all its samples.

    A decay of T = 0.4 s and an echo of it 1.5 s on, 10 dB under it, computed
    with no noise and followed by zeros. The 125 Hz octave of the record cut
    before the echo ends in its own decay and in no background, so nothing says
    that the octave has ended there: its echo counts, and C80 is that of every
    sample.
    """
    rng = np.random.default_rng(3)
    lag, start = round(1.5 * FALL_FS), round(0.010 * FALL_FS)
    x = np.zeros(lag + round(0.8 * FALL_FS))
    x[0] = 1.0
    for first, power in ((start, 4e-4), (lag, 4e-5)):
        t = np.arange(x.size - first) / FALL_FS
        x[first:] += (
            math.sqrt(power) * rng.standard_normal(t.size) * np.exp(-A60 * t / 0.4)
        )
    padded = np.concatenate((x, np.zeros(FALL_FS // 4)))
    result, advisories = recorded(
        room.room_parameters, padded, FALL_FS, limits=(125.0, 250.0)
    )
    assert said(advisories, RESOUNDS), advisories
    assert not said(advisories, READ_AS_CUT), advisories
    np.testing.assert_allclose(result.c80[0], 15.76, atol=0.01)

    # An integration limit is no reason to leave the echo out either.
    free, limited = (
        recorded(
            room.decay_time,
            padded,
            FALL_FS,
            limits=(125.0, 250.0),
            integration_limit=limit,
            evaluation_range=(-5.0, -15.0),
        )[1]
        for limit in (None, -20.0)
    )
    assert not said(free, READ_AS_CUT), free
    assert not said(limited, READ_AS_CUT), limited


def test_silence_before_a_later_sound_is_no_background_of_the_cut_record() -> None:
    """A record gated between its decay and the later sound is cut at its sound.

    The 0.3 s before the later sound are exact zeros. The background the 125 Hz
    octave is asked against is what it holds up to there, not that silence, and
    it reads as the record cut before the later sound, 6.674 dB of C80; with the
    silence counted, every sample was, and it read 0.179 dB.
    """
    x = low_band_to_the_end()
    again = PRE + 2 * FS
    x[PRE + round(1.7 * FS) : again] = 0.0
    bands = ((125.0, 1000.0), 1)
    result, advisories = analysed(x, bands)
    before, _ = analysed(x[:again], bands)
    assert said(advisories, r"The 125 Hz band ends in a later sound"), advisories
    np.testing.assert_allclose(result.c80, before.c80, atol=0.003)
    np.testing.assert_allclose(result.c80[0], 6.674, atol=0.003)


def two_later_sounds() -> tuple[np.ndarray, np.ndarray]:
    """T = 1 s that sounds again 2 s on, and again 3 s on, and the decay alone.

    The tail of :func:`low_band_to_the_end` over the same background, in a
    record of 4.5 s: a burst of 50 ms, 30 dB under the start of the tail,
    comes 2.0 s after the direct sound, one 5 dB louder 3.0 s after it, and
    from there to the end a noise in the 125 Hz octave, 16 dB under the mean
    power that octave holds of the first 50 ms of the tail.
    """
    n = round(4.5 * FS)
    clean = np.zeros(n)
    clean[PRE] = 1.0
    start = PRE + round(0.010 * FS)
    t = np.arange(n - start) / FS
    clean[start:] = white(t.size, tail_power(), 1) * np.exp(-A60 * t)
    burst, first, second = round(0.05 * FS), PRE + 2 * FS, PRE + 3 * FS
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    held = signal.sosfilt(octave, clean)[start : start + burst]
    low = signal.sosfilt(octave, white(n, 1.0, 10))
    low[:second] = 0.0
    low *= math.sqrt(
        float(np.mean(held**2)) * 10.0**-1.6 / float(np.mean(low[second:] ** 2))
    )
    x = clean + low + white(n, tail_power() * 5e-5, 3)
    x[second : second + burst] += white(burst, tail_power() * 10.0**-2.5, 6)
    x[first : first + burst] += white(burst, tail_power() * 1e-3, 5)
    return x, clean


def test_a_record_that_sounds_again_twice_is_read_up_to_the_first_time() -> None:
    """The verdict is of the louder later sound; the cut is at the first.

    The record cut at 2.990 s, where its broadband response says it sounds
    again, sounds again itself at 1.986 s: the verdicts are followed down to
    the record that holds one decay. Its 125 Hz octave reads C80 6.680 dB and
    Ts 0.0515 s, where the decay alone reads 6.730 dB and with every sample
    counted it read 1.716 dB and 1.0515 s. The 250 Hz octave shows no line
    over the whole record and meets its background before the first of them.
    """
    x, clean = two_later_sounds()
    fs = float(FS)
    verdict = _decay.record_verdict(
        _decay.GivenRecord(x, fs, _decay.broadband_onset(x, fs))
    )
    kinds = []
    link: _decay.Verdict | None = verdict
    while link is not None:
        kinds.append(link.kind)
        link = link.before
    assert kinds == ["resounds", "resounds", "decay"]
    assert verdict.time == pytest.approx(2.990, abs=0.001)
    first = _decay.first_later_sound(verdict)
    assert first is verdict.before
    assert first.time == pytest.approx(1.9855, abs=0.001)

    bands = ((125.0, 1000.0), 1)
    result, advisories = analysed(x, bands)
    before, _ = analysed(x[:BEFORE_IT], bands)
    alone, _ = analysed(clean, bands)
    assert said(advisories, r"The response sounds again 2\.990 s"), advisories
    for shown, band in ((ENDS_IN_IT, "125 Hz"), (HOLDS_IT, "250 Hz")):
        text = shown.format(band=band, time=r"1\.986")
        assert said(advisories, text), advisories
    np.testing.assert_allclose(result.c80[0], 6.680, atol=0.003)
    np.testing.assert_allclose(result.c80, before.c80, atol=0.003)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.06)
    np.testing.assert_allclose(result.ts[0], 0.05153, atol=1e-4)
    np.testing.assert_allclose(result.ts, before.ts, atol=1e-4)


@pytest.mark.parametrize("limit", [-20.0, -30.0])
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_an_integration_limit_does_not_change_which_bands_are_read_as_cut(
    decay_filtering: str, limit: float
) -> None:
    """``decay_time`` reads the later sound of a band as every measure does.

    The 1 kHz octave holds the first later sound and is read as the record cut
    before it. With an integration limit, what the cut record holds after it is
    the decay under the limit and not the background, and the octave was not
    shown to hold the later sound: with a limit of -30 dB it read 0.988 s, flagged
    valid, where the cut record reads 0.955 s (0.983 s and 0.948 s forward).
    """
    x, _ = two_later_sounds()
    options: dict[str, Any] = {
        "limits": (125.0, 1000.0),
        "evaluation_range": (-5.0, -15.0),
        "decay_filtering": decay_filtering,
    }
    result, advisories = recorded(
        room.decay_time, x, FS, integration_limit=limit, **options
    )
    before, _ = recorded(
        room.decay_time, x[:BEFORE_IT], FS, integration_limit=limit, **options
    )
    free, without = recorded(room.decay_time, x, FS, **options)
    assert result.valid[3]
    np.testing.assert_allclose(result.times[3], before.times[3], rtol=1e-3)
    # The level its decay times keep clear of is that of the same later sound.
    np.testing.assert_allclose(
        result.truncation_level, free.truncation_level, atol=0.05
    )
    assert len(advisories) == len(without)


def test_a_verdict_without_one_decay_before_it_gives_no_first_later_sound() -> None:
    """Nothing to cut at: one decay, a stop, or arrivals before the later sound."""
    again = _decay.Verdict(spans=((10, 20),), resumes=0.5)
    assert again.kind == "resounds"
    assert _decay.first_later_sound(None) is None
    assert _decay.first_later_sound(_decay.Verdict()) is None
    assert _decay.first_later_sound(again) is None
    stopped = _decay.Verdict(stops=0.2)
    assert _decay.first_later_sound(again.cut_before(stopped)) is None
    one = again.cut_before(_decay.Verdict())
    assert _decay.first_later_sound(one) is one
    assert _decay.first_later_sound(again.cut_before(one)) is one


#: Sample rate of the record of :func:`later_sound_that_falls`.
FALL_FS = 16000


def later_sound_that_falls() -> tuple[np.ndarray, np.ndarray, int]:
    """T = 0.4 s, and 0.858 s on a sound of 80 Hz to 400 Hz that falls in 0.5 s.

    The tail falls from 10 ms after a unit direct sound that holds four times
    its energy, over a white background 55 dB under its start. The later sound
    starts with a white burst of 50 ms, 25 dB under the start of the tail; its
    low noise is 10 dB under the mean power the 125 Hz octave holds of the
    first 50 ms of the tail, and has fallen back to the background when the
    record ends, 0.8 s on.

    :return: The record, the decay alone, followed by silence, and the sample
        10 ms before the later sound.
    """
    fs, t60 = FALL_FS, 0.4
    rng = np.random.default_rng([4242, 2, 50, 4, 55, 415])
    pre = round(0.05 * fs)
    lag = round((t60 * 55.0 / 60.0 * 1.25 + 0.4) * fs)
    size, start = pre + lag + round(0.8 * fs), pre + round(0.010 * fs)
    power = 10.0**-0.6 * (1.0 - math.exp(-2.0 * A60 / t60 / fs))
    clean = np.zeros(pre + round(3.0 * t60 * fs) + fs)
    clean[pre] = 1.0
    t = np.arange(clean.size - start) / fs
    clean[start:] = (
        math.sqrt(power) * rng.standard_normal(t.size) * np.exp(-A60 * t / t60)
    )
    again, burst = pre + lag, round(0.05 * fs)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=fs, output="sos")
    wide = signal.butter(4, [80.0, 400.0], "bandpass", fs=fs, output="sos")
    held = signal.sosfilt(octave, clean)[start : start + burst]
    low = signal.sosfilt(wide, rng.standard_normal(size))
    low[:again] = 0.0
    low[again:] *= np.exp(-A60 * np.arange(size - again) / fs / 0.5)
    first = signal.sosfilt(octave, low)[again : again + burst]
    low *= math.sqrt(float(np.mean(held**2)) * 0.1 / float(np.mean(first**2)))
    x = clean[:size] + low
    x[again : again + burst] += math.sqrt(power * 10.0**-2.5) * rng.standard_normal(
        burst
    )
    x += math.sqrt(power * 10.0**-5.5) * rng.standard_normal(size)
    return x, clean, again - round(0.010 * fs)


def test_a_later_sound_that_falls_back_to_the_background_is_left_out() -> None:
    """The level the record ends at says nothing of a sound that is over by then.

    Three one-third octaves show no decay line over the whole record: run in
    reverse, the filter rings the later sound back into the stretch before
    it. The cut record gives them their line and their t1 (ISO 3382-1:2009,
    5.3.3), and what they hold after the cut stands over the background there.
    Every sample counted, the 251 Hz band read C80 7.16 dB, Ts 0.145 s, L_pE
    32.62 dB and L_J 18.68 dB; the bands of 100 Hz and 126 Hz C80 9.04 and
    7.91 dB. The other eight have a line and do not move.
    """
    x, clean, stop = later_sound_that_falls()
    analysis = ((100.0, 1000.0), 3)
    options: dict[str, Any] = {"limits": analysis[0], "fraction": analysis[1]}

    def read(record: np.ndarray) -> tuple[Any, np.ndarray, np.ndarray, list[str]]:
        parameters, advisories = recorded(
            room.room_parameters, record, FALL_FS, **options
        )
        exposure, _ = recorded(
            room.sound_pressure_exposure_level, record, FALL_FS, **options
        )
        late, _ = recorded(
            room.late_lateral_sound_level,
            record,
            0.5 * record,
            fs=FALL_FS,
            reference_level=np.zeros(exposure.size),
            **options,
        )
        return parameters, exposure, late.levels, advisories

    result, exposure, late, advisories = read(x)
    before, exposure_before, late_before, _ = read(x[:stop])
    alone, exposure_alone, late_alone, _ = read(clean)
    shown = HOLDS_IT.format(band="100 Hz", time=r"0\.848")
    assert said(advisories, shown), advisories
    np.testing.assert_allclose(
        result.c80[[0, 1, 4]], [15.979, 18.479, 21.882], atol=0.003
    )
    np.testing.assert_allclose(result.c80, before.c80, atol=0.003)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.06)
    np.testing.assert_allclose(result.ts[4], 0.00746, atol=2e-5)
    np.testing.assert_allclose(result.ts, before.ts, atol=2e-5)
    np.testing.assert_allclose([exposure[4], late[4]], [31.887, 3.954], atol=0.003)
    np.testing.assert_allclose(exposure, exposure_before, atol=0.003)
    np.testing.assert_allclose(late, late_before, atol=0.005)
    np.testing.assert_allclose(exposure, exposure_alone, atol=0.01)
    np.testing.assert_allclose(late, late_alone, atol=0.06)


def weak_low_band_to_the_end(down_db: float = 15.0) -> tuple[np.ndarray, int]:
    """T = 0.8 s whose 125 Hz octave hardly stands over its background.

    What the record holds between 60 Hz and 350 Hz is 15 dB under the rest: the
    cuts of the window deliver 0.2 of what the octave holds, and at 25 dB they
    deliver 0.7 and take its values from it. A
    noise of the 125 Hz octave runs through all of it, 8 dB under the mean power
    the octave holds of the first 50 ms of the tail, and 1.6 s after the direct
    sound one as loud as that starts, to the end of the record, with a burst of
    50 ms. The octave shows no decay line before the later sound either.

    :param down_db: How far under the rest that part of the record is.
    :return: The record, at 16 kHz, and the sample it is cut at before the later
        sound.
    """
    fs = FALL_FS
    rng = np.random.default_rng(1)
    pre, again = round(0.3 * fs), round(1.9 * fs)
    size, start, burst = round(2.7 * fs), pre + round(0.010 * fs), round(0.05 * fs)
    power = 10.0**-0.6 * (1.0 - math.exp(-2.0 * A60 / 0.8 / fs))
    x = np.zeros(size)
    x[pre] = 1.0
    t = np.arange(size - start) / fs
    x[start:] = math.sqrt(power) * rng.standard_normal(t.size) * np.exp(-A60 * t / 0.8)
    kept = signal.butter(4, [60.0, 350.0], "bandpass", fs=fs, output="sos")
    taken = signal.butter(2, [60.0, 300.0], "bandstop", fs=fs, output="sos")
    low = signal.sosfilt(kept, x)
    x = signal.sosfiltfilt(taken, signal.sosfiltfilt(taken, x))
    x += 10.0 ** (-down_db / 20.0) * low
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=fs, output="sos")
    held = float(np.mean(signal.sosfilt(octave, x)[start : start + burst] ** 2))
    background = signal.sosfilt(octave, rng.standard_normal(size))
    background *= math.sqrt(held * 10.0**-0.8 / float(np.mean(background**2)))
    later = signal.sosfilt(octave, rng.standard_normal(size))
    later[:again] = 0.0
    later *= math.sqrt(held / float(np.mean(later[again:] ** 2)))
    x += background + later + math.sqrt(power * 10.0**-5.5) * rng.standard_normal(size)
    x[again : again + burst] += math.sqrt(power * 0.01) * rng.standard_normal(burst)
    return x, again - round(0.010 * fs)


def test_a_band_with_no_decay_on_the_cut_record_says_what_it_holds() -> None:
    """The warning cites no t1 where the cut record shows none.

    The 125 Hz octave ends in the later sound, which holds 4.8 dB over what it
    held before, but the record cut there has no decay line to fit in it: C80
    -2.05 dB and Ts 0.508 s hold the noise of the cut record, where the decay
    alone reads 17.9 dB and 0.011 s. The warning of the band says so, in every measure that gives one,
    and does not say that it was read up to where its decay meets its
    background. The caution of a band with no decay in the whole record is not
    given as well.
    """
    x, stop = weak_low_band_to_the_end()
    options: dict[str, Any] = {"limits": (125.0, 250.0)}
    result, advisories = recorded(room.room_parameters, x, FALL_FS, **options)
    before, cautions = recorded(room.room_parameters, x[:stop], FALL_FS, **options)
    assert said(cautions, r"No decay could be told .* the 125 Hz band"), cautions
    (text,) = (line for line in advisories if "The 125 Hz band ends in" in line)
    for part in (
        r"holds over its last fifth",
        NO_T1,
        r"dB over the energy it is read with",
        r"no decay to fit there: C, D and Ts hold the noise of all of it",
    ):
        assert said([text], part), text
    assert not said([text], UP_TO_ITS_T1), text
    assert not said(advisories, r"No decay could be told"), advisories
    np.testing.assert_allclose(result.c80[0], -2.047, atol=0.005)
    np.testing.assert_allclose(result.c80[0], before.c80[0], atol=0.006)
    assert np.isposinf(result.truncation_level[0])

    level, notes = recorded(
        room.sound_pressure_exposure_level, x, FALL_FS, limits=(125.0, 250.0)
    )
    level_before, _ = recorded(
        room.sound_pressure_exposure_level, x[:stop], FALL_FS, limits=(125.0, 250.0)
    )
    np.testing.assert_allclose(level[0], level_before[0], atol=0.04)
    assert said(notes, NO_T1), notes
    assert not said(notes, UP_TO_ITS_T1), notes


def test_the_cuts_of_a_band_are_held_against_the_record_before_a_later_sound() -> None:
    """A band read as the record cut at a later sound is withheld as that one.

    25 dB under the rest, the 125 Hz octave holds too little for the cuts of its
    windows: the one at the start delivers 0.64 of what the cut record holds of
    it. The later sound holds three times that, and held against the whole
    record the cut would deliver 0.15, and C80 and the auditorium measures would
    be given. The warning of the later sound does not say what C, D and Ts rest
    on, for the octave has none.
    """
    x, stop = weak_low_band_to_the_end(25.0)
    options: dict[str, Any] = {"limits": (125.0, 250.0)}
    ear = np.roll(x, 3)
    result, advisories = recorded(room.room_parameters, x, FALL_FS, **options)
    before, _ = recorded(room.room_parameters, x[:stop], FALL_FS, **options)
    for read in (result, before):
        np.testing.assert_allclose(read.c80_cut_share[0], 0.641, atol=0.002)
    (later,) = (text for text in advisories if "The 125 Hz band ends in" in text)
    assert said([later], NO_T1), later
    assert not said([later], "C, D and Ts hold the noise"), later

    def supports(record: np.ndarray) -> np.ndarray:
        read = room.stage_support(record, FALL_FS, **options)
        return np.stack((read.early, read.late))

    measures: dict[str, Callable[[np.ndarray, np.ndarray], np.ndarray]] = {
        "C80": lambda y, _: room.room_parameters(y, FALL_FS, **options).c80,
        "L_pE": lambda y, _: room.sound_pressure_exposure_level(y, FALL_FS, **options),
        "J_LF": lambda y, z: (
            room.early_lateral_energy_fraction(y, z, FALL_FS, **options).energy_fraction
        ),
        "IACC": lambda y, z: (
            room.interaural_cross_correlation(y, z, FALL_FS, **options).coefficient
        ),
        "ST": lambda y, _: supports(y),
    }
    for name, measure in measures.items():
        for record, other in ((x, ear), (x[:stop], ear[:stop])):
            found, advisories = recorded(measure, record, other)
            assert np.isnan(found[..., 0]).all(), name
            assert np.isfinite(found[..., 1]).all(), name
            assert said(advisories, r"The 125 Hz band .*holds too little"), name


def test_the_cuts_of_an_open_window_are_those_of_the_record_it_was_read_on() -> None:
    """A band read up to where the record sounds again, with no later sound shown.

    The 125 Hz octave still decays there, and its open integral is that of the
    record cut before the sound. So is what the cut at its start is held
    against, the energy that record holds of the band, which the whole record
    holds 0.6 % more of.
    """
    fs = float(FS)
    response = auditorium._response(low_band_still_decaying(), fs)
    bank = auditorium._bands(fs, *LOW_OCTAVES)
    cut = auditorium._before_it_sounds_again(response, fs)
    assert cut is not None
    read = auditorium._open_integral(response, fs, bank, 0)
    before = auditorium._open_integral(cut, fs, bank, 0)
    assert read.left_out is not None
    assert read.cuts is not None
    assert before.cuts is not None
    np.testing.assert_allclose(read.cuts.whole, before.cuts.whole, rtol=1e-12)
    kernel = _decay.band_kernel(bank, 0)
    whole = auditorium._cuts_of(response, kernel, response.live.size).whole
    np.testing.assert_allclose(whole / read.cuts.whole, 1.0057, atol=2e-4)


@pytest.mark.parametrize(
    ("decay_filtering", "rest"),
    [
        ("time_reversed", r"15 dB .* read from its samples up to that point"),
        ("forward", r"15 dB .* rest on an extrapolated tail"),
    ],
)
def test_a_band_still_decaying_at_the_later_sound_says_what_it_rests_on(
    decay_filtering: str, rest: str
) -> None:
    """A band can end in the later sound with its decay not over before it.

    The 125 Hz octave decays 15 dB before the record sounds again, 1.5 s on,
    and ends in a noise of that sound. It is read as the cut record reads it,
    whose decay meets no background, and the warning of the band says that
    and what C, D and Ts rest on there: the advisory of a short range is not
    given of the whole record. What the octave is taken to hold of the later
    sound leaves out its own decay, continued: 11.7 dB under its energy, where
    the noise alone is 11.8 dB under it.
    """
    x = low_band_still_decaying()
    again = PRE + round(1.5 * FS)
    start = PRE + round(0.010 * FS)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    first = signal.sosfilt(octave, x)[start : start + round(0.05 * FS)]
    low = signal.sosfilt(octave, white(x.size, 1.0, 9))
    low[:again] = 0.0
    low *= math.sqrt(
        float(np.mean(first**2)) * 10.0**-1.5 / float(np.mean(low[again:] ** 2))
    )
    bands = ((125.0, 1000.0), 1)
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    result, advisories = analysed(x + low, bands, **options)
    cut = PRE + round(1.49 * FS)
    before, _ = analysed((x + low)[:cut], bands, **options)
    (text,) = (line for line in advisories if "The 125 Hz band ends in" in line)
    assert said([text], NO_T1), text
    assert said([text], r"On that record the band decays " + rest), text
    assert not said(advisories, r"The 125 Hz band decays"), advisories
    np.testing.assert_allclose(result.c80[0], before.c80[0], atol=0.003)
    np.testing.assert_allclose(result.ts[0], before.ts[0], atol=3e-4)
    expected = -11.748 if decay_filtering == "time_reversed" else -11.659
    np.testing.assert_allclose(result.truncation_level[0], expected, atol=0.01)


def test_what_the_cut_record_gives_a_band_is_said_once_for_each_reading() -> None:
    """The caution of C, D and Ts on the cut record, by what they rest on."""
    enough = acoustics._cut_caution(
        -31.0, lineless=False, untailed=False, buried=False, over=False, met=True
    )
    assert enough == acoustics._CutCaution()
    seen = set()
    for lineless, untailed, buried, text in (
        (True, False, False, "hold the noise of all of it"),
        (True, False, True, "read up to where the band meets its noise"),
        (False, False, False, "decays 18 dB .* rest on an extrapolated tail"),
        (False, True, False, "decays 18 dB .* with no tail added"),
    ):
        caution = acoustics._cut_caution(
            -18.0,
            lineless=lineless,
            untailed=untailed,
            buried=buried,
            over=False,
            met=True,
        )
        assert said([caution.text], text), caution.text
        seen.add(caution.basis)
    assert len(seen) == 4


def test_each_reading_of_a_later_sound_names_its_lowest_band() -> None:
    """Two bands that rest on the same get one warning, two that do not get two."""
    record = acoustics._record(
        low_band_to_the_end(), FS, (125.0, 500.0), 1, "time_reversed", None
    )
    sound = record.analyse(0).later
    assert sound is not None
    tail, noise = (
        acoustics._cut_caution(
            -18.0, lineless=lineless, untailed=False, buried=False, over=False, met=True
        )
        for lineless in (False, True)
    )
    record.causes.later.extend((index, sound) for index in range(3))
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        record._warn_later_sound({0: tail, 1: noise, 2: tail})
    texts = [str(warning.message) for warning in caught]
    assert [text.split(" Hz")[0] for text in texts] == ["The 125", "The 250"]
    assert said(texts[:1], "rest on an extrapolated tail")
    assert said(texts[1:], "hold the noise of all of it")


def test_a_later_sound_is_left_out_of_an_offset_record_all_the_same() -> None:
    """The background offset is taken off before the later sound is measured.

    An offset of 0.05, a twentieth of the direct sound, changes nothing of what
    the 125 Hz octave is read with nor of the level its decay times keep clear
    of, 2.18 dB under its energy; left on, the step at the ends of the record
    put it 5.8 dB over it.
    """
    bands = ((125.0, 1000.0), 1)
    x = low_band_to_the_end()
    result, _ = analysed(x, bands)
    shifted, _ = analysed(x + 0.05, bands)
    np.testing.assert_allclose(shifted.c80, result.c80, atol=0.001)
    np.testing.assert_allclose(shifted.truncation_level[0], -2.18, atol=0.01)


def two_ears() -> tuple[np.ndarray, np.ndarray]:
    """The record of :func:`low_band_to_the_end` in one ear, and in the other.

    The ears share the direct sound and the later sound, and decay each with
    its own noise.
    """
    left = low_band_to_the_end()
    right = left.copy()
    start = PRE + round(0.010 * FS)
    t = np.arange(BEFORE_IT - start) / FS
    right[start:BEFORE_IT] = white(t.size, tail_power(), 21) * np.exp(-A60 * t)
    right[start:BEFORE_IT] += white(t.size, tail_power() * 5e-5, 22)
    return left, right


@pytest.mark.parametrize("start", [0.0, 0.08])
def test_an_open_correlation_window_closes_before_a_later_sound(start: float) -> None:
    """Both ears hold the same later sound, and it is not correlated.

    ISO 3382-1:2009, B.4 reads the open end of the window as a time of the
    order of the reverberation time. In the 125 Hz octave both ears end in the
    later sound, and the window ran through it: the coefficient was that of one
    sound heard twice, over two just noticeable differences of 0.075
    more than that of the record cut before it. A window that closes is read whole,
    and says that the sound is in it.
    """
    left, right = two_ears()
    measure = room.interaural_cross_correlation
    options: dict[str, Any] = {"limits": (125.0, 1000.0)}
    window = (start, None)
    whole, advisories = recorded(measure, left, right, FS, window=window, **options)
    before, silent = recorded(
        measure, left[:BEFORE_IT], right[:BEFORE_IT], FS, window=window, **options
    )
    np.testing.assert_allclose(whole.coefficient, before.coefficient, atol=1e-3)
    for ear in ("left", "right"):
        text = f"The 125 Hz band of '{ear}' holds a later sound"
        assert said(advisories, text), advisories
    assert said(advisories, "left out of the open window"), advisories
    assert not silent
    closed, (text,) = recorded(measure, left, right, FS, window=(start, 2.9), **options)
    assert closed.coefficient[0] > whole.coefficient[0] + 2 * room.IACC_JND
    assert text.startswith("'left' or 'right' holds, in the 125 Hz band, a sound that")


def test_an_open_window_closes_at_the_later_sound_of_a_band_with_no_decay() -> None:
    """With no decay line before it, the band is correlated up to the cut."""
    x, stop = weak_low_band_to_the_end()
    y = np.roll(x, 3)
    measure = room.interaural_cross_correlation
    whole, advisories = recorded(measure, x, y, FALL_FS, limits=(125.0, 250.0))
    before, _ = recorded(measure, x[:stop], y[:stop], FALL_FS, limits=(125.0, 250.0))
    assert said(advisories, NO_T1), advisories
    np.testing.assert_allclose(whole.correlation[0], before.correlation[0], atol=1e-3)


def test_the_later_sound_left_out_of_a_level_ends_where_the_band_is_read_to() -> None:
    """A recording that stops holding a band says nothing of it after that.

    The 125 Hz octave is read up to 2.5 s after the direct sound, as it is in a
    response deconvolved from a recording that holds it no longer, and what the
    level leaves out is the later sound between the cut and that point.
    """
    x = low_band_to_the_end()
    fs = float(FS)
    bank = auditorium._bands(fs, (120.0, 130.0), 1)
    assert bank is not None
    stop = PRE + round(2.5 * FS)
    whole = auditorium._response(x, fs)
    held = replace(
        whole,
        source=(np.ones(1), x.size),
        _stops={id(bank): (bank, (stop,))},
    )
    left_out = [
        auditorium._open_integral(response, fs, bank, 0).left_out
        for response in (whole, held)
    ]
    assert left_out[0] is not None
    assert left_out[1] is not None
    increments = _decay.early_increments(whole.centred, _decay.band_kernel(bank, 0))
    first = _decay.first_later_sound(whole.verdict)
    assert first is not None
    cut = PRE + round(first.time * FS)
    expected = [np.sum(increments[cut:]) / fs, np.sum(increments[cut:stop]) / fs]
    np.testing.assert_allclose(left_out, expected, rtol=1e-6)
    assert left_out[0] > 1.5 * left_out[1]


def louder_background_that_sounds_again() -> np.ndarray:
    """T = 1 s that sounds again 2 s on over an octave of noise from its start.

    The noise of the 125 Hz octave starts with the direct sound, 12 dB under
    the mean power that octave holds of the first 50 ms of the tail, and lasts
    to the end of the record: it ends at the level it held before the burst
    that comes 2.0 s after the direct sound.
    """
    n = 3 * FS
    x = np.zeros(n)
    x[PRE] = 1.0
    start = PRE + round(0.010 * FS)
    t = np.arange(n - start) / FS
    x[start:] = white(t.size, tail_power(), 1) * np.exp(-A60 * t)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    again, burst = PRE + 2 * FS, round(0.05 * FS)
    first = signal.sosfilt(octave, x)[start : start + burst]
    low = signal.sosfilt(octave, white(n, 1.0, 7))
    low[:PRE] = 0.0
    low *= math.sqrt(
        float(np.mean(first**2)) * 10.0**-1.2 / float(np.mean(low[PRE:] ** 2))
    )
    x[again : again + burst] += white(burst, tail_power() * 10.0**-2.5, 5)
    return x + low + white(n, tail_power() * 5e-5, 3)


def test_a_band_that_ends_at_the_level_it_held_before_a_later_sound_is_whole() -> None:
    """A louder background after the direct sound is no later sound.

    The record sounds again, and its 125 Hz octave ends over what it holds
    before the direct sound, but at the level it held before the burst: the
    cut record ends at the same level, and nothing shows the later sound in
    the band. It is read on the whole record, every sample counted, and the
    warning says that instead.
    """
    x = louder_background_that_sounds_again()
    result, advisories = analysed(x, ((125.0, 1000.0), 1))
    assert said(advisories, RESOUNDS), advisories
    assert not said(advisories, READ_AS_CUT), advisories
    assert said(
        advisories, r"No decay could be told in the 125 Hz band.*sound of its own"
    ), advisories
    np.testing.assert_allclose(result.c80[0], -3.798, atol=0.005)
    assert np.isposinf(result.truncation_level[0])


def readings_that_end_at(
    whole: float, cut: float, held: np.ndarray, *, met: bool
) -> _decay._TwoReadings:
    """The two readings of a 1 kHz octave of a record of 2 s cut at 1 s.

    :param whole: The level the band ends at on the whole record.
    :param cut: The level it ends at on the cut one.
    :param held: The amplitude of the 1 kHz tone it holds, sample by sample.
    :param met: Whether its decay meets its background on the cut record,
        0.5 s after its start.
    """
    fs = float(FS)
    bank = auditorium._bands(fs, (900.0, 1100.0), 1)
    assert bank is not None
    onset = _decay.Onset(index=0, start=0, snr=math.inf)
    integration = _decay.Integration(
        energy=np.ones(FS // 2),
        start=0,
        stop=FS // 2,
        record_start=0,
        noise=whole,
        noise_used=whole,
        tail_energy=0.0,
        line_power=whole,
        decay_constant=10.0,
        dynamic_range=40.0,
        truncation_level=-40.0,
    )
    width = float(bank.bandwidths[0])
    before = replace(
        integration,
        noise=cut,
        noise_used=cut if met else 0.0,
        decay_constant=10.0 if met else math.nan,
    )
    return _decay._TwoReadings(
        source=_decay.CentredRecord(held * math.sqrt(2.0) * tone(2000.0), 0),
        size=held.size,
        fs=fs,
        onset=onset,
        bank=bank,
        index=0,
        time_reversed=False,
        whole=_decay.BandDecay(bandwidth=width, integration=integration, early=None),
        before=_decay.BandDecay(bandwidth=width, integration=before, early=None),
        live=FS,
        cut=FS,
    )


def test_a_level_over_a_dip_of_the_cut_record_is_no_later_sound() -> None:
    """The level a band ends at is asked against all it holds after its decay.

    The cut record ends in a dip: its last tenth lies 20 dB under the tenth
    before it. The whole record ends at that tenth's level, over twice the
    level the cut one ends at but not over what it holds over its last fifth,
    and the band is not shown to end in a later sound. A band that ends 10 dB
    over both is. The same with its t1: what counts is what it holds after it.
    """
    dip = np.ones(2 * FS)
    dip[round(0.9 * FS) : FS] = 0.1
    for met in (False, True):
        assert readings_that_end_at(1.0, 0.01, dip, met=met).witness() is None
        assert readings_that_end_at(10.0, 0.01, dip, met=met).witness() == "ends"
    # Over the level it ends at only where it is shown to be over twice it.
    level = np.ones(2 * FS)
    assert readings_that_end_at(2.0, 1.0, level, met=True).witness() is None
    # And over what it holds after its decay, but not over what it ends at.
    for met in (False, True):
        assert readings_that_end_at(10.0, 1.0, level, met=met).witness() == "ends"
        assert readings_that_end_at(10.0, 8.0, level, met=met).witness() is None


def test_the_last_fifth_of_a_cut_record_counts_for_two_tenths() -> None:
    """A mean over twice the time scatters less, and shows a level sooner.

    The band ends 2.7 times over what it holds over the last fifth of the
    cut record: shown to be over twice it with the degrees of freedom of a fifth
    of the record, and not with those of a tenth.
    """
    readings = readings_that_end_at(2.7, 0.01, np.ones(2 * FS), met=False)
    (_, dof), met = readings.held_after_decay
    assert not met
    np.testing.assert_allclose(
        dof, 2.0 * _decay.tail_dof(readings.before, FS, float(FS), readings.onset)
    )
    assert readings.witness() == "ends"


def test_only_a_band_read_past_the_later_sound_can_be_read_as_cut_before_it() -> None:
    """A cut has to leave something on both sides of it, in what the band holds."""
    band = readings_that_end_at(1.0, 1.0, np.ones(2 * FS), met=True).whole
    onset = _decay.Onset(index=100, start=52, snr=math.inf)

    def can(cut: int, read: _decay.BandDecay = band) -> bool:
        return _decay._can_be_cut(read, 2 * FS, onset, cut)

    assert can(FS)
    assert not can(52)
    assert not can(2 * FS)
    assert can(FS, replace(band, ends=FS + 1))
    assert not can(FS, replace(band, ends=FS))
    whole = replace(band.integration, whole=True)
    assert not can(FS, replace(band, integration=whole))


def test_a_band_with_no_line_holds_a_later_sound_only_over_its_background() -> None:
    """With no line over the whole record, what follows the cut is asked.

    The band ends at the level of the cut record, and is shown to hold a later
    sound where what it holds after the cut stands over twice the background
    its decay met there, not where it is as loud as that background, nor where
    the cut record gives it no t1 to have a background at.
    """
    loud = np.ones(2 * FS)
    loud[FS : FS + FS // 2] = 3.0
    even = np.ones(2 * FS)
    for held, met, expected in (
        (loud, True, "holds"),
        (even, True, None),
        (loud, False, None),
    ):
        readings = readings_that_end_at(1.0, 1.0, held, met=met)
        lined = readings.whole.integration
        assert readings.witness() is None, "a line over the whole record"
        whole = replace(
            readings.whole, integration=replace(lined, decay_constant=math.nan)
        )
        assert replace(readings, whole=whole).witness() == expected


def test_the_stage_support_of_a_band_that_ends_in_a_sound_of_its_own() -> None:
    """Stage support carries no noise through its windows for that band.

    ISO 3382-1:2009, Equations (C.1) and (C.2) sum the energy of windows cut
    from the record, and the noise a band of it carries through each is
    taken off.
    What the 125 Hz octave of the record above ends in is its later sound, and
    the noise it carries is that of the record cut before it. The level it
    ends at, taken for noise, read ST_late NaN in that octave and in the
    one-third octaves of 100 Hz, 126 Hz and 158 Hz, and ST_early 0.14 dB to
    0.73 dB low; they lie within 0.01 dB of the record with its first 50 ms
    set to zeros.
    """
    x = low_band_to_the_end()
    zeroed = without_what_comes_before(x)
    for analysis, early, late in (
        (((125.0, 1000.0), 1), [4.1579], [-0.7836]),
        (
            ((100.0, 200.0), 3),
            [1.4226, 6.8109, 2.1828, 5.4105],
            [-0.1824, -2.2196, -0.0799, -0.8864],
        ),
    ):
        limits, fraction = analysis
        support, _ = recorded(
            room.stage_support, x, FS, limits=limits, fraction=fraction
        )
        alone, _ = recorded(
            room.stage_support, zeroed, FS, limits=limits, fraction=fraction
        )
        bands = len(early)
        np.testing.assert_allclose(support.early[:bands], early, atol=0.002)
        np.testing.assert_allclose(support.late[:bands], late, atol=0.002)
        np.testing.assert_allclose(
            support.early[:bands], alone.early[:bands], atol=0.01
        )
        np.testing.assert_allclose(support.late[:bands], alone.late[:bands], atol=0.01)


def test_the_lateral_fraction_of_a_band_that_ends_in_a_sound_of_its_own() -> None:
    """The squared early lateral energy fraction keeps that band's own sound.

    The lateral response is the omnidirectional one at half its amplitude,
    so that both end in the same sound. Taken for noise, the 125 Hz
    octave's last tenth read J_LF 0.17702 there; with the noise of the record
    cut before that sound it reads 0.18028, within 1e-4 of the pair with their first 50 ms set to
    zeros, and the one-third octaves of 100 Hz, 126 Hz and 158 Hz follow.
    """
    x = low_band_to_the_end()
    zeroed = without_what_comes_before(x)
    for analysis, expected in (
        (((125.0, 1000.0), 1), [0.18029]),
        (((100.0, 200.0), 3), [0.14584, 0.25769, 0.10797]),
    ):
        limits, fraction = analysis
        options: dict[str, Any] = {
            "weighting": "squared",
            "limits": limits,
            "fraction": fraction,
        }
        lateral, _ = recorded(
            room.early_lateral_energy_fraction, x, 0.5 * x, FS, **options
        )
        alone, _ = recorded(
            room.early_lateral_energy_fraction, zeroed, 0.5 * zeroed, FS, **options
        )
        bands = len(expected)
        np.testing.assert_allclose(lateral.energy_fraction[:bands], expected, atol=2e-5)
        np.testing.assert_allclose(
            lateral.energy_fraction[:bands], alone.energy_fraction[:bands], atol=1e-4
        )


def low_band_still_decaying(*, alone: bool = False) -> np.ndarray:
    """T = 0.6 s that sounds again 1.5 s on, its 125 Hz octave still decaying.

    The tail falls over a white background 45 dB under its start; in the
    125 Hz octave a noise falls 60 dB in 4 s, as strong at its start as
    that octave of the tail; a burst of 50 ms high-passed at 1 kHz, 25 dB
    under the start of the tail, comes 1.5 s after the direct sound, and
    the record ends 2.0 s after it. The record ends in its background; the
    octave ends in its own decay.

    :param alone: Whether to give the two decays alone, with no background and no
        burst, down to the end of the longer one.
    """
    n = PRE + (12 if alone else 2) * FS
    x = np.zeros(n)
    x[PRE] = 1.0
    start = PRE + round(0.010 * FS)
    t = np.arange(n - start) / FS
    x[start:] = white(t.size, tail_power(0.6), 1) * np.exp(-A60 * t / 0.6)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    first = signal.sosfilt(octave, x)[start : start + round(0.05 * FS)]
    low = signal.sosfilt(octave, white(n, 1.0, 7))[start:] * np.exp(-A60 * t / 4.0)
    low *= math.sqrt(
        float(np.mean(first**2)) / float(np.mean(low[: round(0.05 * FS)] ** 2))
    )
    x[start:] += low
    if alone:
        return x
    again, burst = PRE + round(1.5 * FS), round(0.05 * FS)
    x[again : again + burst] += signal.sosfilt(
        signal.butter(4, 1000.0, "highpass", fs=FS, output="sos"),
        white(burst, tail_power(0.6) * 10.0**-2.5, 5),
    )
    return x + white(n, tail_power(0.6) * 10.0**-4.5, 3)


@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_band_still_decaying_where_the_record_ends_keeps_every_sample(
    decay_filtering: str,
) -> None:
    """The 125 Hz octave of a record that sounds again ends in its own decay.

    Its last tenth stands far over what it holds before the direct sound:
    it is the octave's decay, not its background. Taken off every sample,
    it read EDT 4.376 s, C80 -1.445 dB and Ts 252.5 ms (4.377 s, -1.450 dB
    and 253.1 ms forward); with nothing taken off the octave reads 4.446 s,
    -1.524 dB and 261.27 ms, what the record with its first 50 ms set to
    zeros reads, and its late stage support 10.385 dB for that record's
    10.391 dB.
    """
    options: dict[str, Any] = {"decay_filtering": decay_filtering}
    x = low_band_still_decaying()
    zeroed = without_what_comes_before(x)
    result, advisories = analysed(x, ((125.0, 1000.0), 1), **options)
    alone, _ = analysed(zeroed, ((125.0, 1000.0), 1), **options)
    assert said(advisories, r"The response sounds again 1\.481 s"), advisories
    np.testing.assert_allclose(result.edt[0], 4.4463, rtol=1e-3)
    np.testing.assert_allclose(result.edt[0], alone.edt[0], rtol=1e-3)
    np.testing.assert_allclose(result.c80[0], -1.5237, atol=0.002)
    np.testing.assert_allclose(result.c80[0], alone.c80[0], atol=0.002)
    np.testing.assert_allclose(result.ts[0], 0.261265, atol=5e-5)
    np.testing.assert_allclose(result.ts[0], alone.ts[0], atol=5e-5)
    support, _ = recorded(room.stage_support, x, FS, limits=(125.0, 1000.0))
    quiet, _ = recorded(room.stage_support, zeroed, FS, limits=(125.0, 1000.0))
    np.testing.assert_allclose(support.late[0], 10.385, atol=0.002)
    np.testing.assert_allclose(support.late[0], quiet.late[0], atol=0.01)


#: The three advisories an open integral gives of the band it names.
LEFT_OUT = r"the later sound, which would add more than 1 dB to its level, was left out"
KEPT = r"was integrated past that sound, which holds more than 1 dB of its level"
OWN = r"was taken for the band's own sound and not for background noise"

#: The analyses the exposure of the two records above is read in.
LOW_OCTAVES = ((125.0, 1000.0), 1)
LOW_THIRDS = ((100.0, 200.0), 3)


def levels_of(
    x: np.ndarray, analysis: tuple[Any, int]
) -> dict[str, tuple[np.ndarray, list[str]]]:
    """L_pE, G and L_J of ``x`` with their advisories, on a reference of 0 dB.

    The lateral response is the omnidirectional one at half its amplitude.
    """
    limits, fraction = analysis
    options: dict[str, Any] = {"limits": limits, "fraction": fraction}
    exposure, said_of_it = recorded(
        room.sound_pressure_exposure_level, x, FS, **options
    )
    zero: dict[str, Any] = {"reference_level": np.zeros(len(exposure)), **options}
    strength, said_of_g = recorded(room.sound_strength, x, fs=FS, **zero)
    late, said_of_late = recorded(
        room.late_lateral_sound_level, x, 0.5 * x, fs=FS, **zero
    )
    return {
        "L_pE": (exposure, said_of_it),
        "G": (strength.strength, said_of_g),
        "L_J": (late.levels, said_of_late),
    }


@pytest.mark.parametrize(
    ("analysis", "exposure", "late", "lowest"),
    [
        pytest.param(
            LOW_OCTAVES,
            [30.541, 32.091, 35.509, 39.072],
            [16.943, 20.887, 24.623, 27.788],
            "125 Hz",
            id="octaves",
        ),
        pytest.param(
            LOW_THIRDS,
            [26.434, 26.349, 24.808, 27.436],
            [11.071, 11.926, 13.588, 12.738],
            "100 Hz",
            id="thirds",
        ),
    ],
)
def test_the_exposure_of_a_band_that_ends_in_a_sound_of_its_own_is_finite(
    analysis: tuple[Any, int], exposure: list[float], late: list[float], lowest: str
) -> None:
    """A band that ends in the later sound is read up to where the record sounds again.

    ISO 3382-1:2009, 5.3.3 reads a band up to t1, where its decay meets its
    background, "the final background level following the decay" of 4.2.2.3.
    The 125 Hz octave falls to the level it holds before the direct sound
    0.7 s after it and stays there until the record sounds again at 1.991 s;
    its last tenth holds the later sound, 30 dB over that background, and
    offers no line over it. With that sound taken off every sample the band
    read NaN, and so did the one-third octaves of 126 Hz and 158 Hz, with
    100 Hz at 21.726 dB; L_J was NaN in all four. Read as the record that
    ends where it sounds again, the octave has its line, its t1 and
    30.541 dB, whatever the cut between 1.0 s and 1.99 s; with the later
    sound in it, it would read 32.598 dB, two just noticeable differences of
    G over it. The 200 Hz one-third octave drew a line down to the later sound,
    0.15 s after the direct sound, and read 26.980 dB and L_J 8.060 dB. The
    bands that end in their background do not move.
    """
    x = low_band_to_the_end()
    measured = levels_of(x, analysis)
    for name, expected in (("L_pE", exposure), ("G", exposure), ("L_J", late)):
        levels, advisories = measured[name]
        response = "lateral_ir" if name == "L_J" else "ir"
        np.testing.assert_allclose(levels, expected, atol=0.005)
        assert said(
            advisories,
            f"The {lowest} band of '{response}' holds a later sound: the level it "
            r"ends at stands over .* the record cut 1\.991 s after its direct sound",
        ), advisories
        assert said(advisories, LEFT_OUT), advisories
        assert not said(advisories, KEPT), advisories
        assert not said(advisories, OWN), advisories
    before = levels_of(x[:BEFORE_IT], analysis)
    for name, (levels, advisories) in before.items():
        np.testing.assert_allclose(levels, measured[name][0], atol=0.005)
        assert not said(advisories, LEFT_OUT), advisories


def test_a_faded_end_does_not_change_what_a_band_ends_at() -> None:
    """The record above, faded out over its last 0.1 s.

    The record ends under the background its decay met, so the band is read
    to where the fade starts (ISO 3382-1:2009, 4.2.2.3), and the level it
    ends at is read before it: the 125 Hz octave ends in the later sound as
    before, and reads the same 30.54 dB, where with that level taken off
    every sample it read 16.37 dB, and no L_J.
    """
    x = low_band_to_the_end()
    fade = round(0.1 * FS)
    x[-fade:] *= np.linspace(1.0, 0.0, fade)
    measured = levels_of(x, LOW_OCTAVES)
    for name, expected in (("L_pE", 30.541), ("L_J", 16.943)):
        levels, advisories = measured[name]
        assert levels[0] == pytest.approx(expected, abs=0.01)
        assert said(advisories, LEFT_OUT), advisories


def test_a_later_sound_left_out_before_80_ms_leaves_no_late_level() -> None:
    """L_J integrates from 80 ms (A.3.5), and a band cut before it has none.

    What lies past the cut is the later sound, which was left out and not
    found empty: the level is unknown, NaN, and not minus infinity.
    """
    x = low_band_to_the_end()
    fs = float(FS)
    response = auditorium._response(x, fs)
    bank = auditorium._bands(fs, *LOW_OCTAVES)
    integral = auditorium._open_integral(response, fs, bank, 0)
    assert integral.left_out is not None
    assert math.isnan(auditorium._late_level(integral, integral.stop))
    # Left out, whether or not the band had met its noise before the cut.
    integral = replace(integral, noise_met=False)
    assert math.isnan(auditorium._late_level(integral, integral.stop))
    assert math.isfinite(auditorium._late_level(integral, integral.stop - 1))


@pytest.mark.parametrize(
    ("analysis", "exposure", "late"),
    [
        pytest.param(
            LOW_OCTAVES,
            [36.256, 32.648, 35.380, 39.066],
            [27.902, 21.030, 21.967, 25.092],
            id="octaves",
        ),
        pytest.param(
            LOW_THIRDS,
            [31.035, 31.877, 31.663, 29.201],
            [22.211, 23.329, 23.788, 17.473],
            id="thirds",
        ),
    ],
)
def test_the_exposure_of_a_band_still_decaying_where_the_record_sounds_again(
    analysis: tuple[Any, int], exposure: list[float], late: list[float]
) -> None:
    """The octave still decays at 1.481 s, and is read up to there with no tail.

    It ends in its own decay, 16 dB over what it holds before the direct
    sound. With the level it ends at taken off every sample it read
    36.229 dB, and 36.281 dB with the later sound in it; read as the record that
    ends where it sounds again it reads 36.256 dB, and L_J 27.902 dB. Its line
    came out flatter than the decay, and its tail C (ISO 3382-1:2009, 5.3.3), 14.6 dB
    under the energy of the band, is left out: with it the band read 36.409 dB and
    28.161 dB. The two decays alone hold 36.28 dB and 27.95 dB. The 50 ms before the direct sound hold too little of a
    one-third octave to ask it, and what those end at lies under what they
    hold before the later sound: they do not move. What was left out and
    what was kept are each worth under 1 dB, and nothing is said.
    """
    measured = levels_of(low_band_still_decaying(), analysis)
    for name, expected in (("L_pE", exposure), ("G", exposure), ("L_J", late)):
        levels, advisories = measured[name]
        np.testing.assert_allclose(levels, expected, atol=0.005)
        for note in (LEFT_OUT, KEPT, OWN):
            assert not said(advisories, note), advisories
    if analysis is LOW_OCTAVES:
        alone = levels_of(low_band_still_decaying(alone=True), analysis)
        for name, (levels, _) in alone.items():
            assert measured[name][0][0] == pytest.approx(levels[0], abs=0.1)


# ---------------------------------------------------------------------------
# Records that end over the background they hold before their direct sound
# ---------------------------------------------------------------------------

#: Sample rate of the records below, and where their direct sound is: 50 ms in.
LOW_FS, LOW_PRE = 16000, 800

FOUR_OCTAVES: dict[str, Any] = {"limits": (125.0, 1000.0), "fraction": 1}
SIX_OCTAVES: dict[str, Any] = {"limits": (125.0, 4000.0), "fraction": 1}

#: What is said of the level a band with no line ends at in such a record, and
#: of the level a decay meets.
NO_FINAL_LEVEL = "it does not show the final background level of the band"
NOT_SHOWN = "so the level this decay meets is not shown to be background noise"
#: And of a band of it that is read before it rises to that level.
RISES = "rises to the level it ends at from a stretch it holds lower"


def sound_until_the_end(kind: str, t60: float) -> tuple[np.ndarray, np.ndarray, int]:
    """A decay, the same decay with a later sound over a background, and its start.

    A direct impulse and, from 10 ms after it, a white decay of ``t60`` 6 dB
    under it in energy. The record holds a white background 45 dB under the
    start of that decay, and 0.4 s after the decay is 56 dB down a noise between
    80 Hz and 400 Hz comes in and lasts to the end 0.8 s on, with a white burst
    of 50 ms 25 dB under that start: in the 125 Hz octave the noise lies 10 dB
    (``sus10``) or 20 dB (``sus20``) under the first 50 ms of the decay. The
    kind ``burst`` is a white burst of 50 ms 15 dB under, and no noise.
    """
    rng = np.random.default_rng([4242, 0, 50, round(10 * t60), 45, sum(map(ord, kind))])
    lag = round((t60 * 45.0 / 60.0 * 1.25 + 0.4) * LOW_FS)
    size, again = LOW_PRE + lag + round(0.8 * LOW_FS), LOW_PRE + lag
    start, burst = LOW_PRE + round(0.010 * LOW_FS), round(0.05 * LOW_FS)
    power = 10.0**-0.6 * (1.0 - math.exp(-2.0 * A60 / t60 / LOW_FS))
    clean = np.zeros(LOW_PRE + round(3.0 * t60 * LOW_FS) + LOW_FS)
    clean[LOW_PRE] = 1.0
    times = np.arange(clean.size - start) / LOW_FS
    clean[start:] = (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / t60)
    )
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=LOW_FS, output="sos")
    first = signal.sosfilt(octave, clean)[start : start + burst]
    x = clean[:size].copy()
    down = 1.5
    if kind != "burst":
        down = 2.5
        low_bands = signal.butter(4, [80.0, 400.0], "bandpass", fs=LOW_FS, output="sos")
        low = signal.sosfilt(low_bands, rng.standard_normal(size))
        low[:again] = 0.0
        held = float(np.mean(signal.sosfilt(octave, low)[again:] ** 2))
        under = 10.0 ** (-float(kind.removeprefix("sus")) / 10.0)
        x += low * math.sqrt(float(np.mean(first**2)) * under / held)
    x[again : again + burst] += math.sqrt(power * 10.0**-down) * rng.standard_normal(
        burst
    )
    x += math.sqrt(power * 10.0**-4.5) * rng.standard_normal(size)
    return clean, x, again - round(0.010 * LOW_FS)


@pytest.mark.parametrize(
    ("decay_filtering", "clarity", "centre", "cut"),
    [
        pytest.param(
            "time_reversed",
            [10.151, 11.621, 11.775, 12.100],
            [0.0139, 0.0131, 0.0131, 0.0134],
            0.768,
            id="time reversed",
        ),
        pytest.param(
            "forward",
            [10.150, 11.621, 11.775, 12.101],
            [0.0139, 0.0131, 0.0131, 0.0133],
            0.811,
            id="forward",
        ),
    ],
)
def test_a_band_that_rises_to_a_sound_the_record_ends_in_is_read_before_it(
    decay_filtering: str, clarity: list[float], centre: list[float], cut: float
) -> None:
    """A later sound held to the end of the record is no background of it.

    T = 0.8 s, and a low-frequency noise from 1.15 s after the direct sound to
    the end, 10 dB under the start of the decay in the 125 Hz octave. The record
    holds a background before its direct sound and ends over it: it does not show
    the final background level that ISO 3382-1:2009, 4.2.2.3 asks of it. A decay
    does not rise, so a band that rises to that end is read as the record cut
    before (5.3.3), and C80 of the 125 Hz octave is the 10.14 dB of the decay
    alone and the 10.15 dB of the record cut where the sound starts, where the
    whole record holds -0.18 dB. The 1 kHz octave, which the sound does not
    reach, is not cut and keeps its times.
    """
    clean, x, again = sound_until_the_end("sus10", 0.8)
    options: dict[str, Any] = {**FOUR_OCTAVES, "decay_filtering": decay_filtering}
    result, (text,) = recorded(room.room_parameters, x, LOW_FS, **options)
    np.testing.assert_allclose(result.c80, clarity, atol=0.003)
    np.testing.assert_allclose(result.ts, centre, atol=2e-4)
    assert text.startswith(f"The 125 Hz band {RISES}: the record ends over")
    assert NO_FINAL_LEVEL in text
    assert f"The record is cut {cut:.3f} s after its direct sound" in text
    alone, _ = recorded(room.room_parameters, clean, LOW_FS, **options)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.04)
    before, _ = recorded(room.room_parameters, x[:again], LOW_FS, **options)
    np.testing.assert_allclose(result.c80[:3], before.c80[:3], atol=0.01)
    np.testing.assert_allclose(
        [result.edt[3], result.t20[3], result.t30[3]],
        [alone.edt[3], alone.t20[3], alone.t30[3]],
        rtol=0.02,
    )
    assert result.t20_valid[3]
    assert result.t30_valid[3]
    for name in ("edt", "t20", "t30"):
        assert np.all(np.isnan(getattr(result, name)[:2])), name


def test_what_a_band_holds_after_it_rises_keeps_its_decay_times_clear() -> None:
    """No decay time is read within 10 dB of what was left out of the band.

    What the 500 Hz octave holds after the cut is 9 dB under the energy it is
    read with filtered over the reversed response, and lower still forward, where
    its three times are read.
    """
    _, x, _ = sound_until_the_end("sus10", 0.8)
    result, _ = recorded(room.room_parameters, x, LOW_FS, **FOUR_OCTAVES)
    assert np.all(np.isnan([result.edt[2], result.t20[2], result.t30[2]]))
    forward, _ = recorded(
        room.room_parameters, x, LOW_FS, **FOUR_OCTAVES, decay_filtering="forward"
    )
    np.testing.assert_allclose(
        [forward.edt[2], forward.t20[2], forward.t30[2]],
        [0.960, 0.797, 0.806],
        atol=0.001,
    )
    assert forward.edt_valid[2]
    assert forward.t20_valid[2]
    assert forward.t30_valid[2]


def test_with_nothing_before_the_direct_sound_the_end_is_not_said_to_be_over_it() -> (
    None
):
    """With 8 samples before its direct sound the same record holds no background."""
    _, x, _ = sound_until_the_end("sus10", 0.8)
    result, (text,) = recorded(
        room.room_parameters, x[LOW_PRE - 8 :], LOW_FS, **FOUR_OCTAVES
    )
    np.testing.assert_allclose(result.c80, [-0.180, 0.613, 6.985, 11.993], atol=0.003)
    assert "the record holds nothing before its direct sound" in text
    assert NO_FINAL_LEVEL not in text


def test_the_levels_of_a_band_that_rises_to_a_later_sound_leave_it_out() -> None:
    """L_pE, G and L_J read the band as the record cut before it rises.

    They are those of the decay alone within 0.03 dB, and L_J, of the record at
    half its amplitude, within 0.04 dB; with the later sound in it the 125 Hz
    octave held 2.7 dB and 10.3 dB more. Each names the lowest band it cut. The
    windows of the stage supports close before that sound, and both are read.
    """
    clean, x, _ = sound_until_the_end("sus10", 0.8)
    limits, zero = FOUR_OCTAVES["limits"], np.zeros(4)
    exposure, (text,) = recorded(
        room.sound_pressure_exposure_level, x, LOW_FS, limits=limits
    )
    alone, silence = recorded(
        room.sound_pressure_exposure_level, clean, LOW_FS, limits=limits
    )
    np.testing.assert_allclose(exposure, [33.12, 36.26, 39.36, 42.35], atol=0.01)
    np.testing.assert_allclose(exposure, alone, atol=0.03)
    assert not silence
    assert text.startswith(f"The 125 Hz band of 'ir' {RISES}, in a record that ends")
    assert "does not show the final background level of the band" in text

    strength, said_of_g = recorded(
        room.sound_strength, x, fs=LOW_FS, reference_level=zero, limits=limits
    )
    np.testing.assert_allclose(strength.strength, exposure, atol=1e-9)
    assert said_of_g == [text]

    sides: dict[str, Any] = {"fs": LOW_FS, "reference_level": zero, "limits": limits}
    late, (text,) = recorded(room.late_lateral_sound_level, x, 0.5 * x, **sides)
    np.testing.assert_allclose(late.levels, [16.56, 18.35, 21.27, 23.97], atol=0.01)
    side, _ = recorded(room.late_lateral_sound_level, clean, 0.5 * clean, **sides)
    np.testing.assert_allclose(late.levels, side.levels, atol=0.04)
    assert text.startswith(f"The 125 Hz band of 'lateral_ir' {RISES}")

    support, silence = recorded(room.stage_support, x, LOW_FS, limits=limits)
    np.testing.assert_allclose(
        support.late, [-11.90, -12.66, -12.79, -13.20], atol=0.01
    )
    assert not silence


def test_a_shorter_decay_that_rises_to_a_later_sound_is_read_before_it() -> None:
    """T = 0.4 s: the sound comes 0.78 s after the direct sound."""
    clean, x, _ = sound_until_the_end("sus10", 0.4)
    result, (text,) = recorded(room.room_parameters, x, LOW_FS, **FOUR_OCTAVES)
    np.testing.assert_allclose(result.c80, [14.70, 17.75, 16.41, 18.56], atol=0.01)
    alone, _ = recorded(room.room_parameters, clean, LOW_FS, **FOUR_OCTAVES)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.3)
    assert RISES in text
    late, _ = recorded(
        room.late_lateral_sound_level,
        x,
        0.5 * x,
        fs=LOW_FS,
        reference_level=np.zeros(4),
        limits=FOUR_OCTAVES["limits"],
    )
    np.testing.assert_allclose(late.levels, [13.22, 12.43, 16.78, 17.80], atol=0.01)


def test_the_decay_curve_of_a_band_ends_before_it_rises() -> None:
    """The curve of the 125 Hz octave follows the decay, and says what it left out.

    It falls to -29.61 dB at 0.3 s, for -29.31 dB of the decay alone, and ends
    0.629 s after the direct sound; with the later sound in it, it held -3.35 dB
    there and ran to the end of the record with no warning. ``truncation_level``
    is the level of what was left out.
    """
    clean, x, _ = sound_until_the_end("sus10", 0.8)
    curve, (text,) = recorded(room.decay_curve, x, LOW_FS, band=125.0)
    assert text.startswith(f"The 125 Hz band {RISES}")
    assert curve.times[-1] == pytest.approx(0.629, abs=0.001)
    assert curve.truncation_level == pytest.approx(-0.62, abs=0.01)
    alone, silence = recorded(room.decay_curve, clean, LOW_FS, band=125.0)
    assert not silence
    for each, level in ((curve, -29.61), (alone, -29.31)):
        held = float(np.interp(0.3, each.times, each.levels))
        assert held == pytest.approx(level, abs=0.02)


def test_a_band_is_cut_only_where_that_moves_what_it_reads() -> None:
    """The 1 kHz octave rises to the end as well, and is not cut.

    It would read C80 12.088 dB for 12.100 dB, under the 1 dB of ISO 3382-1:2009,
    Table A.1, and lose the EDT, T20 and T30 it reads right.
    """
    _, x, _ = sound_until_the_end("sus10", 0.8)
    whole, _ = recorded(room.room_parameters, x, LOW_FS, **FOUR_OCTAVES)
    assert whole.t20[3] == pytest.approx(0.808, abs=0.001)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay._BandReader, "reads_apart", lambda *_: True)
        cut, _ = recorded(room.room_parameters, x, LOW_FS, **FOUR_OCTAVES)
    assert cut.c80[3] == pytest.approx(12.088, abs=0.003)
    assert np.isnan(cut.t20[3])


def test_an_integration_limit_does_not_change_which_bands_are_cut() -> None:
    """The cut is told with no limit, and the band is then read up to the limit."""
    _, x, _ = sound_until_the_end("sus10", 0.8)
    record = acoustics._record(
        x, LOW_FS, FOUR_OCTAVES["limits"], 1, "time_reversed", None
    )
    for index in range(4):
        whole = record.analyse(index)
        limited = record.analyse(index, early=False, integration_limit=-30.0)
        cuts = [
            None if each.later is None else (each.later.witness, each.later.cut)
            for each in (whole, limited)
        ]
        assert cuts[0] == cuts[1]
        assert (cuts[0] is None) is (index == 3)
        assert limited.integration.stop < whole.integration.stop


@pytest.mark.parametrize(
    ("decay_filtering", "clarity"),
    [
        pytest.param(
            "time_reversed", [10.151, 11.621, 11.775, 12.100], id="time reversed"
        ),
        pytest.param("forward", [10.150, 11.621, 11.775, 12.101], id="forward"),
    ],
)
def test_zeros_after_a_sound_held_to_the_end_do_not_bring_it_back(
    decay_filtering: str, clarity: list[float]
) -> None:
    """The three lowest octaves read the decay with half a second of zeros too.

    Digital silence says that the record was recorded whole, and the whole 125 Hz
    octave holds the later sound: C80 was -0.18 dB for the 10.14 dB of the decay
    alone, and nothing was said. The record cut before the band rises ends in the
    background held before the direct sound, as no window laid over a decay does,
    so it is read there and the warning says so. The 1 kHz octave does not rise: it
    ends in the background it held before the direct sound, which is taken off, and
    reads the 12.10 dB of the record without zeros. Filtered forward, the 500 Hz
    octave meets a background 0.62 s in and is read up to it, which has a warning of
    its own.
    """
    _, x, _ = sound_until_the_end("sus10", 0.8)
    padded = np.concatenate([x, np.zeros(LOW_FS // 2)])
    result, (text, *others) = recorded(
        room.room_parameters,
        padded,
        LOW_FS,
        decay_filtering=decay_filtering,
        **FOUR_OCTAVES,
    )
    np.testing.assert_allclose(result.c80, clarity, atol=0.003)
    np.testing.assert_allclose(result.ts, [0.0139, 0.0131, 0.0131, 0.0134], atol=1e-4)
    assert text.startswith(f"The 125 Hz band {RISES}")
    said = "The decay line of the 500 Hz band met a background 0.620 s after"
    assert len(others) == (decay_filtering == "forward")
    assert all(other.startswith(said) for other in others)
    _, (before,) = recorded(
        room.room_parameters,
        x,
        LOW_FS,
        decay_filtering=decay_filtering,
        **FOUR_OCTAVES,
    )
    assert text == before


def test_the_middle_of_the_stretch_is_asked_where_its_end_still_rises() -> None:
    """A filter that delays the band puts the end of its lowest stretch past the rise.

    With a decay of 0.4 s filtered forward, the record cut at the end of the lowest
    stretch of the 125 Hz octave ends over the background it holds before its direct
    sound, and cut at the middle of it does not. The band is read there, C80
    14.70 dB for the 14.72 dB of the decay, and not from its samples, -0.23 dB.
    """
    clean, x, _ = sound_until_the_end("sus10", 0.4)
    alone = room.room_parameters(clean, LOW_FS, **FOUR_OCTAVES)
    result, advisories = recorded(
        room.room_parameters,
        np.concatenate([x, np.zeros(LOW_FS // 2)]),
        LOW_FS,
        decay_filtering="forward",
        **FOUR_OCTAVES,
    )
    assert result.c80[0] == pytest.approx(alone.c80[0], abs=0.1)
    assert advisories[0].startswith(f"The 125 Hz band {RISES}")


def test_every_measure_leaves_a_later_sound_out_with_zeros_after_it() -> None:
    """L_pE and the decay curve of the same record end before the band rises."""
    _, x, _ = sound_until_the_end("sus10", 0.8)
    padded = np.concatenate([x, np.zeros(LOW_FS // 2)])
    exposure, (text,) = recorded(
        room.sound_pressure_exposure_level,
        padded,
        LOW_FS,
        limits=FOUR_OCTAVES["limits"],
    )
    np.testing.assert_allclose(exposure, [33.12, 36.26, 39.36, 42.35], atol=0.01)
    assert text.startswith(f"The 125 Hz band of 'ir' {RISES}")
    curve, (text,) = recorded(room.decay_curve, padded, LOW_FS, band=125.0)
    assert curve.times[-1] == pytest.approx(0.629, abs=0.001)
    assert text.startswith(f"The 125 Hz band {RISES}")


def test_a_band_that_met_its_background_is_read_to_it_with_zeros_after_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 500 Hz octave of the same record, filtered forward.

    Its decay met the background 45 dB down before the later sound, which reaches
    this octave 10 dB or more over that background, and no cut before a rise is
    found for it. It is read up to where it met it, C80 11.78 dB for the 11.79 dB
    of the decay alone, with an EDT of 0.960 s and a T20 of 0.797 s, both valid.
    Taken as a window that holds what its samples hold it reads 6.98 dB.
    """
    _, x, _ = sound_until_the_end("sus10", 0.8)
    padded = np.concatenate([x, np.zeros(LOW_FS // 2)])
    options: dict[str, Any] = {"decay_filtering": "forward", **FOUR_OCTAVES}
    result, _ = recorded(room.room_parameters, padded, LOW_FS, **options)
    assert result.c80[2] == pytest.approx(11.775, abs=0.003)
    assert result.edt[2] == pytest.approx(0.960, abs=0.001)
    assert result.t20[2] == pytest.approx(0.797, abs=0.001)
    assert result.edt_valid[2]
    assert result.t20_valid[2]
    monkeypatch.setattr(_decay, "_level_before_silence", lambda *_: "")
    held, _ = recorded(room.room_parameters, padded, LOW_FS, **options)
    assert held.c80[2] == pytest.approx(6.984, abs=0.003)
    assert not held.edt_valid[2]


def test_a_level_that_moves_a_band_by_less_than_1_db_is_not_told_of() -> None:
    """A 0.5 s decay cut 75 ms in, over its background.

    The 125 Hz and 250 Hz octaves show no decay to fit, and the level each ends
    at, taken from every sample, would move its level by 0.2 dB, under the 1 dB
    of ISO 3382-1:2009, Table A.1.
    """
    x, limits = cut_while_it_decays(0.5, 0.15, 1), SIX_OCTAVES["limits"]
    response = auditorium._response(x, LOW_FS)
    bank = auditorium._bands(LOW_FS, limits, 1)
    for index in (0, 1):
        integral = auditorium._open_integral(response, LOW_FS, bank, index)
        taken = integral.unsettled * (integral.stop - integral.start) / LOW_FS
        assert 0.0 < taken < 0.1 * integral.energy[0]
    _, advisories = recorded(
        room.sound_pressure_exposure_level, x, LOW_FS, limits=limits
    )
    assert not advisories


def test_a_level_closed_along_a_line_does_not_rest_on_what_it_ends_at() -> None:
    """A 1 s decay cut 0.4 s in, over its background, shows a line in every octave.

    Each level is closed along that line, so none has an end to be told of as one
    of a band with no decay to fit.
    """
    x, limits = cut_while_it_decays(1.0, 0.4, 1), SIX_OCTAVES["limits"]
    response = auditorium._response(x, LOW_FS)
    bank = auditorium._bands(LOW_FS, limits, 1)
    assert response.part.ends_over_its_background
    for index in range(6):
        analysis = auditorium._band_decay(response, bank, index)
        assert math.isfinite(analysis.integration.decay_constant)
        integral = auditorium._open_integral(response, LOW_FS, bank, index)
        assert not integral.unsettled
    _, advisories = recorded(
        room.sound_pressure_exposure_level, x, LOW_FS, limits=limits
    )
    assert not advisories


def test_only_a_band_left_with_what_it_ends_at_can_be_moved_by_it() -> None:
    """The level a band ends at counts where its record does not show it is noise.

    It does not for a band whose noise was taken off, nor in a record that ends
    in the background it holds before its direct sound.
    """
    x, limits = cut_while_it_decays(0.5, 0.15, 1), (120.0, 130.0)
    _, late, again = sound_until_the_end("sus10", 0.8)
    for record, over in ((x, True), (late[:again], False)):
        whole = acoustics._record(record, LOW_FS, limits, 1, "time_reversed", None)
        response = auditorium._response(record, LOW_FS)
        analysis = whole.analyse(0)
        increments = np.ones(record.size)
        level = auditorium._unsettled_level(response, analysis, increments)
        assert level == (1.0 if over else 0.0)
        taken = replace(
            analysis, integration=replace(analysis.integration, noise_used=1e-6)
        )
        assert not auditorium._unsettled_level(response, taken, increments)


@pytest.mark.parametrize(
    ("kind", "t60", "clarity", "said_of_it"),
    [
        pytest.param(
            "sus20", 0.4, [22.802, 18.770, 17.701, 18.127], (), id="20 dB down"
        ),
        pytest.param(
            "burst", 0.8, [11.470, 12.438, 11.782, 11.656], (RESOUNDS,), id="burst"
        ),
    ],
)
def test_a_later_sound_that_moves_no_value_is_not_told_of(
    kind: str, t60: float, clarity: list[float], said_of_it: tuple[str, ...]
) -> None:
    """Nothing is said of a level that every band is read clear of.

    The sound 20 dB down is not reached by any band of a 0.4 s decay: C80 reads
    22.80, 18.77, 17.70 and 18.13 dB for 22.66, 18.84, 17.67 and 18.18 dB of the
    decay alone. After the burst the record ends in its background again.
    """
    _, x, _ = sound_until_the_end(kind, t60)
    result, advisories = recorded(room.room_parameters, x, LOW_FS, **FOUR_OCTAVES)
    np.testing.assert_allclose(result.c80, clarity, atol=0.003)
    assert len(advisories) == len(said_of_it), advisories
    for text, start in zip(advisories, said_of_it, strict=True):
        assert text.startswith(start)
        assert NO_FINAL_LEVEL not in text


def cut_while_it_decays(
    t60: float, fraction: float, seed: int, direct_db: float = 10.0
) -> np.ndarray:
    """A decay cut ``fraction`` of its reverberation time after its direct sound.

    A direct impulse and, from 5 ms after it, a white decay of ``t60``
    ``direct_db`` under it in energy, over a white background 60 dB under the
    start of the decay.
    """
    rng = np.random.default_rng([7, seed, round(10 * t60), 60, round(direct_db)])
    tail = round((2.0 * t60 + 0.5) * LOW_FS)
    power = 10.0 ** (-direct_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / LOW_FS))
    x = np.zeros(LOW_PRE + tail)
    x[LOW_PRE] = 1.0
    times = np.arange(tail - 80) / LOW_FS
    x[LOW_PRE + 80 :] += (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / t60)
    )
    x += math.sqrt(power * 1e-6) * rng.standard_normal(x.size)
    return x[: LOW_PRE + round(fraction * t60 * LOW_FS)]


#: What the advisory of a short decay says of a level read as the band's own
#: decay, by what shows it.
READ_AS_ITS_DECAY = (
    "that level was read as the decay of the band and not as its background noise "
    "(ISO 3382-1:2009, 5.3.3), so nothing was taken off."
)
BY_ITS_FALL = "the band is shown to fall 3 dB or more after the point where"
BY_THE_RECORD = "its broadband response still decays where the record ends"


@pytest.mark.parametrize(
    ("fraction", "seed", "direct_db", "clarity", "shown"),
    [
        pytest.param(
            0.25,
            1,
            10.0,
            [13.963, 12.418, 12.526, 12.164, 12.168, 12.318],
            {0: "record", 1: "falls"},
            id="cut 0.5 s in",
        ),
        pytest.param(
            0.15,
            1,
            5.0,
            [8.585, 8.507, 7.969, 8.129, 8.150, 7.788],
            {0: "record", 1: "falls", 2: "falls", 3: "falls", 4: "falls", 5: "falls"},
            id="cut 0.3 s in",
        ),
    ],
)
def test_a_band_of_a_decay_cut_over_its_background_meets_no_noise(
    fraction: float,
    seed: int,
    direct_db: float,
    clarity: list[float],
    shown: dict[int, str],
) -> None:
    """The level the line of its direct sound meets is the decay itself.

    2 s of reverberation, cut while it decays. A line through the first
    decibels of a band follows its direct sound and meets the level of its last
    tenth before the end: taken off as noise, the decay left C80 of the 250 Hz
    octave at 28.54 dB where the record not cut reads 12.55 dB. The band falls
    after that point, by itself or, in the narrow 125 Hz octave, by its best
    estimate in a record whose broadband response still decays, so the level is
    its own and nothing is taken off. The advisory of the lowest band says so.
    """
    x = cut_while_it_decays(2.0, fraction, seed, direct_db)
    result, (tailed, untailed) = recorded(
        room.room_parameters, x, LOW_FS, **SIX_OCTAVES
    )
    np.testing.assert_allclose(result.c80, clarity, atol=0.003)
    record = acoustics._record(
        x, LOW_FS, SIX_OCTAVES["limits"], 1, "time_reversed", None
    )
    assert record.verdict is not None
    assert record.verdict.still_decays
    analyses = [record.analyse(index) for index in range(6)]
    met = [analysis.integration.unmet for analysis in analyses]
    assert {index: witness for index, witness in enumerate(met) if witness} == shown
    for index in shown:
        integration = analyses[index].integration
        assert not integration.seen
        assert integration.noise_used == pytest.approx(0.0)
    assert tailed.startswith("The 125 Hz band decays")
    assert BY_THE_RECORD in tailed
    assert tailed.endswith(READ_AS_ITS_DECAY)
    assert untailed.startswith("The 500 Hz band decays")
    assert not said([tailed, untailed], NOT_SHOWN)


def test_the_advisory_says_which_witness_showed_the_level_is_the_decay() -> None:
    """The 250 Hz octave of the same record, shown to fall by itself."""
    x = cut_while_it_decays(2.0, 0.25, 1)
    _, (text,) = recorded(
        room.room_parameters, x, LOW_FS, limits=(245.0, 255.0), fraction=1
    )
    assert text.startswith("The 250 Hz band decays")
    assert BY_ITS_FALL in text
    assert text.endswith(READ_AS_ITS_DECAY)


def test_a_band_read_past_the_level_its_line_met_is_not_said_to_have_met_none() -> None:
    """The octaves of a decay of 0.5 s cut 75 ms in, filtered forward.

    The line of the 500 Hz octave met the level it ends at, which is read as its
    decay, and the octave falls 12 dB to the end of the record: its advisory says
    both, and does not say that its line met nothing. The power of its last tenth
    is given as what it would be if it were a noise, 1 ms of Ts.
    """
    x = cut_while_it_decays(0.5, 0.15, 0, 5.0)
    _, (text,) = recorded(
        room.room_parameters, x, LOW_FS, **SIX_OCTAVES, decay_filtering="forward"
    )
    assert text.startswith(
        "The 500 Hz band decays 12 dB before the end of the record, and the level its "
        "decay line met before is read as its own decay"
    )
    assert "Were that level a noise" in text
    assert "taken off every sample, Ts would read 1 ms lower." in text
    assert "not yet met the noise" not in text
    assert text.endswith(READ_AS_ITS_DECAY)


def test_the_level_said_not_to_be_shown_to_be_noise_is_that_of_a_band_that_met_it() -> (
    None
):
    """The one-third octaves of a decay of 0.5 s cut 125 ms in, filtered forward.

    The lowest of them read under 30 dB is the 800 Hz one, whose line met no
    level. One was taken off the 2 kHz band, and the advisory names that band.
    """
    x = cut_while_it_decays(0.5, 0.25, 0, 0.0)
    _, advisories = recorded(
        room.room_parameters,
        x,
        LOW_FS,
        limits=(125.0, 4000.0),
        fraction=3,
        decay_filtering="forward",
    )
    (text,) = (each for each in advisories if "shown to be background noise" in each)
    assert text.startswith("The 800 Hz band decays 13 dB")
    assert "its decay line has not yet met the noise" in text
    assert "so the level the decay of the 2k Hz band meets is not shown to be" in text


def test_a_band_that_scatters_over_its_lowest_stretch_does_not_rise() -> None:
    """The 800 Hz one-third octave of a decay of 0.5 s cut 125 ms in.

    It ends over twice its lowest tenth, which is no more than two such stretches
    of noise do: with 99 % confidence it does not rise. Cut there, C80 reads
    20.4 dB for the 18.3 dB of the record not cut.
    """
    x = cut_while_it_decays(0.5, 0.25, 1, 10.0)
    result, advisories = recorded(
        room.room_parameters, x, LOW_FS, limits=(795.0, 805.0), fraction=3
    )
    assert result.c80[0] == pytest.approx(17.18, abs=0.01)
    assert not said(advisories, RISES), advisories


def test_a_quiet_later_sound_that_moves_c80_alone_is_left_out() -> None:
    """The noise comes in 1.53 s after the direct sound, 20 dB under the decay.

    Read whole, the 125 Hz octave gives C80 10.94 dB and a Ts within 10 ms of that
    of the decay alone, 9.09 dB: C80 by itself says the two readings are apart.
    """
    clean, x, _ = sound_until_the_end("sus20", 1.2)
    octave: dict[str, Any] = {"limits": (120.0, 130.0), "fraction": 1}
    result, (text,) = recorded(room.room_parameters, x, LOW_FS, **octave)
    alone, _ = recorded(room.room_parameters, clean, LOW_FS, **octave)
    assert result.c80[0] == pytest.approx(9.06, abs=0.01)
    assert result.c80[0] == pytest.approx(float(alone.c80[0]), abs=0.05)
    assert RISES in text


def test_a_level_names_a_band_it_cut_only_where_that_moves_it_by_1_db() -> None:
    """The quiet later sound moves C80 by 1.9 dB, and L_pE by less than 1 dB.

    The room parameters, a decay time and the curve of the 125 Hz octave name the
    band. Its exposure level is that of the decay alone and says nothing, and L_J,
    which holds the later sound beside less of the decay, names it.
    """
    clean, x, _ = sound_until_the_end("sus20", 1.2)
    limits = (120.0, 130.0)
    level, silence = recorded(
        room.sound_pressure_exposure_level, x, LOW_FS, limits=limits
    )
    alone, _ = recorded(
        room.sound_pressure_exposure_level, clean, LOW_FS, limits=limits
    )
    np.testing.assert_allclose(level, alone, atol=0.01)
    assert not silence
    _, (parameters,) = recorded(room.room_parameters, x, LOW_FS, limits=limits)
    _, (time,) = recorded(room.decay_time, x, LOW_FS, limits=limits)
    _, (curve,) = recorded(room.decay_curve, x, LOW_FS, band=125.0)
    sides: dict[str, Any] = {"fs": LOW_FS, "reference_level": np.zeros(1)}
    _, (late,) = recorded(
        room.late_lateral_sound_level, x, 0.5 * x, limits=limits, **sides
    )
    assert all(RISES in text for text in (parameters, time, curve, late))
    assert "would add more than 1 dB to its level" in late


@pytest.mark.parametrize("over_noise", [10.0, 30.0, 100.0])
def test_a_constant_offset_does_not_hide_that_a_record_ends_over_its_background(
    over_noise: float,
) -> None:
    """The same record on an offset 10, 30 and 100 times the rms of its noise.

    The offset holds most of the power before the direct sound and at the end of
    the record, which then lie within 10 dB of each other. About the offset, the
    record ends as far over its noise as with none, and its three lowest octaves
    are read before they rise. With the two powers compared as they are, C80 of
    the 125 Hz octave read -0.06 dB on the first of them.
    """
    clean, x, _ = sound_until_the_end("sus10", 0.8)
    noise = math.sqrt(float(np.mean(x[: LOW_PRE - 16] ** 2)))
    result, advisories = recorded(
        room.room_parameters, x + over_noise * noise, LOW_FS, **FOUR_OCTAVES
    )
    alone, _ = recorded(room.room_parameters, clean, LOW_FS, **FOUR_OCTAVES)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.5)
    assert said(advisories, RISES), advisories


def test_a_slow_noise_before_the_direct_sound_is_no_offset_of_the_record() -> None:
    """Five milliseconds of a 20 Hz noise read as an offset 20 dB over their rest.

    The record ends in that noise, about zero. Compared about what those five
    milliseconds stand at, its end would hold a hundred times their power and
    would stand over its background.
    """
    rng = np.random.default_rng(3)
    size, direct = round(1.5 * LOW_FS), round(0.005 * LOW_FS)
    times = np.arange(size) / LOW_FS
    x = 1e-3 * np.cos(2.0 * math.pi * 20.0 * times)
    x += 1e-4 * rng.standard_normal(size)
    fall = np.exp(-A60 * times[: size - direct] / 0.4)
    x[direct:] += 0.05 * rng.standard_normal(size - direct) * fall
    x[direct] += 1.0
    onset = _decay.broadband_onset(x, LOW_FS)
    about = _decay._AboutItsOffset.of(x, LOW_FS, onset)
    assert about is not None
    assert about.offset**2 > 20.0 * about.noise
    assert about.ends_over_it
    assert not _decay.GivenRecord(x, LOW_FS, onset).ends_over_its_background


def test_the_offset_alone_before_the_direct_sound_is_no_background() -> None:
    """A decay computed with no noise, on an offset, holds none to end over."""
    _, x, _ = sound_until_the_end("sus10", 0.8)
    x[:LOW_PRE] = 0.0
    onset = _decay.broadband_onset(x + 0.01, LOW_FS)
    assert onset.index == LOW_PRE
    assert not _decay.GivenRecord(x + 0.01, LOW_FS, onset).ends_over_its_background


def test_with_nothing_before_the_direct_sound_a_cut_decay_meets_a_noise() -> None:
    """Declared: 8 samples before it hold no background to end over.

    The levels the two lowest octaves meet are taken off, and C80 reads 15.87 dB
    and 27.76 dB for the 13.84 dB and 12.55 dB of the record not cut.
    """
    x = cut_while_it_decays(2.0, 0.25, 1)
    result, advisories = recorded(
        room.room_parameters, x[LOW_PRE - 8 :], LOW_FS, **SIX_OCTAVES
    )
    np.testing.assert_allclose(result.c80[:2], [15.870, 27.757], atol=0.003)
    assert advisories
    assert not said(advisories, NOT_SHOWN), advisories
    assert not said(advisories, "that level was read as the decay"), advisories


def test_a_decay_that_digital_silence_follows_meets_no_level_to_doubt() -> None:
    """The same record with zeros after it was recorded whole, to where it ends.

    The 125 Hz octave decays 26 dB before that silence and C, D and Ts are those
    of its samples, 14.16 dB of C80. It meets no level, so the advisory does not
    say of one that it is not shown to be background noise.
    """
    x = np.concatenate([cut_while_it_decays(2.0, 0.25, 1), np.zeros(4000)])
    result, (text,) = recorded(room.room_parameters, x, LOW_FS, **SIX_OCTAVES)
    assert result.c80[0] == pytest.approx(14.16, abs=0.01)
    assert text.startswith(
        "The 125 Hz band decays 26 dB before the digital silence after the record"
    )
    assert NOT_SHOWN not in text


def test_a_short_decay_that_meets_no_level_is_not_told_of_one() -> None:
    """The 500 Hz octave alone of the same record is read without its tail.

    Its line meets no level before the record ends, and its advisory says so
    already: there is no level to doubt.
    """
    x = cut_while_it_decays(2.0, 0.25, 1)
    _, advisories = recorded(
        room.room_parameters, x, LOW_FS, limits=(495.0, 505.0), fraction=1
    )
    assert advisories[0].startswith("The 500 Hz band decays 10 dB")
    assert "where its decay line has not yet met the noise" in advisories[0]
    assert not said(advisories, NOT_SHOWN), advisories


def test_a_band_of_separate_arrivals_keeps_the_level_its_line_met() -> None:
    """A record of separate arrivals has no decay for a line to follow.

    4 s of reverberation cut 0.6 s in, 10 dB under its direct sound, is read as
    separate arrivals. A line through the direct sound of a band met the level it
    ends at and took it off: no late energy was left in the 125 Hz octave, and
    C80 was NaN. The record ends over its background, so that level is the
    band's own, and C80 is that of its samples in every octave. With 8
    samples before its direct sound the record holds no background to end over,
    and the line is kept.
    """
    x = cut_while_it_decays(4.0, 0.15, 0)
    result, (at_its_end, text) = recorded(
        room.room_parameters, x, LOW_FS, **SIX_OCTAVES
    )
    np.testing.assert_allclose(
        result.c80, [11.880, 11.979, 12.083, 12.362, 11.823, 11.884], atol=0.003
    )
    assert at_its_end.startswith("No decay could be told in the 125 Hz band")
    assert NO_FINAL_LEVEL in at_its_end
    assert ARRIVALS in text
    assert text.endswith("; C, D and Ts are the record's own integrals.")
    result, (text,) = recorded(
        room.room_parameters, x[LOW_PRE - 8 :], LOW_FS, **SIX_OCTAVES
    )
    assert result.c80[3] == pytest.approx(29.046, abs=0.003)
    assert ARRIVALS in text


def test_a_band_with_its_noise_taken_off_and_no_line_is_not_said_to_have_one() -> None:
    """Of separate arrivals only a band on a line is read up to where it ends.

    A decay with a sound held after it, cut off, and 0.25 s of a background far
    under both: the record is read as separate arrivals. The 250 Hz and 500 Hz
    octaves have that background taken off and show no line, so C, D and Ts are
    the record's own integrals in every band.
    """
    _, x, _ = sound_until_the_end("sus10", 0.8)
    background = 1e-6 * np.random.default_rng(1).standard_normal(4000)
    x = np.concatenate([x, background])
    record = acoustics._record(
        x, LOW_FS, SIX_OCTAVES["limits"], 1, "time_reversed", None
    )
    integration = record.analyse(1).integration
    assert integration.seen
    assert math.isnan(integration.decay_constant)
    _, advisories = recorded(room.room_parameters, x, LOW_FS, **SIX_OCTAVES)
    (text,) = (each for each in advisories if ARRIVALS in each)
    assert text.endswith("; C, D and Ts are the record's own integrals.")


def test_a_decay_time_alone_says_nothing_of_the_energies_it_does_not_give() -> None:
    """``decay_time`` gives no C, D or Ts, and its advisory speaks of none."""
    x = cut_while_it_decays(4.0, 0.15, 0)
    _, (text,) = recorded(
        room.decay_time, x, LOW_FS, limits=SIX_OCTAVES["limits"], fraction=1
    )
    assert ARRIVALS in text
    assert text.endswith("No decay time is read in any band, and no tail is added.")


def test_the_broadband_response_of_separate_arrivals_is_named_as_what_it_is() -> None:
    """There is no lowest band in the broadband response."""
    x = cut_while_it_decays(4.0, 0.15, 0)
    record = acoustics._record(x, LOW_FS, None, 1, "time_reversed", None)
    own = "; C, D and Ts are the record's own integrals"
    assert record._arrivals_energies([]) == own
    said_of_it = record._arrivals_energies([0])
    assert said_of_it.startswith(f"{own}, except that the broadband response shows a ")
    assert "lowest" not in said_of_it


# ---------------------------------------------------------------------------
# A cut record that ends over its background before a later sound
# ---------------------------------------------------------------------------


def low_band_over_its_background(level_db: float, gain_db: float) -> np.ndarray:
    """A slow 125 Hz octave that a later sound finds over its background.

    A direct impulse and a white decay of 0.6 s from 10 ms after it, over a white
    background 90 dB under its start; in the 125 Hz octave a decay of 8 s,
    ``level_db`` against the other. The record sounds again 0.7 s after its
    direct sound with 50 ms of white noise, and from there to its end, 0.6 s on,
    the octave holds a noise ``gain_db`` over its last 0.1 s before.
    """
    rng = np.random.default_rng([7, 1])
    level, again = 0.02, LOW_PRE + round(0.7 * LOW_FS)
    x = np.zeros(again + round(0.6 * LOW_FS))
    x[LOW_PRE] = 1.0
    times = np.arange(x.size - LOW_PRE) / LOW_FS
    decay = level * rng.standard_normal(times.size) * np.exp(-A60 * times / 0.6)
    decay[:160] = 0.0
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=LOW_FS, output="sos")
    low = signal.sosfilt(octave, rng.standard_normal(x.size))[LOW_PRE:]
    low *= level * 10.0 ** (level_db / 20.0) / float(low.std())
    low *= np.exp(-A60 * times / 8.0)
    x[LOW_PRE:] += decay + low
    burst = level * 10.0**-0.5 * rng.standard_normal(x.size - again)
    burst[800:] = 0.0
    held = signal.sosfilt(octave, rng.standard_normal(x.size))[again:]
    before = low[again - LOW_PRE - 1600 : again - LOW_PRE]
    held *= math.sqrt(float(np.mean(before**2))) / float(held.std())
    x[again:] += burst + held * 10.0 ** (gain_db / 20.0)
    return x + level * 10.0**-4.5 * rng.standard_normal(x.size)


def test_a_band_read_as_a_cut_record_over_its_background_is_told_of_it() -> None:
    """The record cut before a later sound can end over its background as well.

    The 125 Hz octave holds a later sound and is read as the record cut before
    it, where it shows no decay to fit: that record holds a background before its
    direct sound and ends over it, so what the octave ends at there is not shown
    to be noise. The advisory of the later sound says so of C, D and Ts, and L_pE
    has a warning of its own, which names that record. The values are those of
    the cut record.
    """
    x = low_band_over_its_background(-26.0, 8.0)
    cut = LOW_PRE + round(0.69 * LOW_FS)
    options: dict[str, Any] = {"limits": (120.0, 130.0), "fraction": 1}
    result, advisories = recorded(room.room_parameters, x, LOW_FS, **options)
    before, (alone,) = recorded(room.room_parameters, x[:cut], LOW_FS, **options)
    assert NO_FINAL_LEVEL in alone
    np.testing.assert_allclose(result.c80, before.c80, atol=0.05)
    held = [text for text in advisories if "in a later sound" in text]
    assert len(held) == 1, advisories
    assert "That record shows no decay to fit there and ends over" in held[0]
    assert NO_FINAL_LEVEL in held[0]
    assert sum(NO_FINAL_LEVEL in text for text in advisories) == 1

    exposure, said_of_it = recorded(
        room.sound_pressure_exposure_level, x, LOW_FS, **options
    )
    level, _ = recorded(room.sound_pressure_exposure_level, x[:cut], LOW_FS, **options)
    np.testing.assert_allclose(exposure, level, atol=0.05)
    (text,) = (each for each in said_of_it if NO_FINAL_LEVEL in each)
    assert "the record it is read of, cut where it sounds again, ends over" in text


def test_a_decay_of_a_cut_record_over_its_background_is_told_of_it() -> None:
    """And so is a band that decays less than 30 dB on such a cut record.

    What is said of its tail ends with what the level it meets is not shown to
    be. A band whose decay meets no level there has none to doubt, and one that
    decays 30 dB or more is told nothing, as in a record read whole.
    """
    caution = acoustics._cut_caution(
        -22.0, lineless=False, untailed=False, buried=False, over=True, met=True
    )
    assert caution.text.endswith(
        "It ends over the background it holds before its direct sound, so the level "
        "that decay meets is not shown to be background noise (4.2.2.3)."
    )
    plain = acoustics._cut_caution(
        -22.0, lineless=False, untailed=False, buried=False, over=False, met=True
    )
    unmet = acoustics._cut_caution(
        -22.0, lineless=False, untailed=False, buried=False, over=True, met=False
    )
    assert unmet == plain
    assert caution.text.startswith(plain.text)
    deep = acoustics._cut_caution(
        -34.0, lineless=False, untailed=False, buried=False, over=True, met=True
    )
    assert deep == acoustics._CutCaution()
