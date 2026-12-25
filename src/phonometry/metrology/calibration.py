#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Calibration utilities for mapping digital signals to physical SPL levels."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, overload

import numpy as np

from .._internal.boundary import settled
from .._internal.resolve import SignalInput, resolve_optional_fs, resolve_samples
from .._internal.validation import real_array, real_number, require_scalar
from .._internal.warnings import PhonometryWarning, advisories_held, warn_caller
from .reference_values import REFERENCE_VALUES
from .sound_calibrator import _designation, _fluctuation_limit_db

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from .._internal.signal import Signal
    from .sound_calibrator import CalibratorClass

__all__ = [
    "CalibrationWarning",
    "sensitivity",
]

# Minimum sample count for the Hann-windowed coherent (Goertzel) tone
# estimate; a shorter take falls back to broadband RMS.
_MIN_COHERENT_SAMPLES = 4
# Frames of a steady tone hold one level, even when they cut its periods: nine
# in ten are at least half the mean power. The instants of a tone are not, as it
# passes through zero. The weakest frame says less: the noise of a take moves it
# further down the more frames there are.
_FRAME_POWER_QUANTILE = 0.1
_MIN_FRAME_POWER_RATIO = 0.5
# What a tone leaves of the recurrence its samples follow is nothing along
# time, and the noise of the take otherwise. Across the channels of a take it
# is of the order of the tone, and many times what it is along time. Across the
# frames of a take it is what it is along them, or up to three times less where
# the frames hold whole periods and the noise is all there is to it.
_MIN_CHANNEL_RESIDUE = 0.25
_MIN_CHANNEL_RESIDUE_RATIO = 3.0
#: Reference sound pressure in air, 20 µPa (ISO 1683:2015 Table 1).
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value


class CalibrationWarning(PhonometryWarning):
    """The calibration reference recording looks unreliable."""


@overload
def sensitivity(
    reference_signal: Signal,
    target_spl: float = ...,
    reference_pressure_pa: float = ...,
    fs: float | None = ...,
    *,
    validate: bool = ...,
    max_fluctuation_db: float | None = ...,
    frequency: float = ...,
    calibrator_class: CalibratorClass = ...,
    narrowband: bool = ...,
) -> float: ...


@overload
def sensitivity(
    reference_signal: SignalInput,
    target_spl: float = ...,
    reference_pressure_pa: float = ...,
    *,
    fs: float,
    validate: bool = ...,
    max_fluctuation_db: float | None = ...,
    frequency: float = ...,
    calibrator_class: CalibratorClass = ...,
    narrowband: bool = ...,
) -> float: ...


@overload
def sensitivity(
    reference_signal: SignalInput,
    target_spl: float,
    reference_pressure_pa: float,
    fs: float,
    *,
    validate: bool = ...,
    max_fluctuation_db: float | None = ...,
    frequency: float = ...,
    calibrator_class: CalibratorClass = ...,
    narrowband: bool = ...,
) -> float: ...


@overload
def sensitivity(
    reference_signal: SignalInput,
    target_spl: float = ...,
    reference_pressure_pa: float = ...,
    fs: float | None = ...,
    *,
    validate: bool = ...,
    max_fluctuation_db: float | None = ...,
    frequency: float = ...,
    calibrator_class: CalibratorClass = ...,
    narrowband: Literal[False] = ...,
) -> float: ...


