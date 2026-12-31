#  Copyright (c) 2026. Jose Manuel Requena Plens
"""G, L_pE and L_J of a record cut before its decay has fallen far.

ISO 3382-1:2009, 5.3.3 continues a decay past the point its record ends at along the
line fitted to it, and gives that constant C of Equation (3) as "an optional
correction". Through less than 15 dB of decay the line is anyone's: the 500 Hz octave
of a lecture hall cut 0.6 s after its direct sound was given a tail that held three
quarters of its level. :func:`phonometry.room.room_parameters` reads C50, C80, D50
and Ts of such a band from its samples, and the levels are read the same way.

The anchors are the same responses with no noise and not cut: the energy of their
samples in each band for the synthetic ones, computed here apart from the library as
the squared magnitude of a sixth-order Butterworth band-pass, the order and edges of
the IEC 61260 bank, and for the measured ones what the library reads of the whole
file. What such a level still lacks is the decay past the cut, so it comes out low, and
:func:`phonometry.room.sound_strength` counts the bands that are.
"""

from __future__ import annotations

import math
import re
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest
import soundfile as sf
from scipy.signal import fftconvolve

from phonometry import room

if TYPE_CHECKING:
    from numpy.typing import NDArray

FS = 16000
#: Samples of background before the direct sound: half a second of it.
BEFORE = FS // 2
#: The amplitude exp(-A60 t / T) falls 60 dB in T.
A60 = 3.0 * math.log(10.0)

LIMITS = (125.0, 4000.0)
CENTRES = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0)
#: Reference pressure squared, in Pa².
P0_SQUARED = 4e-10

RIR = Path(__file__).resolve().parents[1] / "data" / "rir"


def band_levels(x: NDArray[np.float64]) -> NDArray[np.float64]:
    """Exposure level of each octave of ``x``, through a filter of this module."""
    n = 1 << math.ceil(math.log2(x.size + FS))
    power = np.abs(np.fft.rfft(x, n)) ** 2
    f = np.fft.rfftfreq(n, 1.0 / FS)
    f[0] = 1e-9
    half = math.sqrt(2.0)
    energies = [
        2.0
        * np.sum(
            power / (1.0 + ((f / centre - centre / f) / (half - 1.0 / half)) ** 12)
        )
        / n
        / FS
        for centre in CENTRES
    ]
    return 10.0 * np.log10(np.array(energies) / P0_SQUARED)


def decays(
    seed: int, t60: float, direct_db: float, noise_db: float, seconds: float = 6.0
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """A decaying noise from 10 ms after a direct sound, and one with no direct sound.

    :param direct_db: The energy of the direct sound over that of the decay.
    :param noise_db: The power of a steady noise over that the decay starts with.
    :return: The omnidirectional response alone, the same with its noise, and, in two
        rows, a lateral response 6 dB under its decay, alone and with its own noise.
    """
    rng = np.random.default_rng([31, seed])
    size = BEFORE + round(seconds * FS)
    start = BEFORE + FS // 100
    t = np.arange(size - start) / FS
    power = 10.0 ** (-direct_db / 10.0) * (1.0 - math.exp(-2.0 * A60 / t60 / FS))
    clean = np.zeros((2, size))
    clean[:, start:] = (
        math.sqrt(power) * rng.standard_normal((2, t.size)) * np.exp(-A60 * t / t60)
    )
    clean[0, BEFORE] = 1.0
    clean[1] *= 0.5
    noise = math.sqrt(power * 10.0 ** (noise_db / 10.0))
    noisy = clean + noise * rng.standard_normal(clean.shape)
    return clean[0], noisy[0], np.stack([clean[1], noisy[1]])


def cut(x: NDArray[np.float64], seconds: float) -> NDArray[np.float64]:
    """``x`` up to ``seconds`` after its direct sound."""
    return np.ascontiguousarray(x[: BEFORE + round(seconds * FS)])


def exposure(
    x: NDArray[np.float64], fs: float = FS, fraction: int = 1
) -> NDArray[np.float64]:
    """L_pE of each band of ``x``; what the record is warned of is asked apart."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"The .* Hz bands? of 'ir' shows? no decay to fit",
            category=room.AuditoriumWarning,
        )
        return room.sound_pressure_exposure_level(
            x, fs, limits=LIMITS, fraction=fraction
        )


def late_lateral(
    omni: NDArray[np.float64],
    lateral: NDArray[np.float64],
    fs: float = FS,
    fraction: int = 1,
) -> NDArray[np.float64]:
    """L_J of each band against a reference of 0 dB."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"The .* Hz bands? of 'lateral_ir' (shows? no decay|holds? a later)",
            category=room.AuditoriumWarning,
        )
        return room.late_lateral_sound_level(
            omni,
            lateral,
            fs=fs,
            reference_level=0.0,
            limits=LIMITS,
            fraction=fraction,
        ).levels


