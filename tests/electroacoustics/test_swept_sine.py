#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for swept-sine harmonic separation (Farina 2000 / Novak 2015).

The oracle is the memoryless polynomial nonlinearity, whose harmonic
responses follow exactly from the Chebyshev identities: driving
``y = x + a2·x² + a3·x³`` with a unit sweep gives ``H1 = 1 + 3a3/4``,
``|H2| = a2/2`` at phase ``-π/2``, ``|H3| = a3/4`` at phase ``π``, and
``THD = √((a2/2)² + (a3/4)²) / (1 + 3a3/4)``. The same THD measured tone
by tone with :func:`phonometry.thd` cross-checks the separator against
the classical analyzer. The linear case pins the THD floor, a
delay-plus-gain post-filter checks the Hammerstein composition, and the
synchronized-sweep phases are asserted where the Farina sweep's are
documented as excitation-dependent.
"""

from __future__ import annotations

import dataclasses
import re
import warnings

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pytest
from scipy.signal import fftconvolve

import phonometry as ph

FS = 48000
F1, F2, SECONDS = 20.0, 6000.0, 4.0
A2, A3 = 0.1, 0.2

#: Chebyshev closed forms for y = x + a2 x^2 + a3 x^3 driven by sin.
H1_EXPECTED = 1.0 + 3.0 * A3 / 4.0
H2_EXPECTED = A2 / 2.0
H3_EXPECTED = A3 / 4.0
THD_EXPECTED = float(np.hypot(H2_EXPECTED, H3_EXPECTED) / H1_EXPECTED)


def _polynomial_recording(sweep: np.ndarray) -> np.ndarray:
    return sweep + A2 * sweep**2 + A3 * sweep**3


def _analyze(
    **kwargs: object,
) -> ph.electroacoustics.SweptSineDistortionResult:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    return ph.electroacoustics.swept_sine_distortion(
        _polynomial_recording(x),
        FS,
        f1=F1,
        f2=F2,
        duration_s=SECONDS,
        n_harmonics=3,
        **kwargs,
    )


def _at(freqs: np.ndarray, values: np.ndarray, f: float) -> complex:
    return complex(values[int(np.argmin(np.abs(freqs - f)))])


# ---------------------------------------------------------------------------
# The record starts with the excitation
# ---------------------------------------------------------------------------

#: The sweep of the checks on the start of the record, 20 Hz to 20 kHz in 2 s:
#: its windows hold 4096 samples, 42.7 ms to either side of each arrival.
_START_BAND = (20.0, 20000.0)
_START_SECONDS = 2.0
#: y = x + 0.01 x^2 has |H2| = 0.005 and H1 = 1, a THD of 0.5 %.
_START_THD = 0.005


def _start_sweep(method: str) -> np.ndarray:
    generate = (
        ph.room.sweep_signal
        if method == "farina"
        else ph.electroacoustics.synchronized_sweep_signal
    )
    return generate(FS, *_START_BAND, _START_SECONDS)


def _start_result(
    record: np.ndarray, method: str
) -> ph.electroacoustics.SweptSineDistortionResult:
    return ph.electroacoustics.swept_sine_distortion(
        record,
        FS,
        f1=_START_BAND[0],
        f2=_START_BAND[1],
        duration_s=_START_SECONDS,
        method=method,
        n_harmonics=3,
    )


_METHODS = pytest.mark.parametrize("method", ["synchronized", "farina"])


def _squared(sweep: np.ndarray) -> np.ndarray:
    """``x + 0.01 x^2`` with a second of silence after it."""
    return np.concatenate([sweep + 0.01 * sweep**2, np.zeros(FS)])


@_METHODS
@pytest.mark.parametrize("latency_s", [0.0, 0.010, 0.020])
def test_a_delay_inside_the_window_keeps_the_thd(method: str, latency_s: float) -> None:
    """An acoustic path of up to a quarter of a window reads the closed form."""
    silence = np.zeros(round(latency_s * FS))
    record = np.concatenate([silence, _squared(_start_sweep(method))])
    res = _start_result(record, method)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=2e-4)


@_METHODS
def test_a_delay_past_a_quarter_of_the_window_is_advised(method: str) -> None:
    """A path of 40 ms leaves each order 2.7 ms after the arrival.

    A memoryless system has nothing after it, and the THD stays the closed
    form; what a response holds later is lost, and the warning says so.
    """
    silence = np.zeros(round(0.040 * FS))
    record = np.concatenate([silence, _squared(_start_sweep(method))])
    with pytest.warns(
        ph.electroacoustics.SweptSineWarning,
        match=r"starts 0\.040 s after .* each window keeps 0\.003 s",
    ):
        res = _start_result(record, method)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=2e-4)


@_METHODS
def test_a_response_cut_by_its_delay_is_advised(method: str) -> None:
    """A 3 ms response 2016 samples late keeps 0.7 ms in each window.

    ``H1`` loses most of its tail, and the THD moves with no refusal: the
    warning is what tells the caller.
    """
    n = np.arange(round(0.003 * FS))
    response = np.where(n == 0, 1.0, 0.3 * np.exp(-n / 30.0))
    record = np.concatenate(
        [np.zeros(2016), np.convolve(_squared(_start_sweep(method)), response)]
    )
    with pytest.warns(
        ph.electroacoustics.SweptSineWarning,
        match=r"starts 0\.042 s after the first sample of 'recorded': each "
        r"window keeps 0\.001 s of it, and what comes later is left out",
    ):
        _start_result(record, method)


@_METHODS
@pytest.mark.parametrize("latency_s", [0.080, 0.200, 0.500])
def test_silence_before_the_sweep_is_refused(method: str, latency_s: float) -> None:
    """Read off the wrong windows, 0.5 % came out as 27.6 % (Farina, 0.5 s).

    0.200 s puts the linear response where the third window looks, and the
    Farina THD came out at 0.37 %, a figure nothing gave away as wrong.
    """
    silence = np.zeros(round(latency_s * FS))
    record = np.concatenate([silence, _squared(_start_sweep(method))])
    with pytest.raises(
        ValueError, match=r"linear response starts 0\.\d+ s .*'recorded'"
    ):
        _start_result(record, method)


@_METHODS
@pytest.mark.parametrize("cut_s", [0.050, 0.300])
def test_a_record_that_misses_the_start_of_the_sweep_is_refused(
    method: str, cut_s: float
) -> None:
    record = _squared(_start_sweep(method))[round(cut_s * FS) :]
    with pytest.raises(
        ValueError, match=r"linear response starts -0\.\d+ s .*'recorded'"
    ):
        _start_result(record, method)


def test_a_sweep_of_the_other_method_names_its_generator() -> None:
    """A Farina sweep read as a synchronized one starts 72 ms early."""
    record = _squared(_start_sweep("farina"))
    with pytest.raises(
        ValueError,
        match=r"starts -0\.07\d s .* electroacoustics\.synchronized_sweep_signal "
        r"for 'synchronized'",
    ):
        _start_result(record, "synchronized")


@_METHODS
def test_a_reflection_stronger_than_the_direct_sound_is_no_delay(method: str) -> None:
    """The peak lies 62 ms behind the direct sound, outside the window.

    The start of the response is the direct sound, which is in place.
    """
    record = _squared(_start_sweep(method))
    reflection = round(0.062 * FS)
    mixed = 0.4 * record
    mixed[reflection:] += record[:-reflection]
    res = _start_result(mixed, method)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=5e-4)


def _reflected(
    sweep: np.ndarray, reflection_s: float, direct: float = 0.4
) -> np.ndarray:
    """A direct sound of ``direct`` and a reflection of 1.0, ``reflection_s`` later."""
    record = _squared(sweep)
    reflection = round(reflection_s * FS)
    mixed = direct * record
    mixed[reflection:] += record[:-reflection]
    return mixed


@_METHODS
def test_a_stronger_reflection_past_the_second_order_is_refused(method: str) -> None:
    """A reflection 0.3 s after the direct sound, past the advance of ``H2``.

    Before that reflection the window of ``H1`` may hold its harmonic images,
    which nothing tells from the direct sound, so the start is read at the
    reflection and the record is refused. The message gives the limit, the
    advance of ``H2`` less half a window, and what moves it.
    """
    record = _reflected(_start_sweep(method), 0.3)
    with pytest.raises(
        ValueError,
        match=r"starts 0\.300 s .* A reflection stronger than the direct sound "
        r"is read as the start when it comes more than 0\.1[56]\d s after it: "
        r"lengthen the sweep",
    ):
        _start_result(record, method)


@_METHODS
def test_a_longer_sweep_takes_the_stronger_reflection(method: str) -> None:
    """At 4 s the advance of ``H2`` is 0.4 s, and the same reflection is no delay."""
    generate = (
        ph.room.sweep_signal
        if method == "farina"
        else ph.electroacoustics.synchronized_sweep_signal
    )
    sweep = generate(FS, *_START_BAND, 2.0 * _START_SECONDS)
    res = ph.electroacoustics.swept_sine_distortion(
        _reflected(sweep, 0.3),
        FS,
        f1=_START_BAND[0],
        f2=_START_BAND[1],
        duration_s=2.0 * _START_SECONDS,
        method=method,
    )
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=5e-4)


@_METHODS
def test_a_shorter_window_takes_a_reflection_just_past_the_limit(method: str) -> None:
    """At 0.19 s the reflection is past the limit of the default 4096 samples.

    512 samples give up 1792 of the 2048 samples of that half window, 37 ms,
    and the reflection is no delay.
    """
    record = _reflected(_start_sweep(method), 0.19)
    with pytest.raises(ValueError, match=r"starts 0\.190 s"):
        _start_result(record, method)
    res = ph.electroacoustics.swept_sine_distortion(
        record,
        FS,
        f1=_START_BAND[0],
        f2=_START_BAND[1],
        duration_s=_START_SECONDS,
        method=method,
        ir_length=512,
    )
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=5e-4)


@_METHODS
def test_a_reflection_20_db_above_the_direct_sound_past_half_a_window_is_refused(
    method: str,
) -> None:
    """A direct sound of 0.05 under a reflection of 1.0, 0.1 s later.

    The direct sound is more than 20 dB below the reflection, under the level
    the start is read at, so the reflection is the start, well short of the
    limit of the advance of ``H2``, and the message says why.
    """
    record = _reflected(_start_sweep(method), 0.1, direct=0.05)
    with pytest.raises(
        ValueError,
        match=r"starts 0\.100 s .* So is a reflection more than 20 dB above the "
        r"direct sound, once it comes more than 0\.043 s after it\.",
    ):
        _start_result(record, method)


@_METHODS
def test_a_reflection_20_db_above_the_direct_sound_within_half_a_window_is_a_delay(
    method: str,
) -> None:
    """The same direct sound of 0.05 with its reflection 5 ms later.

    The reflection is the start, 240 samples into the half window of 2048,
    and is read as a delay of the record: the THD stays that of the system.
    """
    res = _start_result(_reflected(_start_sweep(method), 0.005, direct=0.05), method)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=5e-4)


#: A sweep band one octave wide spreads each arrival before it, within 20 dB,
#: by 128 samples at 48 kHz, where 20 Hz to 20 kHz spreads it by 3.
_NARROW_BAND = (1000.0, 2000.0)


def _narrow_record(band: tuple[float, float], method: str) -> np.ndarray:
    """``x + 0.1 x^2`` for a 2 s sweep over ``band``, half a second of silence after."""
    generate = (
        ph.room.sweep_signal
        if method == "farina"
        else ph.electroacoustics.synchronized_sweep_signal
    )
    sweep = generate(FS, *band, 2.0)
    return np.concatenate([sweep + 0.1 * sweep**2, np.zeros(FS // 2)])


def _narrow_result(
    record: np.ndarray, band: tuple[float, float], method: str, ir_length: int
) -> ph.electroacoustics.SweptSineDistortionResult:
    return ph.electroacoustics.swept_sine_distortion(
        record,
        FS,
        f1=band[0],
        f2=band[1],
        duration_s=2.0,
        method=method,
        n_harmonics=2,
        ir_length=ir_length,
    )


@_METHODS
def test_a_narrow_band_delay_past_half_a_window_is_refused(method: str) -> None:
    """A 1 kHz to 2.5 kHz sweep 306 samples late, past half a window of 512.

    The band spreads the delayed direct sound back to within half a window of
    the first sample, but the start is read at the arrival the spread comes
    from, and the record is refused.
    """
    band = (1000.0, 2500.0)
    record = np.concatenate([np.zeros(306), _narrow_record(band, method)])
    with pytest.raises(ValueError, match=r"linear response starts 0\.006 s"):
        _narrow_result(record, band, method, 512)


def test_a_narrow_band_record_in_a_short_window_is_refused_with_its_reason() -> None:
    """The octave sweep in place, read with a window of 128 samples.

    Half that window is shorter than the 128 samples the band spreads the
    direct sound before it, so its start cannot be told from an earlier
    arrival: the record is refused, and the message names the band and the
    window that resolves it.
    """
    record = _narrow_record(_NARROW_BAND, "synchronized")
    with pytest.raises(
        ValueError,
        match=r"band from 1000 Hz to 2000 Hz spreads each arrival 0\.003 s before "
        r"it within 20 dB, .* pass an 'ir_length' of 276",
    ):
        _narrow_result(record, _NARROW_BAND, "synchronized", 128)


def test_a_narrow_band_record_in_a_window_past_its_spread_is_read() -> None:
    """The same record at the 276 samples the refusal names is read."""
    record = _narrow_record(_NARROW_BAND, "synchronized")
    res = _narrow_result(record, _NARROW_BAND, "synchronized", 276)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1300.0)
    assert abs(thd) == pytest.approx(0.05, abs=5e-3)


@pytest.mark.parametrize("ir_length", [128, 256])
def test_a_narrow_band_delay_in_a_short_window_is_refused_with_its_reason(
    ir_length: int,
) -> None:
    """The octave sweep 128 samples late, in a window too short for its spread.

    The band spreads the delayed direct sound back to the first sample, so
    the start read there is the ringing of the arrival, not an arrival: the
    start is moved to the arrival, and the record is refused with the window
    that resolves it, not read with every order off its window.
    """
    record = np.concatenate(
        [np.zeros(128), _narrow_record(_NARROW_BAND, "synchronized")]
    )
    with pytest.raises(
        ValueError,
        match=r"linear response starts 0\.003 s .* band from 1000 Hz to 2000 Hz "
        r"spreads each arrival 0\.003 s before it within 20 dB, .* pass an "
        r"'ir_length' of 276",
    ):
        _narrow_result(record, _NARROW_BAND, "synchronized", ir_length)


def test_a_narrow_band_delay_past_a_quarter_of_a_short_window_is_warned() -> None:
    """The octave sweep 100 samples late, read with a window of 256 samples."""
    record = np.concatenate(
        [np.zeros(100), _narrow_record(_NARROW_BAND, "synchronized")]
    )
    with pytest.warns(ph.electroacoustics.SweptSineWarning, match=r"starts 0\.002 s"):
        _narrow_result(record, _NARROW_BAND, "synchronized", 256)


def test_a_narrow_band_delay_in_a_short_window_is_read_where_it_fits() -> None:
    """The octave sweep 32 samples late, read with a window of 256 samples."""
    record = np.concatenate(
        [np.zeros(32), _narrow_record(_NARROW_BAND, "synchronized")]
    )
    res = _narrow_result(record, _NARROW_BAND, "synchronized", 256)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1300.0)
    assert abs(thd) == pytest.approx(0.05, abs=5e-3)


def _narrow_record_under_a_reflection() -> np.ndarray:
    """The octave record 32 samples late, and twice it 384 samples late."""
    sweep = _narrow_record(_NARROW_BAND, "synchronized")
    record = np.zeros(sweep.size + 384)
    record[32 : 32 + sweep.size] += sweep
    record[384 : 384 + sweep.size] += 2.0 * sweep
    return record


def test_a_narrow_band_direct_sound_under_a_stronger_reflection_is_refused() -> None:
    """The direct sound in a window of 256 samples, a reflection twice it later.

    The reflection sets the 20 dB level, and the ringing of the direct sound
    reaches it a few samples before the direct sound, not the spread of the
    band before it, so in this window the start cannot be told from the
    ringing of a delayed arrival. The record is refused with the window that
    reads it.
    """
    record = _narrow_record_under_a_reflection()
    with pytest.raises(ValueError, match=r"'ir_length' of 276"):
        _narrow_result(record, _NARROW_BAND, "synchronized", 256)


def test_a_narrow_band_direct_sound_under_a_stronger_reflection_is_read() -> None:
    """The same record at the 276 samples the refusal names is read, unwarned.

    The THD is taken at the centre of the octave, 1414 Hz, where the ringing
    of the reflection outside the window of ``H1`` moves it least.
    """
    res = _narrow_result(
        _narrow_record_under_a_reflection(), _NARROW_BAND, "synchronized", 276
    )
    thd = _at(res.thd_frequencies, res.thd_ratio, 1414.0)
    assert abs(thd) == pytest.approx(0.05, abs=5e-3)


def test_a_narrow_band_record_cut_under_a_stronger_reflection_is_refused() -> None:
    """A direct sound of 0.3 cut 276 samples into the octave sweep.

    It arrives 276 samples before the first sample, and a reflection of 1.0
    on the first sample. The start is read at the direct sound, past half a
    window of 512, and the record is refused, not read with the ringing of
    the cut direct sound taken for ``H2``.
    """
    sweep = _narrow_record(_NARROW_BAND, "synchronized")
    cut = 276
    record = np.zeros(sweep.size)
    record[: sweep.size - cut] += 0.3 * sweep[cut:]
    record += sweep
    with pytest.raises(ValueError, match=r"linear response starts -0\.00\d s"):
        _narrow_result(record, _NARROW_BAND, "synchronized", 512)


@_METHODS
@pytest.mark.parametrize("cubic", [1.0, 1.2])
def test_a_delay_onto_an_order_above_n_harmonics_is_refused(
    method: str, cubic: float
) -> None:
    """``x + c x^3`` delayed by its third-order advance, read with two orders.

    ``H3`` sits at sample 0 within 20 dB of ``H1`` though order 3 is not
    separated: the direct sound one third-order advance later is its source,
    and the record is refused, not read with ``H3`` taken for ``H1``.
    """
    sweep = _start_sweep(method)
    advance = _start_result(_squared(sweep), method).delays[2]
    silence = np.zeros(round(advance * FS))
    record = np.concatenate([silence, sweep + cubic * sweep**3, np.zeros(FS)])
    with pytest.raises(ValueError, match=r"linear response starts 0\.3\d+ s"):
        ph.electroacoustics.swept_sine_distortion(
            record,
            FS,
            f1=_START_BAND[0],
            f2=_START_BAND[1],
            duration_s=_START_SECONDS,
            method=method,
            n_harmonics=2,
        )


@_METHODS
def test_a_delay_onto_a_higher_order_image_is_still_refused(method: str) -> None:
    """``x + x^3`` delayed by its third-order advance puts ``H3`` at sample 0.

    ``|H3| / |H1| = 0.25 / 1.75``, within 20 dB, sits where the direct sound
    would, and the strongest arrival lies one third-order advance later: the
    record is refused, not read with ``H3`` taken for ``H1``.
    """
    sweep = _start_sweep(method)
    advance = _start_result(_squared(sweep), method).delays[2]
    silence = np.zeros(round(advance * FS))
    record = np.concatenate([silence, sweep + sweep**3, np.zeros(FS)])
    with pytest.raises(ValueError, match=r"linear response starts 0\.3\d+ s"):
        _start_result(record, method)


@_METHODS
def test_a_late_reflection_does_not_hide_a_delay_onto_the_second_order(
    method: str,
) -> None:
    """``x + x^2`` delayed by its second-order advance, under a reflection.

    The reflection, 0.3 s later and stronger, is the peak, past the advance of
    ``H2``. ``H2`` of the delayed direct sound sits at sample 0, where the
    direct sound would: the record is refused, not read with ``H2`` taken for
    ``H1``.
    """
    sweep = _start_sweep(method)
    advance = round(_start_result(_squared(sweep), method).delays[1] * FS)
    reflection = round(0.3 * FS)
    record = np.zeros(advance + reflection + sweep.size + FS)
    record[advance : advance + sweep.size] += 0.8 * (sweep + sweep**2)
    record[advance + reflection : advance + reflection + sweep.size] += sweep
    with pytest.raises(ValueError, match=r"linear response starts 0\.\d+ s"):
        _start_result(record, method)


def test_a_direct_sound_on_a_reflection_image_is_refused_over_a_tail() -> None:
    """A diffuse tail near an image of the reflection is not the direct sound.

    With the Farina sweep the third-order image of a reflection at 14868
    samples falls 400 samples before the direct sound; neither the direct
    sound nor the tail after it is read as the start, and the record is
    refused.
    """
    sweep = _start_sweep("farina")
    rng = np.random.default_rng(3)
    response = np.zeros(round(1.5 * FS))
    response[0] = 0.4
    response[14868] += 1.0
    tail = np.arange(response.size - 240)
    response[240:] += 0.05 * rng.standard_normal(tail.size) * 1000.0 ** (-tail / FS)
    record = fftconvolve(sweep, response)
    with pytest.raises(ValueError, match=r"linear response starts 0\.31\d s"):
        _start_result(record, "farina")


@_METHODS
def test_a_weak_image_before_a_strong_one_is_not_the_start(method: str) -> None:
    """Two images share the window of ``H1``, and neither is the direct sound.

    ``H2`` of a first arrival lies 1000 samples after the first sample, and
    ``H3`` of a second, weaker one 1500 samples before it. The record, late
    by the second-order advance and 1000 samples, is refused, not read with
    either image taken for ``H1``.
    """
    sweep = _start_sweep(method)
    delays = _start_result(_squared(sweep), method).delays
    first = 1000 + round(delays[1] * FS)
    second = -1500 + round(delays[2] * FS)
    strongest = first + round(0.35 * FS)
    record = np.zeros(strongest + sweep.size + FS)
    record[first : first + sweep.size] += 0.5 * (sweep + sweep**2)
    record[second : second + sweep.size] += 0.065 * (sweep + 2.0 * sweep**3)
    record[strongest : strongest + sweep.size] += sweep
    with pytest.raises(ValueError, match=r"linear response starts 0\.5\d+ s"):
        _start_result(record, method)


@_METHODS
def test_an_order_above_the_fundamental_under_a_reflection_is_refused(
    method: str,
) -> None:
    """``x + 3 x^2`` delayed by its second-order advance, under a reflection.

    ``|H2| = 1.5`` puts at sample 0 an image stronger than the direct sound it
    comes from, one second-order advance later, and the reflection 0.3 s after
    that is the peak. The direct sound is within 20 dB of that image, which is
    refused as the start.
    """
    sweep = _start_sweep(method)
    advance = round(_start_result(_squared(sweep), method).delays[1] * FS)
    reflection = advance + round(0.3 * FS)
    record = np.zeros(reflection + sweep.size + FS)
    record[advance : advance + sweep.size] += 0.3 * (sweep + 3.0 * sweep**2)
    record[reflection : reflection + sweep.size] += 2.0 * sweep
    with pytest.raises(ValueError, match=r"linear response starts 0\.5\d+ s"):
        _start_result(record, method)


@_METHODS
@pytest.mark.parametrize("order", [2, 3])
def test_a_record_cut_into_the_sweep_is_refused_under_a_reflection(
    method: str, order: int
) -> None:
    """The record starts one advance of ``order`` into the sweep.

    The direct sound then sits where that order is read, a reflection one
    advance later lands on the first sample, and a stronger one 0.26 s after
    the first sample is the peak. The record is refused, not read with the
    direct sound taken for a harmonic.
    """
    sweep = _start_sweep(method)
    response = sweep + 0.01 * sweep**2
    padded = np.concatenate([response, np.zeros(FS)])
    advance = round(_start_result(padded, method).delays[order - 1] * FS)
    record = np.zeros(sweep.size + FS)
    record[: sweep.size - advance] += response[advance:]
    record[: sweep.size] += 0.5 * response
    record[12500 : 12500 + sweep.size] += 2.0 * response
    with pytest.raises(ValueError, match=r"linear response starts 0\.26\d s"):
        _start_result(record, method)


@_METHODS
def test_a_cut_record_is_refused_whatever_the_strongest_arrival_shows(
    method: str,
) -> None:
    """A linear record cut by the second-order advance, under a reflection.

    The direct sound, at 0.3 of the arrival on sample 0, sits where ``H2`` is
    read, and an arrival one second-order advance before the strongest one
    sits where the image of that order of the strongest arrival would be. The
    record holds the same samples as a system whose ``H2`` is 0.3 of its
    fundamental, so nothing tells that direct sound from an image: the start
    is refused, not read with a 30 % distortion the system does not have.
    """
    sweep = _start_sweep(method)
    padded = np.concatenate([sweep, np.zeros(FS)])
    advance = round(_start_result(padded, method).delays[1] * FS)
    record = np.zeros(sweep.size + FS)
    record[: sweep.size - advance] += 0.3 * sweep[advance:]
    record[: sweep.size] += sweep
    record[12500 - advance : 12500 - advance + sweep.size] += 0.6 * sweep
    record[12500 : 12500 + sweep.size] += 2.0 * sweep
    with pytest.raises(ValueError, match=r"linear response starts 0\.26\d s"):
        _start_result(record, method)


@_METHODS
def test_an_order_above_the_fundamental_is_no_delay(method: str) -> None:
    """``x + 3 x^2`` has ``|H2| = 1.5``: the strongest arrival is order 2."""
    sweep = _start_sweep(method)
    record = np.concatenate([sweep + 3.0 * sweep**2, np.zeros(FS)])
    res = _start_result(record, method)
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(1.5, abs=0.02)


@_METHODS
def test_a_silent_record_is_refused(method: str) -> None:
    record = np.zeros(3 * FS)
    with pytest.raises(ValueError, match=r"'recorded' is silent"):
        _start_result(record, method)


# ---------------------------------------------------------------------------
# Synchronized sweep generation (Novak Eqs. 47/49)
# ---------------------------------------------------------------------------


def test_synchronized_sweep_rate_is_integer_periods_of_f1() -> None:
    """L·f1 must be an integer (the Eq. 49 rounding)."""
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    rate = round(F1 * SECONDS / np.log(F2 / F1)) / F1
    assert rate * F1 == round(rate * F1)
    assert x.size == int(np.ceil(rate * np.log(F2 / F1) * FS))


def test_synchronized_sweep_time_shift_equals_harmonic() -> None:
    """Delaying by L·ln(n) equals generating the n-th harmonic (Eq. 18)."""
    rate = round(F1 * SECONDS / np.log(F2 / F1)) / F1
    t = np.arange(int(np.ceil(rate * np.log(F2 / F1) * FS))) / FS
    phase = 2.0 * np.pi * F1 * rate * np.exp(t / rate)
    n = 3
    shifted = np.sin(2.0 * np.pi * F1 * rate * np.exp((t + rate * np.log(n)) / rate))
    np.testing.assert_allclose(shifted, np.sin(n * phase), atol=1e-9)


def test_synchronized_sweep_starts_at_zero_phase() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    assert abs(x[0]) < 1e-9


def test_synchronized_sweep_band_and_duration_validation() -> None:
    with pytest.raises(ValueError, match=r"'f2' must be greater than 'f1'"):
        ph.electroacoustics.synchronized_sweep_signal(FS, 100.0, 50.0, SECONDS)
    with pytest.raises(ValueError, match=r"'f2' must not exceed the Nyquist frequency"):
        ph.electroacoustics.synchronized_sweep_signal(FS, 100.0, 30000.0, SECONDS)
    with pytest.raises(
        ValueError, match=r"'duration_s' is too short to synchronize the sweep"
    ):
        ph.electroacoustics.synchronized_sweep_signal(FS, 1.0, 1000.0, 0.5)
    with pytest.raises(ValueError, match=r"fade must be in"):
        ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS, fade=0.7)


def test_synchronized_sweep_rejects_bad_amplitude() -> None:
    for bad in (0.0, -1.0, float("inf")):
        with pytest.raises(
            ValueError, match=r"'amplitude' must be a positive, finite number"
        ):
            ph.electroacoustics.synchronized_sweep_signal(
                FS, F1, F2, SECONDS, amplitude=bad
            )


def test_empty_thd_grid_raises_actionably() -> None:
    """f1 above fs/4: every order-2 product would exceed Nyquist."""
    f1, f2, seconds = 13000.0, 20000.0, 0.5
    x = ph.electroacoustics.synchronized_sweep_signal(FS, f1, f2, seconds)
    with pytest.raises(
        ValueError,
        match=r"no excitation-frequency bin has a measurable order-2 product",
    ):
        ph.electroacoustics.swept_sine_distortion(
            x, FS, f1=f1, f2=f2, duration_s=seconds, n_harmonics=2
        )


def test_synchronized_sweep_amplitude_and_fade() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(
        FS, F1, F2, SECONDS, amplitude=0.25
    )
    assert 0.24 < np.max(np.abs(x)) <= 0.25 + 1e-12
    faded = ph.electroacoustics.synchronized_sweep_signal(
        FS, F1, F2, SECONDS, fade=0.05
    )
    assert abs(faded[-1]) < 1e-3  # the fade-out lands on the last samples


# ---------------------------------------------------------------------------
# Chebyshev oracle: magnitudes, phases and THD(f)
# ---------------------------------------------------------------------------


def test_polynomial_harmonic_magnitudes_synchronized() -> None:
    """|H1|, |H2|, |H3| match the Chebyshev closed forms to 2e-3 relative."""
    res = _analyze()
    h1 = abs(_at(res.frequencies, res.harmonic_responses[0], 1000.0))
    h2 = abs(_at(res.frequencies, res.harmonic_responses[1], 2000.0))
    h3 = abs(_at(res.frequencies, res.harmonic_responses[2], 3000.0))
    assert h1 == pytest.approx(H1_EXPECTED, rel=2e-3)
    assert h2 == pytest.approx(H2_EXPECTED, rel=2e-3)
    assert h3 == pytest.approx(H3_EXPECTED, rel=2e-3)


def test_polynomial_harmonic_phases_synchronized() -> None:
    """H2 sits at -π/2 and H3 at ±π: the Novak phase coherence."""
    res = _analyze()
    p2 = np.angle(_at(res.frequencies, res.harmonic_responses[1], 2000.0))
    p3 = np.angle(_at(res.frequencies, res.harmonic_responses[2], 3000.0))
    assert p2 == pytest.approx(-np.pi / 2.0, abs=5e-3)
    assert abs(p3) == pytest.approx(np.pi, abs=5e-3)


def test_polynomial_phase_coherent_across_band() -> None:
    """The H3 phase stays on ±π across the band, not just at one bin."""
    res = _analyze()
    band = (res.frequencies > 500.0) & (res.frequencies < 12000.0)
    phases = np.abs(np.angle(res.harmonic_responses[2][band]))
    np.testing.assert_allclose(phases, np.pi, atol=2e-2)


def test_polynomial_thd_matches_closed_form() -> None:
    res = _analyze()
    idx = int(np.argmin(np.abs(res.thd_frequencies - 1000.0)))
    assert res.thd_ratio[idx] == pytest.approx(THD_EXPECTED, rel=1e-3)


def test_thd_flat_for_memoryless_polynomial() -> None:
    """The polynomial THD is frequency-independent over the interior band."""
    res = _analyze()
    band = (res.thd_frequencies > 200.0) & (res.thd_frequencies < 1800.0)
    np.testing.assert_allclose(res.thd_ratio[band], THD_EXPECTED, rtol=5e-3)


def test_sweep_thd_matches_classical_tone_analyzer() -> None:
    """Same nonlinearity, same orders: sweep separator vs phonometry.thd."""
    t = np.arange(FS) / FS
    tone = np.sin(2.0 * np.pi * 1000.0 * t)
    classical = ph.electroacoustics.thd(
        _polynomial_recording(tone), FS, 1000.0, n_harmonics=3
    )
    res = _analyze()
    idx = int(np.argmin(np.abs(res.thd_frequencies - 1000.0)))
    assert classical == pytest.approx(THD_EXPECTED, rel=1e-6)
    assert res.thd_ratio[idx] == pytest.approx(classical, rel=1e-3)


def test_linear_system_thd_is_noise_floor() -> None:
    """A purely linear path leaves only the deconvolution residue."""
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    res = ph.electroacoustics.swept_sine_distortion(
        0.5 * x, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=3
    )
    h1 = abs(_at(res.frequencies, res.harmonic_responses[0], 1000.0))
    assert h1 == pytest.approx(0.5, rel=1e-3)
    band = (res.thd_frequencies > 100.0) & (res.thd_frequencies < 2000.0)
    assert float(np.max(res.thd_ratio[band])) < 1e-3


def test_hammerstein_composition_delay_and_gain() -> None:
    """A linear post-filter (gain+delay) scales every harmonic response."""
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    rec = np.concatenate(
        [np.zeros(100), 0.5 * _polynomial_recording(x), np.zeros(4096)]
    )
    res = ph.electroacoustics.swept_sine_distortion(
        rec, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=3
    )
    h1 = abs(_at(res.frequencies, res.harmonic_responses[0], 1000.0))
    h3 = abs(_at(res.frequencies, res.harmonic_responses[2], 3000.0))
    assert h1 == pytest.approx(0.5 * H1_EXPECTED, rel=2e-3)
    assert h3 == pytest.approx(0.5 * H3_EXPECTED, rel=2e-3)
    # The THD is a ratio: the linear post-filter cancels out of it.
    idx = int(np.argmin(np.abs(res.thd_frequencies - 1000.0)))
    assert res.thd_ratio[idx] == pytest.approx(THD_EXPECTED, rel=2e-3)


def test_delays_follow_l_ln_n() -> None:
    res = _analyze()
    expected = res.rate * np.log(np.arange(1, 4))
    np.testing.assert_allclose(res.delays, expected, rtol=1e-12)
    assert res.n_harmonics == 3


# ---------------------------------------------------------------------------
# Farina (non-synchronized ESS) path
# ---------------------------------------------------------------------------


def _analyze_farina() -> ph.electroacoustics.SweptSineDistortionResult:
    x = ph.room.sweep_signal(FS, F1, F2, SECONDS)
    rec = np.concatenate([_polynomial_recording(x), np.zeros(4096)])
    return ph.electroacoustics.swept_sine_distortion(
        rec, FS, f1=F1, f2=F2, duration_s=SECONDS, method="farina", n_harmonics=3
    )


def test_farina_magnitudes_match_chebyshev() -> None:
    res = _analyze_farina()
    assert res.method == "farina"
    h1 = abs(_at(res.frequencies, res.harmonic_responses[0], 1000.0))
    h2 = abs(_at(res.frequencies, res.harmonic_responses[1], 2000.0))
    h3 = abs(_at(res.frequencies, res.harmonic_responses[2], 3000.0))
    assert h1 == pytest.approx(H1_EXPECTED, rel=3e-3)
    assert h2 == pytest.approx(H2_EXPECTED, rel=3e-3)
    assert h3 == pytest.approx(H3_EXPECTED, rel=3e-3)


def test_farina_thd_matches_closed_form() -> None:
    res = _analyze_farina()
    idx = int(np.argmin(np.abs(res.thd_frequencies - 1000.0)))
    assert res.thd_ratio[idx] == pytest.approx(THD_EXPECTED, rel=2e-3)


def test_farina_band_is_capped_at_f2() -> None:
    """The inverse filter stops at f2, so H2 carries no signal above it."""
    res = _analyze_farina()
    beyond = (res.frequencies > 1.5 * F2) & (res.frequencies < 2.0 * F2)
    assert float(np.max(np.abs(res.harmonic_responses[1][beyond]))) < 0.1 * H2_EXPECTED
    # THD grid must stop where the order-2 product leaves the band.
    assert res.thd_frequencies[-1] <= F2 / 2.0 + res.frequencies[1]


def test_synchronized_band_extends_beyond_f2() -> None:
    """The analytic deconvolution keeps H2 valid up to 2·f2 (Novak Fig. 6)."""
    res = _analyze()
    beyond = (res.frequencies > 1.5 * F2) & (res.frequencies < 1.9 * F2)
    h2_beyond = np.abs(res.harmonic_responses[1][beyond])
    # The abrupt sweep stop at f2 leaves some ripple up here; the level
    # is still the Chebyshev value, not a filtered-out band.
    assert float(np.mean(h2_beyond)) == pytest.approx(H2_EXPECTED, rel=1e-2)
    np.testing.assert_allclose(h2_beyond, H2_EXPECTED, rtol=0.15)


# ---------------------------------------------------------------------------
# Amplitude referencing, DC removal, validation
# ---------------------------------------------------------------------------


def test_amplitude_referencing_recovers_unit_gain() -> None:
    amp = 0.25
    x = ph.electroacoustics.synchronized_sweep_signal(
        FS, F1, F2, SECONDS, amplitude=amp
    )
    res = ph.electroacoustics.swept_sine_distortion(
        x.copy(), FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=2, amplitude=amp
    )
    h1 = abs(_at(res.frequencies, res.harmonic_responses[0], 1000.0))
    assert h1 == pytest.approx(1.0, rel=1e-3)


def test_dc_offset_is_removed_by_default() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    res_clean = ph.electroacoustics.swept_sine_distortion(
        x, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=2
    )
    res_dc = ph.electroacoustics.swept_sine_distortion(
        x + 0.5, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=2
    )
    h_clean = abs(_at(res_clean.frequencies, res_clean.harmonic_responses[0], 1000.0))
    h_dc = abs(_at(res_dc.frequencies, res_dc.harmonic_responses[0], 1000.0))
    assert h_dc == pytest.approx(h_clean, rel=1e-6)


def test_validation_errors() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    rec = _polynomial_recording(x)
    two_dimensional = rec.reshape(2, -1)
    with pytest.raises(ValueError, match=r"'recorded' must be one-dimensional"):
        ph.electroacoustics.swept_sine_distortion(
            two_dimensional, FS, f1=F1, f2=F2, duration_s=SECONDS
        )
    not_finite = np.full(rec.size, np.nan)
    with pytest.raises(ValueError, match=r"'recorded' must be finite"):
        ph.electroacoustics.swept_sine_distortion(
            not_finite, FS, f1=F1, f2=F2, duration_s=SECONDS
        )
    with pytest.raises(ValueError, match="'method' must be one of"):
        ph.electroacoustics.swept_sine_distortion(
            rec,
            FS,
            f1=F1,
            f2=F2,
            duration_s=SECONDS,
            method="nope",  # type: ignore[arg-type]
        )
    with pytest.raises(ValueError, match=r"'n_harmonics' must be at least"):
        ph.electroacoustics.swept_sine_distortion(
            rec, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=1
        )
    with pytest.raises(
        ValueError, match=r"'recorded' has \d+ samples but the sweep lasts"
    ):
        ph.electroacoustics.swept_sine_distortion(
            rec[: rec.size // 2], FS, f1=F1, f2=F2, duration_s=SECONDS
        )
    with pytest.raises(
        ValueError,
        match=r"'ir_length' \(\d+\) exceeds the \d+-sample spacing between orders",
    ):
        ph.electroacoustics.swept_sine_distortion(
            rec, FS, f1=F1, f2=F2, duration_s=SECONDS, ir_length=1 << 16
        )
    # "Lengthen the sweep" alone also matches the too-short-to-synchronize
    # refusal above, which ends with the same advice.
    with pytest.raises(
        ValueError, match=r"the harmonic windows would be \d+ samples long"
    ):
        # So many orders that the two closest arrivals are < 16 samples
        # apart and no usable window exists.
        ph.electroacoustics.swept_sine_distortion(
            rec, FS, f1=F1, f2=F2, duration_s=SECONDS, n_harmonics=2500
        )


def test_farina_rejects_orders_beyond_the_sweep_ratio() -> None:
    """Orders arriving beyond the anticausal span must raise, not wrap.

    With f2/f1 = 2 the order-3 arrival L*ln(3) exceeds the sweep duration:
    in the linear Farina deconvolution its window would wrap onto the
    causal linear response and read back a spurious copy of H1.
    """
    fs, f1, f2, seconds = 48000, 1000.0, 2000.0, 1.0
    x = ph.room.sweep_signal(fs, f1, f2, seconds)
    rec = np.concatenate([x, np.zeros(4096)])
    with pytest.raises(
        ValueError,
        match=r"method='farina' can only separate orders up to the sweep frequency ratio",
    ):
        ph.electroacoustics.swept_sine_distortion(
            rec,
            fs,
            f1=f1,
            f2=f2,
            duration_s=seconds,
            method="farina",
            n_harmonics=3,
            ir_length=1024,
        )
    # The synchronized path handles the same request: absent orders read
    # only the deconvolution floor, never a copy of the linear response.
    xs = ph.electroacoustics.synchronized_sweep_signal(fs, f1, f2, seconds)
    res = ph.electroacoustics.swept_sine_distortion(
        xs, fs, f1=f1, f2=f2, duration_s=seconds, n_harmonics=3, ir_length=1024
    )
    band = (res.frequencies > 1.2 * f1) & (res.frequencies < 1.8 * f2)
    assert float(np.max(np.abs(res.harmonic_responses[2][band]))) < 0.05


def test_farina_window_overrun_blames_the_window_not_the_ratio() -> None:
    """When the order fits but its window does not, the message says so."""
    fs, f1, seconds = 48000, 500.0, 1.0
    f2 = f1 * float(np.e)  # ratio e: the order-2 arrival itself fits
    x = ph.room.sweep_signal(fs, f1, f2, seconds)
    rec = np.concatenate([x, np.zeros(65536)])
    with pytest.raises(ValueError, match="window around the order-2 arrival"):
        ph.electroacoustics.swept_sine_distortion(
            rec,
            fs,
            f1=f1,
            f2=f2,
            duration_s=seconds,
            method="farina",
            n_harmonics=2,
            ir_length=32768,
        )


def test_explicit_ir_length_below_minimum_has_its_own_message() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    with pytest.raises(ValueError, match="'ir_length' must be at least"):
        ph.electroacoustics.swept_sine_distortion(
            x, FS, f1=F1, f2=F2, duration_s=SECONDS, ir_length=8
        )


def test_ir_length_explicit_and_windows_centered() -> None:
    x = ph.electroacoustics.synchronized_sweep_signal(FS, F1, F2, SECONDS)
    res = ph.electroacoustics.swept_sine_distortion(
        _polynomial_recording(x),
        FS,
        f1=F1,
        f2=F2,
        duration_s=SECONDS,
        n_harmonics=3,
        ir_length=2048,
    )
    assert res.harmonic_irs.shape == (3, 2048)
    # Each memoryless harmonic IR peaks at its window centre (the
    # band-limited pulse can lean a couple of samples).
    for row in res.harmonic_irs:
        assert abs(int(np.argmax(np.abs(row))) - 1024) <= 3


# ---------------------------------------------------------------------------
# Result construction guards
# ---------------------------------------------------------------------------


def test_distortion_ratios_are_pinned_on_the_excitation_frequency_axis() -> None:
    """The per-order ratios run along axis 1 of the excitation axis.

    Nothing inside the package pairs ``distortion_ratios`` with
    ``thd_frequencies``, so a row of another length reaches whoever plots the
    two together and mispairs every point: with the first column dropped, the
    ratio read at ``thd_frequencies[100]`` is the one measured at
    ``thd_frequencies[101]``.
    """
    res = _analyze()
    shifted = res.distortion_ratios[:, 1:]
    with pytest.raises(
        ValueError, match=r"'distortion_ratios \(axis 1\)'.*per excitation frequency"
    ):
        dataclasses.replace(res, distortion_ratios=shifted)


def test_a_response_matrix_short_of_its_irs_and_delays_is_refused() -> None:
    """``n_harmonics`` is read off ``harmonic_responses`` alone.

    A matrix short of a row shrinks the reported order count instead of
    disagreeing with anything, leaving ``harmonic_irs`` and ``delays`` still
    listing the orders that were dropped.
    """
    res = _analyze()
    missing_top_order = res.harmonic_responses[:-1]
    with pytest.raises(ValueError, match=r"'harmonic_responses'.*per harmonic order"):
        dataclasses.replace(res, harmonic_responses=missing_top_order)


# ---------------------------------------------------------------------------
# .plot() renderer
# ---------------------------------------------------------------------------


def test_plot_two_panels_and_external_ax() -> None:
    res = _analyze()
    axes = res.plot()
    assert len(axes) == 2
    plt.close("all")
    _fig, ext = plt.subplots()
    assert res.plot(ax=ext) is ext
    plt.close("all")


# ---------------------------------------------------------------------------
# Follow-ups: harmonic images, constant records, bands without a frequency
# ---------------------------------------------------------------------------

#: ``x - 36 x^2 + 32 x^4`` has ``|H2| = 2`` and ``|H4| = 4`` over ``H1 = 1``.
_DOMINANT_BAND = (20.0, 6000.0)


def _dominant_result(
    record: np.ndarray, method: str
) -> ph.electroacoustics.SweptSineDistortionResult:
    return ph.electroacoustics.swept_sine_distortion(
        record,
        FS,
        f1=_DOMINANT_BAND[0],
        f2=_DOMINANT_BAND[1],
        duration_s=2.0,
        method=method,
    )


def _dominant_record(method: str, delay: int) -> np.ndarray:
    generate = (
        ph.room.sweep_signal
        if method == "farina"
        else ph.electroacoustics.synchronized_sweep_signal
    )
    sweep = generate(FS, *_DOMINANT_BAND, 2.0)
    response = sweep - 36.0 * sweep**2 + 32.0 * sweep**4
    return np.concatenate([np.zeros(delay), response, np.zeros(FS)])


@_METHODS
def test_harmonics_above_the_fundamental_in_place_are_read(method: str) -> None:
    """The aligned record: ``H4`` is the strongest arrival, ``H1`` the start."""
    res = _dominant_result(_dominant_record(method, 0), method)
    ratios = _at(res.frequencies, np.abs(res.harmonic_responses[1]), 200.0)
    h1 = _at(res.frequencies, np.abs(res.harmonic_responses[0]), 200.0)
    assert abs(ratios / h1) == pytest.approx(2.0, rel=0.05)


@_METHODS
def test_a_delay_onto_the_second_order_of_dominant_harmonics_is_refused(
    method: str,
) -> None:
    """The same record one second-order advance late.

    ``H2`` of the delayed direct sound sits on the first sample and ``H4``
    in the window of order 2, the strongest arrival: the start is the direct
    sound one advance later, and the record is refused, not read with ``H2``
    taken for ``H1``.
    """
    advance = _dominant_result(_dominant_record(method, 0), method).delays[1]
    record = _dominant_record(method, round(advance * FS))
    with pytest.raises(
        ValueError,
        match=r"may start 0\.24\d s .* may be the order-2 image of a direct sound "
        r"that late\. When a harmonic is stronger than the fundamental",
    ):
        _dominant_result(record, method)


def _reverberant_record(duration_s: float) -> np.ndarray:
    """``x + 3 x^2`` in a room of 2 s whose tail holds ten times the direct sound.

    The tail is Gaussian noise decaying 60 dB in 2 s from 1 ms on, with a
    fixed seed, and no discrete reflection.
    """
    rng = np.random.default_rng(0)
    t = np.arange(round(2.4 * FS)) / FS
    tail = rng.standard_normal(t.size) * np.exp(-6.9 * t / 2.0)
    tail[:48] = 0.0
    tail *= np.sqrt(10.0 / np.sum(tail**2))
    tail[0] = 1.0
    sweep = ph.electroacoustics.synchronized_sweep_signal(
        FS, *_DOMINANT_BAND, duration_s
    )
    response = np.concatenate([sweep + 3.0 * sweep**2, np.zeros(4 * FS)])
    return fftconvolve(response, tail)[: response.size]


def test_a_reverberant_record_with_a_dominant_harmonic_is_ambiguous() -> None:
    """The aligned record whose reverberation 10 dB above the direct sound reaches
    an advance: the arrival in the window of ``H1`` may be the order-2 image of
    a direct sound that late, and the refusal says so and to lengthen the sweep.
    """
    record = _reverberant_record(2.0)
    with pytest.raises(
        ValueError,
        match=r"may be the order-2 image .* if it does, lengthen the sweep",
    ):
        ph.electroacoustics.swept_sine_distortion(
            record,
            FS,
            f1=_DOMINANT_BAND[0],
            f2=_DOMINANT_BAND[1],
            duration_s=2.0,
        )


def test_a_longer_sweep_reads_the_reverberant_record() -> None:
    """At 4 s the same room is read, with the direct sound on the first sample."""
    res = ph.electroacoustics.swept_sine_distortion(
        _reverberant_record(4.0),
        FS,
        f1=_DOMINANT_BAND[0],
        f2=_DOMINANT_BAND[1],
        duration_s=4.0,
    )
    half = res.harmonic_irs.shape[1] // 2
    assert int(np.argmax(np.abs(res.harmonic_irs[0]))) == half


@_METHODS
@pytest.mark.parametrize("remove_dc", [True, False])
@pytest.mark.parametrize("value", [0.1, 0.7, -0.2])
def test_a_constant_record_is_refused(
    method: str, value: float, *, remove_dc: bool
) -> None:
    """Taking the mean off 0.1 leaves a rounding residue, which is no response."""
    record = np.full(3 * FS, value)
    with pytest.raises(ValueError, match=r"'recorded' is silent or constant"):
        ph.electroacoustics.swept_sine_distortion(
            record,
            FS,
            f1=_START_BAND[0],
            f2=_START_BAND[1],
            duration_s=_START_SECONDS,
            method=method,
            remove_dc=remove_dc,
        )


def test_a_band_with_no_frequency_of_the_deconvolution_is_refused() -> None:
    """A 0.2 s sweep from 1 Hz to 1.2 Hz: 0.73 Hz apart, no frequency in it."""
    sweep = ph.electroacoustics.synchronized_sweep_signal(FS, 1.0, 1.2, 0.2)
    record = np.concatenate([sweep + 0.1 * sweep**2, np.zeros(sweep.size)])
    with pytest.raises(ValueError, match=r"from 1 Hz to 1\.2 Hz .* holds none of them"):
        ph.electroacoustics.swept_sine_distortion(
            record, FS, f1=1.0, f2=1.2, duration_s=0.2, n_harmonics=2
        )


def test_a_narrow_band_refusal_names_no_window_the_farina_span_refuses() -> None:
    """The octave of 1 kHz to 2001 Hz read by ``"farina"`` in 96 samples.

    The band asks for 276 samples, and the anticausal span of the Farina
    deconvolution leaves room for 136: the refusal says to widen the band or
    lengthen the sweep, not to pass a window the next call refuses.
    """
    band = (1000.0, 2001.0)
    record = _narrow_record(band, "farina")
    with pytest.raises(ValueError, match=r"no 'ir_length' this sweep leaves room"):
        _narrow_result(record, band, "farina", 96)


def test_a_narrow_band_refusal_names_a_window_with_a_thd_frequency() -> None:
    """1 kHz to 2010 Hz by ``"farina"`` in 96 samples.

    274 samples resolve the start, but the THD grid of 1000 Hz to 1005 Hz
    holds no frequency of a window shorter than 287: the refusal names 287,
    and that window reads the record.
    """
    band = (1000.0, 2010.0)
    record = _narrow_record(band, "farina")
    with pytest.raises(ValueError, match=r"'ir_length' of 287"):
        _narrow_result(record, band, "farina", 96)
    res = _narrow_result(record, band, "farina", 287)
    assert res.thd_frequencies.size > 0


def test_a_narrow_band_refusal_names_a_window_whose_thd_grid_the_call_reads() -> None:
    """1990 Hz to 3200 Hz at 8 kHz by ``"synchronized"`` in 16 samples.

    The THD grid runs from 1990 Hz to ``fs / 4``, 2000 Hz. Counted as
    ``2000 * 44 / 8000``, a window of 44 samples holds a bin there, but the
    frequency it is read at comes out as 2000.0000000000002 Hz, past the grid,
    and that window is refused for an empty grid: the refusal names 48, and
    that window reads the record.
    """
    fs, band = 8000.0, (1990.0, 3200.0)
    sweep = ph.electroacoustics.synchronized_sweep_signal(fs, *band, 1.0)
    record = np.concatenate([sweep + 0.1 * sweep**2, np.zeros(int(fs))])

    def read(ir_length: int) -> ph.electroacoustics.SweptSineDistortionResult:
        return ph.electroacoustics.swept_sine_distortion(
            record,
            fs,
            f1=band[0],
            f2=band[1],
            duration_s=1.0,
            n_harmonics=2,
            ir_length=ir_length,
        )

    with pytest.raises(ValueError, match=r"'ir_length' of 48 "):
        read(16)
    for empty in (44, 49):
        with pytest.raises(ValueError, match=r"THD grid \[1990, 2000\] Hz is empty"):
            read(empty)
    assert read(48).thd_frequencies.size > 0


def _eight_khz_record(
    band: tuple[float, float], duration_s: float, delay: int
) -> np.ndarray:
    sweep = ph.electroacoustics.synchronized_sweep_signal(8000.0, *band, duration_s)
    response = sweep + 0.1 * sweep**2
    return np.concatenate([np.zeros(delay), response, np.zeros(8000)])


def test_a_thd_grid_of_one_frequency_names_the_window_that_reads_it() -> None:
    """2000 Hz to 3200 Hz at 8 kHz: the THD grid is the one frequency 2000 Hz.

    A window of 48 samples has a bin on it and reads the record, and the
    refusal of 16 samples names it, not a band to widen.
    """
    band = (2000.0, 3200.0)
    record = _eight_khz_record(band, 1.0, 0)

    def read(ir_length: int) -> ph.electroacoustics.SweptSineDistortionResult:
        return ph.electroacoustics.swept_sine_distortion(
            record,
            8000.0,
            f1=band[0],
            f2=band[1],
            duration_s=1.0,
            n_harmonics=2,
            ir_length=ir_length,
        )

    with pytest.raises(ValueError, match=r"'ir_length' of 48 or widen the band"):
        read(16)
    assert read(48).thd_frequencies.tolist() == [2000.0]


def test_a_record_late_past_every_window_is_refused_without_reading_each(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """1990 Hz to 3200 Hz at 8 kHz over 1.7 s, the record 20000 samples late.

    No window the call takes, up to 19 840 samples, reaches the start. The first
    one read says so for every longer one, so the refusal reads three windows,
    not each of the 19 506 the THD grid leaves.
    """
    from phonometry.electroacoustics import swept_sine

    band = (1990.0, 3200.0)
    reads = []
    onset = swept_sine._linear_response_onset

    def counted(*args: object) -> object:
        reads.append(args[3])
        return onset(*args)

    record = _eight_khz_record(band, 1.7, 20000)
    monkeypatch.setattr(swept_sine, "_linear_response_onset", counted)
    with pytest.raises(ValueError, match=r"no 'ir_length' this sweep leaves room"):
        ph.electroacoustics.swept_sine_distortion(
            record,
            8000.0,
            f1=band[0],
            f2=band[1],
            duration_s=1.7,
            n_harmonics=2,
            ir_length=16,
        )
    assert len(reads) <= 3


def test_an_image_too_late_to_name_its_order_is_refused_as_an_image() -> None:
    """A dominant ``H4`` over a 0.05 s sweep, and the same sweep again 11 s on.

    The second sweep lies 528 000 samples after the first, past the advance of
    every order a sample from the next (720 at this rate), and where the
    order an advance that long names, :math:`e^{733}`, is no floating-point
    number: the call refuses the record as a possible harmonic image.
    """
    band = (200.0, 6000.0)
    sweep = ph.electroacoustics.synchronized_sweep_signal(FS, *band, 0.05)
    response = sweep - 36.0 * sweep**2 + 32.0 * sweep**4
    gap = 11 * FS
    record = np.zeros(gap + response.size + FS)
    record[: response.size] += response
    record[gap : gap + response.size] += 0.5 * response
    with pytest.raises(ValueError, match=r"may be a harmonic image of a direct sound"):
        ph.electroacoustics.swept_sine_distortion(
            record, FS, f1=band[0], f2=band[1], duration_s=0.05
        )


@pytest.mark.parametrize(
    ("record", "amplitude"),
    [(np.full(3 * FS, 1e308), 0.5), (np.linspace(1e-320, 2e-320, 3 * FS), 1e10)],
    ids=["overflows-to-infinity", "underflows-to-zero"],
)
def test_a_record_constant_once_referenced_to_the_amplitude_is_refused(
    record: np.ndarray, amplitude: float
) -> None:
    """``1e308 / 0.5`` is infinite everywhere, and subnormals over 1e10 are zero."""
    with pytest.raises(ValueError, match=r"'recorded' is silent or constant"):
        ph.electroacoustics.swept_sine_distortion(
            record,
            FS,
            f1=_START_BAND[0],
            f2=_START_BAND[1],
            duration_s=_START_SECONDS,
            amplitude=amplitude,
        )


def _named_ir_length(
    method: str, band: tuple[float, float], duration_s: float, ir_length: int
) -> tuple[np.ndarray, int]:
    """``x + 0.1 x^2`` over ``band``, and the ``ir_length`` its refusal names."""
    generate = (
        ph.room.sweep_signal
        if method == "farina"
        else ph.electroacoustics.synchronized_sweep_signal
    )
    sweep = generate(FS, *band, duration_s)
    record = np.concatenate([sweep + 0.1 * sweep**2, np.zeros(FS // 2)])
    with pytest.raises(ValueError, match=r"'ir_length' of \d+") as refused:
        _short_band_result(record, method, band, duration_s, ir_length)
    named = re.search(r"'ir_length' of (\d+)", str(refused.value))
    assert named is not None
    return record, int(named.group(1))


def _short_band_result(
    record: np.ndarray,
    method: str,
    band: tuple[float, float],
    duration_s: float,
    ir_length: int,
) -> ph.electroacoustics.SweptSineDistortionResult:
    return ph.electroacoustics.swept_sine_distortion(
        record,
        FS,
        f1=band[0],
        f2=band[1],
        duration_s=duration_s,
        method=method,
        n_harmonics=2,
        ir_length=ir_length,
    )


@pytest.mark.parametrize(
    ("band", "duration_s", "missed"),
    [((1000.0, 2020.0), 0.5, 246), ((250.0, 505.0), 1.0, 968)],
)
def test_a_narrow_band_refusal_names_a_window_that_reads_the_record(
    band: tuple[float, float], duration_s: float, missed: int
) -> None:
    """The length an ideal band asks for still read the start outside.

    The deconvolved arrival rings further than an impulse limited to the
    band, and ``missed`` samples were refused again: the length named is
    checked against the record and reads it.
    """
    record, named = _named_ir_length("synchronized", band, duration_s, 64)
    assert named > missed
    res = _short_band_result(record, "synchronized", band, duration_s, named)
    assert res.thd_frequencies.size > 0


@_METHODS
def test_a_delay_of_half_what_an_odd_window_holds_is_not_advised(method: str) -> None:
    """3071 samples hold 1536 from the first sample on, so 768 keep half of them.

    Each window keeps less than half only one sample later, and the warning
    comes there, not at a delay that keeps exactly half.
    """
    sweep = _start_sweep(method)

    def read(delay: int) -> ph.electroacoustics.SweptSineDistortionResult:
        return ph.electroacoustics.swept_sine_distortion(
            np.concatenate([np.zeros(delay), sweep, np.zeros(FS)]),
            FS,
            f1=_START_BAND[0],
            f2=_START_BAND[1],
            duration_s=_START_SECONDS,
            method=method,
            ir_length=3071,
        )

    with warnings.catch_warnings():
        warnings.simplefilter("error", ph.electroacoustics.SweptSineWarning)
        read(768)
    with pytest.warns(
        ph.electroacoustics.SweptSineWarning, match=r"starts 0\.016 s .* keeps 0\.016 s"
    ):
        read(769)


@pytest.mark.parametrize(("reflection_s", "ir_length"), [(0.355, None), (0.379, 2048)])
def test_a_four_second_sweep_takes_a_reflection_up_to_its_own_limit(
    reflection_s: float, ir_length: int | None
) -> None:
    """``"farina"`` at 4 s reads 4096 samples, and its limit is 0.359 s.

    The 0.1 s per added second holds with ``ir_length`` held: with 2048
    samples the limit is 0.380 s.
    """
    sweep = ph.room.sweep_signal(FS, *_START_BAND, 2.0 * _START_SECONDS)
    res = ph.electroacoustics.swept_sine_distortion(
        _reflected(sweep, reflection_s),
        FS,
        f1=_START_BAND[0],
        f2=_START_BAND[1],
        duration_s=2.0 * _START_SECONDS,
        method="farina",
        ir_length=ir_length,
    )
    thd = _at(res.thd_frequencies, res.thd_ratio, 1000.0).real
    assert thd == pytest.approx(_START_THD, abs=5e-4)


def test_a_four_second_sweep_refuses_a_reflection_past_its_limit() -> None:
    """0.362 s is past the 0.359 s of the 4096 samples a 4 s sweep reads."""
    sweep = ph.room.sweep_signal(FS, *_START_BAND, 2.0 * _START_SECONDS)
    record = _reflected(sweep, 0.362)
    with pytest.raises(ValueError, match=r"starts 0\.362 s .* more than 0\.359 s"):
        ph.electroacoustics.swept_sine_distortion(
            record,
            FS,
            f1=_START_BAND[0],
            f2=_START_BAND[1],
            duration_s=2.0 * _START_SECONDS,
            method="farina",
        )
