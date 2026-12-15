#  Copyright (c) 2026. Jose Manuel Requena Plens
"""ISO 532-3:2023 (Moore-Glasberg-Schlittenlacher) time-varying loudness tests.

The algorithmic reference for steady tones is Annex C.1 of the standard, which
tabulates the maximum long-term loudness (sone) and loudness level (phon) of
5-second tones - the same numbers the model must reach for a long steady tone
(clause 7.9: the loudness of sounds up to ~5 s is predicted by the maximum of
the long-term loudness).  A 1 kHz tone at 40 dB SPL, binaural, free field, is
1.000 sone / 40 phon by definition of the sone (clause 7.3, the spectral
calibration is fixed to this anchor).

The remaining checks are the temporal properties the two-stage attack/release
integration (clauses 7.6/7.9) implies: the short-term loudness reacts faster
than the long-term loudness, release is slower than attack, a steady tone gives
a flat trace at the ISO 532-2 stationary value, silence gives zero, and the
percentile / plotting / validation plumbing behaves.

The waveform files of Annex B are not distributed with this implementation.
Its signal 2 is asserted at the frequency the file holds: Table B.1 names a
250 Hz tone at 80 dB and prints 69.3 phon for it, 5 phon below the ISO 226
contour, because the file is the 48 kHz signal of ISO 532-1 under a 32 kHz
header and so a tone of 166.7 Hz.
"""

import dataclasses
import tracemalloc
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from reference_data import (
    ISO532_2_TDH39_RESPONSE,
    ISO532_3_PROGRAM_LOW_TONES,
    ISO532_3_PROGRAM_TONES_AT_ROWS,
    ISO532_3_PROGRAM_TONES_BELOW_50_HZ,
    ISO532_3_PROGRAM_TONES_BETWEEN_ROWS,
)

from phonometry import psychoacoustics
from phonometry.psychoacoustics.loudness import moore_glasberg_time as mgt
from phonometry.psychoacoustics.loudness.moore_glasberg_time import _ALPHA_AL, _ALPHA_RL

FS = 32000.0  # the Annex B/C sampling rate; keeps reference tones on FFT bins

#: The memoised steady-tone analyser the ``mg_tone`` fixture returns; ``...``
#: because ``Callable`` cannot spell its keyword-only ``field``/``presentation``.
MgTone = Callable[..., psychoacoustics.MooreGlasbergTimeVaryingLoudness]


def _tone(frequency: float, level: float, duration: float = 1.3) -> np.ndarray:
    """Calibrated pure tone: sound pressure in pascals at ``level`` dB SPL."""
    t = np.arange(round(duration * FS)) / FS
    p_rms = 2e-5 * 10.0 ** (level / 20.0)
    return np.sqrt(2.0) * p_rms * np.sin(2.0 * np.pi * frequency * t)


def _ramped(
    frequency: float, level: float, duration: float = 1.0, fs: float = FS
) -> np.ndarray:
    """The tone of :func:`_tone` with rise and fall times of 100 ms (Annex C)."""
    t = np.arange(round(duration * fs)) / fs
    ends = np.clip(np.minimum(t, duration - t) / 0.1, 0.0, 1.0)
    envelope = 0.5 - 0.5 * np.cos(np.pi * ends)
    amplitude = np.sqrt(2.0) * 2e-5 * 10.0 ** (level / 20.0)
    return np.asarray(envelope * amplitude * np.sin(2.0 * np.pi * frequency * t))


@pytest.fixture(scope="module")
def mg_tone() -> MgTone:
    """Memoised steady-tone loudness, shared across the Annex C.1 checks.

    Several parametrised suites analyse the *same* (frequency, level, field,
    presentation) 1.3 s tone but assert different columns of the one result
    object: ``test_annex_c1_other_tones`` pins the phon value while
    ``test_annex_c1_sone_values`` pins the sone value of the identical tone,
    and the 1 kHz / 40 dB anchor is shared by three checks. Each analysis is a
    full time-varying loudness chain (~2 s), so computing it once per distinct
    input and reusing the (read-only) result object removes ~8 redundant
    recomputations without touching any oracle or tolerance. The returned
    ``MooreGlasbergTimeVaryingLoudness`` is never mutated by callers.
    """
    cache: dict[tuple, psychoacoustics.MooreGlasbergTimeVaryingLoudness] = {}

    def get(
        frequency: float,
        level: float,
        *,
        field: str = "free",
        presentation: str = "binaural",
    ) -> psychoacoustics.MooreGlasbergTimeVaryingLoudness:
        key = (frequency, level, field, presentation)
        if key not in cache:
            cache[key] = psychoacoustics.loudness_moore_glasberg_time(
                _tone(frequency, level), FS, field=field, presentation=presentation
            )
        return cache[key]

    return get


# --------------------------------------------------------------------------
# Definitional anchor (clause 7.3 / Annex C.1)
# --------------------------------------------------------------------------


def test_anchor_1khz_40db_is_one_sone(mg_tone: MgTone) -> None:
    """A 1 kHz tone at 40 dB SPL, binaural, free field -> 1.000 sone / 40 phon."""
    res = mg_tone(1000.0, 40.0)
    assert res.n_max == pytest.approx(1.0, abs=0.02)
    assert res.loudness_level_max == pytest.approx(40.0, abs=0.3)


@pytest.mark.parametrize(
    ("fs", "expected_n_max"),
    [(32000.0, 0.9927), (44100.0, 0.9926), (48000.0, 0.9926)],
)
def test_anchor_holds_at_native_sample_rates(fs: float, expected_n_max: float) -> None:
    """The Annex C.1 anchor at the documented native-fs conformance mode.

    The module processes at the native sampling rate instead of the
    clause 5 32 kHz conversion (see the module docstring); this pins the
    anchor n_max at the three common rates (0.02 % cross-rate spread, far
    inside the 2.8 phon expanded uncertainty of clause 8) so a change to
    the spectral plan or calibration shows up here. A 0.5 s tone is used:
    the long-term smoothing has not fully settled there, which makes the
    pin sensitive to the temporal chain as well; settled, the same anchor
    reads 1.0000/0.9998/0.9999.
    """
    t = np.arange(round(0.5 * fs)) / fs
    x = np.sqrt(2.0) * 2e-5 * 10.0 ** (40.0 / 20.0) * np.sin(2.0 * np.pi * 1000.0 * t)
    res = psychoacoustics.loudness_moore_glasberg_time(x, fs)
    assert res.n_max == pytest.approx(expected_n_max, abs=0.0003)


@pytest.mark.parametrize("fs", [11025.0, 22050.0, 44100.0, 48000.0])
def test_frames_stay_a_millisecond_apart_at_every_rate(fs: float) -> None:
    """Frame k describes the sound at k ms (clause 7.3), also at 44.1 kHz.

    A constant step of round(fs/1000) samples is 0.9977 ms at 44.1 kHz and its
    fractions: a 0.5 s signal then got 502 frames, the last one stated at
    0.501 s, past its own end.
    """
    from phonometry.psychoacoustics.loudness.moore_glasberg_time import _frame_centres

    centres = _frame_centres(round(0.5 * fs), fs)
    np.testing.assert_allclose(centres / fs, np.arange(500) / 1000.0, atol=0.51 / fs)


