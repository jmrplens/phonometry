#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Bands of a record that ends over the background it holds before its sound.

ISO 3382-1:2009, 4.2.2.3 asks a record to run on into "the final background
level following the decay", and one that ends over the background it holds before
its direct sound does not show it: what it ends at is the response still
decaying, a later sound or a louder background. A band of it is read before it
rises to that level, as a decay does not rise, and is read to its last sample
with nothing taken off where the level its decay line met is shown to be its own
decay. The anchors are the same decays with no noise and no later sound, not
cut.

The tests here hold conditions of those two readings on records where they
decide, what the readings cost, and what is said of them. The records of the two
readings themselves are in ``test_no_decay_records.py``.
"""

from __future__ import annotations

import math
import warnings
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay, acoustics

if TYPE_CHECKING:
    from numpy.typing import NDArray

FS = 16000

#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)

OCTAVES = ((125.0, 4000.0), 1)

#: What the warning of a band read before it rises says.
RISES = "rises to the level it ends at from a stretch it holds lower"


def advised(
    x: NDArray[np.float64], analysis: tuple[tuple[float, float], int] = OCTAVES
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """``room_parameters`` of a record, and the text of each warning it gave."""
    limits, fraction = analysis
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(x, FS, limits=limits, fraction=fraction)
    return result, [str(warning.message) for warning in caught]


def decay(
    rng: np.random.Generator, before: float, t60: float, direct_db: float, last: float
) -> tuple[NDArray[np.float64], float, int]:
    """An impulse and, 5 ms after it, a white decay ``direct_db`` under it in energy.

    :return: The record, the power its decay starts at, and where the impulse is.
    """
    direct = round(before * FS)
    start = direct + 80
    x = np.zeros(direct + round(last * FS))
    power = 10.0 ** (-direct_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / FS))
    x[direct] = 1.0
    times = np.arange(x.size - start) / FS
    x[start:] += (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / t60)
    )
    return x, power, direct


def band_pass(low: float, high: float) -> NDArray[np.float64]:
    return signal.butter(4, [low, high], "bandpass", fs=FS, output="sos")


def treble_in_a_steady_noise(
    seed: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A record cut while its low bands decay, and its high ones in a steady noise.

    A decay of 3 s from 60 Hz to 500 Hz and one of 0.3 s from 1.4 kHz up, over a
    noise of those high bands 20 dB louder from the direct sound on than before
    it, 30 dB under the start of the decay. The record is cut 1.2 s in.

    :return: The two decays alone, not cut, and the record.
    """
    rng = np.random.default_rng([101, seed, 3, 30])
    low, power, direct = decay(rng, 0.1, 3.0, 3.0, 7.0)
    high, _, _ = decay(rng, 0.1, 0.3, 6.0, 7.0)
    alone = np.zeros(low.size)
    alone[direct] = 1.0
    treble = signal.butter(4, 1400.0, "highpass", fs=FS, output="sos")
    clean = 3.0 * signal.sosfilt(band_pass(60.0, 500.0), low - alone)
    clean += signal.sosfilt(treble, high - alone) + alone
    size = direct + round(1.2 * FS)
    noise = math.sqrt(1e-3 * power) * signal.sosfilt(treble, rng.standard_normal(size))
    noise[: direct - 16] *= 0.1
    x = clean[:size] + noise
    return clean, x + math.sqrt(1e-6 * power) * rng.standard_normal(size)


def sound_inside_a_long_decay() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 1.6 s, and a sound from 80 Hz to 400 Hz from 0.5 s to its end.

    The sound is 8 dB under the start of the decay and comes in 19 dB down it,
    before any band has met the background 50 dB down. The record is cut 1.6 s
    after its direct sound.

    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([104, 0, 16, 8, 50])
    clean, power, direct = decay(rng, 0.05, 1.6, 6.0, 6.8)
    size = direct + round(1.6 * FS)
    sound = signal.sosfilt(band_pass(80.0, 400.0), rng.standard_normal(size))
    sound[: direct + round(0.5 * FS)] = 0.0
    x = clean[:size] + math.sqrt(power * 10.0**-0.8) * sound
    return clean, x + math.sqrt(power * 1e-5) * rng.standard_normal(size)


