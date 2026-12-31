#  Copyright (c) 2026. Jose Manuel Requena Plens
"""A constant offset of the background, taken off a record that ends in it.

A microphone or an interface can add a constant offset to every sample. The
time-reversal technique (ISO 3382-2:2008, 7.3 NOTE) starts its filter from
rest on the last sample of the record, where that offset is a step, and the
response of the band filter to the step stands over the background the
backward integral of ISO 3382-1:2009, 5.3.3 reads from the last tenth.

The standards print no example of this, and the anchor is an invariance: a
record that ends in its background reads the same with an offset as without
it, the background noise of both drawn alike. Where a test compares two runs
of the library, that is the claim. A record that ends in sound, or holds no
background before its sound, says nothing of an offset and is read as it was
given; an offset on a record with no background before its sound is not told
from that sound, and it stays.
"""

from __future__ import annotations

import itertools
import math
import warnings
from typing import Any

import numpy as np
import pytest
from signal_contract import assert_same

from phonometry import room
from phonometry.room import _decay

FS = 48000
#: Samples of background before the direct sound: 50 ms.
PRE = 2400
#: A decay of one second, the reverberation time of every response here.
T60 = 1.0

#: (limits, fraction, decay_filtering) of each analysis: one-third octaves
#: from 50 Hz with both filterings, and the broadband response.
ANALYSES = [
    ((50.0, 5000.0), 3, "time_reversed"),
    ((50.0, 5000.0), 3, "forward"),
    (None, 1, "time_reversed"),
]
ANALYSIS_IDS = ["thirds reversed", "thirds forward", "broadband"]

FIELDS = (
    "edt",
    "t20",
    "t30",
    "c50",
    "c80",
    "d50",
    "ts",
    "dynamic_range",
    "truncation_level",
)
FLAGS = ("edt_valid", "t20_valid", "t30_valid")


def response(*, seconds: float = 2.5, seed: int = 1) -> tuple[np.ndarray, float]:
    """A direct sound, 10 ms of exact zeros and a diffuse tail falling 60 dB in 1 s.

    The tail is Gaussian noise holding four times the energy of the direct
    sound (a direct-to-reverberant ratio of -6 dB).

    :return: The response, with exact zeros before its direct sound, and the
        power of the first sample of its tail.
    """
    n = round(seconds * FS)
    x = np.zeros(n)
    x[PRE] = 1.0
    gap = PRE + round(0.010 * FS)
    rate = 3.0 * math.log(10.0) / T60
    power = 10.0**0.6 * (1.0 - math.exp(-2.0 * rate / FS))
    t = np.arange(n - gap) / FS
    noise = np.random.default_rng(seed).standard_normal(t.size)
    x[gap:] = math.sqrt(power) * noise * np.exp(-rate * t)
    return x, power


def with_background(x: np.ndarray, power: float, seed: int = 99) -> np.ndarray:
    """``x`` with white noise of ``power`` through all of it."""
    return x + math.sqrt(power) * np.random.default_rng(seed).standard_normal(x.size)


def analysed(x: np.ndarray, analysis: tuple[Any, ...]) -> tuple[Any, list[str]]:
    """``room_parameters`` of a record, with the advisories it gave."""
    limits, fraction, decay_filtering = analysis
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            x, FS, limits=limits, fraction=fraction, decay_filtering=decay_filtering
        )
    advisories = [str(item.message) for item in caught]
    return result, advisories


def background_offset(x: np.ndarray) -> float:
    """The offset the analysis takes from a record, its onset found as it finds it."""
    onset = _decay.broadband_onset(x, FS)
    return _decay.background_offset(_decay.GivenRecord(x, FS, onset))