def test_a_late_onset_is_placed_at_its_own_time_at_44100_hz() -> None:
    """The onset of a sound late in the signal is read where it happens."""
    fs = 44100.0
    x = np.zeros(round(2.0 * fs))
    start = round(1.9 * fs)
    x[start:] = 0.2 * np.sin(2.0 * np.pi * 8000.0 * np.arange(x.size - start) / fs)
    res = psychoacoustics.loudness_moore_glasberg_time(x, fs)
    assert res.times.size == 2000
    # An abrupt onset is first met by the longest window, 64 ms long, 32 ms ahead.
    first = res.times[np.argmax(res.short_term_loudness > 0.0)]
    assert first == pytest.approx(1.9 - 0.032, abs=1.5e-3)


# --------------------------------------------------------------------------
# Annex C.1 - 1 kHz tone loudness vs level (primary tone oracle)
# --------------------------------------------------------------------------

_C1_1KHZ = [
    (10.0, 0.025, 10.0),
    (20.0, 0.14, 20.0),
    (30.0, 0.42, 30.0),
    (40.0, 1.00, 40.0),
    (50.0, 2.1, 50.0),
    (60.0, 4.1, 60.0),
    (70.0, 7.9, 70.0),
    (80.0, 15.4, 80.0),
]


@pytest.mark.parametrize(("level", "sone", "phon"), _C1_1KHZ)
def test_annex_c1_1khz_tone(
    mg_tone: MgTone, level: float, sone: float, phon: float
) -> None:
    """1 kHz tone 10-80 dB reaches the Annex C.1 peak long-term loudness."""
    res = mg_tone(1000.0, level)
    # Loudness level (phon) is the linear-in-perception comparison; within the
    # standard's expanded uncertainty (2.8 phon, clause 8).
    assert res.loudness_level_max == pytest.approx(phon, abs=0.15)
    assert res.n_max == pytest.approx(sone, rel=0.01, abs=0.005)


# --------------------------------------------------------------------------
# Annex C.1 - other frequencies / presentations
# --------------------------------------------------------------------------

_C1_OTHER = [
    # frequency, level, field, presentation, expected phon (Annex C.1)
    (3000.0, 20.0, "free", "binaural", 28.8),
    (3000.0, 40.0, "free", "binaural", 49.0),
    (3000.0, 60.0, "free", "binaural", 68.6),
    (3000.0, 80.0, "free", "binaural", 87.8),
    (100.0, 50.0, "free", "binaural", 28.2),
    (4000.0, 40.0, "free", "binaural", 48.9),  # Annex B signal 4
    (500.0 / 3.0, 80.0, "free", "binaural", 69.3),  # Annex B signal 2
    (1000.0, 20.0, "eardrum", "monaural", 14.8),
    (1000.0, 40.0, "eardrum", "monaural", 32.7),
    (1000.0, 60.0, "eardrum", "monaural", 51.4),
    (1000.0, 80.0, "eardrum", "monaural", 71.2),
]


@pytest.mark.parametrize(
    ("frequency", "level", "field", "presentation", "phon"), _C1_OTHER
)
def test_annex_c1_other_tones(
    mg_tone: MgTone,
    frequency: float,
    level: float,
    field: str,
    presentation: str,
    phon: float,
) -> None:
    """3 kHz / 100 Hz / 4 kHz and monaural earphone tones match Annex C.1."""
    res = mg_tone(frequency, level, field=field, presentation=presentation)
    assert res.loudness_level_max == pytest.approx(phon, abs=0.2)


# Annex C.1 sone columns (previously only the phon values were pinned).
_C1_SONE = [
    # frequency, field, presentation, level -> printed peak LTL in sone
    (3000.0, "free", "binaural", 20.0, 0.37),
    (3000.0, "free", "binaural", 40.0, 1.9),
    (3000.0, "free", "binaural", 60.0, 7.2),
    (3000.0, "free", "binaural", 80.0, 26.4),
    (100.0, "free", "binaural", 50.0, 0.35),
    (1000.0, "eardrum", "monaural", 20.0, 0.06),
    (1000.0, "eardrum", "monaural", 40.0, 0.54),
    (1000.0, "eardrum", "monaural", 60.0, 2.3),
    (1000.0, "eardrum", "monaural", 80.0, 8.6),
]


@pytest.mark.parametrize(
    ("frequency", "field", "presentation", "level", "sone"), _C1_SONE
)
def test_annex_c1_sone_values(
    mg_tone: MgTone,
    frequency: float,
    field: str,
    presentation: str,
    level: float,
    sone: float,
) -> None:
    """Annex C.1.2/C.1.3 peak long-term loudness in sone.

    Half of the last printed digit, two significant ones for most, and 1 % for
    the length of the tone, which is shorter than that of the annex.
    """
    res = mg_tone(frequency, level, field=field, presentation=presentation)
    half_digit = 0.005 if sone < 1.0 else 0.05
    assert res.n_max == pytest.approx(sone, abs=half_digit + 0.01 * sone)


# --------------------------------------------------------------------------
# Outer and middle ear (clause 7.2.1): a filter before the spectrum
# --------------------------------------------------------------------------


# ISO 532-3:2023 Table 1, PDF pages 12 and 13 (printed pp. 6 and 7): frequency
# in Hz, then the free field, the diffuse field and the middle ear, in dB.
_TABLE_1_FREQUENCY = (
    *(20.0, 25.0, 31.5, 40.0, 50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0),
    *(250.0, 315.0, 400.0, 500.0, 630.0, 750.0, 800.0, 1000.0, 1250.0, 1500.0),
    *(1600.0, 2000.0, 2500.0, 3000.0, 3150.0, 4000.0, 5000.0, 6000.0, 6300.0),
    *(8000.0, 9000.0, 10000.0, 11200.0, 12500.0, 14000.0, 15000.0, 16000.0),
)
_TABLE_1_FREE = (
    *(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.1, 0.3, 0.5, 0.9, 1.4, 1.6, 1.7),
    *(2.5, 2.7, 2.6, 2.6, 3.2, 5.2, 6.6, 12.0, 16.8, 15.3, 15.2, 14.2, 10.7, 7.1),
    *(6.4, 1.8, -0.9, -1.6, 1.9, 4.9, 2.0, -2.0, 2.5),
)
_TABLE_1_DIFFUSE = (
    *(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.1, 0.3, 0.4, 0.5, 1.0, 1.6, 1.7),
    *(2.2, 2.7, 2.9, 3.8, 5.3, 6.8, 7.2, 10.2, 14.9, 14.5, 14.4, 12.7, 10.8, 8.9),
    *(8.7, 8.5, 6.2, 5.0, 4.5, 4.0, 3.3, 2.6, 2.0),
)
_TABLE_1_MIDDLE = (
    *(-39.6, -32.0, -25.85, -21.4, -18.5, -15.9, -14.1, -12.4, -11.0, -9.6),
    *(-8.3, -7.4, -6.2, -4.8, -3.8, -3.3, -2.9, -2.6, -2.6, -4.5, -5.4, -6.1),
    *(-8.5, -10.4, -7.3, -7.0, -6.6, -7.0, -9.2, -10.2, -12.2, -10.8, -10.1),
    *(-12.7, -15.0, -18.2, -23.8, -32.3),
)


