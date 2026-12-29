#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Windows that close, in records that hold a sound beside the decay.

The stage supports of ISO 3382-1:2009, Equations (C.1) and (C.2), and an
interaural correlation up to a given time (Equation (B.1)) read the samples of
their record between two limits, whatever the band is read to hold. Two things
follow, and are held here:

- a window that closes after the band stops being its own decay holds another
  sound. A support it moves by more than 1 dB is not read; a correlation is read
  whole, with that sound, and says where it moves the coefficient by more than the
  0.075 that B.4 assumes;
- what a cut delivers by itself into a band (A.3.4) is asked of the samples the
  window is cut from, a later sound the band is read without among them.

The anchors are the same decays with no later sound and no cut.
"""

from __future__ import annotations

import math
import warnings
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay, auditorium
from phonometry.room._window_cuts import WindowCuts

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

    from phonometry.room._shared import BandBank

FS = 16000

#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)

#: Samples before the direct sound of every record.
PRE = 800

#: Half a second of digital silence.
SILENCE = np.zeros(FS // 2)

LOW_OCTAVES = (125.0, 1000.0)
STAGE_OCTAVES = (250.0, 2000.0)

#: What is said of a window that holds a sound beside the decay, of the support that
#: is not read for it, and of the correlation that is.
HELD = "a sound that is not the decay of the response inside the window that closes"
NOT_READ = "the window is not read there (NaN)."
CORRELATED = "The window is correlated whole, that sound in it"

#: What is said of a window that holds the level a band with no decay line ends at.
UNSETTLED = "the level it ends at is the response still decaying, a later sound or"

#: What is said of a band whose windows hold more of their cuts than of the response.
OF_ITS_CUTS = "holds too little beside the rest of the response to read"


def recorded(
    measure: Callable[..., Any], *args: object, **options: object
) -> tuple[Any, list[str]]:
    """``measure(*args, **options)``, and the text of each warning it gave."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        value = measure(*args, **options)
    return value, [str(warning.message) for warning in caught]


def decay(
    rng: np.random.Generator, t60: float, size: int
) -> tuple[NDArray[np.float64], float]:
    """An impulse and, 10 ms after it, a white decay 6 dB under it in energy.

    :return: The record, and the power its decay starts at.
    """
    x = np.zeros(size)
    x[PRE] = 1.0
    power = 10.0**-0.6 * (1.0 - math.exp(-2.0 * A60 / t60 / FS))
    times = np.arange(size - PRE - 160) / FS
    x[PRE + 160 :] = (
        math.sqrt(power) * rng.standard_normal(times.size) * np.exp(-A60 * times / t60)
    )
    return x, power