# ---------------------------------------------------------------------------
# A record that ends in its background
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("analysis", ANALYSES, ids=ANALYSIS_IDS)
@pytest.mark.parametrize("offset_db", [40.0, 60.0])
@pytest.mark.parametrize("noise_db", [80.0, None], ids=["noise 80 dB down", "no noise"])
def test_an_offset_of_the_background_changes_no_parameter(
    analysis: tuple[Any, ...], offset_db: float, noise_db: float | None
) -> None:
    """Every parameter, flag and advisory is that of the record without the offset.

    The offset stands 40 dB or 60 dB under the peak, and the record ends in
    its background: white noise 80 dB under the peak, or the offset alone.
    Measured: the two records agree to 1e-13 dB in C80 and 1e-14 in the
    relative decay times with the noise, and to 3e-8 dB and 6e-10 without
    it, where the dynamic range of 125 dB to 150 dB that rounding leaves
    agrees to 3e-6 of itself. With the offset 40 dB down and left in, the
    reversed filter's response to the step at the last sample stands over
    the noise of the last tenth: the 100 Hz one-third octave read Ts 0.158 s
    where the record without the offset reads 0.033 s, and T20 was NaN in
    11 of the 21 bands; the broadband response read no EDT (16.1 s, flagged
    valid, in 4.1.0), where it reads 1.00 s.
    """
    clean, _ = response()
    if noise_db is not None:
        clean = with_background(clean, 10.0 ** (-noise_db / 10.0))
    offset = 10.0 ** (-offset_db / 20.0)
    reference, reference_advisories = analysed(clean, analysis)
    result, advisories = analysed(clean + offset, analysis)
    assert background_offset(clean + offset) == pytest.approx(offset, rel=0.01)
    for name in FIELDS:
        np.testing.assert_allclose(
            np.atleast_1d(getattr(result, name)),
            np.atleast_1d(getattr(reference, name)),
            rtol=1e-5,
            atol=1e-6,
            err_msg=name,
        )
    for name in FLAGS:
        np.testing.assert_array_equal(
            getattr(result, name), getattr(reference, name), err_msg=name
        )
    assert advisories == reference_advisories


def test_an_offset_leaves_the_broadband_decay_its_own() -> None:
    """The broadband response with an offset reads the decay it holds.

    The decay falls 60 dB in 1 s; with an offset 40 dB under the peak and
    noise 80 dB under it, EDT reads 1.003 s, flagged valid, where the step
    at the end of the record once made it 16.1 s. The centre time is that
    of a direct sound of energy 1 at t = 0 and a tail of energy 4 from
    10 ms on, whose own centre lies T / (6 ln 10) after its start:
    Ts = 0.8 (0.010 s + 0.0724 s) = 0.0659 s, where the step made it
    0.882 s.
    """
    clean, _ = response()
    noisy = with_background(clean, 1e-8)
    result, advisories = analysed(noisy + 0.01, (None, 1, "time_reversed"))
    assert float(result.edt[0]) == pytest.approx(T60, rel=0.01)
    assert bool(result.edt_valid[0])
    centre = 0.8 * (0.010 + T60 / (6.0 * math.log(10.0)))
    assert float(result.ts[0]) == pytest.approx(centre, abs=0.002)
    assert advisories == []


#: The step of a 16-bit record read as fractions of full scale.
STEP_16_BIT = 2.0**-15