def _table_1(field: str) -> np.ndarray:
    """Outer and middle ear of the printed Table 1 together, in dB, at its rows."""
    outer = {
        "free": _TABLE_1_FREE,
        "diffuse": _TABLE_1_DIFFUSE,
        "eardrum": (0.0,) * len(_TABLE_1_FREQUENCY),
    }[field]
    return np.add(outer, _TABLE_1_MIDDLE)


def _gain_db(ear_filter: np.ndarray, fs: float, freqs: np.ndarray) -> np.ndarray:
    """Gain of an FIR filter at ``freqs``, in dB."""
    turns = np.exp(-2j * np.pi * np.outer(freqs, np.arange(ear_filter.size)) / fs)
    return np.asarray(20.0 * np.log10(np.abs(turns @ ear_filter)))


def test_the_tables_are_those_printed() -> None:
    """Tables 1 to 5 of ISO 532-3:2023 are read whole, against the print.

    Table 1: PDF pages 12 and 13 (printed pp. 6 and 7); Table 2: PDF page 17
    (printed p. 11); Tables 3 and 4: PDF pages 18 and 19 (printed pp. 12 and
    13); Table 5: PDF page 22 (printed p. 16).  Table 4 read whole is what
    holds its row at 10 lg G = -19.0 to the printed 7.3366.
    """
    freqs = np.array(_TABLE_1_FREQUENCY)
    for field in ("free", "diffuse", "eardrum"):
        np.testing.assert_allclose(
            mgt._cochlea_levels(freqs, np.zeros_like(freqs), field),
            _table_1(field),
            atol=1e-12,
        )
    np.testing.assert_array_equal(
        mgt._T2_FREQ,
        [50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 750, 800, 1000],
    )
    np.testing.assert_array_equal(
        mgt._T2_LE_THR,
        [28.18, 23.90, 19.20, 15.68, 12.67, 10.09, 8.08, 6.30, 5.30, 4.50] + [3.63] * 5,
    )
    np.testing.assert_array_equal(
        mgt._T2_10LGG,
        [-24.55, -20.27, -15.57, -12.05, -9.04, -6.46, -4.45, -2.67, -1.67, -0.87]
        + [0.0] * 5,
    )
    np.testing.assert_array_equal(
        mgt._T3_10LGG, [-25.0, -20.0, -15.0, -10.0, -5.0, 0.0]
    )
    np.testing.assert_array_equal(
        mgt._T3_ALPHA, [0.26692, 0.25016, 0.23679, 0.22228, 0.21055, 0.20000]
    )
    np.testing.assert_array_equal(mgt._T4_10LGG, np.arange(-50, 1) / 2.0)
    np.testing.assert_array_equal(
        mgt._T4_A,
        [
            *(8.7923, 8.6584, 8.5245, 8.3906, 8.2567, 8.1324, 8.0095, 7.8866),
            *(7.7637, 7.6408, 7.5179, 7.4268, 7.3366, 7.2468, 7.1562, 7.0661),
            *(6.9759, 6.8857, 6.7984, 6.7153, 6.6322, 6.5420, 6.4518, 6.3616),
            *(6.2714, 6.1834, 6.1002, 6.0169, 5.9336, 5.8504, 5.7671, 5.6998),
            *(5.6328, 5.5705, 5.5082, 5.4459, 5.3837, 5.3214, 5.2591, 5.1969),
            *(5.1346, 5.0806, 5.0287, 4.9768, 4.9249, 4.8730, 4.8211, 4.7692),
            *(4.7173, 4.6654, 4.6135),
        ],
    )
    np.testing.assert_array_equal(
        mgt._T5_PHON,
        [
            *(0.0, 2.2, 4.0, 5.0, 7.5, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0),
            *(45.0, 50.0, 55.0, 60.0, 65.0, 70.0, 75.0, 80.0, 85.0, 90.0, 95.0),
            *(100.0, 105.0, 110.0, 115.0, 120.0),
        ],
    )
    np.testing.assert_array_equal(
        mgt._T5_SONE,
        [
            *(0.001, 0.002, 0.004, 0.006, 0.014, 0.025, 0.066, 0.138, 0.252),
            *(0.422, 0.664, 1.00, 1.46, 2.09, 2.95, 4.11, 5.71, 7.92, 11.0, 15.4),
            *(21.7, 31.1, 44.7, 64.8, 94.3, 138.0, 205.0, 306.0),
        ],
    )


@pytest.mark.parametrize("fs", [32000.0, 44100.0, 48000.0])
@pytest.mark.parametrize("field", ["free", "diffuse", "eardrum"])
def test_the_ear_filter_has_the_response_of_table_1(field: str, fs: float) -> None:
    """The filter reads Table 1 back at its own rows, at every rate.

    Its 128 ms, the standard's 4097 coefficients at 32 kHz, do not follow the
    corners of the straight lines between the rows below 100 Hz, which stand
    5 to 20 Hz apart: designed once on those lines, the filter missed them by
    up to 0.35 dB at 20 Hz and 0.27 dB at 25 Hz.  Designed again with those
    rows moved by what it misses, it holds them within 1e-6 dB, and from
    100 Hz up it follows the rows within 0.012 dB, as it did.
    """
    ear_filter = mgt._ear_filter(fs, field)
    assert ear_filter.size / fs == pytest.approx(4097 / 32000, abs=2.0 / fs)
    freqs = np.array(_TABLE_1_FREQUENCY)
    heard = freqs < fs / 2.0
    error = np.abs(_gain_db(ear_filter, fs, freqs[heard]) - _table_1(field)[heard])
    assert np.all(error[freqs[heard] < 100.0] < 0.001)
    assert np.all(error[freqs[heard] >= 100.0] < 0.015)


@pytest.mark.parametrize("fs", [32000.0, 44100.0, 48000.0])
@pytest.mark.parametrize("field", ["free", "diffuse", "eardrum"])
def test_table_1_is_read_linearly_between_its_rows(field: str, fs: float) -> None:
    """Between its rows Table 1 is read as ISO 532-2:2017, 7.2.6 reads it.

    ISO 532-3 gives no rule; its clauses 7.2.1 to 7.2.3 say each transfer
    function is the same as for ISO 532-2:2017, 7.3, whose clause 7.2.6 reads
    the table linearly in decibels over linear frequency.  At the geometric
    mean of two rows from 100 Hz up the filter gives that reading within
    0.01 dB (0.001 dB measured).  Below 100 Hz, where it is held at the rows,
    it leaves the straight line between them by up to 0.38 dB (25 to
    31.5 Hz).  The rows test above would pass a filter read some other way;
    this one would not.
    """
    freqs = np.array(_TABLE_1_FREQUENCY)
    means = np.sqrt(freqs[:-1] * freqs[1:])
    means = means[means < fs / 2.0]
    linear = np.interp(means, freqs, _table_1(field))
    error = np.abs(_gain_db(mgt._ear_filter(fs, field), fs, means) - linear)
    assert np.all(error[means >= 100.0] < 0.01)
    assert np.all(error[means < 100.0] < 0.4)