def later_sound(
    kind: str, t60: float, seed: int
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay over a background 45 dB down, and a sound 0.4 s after it has met it.

    ``sus10`` is a noise from 80 Hz to 400 Hz held to the end, 0.8 s on, 10 dB
    under the first 50 ms of the decay in the 125 Hz octave, with a white burst of
    50 ms at its start, and ``sus-6`` the same 6 dB over them; ``burst`` a white burst of 50 ms 15 dB under the start of
    the decay, and nothing else.

    :return: The decay alone, not cut, and the record.
    """
    rng = np.random.default_rng(
        [4242, seed, 50, round(10 * t60), 45, sum(map(ord, kind))]
    )
    again = PRE + round((t60 * 45.0 / 60.0 * 1.25 + 0.4) * FS)
    size, burst = again + round(0.8 * FS), round(0.05 * FS)
    clean, power = decay(rng, t60, PRE + round(3.0 * t60 * FS) + FS)
    x = clean[:size].copy()
    down = 1.5
    if kind != "burst":
        down = 2.5
        octave = signal.butter(4, [88.0, 177.0], "bandpass", fs=FS, output="sos")
        first = signal.sosfilt(octave, clean)[PRE + 160 : PRE + 160 + burst]
        low_bands = signal.butter(4, [80.0, 400.0], "bandpass", fs=FS, output="sos")
        low = signal.sosfilt(low_bands, rng.standard_normal(size))
        low[:again] = 0.0
        held = float(np.mean(signal.sosfilt(octave, low)[again:] ** 2))
        level = 10.0 ** (-float(kind[3:]) / 10.0)
        x += low * math.sqrt(level * float(np.mean(first**2)) / held)
    x[again : again + burst] += math.sqrt(power * 10.0**-down) * rng.standard_normal(
        burst
    )
    return clean, x + math.sqrt(power * 10.0**-4.5) * rng.standard_normal(size)


def low_sound_to_the_end(
    seed: int,
    *,
    low: float,
    wide_db: float,
    t60: float = 0.4,
    background_db: float = -60.0,
    at: float = 0.6,
    last: float = 3.0,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A decay over its background, and a noise under 100 Hz from a time to its end.

    :param seed: Which realisation.
    :param low: Root mean square of that noise, of the peak of the direct sound.
    :param wide_db: Level of a white noise that comes in with it, under the start of
        the decay.
    :param t60: The decay time.
    :param background_db: Level of the background, under the start of the decay.
    :param at: Seconds from the direct sound at which both come in.
    :param last: Seconds from the direct sound at which the record ends.
    :return: The decay over its background alone, and the record.
    """
    rng = np.random.default_rng([5, seed])
    size, again = PRE + round(last * FS), PRE + round(at * FS)
    x, power = decay(rng, t60, size)
    x += math.sqrt(power * 10.0 ** (background_db / 10.0)) * rng.standard_normal(size)
    alone = x.copy()
    under = signal.butter(8, 100.0, "low", fs=FS, output="sos")
    sound = signal.sosfilt(under, rng.standard_normal(size - again))
    sound *= low / float(np.std(sound))
    wide = math.sqrt(power * 10.0 ** (wide_db / 10.0))
    x[again:] += wide * rng.standard_normal(size - again) + sound
    return alone, x


def rising_low_sound(
    seed: int, *, t60: float, at: float, level_db: float
) -> NDArray[np.float64]:
    """A decay over a background 50 dB down, and a noise under 400 Hz that rises.

    :param seed: Which realisation.
    :param t60: The decay time.
    :param at: Seconds from the direct sound at which the noise comes in, to rise
        linearly in amplitude up to the end of the record at 1.3 s.
    :param level_db: Its mean power, over a tenth of that the decay starts at.
    """
    rng = np.random.default_rng([21, seed, int(100 * t60), int(1000 * at)])
    size, again = PRE + round(1.3 * FS), PRE + round(at * FS)
    decayed, power = decay(rng, t60, PRE + 4 * FS)
    low_bands = signal.butter(4, [80.0, 400.0], "bandpass", fs=FS, output="sos")
    sound = signal.sosfilt(low_bands, rng.standard_normal(size))
    sound[:again] = 0.0
    sound[again:] *= np.linspace(0.0, 1.0, size - again)
    sound *= math.sqrt(0.1 * power * 10.0 ** (level_db / 10.0)) / sound[again:].std()
    background = math.sqrt(1e-5 * power) * rng.standard_normal(size)
    return np.asarray(decayed[:size] + sound + background)


def analysed(
    x: NDArray[np.float64], limits: tuple[float, float], index: int
) -> tuple[auditorium._Response, BandBank, _decay.BandDecay]:
    """A record as the auditorium measures take it, its bands and one of them."""
    response = auditorium._response(x, FS)
    bank = auditorium._bands(FS, limits, 1)
    band = auditorium._analysed(response, FS, bank, index)
    assert bank is not None
    assert band is not None
    return response, bank, band


def named(texts: list[str], held: str, closes: str) -> str:
    """The bands named by the one warning that holds a text, of the window it closes.

    Empty where no warning holds it; more than one fails.
    """
    texts = [
        text for text in texts if held in text and f"closes {closes} after" in text
    ]
    assert len(texts) < 2
    return texts[0].split(" band")[0].split("in the ")[1] if texts else ""


# --- the supports of a stage -------------------------------------------------


@pytest.mark.parametrize("silence", [False, True], ids=["as it stops", "with zeros"])
@pytest.mark.parametrize(
    ("seed", "late", "early"),
    [
        (0, -20.122, [-5.188, -8.178, -6.987, -6.974]),
        (1, -18.941, [-8.588, -7.508, -8.810, -7.765]),
    ],
)
def test_a_late_support_that_holds_a_later_sound_is_not_read(
    seed: int, late: float, early: list[float], *, silence: bool
) -> None:
    """T = 0.4 s, and a sound under 400 Hz from 0.78 s on, inside the late window.

    The three lowest octaves read ST_Late 7 dB to 17 dB high with it. The
    125 Hz and 250 Hz octaves are read as the record cut before they rise; the
    decay of the 500 Hz octave met its background before them. The 1 kHz octave
    does not hold that sound, and the early window closes before it: both are those
    of the decay alone within 1 dB. The digital silence after the record changes
    nothing of it.
    """
    clean, x = later_sound("sus10", 0.4, seed)
    record = np.concatenate([x, SILENCE]) if silence else x
    read, texts = recorded(room.stage_support, record, FS, limits=LOW_OCTAVES)
    alone, quiet = recorded(room.stage_support, clean, FS, limits=LOW_OCTAVES)
    np.testing.assert_allclose(read.late, [np.nan, np.nan, np.nan, late], atol=0.01)
    np.testing.assert_allclose(read.early, early, atol=0.01)
    np.testing.assert_allclose(read.late[3], alone.late[3], atol=1.0)
    np.testing.assert_allclose(read.early, alone.early, atol=1.0)
    assert not quiet
    (text,) = (text for text in texts if HELD in text)
    assert silence or texts == [text]
    assert text.startswith(
        f"'ir' holds, in the 125 Hz, 250 Hz, 500 Hz bands, {HELD} 1 s after"
    )
    assert "would move its level by more than 1 dB" in text
    assert text.endswith(NOT_READ)


def test_what_shows_the_sound_of_each_band_is_the_cut_or_the_background_it_met() -> (
    None
):
    """The point a window is asked from, in the octaves of the record above.

    The sample the 125 Hz octave is cut at, and in the 500 Hz octave, read on the
    whole record, the end of its lowest tenth-long stretch, before the sound comes
    in at 0.78 s. The 1 kHz octave, which ends in its background, has none, and the
    broadband response is not asked.
    """
    _, x = later_sound("sus10", 0.4, 0)
    points = []
    for index in range(4):
        response, bank, band = analysed(x, LOW_OCTAVES, index)
        points.append(
            _decay.another_sound_from(
                response.live,
                FS,
                response.onset,
                bank,
                index,
                offset=response.offset,
                analysis=band,
            )
        )
        if index == 0:
            assert band.later is not None
            assert band.later.cut == points[0]
        if index == 2:
            assert band.later is None
    assert points[3] is None
    met = points[2]
    assert met is not None
    assert (met - PRE) / FS == pytest.approx(0.612, abs=0.002)
    # Of the 500 Hz octave: the power it held before it, over a tenth of the time
    # since the direct sound.
    response, bank, band = analysed(x, LOW_OCTAVES, 2)
    sound = auditorium._OtherSound.of(response, FS, bank, 2, band, x.size)
    assert sound is not None
    tenth = round(0.1 * (met - response.onset.start))
    energy = auditorium._window_energy(x[met - tenth : met], sound.kernel)
    assert sound.before == pytest.approx(energy / tenth, rel=1e-9)
    broadband = auditorium._analysed(response, FS, None, 0)
    assert broadband is not None
    unasked = auditorium._OtherSound.of(response, FS, None, 0, broadband, x.size)
    assert unasked is None


@pytest.mark.parametrize("at", [0.5, 0.9])
@pytest.mark.parametrize("level", [-20.0, -30.0, -40.0])
def test_a_weak_sound_inside_the_late_window_leaves_it_read(
    at: float, level: float
) -> None:
    """T = 0.8 s and a burst of 50 ms, 20 dB to 40 dB under the start of the decay.

    It moves ST_Late by 0.2 dB at the most, so the window is read, and nothing is
    said.
    """
    rng = np.random.default_rng(5)
    clean, power = decay(rng, 0.8, PRE + 4 * FS)
    x = clean[: PRE + round(1.8 * FS)].copy()
    first, burst = PRE + round(at * FS), round(0.05 * FS)
    x[first : first + burst] += math.sqrt(
        power * 10.0 ** (level / 10.0)
    ) * rng.standard_normal(burst)
    x += math.sqrt(power * 10.0**-5.5) * rng.standard_normal(x.size)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    alone, _ = recorded(room.stage_support, clean, FS, limits=LOW_OCTAVES)
    np.testing.assert_allclose(read.late, alone.late, atol=0.2)
    assert not texts


def test_the_background_after_the_point_of_a_band_is_no_other_sound() -> None:
    """A background 25 dB down, and a later sound that comes in after the window.

    The 500 Hz and 1 kHz octaves are read as the record cut inside that background,
    0.55 s and 0.76 s after the direct sound, where they hold least. What the late
    window holds after that is more background, at the power the band held just
    before: the support is read.
    """
    _, x = low_sound_to_the_end(
        1, low=0.05, wide_db=-10.0, t60=0.3, background_db=-25.0, at=1.2, last=2.6
    )
    read, texts = recorded(room.stage_support, x, FS, limits=STAGE_OCTAVES)
    np.testing.assert_allclose(read.late, [-19.04, -18.48, -19.91, -19.02], atol=0.01)
    assert not [text for text in texts if HELD in text]
    for index, at in ((1, 0.552), (2, 0.761)):
        response, bank, band = analysed(x, STAGE_OCTAVES, index)
        opens, closes = (response.sample(limit, FS) for limit in (0.1, 1.0))
        sound = auditorium._OtherSound.of(response, FS, bank, index, band, closes)
        assert sound is not None
        assert (sound.start - PRE) / FS == pytest.approx(at, abs=0.002)
        held, whole = (
            auditorium._window_energy(sound.x[first:closes], sound.kernel)
            for first in (sound.start, opens)
        )
        assert auditorium._moves_the_level(held, whole)
        assert not sound.moves(opens, closes)
        assert not sound.moves(opens, sound.start)
        # Nor in a window of that background that closes before the point.
        assert not sound.moves(sound.start - FS // 5, sound.start - FS // 10)


@pytest.mark.parametrize(
    ("seed", "low", "wide_db", "t60", "at", "late", "alone_db"),
    [
        (0, 0.03, -40.0, 0.9, 0.95, -12.71, -12.78),
        (5, 0.1, -40.0, 0.9, 0.8, -11.20, -11.62),
        (6, 0.03, -99.0, 0.6, 0.8, -14.44, -14.48),
    ],
)
def test_a_support_a_loud_sound_of_another_band_barely_moves_is_read(
    seed: int,
    low: float,
    wide_db: float,
    t60: float,
    at: float,
    late: float,
    alone_db: float,
) -> None:
    """A noise under 100 Hz, and the 500 Hz octave read within 0.5 dB of its decay.

    The octave is read as the record cut before it. What it holds of that noise is
    asked of the energies of windows: the integral of the whole record, whose
    increments are signed, sums to less than nothing over the tenth before the cut,
    and that taken off as a background would leave 1 dB and more of another sound.
    """
    alone, x = low_sound_to_the_end(seed, low=low, wide_db=wide_db, t60=t60, at=at)
    read, texts = recorded(room.stage_support, x, FS, limits=STAGE_OCTAVES)
    quiet, _ = recorded(room.stage_support, alone, FS, limits=STAGE_OCTAVES)
    assert read.late[1] == pytest.approx(late, abs=0.01)
    assert quiet.late[1] == pytest.approx(alone_db, abs=0.01)
    assert "500 Hz" not in named(texts, HELD, "1 s")
    response, bank, band = analysed(x, STAGE_OCTAVES, 1)
    closes = response.sample(1.0, FS)
    sound = auditorium._OtherSound.of(response, FS, bank, 1, band, closes)
    assert sound is not None
    increments = _decay.early_increments(sound.x, sound.kernel)
    tenth = round(0.1 * (sound.start - response.onset.start))
    assert np.sum(increments[sound.start - tenth : sound.start]) < 0.0
    assert sound.before >= 0.0


def test_a_support_that_holds_the_step_of_its_own_end_is_not_read() -> None:
    """The noise under 100 Hz comes in at 0.95 s, and the window cuts it at 1 s.

    ST_Late would read -14.64 dB and -17.76 dB in the 250 Hz and 500 Hz octaves, for
    -20.62 dB and -20.92 dB of the decay alone. In the second the integral of the
    whole record sums to less than nothing over the window, and what that holds past
    its decay is what its end at 1 s delivers.
    """
    alone, x = low_sound_to_the_end(0, low=0.1, wide_db=-40.0, at=0.95)
    read, texts = recorded(room.stage_support, x, FS, limits=STAGE_OCTAVES)
    quiet, _ = recorded(room.stage_support, alone, FS, limits=STAGE_OCTAVES)
    np.testing.assert_allclose(quiet.late[:2], [-20.62, -20.92], atol=0.01)
    np.testing.assert_allclose(read.late, [np.nan, np.nan, -18.89, -19.18], atol=0.01)
    assert named(texts, HELD, "1 s") == "250 Hz, 500 Hz"


def test_an_early_support_that_holds_a_later_sound_is_not_read() -> None:
    """T = 0.05 s, and a low sound that rises from 70 ms on, louder than the decay.

    The 125 Hz octave is cut before it 0.08 s after the direct sound, inside the early
    window: neither support of it is read, and each window has its own warning, the
    early one first. The decay alone gives ST_Early -19.6 dB there. The other octaves
    show no decay to fit beside that sound, which is said of the late window alone.
    """
    x = rising_low_sound(1, t60=0.05, at=0.07, level_db=20.0)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    assert math.isnan(read.early[0])
    assert math.isnan(read.late[0])
    np.testing.assert_allclose(read.early[1:], [-5.05, -11.93, -17.36], atol=0.01)
    assert named(texts, HELD, "0.1 s") == named(texts, HELD, "1 s") == "125 Hz"
    assert named(texts, UNSETTLED, "1 s") == "250 Hz, 500 Hz, 1k Hz"
    assert ["closes 0.1 s after" in text for text in texts] == [True, False, False]


@pytest.mark.parametrize("silence", [False, True], ids=["as it stops", "with zeros"])
def test_a_later_sound_that_hides_the_decay_is_told_as_an_end_not_shown(
    *, silence: bool
) -> None:
    """The low sound is 6 dB over the first 50 ms of the decay, and holds no line.

    No octave shows a decay beside it, so nothing says where it starts. ST_Late reads
    11.3 dB, 12.0 dB, 3.9 dB and -16.7 dB, for about -20 dB of the decay: the values
    stand, and the late window names the bands whose end would move it. The broadband
    response is asked it too.
    """
    _, x = later_sound("sus-6", 0.4, 0)
    record = np.concatenate([x, SILENCE]) if silence else x
    read, texts = recorded(room.stage_support, record, FS, limits=LOW_OCTAVES)
    np.testing.assert_allclose(read.late, [11.3, 12.0, 3.9, -16.7], atol=0.1)
    assert named(texts, UNSETTLED, "1 s") == "125 Hz, 250 Hz, 500 Hz, 1k Hz"
    assert not named(texts, UNSETTLED, "0.1 s")
    broadband, said = recorded(room.stage_support, record, FS, limits=None)
    assert broadband.late[0] == pytest.approx(-1.93, abs=0.01)
    assert [text for text in said if "no decay to fit in the broadband resp" in text]


def test_only_the_bands_the_level_of_their_end_would_move_are_named() -> None:
    """A noise under 100 Hz and a decay that no octave shows a line of.

    With the noise from 0.95 s on, 0.01 of the direct sound, the level of the end
    would move the late window of the two lowest octaves alone. Ten times that and
    from 0.6 s on, the 250 Hz octave is not read, for the cuts of its window, and is
    named by that warning and not by this one.
    """
    _, faint = low_sound_to_the_end(1, low=0.01, wide_db=-40.0, t60=0.9, at=0.95)
    for index in range(4):
        _, _, band = analysed(faint, STAGE_OCTAVES, index)
        assert math.isnan(band.integration.decay_constant)
    read, texts = recorded(room.stage_support, faint, FS, limits=STAGE_OCTAVES)
    np.testing.assert_allclose(read.late, [-10.62, -11.37, -11.72, -11.97], atol=0.01)
    assert named(texts, UNSETTLED, "1 s") == "250 Hz, 500 Hz"
    _, loud = low_sound_to_the_end(0, low=0.1, wide_db=-40.0)
    read, texts = recorded(room.stage_support, loud, FS, limits=STAGE_OCTAVES)
    np.testing.assert_array_equal(np.isnan(read.late), [True, False, False, False])
    assert named(texts, UNSETTLED, "1 s") == "500 Hz, 1k Hz, 2k Hz"
    assert [text for text in texts if f"250 Hz band of 'ir' {OF_ITS_CUTS}" in text]


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="nothing to hold the end against"
)
def test_a_sound_that_hides_the_decay_after_no_background_is_told() -> None:
    """The record of the low sound 6 dB over the decay, from its direct sound on.

    With nothing recorded before it, nothing says that the record ends over its
    background, and ST_Late reads 11.3 dB in the 125 Hz octave as before.
    """
    _, x = later_sound("sus-6", 0.4, 0)
    read, texts = recorded(room.stage_support, x[PRE:], FS, limits=LOW_OCTAVES)
    assert texts or read.late[0] < 0.0


def test_a_window_the_recording_does_not_reach_is_said_to_be_that_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A window not recorded whole holds nothing to say of a later sound."""
    monkeypatch.setattr(auditorium, "_unrecorded", lambda *_: True)
    _, x = later_sound("sus10", 0.4, 0)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    assert np.isnan(read.late).all()
    assert len(texts) == 2
    assert not [text for text in texts if HELD in text or UNSETTLED in text]


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="a later sound the band is not shown to hold",
)
def test_a_burst_over_a_background_inside_the_late_window_is_told() -> None:
    """The record goes back to its background, and no band ends in the burst.

    Each band meets its background before the burst and is read up to there, so
    nothing shows that the late window holds more than the decay: ST_Late of the
    125 Hz octave reads 2 dB or more over that of the decay alone, with no warning.
    """
    clean, x = later_sound("burst", 0.4, 0)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    alone, _ = recorded(room.stage_support, clean, FS, limits=LOW_OCTAVES)
    off = np.abs(read.late - alone.late) > 1.0
    assert texts or not off.any()


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="no level was taken off the band"
)
def test_a_later_sound_beside_a_line_that_met_no_level_is_told() -> None:
    """A low sound that rises from 0.6 s, and the 1 kHz octave of T = 0.05 s.

    A line is fitted to that octave and takes no level off it, so what it holds
    before the sound is not shown to be a background: ST_Late reads -21.7 dB, for
    -41.3 dB of the decay over its background, with nothing said of the octave.
    """
    x = rising_low_sound(0, t60=0.05, at=0.6, level_db=-3.0)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    said = named(texts, HELD, "1 s") + named(texts, UNSETTLED, "1 s")
    if "500 Hz" not in said:
        pytest.fail("the record is not the one described", pytrace=False)
    assert "1k Hz" in said or read.late[3] < -40.0


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="a sound taken for the background"
)
@pytest.mark.parametrize("seed", [0, 2])
def test_a_low_sound_before_the_decay_met_a_background_is_told(seed: int) -> None:
    """T = 1.2 s and a sound under 400 Hz from 0.4 s on, the decay 20 dB down.

    The decay of the 125 Hz octave meets that sound, and its level is taken off the
    whole window as if it were a background: ST_Late reads -20.8 dB for the -11.8 dB
    of the decay in one realisation, and is NaN in the other, with nothing said.
    """
    rng = np.random.default_rng([9, seed])
    size, again = PRE + round(1.8 * FS), PRE + round(0.4 * FS)
    clean, power = decay(rng, 1.2, PRE + 4 * FS)
    low_bands = signal.butter(4, [80.0, 400.0], "bandpass", fs=FS, output="sos")
    sound = signal.sosfilt(low_bands, rng.standard_normal(size))
    sound[:again] = 0.0
    sound *= math.sqrt(0.05 * power * 10.0**-1.5) / sound[again:].std()
    x = clean[:size] + sound + math.sqrt(1e-6 * power) * rng.standard_normal(size)
    read, texts = recorded(room.stage_support, x, FS, limits=LOW_OCTAVES)
    alone, _ = recorded(room.stage_support, clean, FS, limits=LOW_OCTAVES)
    assert texts or read.late[0] == pytest.approx(alone.late[0], abs=1.0)


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="the record ends near its background"
)
def test_a_low_sound_in_a_record_that_ends_near_its_background_is_told() -> None:
    """The broadband response ends within 10 dB of what it holds before the direct sound.

    The low sound lifts the 125 Hz octave more than 10 dB over the background it
    met, and ST_Late reads -15.3 dB, for the -21.5 dB of the decay. Whether a record
    ends over its background is asked of the broadband response, which does not.
    """
    alone, x = low_sound_to_the_end(2, low=5.2e-4, wide_db=-99.0, background_db=-40.0)
    limits = (125.0, 126.0)
    read, texts = recorded(room.stage_support, x, FS, limits=limits)
    quiet, _ = recorded(room.stage_support, alone, FS, limits=limits)
    assert texts or read.late[0] == pytest.approx(quiet.late[0], abs=1.0)


# --- the cuts of a window ----------------------------------------------------


def test_a_window_is_asked_the_cuts_of_the_samples_it_is_cut_from() -> None:
    """A noise under 100 Hz that the end of the late window cuts at 1 s.

    The 250 Hz octave is read as the record cut before that noise, and the step the
    window leaves in it at 1 s delivers more into the octave than half of what it
    holds of the response: ST_Late would read -0.45 dB, for -20.36 dB of the decay
    alone. The record cut before the noise has no cut at 1 s to ask, and said
    nothing. The same noise is cut in two ears by a correlation up to 1 s. An early
    window, which closes before it, is read.
    """
    alone, x = low_sound_to_the_end(2, low=0.1, wide_db=-40.0)
    _, other = low_sound_to_the_end(6, low=0.1, wide_db=-40.0)
    quiet, _ = recorded(room.stage_support, alone, FS, limits=STAGE_OCTAVES)
    assert quiet.late[0] == pytest.approx(-20.36, abs=0.01)
    read, texts = recorded(room.stage_support, x, FS, limits=STAGE_OCTAVES)
    assert math.isnan(read.late[0])
    np.testing.assert_allclose(read.early, quiet.early, atol=0.1)
    (text,) = (text for text in texts if OF_ITS_CUTS in text)
    assert text.startswith(f"The 250 Hz band of 'ir' {OF_ITS_CUTS} the late support")
    assert "the cut of the window 1000 ms after the direct sound" in text

    response, bank, band = analysed(x, STAGE_OCTAVES, 0)
    assert band.later is not None
    assert band.later.cut < response.sample(1.0, FS)
    (cuts,) = auditorium._band_cuts((response,), bank, 0, (band,))
    assert cuts is not None
    assert cuts.share(response.sample(1.0, FS)) > 0.5
    before = response.cut_at(band.later.cut, band.later.verdict)
    integral = auditorium._open_integral(before, FS, bank, 0)
    assert integral.cuts is not None
    assert cuts.whole == pytest.approx(integral.cuts.whole, rel=1e-12)

    ears, _ = recorded(
        room.interaural_cross_correlation,
        x,
        other,
        FS,
        window=(0.1, 1.0),
        limits=STAGE_OCTAVES,
    )
    assert math.isnan(ears.coefficient[0])


def test_an_open_correlation_that_starts_after_a_later_sound_holds_no_cut() -> None:
    """The left ear is read as the record cut before 0.6 s, and the window opens at 1 s.

    Nothing is correlated in the 250 Hz octave, and what is said is that its later
    sound was left out, not that the start of the window cuts it.
    """
    ears = [low_sound_to_the_end(seed, low=0.1, wide_db=-40.0)[1] for seed in (2, 6)]
    read, texts = recorded(
        room.interaural_cross_correlation,
        *ears,
        FS,
        window=(1.0, None),
        limits=(250.0, 251.0),
    )
    assert np.isnan(read.coefficient).all()
    assert not [text for text in texts if OF_ITS_CUTS in text]
    assert [text for text in texts if "rises to the level it ends at" in text]


def test_cuts_are_held_against_another_reading_of_the_band() -> None:
    """The cuts of six samples, against what the band is read to hold in three."""
    cuts = WindowCuts(
        start=10,
        held=np.array([6.0, 5.0, 4.0, 3.0, 2.0, 1.0]),
        leak=np.array([0.5, 0.0, 0.5, 0.0, 1.5, 3.0]),
    )
    held = np.array([2.0, 1.0, 0.25])
    beside = cuts.beside(held)
    # Its arrays are its own: nothing done to the one handed over reaches it.
    held[0] = 7.0
    assert not beside.held.flags.writeable
    assert not beside.leak.flags.writeable
    assert beside.whole == pytest.approx(2.0)
    assert [beside.share(sample) for sample in (10, 12, 14, 15, 16)] == [
        pytest.approx(share) for share in (0.25, 0.25, 0.75, 1.5, 0.0)
    ]
    assert cuts.share(15) == pytest.approx(0.5)
    # The span of an early decay is asked over what the band is read to hold.
    assert beside.share_of_span(10, 15) == pytest.approx(1.0 / 3.0)


# --- the correlation of two ears ---------------------------------------------


@pytest.mark.parametrize(
    ("window", "coefficient", "told"),
    [
        ((0.0, 1.0), [0.638, 0.568, 0.789, 0.815], "125 Hz, 250 Hz bands"),
        ((0.08, 1.0), [0.209, 0.170, 0.176, 0.167], "125 Hz band"),
        ((0.8, 1.0), [0.211, 0.171, 0.141, 0.211], "125 Hz, 250 Hz, 500 Hz bands"),
        ((0.08, 0.7), [0.072, 0.242, 0.159, 0.172], ""),
    ],
)
def test_a_correlation_that_closes_after_a_later_sound_is_read_with_it_and_told(
    window: tuple[float, float], coefficient: list[float], told: str
) -> None:
    """Two ears with independent later sounds from 0.78 s on, and four windows.

    A window up to 1 s is correlated whole. The bands named are those whose
    coefficient the sound moves by more than 0.075: of the window from 80 ms, only
    the 125 Hz octave, read at 0.209 for the 0.056 of the two decays alone. The one
    from 0.8 s holds nothing else in the three lowest octaves, and the one that
    closes at 0.7 s ends before it.
    """
    pairs = [later_sound("sus10", 0.4, seed) for seed in (0, 1)]
    ears, texts = recorded(
        room.interaural_cross_correlation,
        *(x for _, x in pairs),
        FS,
        window=window,
        limits=LOW_OCTAVES,
    )
    np.testing.assert_allclose(ears.coefficient, coefficient, atol=0.001)
    if not told:
        alone, _ = recorded(
            room.interaural_cross_correlation,
            *(clean for clean, _ in pairs),
            FS,
            window=window,
            limits=LOW_OCTAVES,
        )
        np.testing.assert_allclose(ears.coefficient, alone.coefficient, atol=0.02)
        assert not texts
        return
    (text,) = texts
    assert text.startswith(f"'left' or 'right' holds, in the {told}, {HELD} 1 s after")
    assert "moves the coefficient by more than 0.075" in text
    assert CORRELATED in text


@pytest.mark.xfail(
    strict=True, raises=AssertionError, reason="no band shows a decay beside it"
)
def test_a_later_sound_that_hides_the_decay_of_two_ears_is_told() -> None:
    """The low sound is 6 dB over the first 50 ms of the decay in each ear.

    Nothing says where it starts, and a correlation up to 1 s has no value to hold it
    against: the three lowest octaves read 0.13, 0.06 and 0.23, for the 0.73, 0.80
    and 0.81 of the two decays alone.
    """
    pairs = [later_sound("sus-6", 0.4, seed) for seed in (0, 1)]
    measure = room.interaural_cross_correlation
    (alone, _), (read, texts) = (
        recorded(measure, *ears, FS, window=(0.0, 1.0), limits=LOW_OCTAVES)
        for ears in zip(*pairs, strict=True)
    )
    assert texts or read.coefficient[:3] == pytest.approx(
        alone.coefficient[:3], abs=0.075
    )


def test_the_coefficient_a_later_sound_moves_is_the_largest_magnitude() -> None:
    """T = 0.3 s, two ears with independent later sounds, and a window from 80 ms.

    The three lowest octaves are named. In the 250 Hz one the largest magnitude of
    the correlation is that of a negative value, whose maximum would not move by the
    0.075 it is held to; the 500 Hz one moves by 0.086, little more than that.
    """
    ears = [later_sound("sus10", 0.3, seed)[1] for seed in (2, 3)]
    size = min(ear.size for ear in ears)
    read, texts = recorded(
        room.interaural_cross_correlation,
        *(ear[:size] for ear in ears),
        FS,
        window=(0.08, 1.0),
        limits=LOW_OCTAVES,
    )
    np.testing.assert_allclose(
        read.coefficient, [0.151, 0.023, 0.164, 0.205], atol=0.001
    )
    assert named(texts, HELD, "1 s") == "125 Hz, 250 Hz, 500 Hz"


def test_a_correlation_is_held_against_the_window_closed_at_the_first_sound() -> None:
    """The later sound comes in at 0.6 s in the left ear and at 0.8 s in the right.

    The 125 Hz octave holds one from 0.52 s in the left ear, and the coefficient moves
    by 0.37 from that of the window closed there. Closed where the right ear starts to
    hold its own, the window has the first sound in it already, and moves little.
    """
    ears = [
        low_sound_to_the_end(seed, low=0.02, wide_db=-40.0, t60=0.6, at=at, last=2.6)[1]
        for seed, at in ((0, 0.6), (1, 0.8))
    ]
    _, texts = recorded(
        room.interaural_cross_correlation,
        *ears,
        FS,
        window=(0.08, 1.0),
        limits=LOW_OCTAVES,
    )
    assert named(texts, HELD, "1 s") == "125 Hz"


def test_a_sound_that_moves_the_coefficient_and_not_the_level_is_told() -> None:
    """A background 30 dB down, and a later sound at 0.6 s in both ears.

    In the 250 Hz octave that sound moves the level of the window from the direct
    sound by less than 1 dB in each ear, and the coefficient by 0.099: 0.592, for the
    0.691 of the two decays over that background. What the two ears do not share
    counts in the correlation before it shows in a level, so the octave is named.
    """
    pairs = [
        low_sound_to_the_end(
            seed, low=0.1, wide_db=-20.0, t60=0.3, background_db=-30.0, last=2.6
        )
        for seed in (0, 1)
    ]
    options: dict[str, Any] = {"window": (0.0, 1.0), "limits": LOW_OCTAVES}
    measure = room.interaural_cross_correlation
    alone, _ = recorded(measure, *(ear for ear, _ in pairs), FS, **options)
    read, texts = recorded(measure, *(ear for _, ear in pairs), FS, **options)
    assert alone.coefficient[1] == pytest.approx(0.691, abs=0.001)
    assert read.coefficient[1] == pytest.approx(0.592, abs=0.001)
    assert named(texts, HELD, "1 s") == "125 Hz, 250 Hz"
    held = []
    for _, ear in pairs:
        response, bank, band = analysed(ear, LOW_OCTAVES, 1)
        window = response.onset.start, response.sample(1.0, FS)
        sound = auditorium._OtherSound.of(response, FS, bank, 1, band, window[1])
        if sound is not None:
            held.append(sound.moves(*window))
    assert held == [False]


def test_a_correlation_that_holds_nothing_before_a_later_sound_is_told(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ears that hold digital silence from 0.5 s to the sound, and a window in it.

    Before the sound there is nothing to correlate, so nothing says how far it moves
    the coefficient: it is all the window holds, and is told where it moves the level
    of the window in an ear.
    """
    ears = [later_sound("sus10", 0.4, seed)[1] for seed in (0, 1)]
    responses, bands = [], []
    for ear in ears:
        response, bank, band = analysed(ear, LOW_OCTAVES, 0)
        assert band.later is not None
        response.centred[PRE + FS // 2 : band.later.cut] = 0.0
        responses.append(response)
        bands.append(band)
    first, closes = PRE + round(0.55 * FS), PRE + FS
    left, right = responses
    curve = auditorium._correlation_curve(
        left.centred, right.centred, (first, closes), np.arange(-16, 17), bank, 0
    )
    asked = (left, right), (bands[0], bands[1]), bank, 0, FS, (first, closes), curve
    assert auditorium._correlates_another_sound(*asked, closed=True)
    assert not auditorium._correlates_another_sound(*asked, closed=False)
    monkeypatch.setattr(auditorium._OtherSound, "moves", lambda *_: False)
    assert not auditorium._correlates_another_sound(*asked, closed=True)


# --- the first 80 ms ---------------------------------------------------------


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="a sound within 80 ms is read as the response",
)
def test_a_sound_that_comes_in_within_the_first_80_ms_is_told() -> None:
    """T = 0.1 s, and a sound under 400 Hz held from 50 ms on in both responses.

    J_LF of the 125 Hz octave reads 0.68, for the 0.04 of the decay alone, and
    nothing is said.
    """
    rng = np.random.default_rng([7, 0])
    size, again = PRE + 2 * FS, PRE + round(0.05 * FS)
    omni, power = decay(rng, 0.1, size)
    lateral = 0.5 * decay(rng, 0.1, size)[0]
    lateral[PRE] = 0.0
    low_bands = signal.butter(4, [80.0, 400.0], "bandpass", fs=FS, output="sos")
    sound = signal.sosfilt(low_bands, rng.standard_normal(size))
    sound[:again] = 0.0
    sound *= math.sqrt(0.1 * power) / float(np.std(sound[again:]))
    background = math.sqrt(1e-6 * power)
    omni += background * rng.standard_normal(size)
    lateral += background * rng.standard_normal(size)
    measure = room.early_lateral_energy_fraction
    alone, quiet = recorded(measure, omni, lateral, FS, limits=LOW_OCTAVES)
    read, texts = recorded(
        measure, omni + sound, lateral + sound, FS, limits=LOW_OCTAVES
    )
    if quiet or alone.energy_fraction[0] != pytest.approx(0.036, abs=0.001):
        pytest.fail("the record is not the one described", pytrace=False)
    off = np.abs(read.energy_fraction - alone.energy_fraction) > 0.05
    assert texts or not off.any()