@pytest.mark.parametrize("analysis", ANALYSES, ids=ANALYSIS_IDS)
@pytest.mark.parametrize("noise_steps", [0.45, 1.0])
def test_a_quantised_record_has_its_offset_taken_off(
    analysis: tuple[Any, ...], noise_steps: float
) -> None:
    """A 16-bit record with an offset of one step reads as the same record without it.

    The response, its direct sound 10 000 steps high, carries noise of 0.45
    or 1.0 step rms and an offset of one step, and every sample is rounded
    to the grid. Both records end at the last sample neither rounds to zero,
    since exact zeros at the end of a record are padding and are cut
    (:func:`~phonometry.room._decay.live_length`). Before the direct sound
    more than half of the samples sit on the offset, and the median of their
    squared distances to it is zero: the noise was read as zero, the end of
    the record was taken for sound and the offset stayed. At 0.45 step rms
    the broadband response read T20 1.4e-4 s short and its dynamic range
    6.7 dB apart, and the one-third octaves C80 0.11 dB apart. The noise of
    a background on a grid is now read no lower than one step of it, the
    offset taken is the one step the record carries, and every parameter
    agrees with the record without it to 4e-13.
    """
    clean, _ = response()
    noise = noise_steps * np.random.default_rng(100).standard_normal(clean.size)
    without = np.round(10_000.0 * clean + noise) * STEP_16_BIT
    record = np.round(10_000.0 * clean + noise + 1.0) * STEP_16_BIT
    held = np.flatnonzero(without * record)[-1] + 1
    without, record = without[:held], record[:held]
    before = record[: PRE - round(_decay.ONSET_GUARD_S * FS)]
    assert _decay._background_step(record, before) == STEP_16_BIT
    assert background_offset(record) == pytest.approx(STEP_16_BIT, rel=0.05)
    reference, reference_advisories = analysed(without, analysis)
    result, advisories = analysed(record, analysis)
    for name in FIELDS:
        np.testing.assert_allclose(
            np.atleast_1d(getattr(result, name)),
            np.atleast_1d(getattr(reference, name)),
            rtol=1e-9,
            atol=1e-9,
            err_msg=name,
        )
    for name in FLAGS:
        np.testing.assert_array_equal(
            getattr(result, name), getattr(reference, name), err_msg=name
        )
    assert advisories == reference_advisories


#: The grids of an 8-bit, a 16-bit and a 24-bit record read as fractions of
#: full scale, and ``None`` for a record of doubles on no grid.
GRIDS = {"8-bit": 2.0**-7, "16-bit": STEP_16_BIT, "24-bit": 2.0**-23, "float": None}