@pytest.mark.parametrize(
    ("frequency", "field", "gain"),
    [
        # Free field, between 6 300 Hz (-3.8 dB) and 8 000 Hz (-10.4 dB).
        (7099.30, "free", -6.903),
        # Free field, between 3 150 Hz (8.2 dB) and 4 000 Hz (7.6 dB).
        (3549.65, "free", 7.918),
        # Free field, between 12 500 Hz (-10.1 dB) and 14 000 Hz (-16.2 dB).
        (13228.76, "free", -13.064),
        # At the eardrum, between 6 300 Hz (-10.2 dB) and 8 000 Hz (-12.2 dB).
        (7099.30, "eardrum", -11.140),
        # At the eardrum, between 2 000 Hz (-8.5 dB) and 2 500 Hz (-10.4 dB).
        (2236.07, "eardrum", -9.397),
        # Diffuse field, between 6 300 Hz (-1.5 dB) and 8 000 Hz (-3.7 dB).
        (7099.30, "diffuse", -2.534),
    ],
)
def test_the_gain_between_two_rows_is_the_straight_line(
    frequency: float, field: str, gain: float
) -> None:
    """Six geometric means, each read by hand off the printed rows."""
    for fs in (32000.0, 44100.0, 48000.0):
        got = _gain_db(mgt._ear_filter(fs, field), fs, np.array([frequency]))[0]
        assert got == pytest.approx(gain, abs=0.01)


def test_the_rows_of_an_earphone_hold_too() -> None:
    """Below 100 Hz the filter holds the rows of ``transfer`` with Table 1's.

    The response of the TDH 39 earphone starts at 80 Hz; at the eardrum its
    80 Hz row and the rows of the middle ear from 20 to 63 Hz all hold within
    0.001 dB.
    """
    response = np.asarray(ISO532_2_TDH39_RESPONSE)
    ear_filter = mgt._ear_filter(FS, "eardrum", response)
    rows = np.array([20.0, 25.0, 31.5, 40.0, 50.0, 63.0, 80.0])
    wanted = np.interp(rows, _TABLE_1_FREQUENCY, _TABLE_1_MIDDLE) + np.interp(
        rows, response[:, 0], response[:, 1]
    )
    np.testing.assert_allclose(_gain_db(ear_filter, FS, rows), wanted, atol=1e-3)


@pytest.mark.parametrize("row", [(70.0, -17.0), (90.0, -14.5)])
def test_a_row_of_an_earphone_between_two_rows_of_table_1_holds(
    row: tuple[float, float],
) -> None:
    """A row of ``transfer`` that Table 1 does not have holds as well.

    The TDH 39 earphone with one row added below 100 Hz, between two rows of
    Table 1: at the eardrum the filter passes through it within 0.001 dB.
    """
    response = np.vstack([ISO532_2_TDH39_RESPONSE, row])
    response = response[np.argsort(response[:, 0])]
    ear_filter = mgt._ear_filter(FS, "eardrum", response)
    frequency = np.array([row[0]])
    wanted = np.interp(frequency, _TABLE_1_FREQUENCY, _TABLE_1_MIDDLE) + row[1]
    np.testing.assert_allclose(_gain_db(ear_filter, FS, frequency), wanted, atol=1e-3)


# A ripple of +-3 dB every 5 Hz from 20 to 100 Hz: rows closer together than
# the 128 ms of the filter resolve, which no design passes through.
_RIPPLE_EVERY_5_HZ = (
    *((20.0, -2.5), (25.0, -1.6), (30.0, 1.8), (35.0, 0.5), (40.0, -2.4)),
    *((45.0, -0.4), (50.0, -0.1), (55.0, -2.0), (60.0, 1.4), (65.0, -2.3)),
    *((70.0, -0.7), (75.0, 0.1), (80.0, -0.4), (85.0, 0.5), (90.0, 1.4)),
    *((95.0, 2.7), (100.0, -1.3), (20000.0, 0.0)),
)


@pytest.mark.parametrize(
    "transfer",
    [
        _RIPPLE_EVERY_5_HZ,
        # A dip of 6 dB, 4 Hz wide, at 62 Hz.
        ((20.0, 0.0), (60.0, 0.0), (62.0, -6.0), (64.0, 0.0), (20000.0, 0.0)),
    ],
    ids=["ripple", "dip"],
)
def test_rows_the_filter_cannot_resolve_do_not_spoil_it_between_them(
    transfer: tuple[tuple[float, float], ...],
) -> None:
    """Rows of ``transfer`` 128 ms cannot resolve: no worse than designed once.

    When the rows below 100 Hz cannot all hold, the design kept is the one
    that departs least from the straight lines between them, rows included,
    on a grid every 0.05 Hz.  Keeping the one that missed the rows least
    instead left the ripple 3.2 dB from its straight lines at 22.3 Hz, where
    the first design left it 1.03 dB and the one kept leaves it 1.00 dB, and
    the dip 4.7 dB at 56.5 Hz, where the first design left it 2.9 dB and the
    one kept leaves it 2.1 dB.
    """
    response = np.asarray(transfer)
    taps = mgt._ear_filter(FS, "eardrum").size
    n_fft = 1 << (mgt._FIR_DESIGN_LENGTHS * taps - 1).bit_length()
    grid = np.fft.rfftfreq(n_fft, d=1.0 / FS)
    first = mgt._minimum_phase(
        mgt._cochlea_levels(grid, np.zeros_like(grid), "eardrum", response)
    )[:taps]
    freqs = np.arange(20.0, 100.0, 0.05)
    line = mgt._cochlea_levels(freqs, np.zeros_like(freqs), "eardrum", response)
    kept = mgt._ear_filter(FS, "eardrum", response)
    departure = np.max(np.abs(_gain_db(kept, FS, freqs) - line))
    assert departure <= np.max(np.abs(_gain_db(first, FS, freqs) - line)) + 1e-9


