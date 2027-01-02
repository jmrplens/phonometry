#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The interaural correlation of two ears whose record is cut while they decay.

ISO 3382-1:2009, B.4 opens the late end of the window to "a time of the order of the
reverberation time", and the library closes it where the decay line of a band meets
the background (5.3.3). In a record cut 0.3 s after the direct sound the line is that
of the direct sound, and the level it meets 5 ms to 10 ms later is the decay itself: a
window closed there correlates the direct sound alone, which is one sound in both
ears, and reads 1.00 for an interaural coefficient of 0.78.

The anchor is the same pair of ears with no noise and not cut: two exponential decays
of noise of a known coherence, filtered here by the magnitude of a sixth-order
Butterworth band-pass and correlated apart from the library. The value a cut record
still misses is that of the decay past its end, and the warning that says so is asked
to name every band it moves.
"""

from __future__ import annotations

import math
import re
import warnings
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
import oracle_data
import pytest
import rir_records
import soundfile as sf
from scipy import signal

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

FS = 16000
#: Samples of background before the direct sound: half a second of it.
BEFORE = FS // 2
#: The reverberation starts 10 ms after the direct sound.
GAP = FS // 100
#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)
#: Seconds of the record that is not cut.
WHOLE_S = 6.0

OCTAVES = ("125", "250", "500", "1k", "2k", "4k")
CENTRES = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0)

#: The windows from the direct sound to the end, and of the reverberation alone.
OPENS = (0.0, room.IACC_LATE_START_S)

RIR = Path(__file__).resolve().parents[1] / "data" / "rir"


def two_ears(
    seed: int, t60: float, direct_db: float, *, noise_db: float = -60.0
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    """A direct sound in both ears and the reverberation of each, over no noise.

    :param seed: Of the three noises.
    :param t60: Reverberation time, in seconds.
    :param direct_db: Energy of the direct sound over that of the reverberation.
    :param noise_db: Mean square of the background beside that of the reverberation
        at its start.
    :return: Both ears, and the amplitude of that background.
    """
    rng = np.random.default_rng(seed)
    size = BEFORE + round(WHOLE_S * FS)
    t = np.arange(size - BEFORE - GAP) / FS
    power = 10.0 ** (-direct_db / 10.0) * -math.expm1(-2.0 * A60 / (t60 * FS))
    common, *own = (
        math.sqrt(power) * rng.standard_normal(t.size) * np.exp(-A60 * t / t60)
        for _ in range(3)
    )
    ears = []
    for mine in own:
        ear = np.zeros(size)
        ear[BEFORE] = 1.0
        ear[BEFORE + GAP :] = 0.6 * common + 0.8 * mine
        ears.append(ear)
    return ears[0], ears[1], math.sqrt(power * 10.0 ** (noise_db / 10.0))


def over_noise(
    ears: tuple[NDArray[np.float64], NDArray[np.float64]], level: float, cut: float
) -> list[NDArray[np.float64]]:
    """Each ear over a background of its own, cut so long after the direct sound."""
    rng = np.random.default_rng(99)
    last = BEFORE + round(cut * FS)
    return [(ear + level * rng.standard_normal(ear.size))[:last] for ear in ears]


def two_rates(
    seed: int,
    slow: float,
    fast: float,
    direct_db: float,
    *,
    edge: float = 500.0,
    slow_db: float = 0.0,
) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
    """Two ears as those of :func:`two_ears`, of one rate under 500 Hz and one over it.

    :param seed: Of the three noises.
    :param slow: Reverberation time under that frequency, in seconds.
    :param fast: That from it up.
    :param direct_db: As for :func:`two_ears`, of a reverberation of the fast one.
    :param edge: The frequency between the two, in Hz.
    :param slow_db: Level of the slow one at its start beside that of the fast one.
    :return: Both ears, and the amplitude of the reverberation at its start.
    """
    size = BEFORE + round(WHOLE_S * FS)
    held = size - BEFORE - GAP
    spectra = np.fft.rfft(np.random.default_rng(seed).standard_normal((3, held)))
    low = np.fft.rfftfreq(held, 1.0 / FS) < edge
    t = np.arange(held) / FS
    common, *own = sum(
        np.fft.irfft(spectra * band, held) * gain * np.exp(-A60 * t / t60)
        for band, t60, gain in (
            (low, slow, 10.0 ** (slow_db / 20.0)),
            (~low, fast, 1.0),
        )
    )
    power = 10.0 ** (-direct_db / 10.0) * -math.expm1(-2.0 * A60 / (fast * FS))
    ears = []
    for mine in own:
        ear = np.zeros(size)
        ear[BEFORE] = 1.0
        ear[BEFORE + GAP :] = math.sqrt(power) * (0.6 * common + 0.8 * mine)
        ears.append(ear)
    return ears[0], ears[1], math.sqrt(power)


def over_a_noise_from_the_sound_on(
    ears: tuple[NDArray[np.float64], NDArray[np.float64]],
    level: float,
    noise_db: float,
    cut: float,
    seed: int,
) -> list[NDArray[np.float64]]:
    """Each ear cut, over a noise of its own that starts with the direct sound."""
    recorded = over_noise(ears, level * 1e-3, cut)
    noises = np.random.default_rng(seed).standard_normal((2, ears[0].size))
    for ear, noise in zip(recorded, noises, strict=True):
        ear[BEFORE:] += level * 10.0 ** (noise_db / 20.0) * noise[BEFORE : ear.size]
    return recorded


def below(hertz: float, noise: NDArray[np.float64]) -> NDArray[np.float64]:
    """What a noise holds under a frequency, at a mean square of one."""
    spectrum = np.fft.rfft(noise)
    spectrum[..., np.fft.rfftfreq(noise.shape[-1], 1.0 / FS) > hertz] = 0.0
    held = np.fft.irfft(spectrum, noise.shape[-1])
    return np.asarray(held / np.std(held), dtype=np.float64)


def reflections(
    ears: tuple[NDArray[np.float64], NDArray[np.float64]], level: float, seed: int
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Two ears with eight reflections of each between 5 ms and 90 ms."""
    rng = np.random.default_rng(seed)
    left, right = (ear.copy() for ear in ears)
    for seconds in rng.uniform(0.005, 0.09, 8):
        at = BEFORE + round(seconds * FS)
        size = level * 1e3 * rng.uniform(5.0, 25.0)
        left[at] += size
        right[at + int(rng.integers(-10, 11))] += size * rng.uniform(0.5, 1.0)
    return left, right