def noise_that_falls_back() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 0.5 s in a noise that jumps 9 dB at the direct sound and falls 8 dB.

    The noise starts 25 dB under the decay and falls up to the end of the record, 1.2 s
    after the direct sound. A sound from 80 Hz to 400 Hz, 8 dB under the start of the
    decay, runs from 0.5 s to that end.

    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([107, 0])
    clean, power, direct = decay(rng, 0.1, 0.5, 6.0, 3.0)
    size = direct + round(1.2 * FS)
    sound = signal.sosfilt(band_pass(80.0, 400.0), rng.standard_normal(size))
    sound[: direct + round(0.5 * FS)] = 0.0
    noise = math.sqrt(power * 10.0**-3.4) * rng.standard_normal(size)
    noise[direct:] *= 10.0 ** (np.linspace(9.0, 1.0, size - direct) / 20.0)
    return clean, clean[:size] + math.sqrt(power * 10.0**-0.8) * sound + noise


def decay_into_a_louder_noise() -> NDArray[np.float64]:
    """A decay of 1 s into a steady noise 40 dB under its start, 1.2 s long.

    Before the direct sound the noise is 15 dB under that.
    """
    rng = np.random.default_rng([108, 0])
    clean, power, direct = decay(rng, 0.2, 1.0, 6.0, 4.0)
    size = direct + round(1.2 * FS)
    noise = math.sqrt(power * 1e-4) * rng.standard_normal(size)
    noise[: direct - 16] *= 10.0**-0.75
    return clean[:size] + noise


def gap_after_the_direct_sound(seed: int) -> NDArray[np.float64]:
    """A direct sound that falls in 20 ms, and its reverberation 30 ms after it.

    T = 2 s, cut 0.2 s in: the lowest the record holds lies between the two.
    """
    rng = np.random.default_rng([11, seed])
    direct, gap = 800, 480
    x = np.zeros(direct + 3 * FS)
    x[direct] = 1.0
    times = np.arange(x.size - direct - gap) / FS
    power = 1.0 - math.exp(-A60 / FS)
    x[direct + gap :] = (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / 2.0)
    )
    x += math.sqrt(power * 1e-6) * rng.standard_normal(x.size)
    ring = np.random.default_rng([12, seed]).standard_normal(gap)
    x[direct : direct + gap] += 0.09 * ring * np.exp(-A60 * np.arange(gap) / FS / 0.02)
    return x[: direct + round(0.2 * FS)]