@pytest.mark.parametrize("fs", [32000.0, 48000.0, 192000.0])
def test_the_design_is_scored_on_the_whole_sum_over_its_coefficients(
    fs: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gain that scores each design is the sum over every coefficient.

    Taken in blocks of about the square root of the length, and in parts of a
    few frequencies at a time, it agrees with the sum taken whole within
    1e-9 dB (2e-13 dB measured against a sum in extended precision).
    """
    ear_filter = mgt._ear_filter(fs, "free")
    freqs = np.concatenate([np.linspace(20.0, 100.0, 41), [1000.0, 7099.3]])
    whole = _gain_db(ear_filter, fs, freqs)
    np.testing.assert_allclose(
        mgt._gain_db(ear_filter, freqs, fs), whole, atol=1e-9, rtol=0
    )
    monkeypatch.setattr(mgt, "_HELD_PART_VALUES", 1000)
    np.testing.assert_allclose(
        mgt._gain_db(ear_filter, freqs, fs), whole, atol=1e-9, rtol=0
    )


def test_many_rows_of_a_transfer_function_do_not_hold_the_filter_per_row() -> None:
    """Rows below 100 Hz cost memory by the part, not by the row times the taps.

    4000 rows from 20 to 100 Hz at 32 kHz: one exponential per row and
    coefficient would hold 4000 x 4097 complex values, 262 MB, at once (the
    design peaked at 569 MB so).  Taken in parts it peaks under 64 MB (17 MB
    measured).
    """
    rows = np.column_stack([np.linspace(20.0, 100.0, 4000), np.zeros(4000)])
    started = not tracemalloc.is_tracing()
    if started:
        tracemalloc.start()
    tracemalloc.reset_peak()
    base = tracemalloc.get_traced_memory()[0]
    try:
        mgt._ear_filter(FS, "eardrum", rows)
        peak = tracemalloc.get_traced_memory()[1] - base
    finally:
        if started:
            tracemalloc.stop()
    assert peak < 64e6


def test_a_low_tone_is_as_loud_in_the_free_field_as_at_the_eardrum() -> None:
    """Table 1 gives the outer ear 0 dB up to 100 Hz, so the field is immaterial.

    Adding the response to the lines of the spectrum broke it: the 64 ms window
    spreads a 50 Hz tone over lines the outer ear does amplify, and the tone
    read 5.73 sone in the free field and 5.28 at the eardrum.
    """
    tone = _ramped(50.0, 90.0)
    free = psychoacoustics.loudness_moore_glasberg_time(tone, FS)
    eardrum = psychoacoustics.loudness_moore_glasberg_time(tone, FS, field="eardrum")
    assert free.n_max == pytest.approx(eardrum.n_max, rel=2e-4)


def test_a_steady_tone_of_40_db_at_1_khz_is_one_sone_at_every_rate() -> None:
    """The anchor of clause 7.3, without the click of an abrupt end."""
    for fs in (32000.0, 44100.0, 48000.0):
        result = psychoacoustics.loudness_moore_glasberg_time(
            _ramped(1000.0, 40.0, 1.3, fs), fs
        )
        assert result.n_max == pytest.approx(1.0, abs=4e-4)


def test_silence_after_a_sound_changes_nothing_before_it() -> None:
    """The response of the ear outlasts the sound and is not cut with it.

    Cut there, the last frames of a short low sound showed a step: 100 ms of
    63 Hz read 6 % too soft, and louder once silence was added to the file.
    """
    sound = _tone(63.0, 80.0, 0.1)
    alone = psychoacoustics.loudness_moore_glasberg_time(sound, FS)
    followed = psychoacoustics.loudness_moore_glasberg_time(
        np.concatenate([sound, np.zeros(3200)]), FS
    )
    frames = alone.times.size
    np.testing.assert_allclose(
        alone.short_term_loudness, followed.short_term_loudness[:frames], rtol=1e-9
    )


@pytest.mark.parametrize(("frequency", "level", "sone"), ISO532_3_PROGRAM_LOW_TONES)
def test_a_low_tone_follows_the_published_program(
    frequency: float, level: float, sone: float
) -> None:
    """Low tones against the program ISO publishes with the standard.

    With the response added to the lines of the spectrum the 50 Hz tone read
    22 % too loud, more than the 2.8 phon of clause 8.
    """
    result = psychoacoustics.loudness_moore_glasberg_time(_ramped(frequency, level), FS)
    assert result.n_max == pytest.approx(sone, rel=3e-3)


@pytest.mark.parametrize(
    ("frequency", "level", "sone"), ISO532_3_PROGRAM_TONES_BELOW_50_HZ
)
def test_a_tone_below_50_hz_follows_the_published_program(
    frequency: float, level: float, sone: float
) -> None:
    """Below 50 Hz too, now that the filter holds the rows of Table 1 there.

    Designed once on the straight lines between the rows, the filter missed
    the 25 Hz row by 0.27 dB, and the tone read 3.7 % below the program; held
    at the rows it reads 0.31 % below it, 31.5 Hz 0.05 % below and 40 Hz
    0.15 % above.
    """
    result = psychoacoustics.loudness_moore_glasberg_time(_ramped(frequency, level), FS)
    assert result.n_max == pytest.approx(sone, rel=5e-3)


@pytest.mark.parametrize(("frequency", "level", "sone"), ISO532_3_PROGRAM_TONES_AT_ROWS)
def test_a_tone_at_a_row_of_table_1_follows_the_published_program(
    frequency: float, level: float, sone: float
) -> None:
    """At the rows of Table 1 the library and the program read one response.

    What is left, up to +0.47 % from 4 kHz up, is three choices of the text
    the program reads otherwise: the level of the lines of each window
    (clause 7.3: one calibration for every window, where the program divides
    each by its nominal length; about 0.33 points), the side of the filter X
    is formed on (clause 7.4; up to 0.10 points) and the constant C of
    Formula (7), printed as 0.063 (0.045 points).
    """
    result = psychoacoustics.loudness_moore_glasberg_time(_ramped(frequency, level), FS)
    assert result.n_max == pytest.approx(sone, rel=6e-3)


# Library over program, minus one, for the tones of
# ISO532_3_PROGRAM_TONES_BETWEEN_ROWS in their order: the library's own figures,
# pinned so that the distance cannot drift unseen.
_BETWEEN_ROWS_DISTANCE = (
    *(-0.01400, 0.01588, -0.01866, -0.01809, 0.05365, 0.01914, -0.01507),
    *(-0.08600, 0.09528, 0.04715, 0.06629, 0.04972, 0.03713, 0.02391),
)


@pytest.mark.parametrize(
    ("tone", "distance"),
    list(zip(ISO532_3_PROGRAM_TONES_BETWEEN_ROWS, _BETWEEN_ROWS_DISTANCE, strict=True)),
)
def test_between_the_rows_of_table_1_the_program_reads_otherwise(
    tone: tuple[float, float, str, float], distance: float
) -> None:
    """The known distance to the program between the rows of Table 1.

    ISO 532-3 gives no rule for Table 1 between its rows.  The library reads
    it as ISO 532-2:2017, 7.2.6 does, linearly in decibels over linear
    frequency; the program published with the standard reads a cubic spline
    over the logarithm of frequency.  That reading is the whole of the
    distance: with the program's filter in the library these tones come
    within 0.8 % of it.  Each ratio is pinned within 0.2 %.
    """
    frequency, level, field, sone = tone
    result = psychoacoustics.loudness_moore_glasberg_time(
        _ramped(frequency, level), FS, field=field
    )
    assert result.n_max / sone - 1.0 == pytest.approx(distance, abs=2e-3)


def _one_khz_tone_level(level: float) -> float:
    """Loudness level of a 1 kHz tone of 2 s, binaural in a free field."""
    result = psychoacoustics.loudness_moore_glasberg_time(
        _ramped(1000.0, level, 2.0), FS
    )
    return result.loudness_level_max


@pytest.mark.parametrize(
    "level", [20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
)
def test_a_1_khz_tone_reads_its_own_level_at_a_row_of_table_5(level: float) -> None:
    """Clause 7.10: the level of a 1 kHz tone is its loudness level.

    A tone of at least 2 s, binaural in a free field (the clause), with rise
    and fall times of 100 ms (Table 5 was computed so), reads its own level
    at the rows from 20 to 100 phon within 0.05 phon (0.034 measured).
    """
    assert _one_khz_tone_level(level) == pytest.approx(level, abs=0.05)


@pytest.mark.parametrize("level", [6.6, 8.7, 11.9, 17.5, 23.1, 32.4, 42.5, 82.3])
def test_a_1_khz_tone_reads_its_own_level_between_the_rows_of_table_5(
    level: float,
) -> None:
    """Clause 7.10 between the rows of Table 5, which prints no rule there.

    Read with a monotone cubic in phon over lg N, the tone reads its own level
    within 0.12 phon from 5 dB to 120 dB (0.090 measured, at 11.9 dB).  A
    straight line between the rows missed it by up to 0.23 phon there.
    """
    assert _one_khz_tone_level(level) == pytest.approx(level, abs=0.12)


@pytest.mark.parametrize(("sone", "phon"), [(400.0, 120.0), (1e-5, 0.0)])
def test_the_loudness_level_is_held_at_the_ends_of_table_5(
    sone: float, phon: float
) -> None:
    """Beyond its first and last rows Table 5 is held, not extended.

    400 sone, past the 306 sone of the last row, reads 120 phon, and 1e-5 sone,
    below the 0.001 sone of the first, 0 phon.  The cubic carried on past the
    ends would read 123.3 phon and -18.0 phon.
    """
    assert mgt._loudness_level(sone) == pytest.approx(phon, abs=1e-9)


def test_the_last_frame_is_a_millisecond_before_the_end() -> None:
    """A signal of 10 s at 32 kHz has 10 000 frames, the last at 9.999 s.

    Clause 7.3 says nothing of the edges.  The program published with the
    standard adds a frame centred on the end of the signal, 10 001 for 10 s,
    which on a tone cut at full level holds the click of the cut: test signal
    3 of Annex B reads 0.13 % louder in it.  The library does not.
    """
    centres = mgt._frame_centres(320_000, FS)
    assert centres.size == 10_000
    assert centres[-1] / FS == pytest.approx(9.999, abs=1e-12)
    result = psychoacoustics.loudness_moore_glasberg_time(_tone(1000.0, 60.0, 0.25), FS)
    assert result.times.size == 250
    assert result.times[-1] == pytest.approx(0.249, abs=1e-12)


# --------------------------------------------------------------------------
# Annex C.3 - multi-tone complexes (pure tones, fully reproducible)
# --------------------------------------------------------------------------

_C3_CASES = [
    # component frequencies, level per tone, printed sone, printed phon
    ([1500.0, 1600.0, 1700.0], 60.0, 6.36, 66.7),
    ([1000.0, 1600.0, 2400.0], 60.0, 12.8, 77.3),
    ([float(f) for f in range(100, 1001, 100)], 30.0, 1.88, 48.5),
]


@pytest.mark.parametrize(("freqs", "level", "sone", "phon"), _C3_CASES)
def test_annex_c3_multi_tone(
    freqs: list, level: float, sone: float, phon: float
) -> None:
    """Annex C.3 multi-tone complexes reproduce the printed peak LTL.

    Computed values sit within 0.6 % (sone) and 0.1 phon of the print, well
    inside the 2.8 phon expanded uncertainty.
    """
    x = np.sum([_tone(f, level) for f in freqs], axis=0)
    res = psychoacoustics.loudness_moore_glasberg_time(x, FS)
    assert res.n_max == pytest.approx(sone, rel=0.01)
    assert res.loudness_level_max == pytest.approx(phon, abs=0.1)


# --------------------------------------------------------------------------
# Cross-checks against the ISO 532-2 stationary result
# --------------------------------------------------------------------------


def test_steady_matches_iso532_2_stationary() -> None:
    """A long steady tone converges to the ISO 532-2 stationary loudness."""
    stationary = psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    res = psychoacoustics.loudness_moore_glasberg_time(_tone(1000.0, 60.0), FS)
    # Both models share the excitation/specific-loudness machinery (different
    # calibration constants); agree well within the standard's uncertainty.
    assert res.n_max == pytest.approx(stationary.loudness, rel=0.05)


# --------------------------------------------------------------------------
# Temporal behaviour (clauses 7.6, 7.9)
# --------------------------------------------------------------------------


def test_steady_tone_gives_flat_trace() -> None:
    """A steady tone gives an essentially flat long-term-loudness trace."""
    res = psychoacoustics.loudness_moore_glasberg_time(
        _tone(1000.0, 50.0, duration=1.5), FS
    )
    steady = res.long_term_loudness[res.times > 0.8]
    assert steady.std() < 0.02
    assert res.long_term_loudness[-1] == pytest.approx(res.n_max, rel=1e-3)


def test_short_term_reacts_faster_than_long_term() -> None:
    """Short-term loudness rises faster and peaks higher than long-term."""
    res = psychoacoustics.loudness_moore_glasberg_time(_tone(1000.0, 60.0), FS)
    stl, ltl, time = (
        res.short_term_loudness,
        res.long_term_loudness,
        res.times,
    )
    half = 0.5 * ltl[-1]
    t_stl = time[np.argmax(stl >= half)]
    t_ltl = time[np.argmax(ltl >= half)]
    assert t_stl < t_ltl  # short-term attack is faster
    assert stl.max() > ltl.max()  # short-term is more responsive


def test_release_is_slower_than_attack() -> None:
    """After a burst offset the short-term loudness decays far faster than LTL.

    Release time constants (~30 ms STL, ~750 ms LTL) exceed the attack ones,
    and the long-term averager is deliberately sluggish (clause 7.9).
    """
    burst = np.concatenate([_tone(1000.0, 60.0, duration=0.3), np.zeros(int(0.7 * FS))])
    res = psychoacoustics.loudness_moore_glasberg_time(burst, FS)
    stl, ltl, time = (
        res.short_term_loudness,
        res.long_term_loudness,
        res.times,
    )
    offset = int(np.argmin(np.abs(time - 0.3)))

    def half_decay(trace: np.ndarray) -> float:
        v0 = trace[offset]
        j = int(np.argmax(trace[offset:] <= 0.5 * v0))
        return float(time[offset + j] - time[offset]) if j > 0 else np.inf

    assert half_decay(stl) < half_decay(ltl)
    assert half_decay(ltl) > 0.2  # long-term release is sluggish


def test_silence_is_zero() -> None:
    """Silence yields a zero loudness trace and zero peak."""
    res = psychoacoustics.loudness_moore_glasberg_time(np.zeros(int(0.3 * FS)), FS)
    assert res.n_max == 0.0
    assert np.all(res.short_term_loudness == 0.0)
    assert np.all(res.long_term_loudness == 0.0)
    assert res.loudness_level_max == 0.0


def test_louder_tone_is_louder() -> None:
    """Peak long-term loudness increases monotonically with level.

    0.7 s segments: monotonicity in level is duration-independent once the
    long-term averager has settled (attack ~100 ms).
    """
    values = [
        psychoacoustics.loudness_moore_glasberg_time(
            _tone(1000.0, lvl, duration=0.7), FS
        ).n_max
        for lvl in (30.0, 50.0, 70.0)
    ]
    assert values[0] < values[1] < values[2]


# --------------------------------------------------------------------------
# Result plumbing, percentiles and validation
# --------------------------------------------------------------------------


def test_result_fields_and_percentiles() -> None:
    """The result exposes consistent traces, percentiles and metadata."""
    res = psychoacoustics.loudness_moore_glasberg_time(
        _tone(1000.0, 60.0), FS, percentiles=(5.0, 50.0, 95.0)
    )
    assert isinstance(res, psychoacoustics.MooreGlasbergTimeVaryingLoudness)
    n = res.times.size
    assert res.short_term_loudness.shape == (n,)
    assert res.long_term_loudness.shape == (n,)
    assert res.short_term_loudness_level.shape == (n,)
    assert res.long_term_loudness_level.shape == (n,)
    assert set(res.percentiles) == {5.0, 50.0, 95.0}
    # Higher exceedance fraction -> lower level.
    assert res.percentiles[5.0] >= res.percentiles[50.0] >= res.percentiles[95.0]
    assert res.n_max >= res.percentiles[5.0]
    assert res.field == "free"
    assert res.presentation == "binaural"


def test_diotic_equals_binaural_and_exceeds_monaural() -> None:
    """Binaural (diotic) loudness exceeds the single-ear monaural loudness.

    0.7 s: the binaural-vs-monaural gain is a spectral property, not a
    duration effect.
    """
    tone = _tone(1000.0, 60.0, duration=0.7)
    binaural = psychoacoustics.loudness_moore_glasberg_time(
        tone, FS, presentation="binaural"
    )
    monaural = psychoacoustics.loudness_moore_glasberg_time(
        tone, FS, field="eardrum", presentation="monaural"
    )
    assert binaural.n_max > monaural.n_max


def test_stereo_input_accepted() -> None:
    """A two-channel (n, 2) signal is accepted as the two ear signals.

    0.7 s: the (n, 2)-input/diotic equivalence is exact at any length.
    """
    tone = _tone(1000.0, 60.0, duration=0.7)
    stereo = np.column_stack([tone, tone])
    res = psychoacoustics.loudness_moore_glasberg_time(stereo, FS)
    mono = psychoacoustics.loudness_moore_glasberg_time(tone, FS)
    # Identical channels == diotic presentation.
    assert res.n_max == pytest.approx(mono.n_max, rel=1e-6)


def _sum_then_agc(stl: np.ndarray) -> np.ndarray:
    """The old (non-conformant) sum-then-AGC long-term loudness of a trace.

    Runs the clause-7.9 attack/release averager on the *binaural sum* of the
    short-term loudness.  For dichotic input this differs from the standard's
    per-ear-then-sum result because the averager is nonlinear.
    """
    ltl = np.zeros_like(stl)
    state = 0.0
    for k, s in enumerate(stl):
        if s > state:
            state = _ALPHA_AL * s + (1.0 - _ALPHA_AL) * state
        else:
            state = _ALPHA_RL * s + (1.0 - _ALPHA_RL) * state
        ltl[k] = state
    return ltl


def test_dichotic_ltl_is_per_ear_then_summed() -> None:
    """Clause 7.9: long-term loudness is smoothed per ear, then summed.

    For a dichotic transient (a different envelope at each ear) the conformant
    per-ear-then-sum long-term loudness must differ from smoothing the binaural
    sum (the old behaviour); for a diotic input the two are provably identical.
    """
    # Halved (0.5 s) dichotic transient: the per-ear-vs-summed AGC difference
    # is ~1.16 sone here, > 10x the 0.1 threshold, so the shorter signal keeps
    # the same discriminating power at half the cost.
    left = np.concatenate([_tone(1000.0, 75.0, 0.15), np.zeros(int(0.35 * FS))])
    right = np.concatenate(
        [np.zeros(int(0.15 * FS)), _tone(1000.0, 55.0, 0.2), np.zeros(int(0.15 * FS))]
    )
    n = min(left.size, right.size)
    res = psychoacoustics.loudness_moore_glasberg_time(
        np.column_stack([left[:n], right[:n]]), FS
    )
    old = _sum_then_agc(res.short_term_loudness)
    # (a) The fix changes the dichotic result substantially.
    assert np.max(np.abs(res.long_term_loudness - old)) > 0.1

    # (b) A diotic input is byte-identical to the old sum-then-AGC (regression);
    # the identity is algebraic, so 0.7 s is as strong as any length.
    tone = _tone(1000.0, 60.0, duration=0.7)
    diotic = psychoacoustics.loudness_moore_glasberg_time(
        np.column_stack([tone, tone]), FS
    )
    assert np.array_equal(
        diotic.long_term_loudness, _sum_then_agc(diotic.short_term_loudness)
    )


def test_anchor_oracle_is_byte_identical() -> None:
    """Regression pin: the diotic 1 kHz / 40 dB anchor is unchanged by the fix.

    The dichotic-path fix must leave every diotic/monaural oracle bit-for-bit
    identical; this pins the definitional anchor to full float precision.

    NOTE: the pinned number is this implementation's own output, NOT a
    conformance oracle from the standard (those are the Annex C values
    asserted elsewhere in this file). It only detects unintended numerical
    drift; update it deliberately when the chain legitimately changes.
    """
    res = psychoacoustics.loudness_moore_glasberg_time(_tone(1000.0, 40.0), FS)
    assert res.n_max == pytest.approx(1.0008764123351375, abs=1e-12)
    assert res.loudness_level_max == pytest.approx(40.01112550326736, abs=1e-9)


def test_low_freq_band_not_truncated_across_sample_rates() -> None:
    """The 64 ms (20-80 Hz) window must not be truncated at 44.1/48 kHz.

    At 44.1/48 kHz the 64 ms segment is 2822/3072 samples, longer than the
    2048 points of the standard's 32 kHz FFT.  A 2048-point transform there
    truncates the Hann window tail while its ``sum_w2`` still normalises the
    full window, so the lowest band under-reads by ~0.75 dB.  With a transform
    as long as the segment the recovered level is that of the 32 kHz case.
    """
    import importlib

    _mgt_mod = importlib.import_module(
        "phonometry.psychoacoustics.loudness.moore_glasberg_time"
    )

    def _band_level(fs: float) -> float:
        p_rms = 2e-5 * 10.0 ** (60.0 / 20.0)
        t = np.arange(round(1.0 * fs)) / fs
        sig = np.sqrt(2.0) * p_rms * np.sin(2.0 * np.pi * 50.0 * t)
        comp_f, plans = _mgt_mod._spectral_plan(fs)
        levels = _mgt_mod._frame_levels(sig, sig.size // 2, plans, comp_f.size)
        band = (comp_f >= 20.0) & (comp_f < 80.0)
        return float(10.0 * np.log10(np.sum(10.0 ** (levels[band] / 10.0))))

    ref = _band_level(32000.0)  # exact 2048-sample window, no zero-pad/truncate
    for fs in (44100.0, 48000.0):
        assert _band_level(fs) == pytest.approx(ref, abs=0.05)


def test_invalid_inputs_raise() -> None:
    """Invalid field, presentation, sampling rate and signal raise ValueError."""
    tone = _tone(1000.0, 40.0, duration=0.1)
    with pytest.raises(ValueError, match="'field' must be one of"):
        psychoacoustics.loudness_moore_glasberg_time(tone, FS, field="bogus")
    with pytest.raises(ValueError, match="'presentation' must be one of"):
        psychoacoustics.loudness_moore_glasberg_time(tone, FS, presentation="bogus")
    with pytest.raises(ValueError, match="'fs' must be a positive sampling rate"):
        psychoacoustics.loudness_moore_glasberg_time(tone, -1.0)
    empty = np.array([])
    with pytest.raises(ValueError, match="^'x' must not be empty"):
        psychoacoustics.loudness_moore_glasberg_time(empty, FS)
    with_nan = np.array([1.0, np.nan, 2.0])
    with pytest.raises(ValueError, match="^'x' must contain only finite samples"):
        psychoacoustics.loudness_moore_glasberg_time(with_nan, FS)


def test_level_curve_off_the_frame_axis_is_refused(mg_tone: MgTone) -> None:
    """A phon curve that has lost a frame is refused at construction.

    Neither loudness-level curve is drawn by the chart (it plots the two sone
    traces) or read anywhere else in the library, so one of another length is
    caught by nothing downstream: every index of it then reports the level of
    a different instant.  Construction is the only place that can say so, and
    the message must name the curve that is short, not merely the result type.
    """
    res = mg_tone(1000.0, 40.0)
    long_term = res.long_term_loudness_level[:-1]
    with pytest.raises(
        ValueError, match=rf"'long_term_loudness_level' \({long_term.size}\)"
    ):
        dataclasses.replace(res, long_term_loudness_level=long_term)
    short_term = res.short_term_loudness_level[:-1]
    with pytest.raises(
        ValueError, match=rf"'short_term_loudness_level' \({short_term.size}\)"
    ):
        dataclasses.replace(res, short_term_loudness_level=short_term)


def test_n_max_that_contradicts_its_trace_is_refused(mg_tone: MgTone) -> None:
    """A peak the long-term trace never reaches is refused at construction.

    ``n_max`` is the maximum of the long-term loudness (clause 7.9) and the
    chart takes it on trust: it prints it in the title and rules a dashed line
    across the axes at it.  Before this guard a peak of 12 sone stapled onto a
    trace that peaks at 1.000 drew that line at 12, stretched the y-axis to
    reach it, and flattened the trace it claimed to summarise against the
    bottom of the plot.
    """
    res = mg_tone(1000.0, 40.0)
    with pytest.raises(
        ValueError, match="'n_max' must be the maximum of 'long_term_loudness'"
    ):
        dataclasses.replace(res, n_max=12.0, loudness_level_max=76.5)


def test_n_max_left_behind_by_a_cropped_trace_is_refused(mg_tone: MgTone) -> None:
    """Cropping every trace consistently still has to restate the peak.

    The frame-axis guard passes a crop that keeps all five columns the same
    length, so nothing else notices that the window no longer contains the
    instant the stored peak was taken at.
    """
    res = mg_tone(1000.0, 40.0)
    head = slice(0, 50)  # the attack, well below the settled peak
    cropped: dict[str, Any] = {
        "times": res.times[head],
        "short_term_loudness": res.short_term_loudness[head],
        "long_term_loudness": res.long_term_loudness[head],
        "short_term_loudness_level": res.short_term_loudness_level[head],
        "long_term_loudness_level": res.long_term_loudness_level[head],
    }
    with pytest.raises(
        ValueError, match="'n_max' must be the maximum of 'long_term_loudness'"
    ):
        dataclasses.replace(res, **cropped)


def test_loudness_level_max_must_be_n_max_through_table_5(mg_tone: MgTone) -> None:
    """The phon headline has to be the sone headline, not a second opinion.

    ``loudness_level_max`` is ``n_max`` read through Table 5 and nothing else
    (clause 9 f) and h) ask for the pair), so a phon value that belongs to a
    different loudness is caught here or nowhere: the chart prints the two side
    by side in one title without ever comparing them.
    """
    res = mg_tone(1000.0, 40.0)
    with pytest.raises(
        ValueError, match="'loudness_level_max' must be 'n_max' through the Table 5"
    ):
        dataclasses.replace(res, loudness_level_max=res.loudness_level_max + 5.0)


@pytest.mark.parametrize(
    ("fill", "n_max", "phon"),
    [
        (np.inf, np.inf, 120.0),
        (-np.inf, -np.inf, 0.0),
        (-5.0, -5.0, 0.0),
        (np.nan, np.nan, 0.0),
    ],
    ids=["+inf", "-inf", "negative", "nan"],
)
def test_n_max_that_is_not_a_loudness_is_refused(
    mg_tone: MgTone, fill: float, n_max: float, phon: float
) -> None:
    """A peak that is no loudness at all is refused before any restatement.

    Restatement alone cannot catch these: a trace filled with the value
    restates it as its own maximum, and ``_loudness_level`` reads flat off
    both ends of Table 5, so ``inf`` sone maps to 120 phon and every negative
    sone maps to 0 phon.  The first three triples below therefore agreed with
    themselves and were admitted before this pin, titling the chart
    ``N = inf sone (120.0 phon)`` over a trace with no finite peak to draw.
    NaN went the other way - it compares equal to nothing, so the maximum
    comparison already refused it, but for the wrong reason.
    """
    res = mg_tone(1000.0, 40.0)
    trace = np.full(res.long_term_loudness.size, fill, dtype=np.float64)
    with pytest.raises(ValueError, match="'n_max' must be a finite, non-negative peak"):
        dataclasses.replace(
            res, long_term_loudness=trace, n_max=n_max, loudness_level_max=phon
        )


def test_producer_pair_survives_and_an_empty_trace_peaks_at_zero(
    mg_tone: MgTone,
) -> None:
    """The guard admits what the producer builds, and the empty trace it never does.

    The producer never emits an empty trace - an empty signal is refused
    outright and one sample still yields one frame - so the zero the peak
    falls back to on an empty column is reachable only by a caller assembling
    the result by hand.  It is pinned here so that fallback keeps stating
    zero instead of raising on the maximum of nothing.
    """
    res = mg_tone(1000.0, 40.0)
    assert res.n_max == pytest.approx(float(res.long_term_loudness.max()))
    empty = np.empty(0, dtype=np.float64)
    blank = dataclasses.replace(
        res,
        times=empty,
        short_term_loudness=empty,
        long_term_loudness=empty,
        short_term_loudness_level=empty,
        long_term_loudness_level=empty,
        n_max=0.0,
        loudness_level_max=0.0,
        percentiles={},
    )
    assert blank.n_max == 0.0


def test_plot_smoke() -> None:
    """The lazy .plot() renders without error when matplotlib is present."""
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    res = psychoacoustics.loudness_moore_glasberg_time(
        _tone(1000.0, 60.0, duration=0.4), FS
    )
    ax = res.plot()
    assert ax.get_ylabel() == "Loudness [sone]"


def test_three_channel_input_is_rejected() -> None:
    # Mono and two-channel are supported; anything higher-dimensional used to
    # be silently flattened and must be rejected.
    import numpy as np
    import pytest

    from phonometry.psychoacoustics import loudness_moore_glasberg_time

    cube = np.zeros((2, 2, 2400))
    with pytest.raises(
        ValueError, match="^'x' must be a 1-D time series, or a recording of two"
    ):
        loudness_moore_glasberg_time(cube, 32000.0)
