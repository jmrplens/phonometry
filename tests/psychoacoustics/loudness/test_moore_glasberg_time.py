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
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest
from reference_data import ISO532_3_PROGRAM_LOW_TONES

from phonometry import psychoacoustics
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


@pytest.mark.parametrize("fs", [32000.0, 44100.0, 48000.0])
@pytest.mark.parametrize("field", ["free", "diffuse", "eardrum"])
def test_the_ear_filter_has_the_response_of_table_1(field: str, fs: float) -> None:
    """The filter reads Table 1 back at its own frequencies, at every rate.

    Its 128 ms, the standard's 4097 coefficients at 32 kHz, resolve the steep
    fall of the middle ear below 63 Hz to a few tenths of a decibel.
    """
    import importlib

    module = importlib.import_module(
        "phonometry.psychoacoustics.loudness.moore_glasberg_time"
    )
    freqs = np.array([20, 25, 31.5, 40, 50, 63, 100, 250, 1000, 2500, 6300, 15000.0])
    outer = {
        "free": [0, 0, 0, 0, 0, 0, 0, 0.9, 2.6, 16.8, 6.4, -2.0],
        "diffuse": [0, 0, 0, 0, 0, 0, 0, 0.5, 3.8, 14.9, 8.7, 2.6],
        "eardrum": [0.0] * 12,
    }[field]
    middle = [-39.6, -32.0, -25.85, -21.4, -18.5, -15.9, -12.4, -7.4, -2.6, -10.4]
    middle += [-10.2, -23.8]
    ear_filter = module._ear_filter(fs, field)
    assert ear_filter.size / fs == pytest.approx(4097 / 32000, abs=2.0 / fs)
    turns = np.exp(-2j * np.pi * np.outer(freqs, np.arange(ear_filter.size)) / fs)
    response = 20.0 * np.log10(np.abs(turns @ ear_filter))
    error = np.abs(response - (np.array(outer) + middle))
    assert np.all(error[freqs < 63.0] < 0.4)
    assert np.all(error[freqs >= 63.0] < 0.06)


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
    assert res.n_max == pytest.approx(1.0008765414591754, abs=1e-12)
    assert res.loudness_level_max == pytest.approx(40.01157601962117, abs=1e-9)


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
