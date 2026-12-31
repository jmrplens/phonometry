#  Copyright (c) 2026. Jose Manuel Requena Plens
"""A record cut by a window before its background, with digital silence after it.

A window laid over a decay, and zeros after it, end the record on its own
decay: the last tenth, where the backward integral of ISO 3382-1:2009, 5.3.3
reads the noise of a band, holds the level of that decay at the window, and
a line fitted to the first part of a two-slope decay meets it as it would
meet a noise. 5.3.3 truncates and compensates "if the level of the
background noise is known"; the end of a window is not that level. The
zeros say the record was recorded whole, so each band holds the energy of
the samples the window kept, unless it ends in a background that was there
before the direct sound too.

The standards print no example of a windowed record. The anchor is the
energy of those samples in each band, computed here apart from the library:
the squared magnitude of the spectrum of the window weighted by that of a
sixth-order Butterworth band-pass, whose order and band edges are those of
the IEC 61260 bank. The early part of a ratio is cut before it is weighted,
as A.3.4 asks. The library and that sum, two realisations of one filter,
agree within 0.05 dB in every band asserted here.
"""

from __future__ import annotations

import math

import numpy as np
import oracle_data
import pytest

from phonometry import room
from phonometry.room import _decay

FS = 48000
#: Where the direct sound of the synthetic responses lies.
ONSET = 100
#: Octave bands the synthetic records are read in.
LIMITS = (500.0, 2000.0)
CENTRES = (500.0, 1000.0, 2000.0)
#: Reference pressure squared, in Pa².
P0_SQUARED = 4e-10


def band_energy(
    x: np.ndarray, centres: tuple[float, ...] = CENTRES, fraction: int = 1
) -> np.ndarray:
    """Energy of each band of ``x``, in Pa² s, through a filter of this module.

    The spectrum of ``x``, zero-padded so that no band rings round, weighted
    by the squared magnitude of a sixth-order Butterworth band-pass whose
    edges lie a half band either side of each centre on a base-2 scale.
    """
    n = 1 << math.ceil(math.log2(x.size + FS))
    power = np.abs(np.fft.rfft(x, n)) ** 2
    f = np.fft.rfftfreq(n, 1.0 / FS)
    f[0] = 1e-9
    half = 2.0 ** (1.0 / (2.0 * fraction))
    energies = []
    for centre in centres:
        u = (f / centre - centre / f) / (half - 1.0 / half)
        energies.append(2.0 * np.sum(power / (1.0 + u**12)) / n / FS)
    return np.array(energies)


