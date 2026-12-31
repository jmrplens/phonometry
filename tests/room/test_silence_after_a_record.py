#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Records that end over their background, with digital silence after them.

A window laid over a measured response holds the background before its direct
sound, ends in the decay it cut and is followed by zeros, so it ends over that
background: it does not show "the final background level following the decay" of
ISO 3382-1:2009, 4.2.2.3. The zeros say that it was recorded whole, and each band
holds the energy of its samples. A record with a later sound or a louder
background over its end, padded with zeros, is the same to the library, and only
part of it can be told from a window:

- a band that rises to the level it ends at is cut before it rises only where that
  leaves a record that ends in the background held before the direct sound, and
  otherwise keeps the sound and says so;
- a band whose decay line met the level it ends at keeps that level and says so,
  unless it is shown to be the background the band held before the direct sound;
- a band that met a background far under the level it ends at is read up to it, and
  says what it leaves out where that moves it;
- the early decay time keeps 10 dB clear of the last tenth of the band.

The anchors are the same decays with no later sound and no noise, not cut, and on
the measured chapel the identity of ISO 3382-1:2009, Equations (A.1), (A.10) and
(A.11), which share their energies. The records of the first two readings, with
and without zeros, are in ``test_no_decay_records.py``, and the windows whose
bands are those of their samples in ``test_windowed_records.py``.
"""

from __future__ import annotations

import math
import warnings
from typing import TYPE_CHECKING, Any

import numpy as np
import oracle_data
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay, auditorium

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

FS = 16000

#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)

#: Half a second of digital silence.
SILENCE = np.zeros(FS // 2)

SIX_OCTAVES: dict[str, Any] = {"limits": (125.0, 4000.0), "fraction": 1}

#: What is said of a band that rises to its end and is not cut, of one whose decay
#: line met the level it ends at, and of one read up to a background it met.
RISES = "rises to the level it ends at from a stretch it holds lower"
LEFT_OUT = "The band is read up to there, as ISO 3382-1:2009, 5.3.3 reads one up to"
KEPT_AS_RECORDED = "so the band is read as recorded: "
MET = "met the level the band ends at, in a record that ends over the background"


def recorded(
    measure: Callable[..., Any], *args: object, **options: object
) -> tuple[Any, list[str]]:
    """``measure(*args, **options)``, and the text of each warning it gave."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        value = measure(*args, **options)
    return value, [str(warning.message) for warning in caught]


def of(advisories: list[str], text: str) -> list[str]:
    """The warnings that hold a text."""
    return [advisory for advisory in advisories if text in advisory]


def decay(
    rng: np.random.Generator, before: float, t60: float, direct_db: float, last: float
) -> tuple[NDArray[np.float64], float, int]:
    """An impulse and, 5 ms after it, a white decay ``direct_db`` under it in energy.

    :return: The record, the power its decay starts at, and where the impulse is.
    """
    direct = round(before * FS)
    start = direct + 80
    x = np.zeros(direct + round(last * FS))
    x[direct] = 1.0
    power = 10.0 ** (-direct_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / FS))
    times = np.arange(x.size - start) / FS
    x[start:] += (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / t60)
    )
    return x, power, direct