def coefficients(
    left: NDArray[np.float64], right: NDArray[np.float64], opens: float
) -> NDArray[np.float64]:
    """Equations (B.1) and (B.2) in octaves, through a filter of this module."""
    first = BEFORE + round(opens * FS)
    n = 1 << math.ceil(math.log2(left.size + FS))
    f = np.fft.rfftfreq(n, 1.0 / FS)
    f[0] = 1e-9
    spectra = [np.fft.rfft(ear[first:], n) for ear in (left, right)]
    lags = np.arange(-(FS // 1000), FS // 1000 + 1)
    found = []
    for centre in CENTRES:
        edge = centre / math.sqrt(2.0)
        band = 1.0 / (1.0 + ((f * f - centre * centre) / (edge * f)) ** 6)
        cross = np.fft.irfft(np.conj(spectra[0]) * spectra[1] * band, n)[lags]
        energies = [np.fft.irfft(np.abs(x) ** 2 * band, n)[0] for x in spectra]
        found.append(float(np.max(np.abs(cross))) / math.sqrt(math.prod(energies)))
    return np.array(found)


def read(
    left: NDArray[np.float64], right: NDArray[np.float64], fs: float, opens: float
) -> tuple[NDArray[np.float64], list[str]]:
    """What the library gives of an open window, and what it says."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.interaural_cross_correlation(
            left, right, fs, window=(opens, None)
        )
    return result.coefficient, [str(each.message) for each in caught]


def named(said: list[str]) -> set[str]:
    """The bands said to lack a part of their decay that could move them."""
    for text in said:
        found = re.match(r"The (.*) bands? still decays? where 'left' and", text)
        if found:
            return {label.removesuffix(" Hz") for label in found[1].split(", ")}
    return set()


#: Seed, reverberation time and direct-to-reverberant level of pairs, and where each
#: is cut, whose decay line met the level of the decay in one octave or more.
MET_ITS_OWN_DECAY = [
    (1, 2.0, 3.0, 0.15),
    (2, 4.0, 3.0, 0.3),
    (10, 2.0, 3.0, 0.15),
    (11, 4.0, 3.0, 0.3),
    (11, 4.0, 3.0, 0.5),
]


class Louder(NamedTuple):
    """Two ears over a louder background that starts with their direct sound.

    :ivar seed: Of the two ears (:func:`two_ears`) and of that background.
    :ivar t60: Reverberation time, in seconds.
    :ivar direct_db: Energy of the direct sound over that of the reverberation.
    :ivar cut: Seconds from the direct sound the record ends at.
    :ivar noise_db: Mean square of the background beside that of the reverberation at
        its start.
    :ivar opens: Where the window opens.
    :ivar octaves: Those the window reads within 0.075 of the two decays. The others
        met that background too late, or too early, to do so.
    :ivar same: Whether both ears hold the same background.
    :ivar low: Whether it has nothing over 200 Hz.
    :ivar trimmed: Whether the record starts at the direct sound.
    """

    seed: int
    t60: float
    direct_db: float
    cut: float
    noise_db: float
    opens: float = 0.0
    octaves: tuple[str, ...] = OCTAVES
    same: bool = False
    low: bool = False
    trimmed: bool = False

    def pair(self) -> tuple[NDArray[np.float64], NDArray[np.float64], float]:
        """The two decays alone (:func:`two_ears`)."""
        return two_ears(self.seed, self.t60, self.direct_db)

    def ears(self) -> list[NDArray[np.float64]]:
        """The two ears as they are recorded."""
        left, right, level = self.pair()
        ears = over_noise((left, right), level, self.cut)
        rng = np.random.default_rng(self.seed + 100)
        noise = rng.standard_normal((2, ears[0].size - BEFORE))
        if self.same:
            noise[1] = noise[0]
        if self.low:
            noise = below(200.0, noise)
        loud = level * 1e3 * 10.0 ** (self.noise_db / 20.0)
        for ear, its_own in zip(ears, noise, strict=True):
            ear[BEFORE:] += loud * its_own
        return [ear[BEFORE:] for ear in ears] if self.trimmed else ears

    def off(self, found: NDArray[np.float64]) -> NDArray[np.float64]:
        """How far those octaves lie from the two decays alone."""
        left, right, _ = self.pair()
        away = np.abs(found - coefficients(left, right, self.opens))
        return away[[OCTAVES.index(octave) for octave in self.octaves]]


#: Two ears whose response has met a background louder than the one before its direct
#: sound where the record ends, by what shows that it has. Correlated to the end, one
#: of the octaves named at least is 0.09 or more away from the two decays.
MET_A_LOUDER_BACKGROUND = {
    "all of it falls more slowly than any decay": Louder(18, 0.06, 8.0, 0.4, -18.0),
    "its second half keeps a level": Louder(
        8, 0.3, -3.0, 0.8, -15.0, octaves=("250", "500")
    ),
    "a trimmed record is not shown to fall": Louder(
        18, 0.13, 8.0, 0.35, -17.0, trimmed=True
    ),
    "a first half that hardly falls sets no rate": Louder(21, 0.12, 3.0, 1.3, -23.0),
    "it falls less than half as fast as at first": Louder(
        10, 1.0, 8.0, 0.6, -20.0, opens=OPENS[1], same=True
    ),
    "the band keeps a level and the rest falls": Louder(
        6, 2.5, 8.0, 1.3, -28.0, opens=OPENS[1], same=True, low=True
    ),
    "the rest keeps a level and the band cannot tell": Louder(
        21,
        0.15,
        3.0,
        2.5,
        -35.0,
        opens=OPENS[1],
        octaves=OCTAVES[1:],
        same=True,
        low=True,
    ),
    "the level of the band is the one before": Louder(
        6, 0.12, -3.0, 0.2, -11.0, opens=OPENS[1], octaves=("4k",), low=True
    ),
}


@pytest.mark.parametrize(("seed", "t60", "direct_db", "cut"), MET_ITS_OWN_DECAY)
def test_an_open_window_holds_the_decay_and_not_the_direct_sound_alone(
    seed: int, t60: float, direct_db: float, cut: float
) -> None:
    """Within the 0.075 of B.4 of the two ears whole, in every octave.

    Closed 5 ms to 10 ms after the direct sound, the octaves read 0.96 to 1.00 for the
    0.77 to 0.83 of the whole response.
    """
    left, right, level = two_ears(seed, t60, direct_db)
    found, _ = read(*over_noise((left, right), level, cut), FS, 0.0)
    expected = coefficients(left, right, 0.0)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)


@pytest.mark.parametrize(("seed", "t60", "direct_db", "cut"), MET_ITS_OWN_DECAY)
def test_the_reverberation_of_a_cut_record_has_a_coefficient(
    seed: int, t60: float, direct_db: float, cut: float
) -> None:
    """The window from 80 ms on is not closed before it opens.

    It held nothing in one octave to five of each pair, which were NaN. What it holds
    now can be 70 ms of decay, and a band it does not settle is among those named.
    """
    left, right, level = two_ears(seed, t60, direct_db)
    found, said = read(*over_noise((left, right), level, cut), FS, OPENS[1])
    assert np.all(np.isfinite(found))
    expected = coefficients(left, right, OPENS[1])
    off = np.abs(found - expected) > 2.0 * room.IACC_JND
    assert {OCTAVES[index] for index in np.flatnonzero(off)} <= named(said)


def test_the_reverberation_is_read_from_half_a_second_of_it() -> None:
    """T = 4 s cut after 0.5 s: the 125 Hz octave was NaN, and is within 0.075."""
    left, right, level = two_ears(11, 4.0, 3.0)
    found, said = read(*over_noise((left, right), level, 0.5), FS, OPENS[1])
    expected = coefficients(left, right, OPENS[1])
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)
    assert not said


def test_the_bands_that_miss_their_decay_are_named_and_few_others() -> None:
    """Twelve pairs of 1 s, 2 s and 4 s, each cut after 0.15 s, 0.3 s and 0.5 s.

    Every octave over 0.075 from the whole response is named in the warning. Of those
    within it at most a fifth are named as well: the record does not hold what it
    lacks, and the warning says what that can do.
    """
    wrong: list[bool] = []
    told: list[bool] = []
    for seed in range(12):
        t60, direct_db = (1.0, 2.0, 4.0)[seed % 3], (3.0, -3.0, 10.0)[seed // 3 % 3]
        left, right, level = two_ears(seed, t60, direct_db)
        expected = coefficients(left, right, 0.0)
        for cut in (0.15, 0.3, 0.5):
            found, said = read(*over_noise((left, right), level, cut), FS, 0.0)
            wrong.extend(np.abs(found - expected) > room.IACC_JND)
            told.extend(label in named(said) for label in OCTAVES)
    off, warned = np.array(wrong), np.array(told)
    assert np.count_nonzero(off) >= 10
    assert np.all(warned[off])
    assert np.count_nonzero(warned[~off]) <= 0.2 * np.count_nonzero(~off)


def test_the_warning_says_what_the_window_lacks_once() -> None:
    """One warning names all the bands, by the clause and with what to do."""
    left, right, level = two_ears(2, 4.0, 3.0)
    found, said = read(*over_noise((left, right), level, 0.15), FS, 0.0)
    assert np.all(found > coefficients(left, right, 0.0) + room.IACC_JND)
    (text,) = said
    assert named(said) == set(OCTAVES)
    assert text.startswith(
        "The 125 Hz, 250 Hz, 500 Hz, 1k Hz, 2k Hz, 4k Hz bands still"
    )
    assert "can move the coefficient by more than 0.075" in text
    assert "record until the decay has met its background (4.2.2.3)" in text


def test_the_broadband_response_is_named_as_such() -> None:
    """With no bands the whole response is the one that lacks its decay."""
    left, right, level = two_ears(2, 4.0, 3.0)
    ears = over_noise((left, right), level, 0.15)
    with pytest.warns(
        room.AuditoriumWarning, match="The broadband response still decays where"
    ):
        room.interaural_cross_correlation(*ears, FS, limits=None)


@pytest.mark.parametrize("opens", OPENS)
@pytest.mark.parametrize("cut", [1.0, WHOLE_S])
def test_a_record_that_holds_its_decay_is_read_as_before_and_said_nothing_of(
    cut: float, opens: float
) -> None:
    """T = 1 s read 1 s and 6 s after the direct sound, within 0.02 of no noise."""
    left, right, level = two_ears(0, 1.0, 3.0)
    found, said = read(*over_noise((left, right), level, cut), FS, opens)
    expected = coefficients(left, right, opens)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=0.02)
    assert not said


@pytest.mark.parametrize("opens", OPENS)
def test_a_low_sound_over_the_end_of_the_record_is_not_correlated(opens: float) -> None:
    """One sound from 125 Hz to 170 Hz in both ears from 1.5 s on, up to the end.

    The record ends over its background and is not cut: the octaves of T = 1 s met
    their noise before that sound. Each reads as the pair without it.
    """
    left, right, level = two_ears(0, 1.0, 3.0)
    ears = over_noise((left, right), level, WHOLE_S)
    quiet, _ = read(*ears, FS, opens)
    first = BEFORE + round(1.5 * FS)
    spectrum = np.fft.rfft(
        np.random.default_rng(4).standard_normal(ears[0].size - first)
    )
    f = np.fft.rfftfreq(ears[0].size - first, 1.0 / FS)
    spectrum[(f < 125.0) | (f > 170.0)] = 0.0
    hum = np.fft.irfft(spectrum, ears[0].size - first)
    hum *= 30.0 * level / np.std(hum)
    for ear in ears:
        ear[first:] += hum
    found, _ = read(*ears, FS, opens)
    np.testing.assert_allclose(found, quiet, rtol=0.0, atol=0.02)


@pytest.mark.parametrize("opens", OPENS)
def test_a_louder_background_from_the_direct_sound_on_is_still_noise(
    opens: float,
) -> None:
    """The level a record ends at over what it held before can be its background.

    One noise in both ears starts with the direct sound, 30 dB under the
    reverberation, and lasts to the end. The record ends 30 dB over what it holds
    before, as a record cut while it decays does, but it has stopped falling long
    before: the window closes there, and the noise the two ears share is left out.
    """
    left, right, level = two_ears(0, 1.0, 3.0)
    ears = over_noise((left, right), level, 3.0)
    noise = np.random.default_rng(8).standard_normal(ears[0].size - BEFORE)
    for ear in ears:
        ear[BEFORE:] += level * 10.0**1.5 * noise
    found, _ = read(*ears, FS, opens)
    expected = coefficients(left, right, opens)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)


@pytest.mark.parametrize(
    "louder",
    MET_A_LOUDER_BACKGROUND.values(),
    ids=MET_A_LOUDER_BACKGROUND.keys(),
)
def test_a_window_closes_where_the_response_is_shown_to_have_stopped_falling(
    louder: Louder,
) -> None:
    """Each of the things that show it closes the window, and is needed to."""
    found, _ = read(*louder.ears(), FS, louder.opens)
    assert np.all(louder.off(found) <= room.IACC_JND)


@pytest.mark.parametrize("cut", [0.5, 0.8])
def test_a_band_that_met_its_noise_is_closed_while_a_slower_one_falls_on(
    cut: float,
) -> None:
    """T = 0.15 s from 500 Hz up and 2 s under it, over a noise 20 dB down.

    The response falls up to the cut by its low octaves. Those from 1 kHz up met the noise
    within 60 ms, in both ears, and correlated into it read up to 0.23 away from the two
    decays. From 80 ms on they hold nothing else, and read up to 0.55 away: they are NaN,
    and the low octaves are not.
    """
    left, right, level = two_rates(4, 2.0, 0.15, -3.0)
    ears = over_a_noise_from_the_sound_on((left, right), level, -20.0, cut, 104)
    found, _ = read(*ears, FS, 0.0)
    expected = coefficients(left, right, 0.0)
    np.testing.assert_allclose(found[3:], expected[3:], rtol=0.0, atol=room.IACC_JND)
    late, _ = read(*ears, FS, OPENS[1])
    assert np.all(np.isnan(late[3:]))
    assert np.all(np.isfinite(late[:3]))


def test_a_band_that_met_its_noise_after_80_ms_is_closed_there() -> None:
    """T = 0.25 s from 500 Hz up and 3 s under it, over a noise 30 dB down.

    Correlated from 80 ms to the cut, the 1 kHz octave reads 0.20 away from the two
    decays, and 0.02 up to the level it met.
    """
    left, right, level = two_rates(12, 3.0, 0.25, 3.0)
    ears = over_a_noise_from_the_sound_on((left, right), level, -30.0, 0.5, 112)
    found, _ = read(*ears, FS, OPENS[1])
    expected = coefficients(left, right, OPENS[1])
    assert found[3] == pytest.approx(expected[3], abs=room.IACC_JND)


@pytest.mark.parametrize(
    ("louder", "at", "sound_db", "both"),
    [
        (Louder(11, 0.25, 8.0, 0.75, -15.0, OPENS[1], ("250",)), 0.4, -5.0, True),
        (Louder(8, 0.15, 3.0, 0.9, -28.0), 0.5, -10.0, False),
    ],
    ids=["found in the band", "found in the record"],
)
def test_a_later_sound_is_no_decay_that_goes_on(
    louder: Louder, at: float, sound_db: float, *, both: bool
) -> None:
    """A sound under 300 Hz that decays from 0.4 s or 0.5 s on, in an ear or both.

    The response falls where the record ends, by that sound. The octave had met its
    background before it, and correlated past it reads 0.3 away or more.
    """
    ears = louder.ears()
    size = ears[0].size - BEFORE - round(at * FS)
    sound = below(300.0, np.random.default_rng(louder.seed + 200).standard_normal(size))
    fall = {True: 0.8, False: 0.65}[both]
    sound *= np.exp(-A60 * np.arange(size) / FS / fall)
    sound *= louder.pair()[2] * 1e3 * 10.0 ** (sound_db / 20.0)
    for ear in ears if both else ears[:1]:
        ear[-size:] += sound
    found, _ = read(*ears, FS, louder.opens)
    assert np.all(louder.off(found) <= room.IACC_JND)


@pytest.mark.parametrize("cut", [0.15, 0.3])
@pytest.mark.parametrize("seed", range(6))
def test_early_reflections_do_not_make_a_background_of_the_decay(
    seed: int, cut: float
) -> None:
    """Reflections up to 90 ms make the start of a record steeper than its decay.

    T = 4 s: the octaves that closed on the direct sound read 0.96 to 1.00 for 0.70 to
    0.82. What the record lacks still moves some, and a warning may say so: how many of
    them it names is asked in the next test.
    """
    left, right, level = two_ears(seed, 4.0, 3.0)
    ears = reflections((left, right), level, seed + 50)
    for opens in OPENS:
        found, _ = read(*over_noise(ears, level, cut), FS, opens)
        assert np.all(np.isfinite(found))
        if not opens:
            expected = coefficients(*ears, opens)
            np.testing.assert_allclose(found, expected, rtol=0.0, atol=0.15)


def test_a_rate_set_by_early_reflections_is_not_that_of_what_is_missing() -> None:
    """The same pairs cut 0.15 s after the direct sound, 36 octaves of them.

    Read over the whole record, the rate is that of the reflections: three times as
    fast as the decay in some, and the warning named 3 of the 29 octaves that are off.
    Read over the second half, where it is shown to be slower, it names 6.
    """
    off: list[bool] = []
    told: list[bool] = []
    for seed in range(6):
        left, right, level = two_ears(seed, 4.0, 3.0)
        ears = reflections((left, right), level, seed + 50)
        found, said = read(*over_noise(ears, level, 0.15), FS, 0.0)
        off.extend(np.abs(found - coefficients(*ears, 0.0)) > room.IACC_JND)
        told.extend(label in named(said) for label in OCTAVES)
    wrong = np.array(off)
    assert np.count_nonzero(wrong) >= 12
    assert np.count_nonzero(np.array(told)[wrong]) >= 5


@pytest.mark.parametrize("cut", [0.02, 0.03, 0.042])
def test_a_record_too_short_to_tell_a_rate_names_every_band(cut: float) -> None:
    """Of T = 4 s and 1 s, cut 20 ms to 42 ms after the direct sound.

    Every octave reads 0.85 to 1.00, and with its decay 0.53 to 0.83.
    """
    for seed, t60, direct_db in ((2, 4.0, 3.0), (5, 4.0, -3.0), (0, 1.0, 3.0)):
        left, right, level = two_ears(seed, t60, direct_db)
        found, said = read(*over_noise((left, right), level, cut), FS, 0.0)
        assert np.all(found > coefficients(left, right, 0.0) + room.IACC_JND)
        assert named(said) == set(OCTAVES)


@pytest.mark.parametrize("seed", [2, 5, 8, 11])
@pytest.mark.parametrize("cut", [0.4, 0.5])
def test_a_record_that_ends_near_its_background_holds_its_decay(
    seed: int, cut: float
) -> None:
    """T = 4 s over a background 15 dB under the reverberation, 9 dB and 7.5 dB over it.

    A level no more than 10 dB over what comes before the direct sound can be that
    background, and is not where the response is shown to fall on: the window closed on
    the direct sound, and three octaves to all six read 0.98 to 1.00 for 0.76 to 0.83.
    """
    left, right, level = two_ears(seed, 4.0, 3.0, noise_db=-15.0)
    ears = over_noise((left, right), level, cut)
    found, _ = read(*ears, FS, 0.0)
    expected = coefficients(left, right, 0.0)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)
    late, _ = read(*ears, FS, OPENS[1])
    assert np.all(np.isfinite(late))


@pytest.mark.parametrize(("seed", "t60", "direct_db", "cut"), MET_ITS_OWN_DECAY)
def test_a_record_trimmed_at_its_direct_sound_holds_its_decay(
    seed: int, t60: float, direct_db: float, cut: float
) -> None:
    """With nothing before the direct sound, a response shown to fall has met no noise.

    Three to six of the octaves of each read 0.99 to 1.00, and none was named.
    """
    left, right, level = two_ears(seed, t60, direct_db)
    ears = [ear[BEFORE:] for ear in over_noise((left, right), level, cut)]
    found, said = read(*ears, FS, 0.0)
    off = np.abs(found - coefficients(left, right, 0.0))
    assert np.all(off <= 0.08)
    assert {OCTAVES[index] for index in np.flatnonzero(off > 0.075)} <= named(said)


def test_a_cut_record_with_digital_silence_after_it_was_recorded_whole() -> None:
    """The silence says so, and nothing is said to be missing."""
    left, right, level = two_ears(2, 4.0, 3.0)
    ears = [
        np.concatenate((ear, np.zeros(FS // 2)))
        for ear in over_noise((left, right), level, 0.15)
    ]
    for opens in OPENS:
        found, said = read(*ears, FS, opens)
        assert np.all(np.isfinite(found))
        assert named(said) == set()


def test_a_short_trimmed_record_still_names_bands_that_miss_their_decay() -> None:
    """T = 4 s cut 0.15 s after the direct sound the record starts with, in 8 pairs.

    Every octave of them is more than 0.075 off. Nothing before the direct sound says
    what the background is, and 0.11 s of decay seldom show that it falls: the warning
    names more than half of the 48, and not all.
    """
    told = 0
    for seed in range(8):
        left, right, level = two_ears(seed, 4.0, 3.0)
        ears = [ear[BEFORE:] for ear in over_noise((left, right), level, 0.15)]
        found, said = read(*ears, FS, 0.0)
        assert np.all(found - coefficients(left, right, 0.0) > room.IACC_JND)
        told += len(named(said))
    assert told > 24


@pytest.mark.parametrize("seed", [22, 25, 28])
def test_separate_arrivals_that_end_in_their_background_lack_no_decay(
    seed: int,
) -> None:
    """Nine arrivals in a second, over the background there is before and after them."""
    rng = np.random.default_rng([7, seed])
    ears = [1e-3 * rng.standard_normal(BEFORE + FS) for _ in range(2)]
    for seconds in (0.0, *rng.uniform(0.0, 0.95, 8)):
        at = BEFORE + round(seconds * FS)
        size = rng.uniform(0.1, 1.0) if seconds else 1.0
        ears[0][at] += size
        ears[1][at + 3] += 0.8 * size
    for opens in OPENS:
        _, said = read(*ears, FS, opens)
        assert named(said) == set()


def steadied(ear: NDArray[np.float64], t60: float) -> NDArray[np.float64]:
    """An ear of :func:`two_ears` whose reverberation holds its level 60 ms first."""
    start, held = BEFORE + GAP, round(0.06 * FS)
    grown = np.ones(ear.size)
    grown[start : start + held] = np.exp(A60 * np.arange(held) / FS / t60)
    grown[start + held :] = math.exp(A60 * 0.06 / t60)
    return np.asarray(ear * grown, dtype=np.float64)


@pytest.mark.parametrize("opens", OPENS)
def test_ears_read_as_steady_lack_their_decay_as_any_other(opens: float) -> None:
    """A reverberation that holds its level for 60 ms and then falls, of T = 4 s.

    0.15 s of it is no decay to the library, which reads both ears as a sound that
    holds its level. It runs to its last sample, and what it lacks is named.
    """
    left, right, level = two_ears(0, 4.0, -13.0)
    ears = steadied(left, 4.0), steadied(right, 4.0)
    found, said = read(*over_noise(ears, level, 0.15), FS, opens)
    off = np.flatnonzero(np.abs(found - coefficients(*ears, opens)) > room.IACC_JND)
    assert off.size
    assert {OCTAVES[index] for index in off} <= named(said)


@pytest.mark.parametrize("ear", [0, 1], ids=["left", "right"])
@pytest.mark.parametrize("zeros", [1, 15])
def test_an_ear_that_ends_a_few_samples_before_the_other_is_read(
    zeros: int, ear: int
) -> None:
    """The last samples of an ear can round to zero, and are then no part of it.

    Cut 44 ms after the direct sound there are 64 samples to read the fall from in one
    ear and fewer in the other, which could not be read together: the call raised.
    """
    left, right, level = two_ears(2, 4.0, 3.0)
    ears = over_noise((left, right), level, 0.044)
    whole, _ = read(*ears, FS, 0.0)
    ears[ear][-zeros:] = 0.0
    found, said = read(*ears, FS, 0.0)
    np.testing.assert_allclose(found, whole, rtol=0.0, atol=0.02)
    assert named(said) == set(OCTAVES)


def test_a_window_whose_second_half_an_ear_does_not_hold_has_a_coefficient() -> None:
    """24 samples of reverberation, the last 15 of an ear zero: the call raised.

    There is no second half to tell from what the tail would read, and every band is
    named.
    """
    left, right, level = two_ears(2, 1.0, 3.0)
    ears = over_noise((left, right), level, 0.0815)
    ears[0][-15:] = 0.0
    found, said = read(*ears, FS, OPENS[1])
    assert np.all(np.isfinite(found))
    assert named(said) == set(OCTAVES)


@pytest.mark.parametrize("cut", [0.0815, 0.5])
@pytest.mark.parametrize("seed", [2, 5, 7])
def test_a_broadband_window_shorter_than_the_lags_is_read_and_named(
    seed: int, cut: float
) -> None:
    """The last 1.5 ms of a record cut while it decays, with no bands: the call raised.

    Its second half is shorter than the 1 ms the ears are shifted by, and a lag as long
    as a window leaves nothing of it. The coefficient is that of the samples by Equation
    (B.1), the lags past their end being zero.
    """
    left, right, level = two_ears(seed, 1.0, 3.0)
    ears = over_noise((left, right), level, cut)
    window = (cut - 0.0015, None)
    with pytest.warns(room.AuditoriumWarning, match="broadband response still decays"):
        found = room.interaural_cross_correlation(
            *ears, FS, window=window, limits=None
        ).coefficient
    first = BEFORE + round(window[0] * FS)
    a, b = (ear[first:] for ear in ears)
    crossed = np.correlate(a, b, "full")[a.size - 1 - 16 : a.size + 16]
    expected = np.max(np.abs(crossed)) / math.sqrt(float(a @ a) * float(b @ b))
    np.testing.assert_allclose(found, expected, rtol=1e-3)


def test_a_closed_window_shorter_than_the_lags_is_read() -> None:
    """0.6 ms of the reverberation with no bands, ten samples: the call raised."""
    left, right, level = two_ears(2, 1.0, 3.0)
    ears = over_noise((left, right), level, 0.5)
    found = room.interaural_cross_correlation(
        *ears, FS, window=(0.1, 0.1006), limits=None
    ).coefficient
    a, b = (ear[BEFORE + 1600 : BEFORE + 1610] for ear in ears)
    expected = np.max(np.abs(np.correlate(a, b, "full")))
    expected /= math.sqrt(float(a @ a) * float(b @ b))
    np.testing.assert_allclose(found, expected, rtol=1e-3)


def test_an_ear_away_from_the_source_lacks_more_of_its_energy_than_the_other() -> None:
    """A direct sound 10 dB over the reverberation in one ear, and 10 dB under in the other.

    Cut after 0.15 s the first lacks 6 % of its energy and the second more than half.
    Every octave reads 0.09 to 0.15 over the 0.38 to 0.40 of the whole pair.
    Counted as if both lacked one share, the octaves of 2 kHz and 4 kHz were not named.
    """
    left, right, level = two_ears(12, 4.0, 10.0)
    right[BEFORE] *= 0.1
    found, said = read(*over_noise((left, right), level, 0.15), FS, 0.0)
    assert np.all(found > coefficients(left, right, 0.0) + room.IACC_JND)
    assert named(said) == set(OCTAVES)


@pytest.mark.parametrize("noisy", [0, 1], ids=["left", "right"])
def test_a_background_in_one_ear_does_not_hide_that_the_other_decays_on(
    noisy: int,
) -> None:
    """T = 4 s cut after 0.15 s, one ear over a noise 10 dB under its reverberation.

    That ear can meet its background while the other decays on, and closes the window of
    both: some octaves hold the direct sound alone and read 1.00. Every one reads 0.08 to
    0.24 over the whole pair without that noise, and none was named.
    """
    for seed in range(3):
        left, right, level = two_ears(seed, 4.0, 3.0)
        ears = over_noise((left, right), level, 0.15)
        noise = np.random.default_rng(seed + 500).standard_normal(ears[noisy].size)
        ears[noisy] += level * 10.0**2.5 * noise
        found, said = read(*ears, FS, 0.0)
        assert np.all(found > coefficients(left, right, 0.0) + room.IACC_JND)
        assert named(said) == set(OCTAVES)


@pytest.mark.parametrize(
    ("seed", "t60", "held"), [(2, 0.5, 1.5), (5, 0.5, 1.5), (1, 0.3, 0.9)]
)
def test_trimmed_ears_recorded_over_three_reverberation_times_lack_no_decay(
    seed: int, t60: float, held: float
) -> None:
    """Each ear over a noise of its own under 150 Hz, 40 dB and 30 dB down.

    With nothing before the direct sound, a band whose line meets no level in one ear
    could be one that decays on, and the other ear closes the window in its background.
    The response slows down over the record, which shows that it has met it. One octave
    or two of each pair were said to lack a decay that is there.
    """
    left, right, level = two_ears(seed, t60, 3.0)
    ears = over_noise((left, right), level, held)
    noises = np.random.default_rng(seed + 700).standard_normal((2, ears[0].size))
    for ear, noise, down in zip(ears, noises, (-40.0, -30.0), strict=True):
        ear += level * 1e3 * 10.0 ** (down / 20.0) * below(150.0, noise)
    trimmed = [ear[BEFORE:] for ear in ears]
    found, said = read(*trimmed, FS, 0.0)
    expected = coefficients(left, right, 0.0)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)
    assert named(said) == set()
    _, late = read(*trimmed, FS, OPENS[1])
    assert named(late) == set()


@pytest.mark.parametrize("opens", OPENS)
def test_separate_arrivals_read_to_where_their_recording_stops_hold_their_decay(
    opens: float,
) -> None:
    """About 64 arrivals a second, T = 2 s, played through a noise of half a second.

    The recording stops 0.25 s after the noise would have reached the ears, and no band
    is read past the lag up to which it holds the noise. The level the line of a band
    meets before that lag can be its own decay, as at the end of any record: from 500 Hz
    up the octaves read up to 1.00 for 0.81, and from 80 ms on the 500 Hz one was NaN.
    """
    left, right, level = two_ears(7, 2.0, 3.0)
    rng = np.random.default_rng(307)
    kept = rng.random(left.size) < 0.004
    played = np.random.default_rng(3).standard_normal(FS // 2)
    ears, heard = [], []
    for ear in (left, right):
        sparse = ear * kept / math.sqrt(0.004)
        sparse[BEFORE] = ear[BEFORE]
        taken = signal.oaconvolve(sparse, played)[: BEFORE + played.size + FS // 4]
        taken += level * math.sqrt(played.size) * rng.standard_normal(taken.size)
        ears.append(sparse)
        heard.append(room.impulse_response(taken, played, FS))
    with pytest.warns(room.AuditoriumWarning, match="bands still decay where"):
        result = room.interaural_cross_correlation(*heard, FS, window=(opens, None))
    expected = coefficients(ears[0], ears[1], opens)[2:]
    np.testing.assert_allclose(
        result.coefficient[2:], expected, rtol=0.0, atol=room.IACC_JND
    )


@pytest.mark.parametrize("seed", [2, 5])
def test_the_slowest_band_is_not_closed_while_the_others_fall_faster(seed: int) -> None:
    """T = 2.5 s under 1.4 kHz and 0.5 s over it, over a noise 50 dB down.

    With one energy a hertz in both, the response falls at the rate of the fast one, and
    the slow one less than half as fast: no noise is in it. Closed at the level its line
    met, the 500 Hz octave is that of the direct sound alone, over 0.2 above the decays
    with these draws, and holds nothing from 80 ms on.
    """
    slow_db = 10.0 * math.log10(0.5 / 2.5)
    left, right, level = two_rates(seed, 2.5, 0.5, 3.0, edge=1400.0, slow_db=slow_db)
    ears = over_noise((left, right), level * 10.0 ** (-50.0 / 20.0), 0.3)
    found, _ = read(*ears, FS, 0.0)
    expected = coefficients(left, right, 0.0)
    np.testing.assert_allclose(found, expected, rtol=0.0, atol=room.IACC_JND)
    late, _ = read(*ears, FS, OPENS[1])
    assert np.all(np.isfinite(late))


@pytest.mark.parametrize("opens", OPENS)
def test_what_an_ear_holds_past_its_recording_does_not_tell_how_the_other_falls(
    opens: float,
) -> None:
    """One ear recorded for 1 s after the direct sound and the other for 0.35 s.

    Both responses have one length, and past the end of its recording the second holds
    something else: a noise as strong as the reverberation at its start, or one 30 dB over
    it that falls. The coefficients and the bands named are those of the first 0.35 s.
    """
    left, right, level = two_ears(1, 1.0, 3.0)
    ears = over_noise((left, right), level, 1.0)
    noise = np.random.default_rng(101).standard_normal(ears[0].size - BEFORE)
    for ear in ears:
        ear[BEFORE:] += level * 1e3 * 10.0 ** (-15.0 / 20.0) * noise
    stop = BEFORE + round(0.35 * FS)
    after = np.random.default_rng(1).standard_normal(ears[1].size - stop)
    falls = 30.0 * np.exp(-20.0 * np.arange(after.size) / FS)
    found = []
    for past in (
        ears[1][stop:].copy(),
        level * 1e3 * after,
        level * 1e3 * falls * after,
    ):
        ears[1][stop:] = past
        recorded = [
            room.ImpulseResponseResult(
                ear, FS, "spectral", reference=[1.0], n_recorded_samples=samples
            )
            for ear, samples in zip(ears, (ears[0].size, stop), strict=True)
        ]
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.interaural_cross_correlation(
                *recorded, FS, window=(opens, None)
            )
        found.append((result.coefficient, [str(each.message) for each in caught]))
    for coefficient, said in found[1:]:
        np.testing.assert_allclose(coefficient, found[0][0], rtol=0.0, atol=1e-12)
        assert said == found[0][1]


def dummy_head(cut: float | None) -> tuple[NDArray[np.float64], list[str]]:
    """What a dummy head in the concert hall of Detmold reads, whole or cut."""
    x, fs = sf.read(RIR / "detmold" / "S2R10_dummyhead.wav")
    if cut is not None:
        direct = min(int(np.argmax(np.abs(y) >= 0.1 * np.max(np.abs(y)))) for y in x.T)
        x = x[: direct + round(cut * fs)]
    return read(x[:, 0], x[:, 1], fs, 0.0)


def test_a_measured_pair_of_ears_cut_early_names_what_it_misses() -> None:
    """Cut 0.15 s after the direct sound, its octaves from 1 kHz up read 0.1 high."""
    whole, silent = dummy_head(None)
    short, said = dummy_head(0.15)
    off = {OCTAVES[i] for i in np.flatnonzero(short - whole > room.IACC_JND)}
    assert off == {"1k", "2k", "4k"}
    assert off <= named(said)
    assert not silent


def test_a_measured_pair_of_ears_cut_later_needs_no_warning() -> None:
    """From 0.3 s on every octave lies within 0.02 of the whole response."""
    whole, _ = dummy_head(None)
    short, said = dummy_head(0.3)
    np.testing.assert_allclose(short, whole, rtol=0.0, atol=0.02)
    assert not said


def test_a_dummy_head_in_a_hall_of_strong_reflections_is_read_to_its_cut() -> None:
    """A KU 100 in St Paul's Hall, Huddersfield, cut 0.15 s after the direct sound.

    Its decay lines met a level 12 ms to 72 ms after the direct sound: the octaves
    from 1 kHz up read 0.95, 0.91 and 0.88 there, for 0.52, 0.69 and 0.75 in the whole
    response. They read what a window closed at the cut reads, and what is still
    missing is named. The recordings are not committed, and without them it skips.
    """
    folder = "3D-MARCo Impulse Responses/08_Speaker_-15deg_4m/-15deg_05"
    (left, fs), (right, _) = (
        rir_records.read_local(oracle_data.RIR_3D_MARCO, f"{folder}{ear}.wav")
        for ear in ("7_KU100_1_L", "8_KU100_2_R")
    )
    whole, _ = read(left, right, fs, 0.0)
    direct = min(
        int(np.argmax(np.abs(ear) >= 0.1 * np.max(np.abs(ear))))
        for ear in (left, right)
    )
    last = direct + round(0.15 * fs)
    short, said = read(left[:last], right[:last], fs, 0.0)
    closed = room.interaural_cross_correlation(
        left[:last], right[:last], fs, window=(0.0, 0.149)
    ).coefficient
    np.testing.assert_allclose(short, closed, rtol=0.0, atol=0.02)
    off = {OCTAVES[i] for i in np.flatnonzero(np.abs(short - whole) > room.IACC_JND)}
    assert off == {"500", "1k"}
    assert off <= named(said)