def two_slope(seconds: float, seed: int = 1) -> np.ndarray:
    """A decay of T = 0.1 s over a tail of T = 4.6 s 15 dB under it.

    The response of two coupled volumes, cut ``seconds`` after its direct
    sound and followed by one second of exact zeros. Its last tenth is still
    decaying sound, which a line through the first slope meets.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(round(4.0 * FS)) / FS
    envelope = np.sqrt(10.0 ** (-6.0 * t / 0.1) + 10.0**-1.5 * 10.0 ** (-6.0 * t / 4.6))
    x = np.zeros(ONSET + t.size + FS)
    x[ONSET : ONSET + t.size] = rng.standard_normal(t.size) * envelope
    x[ONSET] += 1.0
    x[ONSET + round(seconds * FS) :] = 0.0
    return x


def at(seconds: float) -> int:
    """Sample of a synthetic record ``seconds`` after its direct sound."""
    return ONSET + round(seconds * FS)


def test_a_longer_window_holds_no_less_energy() -> None:
    """The exposure level is that of the samples, whatever the window.

    A window holds every sample of a shorter one, so its level cannot be
    lower. 4.2.0 before this change read the end of each window as noise,
    took it out and stopped the integral within milliseconds: the 2 kHz
    octave read 61.97, 60.04, 60.03 and 60.15 dB for windows of 0.2 s to
    0.5 s, where the samples hold 61.99, 62.51, 62.86 and 63.13 dB through
    the filter of this module. Measured: within 0.024 dB of that filter.
    """
    levels = []
    for seconds in (0.2, 0.3, 0.4, 0.5):
        x = two_slope(seconds)
        level = room.sound_pressure_exposure_level(x, FS, limits=LIMITS)
        expected = 10.0 * np.log10(band_energy(x[ONSET - 48 :]) / P0_SQUARED)
        assert level == pytest.approx(expected, abs=0.05)
        levels.append(level)
    assert np.all(np.diff(levels, axis=0) > 0.0)


def test_the_energy_ratios_of_a_window_are_those_of_its_samples() -> None:
    """C80 and Ts of a window followed by zeros, from its samples.

    4.2.0 before this change read C80 NaN in the 2 kHz octave of the window
    of 0.5 s, and Ts 9.2 ms where the samples hold 108.8 ms. Measured: C80
    within 0.007 dB and Ts within 0.14 % of the sums of this module, Ts read
    from the energy of the record from every second millisecond on.
    """
    x = two_slope(0.5)
    with pytest.warns(room.RoomAcousticsWarning, match="digital silence"):
        result = room.room_parameters(x, FS, limits=LIMITS)
    start, split = ONSET - 48, at(0.08)
    c80 = 10.0 * np.log10(band_energy(x[start:split]) / band_energy(x[split:]))
    assert result.c80 == pytest.approx(c80, abs=0.05)
    stops = np.arange(ONSET, at(0.5), 96)
    tails = np.array([band_energy(x[k:]) for k in stops])
    moment = np.sum(0.5 * (tails[:-1] + tails[1:]), axis=0) * 96 / FS
    assert result.ts == pytest.approx(moment / band_energy(x[start:]), rel=0.005)


def test_the_early_curve_of_a_window_runs_to_its_last_sample() -> None:
    """The early decay curve of a window holds its samples, nothing added.

    The 2 kHz octave of the window of 0.5 s meets the level the window ended
    at: its reverberation curve is truncated there, 0.17 s after the direct
    sound, while its early curve is the energy of the samples it holds and
    runs to the last one, with the level of the tail it would have been given
    kept so that the early decay time is read clear of it, re the energy of
    the samples as the levels of the curve are, not re that of the curve with
    the tail, 1.65 dB less. Measured: -15.13 dB, within 0.02 dB of the tail
    the reverberation curve gives, carried to the energy of the samples: C
    under what that curve holds of them, their sum up to its truncation less
    the power of the last tenth of the window, by the filter of this module.
    """
    x = two_slope(0.5)
    reverberation = room.decay_curve(x, FS, band=2000.0)
    early = room.decay_curve(x, FS, band=2000.0, quantity="early_decay")
    last = (at(0.5) - 1 - ONSET) / FS
    assert reverberation.times[-1] == pytest.approx(0.169, abs=0.005)
    assert early.times[-1] == pytest.approx(last, abs=0.5 / FS)
    assert early.truncation_level == pytest.approx(-15.13, abs=0.05)
    start, stop, end = ONSET - 48, at(reverberation.times[-1]) + 1, at(0.5)
    tenth = end // 10
    noise = band_energy(x[end - tenth : end])[-1] / tenth
    kept = band_energy(x[start:stop])[-1] - noise * (stop - start)
    share = 10.0 ** (reverberation.truncation_level / 10.0)
    tail = kept * share / (1.0 - share)
    assert early.truncation_level == pytest.approx(
        10.0 * np.log10(tail / band_energy(x[start:end])[-1]), abs=0.03
    )


def test_the_stage_support_of_a_window_is_that_of_its_samples() -> None:
    """ST_Early and ST_Late of a window held 1.05 s, from its samples.

    ISO 3382-1:2009, Equations (C.1) and (C.2), each window cut before it
    is weighted. 4.2.0 before this change took the end of the record for
    noise and read ST_Early 0.24 dB and ST_Late 1.0 dB low in the 2 kHz
    octave. Measured: within 0.005 dB of the sums of this module.
    """
    x = two_slope(1.05)
    result = room.stage_support(x, FS, limits=LIMITS)
    direct = band_energy(x[ONSET - 48 : at(0.010)])
    early = band_energy(x[at(0.020) : at(0.100)])
    late = band_energy(x[at(0.100) : at(1.0)])
    assert result.early == pytest.approx(10.0 * np.log10(early / direct), abs=0.05)
    assert result.late == pytest.approx(10.0 * np.log10(late / direct), abs=0.05)


def test_the_late_lateral_level_of_a_window_is_that_of_its_samples() -> None:
    """L_J of a lateral response cut with the omnidirectional one.

    ISO 3382-1:2009, Equation (A.16), against a reference of 0 dB. 4.2.0
    before this change left nothing in the 1 kHz and 2 kHz octaves of the
    window of 0.5 s, the noise it read there larger than what it held, and
    read them NaN. Measured: within 0.027 dB of the sums of this module.
    """
    omni, lateral = two_slope(0.5), two_slope(0.5, seed=2)
    lateral[ONSET] = 0.0
    result = room.late_lateral_sound_level(
        omni, lateral, fs=FS, reference_level=0.0, limits=LIMITS
    )
    expected = 10.0 * np.log10(band_energy(lateral[at(0.08) :]) / P0_SQUARED)
    assert result.levels == pytest.approx(expected, abs=0.05)


def test_a_background_seen_before_the_sound_is_still_taken_out() -> None:
    """Zeros after a record that ends in its background change nothing.

    A decay of T = 1.5 s over noise 40 dB under its direct sound and 20 dB
    under the start of its reverberation, the noise
    running from 0.1 s before it to the end of the record, and one second
    of zeros after it. The noise ends the record and is seen before the
    sound: it is taken out, and the level reads that of the decay without
    it. Measured: within 0.52 dB of it in every band, where the noise held
    whole reads 1.05 dB to 1.38 dB high.
    """
    pre = round(0.1 * FS)
    t = np.arange(3 * FS) / FS
    rng = np.random.default_rng(0)
    clean = np.concatenate(
        [np.zeros(pre), rng.standard_normal(t.size) * 10.0 ** (-3.0 * t / 1.5)]
    )
    clean[pre] += 10.0
    noisy = clean + 0.1 * rng.standard_normal(clean.size)
    zeros = np.zeros(FS)
    got = room.sound_pressure_exposure_level(np.r_[noisy, zeros], FS, limits=LIMITS)
    plain = room.sound_pressure_exposure_level(np.r_[clean, zeros], FS, limits=LIMITS)
    held = 10.0 * np.log10(band_energy(noisy[pre - 48 :]) / P0_SQUARED)
    assert got == pytest.approx(plain, abs=0.6)
    assert np.all(held - plain > 1.0)


def test_a_rumble_in_the_background_is_not_the_noise_of_a_high_band() -> None:
    """A band ends in its background only if its own background is there.

    A low rumble 32 dB under the direct sound, under 50 Hz, runs through the
    record from 0.3 s before the direct sound; the window ends it 0.5 s
    later, where the broadband record already stands at the level of that
    rumble and the bands from 500 Hz up still decay 40 dB over the little
    they hold of it. Asked of the broadband record alone, the end would be
    the background of every band. Measured: within 0.045 dB of the sums of
    this module; 4.2.0 before this change read the three octaves 2.6 dB to
    3.6 dB low, and so does a test of the broadband record alone.
    """
    from scipy import signal

    rng = np.random.default_rng(4)
    pre = round(0.3 * FS)
    event = np.r_[np.zeros(pre - ONSET), two_slope(0.5, seed=5)]
    rumble = signal.sosfilt(
        signal.butter(4, 50.0, fs=FS, output="sos"), rng.standard_normal(event.size)
    )
    rumble *= 10.0 ** (-32.0 / 20.0) / np.std(rumble)
    stop = pre + round(0.5 * FS)
    rumble[stop:] = 0.0
    level = room.sound_pressure_exposure_level(event + rumble, FS, limits=LIMITS)
    expected = 10.0 * np.log10(band_energy(event[pre - 48 :]) / P0_SQUARED)
    assert level == pytest.approx(expected, abs=0.06)


def test_a_hum_before_the_sound_is_not_the_noise_of_a_band_above_it() -> None:
    """A band is asked its background through a taper, not a square cut.

    A 23 Hz hum of amplitude 0.08 runs from 50 ms before a direct sound of 1
    to the end of a window laid 0.5 s after it over the decay of
    :func:`two_slope`, and one second of zeros follows. The stretch before
    the sound, cut square, put in the 500 Hz octave a share of the hum near
    the level that octave decays to at the window, and the end of the window
    passed for the background of the band. The hum stands 29 dB under the
    peak, so the start of the direct sound is said to be uncertain; it is
    found on its sample all the same. Measured with four phases of the hum:
    4.2.0 before this change read L_E 2.44 dB to 2.60 dB low in that octave
    and C80 10.4 dB to 12.0 dB, where the samples hold 0.9 dB to 1.0 dB;
    with the taper, L_E within 0.05 dB and C80 within 0.03 dB of the sums of
    this module.
    """
    rng = np.random.default_rng(0)
    pre = round(0.05 * FS)
    t = np.arange(round(0.5 * FS)) / FS
    envelope = np.sqrt(10.0 ** (-6.0 * t / 0.1) + 10.0**-1.5 * 10.0 ** (-6.0 * t / 4.6))
    record = np.r_[np.zeros(pre), rng.standard_normal(t.size) * envelope]
    record[pre] += 1.0
    n = np.arange(record.size)
    record += 0.08 * np.sin(2.0 * np.pi * 23.0 * n / FS + 1.0)
    x = np.r_[record, np.zeros(FS)]
    with pytest.warns(room.AuditoriumWarning, match="could not be told"):
        level = room.sound_pressure_exposure_level(x, FS, limits=LIMITS)
    start, split = pre - 48, pre + round(0.08 * FS)
    expected = 10.0 * np.log10(band_energy(x[start:]) / P0_SQUARED)
    assert level == pytest.approx(expected, abs=0.1)
    with (
        pytest.warns(room.RoomAcousticsWarning, match="could not be told"),
        pytest.warns(room.RoomAcousticsWarning, match="digital silence"),
    ):
        result = room.room_parameters(x, FS, limits=LIMITS)
    c80 = 10.0 * np.log10(band_energy(x[start:split]) / band_energy(x[split:]))
    assert result.c80 == pytest.approx(c80, abs=0.1)


def test_a_zero_the_sound_rounds_to_is_not_digital_silence() -> None:
    """A record that ends on a sample at zero still ends in its sound.

    A decay of T = 2 s cut after 0.6 s, its last sample rounded to zero, as
    one in a few hundred records stored on integers cut during their decay
    is. The sound strength is that of the record without it, continued
    along its decay with a warning; 4.2.0 before this change took the one
    zero for digital silence and integrated the record whole, 0.069 dB
    under the decay it holds, 10 lg(1 - 10^-1.8), and said nothing.
    """
    samples = round(0.6 * FS)
    t = np.arange(samples) / FS
    recorded = np.exp(-3.0 * math.log(10.0) * t / 2.0)
    ending = np.r_[recorded, 0.0]
    with pytest.warns(room.AuditoriumWarning, match="cut short"):
        plain = room.sound_strength(recorded, fs=FS, reference_level=0.0, limits=None)
    with pytest.warns(room.AuditoriumWarning, match="cut short"):
        rounded = room.sound_strength(ending, fs=FS, reference_level=0.0, limits=None)
    assert rounded.strength == pytest.approx(plain.strength, abs=1e-9)


_NPZ = oracle_data.DATA / "audio" / "nikolauskapelle" / "s1_do_r1_w.npz"


def test_c80_is_the_early_strength_less_the_late_on_a_measured_chapel() -> None:
    """C80 = G_early - G_late on the St. Nicholas chapel, its window cut at 80 ms.

    ISO 3382-1:2009, Equations (A.1) and (A.10) share their early and late
    energies, so with one reference C80 is the difference of the strength
    of the first 80 ms and that of the rest. The first 80 ms come from the
    record cut there and followed by zeros, the rest from the strength of
    the whole record less them. The record is the omnidirectional channel
    of position S1-Do_R1 (see ``tests/data/audio/README.md``). 4.2.0 before
    this change read the window as noise and broke the identity by 4.8 dB
    and 7.1 dB in the 6.3 kHz and 8 kHz one-third octaves. Measured: within
    0.041 dB from 1 kHz to 8 kHz, where neither window holds a band whose
    filter outlasts it.
    """
    with np.load(_NPZ) as data:
        w = np.asarray(data["w"], dtype=np.float64).ravel()
        fs = int(data["fs"])
    stop = _decay.broadband_onset(w, fs).index + round(0.08 * fs)
    window = np.zeros(w.size)
    window[:stop] = w[:stop]
    limits = (1000.0, 8000.0)
    early = room.sound_strength(
        window, fs=fs, reference_level=0.0, limits=limits, fraction=3
    )
    whole = room.sound_strength(
        w, fs=fs, reference_level=0.0, limits=limits, fraction=3
    )
    late = 10.0 * np.log10(
        10.0 ** (whole.strength / 10.0) - 10.0 ** (early.strength / 10.0)
    )
    c80 = room.room_parameters(w, fs, limits=limits, fraction=3).c80
    assert c80 == pytest.approx(early.strength - late, abs=0.05)