def quantised_decay(
    step: float | None,
    peak_steps: float,
    offset_steps: float,
    noise_steps: float,
    seed: int,
) -> np.ndarray:
    """A decay ``peak_steps`` high on a background, stored on a grid of ``step``.

    50 ms of background, then Gaussian noise falling 60 dB in 1 s from its
    peak, for 1.2 s; background noise of ``noise_steps`` rms and an offset
    of ``offset_steps`` run through all of it, and every sample is rounded
    to the grid, or left as it is when ``step`` is ``None`` (counted then
    in steps of a 16-bit record). The record is cut at its live length.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(round(1.2 * FS)) / FS
    decay = rng.standard_normal(t.size) * 10.0 ** (-3.0 * t / T60)
    decay *= peak_steps / np.max(np.abs(decay))
    x = np.concatenate([np.zeros(PRE), decay])
    x += noise_steps * rng.standard_normal(x.size) + offset_steps
    x = np.round(x) * step if step is not None else x * STEP_16_BIT
    return x[: _decay.live_length(x)]


@pytest.mark.parametrize("grid", list(GRIDS))
@pytest.mark.parametrize("peak_steps", [30.0, 60.0, 100.0])
def test_a_record_that_ends_in_its_background_has_the_mean_of_its_end_taken(
    grid: str, peak_steps: float
) -> None:
    """Every record that ends in its background loses the mean of its last tenth.

    Over 40 seeds, offsets of 0, 1, 2 and 10 steps and background noise of
    0.3 to 3 steps rms, every record of the sweep that ends within 10 dB of
    its background has the mean of its last tenth taken off, whatever grid
    it is stored on and however few steps its peak stands over the step.
    Where the noise is under about one step rms, more than half of the
    samples before the direct sound sit on the offset and the median of
    their squared distances to it is zero; the noise is then read as the
    step of the grid the background is on. Read from the whole record,
    which tells no grid when its peak stands less than 40 dB over its step,
    that step was zero on most of these records and the noise was read as
    zero: 1122 of the 4059 quantised records here that end in their
    background kept their offset, 14 of the 40 that are 100 steps high on
    each grid with an offset of one step and noise of 0.45 step rms. The
    records of doubles kept none. At least a third of the 800 records of
    each grid and peak end in their background; the others stand too close
    to it at their peak for their direct sound to be told from it.
    """
    step = GRIDS[grid]
    ended = 0
    kept = []
    for offset, noise, seed in itertools.product(
        (0.0, 1.0, 2.0, 10.0), (0.3, 0.45, 0.8, 1.0, 3.0), range(40)
    ):
        x = quantised_decay(step, peak_steps, offset, noise, seed)
        onset = _decay.broadband_onset(x, FS)
        record = _decay.GivenRecord(x, FS, onset)
        if not record.ends_in_its_background:
            continue
        ended += 1
        tail = x[-max(1, round(0.1 * x.size)) :]
        if _decay.background_offset(record) != float(np.mean(tail)):
            kept.append((offset, noise, seed))
    assert 3 * ended > 800
    assert kept == []


def test_a_decay_100_steps_high_reads_its_decay_with_its_offset_taken_off() -> None:
    """A 16-bit decay 100 steps high, with an offset of one step, reads its own T20.

    One record of the sweep above, seed 5 with noise of 0.45 step rms. With
    its noise read as zero it kept its offset, and its broadband response
    read T20 NaN and a dynamic range of 38.9 dB; with the offset taken off,
    it reads T20 0.996 s of the 1 s decay it holds and a dynamic range of
    45.7 dB.
    """
    x = quantised_decay(STEP_16_BIT, 100.0, 1.0, 0.45, 5)
    assert background_offset(x) == pytest.approx(STEP_16_BIT, rel=0.01)
    result, _ = analysed(x, (None, 1, "time_reversed"))
    assert float(result.t20[0]) == pytest.approx(T60, rel=0.01)
    assert float(result.dynamic_range[0]) == pytest.approx(45.7, abs=0.05)


# ---------------------------------------------------------------------------
# Records left as they were given
# ---------------------------------------------------------------------------


def short_record() -> np.ndarray:
    """The response cut 80 ms after its direct sound, noise 70 dB under its tail."""
    clean, power = response()
    noisy = with_background(clean, power * 10.0**-7.0)
    return noisy[: PRE + round(0.080 * FS)]


def test_a_record_that_ends_in_sound_keeps_its_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A record cut during its decay ends in sound, and nothing is taken off it.

    Its last tenth stands more than 10 dB over the noise before its direct
    sound, so the record does not end in its background and its offset is
    zero: the result is the one of a record read as given. Taking the mean
    of that last tenth off as if it were an offset leaves the 100 Hz
    one-third octave no decay line to follow where the record ends, and no
    early decay time where it reads 0.231 s, and moves C50 of the 50 Hz one
    by 1.8 dB.
    """
    x = short_record()
    analysis = ((50.0, 5000.0), 3, "time_reversed")
    assert background_offset(x) == 0.0
    result, advisories = analysed(x, analysis)

    monkeypatch.setattr(_decay, "background_offset", lambda *_: 0.0)
    as_given, as_given_advisories = analysed(x, analysis)
    assert_same(result, as_given)
    assert advisories == as_given_advisories

    def tail_mean(record: _decay.GivenRecord) -> float:
        return float(np.mean(record.x[-round(0.1 * record.x.size) :]))

    monkeypatch.setattr(_decay, "background_offset", tail_mean)
    taken_off, _ = analysed(x, analysis)
    third_50, third_100 = 0, 3
    assert float(result.edt[third_100]) == pytest.approx(0.231, abs=0.001)
    assert math.isnan(float(taken_off.edt[third_100]))
    assert float(result.c50[third_50] - taken_off.c50[third_50]) > 1.5


def tone_on_its_offset(seconds: float) -> np.ndarray:
    """50 ms of an offset of 0.01, then a 100 Hz tone of amplitude 0.1 on it.

    The tone falls 60 dB in 1 s and the record is cut ``seconds`` after it
    starts.
    """
    t = np.arange(round(seconds * FS)) / FS
    tone = 0.1 * 10.0 ** (-3.0 * t) * np.sin(2.0 * np.pi * 100.0 * t)
    return np.concatenate([np.full(PRE, 0.01), 0.01 + tone])