def bands_counted_short(
    x: NDArray[np.float64], limits: tuple[float, float] | None = LIMITS
) -> int:
    """How many bands ``sound_strength`` says decay less than 30 dB.

    :param limits: The octaves asked; ``None`` for the broadband response.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        room.sound_strength(x, fs=FS, reference_level=0.0, limits=limits)
    texts = [
        str(w.message) for w in caught if "decays less than 30 dB" in str(w.message)
    ]
    if not texts:
        return 0
    (text,) = texts
    more = re.search(r"the lowest of (\d+) such bands", text)
    return 1 if more is None else int(more.group(1))


# --------------------------------------------------------------------------
# Synthetic decays, against the energy of their samples
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("seed", "t60", "direct_db", "seconds"),
    [
        # Highest band of each over the room before, L_pE and then L_J, in dB.
        (0, 1.0, -3.0, 0.3),  # 2.2 and 3.7
        (1, 2.0, 3.0, 0.5),  # 1.3 and 4.7
        (6, 2.0, -3.0, 0.5),  # 2.8 and 0.1
        (4, 4.0, -3.0, 0.7),  # 3.2, and nothing in L_J
        (7, 4.0, 3.0, 1.0),  # 0.4 and 5.0
    ],
)
def test_no_level_of_a_record_cut_early_stands_over_its_room(
    seed: int, t60: float, direct_db: float, seconds: float
) -> None:
    """A band that has decayed less than 15 dB reads what the record holds of it.

    The background is 60 dB under the start of the decay: nothing is met before the
    cut, and nothing the record holds can put a level over the room. The 0.3 dB is the
    scatter of a band edge where the record is cut.
    """
    clean, noisy, lateral = decays(seed, t60, direct_db, -60.0)
    omni, side = cut(noisy, seconds), cut(lateral[1], seconds)
    levels = exposure(omni) - band_levels(clean)
    assert np.max(levels) < 0.3
    late = band_levels(lateral[0][BEFORE + round(0.08 * FS) :])
    assert np.max(late_lateral(omni, side) - late) < 0.3


def cut_for_the_count(
    seed: int, direct_db: float, seconds: float, lead: int
) -> tuple[NDArray[np.float64], int]:
    """A decay of 4 s cut ``seconds`` after its direct sound, and how many bands are low.

    :param lead: Samples of noise the record keeps before its direct sound.
    :return: The record, and how many of its octaves read more than 1 dB under the
        energy of the whole response.
    """
    clean, noisy, _ = decays(seed, 4.0, direct_db, -60.0)
    record = np.ascontiguousarray(cut(noisy, seconds)[BEFORE - lead :])
    return record, int(np.count_nonzero(exposure(record) - band_levels(clean) < -1.0))


@pytest.mark.parametrize("seed", [1, 3, 5, 7])
def test_every_band_a_decibel_low_is_counted_as_short(seed: int) -> None:
    """A direct sound over its decay does not hide a band that ends too early.

    Cut 0.3 s after its direct sound, a decay of 4 s has fallen 4.5 dB and lacks a
    third of its energy. Its direct sound, 3 dB over it, falls 30 dB in a few
    milliseconds: a line drawn through that fall met the level the record ends at,
    and one or two of the bands were counted where four or five were low.
    """
    omni, low = cut_for_the_count(seed, 3.0, 0.3, BEFORE)
    assert low >= 4
    assert bands_counted_short(omni) >= low


@pytest.mark.parametrize("seed", [1, 2, 7])
def test_a_record_that_starts_at_its_direct_sound_is_counted_too(seed: int) -> None:
    """With no background to compare its end with, a band is asked whether it falls.

    Cut at 0.5 s the same decay has fallen 7.5 dB. What its line left out for noise
    falls from its first half to its second, which no steady noise is shown to do, and
    all six octaves are short: none was counted, or one, and four to six were low.
    """
    omni, low = cut_for_the_count(seed, 3.0, 0.5, 0)
    assert low >= 4
    assert bands_counted_short(omni) == len(CENTRES)


@pytest.mark.parametrize("lead", [BEFORE, 0])
def test_a_band_with_no_decay_line_is_counted_as_short(lead: int) -> None:
    """Under its decay, the direct sound can leave the 4 kHz octave no line at all.

    The maximum of that octave stands 30.8 dB over the level the record ends at, and
    the record lacks a quarter of its energy: that level, over the length of the
    record, is what says so.
    """
    omni, low = cut_for_the_count(1, -3.0, 0.3, lead)
    assert low == len(CENTRES)
    assert bands_counted_short(omni) == low


@pytest.mark.parametrize(
    ("seed", "t60", "direct_db", "seconds"), [(1, 2.0, 3.0, 0.5), (0, 1.0, -3.0, 0.3)]
)
def test_a_band_read_with_no_tail_is_still_counted(
    seed: int, t60: float, direct_db: float, seconds: float
) -> None:
    """The 30 dB of A.2.1 are asked of the decay, whether its tail is added or not.

    A decay of 2 s cut at 0.5 s has fallen 15 dB, one of 1 s cut at 0.3 s 18 dB: all
    six octaves of both are short, those given no tail among them.
    """
    _, noisy, _ = decays(seed, t60, direct_db, -60.0)
    assert bands_counted_short(cut(noisy, seconds)) == len(CENTRES)


def test_a_record_that_holds_its_decay_is_counted_in_no_band() -> None:
    """The count is of short bands: the same decays recorded whole have none."""
    for seed in (1, 3, 5, 7):
        _, noisy, _ = decays(seed, 1.0, 3.0, -60.0)
        assert bands_counted_short(noisy) == 0
        assert bands_counted_short(np.ascontiguousarray(noisy[BEFORE:])) == 0


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_background_that_grows_with_the_sound_is_no_decay_cut_short(
    seed: int,
) -> None:
    """A long record that ends over its first half second, and holds its decay.

    A decay of 0.5 s recorded for 20 s, over a noise 45 dB under it before the direct
    sound and 15 dB louder after it. Each octave falls 30 dB before it meets that
    noise and reads the room; what it leaves out, 40 times as long as the decay, is
    worth more than 1 dB and keeps one level. So it does in the record that starts at
    its direct sound, which says nothing of that noise before it.
    """
    rng = np.random.default_rng([33, seed])
    t = np.arange(20 * FS) / FS
    clean = np.zeros(BEFORE + t.size)
    clean[BEFORE:] = 0.05 * rng.standard_normal(t.size) * np.exp(-A60 * t / 0.5)
    clean[BEFORE] = 1.0
    noise = 0.05 * 10.0 ** (-45.0 / 20.0) * rng.standard_normal(clean.size)
    noise[BEFORE:] *= 10.0 ** (15.0 / 20.0)
    record = clean + noise
    assert np.max(np.abs(exposure(record) - band_levels(clean))) < 0.3
    assert bands_counted_short(record) == 0
    assert bands_counted_short(np.ascontiguousarray(record[BEFORE:])) == 0
    assert bands_counted_short(record, None) == 0


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize(("seconds", "later_s"), [(2.0, 0.5), (3.0, 0.6)])
def test_a_later_sound_is_no_part_of_the_decay_before_it(
    seed: int, seconds: float, later_s: float
) -> None:
    """A decay of 0.3 s that is over, and a second one that the record cuts short.

    The first falls 55 dB to its background before the second starts, 10 dB under it
    and seven or ten times as slow. The broadband level is that of the first.
    """
    rng = np.random.default_rng([41, seed])
    t = np.arange(round(seconds * FS)) / FS
    second = np.clip(t - later_s, 0.0, None)
    record = 10.0 ** (-70.0 / 20.0) * rng.standard_normal(BEFORE + t.size)
    record[BEFORE:] += rng.standard_normal(t.size) * np.exp(-A60 * t / 0.3)
    record[BEFORE:] += (
        10.0 ** (-10.0 / 20.0)
        * rng.standard_normal(t.size)
        * np.where(t < later_s, 0.0, np.exp(-A60 * second / seconds))
    )
    record[BEFORE] += 10.0
    assert bands_counted_short(record, None) == 0


@pytest.mark.parametrize(("seed", "octave"), [(5, 1000.0), (31, 500.0)])
def test_a_line_that_met_no_noise_in_a_record_ending_in_its_background(
    seed: int, octave: float
) -> None:
    """A band drawn flat by its background is read as one with no decay to fit.

    A lateral response whose decay starts 14 dB over its background, recorded whole
    for 4 s: the line of one octave of each came out so flat that it met nothing within
    the record, and L_J kept the energy of the background and a tail along that line,
    5.0 and 5.6 dB high. The record ends in its background and holds it before its
    direct sound too: it is taken off as the noise it is.
    """
    _, noisy, lateral = decays(seed, 2.0, 3.0, -20.0, seconds=4.0)
    late = band_levels(lateral[0][BEFORE + round(0.08 * FS) :])
    deviation = late_lateral(noisy, lateral[1]) - late
    assert abs(deviation[CENTRES.index(octave)]) < 0.5


def rebuilt_clarity(x: NDArray[np.float64], fraction: int) -> NDArray[np.float64]:
    """C80 of each band out of L_pE and L_J: the energy up to 80 ms over that after it."""
    whole = exposure(x, fraction=fraction)
    late = late_lateral(x, x, fraction=fraction)
    return 10.0 * np.log10(10.0 ** ((whole - late) / 10.0) - 1.0)


@pytest.mark.parametrize(("fraction", "tolerance_db"), [(1, 0.2), (3, 1.0)])
@pytest.mark.parametrize(
    ("seed", "t60", "direct_db", "seconds"),
    [
        (0, 1.0, -3.0, 0.3),
        (6, 2.0, -3.0, 0.5),
        # Whole, with a later sound 2 s after the direct one.
        (0, 1.0, 3.0, None),
        (1, 1.0, 3.0, None),
    ],
)
def test_the_levels_and_c80_are_read_from_one_curve(
    seed: int,
    t60: float,
    direct_db: float,
    seconds: float | None,
    fraction: int,
    tolerance_db: float,
) -> None:
    """ISO 3382-1:2009, Equations (A.2), (A.10) and (A.13), of the same response.

    With the omnidirectional response given as the lateral one, L_J is the level of
    its energy after 80 ms, and L_pE that of all of it. In one-third octaves the two
    differ by what the window of L_J, laid before the filter (A.3.4), does to a band
    that rings longer than the edge of that window.
    """
    _, noisy, _ = decays(seed, t60, direct_db, -60.0)
    if seconds is None:
        later = slice(BEFORE + 2 * FS, BEFORE + 2 * FS + FS // 20)
        burst = np.random.default_rng([32, seed]).standard_normal(FS // 20)
        noisy[later] += 0.01 * burst
        record = noisy
    else:
        record = cut(noisy, seconds)
    with warnings.catch_warnings():
        for message in (
            "No decay could be told in the",
            r"The .* Hz bands? (decays?|holds? a later sound)",
            "The response sounds again",
        ):
            warnings.filterwarnings(
                "ignore", message=message, category=room.RoomAcousticsWarning
            )
        c80 = room.room_parameters(record, FS, limits=LIMITS, fraction=fraction).c80
    assert np.all(np.isfinite(c80))
    assert np.max(np.abs(rebuilt_clarity(record, fraction) - c80)) < tolerance_db


# --------------------------------------------------------------------------
# Measured rooms, against the whole recording
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "recording",
    [
        # A lecture hall (BRAS, CR4): 5.6 dB high in L_pE at 500 Hz, 7.5 dB in L_J.
        "bras/CR4_RIR_LS1_MP3_Dodecahedron.wav",
        # A chapel (St. Nicholas): 3.1 dB and 4.5 dB, in the same octave.
        "stnicholas/S1-Do_R2_W.wav",
    ],
)
def test_a_measured_response_cut_at_600_ms_reads_no_higher_than_whole(
    recording: str,
) -> None:
    whole, fs = sf.read(RIR / recording, dtype="float64")
    direct = int(np.argmax(np.abs(whole)))
    short = np.ascontiguousarray(whole[: direct + round(0.6 * fs)])
    assert np.max(exposure(short, fs) - exposure(whole, fs)) < 0.5
    late = late_lateral(whole, whole, fs)
    assert np.max(late_lateral(short, short, fs) - late) < 0.5


@pytest.mark.parametrize("silence_s", [0.1, 0.2])
def test_a_band_the_recording_of_its_sweep_stops_keeps_its_tail(
    silence_s: float,
) -> None:
    """A deconvolved band is stopped where its recording ran out, not its decay.

    A sweep of 3 s passes the 8 kHz octave 0.25 s before its end: recorded for 0.1 s
    and 0.2 s after it, it holds 8 dB and 11 dB of that octave of a room of 2.5 s, and
    lacks 0.8 dB and 0.4 dB of its energy. The record goes on past that stop, so the
    line is drawn through the decay and no background, and its tail stands for that
    energy. A line through so little of a decay is uncertain: here its tail lands within
    0.1 dB of the room, and over other sweeps and rooms it leaves the octaves scattered by
    0.4 dB, where they lie 0.9 dB off with no tail.
    """
    rng = np.random.default_rng(1)
    fs = 48000
    size = round(1.6 * 2.5 * fs)
    clean = rng.standard_normal(size) * np.exp(-A60 * np.arange(size) / fs / 2.5)
    clean[0] = 10.0
    clean = np.concatenate([np.zeros(round(0.05 * fs)), clean])
    sweep = room.sweep_signal(fs, 20.0, 20000.0, 3.0)
    held = sweep.size + round(silence_s * fs)
    take = fftconvolve(sweep, clean)[:held]
    level = np.sqrt(np.mean(take[: sweep.size] ** 2)) * 10.0 ** (-50.0 / 20.0)
    take = take + level * np.random.default_rng(2).standard_normal(held)
    response = room.impulse_response(take, sweep, fs)
    levels = [
        room.sound_pressure_exposure_level(record, fs, limits=(4000.0, 8000.0))
        for record in (response, clean)
    ]
    assert abs(levels[0][-1] - levels[1][-1]) < 0.1