def a_second_sound_of_the_response(
    seed: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A response with a second sound of its own, cut soon after it.

    A decay of 1.4 s, and 0.45 s after its direct sound another of 1.2 s with a
    direct sound of its own, 1 dB under the first, as a far wall or a coupled space
    sends back. The background is 53 dB under the start of the first decay. The
    record is cut 0.53 s after the direct sound.

    :return: The response, not cut, and the record.
    """
    rng = np.random.default_rng([105, seed])
    clean, power, direct = decay(rng, 0.05, 1.4, 6.0, 4.5)
    second, _, _ = decay(rng, 0.0, 1.2, 6.0, 4.5)
    back = direct + round(0.45 * FS)
    clean[back:] += second[: clean.size - back] * 10.0 ** (-1.0 / 20.0)
    size = direct + round(0.53 * FS)
    noise = math.sqrt(power * 10.0**-5.3) * rng.standard_normal(size)
    return clean, clean[:size] + noise


def two_slopes_cut_short() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 0.6 s over one of 2.5 s that starts 18 dB under it, cut 0.55 s in.

    :return: The decays, not cut, and the record, over a background 60 dB down.
    """
    rng = np.random.default_rng([106, 0])
    clean, power, direct = decay(rng, 0.05, 0.6, 6.0, 5.0)
    decay(rng, 0.05, 3.0, 6.0, 5.0)
    times = np.arange(clean.size - direct - 80) / FS
    slower = rng.standard_normal(times.size) * np.exp(-A60 * times / 2.5)
    clean[direct + 80 :] += math.sqrt(power * 10.0**-1.8) * slower
    size = direct + round(0.55 * FS)
    return clean, clean[:size] + math.sqrt(power * 1e-6) * rng.standard_normal(size)


class LevelMet(NamedTuple):
    """What a band holds after its decay line met the level it ends at.

    :ivar witness: What shows that level to be its own decay; empty for none.
    :ivar still_decays: Whether the broadband response met no level.
    :ivar kept: How far its second half can be from keeping its level, in dB.
    :ivar fall: How far it falls, by its best estimate, in dB.
    :ivar error: The standard error of that fall.
    """

    witness: str
    still_decays: bool
    kept: float
    fall: float
    error: float


def level_met(
    monkeypatch: pytest.MonkeyPatch, x: NDArray[np.float64], index: int
) -> LevelMet:
    """What the band ``index`` of the octaves of a record is asked, and answers."""
    asked: list[LevelMet] = []
    own_level = _decay._own_level

    def listening(
        record: _decay._BandRecord,
        integration: _decay.Integration,
        reading: _decay.Verdict,
        q: NDArray[np.float64],
        stop: int,
    ) -> _decay.OwnLevel:
        witness = own_level(record, integration, reading, q, stop)
        line = _decay._level_line(q, integration.stop, stop)
        assert line is not None
        kept = _decay._shown_level(q, integration.stop, stop)
        asked.append(LevelMet(witness, reading.still_decays, kept, *line))
        return witness

    record = acoustics._record(x, FS, *OCTAVES, "time_reversed", None)
    with monkeypatch.context() as patch:
        patch.setattr(_decay, "_own_level", listening)
        record.analyse(index)
    return asked[0]


def test_a_band_in_a_steady_noise_keeps_its_noise_in_a_record_that_decays(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The octaves at 2 kHz and 4 kHz met a noise louder than the one before.

    They end over the background as the 1 kHz one does, in a record whose
    broadband response still decays, and keep their level after t1. The noise is
    taken off, and C80 and T20 are those of the decay alone.
    """
    clean, x = treble_in_a_steady_noise(0)
    result, _ = advised(x)
    alone, _ = advised(clean)
    np.testing.assert_allclose(result.c80[4:], alone.c80[4:], atol=0.1)
    np.testing.assert_allclose(result.t20[4:], alone.t20[4:], rtol=0.01)
    assert np.all(result.t20_valid[4:])
    for index in (4, 5):
        met = level_met(monkeypatch, x, index)
        assert met.still_decays
        assert met.kept < _decay._OWN_DECAY_FALL_DB
        assert not met.witness


def test_a_band_shown_to_keep_its_level_is_not_asked_whether_it_fell(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 1 kHz octave of another draw fell 4.4 dB after t1, and then no more.

    Its fall and the broadband response would show the level to be its decay; its
    second half, which keeps within 3 dB, shows it is not.
    """
    _, x = treble_in_a_steady_noise(9)
    met = level_met(monkeypatch, x, 3)
    assert met.still_decays
    assert met.fall == pytest.approx(4.44, abs=0.01)
    assert met.kept == pytest.approx(2.67, abs=0.01)
    assert not met.witness
    with monkeypatch.context() as patch:
        patch.setattr(_decay, "_shown_level", lambda *_: math.inf)
        assert level_met(patch, x, 3).witness == "record"


def test_a_band_that_does_not_fall_is_not_read_as_the_decay_of_its_record(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The broadband response still decays, and the 125 Hz octave fell 0.9 dB.

    Its error is 3.4 dB, so it is not shown to keep its level either. Its best
    estimate says that it met a level, and C80 is that of the decay not cut
    within the 1 dB of ISO 3382-1:2009, Table A.1.
    """
    clean, x = treble_in_a_steady_noise(0)
    met = level_met(monkeypatch, x, 0)
    assert met.still_decays
    assert met.kept > _decay._OWN_DECAY_FALL_DB
    assert met.fall == pytest.approx(0.92, abs=0.01)
    assert not met.witness
    result, _ = advised(x)
    alone, _ = advised(clean)
    assert result.c80[0] == pytest.approx(float(alone.c80[0]), abs=0.3)


def test_a_band_shown_to_fall_needs_no_word_of_the_broadband_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The 1 kHz octave falls 5.2 dB after t1, 3.3 dB of it past its error."""
    clean, x = treble_in_a_steady_noise(3)
    met = level_met(monkeypatch, x, 3)
    assert not met.still_decays
    assert met.fall - 2.0 * met.error > _decay._OWN_DECAY_FALL_DB
    assert met.witness == "falls"
    result, _ = advised(x)
    alone, _ = advised(clean)
    assert result.c80[3] == pytest.approx(float(alone.c80[3]), abs=0.15)


def test_a_band_that_ends_near_its_own_background_has_met_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The noise of the 1 kHz octave falls back towards what it was before.

    The record ends in a low sound, far over the background before its direct sound,
    and the octave within 10 dB of its own. The level its line met is a noise, though
    it is shown to fall after it: C80 is within 0.4 dB of that of the decay alone,
    and asked whether the level is its decay the octave would read 1.7 dB under it.
    """
    clean, x = noise_that_falls_back()
    octave = ((990.0, 1010.0), 1)
    alone, _ = advised(clean, octave)
    result, _ = advised(x, octave)
    assert alone.c80[0] == pytest.approx(17.40, abs=0.01)
    assert result.c80[0] == pytest.approx(17.08, abs=0.01)
    monkeypatch.setattr(_decay, "_over_its_background", lambda *_: True)
    asked, _ = advised(x, octave)
    assert asked.c80[0] == pytest.approx(15.75, abs=0.01)


LIMITS = (-30.0, -35.0, -45.0)


@pytest.mark.parametrize("limit", LIMITS)
def test_what_a_band_met_does_not_depend_on_the_integration_limit(limit: float) -> None:
    """A decay of 1 s into a steady noise 40 dB down, 15 dB over the one before.

    With no limit every octave has met that noise. Asked from where a limit stops the
    integral, from -30 dB on the 250 Hz and 500 Hz octaves would be shown to fall, as
    they still decay there. The octave at 1 kHz of the other record does fall after
    the level its line met, with a limit as with none.
    """
    for x, witnesses in (
        (decay_into_a_louder_noise(), [""] * 6),
        (treble_in_a_steady_noise(3)[1], ["", "", "", "falls", "", ""]),
    ):
        record = acoustics._record(x, FS, *OCTAVES, "time_reversed", None)
        for index, witness in enumerate(witnesses):
            free = record.analyse(index, early=False).integration
            limited = record.analyse(
                index, early=False, integration_limit=limit
            ).integration
            assert free.unmet == limited.unmet == witness
            assert limited.stop <= free.stop
            assert limited.noise_used == free.noise_used


@pytest.mark.parametrize("limit", LIMITS)
def test_a_limit_takes_off_a_decay_time_what_the_band_holds_after_it(
    limit: float,
) -> None:
    """The curve up to a limit is the whole one less what it holds from there on.

    ISO 3382-1:2009, Equation (3) with no C: the integral up to t1 is the one with no
    limit, its noise taken off, less its value at t1. The line over -5 dB to -25 dB is
    fitted here to that difference. The limit stands |limit| T / 60 after the direct
    sound of a decay of T = 1 s, unless the band meets its noise first.
    """
    x = decay_into_a_louder_noise()
    read = room.decay_time(x, FS, *OCTAVES, integration_limit=limit)
    whole = room.decay_time(x, FS, *OCTAVES)
    record = acoustics._record(x, FS, *OCTAVES, "time_reversed", None)
    for index in range(6):
        free = record.analyse(index, early=False).integration
        limited = record.analyse(index, early=False, integration_limit=limit)
        stop = limited.integration.stop
        if stop == free.stop:
            assert read.times[index] == whole.times[index]
            continue
        after = record.onset.index + limited.integration.record_start
        assert (stop - after) / FS == pytest.approx(-limit / 60.0, rel=0.12)
        held = free.energy[: stop - free.start] - free.energy[stop - free.start]
        # Less its noise, what is left just before the stop can be under nothing.
        levels = 10.0 * np.log10(np.maximum(held / held[0], 1e-9))
        first, last = (int(np.argmax(levels <= level)) for level in (-5.0, -25.0))
        times = np.arange(first, last + 1) / FS
        slope = np.polyfit(times, levels[first : last + 1], 1)[0]
        assert read.times[index] == pytest.approx(-60.0 / slope, rel=1e-9)
        assert read.times[index] < whole.times[index]


def test_a_record_that_took_a_level_for_noise_says_it_is_not_shown_to_be() -> None:
    """The 125 Hz octave decays under 30 dB, and the level it met was taken off.

    The record ends over its background, so nothing shows that level to be noise,
    and the advisory of the lowest band under 30 dB says so.
    """
    _, x = treble_in_a_steady_noise(0)
    _, advisories = advised(x)
    told = [text for text in advisories if "is not shown to be background" in text]
    assert len(told) == 1, advisories
    assert told[0].startswith("The 125 Hz band decays")


def test_a_cut_that_leaves_a_band_no_range_is_not_taken() -> None:
    """The 125 Hz octave rises where it has fallen 9 dB, too little to be read.

    The record cut there gives it a decay line, truncated 9 dB under its energy,
    where a tail would rest on under 15 dB of decay. It is read whole, C80 2.87 dB
    for the 9.64 dB of the decay alone, and the warning says that the record does
    not show its final background level.
    """
    octave = ((120.0, 130.0), 1)
    clean, x = sound_inside_a_long_decay()
    result, advisories = advised(x, octave)
    alone, _ = advised(clean, octave)
    assert result.c80[0] == pytest.approx(2.87, abs=0.01)
    assert alone.c80[0] == pytest.approx(9.64, abs=0.01)
    assert not any(RISES in text for text in advisories), advisories
    assert any("over the background it holds before" in text for text in advisories)


def test_a_filter_that_delays_the_rise_is_cut_at_the_middle_of_the_stretch() -> None:
    """The one-third octave at 200 Hz of the same record.

    At the end of its lowest stretch, 0.48 s after the direct sound, the cut
    record holds the rise already and its line is truncated 8 dB down; at its
    middle, 0.40 s, it is truncated 19 dB down.
    """
    clean, x = sound_inside_a_long_decay()
    analysis = ((195.0, 205.0), 3)
    result, advisories = advised(x, analysis)
    alone, _ = advised(clean, analysis)
    (told,) = (text for text in advisories if RISES in text)
    assert "The record is cut 0.402 s after its direct sound" in told
    assert result.c80[0] == pytest.approx(float(alone.c80[0]), abs=0.05)


def test_a_cut_band_that_meets_no_level_is_told_of_none() -> None:
    """The same band: its decay has met nothing where the record is cut.

    Its advisory says that the cut record shows no such point, and does not go on
    to doubt the level the decay meets there. Its level leaves the sound out, and
    the warning of it says so.
    """
    clean, x = sound_inside_a_long_decay()
    limits = (195.0, 205.0)
    _, advisories = advised(x, (limits, 3))
    (told,) = (text for text in advisories if RISES in text)
    assert "which shows no point where the decay of the band meets its" in told
    assert "On that record the band decays 23 dB before its noise floor" in told
    assert "that decay meets is not shown" not in told
    with pytest.warns(room.AuditoriumWarning, match=RISES):
        level = room.sound_pressure_exposure_level(x, FS, limits=limits, fraction=3)
    alone = room.sound_pressure_exposure_level(clean, FS, limits=limits, fraction=3)
    np.testing.assert_allclose(level, alone, atol=0.02)


def test_a_late_sound_of_the_response_is_left_out_as_a_later_one_is() -> None:
    """Declared: the record cannot tell that the sound belongs to the response.

    Every octave rises to the second sound the record is cut in, and is read
    before it: C80 reads 8 dB to 13 dB high and Ts a tenth of its value. The
    warning of the lowest says what was left out and that the record cannot tell.
    In the response not cut the same sound counts in every value.
    """
    clean, x = a_second_sound_of_the_response(0)
    result, advisories = advised(x)
    alone, _ = advised(clean)
    np.testing.assert_allclose(
        result.c80, [12.86, 10.64, 9.09, 9.83, 9.63, 9.99], atol=0.01
    )
    np.testing.assert_allclose(alone.c80, [0.41, 0.28, 0.2, 0.1, 0.03, 0.09], atol=0.01)
    assert np.all(result.ts < 0.025)
    assert np.all(alone.ts > 0.21)
    told = next(text for text in advisories if RISES in text)
    assert told.startswith("The 125 Hz band")
    assert "cannot tell whether that sound belongs to the response" in told


def test_an_edt_read_to_the_last_sample_can_lose_its_flag_and_keeps_its_value() -> None:
    """Declared: how far such a band falls is then known only from below.

    The 125 Hz octave of two slopes cut short met its own decay and is read to
    the last sample. Its EDT is that of the response not cut within 1 %, and its
    range is a lower bound of 32 dB, under the 35 dB the flag asks.
    """
    clean, x = two_slopes_cut_short()
    result, _ = advised(x)
    alone, _ = advised(clean)
    assert result.edt[0] == pytest.approx(float(alone.edt[0]), rel=0.01)
    assert alone.edt_valid[0]
    assert not result.edt_valid[0]
    assert result.early_decay_range is not None
    assert result.decay_range_is_lower_bound is not None
    assert result.early_decay_range[0] == pytest.approx(32.4, abs=0.1)
    assert result.decay_range_is_lower_bound[0]


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_gap_after_a_direct_sound_is_no_end_of_a_decay(seed: int) -> None:
    """A band is not cut before the first reflections.

    The lowest the bands hold is there, and a record cut there has a line, that
    of the direct sound, and nothing after 80 ms to read C80 from.
    """
    x = gap_after_the_direct_sound(seed)
    result, advisories = advised(x)
    assert not any(RISES in text for text in advisories), advisories
    assert result.ts[5] > 0.015
    readers = []
    reads_apart = _decay._BandReader.reads_apart

    def listening(
        self: _decay._BandReader, whole: _decay.BandDecay, short: _decay.BandDecay
    ) -> bool:
        apart = reads_apart(self, whole, short)
        integration = short.integration
        readers.append((integration.stop - integration.record_start, apart))
        return apart

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(_decay._BandReader, "reads_apart", listening)
        advised(x)
    assert readers
    assert not any(apart for _, apart in readers)
    assert all(end < 800 + round(0.03 * FS) for end, _ in readers)


def test_a_curve_with_no_decay_says_what_its_record_ends_at() -> None:
    """The 125 Hz octave of the long decay, and the same record with zeros after.

    ``truncation_level`` is plus infinity on the reverberation curve, and the
    warning says so of that curve alone. Digital silence says that the record
    was taken whole, and nothing is said.
    """
    _, x = sound_inside_a_long_decay()
    message = "No decay could be told in the 125 Hz band, and the record ends over"
    with pytest.warns(room.RoomAcousticsWarning, match=message) as caught:
        curve = room.decay_curve(x, FS, band=125.0)
    assert np.isposinf(curve.truncation_level)
    assert "(truncation_level is +inf)" in str(caught[0].message)
    with pytest.warns(room.RoomAcousticsWarning, match=message) as caught:
        early = room.decay_curve(x, FS, band=125.0, quantity="early_decay")
    assert np.isfinite(early.truncation_level)
    assert "truncation_level" not in str(caught[0].message)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        room.decay_curve(np.concatenate([x, np.zeros(FS)]), FS, band=125.0)


def test_a_curve_with_no_decay_in_a_record_that_ends_in_its_background_says_nothing() -> (
    None
):
    """A click over a steady noise shows no decay, and the record its final level."""
    x = 1e-2 * np.random.default_rng(4).standard_normal(2 * FS)
    x[FS // 2] += 1.0
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        curve = room.decay_curve(x, FS, band=125.0)
    assert np.isposinf(curve.truncation_level)


def test_digital_silence_after_the_record_keeps_every_sample_of_a_band() -> None:
    """Zeros say that the record was recorded whole, so no level is taken off.

    The 1 kHz octave is shown to fall after its line met the level it ends at, and
    is read to its last sample with zeros after the record or with none. The 2 kHz
    and 4 kHz octaves met the louder noise, which is taken off with none, C80
    within 0.2 dB of the decay alone. With zeros it can be the decay at the end of
    a window: they hold it, C80 1.0 dB and 1.2 dB lower, and are told of.
    """
    clean, x = treble_in_a_steady_noise(3)
    alone, _ = advised(clean)
    stops, _ = advised(x)
    result, advisories = advised(np.concatenate([x, np.zeros(FS)]))
    assert stops.c80[4:] == pytest.approx(alone.c80[4:], abs=0.2)
    assert result.c80[3] == pytest.approx(stops.c80[3], abs=0.03)
    assert result.c80[4:] == pytest.approx([20.715, 20.888], abs=0.005)
    (text,) = [text for text in advisories if "met the level the band ends at" in text]
    assert text.startswith("The decay line of the 2k Hz band, the lowest of 2 such")