def sensitivity(
    reference_signal: SignalInput,
    target_spl: float = 94.0,
    reference_pressure_pa: float = _P0,
    fs: float | None = None,
    *,
    validate: bool = True,
    max_fluctuation_db: float | None = None,
    frequency: float = 1000.0,
    calibrator_class: CalibratorClass = "1",
    narrowband: bool = False,
) -> float:
    r"""The calibration factor (multiplier) that converts digital units
    to Pascals based on a reference recording (e.g., 1kHz @ 94dB).

    When ``fs`` is provided (and ``validate`` is True), the recording's
    stability is checked the way IEC 60942:2017 specifies for the calibrator
    itself (5.3.3): levels are measured with time-weighting F and the
    *short-term level fluctuation* (the absolute difference between each of
    the maximum and minimum levels and the mean level) must not exceed the
    Table 2 acceptance limit for the calibrator's class and nominal frequency,
    read from :data:`~phonometry.metrology.FLUCTUATION_ACCEPTANCE_LIMITS_DB`.
    For class 1 that is 0.07 dB at and above 160 Hz, relaxed to 0.10 dB above
    63 Hz and below 160 Hz, and to 0.20 dB for the 31.5-63 Hz row where the F
    time-weighting itself ripples; class LS is held to 0.03 dB and class 2 to
    0.15 dB. Where Table 2 gives the class no limit (outside 31.5 Hz to 16 kHz
    for class 1, outside 160 Hz to 1.25 kHz for LS and 2) the strictest limit
    of the class's column applies. A larger fluctuation usually means a badly
    coupled microphone or handling noise in the recording, which would
    silently corrupt every calibrated level; a :class:`CalibrationWarning` is
    emitted.

    One factor is returned whatever the take holds. Over several channels it
    is the factor of their pooled power, the mean of the mean squares, which is
    the factor of each channel while they all sit at one level and of none of
    them otherwise: with the tone in one channel of two and silence in the
    other it is 3.01 dB too high. A :class:`CalibrationWarning` is therefore
    emitted when the levels of the channels differ by more than the limit the
    fluctuation is held to, or one of them is silent. The levels compared are
    those the factor is made of, the tone's own with ``narrowband``. That
    check needs no rate and runs without ``fs`` and with ``validate=False``
    too, since it asks what the number can stand for, not whether the tone was
    steady. To calibrate an array, call this function once per channel, on the
    take in which the calibrator was coupled to it, and scale each channel by
    its own factor. A channel indexed from a :class:`phonometry.io.Signal` is
    a bare array that has left the rate behind, so give it again:
    ``sensitivity(take[0], fs=take.fs)``.

    .. note:: IEC 60942 certifies calibrators over 60 s of operation sampled
       at least 30 times; this check applies the same criterion to whatever
       settled portion of the recording is available (>= 1 s after the 1 s
       integrator attack).

    :param reference_signal: Recording of the calibration tone. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately **not** applied, because this function is
        what produces such a factor and folding an existing one in would
        calibrate the calibration. Several channels come as ``(channels,
        samples)``, the layout of the library. In a take laid out ``(samples,
        channels)``, as many file readers hand one over, each column is read
        as a channel. The rows of a take cut into frames, ``(frames,
        samples)``, are told from those by their levels, which are alike, and
        by the tone that each of them holds.
    :param target_spl: The known SPL level of the calibrator (default 94 dB).
    :param reference_pressure_pa: Reference pressure (default 20 microPascals).
    :param fs: Sample rate of the recording in Hz. Required for the
        stability validation; without it the check is skipped. A
        :class:`~phonometry.io.Signal` supplies it, so a read take gets the
        validation for free, and an explicit value that disagrees raises.
    :param validate: If True (default) and ``fs`` is given, warn when the
        recording's short-term level fluctuation exceeds the limit. The
        comparison of the channels of a take does not depend on it.
    :param max_fluctuation_db: Explicit fluctuation limit in dB. Default
        (None) resolves the IEC 60942:2017 Table 2 limit for
        ``calibrator_class`` at ``frequency``. The levels of the channels of a
        take are compared against the same limit.
    :param frequency: Nominal frequency of the calibration tone in Hz
        (default 1000.0), used to select the Table 2 row.
    :param calibrator_class: The calibrator's class designation, ``"LS"``,
        ``"LS/M"``, ``"1"`` (default), ``"1/M"`` or ``"2"``
        (IEC 60942:2017 Table 1), used to select the Table 2 column.
    :param narrowband: If True (requires the rate, as ``fs`` or carried by a
        :class:`~phonometry.io.Signal`), estimate the tone level with
        a coherent single-frequency (Goertzel) detector locked to the tone
        near ``frequency`` instead of the full-band RMS. This rejects
        broadband hum/noise in the reference take, which otherwise inflates
        the RMS and shrinks the factor by
        :math:`-10 \log_{10}(1 + 1/\mathrm{SNR})` (about
        -0.44 dB at 20 dB SNR), silently biasing every subsequent level.
        The default (False) keeps the exact legacy broadband-RMS behaviour;
        enable it for noisy coupler recordings. Each channel of a take is
        detected on its own.
    :return: Calibration factor (sensitivity multiplier), one for the take.
    :raises ValueError: if the take is empty or silent, or ``narrowband`` is
        asked for without the rate.
    :raises TypeError: if ``calibrator_class`` is not a text, or ``frequency``,
        ``reference_pressure_pa``, ``target_spl`` or ``fs`` is not a single
        number.
    :warns CalibrationWarning: if the channels of the take sit at different
        levels or one of them is silent, so that one factor cannot serve them;
        with the rate and ``validate``, if the level of the tone fluctuates
        beyond the limit or the take is too short to tell.
    """
    require_scalar(frequency, "frequency")
    require_scalar(reference_pressure_pa, "reference_pressure_pa")
    require_scalar(target_spl, "target_spl")
    fs = resolve_optional_fs(reference_signal, fs)
    # calibrate=False: this function *derives* the digital-to-pascal factor
    # from a calibrator take, so scaling the samples by a factor the object
    # already carries would fold the old calibration into the new one.
    signal_arr = np.asarray(
        resolve_samples(reference_signal, calibrate=False, name="reference_signal"),
        dtype=np.float64,
    )
    if signal_arr.size == 0:
        msg = "Reference signal is empty, cannot calibrate."
        raise ValueError(msg)
    take = _channels_along_time(signal_arr)
    frames = take.reshape(-1, take.shape[-1])
    if narrowband:
        if fs is None:
            msg = "narrowband tone estimation requires 'fs'."
            raise ValueError(msg)
        frame_rms = np.array(
            [_narrowband_tone_rms(frame, fs, frequency) for frame in frames]
        )
        # The same pooled power the broadband estimate takes.
        rms_ref = float(np.sqrt(np.mean(np.square(frame_rms))))
    else:
        frame_rms = np.sqrt(np.mean(frames**2, axis=-1))
        rms_ref = float(np.sqrt(np.mean(signal_arr**2)))
    if rms_ref == 0:
        msg = "Reference signal is silent, cannot calibrate."
        raise ValueError(msg)

    designation = _designation(calibrator_class)
    limit = (
        max_fluctuation_db
        if max_fluctuation_db is not None
        else _fluctuation_limit_db(frequency, designation)
    )
    frame_power = np.square(frame_rms).reshape(take.shape[:-1])
    channel_rms = np.sqrt(np.mean(frame_power, axis=-1))
    # The stability check refuses a rate that is not positive, and that comes
    # before what the channels are advised on.
    with advisories_held():
        _advise_on_channel_levels(channel_rms, limit)
        if validate and fs is not None:
            _validate_reference_stability(frames, fs, limit)

    factor = (reference_pressure_pa * 10 ** (target_spl / 20)) / rms_ref
    return float(factor)