def sound_inside_the_decay(
    t60: float = 0.4,
    at: float = 0.2,
    last: float | None = None,
    sound_db: float = -10.0,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 0.4 s and a sound from 80 Hz to 400 Hz from 0.2 s to its end.

    The sound comes in 30 dB down the decay, before any band has met the
    background 45 dB down, and lies 10 dB under the first 50 ms of the decay in
    the 125 Hz octave. The record ends 0.8 s after it starts.

    :param t60: Another decay time.
    :param at: Seconds from the direct sound at which the sound starts, if not that.
    :param last: Seconds from the direct sound at which the record ends, if not that.
    :param sound_db: Another level of the sound over those 50 ms.
    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([105, 0, 4, 45, 10])
    clean, power, direct = decay(rng, 0.05, t60, 6.0, max(3.2, 1.5 * t60))
    again = direct + round(at * FS)
    size = direct + round((at + 0.8 if last is None else last) * FS)
    octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
    first = signal.sosfilt(octave, clean)[direct + 160 : direct + 960]
    low = signal.butter(4, [80.0, 400.0], "bandpass", fs=FS, output="sos")
    sound = signal.sosfilt(low, rng.standard_normal(size))
    sound[:again] = 0.0
    held = float(np.mean(signal.sosfilt(octave, sound)[again:] ** 2))
    sound *= math.sqrt(float(np.mean(first**2)) * 10.0 ** (sound_db / 10.0) / held)
    noise = math.sqrt(power * 10.0**-4.5) * rng.standard_normal(size)
    return clean, clean[:size] + sound + noise


def louder_from_the_direct_sound() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 0.6 s over a white noise 14 dB louder from the direct sound on.

    The noise lies 35 dB under the start of the decay, which every octave meets
    0.4 s in, and the record runs on in it to 2 s.

    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([91, 0, 6, 35, 14])
    clean, power, direct = decay(rng, 0.1, 0.6, 6.0, 2.5)
    size = direct + 2 * FS
    noise = math.sqrt(power * 10.0**-3.5) * rng.standard_normal(size)
    noise[: direct - 16] *= 10.0**-0.7
    return clean, clean[:size] + noise


def low_sound_over_its_own_background() -> tuple[
    NDArray[np.float64], NDArray[np.float64]
]:
    """A decay of 0.5 s that meets the noise it held before, and a low sound later.

    The white noise lies 28 dB under the start of the decay before the direct sound
    and after it. A sound from 60 Hz to 250 Hz comes in 2 s after the decay met it
    and is held for the last 0.8 s: the record ends over its background, and the
    octaves from 1 kHz up end in theirs.

    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([555, 0, 28])
    clean, power, direct = decay(rng, 0.3, 0.5, 6.0, 4.0)
    again = direct + round(2.25 * FS)
    size = again + round(0.8 * FS)
    low = signal.butter(4, [60.0, 250.0], "bandpass", fs=FS, output="sos")
    sound = signal.sosfilt(low, rng.standard_normal(size))
    sound[:again] = 0.0
    sound *= math.sqrt(0.1 * power / float(np.mean(sound[again:] ** 2)))
    noise = math.sqrt(power * 10.0**-2.8) * rng.standard_normal(size)
    return clean, clean[:size] + sound + noise


def window_after_an_echo() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A dry response with an echo, and a window that closes 40 ms into the echo.

    The room decays in 0.2 s and its echo, 12 dB down, comes 0.15 s after the direct
    sound with a decay of its own, both over a noise 80 dB under the direct sound.

    :return: The response, not cut, and the window with zeros after it.
    """
    rng = np.random.default_rng([20261227, 0, 2, 40])
    first, _, direct = decay(rng, 0.1, 0.2, 3.0, 2.0)
    echo, _, _ = decay(rng, 0.1, 0.2, 3.0, 2.0)
    again = round(0.15 * FS)
    whole = first + 1e-4 * rng.standard_normal(first.size)
    whole[again:] += 10.0 ** (-12.0 / 20.0) * echo[:-again]
    window = np.zeros(whole.size)
    stop = direct + again + round(0.04 * FS)
    window[:stop] = whole[:stop]
    return whole, window


def louder_over_its_end(
    over_db: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay of 0.8 s over a noise 50 dB under it that grows for the last 0.8 s.

    The noise is 16 dB quieter before the direct sound, so that neither level is the
    background the record held there.

    :param over_db: How much louder the noise is from 1.2 s after the direct sound
        on, where the decay has long met it.
    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng([12, 0, 38])
    clean, power, direct = decay(rng, 0.2, 0.8, 6.0, 3.0)
    again = direct + round(1.2 * FS)
    size = again + round(0.8 * FS)
    noise = math.sqrt(power * 1e-5) * rng.standard_normal(size)
    noise[again:] *= 10.0 ** (over_db / 20.0)
    noise[: direct - 16] *= 10.0 ** (-16.0 / 20.0)
    return clean, clean[:size] + noise


def cut_while_it_decays(
    t60: float, seconds: float, direct_db: float
) -> NDArray[np.float64]:
    """A decay cut ``seconds`` after its direct sound, 60 dB over its background."""
    key = [7, 0, round(10 * t60), 60, round(direct_db)]
    rng = np.random.default_rng(key)
    x, power, direct = decay(rng, 0.05, t60, direct_db, 2.0 * t60 + 0.5)
    x += math.sqrt(power * 1e-6) * rng.standard_normal(x.size)
    return x[: direct + round(seconds * FS)]


def test_a_band_that_rises_and_cannot_be_cut_is_kept_as_recorded_and_told_of() -> None:
    """A later sound inside the decay leaves no cut that ends in the background.

    The record cut before the 125 Hz octave rises still decays 10 dB or more over
    what it holds before its direct sound, as a window laid there would. Followed
    by no zeros the record is read so cut, C80 19.98 dB for the 19.99 dB of the
    decay alone. Followed by zeros each band holds its samples: C80 -0.34 dB, and
    the warning says where the band starts to rise. The 2 kHz and 4 kHz octaves,
    which the sound does not reach, meet the background they held before the direct
    sound and read as they do with no zeros.
    """
    clean, x = sound_inside_the_decay()
    alone = room.room_parameters(clean, FS, **SIX_OCTAVES)
    stops, _ = recorded(room.room_parameters, x, FS, **SIX_OCTAVES)
    result, advisories = recorded(
        room.room_parameters, np.r_[x, SILENCE], FS, **SIX_OCTAVES
    )
    assert stops.c80[0] == pytest.approx(alone.c80[0], abs=0.05)
    np.testing.assert_allclose(
        result.c80, [-0.337, 1.148, 7.359, 17.830, 18.089, 18.267], atol=0.005
    )
    np.testing.assert_allclose(result.c80[-2:], stops.c80[-2:], atol=1e-9)
    (text,) = of(advisories, RISES)
    assert text.startswith(
        f"The 125 Hz band {RISES}, 0.180 s after its direct sound, in a record that "
        "ends over the background it holds before its direct sound and that digital "
        "silence follows."
    )
    assert f"{KEPT_AS_RECORDED}its values hold the sound it ends in" in text
    assert text.endswith("cannot tell from the response (ISO 3382-1:2009, 4.2.2.3).")


def test_a_band_is_cut_only_before_a_rise_that_leaves_its_background(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Asked of the whole record alone, the same bands would be cut.

    With the cut record taken to end in its background, the 125 Hz octave of the
    record with zeros reads as it does with none, 19.98 dB: the condition is all
    that keeps a window laid over a decay from being cut inside it.
    """
    _, x = sound_inside_the_decay()
    over = _decay.GivenRecord.ends_over_its_background.func

    def of_the_whole(record: _decay.GivenRecord) -> bool:
        return record.x.size == x.size and over(record)

    monkeypatch.setattr(
        _decay.GivenRecord, "ends_over_its_background", property(of_the_whole)
    )
    result, _ = recorded(room.room_parameters, np.r_[x, SILENCE], FS, **SIX_OCTAVES)
    assert result.c80[0] == pytest.approx(19.984, abs=0.005)


def test_a_level_a_decay_met_before_silence_is_kept_and_told_of() -> None:
    """A background louder than the one before the sound is held in every octave.

    With no zeros after the record that level is taken off, and C80 is within
    0.3 dB of the decay alone. With zeros it can be the decay at the end of a
    window: the octaves hold it, C80 0.22 dB to 0.51 dB under the decay alone, and
    one warning names the lowest of the six.
    """
    clean, x = louder_from_the_direct_sound()
    alone = room.room_parameters(clean, FS, **SIX_OCTAVES)
    stops, silent = recorded(room.room_parameters, x, FS, **SIX_OCTAVES)
    result, (text,) = recorded(
        room.room_parameters, np.r_[x, SILENCE], FS, **SIX_OCTAVES
    )
    np.testing.assert_allclose(stops.c80, alone.c80, atol=0.3)
    assert not silent
    np.testing.assert_allclose(
        result.c80, [14.796, 14.097, 15.679, 14.862, 14.344, 14.257], atol=0.005
    )
    assert np.all(result.c80 < alone.c80)
    assert text.startswith(
        f"The decay line of the 125 Hz band, the lowest of 6 such bands, {MET}"
    )
    assert "nothing was taken off" in text
    assert "C, D and Ts hold it, and the record cannot tell" in text


#: Each auditorium measure on a record and half of it as the lateral response, or
#: on it at both ears, with how its warnings name the responses of a band and what
#: they say the band holds.
AUDITORIUM: tuple[Any, ...] = (
    pytest.param(
        lambda x: room.sound_pressure_exposure_level(x, FS, **SIX_OCTAVES),
        "'ir'",
        "level",
        id="exposure level",
    ),
    pytest.param(
        lambda x: room.sound_strength(x, fs=FS, reference_level=0.0, **SIX_OCTAVES),
        "'ir'",
        "level",
        id="sound strength",
    ),
    pytest.param(
        lambda x: room.late_lateral_sound_level(
            x, 0.5 * x, fs=FS, reference_level=0.0, **SIX_OCTAVES
        ),
        "'lateral_ir'",
        "level",
        id="late lateral level",
    ),
    pytest.param(
        lambda x: room.stage_support(x, FS, **SIX_OCTAVES),
        "'ir'",
        "level",
        id="stage support",
    ),
    pytest.param(
        lambda x: room.interaural_cross_correlation(
            x, x, FS, window=(0.08, 1.0), **SIX_OCTAVES
        ),
        "'left' and 'right'",
        "correlation",
        id="interaural correlation",
    ),
)


@pytest.mark.parametrize(("measure", "of_response", "held"), AUDITORIUM)
def test_every_open_measure_says_once_what_a_band_that_rises_holds(
    measure: Callable[[NDArray[np.float64]], Any], of_response: str, held: str
) -> None:
    """The lowest band is named once a call, with every response it is read from."""
    _, x = sound_inside_the_decay()
    _, advisories = recorded(measure, np.r_[x, SILENCE])
    (text,) = of(advisories, RISES)
    assert text.startswith(f"The 125 Hz band of {of_response} {RISES}, 0.180 s after")
    assert f"{KEPT_AS_RECORDED}its {held} holds the sound it ends in" in text


@pytest.mark.parametrize(("measure", "of_response", "held"), AUDITORIUM)
def test_every_open_measure_says_once_that_a_band_holds_the_level_it_met(
    measure: Callable[[NDArray[np.float64]], Any], of_response: str, held: str
) -> None:
    """The same of the level the decay line of a band met, and none without zeros."""
    _, x = louder_from_the_direct_sound()
    _, advisories = recorded(measure, np.r_[x, SILENCE])
    (text,) = of(advisories, MET)
    assert text.startswith(
        f"The decay line of the 125 Hz band of {of_response}, the lowest of 6 such "
        f"bands, {MET}"
    )
    assert f"the {held} of the band holds it, and the record cannot tell" in text
    _, advisories = recorded(measure, x)
    assert not of(advisories, MET)


def test_a_window_that_closes_before_the_rise_holds_nothing_of_it() -> None:
    """The lateral fraction closes at 80 ms, and the band rises 180 ms in.

    Its two windows hold no later sound, so only the level the 500 Hz octave met,
    and the 1 kHz one, is said, of both responses at once.
    """
    _, x = sound_inside_the_decay()
    y = np.r_[x, SILENCE]
    _, advisories = recorded(
        room.early_lateral_energy_fraction, y, 0.5 * y, fs=FS, **SIX_OCTAVES
    )
    assert not of(advisories, RISES)
    (text,) = of(advisories, MET)
    assert text.startswith(
        "The decay line of the 500 Hz band of 'ir' and 'lateral_ir', the lowest of 2 "
        f"such bands, {MET}"
    )


def test_a_correlation_that_closes_before_the_rise_holds_nothing_of_it() -> None:
    """The same of the early correlation of ISO 3382-1:2009, B.2, 0 s to 80 ms."""
    _, x = sound_inside_the_decay()
    y = np.r_[x, SILENCE]
    _, advisories = recorded(
        room.interaural_cross_correlation, y, y, FS, window=(0.0, 0.08), **SIX_OCTAVES
    )
    assert not of(advisories, RISES)
    assert of(advisories, MET)


def test_a_support_that_closes_before_the_rise_holds_nothing_of_it() -> None:
    """The late window of ISO 3382-1:2009, C.2 closes at 1 s, and the band rises later.

    A decay of 3 s with the same sound from 1.2 s on: the 125 Hz octave rises
    1.14 s after its direct sound, which the level of the record holds and neither
    support does.
    """
    _, x = sound_inside_the_decay(t60=3.0, at=1.2, sound_db=-22.0)
    y = np.r_[x, SILENCE]
    _, advisories = recorded(room.sound_pressure_exposure_level, y, FS, **SIX_OCTAVES)
    assert of(advisories, RISES)
    _, advisories = recorded(room.stage_support, y, FS, **SIX_OCTAVES)
    assert not of(advisories, RISES)


def test_two_ears_that_rise_at_different_times_are_each_given_their_own() -> None:
    """The time of the first is not that of the second, and the reader needs both."""
    first, second = (
        np.r_[sound_inside_the_decay(at=at, last=1.0)[1], SILENCE] for at in (0.27, 0.2)
    )
    seconds = []
    for ear in (first, second):
        _, advisories = recorded(
            room.sound_pressure_exposure_level, ear, FS, **SIX_OCTAVES
        )
        (text,) = of(advisories, RISES)
        seconds.append(text.split(" after its direct sound")[0].rsplit(", ", 1)[1])
    assert seconds[0] != seconds[1]
    _, advisories = recorded(
        room.interaural_cross_correlation,
        first,
        second,
        FS,
        window=(0.08, 0.9),
        **SIX_OCTAVES,
    )
    (text,) = of(advisories, RISES)
    assert (
        f"{seconds[0]} and {seconds[1]} after the direct sound of each, in a record"
        in text
    )


def test_a_band_not_read_is_not_told_of() -> None:
    """A response with no analysis leaves nothing noted of its band."""
    noted = auditorium.BandsBeforeSilence()
    auditorium._note_silence(noted, None, 0, {"ir": None}, 1.0)
    assert not noted.labels


@pytest.mark.parametrize(
    ("quantity", "ending"),
    [
        pytest.param(
            "reverberation",
            "The decay curve stops there and has that level taken off as background",
            id="reverberation",
        ),
        pytest.param(
            "early_decay",
            "nothing was taken off: if it is a background noise, the decay curve "
            "holds it",
            id="early decay",
        ),
    ],
)
def test_the_two_decay_curves_say_what_each_did_with_the_level_met(
    quantity: str, ending: str
) -> None:
    """The backward integral stops at the level, and the early curve holds it.

    ISO 3382-1:2009, 5.3.3 truncates the first where the line meets the level,
    whatever follows the record; the second is the energy of the samples.
    """
    _, x = louder_from_the_direct_sound()
    curve, (text,) = recorded(
        room.decay_curve, np.r_[x, SILENCE], FS, band=125.0, quantity=quantity
    )
    assert text.startswith(f"The decay line of the 125 Hz band {MET}")
    assert ending in text
    if quantity == "reverberation":
        assert curve.times[-1] == pytest.approx(0.378, abs=0.001)
    else:
        assert curve.times[-1] == pytest.approx(2.0 - 1.0 / FS)


@pytest.mark.parametrize(
    ("evaluation", "rising", "met"),
    [
        pytest.param(
            (0.0, -10.0), "decay curve holds", "nothing was taken off", id="early"
        ),
        pytest.param(
            (-5.0, -25.0), "decay curve rests on", "taken off as background", id="T20"
        ),
    ],
)
def test_the_decay_time_says_what_the_curve_it_reads_did(
    evaluation: tuple[float, float], rising: str, met: str
) -> None:
    """An early decay time reads the early curve, and any other the backward integral.

    The 125 Hz octave gives no decay time within 10 dB of the sound it holds, the
    500 Hz one none within 10 dB of its last tenth, and each is told of once.
    """
    _, x = sound_inside_the_decay()
    result, advisories = recorded(
        room.decay_time,
        np.r_[x, SILENCE],
        FS,
        evaluation_range=evaluation,
        **SIX_OCTAVES,
    )
    (rises,) = of(advisories, RISES)
    (level,) = of(advisories, MET)
    assert f"its {rising}" in rises
    assert met in level
    assert np.isnan(result.times[0])


def test_the_early_decay_time_of_a_window_keeps_clear_of_its_end() -> None:
    """A decay of 2 s cut 0.3 s in, 9 dB down, has no EDT to read.

    The 4 kHz octave of the window read 1.51 s, flagged valid, on a curve that ends
    with the window: the samples it holds end within 10 dB of the range of 10 dB
    that ISO 3382-1:2009, A.2.2 fits. It reads none.
    """
    x = np.r_[cut_while_it_decays(2.0, 0.3, 0.0), SILENCE]
    result, _ = recorded(room.room_parameters, x, FS, **SIX_OCTAVES)
    assert np.isnan(result.edt[-1])
    assert not result.edt_valid[-1]
    assert np.isfinite(result.c80[-1])


def test_an_early_curve_holds_the_level_its_decay_time_keeps_clear_of() -> None:
    """``truncation_level`` of the early curve is what the band ends at in a window.

    The energy the 4 kHz octave of the window above holds from the start of its last
    tenth on lies 17.8 dB under the whole, where the tail of its line lies 42.8 dB
    under it.
    """
    x = np.r_[cut_while_it_decays(2.0, 0.3, 0.0), SILENCE]
    curve, _ = recorded(room.decay_curve, x, FS, band=4000.0, quantity="early_decay")
    held = curve.times >= curve.times[-1] - 0.1 * (curve.times[-1] - curve.times[0])
    assert curve.truncation_level == pytest.approx(curve.levels[held][0], abs=0.1)
    assert curve.truncation_level == pytest.approx(-17.77, abs=0.01)


@pytest.mark.parametrize("evaluation", [(0.0, -10.0), (-5.0, -25.0)])
def test_an_integration_limit_takes_away_none_of_what_is_said(
    evaluation: tuple[float, float],
) -> None:
    """What a band ends at does not depend on where its integral is stopped.

    Nor does the last tenth its early decay time keeps clear of: the 500 Hz octave
    ends in the sound and reads no EDT with a limit either.
    """
    _, x = sound_inside_the_decay()
    options: dict[str, Any] = {"evaluation_range": evaluation, **SIX_OCTAVES}
    y = np.r_[x, SILENCE]
    free, said = recorded(room.decay_time, y, FS, **options)
    limited, advisories = recorded(
        room.decay_time, y, FS, integration_limit=-40.0, **options
    )
    assert len(of(said, RISES)) == len(of(said, MET)) == 1
    assert of(advisories, RISES) == of(said, RISES)
    assert of(advisories, MET) == of(said, MET)
    np.testing.assert_array_equal(np.isnan(limited.times), np.isnan(free.times))


def test_a_curve_that_stops_before_the_rise_is_not_said_to_run_to_the_end() -> None:
    """The backward integral of the 500 Hz octave stops at the level its line met.

    ISO 3382-1:2009, 5.3.3 truncates it there, 0.108 s in, and the band starts to
    rise after that. The 125 Hz octave has no such line: its curve does run to the end.
    """
    _, x = sound_inside_the_decay()
    y = np.r_[x, SILENCE]
    curve, advisories = recorded(room.decay_curve, y, FS, band=500.0)
    assert curve.times[-1] == pytest.approx(0.108, abs=0.001)
    (text,) = of(advisories, RISES)
    assert "0.224 s after its direct sound" in text
    assert "Its decay curve stops where its decay line meets the level" in text
    assert "to the end of the record:" not in text
    curve, advisories = recorded(room.decay_curve, y, FS, band=125.0)
    assert curve.times[-1] > 0.9
    (text,) = of(advisories, RISES)
    assert "the band is read to the end of the record: its decay curve rests on" in text


def test_a_band_in_the_background_it_held_before_reads_as_with_no_zeros() -> None:
    """The octaves a low sound does not reach end in their own background.

    The record does not, and with zeros after it each of its bands was read as
    recorded: the noise of the whole record took the C80 of the 1 kHz octave from
    15.90 dB to 12.81 dB, for the 16.02 dB of the decay. The band is shown to keep the
    level its decay met, which it held before the direct sound, so the noise is
    taken off (ISO 3382-1:2009, 5.3.3) as with no zeros.
    """
    clean, x = low_sound_over_its_own_background()
    three: dict[str, Any] = {"limits": (1000.0, 4000.0), "fraction": 1}
    alone = room.room_parameters(clean, FS, **three)
    stops, _ = recorded(room.room_parameters, x, FS, **three)
    result, _ = recorded(room.room_parameters, np.r_[x, SILENCE], FS, **three)
    np.testing.assert_allclose(result.c80, alone.c80, atol=0.4)
    for name in ("c50", "c80", "d50", "ts", "edt"):
        np.testing.assert_allclose(getattr(result, name), getattr(stops, name))


def test_a_level_a_band_is_not_shown_to_keep_is_not_taken_for_its_background(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A decay cut by a window can end no higher than what the band held before.

    With the level shown to move, the same octaves hold it and are told of.
    """
    _, x = low_sound_over_its_own_background()
    monkeypatch.setattr(_decay, "_keeps_its_level", lambda *_: False)
    result, advisories = recorded(
        room.room_parameters, np.r_[x, SILENCE], FS, limits=(1000.0, 4000.0)
    )
    np.testing.assert_allclose(result.c80, [12.808, 12.577, 12.867], atol=0.005)
    (text,) = of(advisories, MET)
    assert "if it is a background noise, C, D and Ts hold it" in text


def test_the_broadband_response_says_that_it_ends_in_an_unknown_level() -> None:
    """It is not asked whether it rises, and shows no decay line over the low sound.

    Every sample is read, C80 2.9 dB for the 15.8 dB of the decay, and the call says
    of it what it says of the record with no zeros.
    """
    clean, x = low_sound_over_its_own_background()
    y = np.r_[x, SILENCE]
    alone = room.room_parameters(clean, FS, limits=None)
    result, (text,) = recorded(room.room_parameters, y, FS, limits=None)
    assert result.c80[0] < alone.c80[0] - 10.0
    assert text.startswith("No decay could be told in the broadband response")
    assert "that level is the response still decaying, a later sound or" in text
    _, advisories = recorded(room.sound_pressure_exposure_level, y, FS, limits=None)
    (text,) = of(advisories, "shows no decay to fit")
    assert text.startswith("The broadband response of 'ir' shows no decay to fit")
    _, (text,) = recorded(room.decay_curve, y, FS, band=None)
    assert text.startswith("No decay could be told in the broadband response")


@pytest.mark.parametrize("limits", [(1000.0, 4000.0), None])
def test_a_window_that_closes_into_an_echo_says_what_it_leaves_out(
    limits: tuple[float, float] | None,
) -> None:
    """The echo is a sound of the response, and reads as a later sound would.

    The decay of the dry room meets its background before the echo comes in, and the
    band is read up to there: C80 is 16 dB over that of the whole response, and the
    warning says that what follows was left out. So does each measure it moves, and
    the exposure level, 0.3 dB under that of the whole response, says nothing.
    """
    whole, window = window_after_an_echo()
    options: dict[str, Any] = {"limits": limits, "fraction": 1}
    truth, advisories = recorded(room.room_parameters, whole, FS, **options)
    # The echo rises over the decay it follows: no T20 is read over both, where the
    # whole response gave 0.83 s to 0.90 s for a room of 0.2 s, flagged valid in the
    # 4 kHz octave and in the broadband response.
    assert advisories
    assert all("sounds again before its decay meets" in text for text in advisories)
    assert not np.any(truth.t20_valid)
    result, advisories = recorded(room.room_parameters, window, FS, **options)
    assert np.all(result.c80 > truth.c80 + 10.0)
    (text,) = of(advisories, LEFT_OUT)
    assert "met a background 0.1" in text
    assert "which would move C80 by more than 1 dB or Ts by more than 10 ms" in text
    assert "is left out: the record cannot tell whether it belongs" in text
    for measure in (room.decay_time, room.decay_curve):
        band = {"band": None if limits is None else 1000.0}
        chosen = options if measure is room.decay_time else band
        _, advisories = recorded(measure, window, FS, **chosen)
        assert len(of(advisories, LEFT_OUT)) == 1
    strength: dict[str, Any] = {"fs": FS, "reference_level": 0.0, **options}
    _, advisories = recorded(
        room.late_lateral_sound_level, window, 0.5 * window, **strength
    )
    (text,) = of(advisories, LEFT_OUT)
    assert "of 'lateral_ir'" in text
    assert "which would move its level by more than 1 dB" in text
    _, advisories = recorded(room.sound_strength, window, **strength)
    assert not of(advisories, LEFT_OUT)


def test_an_open_correlation_says_what_it_leaves_out_after_a_background() -> None:
    """It closes where the band meets its background, and a closed one holds it all."""
    _, window = window_after_an_echo()
    options: dict[str, Any] = {"limits": (1000.0, 4000.0), "fraction": 1}
    for stop, said in ((None, 1), (0.18, 0)):
        _, advisories = recorded(
            room.interaural_cross_correlation,
            window,
            window,
            FS,
            window=(0.0, stop),
            **options,
        )
        assert len(of(advisories, LEFT_OUT)) == said


@pytest.mark.parametrize(
    ("over_db", "kept"),
    [pytest.param(12.0, False, id="12 dB"), pytest.param(8.0, True, id="8 dB")],
)
def test_a_background_is_told_from_the_end_of_a_band_by_10_db(
    *, over_db: float, kept: bool
) -> None:
    """The margin the library trusts a level by, in every octave from 500 Hz up.

    A noise that grows 12 dB after the decay has met it is left out of a band, which
    reads the C80 of the decay within 0.01 dB and, moved by so little, is not told
    of. One that grows 8 dB is the level the band ends at: it is kept, as the end of
    a window is, and told of.
    """
    clean, x = louder_over_its_end(over_db)
    four: dict[str, Any] = {"limits": (500.0, 4000.0), "fraction": 1}
    alone = room.room_parameters(clean, FS, **four)
    result, advisories = recorded(room.room_parameters, np.r_[x, SILENCE], FS, **four)
    assert bool(of(advisories, MET)) is kept
    assert not of(advisories, LEFT_OUT)
    if kept:
        assert np.all(result.c80 < alone.c80 - 0.01)
    else:
        np.testing.assert_allclose(result.c80, alone.c80, atol=0.01)


def test_a_response_and_its_reference_are_told_of_once() -> None:
    """Each of the two warnings names both responses, in one call."""
    _, x = louder_from_the_direct_sound()
    y = np.r_[x, SILENCE]
    for measure, given, named in (
        (room.sound_strength, (y, 0.1 * y), "'ir' and 'reference_ir'"),
        (
            room.late_lateral_sound_level,
            (y, 0.5 * y, 0.1 * y),
            "'lateral_ir' and 'reference_ir'",
        ),
    ):
        *responses, reference = given
        _, advisories = recorded(
            measure, *responses, reference_ir=reference, fs=FS, **SIX_OCTAVES
        )
        (text,) = of(advisories, MET)
        assert text.startswith(f"The decay line of the 125 Hz band of {named}, the")


def test_a_window_of_separate_arrivals_is_not_said_to_lose_a_level() -> None:
    """Each band of it holds every sample, and the text says no less.

    4 s of reverberation cut 0.6 s in, 10 dB under its direct sound, is read as
    separate arrivals. A line through the direct sound of a band meets the level
    it ends at, which is taken off neither with zeros after the record nor
    without them.
    """
    x = cut_while_it_decays(4.0, 0.6, 10.0)
    stops, _ = recorded(room.room_parameters, x, FS, **SIX_OCTAVES)
    result, (text,) = recorded(
        room.room_parameters, np.r_[x, SILENCE], FS, **SIX_OCTAVES
    )
    np.testing.assert_allclose(result.c80, stops.c80, atol=1e-6)
    assert text.startswith("The response holds separate arrivals")
    assert text.endswith("; C, D and Ts are the record's own integrals.")


_NPZ = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"

TEN_THIRDS: dict[str, Any] = {"limits": (1000.0, 8000.0), "fraction": 3}


def chapel_window(
    seconds: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64], int]:
    """The St. Nicholas chapel, the same with zeros from an instant on, and its rate."""
    with np.load(_NPZ) as data:
        whole = np.asarray(data["w"], dtype=np.float64).ravel()
        fs = int(data["fs"])
    stop = _decay.broadband_onset(whole, fs).index + round(seconds * fs)
    window = np.zeros(whole.size)
    window[:stop] = whole[:stop]
    return whole, window, fs


def test_c50_is_the_early_strength_less_the_late_on_a_measured_chapel() -> None:
    """C50 = G_early - G_late, from the window of the chapel cut at 50 ms.

    The first 50 ms come from the window and the rest from the strength of the
    whole record less them. The window ends over the background the chapel holds
    before its direct sound, and its bands still hold what their samples hold: the
    identity stands within 0.017 dB in the ten one-third octaves from 1 kHz to
    8 kHz, where taking the level it ends at off the 2 kHz band as noise would cost
    it 1 dB of its early strength. That band is told of, as nothing tells the
    level its line met from a background.
    """
    whole, window, fs = chapel_window(0.05)
    options: dict[str, Any] = {"fs": fs, "reference_level": 0.0, **TEN_THIRDS}
    early, advisories = recorded(room.sound_strength, window, **options)
    total = room.sound_strength(whole, **options)
    late = 10.0 * np.log10(
        10.0 ** (total.strength / 10.0) - 10.0 ** (early.strength / 10.0)
    )
    c50 = room.room_parameters(whole, fs, **TEN_THIRDS).c50
    assert c50 == pytest.approx(early.strength - late, abs=0.05)
    (text,) = of(advisories, MET)
    assert text.startswith(f"The decay line of the 2k Hz band of 'ir' {MET}")
    assert not of(advisories, RISES)


def test_a_window_whose_response_still_decays_is_not_told_of_a_level() -> None:
    """The chapel cut 200 ms after its direct sound, and followed by zeros.

    Its broadband response still decays where the window ends, and the lines of the
    bands from 5 kHz up meet the level those end at before it. The same record
    with no zeros reads that level as their decay, so there is nothing to doubt,
    and no band is cut before a rise.
    """
    _, window, fs = chapel_window(0.2)
    for measure in (
        lambda: room.sound_strength(window, fs=fs, reference_level=0.0, **TEN_THIRDS),
        lambda: room.room_parameters(window, fs, **TEN_THIRDS),
    ):
        _, advisories = recorded(measure)
        assert advisories
        assert not of(advisories, MET)
        assert not of(advisories, RISES)