def test_a_tone_still_decaying_on_its_offset_keeps_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A record whose end is a decay riding on the offset is read as it was given.

    The offset counts on both sides of the test of the end against the
    background, and the record passes it: cut 80 ms after the tone starts,
    its last tenth stands 9.1 dB over the background read in the 50 ms
    before the tone, which is the offset alone. Over the offset the tone holds
    0.043 rms, 13 dB over the offset, and the mean of the last tenth,
    0.00045, is the tone's and not the offset: nothing is taken. The same
    tone followed for 6 s falls into its offset, and the offset taken is the
    0.01 the record carries. Stored on a 16-bit grid, the 80 ms record still
    keeps its end: before the tone it holds the offset alone, which shows
    no step, and with noise of 0.45 step rms through it, whose noise is then
    read no lower than one step, the tone stands 63 dB over that step. A
    click of 0.05 on the offset before the tone shows no step either: the
    rest of the record is stored on no grid of that distance.
    """
    x = tone_on_its_offset(0.080)
    record = _decay.GivenRecord(x, FS, _decay.broadband_onset(x, FS))
    assert record.ends_in_its_background
    assert background_offset(x) == 0.0
    analysis = ((50.0, 5000.0), 3, "time_reversed")
    result, advisories = analysed(x, analysis)
    monkeypatch.setattr(_decay, "background_offset", lambda *_: 0.0)
    as_given, as_given_advisories = analysed(x, analysis)
    assert_same(result, as_given)
    assert advisories == as_given_advisories
    monkeypatch.undo()

    assert background_offset(tone_on_its_offset(6.0)) == pytest.approx(0.01, rel=1e-9)

    before = PRE - round(_decay.ONSET_GUARD_S * FS)
    quantised = np.round(x / STEP_16_BIT) * STEP_16_BIT
    assert _decay._background_step(quantised, quantised[:before]) == 0.0
    assert background_offset(quantised) == 0.0
    noise = 0.45 * np.random.default_rng(4).standard_normal(x.size)
    noisy = np.round(x / STEP_16_BIT + noise) * STEP_16_BIT
    assert _decay._background_step(noisy, noisy[:before]) == STEP_16_BIT
    assert background_offset(noisy) == 0.0
    clicked = x.copy()
    clicked[PRE // 2] = 0.06
    assert _decay._background_step(clicked, clicked[:before]) == 0.0
    assert background_offset(clicked) == 0.0


def tone_on_a_grid(padding: int) -> np.ndarray:
    """50 ms of an offset of 0.01, then a tone on it, stored on a grid of 0.01.

    The tone is the 100 Hz one of :func:`tone_on_its_offset` at amplitude
    0.05, rounded to steps of 0.01 and cut 80 ms after it starts, with a
    direct sound of 1.0 on its first sample, and ``padding`` exact zeros
    before the record.
    """
    t = np.arange(round(0.080 * FS)) / FS
    tone = np.round(5.0 * 10.0 ** (-3.0 * t) * np.sin(2.0 * np.pi * 100.0 * t))
    tone = (tone + 1.0) * 0.01
    tone[0] = 1.0
    x = np.concatenate([np.full(PRE, 0.01), tone])
    return np.concatenate([np.zeros(padding), x])


@pytest.mark.parametrize("padding", [0, PRE], ids=["as recorded", "padded"])
def test_digital_silence_before_the_background_shows_no_step(
    monkeypatch: pytest.MonkeyPatch, padding: int
) -> None:
    """Exact zeros put before the background are no value of it, and no step.

    The background of the tone on a grid holds the offset alone, which
    shows no step, and the tone 6.9 dB over it in the last tenth is sound:
    nothing is taken. With 50 ms of exact zeros before the record, the
    zeros and the offset were two values one step apart, the background was
    read on a grid of 0.01 with noise of one step rms, the tone passed for
    noise and 0.0083 was taken off: the broadband C50 read 6.38 dB where the
    record read as given reads 5.96 dB. Digital silence at the start of the
    stretch before the direct sound is left out of the values the step is
    read from, and the padded record keeps its end as the other does.
    """
    x = tone_on_a_grid(padding)
    onset = _decay.broadband_onset(x, FS)
    assert _decay.GivenRecord(x, FS, onset).ends_in_its_background
    before = x[: onset.index - round(_decay.ONSET_GUARD_S * FS)]
    assert _decay._background_step(x, before) == 0.0
    assert background_offset(x) == 0.0
    analysis = (None, 1, "time_reversed")
    result, advisories = analysed(x, analysis)
    monkeypatch.setattr(_decay, "background_offset", lambda *_: 0.0)
    as_given, as_given_advisories = analysed(x, analysis)
    assert_same(result, as_given)
    assert advisories == as_given_advisories


def damped_mode_125() -> np.ndarray:
    """A 125 Hz tone falling 60 dB in 0.2 s, after 50 ms of exact zeros."""
    t = np.arange(round(0.7 * FS)) / FS
    tone = np.sin(2.0 * np.pi * 125.0 * t) * 10.0 ** (-3.0 * t / 0.2)
    return np.concatenate([np.zeros(PRE), tone])


def image_source_response() -> np.ndarray:
    """A shoebox response of image sources, up to order 12."""
    result = room.image_source_rir(
        (7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12, fs=FS, max_order=12
    )
    x = np.asarray(result.ir, dtype=np.float64)
    return x[: _decay.live_length(x)]


def cut_mid_fall() -> np.ndarray:
    """The clean response cut 200 ms after its direct sound."""
    return response()[0][: PRE + round(0.200 * FS)]


def starts_at_its_sound() -> np.ndarray:
    """The noisy response from its direct sound on, with an offset 40 dB down."""
    clean, _ = response()
    return with_background(clean, 1e-8)[PRE:] + 0.01


@pytest.mark.parametrize(
    "record",
    [cut_mid_fall, damped_mode_125, image_source_response, lambda: response()[0]],
    ids=["cut mid-fall", "damped 125 Hz mode", "image sources", "clean"],
)
def test_a_record_with_no_background_before_its_sound_has_no_offset(
    record: Any,  # noqa: ANN401
) -> None:
    """Exact zeros before the direct sound are no background, and nothing is taken.

    A clean response, a decay cut mid-fall, a damped mode and a response of
    image sources start on digital silence; their offset is exactly zero, so
    every band is read from the record as it was given.
    """
    assert background_offset(record()) == 0.0


def test_an_offset_with_no_background_before_the_sound_stays() -> None:
    """The limit: a record that starts on its sound does not say what its offset is.

    With nothing before the direct sound to compare its end with, the record
    is not known to end in its background, and the mean of its end could be
    sound. The offset is left in.
    """
    assert background_offset(starts_at_its_sound()) == 0.0


# ---------------------------------------------------------------------------
# The measures of ISO 3382-1:2009, Annexes A to C
# ---------------------------------------------------------------------------


def _octaves(function: Any, *records: np.ndarray, **kwargs: Any) -> Any:  # noqa: ANN401
    return function(*records, FS, limits=(125.0, 4000.0), **kwargs)


@pytest.mark.parametrize("offset_db", [40.0, 60.0])
def test_auditorium_measures_read_an_offset_record_as_without(
    offset_db: float,
) -> None:
    """G, L_J, J_LF, ST_early and IACC of a record with an offset are those without.

    Measured in octaves with the offset 40 dB down, before this change: G
    0.94 dB and 3.15 dB low at 125 Hz and 250 Hz, ST_early 2.96 dB low and
    IACC 0.26 high at 125 Hz. They now agree to 1e-9.
    """
    clean, _ = response()
    omni = with_background(clean, 1e-8)
    lateral = with_background(0.5 * response(seed=7)[0], 0.25e-8, seed=5)
    reference = np.zeros(FS // 2)
    reference[PRE] = 1.0
    reference = with_background(reference, 1e-8, seed=3)
    offset = 10.0 ** (-offset_db / 20.0)

    def measures(shift: float) -> list[np.ndarray]:
        return [
            _octaves(room.sound_strength, omni + shift, reference + shift).strength,
            _octaves(
                room.late_lateral_sound_level,
                omni + shift,
                lateral + shift,
                reference + shift,
            ).levels,
            _octaves(
                room.early_lateral_energy_fraction, omni + shift, lateral + shift
            ).energy_fraction,
            _octaves(room.stage_support, omni + shift).early,
            _octaves(
                room.interaural_cross_correlation, omni + shift, lateral + shift
            ).coefficient,
        ]

    for found, expected in zip(measures(offset), measures(0.0), strict=True):
        np.testing.assert_allclose(found, expected, rtol=1e-9, atol=1e-9)


def lateral_after_its_sound() -> tuple[np.ndarray, np.ndarray]:
    """An omnidirectional record and a lateral one whose own peak comes late.

    Both carry a background alternating between +1e-6 and -1e-6. The
    omnidirectional record holds a unit direct sound at 50 ms and 0.1 from
    55 ms to 130 ms; the lateral one a sound of random sign and magnitude
    0.05 from 150 ms to 1 s, a unit peak at 1 s and 0.02 after it to the end
    of its 2 s.
    """
    n = 2 * FS
    background = np.where(np.arange(n) % 2 == 0, 1e-6, -1e-6)
    omni = background.copy()
    omni[round(0.050 * FS)] = 1.0
    omni[round(0.055 * FS) : round(0.130 * FS)] = 0.1
    lateral = background.copy()
    signs = np.random.default_rng(11).choice((-1.0, 1.0), FS - round(0.150 * FS))
    lateral[round(0.150 * FS) : FS] = 0.05 * signs
    lateral[FS] = 1.0
    lateral[FS + 1 :] = 0.02
    return omni, lateral


def test_a_lateral_record_reads_its_background_up_to_the_direct_sound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The offset of a lateral record is read up to the omnidirectional direct sound.

    Read against its own peak at 1 s, the lateral record has the sound
    before it for its background and ends within 10 dB of it, and the 0.02
    of its end was taken for an offset: J_LF with the cosine weighting read
    0.195, IACC 0.71 and L_J 0.10 dB low. Up to the omnidirectional direct
    sound at 50 ms, its background is 1e-6 and the end is sound: no offset
    is taken, and J_LF, L_J and IACC are those of the records read as given,
    J_LF 1e-5 and IACC 5e-7. The record ends over that background, and L_J says
    that what its broadband response ends at is not shown to be noise.
    """
    omni, lateral = lateral_after_its_sound()
    assert background_offset(lateral) == pytest.approx(0.02)

    def late_level() -> np.ndarray:
        with pytest.warns(room.AuditoriumWarning) as caught:
            late = room.late_lateral_sound_level(
                omni, lateral, fs=FS, reference_level=0.0, limits=None
            )
        (text,) = (str(warning.message) for warning in caught)
        assert text.startswith("The broadband response of 'lateral_ir' shows no decay")
        assert "does not show the final background level of the band" in text
        return late.levels

    def measures() -> list[np.ndarray]:
        return [
            room.early_lateral_energy_fraction(
                omni, lateral, FS, weighting=weighting, limits=None
            ).energy_fraction
            for weighting in ("cosine", "squared")
        ] + [
            late_level(),
            room.interaural_cross_correlation(
                omni, lateral, FS, limits=None
            ).coefficient,
        ]

    found = measures()
    monkeypatch.setattr(_decay, "background_offset", lambda *_: 0.0)
    for value, expected in zip(found, measures(), strict=True):
        np.testing.assert_array_equal(value, expected)
    assert float(found[0][0]) < 1e-4
    assert float(found[3][0]) < 1e-4