def _channels_along_time(signal_arr: NDArray[np.float64]) -> NDArray[np.float64]:
    """The take as ``(channels, frames, samples)``, however it was laid out.

    The longest axis is time, and the last one when it is the longest, the
    layout of the library. When another axis is longer, its rows are either
    frames the take was cut into or the samples of ``(samples, channels)``,
    and two things tell them apart. The rows of frames are alike in level,
    and those of single instants of a tone fall to nothing at each of its
    zeros, unless the channels hold it at phases that make up for one another,
    such as a sine and a cosine. And a frame holds the tone along the row,
    where the values of such channels follow one another in no such order.
    """
    take = np.atleast_1d(signal_arr)
    width = take.shape[-1]
    longest = max(take.shape)
    if width == longest:
        return take.reshape(-1, 1, width)
    rows = np.moveaxis(take, take.shape.index(longest), -2)
    rows = rows.reshape(-1, longest, width)
    if width >= _MIN_COHERENT_SAMPLES:
        power = np.mean(rows**2, axis=-1)
        low = np.quantile(power, _FRAME_POWER_QUANTILE, axis=-1)
        alike = np.all(low >= _MIN_FRAME_POWER_RATIO * np.mean(power, axis=-1))
        if alike and not _only_the_columns_hold_a_tone(rows):
            return rows
    return np.swapaxes(rows, -1, -2).reshape(-1, 1, longest)


def _only_the_columns_hold_a_tone(rows: NDArray[np.float64]) -> bool:
    """Whether the values follow a tone down the columns and not along the rows."""
    along_rows = _tone_residue(rows)
    down_columns = _tone_residue(np.swapaxes(rows, -1, -2))
    return (
        along_rows > _MIN_CHANNEL_RESIDUE
        and along_rows > _MIN_CHANNEL_RESIDUE_RATIO * down_columns
    )


def _tone_residue(rows: NDArray[np.float64]) -> float:
    """Energy a tone along the last axis leaves unexplained, over its own.

    The samples of a tone follow ``x[n + 1] + x[n - 1] = a x[n]``, with one
    ``a`` for its frequency whatever its level and phase. ``a`` is fitted to
    every row at once.
    """
    middle = rows[..., 1:-1]
    sides = rows[..., 2:] + rows[..., :-2]
    energy = float(np.sum(middle**2))
    if energy > 0.0:
        factor = float(np.sum(sides * middle)) / energy
        return float(np.sum((sides - factor * middle) ** 2)) / energy
    return 0.0


