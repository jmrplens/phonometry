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
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import signal
from signal_contract import assert_same

from phonometry import room
from phonometry.room import _decay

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
RESOUNDS = "sounds again"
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
        warnings.simplefilter("always")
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


@pytest.mark.parametrize("analysis", [OCTAVES, BROADBAND], ids=["octaves", "broadband"])
def test_a_one_sample_click_is_one_arrival(
    analysis: tuple[Any, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A click of one sample in the tail is one arrival, not a later sound.

    It stays 10 dB over the noise no longer than the window around it.
    """
    x, _, fs = clicked(0.03, 1)
    result, advisories = analysed(x, analysis, fs)
    assert not said(advisories, RESOUNDS)
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, analysis, fs)
    assert_same(result, as_one_decay)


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
def test_weak_clicks_change_nothing(
    analysis: tuple[Any, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same clicks at a tenth of their height, -59 dB, are no later sound."""
    x, _, fs = clicked(0.003, 5)
    result, advisories = analysed(x, analysis, fs)
    assert not said(advisories, RESOUNDS)
    without_the_verdict(monkeypatch)
    as_one_decay, _ = analysed(x, analysis, fs)
    assert_same(result, as_one_decay)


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


def short_decay() -> np.ndarray:
    """A decay of T = 30 ms in a floor 60 dB down."""
    t = np.arange(round(0.3 * FS)) / FS
    tail = white(t.size, 1.0, 4) * np.exp(-A60 * t / 0.03)
    return with_floor(np.concatenate([np.zeros(PRE), tail, np.zeros(FS // 2)]), -60.0)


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


def test_a_short_decay_reads_its_decay_time() -> None:
    """A decay of T = 30 ms, which the 10 ms window resolves, is no arrival."""
    result, _ = analysed(short_decay(), BROADBAND)
    for field in ("edt", "t20", "t30"):
        assert float(getattr(result, field)[0]) == pytest.approx(0.030, rel=0.05)
        assert bool(getattr(result, f"{field}_valid")[0])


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


def image_room(order: int) -> np.ndarray:
    ir = room.image_source_rir(
        (7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=FS, max_order=order
    )
    return np.asarray(ir.ir)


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
    with the rules switched off, and none is gained. What they do take is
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
                warnings.simplefilter("always")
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


# ---------------------------------------------------------------------------
# What the analysis cannot tell
# ---------------------------------------------------------------------------


def exact_pair() -> np.ndarray:
    """Two impulses, 1.0 and 0.4, 39.6 ms apart, deconvolved from a sweep."""
    sweep = room.sweep_signal(FS, 20.0, 20000.0, 1.0)
    system = np.zeros(FS)
    system[100] = 1.0
    system[2000] = 0.4
    recorded = signal.fftconvolve(sweep, system)
    return np.asarray(room.impulse_response(recorded, sweep, FS))


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit. The pair deconvolved with no noise reads broadband EDT "
        "14.48 s, T20 11.59 s and T30 2.08 s, flagged valid: the impulses, "
        "band-limited to 20 Hz to 20 kHz by the sweep, leave -27.4 dB of the "
        "energy between the two arrivals and -35.9 dB after the second within "
        "20 samples, a fall no threshold of digital silence reaches and the "
        "reading of the broadband response takes for a decay. With any real "
        "background the pair is read as arrivals."
    ),
)
def test_a_numerically_exact_pair_reads_decay_times() -> None:
    ir = exact_pair()
    for analysis in (OCTAVES, BROADBAND):
        result, _ = analysed(ir, analysis)
        assert np.all(np.isnan(decay_times(result)))