def _advise_on_channel_levels(
    channel_rms: NDArray[np.float64], limit_db: float
) -> None:
    """Warn if the channels of a take do not share the level one factor needs."""
    if channel_rms.size == 1:
        return
    if not np.all(channel_rms):
        finding = "at least one of them is silent"
    else:
        difference_db = 20.0 * np.log10(np.max(channel_rms) / np.min(channel_rms))
        if settled(difference_db) > limit_db:
            finding = (
                f"their levels differ by {difference_db:.2f} dB (limit "
                f"{limit_db:.2f} dB, the one the fluctuation of the tone is held to)"
            )
        else:
            return
    warn_caller(
        f"The calibration take has {channel_rms.size} channels and one factor "
        f"cannot serve them all: {finding}. The factor returned is that of their "
        "pooled power. Call sensitivity once per channel, on the take in which "
        "the calibrator was coupled to it, and scale each channel by its own "
        "factor; a channel indexed from a Signal is a bare array, so pass 'fs' "
        "again.",
        CalibrationWarning,
    )


def _validate_reference_stability(
    signal_arr: NDArray[np.float64], fs: float, max_fluctuation_db: float
) -> None:
    """Warn if the F-weighted level of the recording fluctuates too much."""
    from ..filters import time_weighting

    # The integrator attack lasts ~8*tau (1 s for F); we need at least
    # another second of settled envelope to assess the fluctuation.
    if signal_arr.shape[-1] < 2 * fs:
        warn_caller(
            "Calibration tone is shorter than 2 s: too short to validate its "
            "stability (IEC 60942 measures the generated level over 60 s). "
            "Record a longer, steady tone.",
            CalibrationWarning,
        )
        return
    envelope = time_weighting(signal_arr, fs, mode="fast")
    skip = int(1.0 * fs)
    steady = np.maximum(envelope[..., skip:], np.finfo(float).eps)
    levels = 10 * np.log10(steady)
    # IEC 60942:2017 5.3.3: |max - mean| and |min - mean| shall each not
    # exceed the limit. Computed per channel: channels may sit at different
    # (individually stable) levels, which must not read as fluctuation.
    mean = np.mean(levels, axis=-1, keepdims=True)
    deviation = np.max(np.abs(levels - mean), axis=-1)
    fluctuation = float(np.max(deviation))
    if fluctuation > max_fluctuation_db:
        warn_caller(
            f"Calibration tone level fluctuation is {fluctuation:.2f} dB "
            f"(limit {max_fluctuation_db:.2f} dB per IEC 60942:2017 Table 2). "
            "Check the microphone coupling and trim handling noise before "
            "trusting the resulting sensitivity.",
            CalibrationWarning,
        )


def _narrowband_tone_rms(
    signal_arr: NDArray[np.float64], fs: float, frequency: float
) -> float:
    r"""RMS amplitude of the calibration tone via coherent detection.

    A Hann-windowed single-frequency (Goertzel) detector locked to the tone
    near ``frequency`` recovers the tone RMS while rejecting broadband noise,
    which averages toward zero as :math:`1/\sqrt{N}` because it is
    incoherent with
    the detector. It takes one channel; the caller pools them. The nominal
    frequency is refined to the local
    spectral peak (parabolic interpolation) so calibrator frequency tolerance
    does not bias the estimate.
    """
    x = real_array(signal_arr, "signal_arr")
    n = x.size
    if n < _MIN_COHERENT_SAMPLES:
        # Too short for a coherent estimate; fall back to broadband RMS.
        return float(np.sqrt(np.mean(x**2)))
    window = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1.0 / fs)
    df = real_number(fs, "fs") / n
    magnitude = np.abs(np.fft.rfft(x * window))
    # Search a +/-10 % window around the nominal calibrator frequency so a
    # strong low-frequency hum cannot capture the peak estimate.
    in_range = (freqs >= 0.9 * frequency) & (freqs <= 1.1 * frequency)
    candidates = np.flatnonzero(in_range)
    if candidates.size:
        peak = int(candidates[int(np.argmax(magnitude[candidates]))])
    else:
        peak = int(np.argmax(magnitude[1:]) + 1) if magnitude.size > 1 else 0
    f0 = freqs[peak]
    if 1 <= peak < magnitude.size - 1:
        a, b, c = magnitude[peak - 1], magnitude[peak], magnitude[peak + 1]
        denom = a - 2.0 * b + c
        # Skip parabolic refinement on a degenerate flat-top peak. Guard the
        # denominator against being negligible relative to the bin magnitudes
        # involved rather than testing exact float equality (which the
        # SonarCloud quality gate flags): a genuine tone gives denom of order
        # the peak magnitude, so normal-tone behaviour is unchanged.
        if abs(denom) > 1e-12 * max(a, b, c, np.finfo(np.float64).tiny):
            delta = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5))
            f0 = (peak + delta) * df
    idx = np.arange(n)
    demod = np.exp(-2j * np.pi * f0 * idx / fs)
    amplitude = np.sum(x * window * demod) / np.sum(window)
    return float(np.sqrt(2.0) * np.abs(amplitude))
