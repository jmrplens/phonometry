#  Copyright (c) 2026. Jose Manuel Requena Plens
"""A swept-sine response is read as far as its recording holds the sweep.

A linear deconvolution (ISO 18233:2006, B.5) of a recording of N samples by
a sweep of M returns, at each lag, the response to the part of the sweep the
recording still holds there: all of it up to the lag N - M + 1, and past it
less of it, band after band as the sweep leaves each band, down to a tail
that reads as a long decay. Of a long sweep, "the final gap only shall
accommodate the reverberation at the highest frequencies", since "all the
lower frequency components arrive while the excitation signal is still
sweeping upwards" (B.2). The result of
:func:`phonometry.room.impulse_response` carries its reference and the length
of the recording, and the room functions read each band of it only as far as
the recording still holds nine tenths of what the reference played in that
band.

Validation strategy: synthetic rooms of known reverberation time (white
noise under an exponential envelope with a direct sound, 50 ms of silence
before it), each recorded through a sweep of :func:`sweep_signal` with noise
a stated number of decibels under the sweep part of the take, deconvolved and
read against the response itself (``clean``). The values the object loses
against its bare array are declared at the end, each with its cause.
"""

from __future__ import annotations

import functools
import math
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from scipy import signal
from signal_contract import assert_same

from phonometry import room
from phonometry.room import _decay

FS = 48000

OCTAVES = (63.0, 8000.0)

DATA = Path(__file__).resolve().parents[1] / "data" / "rir" / "openair" / "theatre41"


@functools.cache
def _room(decay_s: float, seed: int, length: float = 3.0) -> np.ndarray:
    """A room of reverberation time ``decay_s``: 50 ms of silence, then its response."""
    rng = np.random.default_rng(seed)
    n = int(length * decay_s * FS)
    response = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS / decay_s)
    response[0] = 10.0
    return np.concatenate([np.zeros(int(0.05 * FS)), response])


@functools.cache
def _sweep(seconds: float) -> np.ndarray:
    return room.sweep_signal(FS, 20.0, 20000.0, seconds)


def _noise(size: int, seed: int, colour: str) -> np.ndarray:
    """Unit-variance noise, white or pink."""
    noise = np.random.default_rng(seed).standard_normal(size)
    if colour == "white":
        return noise
    spectrum = np.fft.rfft(noise)
    frequency = np.fft.rfftfreq(size, 1.0 / FS)
    frequency[0] = frequency[1]
    noise = np.fft.irfft(spectrum / np.sqrt(frequency), size)
    return noise / np.std(noise)


def _take(
    response: np.ndarray,
    excitation: np.ndarray,
    silence_s: float,
    snr_db: float | None,
    seed: int,
    colour: str = "white",
) -> np.ndarray:
    """The recording of ``excitation`` through ``response``, stopped ``silence_s`` after it.

    With noise ``snr_db`` under the rms of the part of the take the sweep
    plays in, or none.
    """
    played = excitation[: np.flatnonzero(excitation)[-1] + 1]
    size = played.size + int(round(silence_s * FS))
    take = signal.fftconvolve(played, response)[:size]
    take = np.concatenate([take, np.zeros(size - take.size)])
    if snr_db is None:
        return take
    level = np.sqrt(np.mean(take[: played.size] ** 2)) * 10.0 ** (-snr_db / 20.0)
    return take + level * _noise(size, seed, colour)


def _read(
    response: object, limits: tuple[float, float] | None = OCTAVES, **kwargs: object
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """room_parameters of a response, and the advisories it raised."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(response, FS, limits=limits, **kwargs)
    assert all(issubclass(w.category, room.RoomAcousticsWarning) for w in caught)
    return result, [str(w.message) for w in caught]


def _deviation(read: np.ndarray, clean: np.ndarray) -> np.ndarray:
    return np.abs(np.asarray(read) / np.asarray(clean) - 1.0)


# --------------------------------------------------------------------------
# What the result carries
# --------------------------------------------------------------------------
def test_the_result_carries_its_reference_and_the_length_of_the_recording() -> None:
    sweep = _sweep(1.0)
    take = _take(_room(0.2, 1), sweep, 0.5, 60.0, 1)
    for method, extra in (("spectral", {}), ("farina", {"f_range": (20.0, 20000.0)})):
        result = room.impulse_response(take, sweep, FS, method=method, **extra)
        assert result.n_recorded_samples == take.size
        assert np.array_equal(result.reference, sweep)
        assert not result.reference.flags.writeable
        short = room.impulse_response(
            take, sweep, FS, method=method, length=FS // 4, **extra
        )
        assert short.n_recorded_samples == take.size
        assert short.size == FS // 4
        # Every stop lies past the samples kept: read whole, as its array.
        assert np.array_equal(
            _read(short, None)[0].t30,
            _read(np.asarray(short), None)[0].t30,
            equal_nan=True,
        )


def test_a_full_sequence_a_periodic_excitation_and_a_record_built_by_hand_carry_none() -> (
    None
):
    sweep = _sweep(1.0)
    take = _take(_room(0.2, 1), sweep, 0.5, 60.0, 1)
    full = room.impulse_response(take, sweep, FS, return_full=True)
    assert full.reference is None
    assert full.n_recorded_samples is None
    sequence = room.mls_signal(12)
    assert room.mls_impulse_response(sequence, sequence, fs=FS).reference is None
    pair = room.golay_pair(10)
    golay = room.golay_impulse_response(pair[0], pair[1], pair, fs=FS)
    assert golay.reference is None
    assert golay.n_recorded_samples is None
    by_hand = room.ImpulseResponseResult(np.asarray(full)[: take.size], FS, "spectral")
    assert by_hand.reference is None
    assert by_hand.n_recorded_samples is None
    # Read exactly as its array.
    assert np.array_equal(
        _read(by_hand)[0].t30, _read(np.asarray(by_hand))[0].t30, equal_nan=True
    )


def test_the_reference_and_the_count_are_given_together() -> None:
    with pytest.raises(
        ValueError, match="'reference' and 'n_recorded_samples' go together"
    ):
        room.ImpulseResponseResult(np.ones(4), FS, "spectral", reference=np.ones(2))
    with pytest.raises(
        ValueError, match="'reference' and 'n_recorded_samples' go together"
    ):
        room.ImpulseResponseResult(np.ones(4), FS, "spectral", n_recorded_samples=4)
    with pytest.raises(ValueError, match="'n_recorded_samples' must be"):
        room.ImpulseResponseResult(
            np.ones(4), FS, "spectral", reference=np.ones(2), n_recorded_samples=0
        )
    with pytest.raises(TypeError, match="'n_recorded_samples' must be a whole number"):
        room.ImpulseResponseResult(
            np.ones(4), FS, "spectral", reference=np.ones(2), n_recorded_samples="4"
        )
    for reference in (np.ones((2, 3)), np.array([])):
        with pytest.raises(ValueError, match="'reference' must be the excitation"):
            room.ImpulseResponseResult(
                np.ones(4), FS, "spectral", reference=reference, n_recorded_samples=4
            )
    for bad in (np.nan, np.inf):
        with pytest.raises(ValueError, match="'reference' must contain only finite"):
            room.ImpulseResponseResult(
                np.ones(4),
                FS,
                "spectral",
                reference=np.array([1.0, bad]),
                n_recorded_samples=4,
            )


# --------------------------------------------------------------------------
# Bands read as far as the recording holds them
# --------------------------------------------------------------------------
@pytest.mark.parametrize("snr_db", [60.0, 40.0])
@pytest.mark.parametrize("silence_s", [0.5, 1.0, 1.5])
def test_a_recording_stopped_soon_after_a_long_sweep_keeps_its_band_values(
    silence_s: float, snr_db: float
) -> None:
    """A 10 s sweep, a room of 2 s, the recording stopped 0.5 to 1.5 s after the sweep.

    Every T20 and T30 from 63 Hz to 4 kHz is valid and within 1 % of the
    room's, with no advisory. The record cut at N - M + 1, the lag up to
    which the recording holds the whole sweep, holds 0.5 or 1 s of a decay
    of 2 s and reads none of them.
    """
    limits = (63.0, 4000.0)
    sweep = _sweep(10.0)
    clean = _read(_room(2.0, 1), limits)[0]
    take = _take(_room(2.0, 1), sweep, silence_s, snr_db, 3)
    result = room.impulse_response(take, sweep, FS)
    read, messages = _read(result, limits)
    assert not messages
    assert np.all(read.t20_valid)
    assert np.all(read.t30_valid)
    assert np.max(_deviation(read.t20, clean.t20)) < 0.01
    assert np.max(_deviation(read.t30, clean.t30)) < 0.01
    if silence_s < 1.5:
        cut = _read(np.asarray(result)[: take.size - sweep.size + 1], limits)[0]
        assert not np.any(cut.t20_valid | cut.t30_valid)


@pytest.mark.parametrize(
    ("method", "extra"), [("spectral", {}), ("farina", {"f_range": (20.0, 20000.0)})]
)
def test_the_tail_of_a_deconvolved_sweep_is_not_read_as_a_decay(
    method: str, extra: dict[str, object]
) -> None:
    """A room of 1 s, a 6 s sweep, 1.6 s of recording after it, noise 30 dB under.

    The bare array reads T30 of 2.74 s at 4 kHz, valid (declared below); the
    result reads every T30 from 125 Hz to 8 kHz within 1.5 % of the room's,
    with no advisory.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(6.0)
    take = _take(response, sweep, 1.6, 30.0, 1)
    result = room.impulse_response(take, sweep, FS, method=method, **extra)
    read, messages = _read(result, limits)
    clean = _read(response, limits)[0]
    assert not messages
    assert np.all(read.t30_valid)
    assert np.max(_deviation(read.t30, clean.t30)) < 0.015


@pytest.mark.parametrize(
    ("decay_s", "sweep_s", "silence", "snr_db", "edge_fraction"),
    [
        (1.0, 6.0, 0.5, 20.0, 0.05),
        (1.0, 15.0, 1.6, 30.0, 0.05),
        (2.0, 6.0, 1.0, 40.0, 0.05),
        (2.0, 15.0, 0.5, 20.0, 0.05),
        (2.0, 15.0, 0.5, 20.0, 0.0),
        (1.0, 6.0, 1.6, 20.0, 0.0),
        (1.0, 15.0, 0.5, 20.0, 0.0),
    ],
)
def test_the_low_bands_are_filtered_from_the_whole_record(
    decay_s: float, sweep_s: float, silence: float, snr_db: float, edge_fraction: float
) -> None:
    """Octaves 31.5 Hz to 250 Hz read to their stops, filtered from the whole record.

    No value the array reads right (within 5 % of the room's, valid) is
    lost, and no valid value lies over 5 % from the room's. With the
    response untapered at its ends (``edge_fraction=0``), each band cut at
    its stop and then filtered rings at the cut: the last take then loses
    its 63 Hz T20 (1.224 s on the array for 1.221 s), which the band
    filtered from the whole record keeps.
    """
    limits = (31.5, 250.0)
    response = _room(decay_s, 1, length=4.0)
    sweep = _sweep(sweep_s)
    take = _take(response, sweep, silence * decay_s, snr_db, 101)
    result = room.impulse_response(take, sweep, FS, edge_fraction=edge_fraction)
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    clean = _read(response, limits)[0]
    for name in ("t20", "t30"):
        valid = getattr(read, f"{name}_valid")
        right = getattr(array, f"{name}_valid") & (
            _deviation(getattr(array, name), getattr(clean, name)) <= 0.05
        )
        assert np.all(valid[right])
        assert np.all(
            _deviation(getattr(read, name), getattr(clean, name))[valid] <= 0.05
        )


def test_a_long_sweep_with_noise_20_db_under_reads_its_125_hz_octave() -> None:
    """A 15 s sweep, a room of 1 s, 2 s of recording after it, noise 20 dB under.

    The 125 Hz octave reads T20 and T30 valid within 1.5 % of the room's,
    truncated 57 dB under its maximum at its stop. So does the bare array,
    which carries no stop: past where the recording holds the sweep, the
    noise of each band falls at once, and the band is read to there. Read to
    the end of the array it gave a T30 21 % long at 125 Hz and of 36 s at 250 Hz.
    """
    limits = (125.0, 250.0)
    response = _room(1.0, 1, length=4.0)
    sweep = _sweep(15.0)
    result = room.impulse_response(_take(response, sweep, 2.0, 20.0, 1), sweep, FS)
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    clean = _read(response, limits)[0]
    assert bool(read.t20_valid[0])
    assert bool(read.t30_valid[0])
    assert read.t20[0] == pytest.approx(clean.t20[0], rel=0.015)
    assert read.t30[0] == pytest.approx(clean.t30[0], rel=0.015)
    assert read.truncation_level[0] == pytest.approx(-57.4, abs=0.1)
    assert bool(array.t30_valid[0])
    assert array.t30[0] == pytest.approx(clean.t30[0], rel=0.015)
    assert array.t30[1] == pytest.approx(clean.t30[1], rel=0.02)


@pytest.mark.parametrize("silence_s", [0.0, 0.02, 0.05, 0.1, 0.3])
def test_a_recording_stopped_with_the_sweep_keeps_its_bands(silence_s: float) -> None:
    """A 10 s sweep, a room of 1 s, the recording stopped with the sweep or up to 0.3 s after.

    Every octave from 125 Hz to 4 kHz reads T20 and T30 valid within 1.3 %
    of the room's: each band is read as far as the recording holds the
    sweep in it, which for all but the top bands is seconds after its direct
    sound. The broadband response is read only as far as the recording runs
    after the sweep, too short for a decay time, EDT included, and the
    advisory says so (declared below).
    """
    limits = (125.0, 4000.0)
    response = _room(1.0, 2)
    sweep = _sweep(10.0)
    result = room.impulse_response(
        _take(response, sweep, silence_s, 60.0, 5), sweep, FS
    )
    read, messages = _read(result, limits)
    clean = _read(response, limits)[0]
    assert not messages
    assert np.all(read.t20_valid)
    assert np.all(read.t30_valid)
    assert np.max(_deviation(read.t20, clean.t20)) < 0.013
    assert np.max(_deviation(read.t30, clean.t30)) < 0.013
    broadband, said = _read(result, None)
    assert not bool(broadband.t20_valid[0] | broadband.t30_valid[0])
    assert not bool(broadband.edt_valid[0])
    assert any(
        message.startswith("The recording runs") and "ISO 18233:2006, B.2" in message
        for message in said
    )


@pytest.mark.parametrize(
    "excitation",
    ["zero-padded", "lead-in", "linear", "exponential"],
)
def test_a_sweep_given_otherwise_is_read_to_where_it_plays(excitation: str) -> None:
    """A sweep padded with zeros, with a lead-in, or unfaded, keeps its bands.

    The end of a reference is where it has played all but 60 dB of its
    energy, and each band ends where the sweep has played nine tenths of what
    it plays there, wherever the zeros are. A room of 1 s, a 6 s sweep, the
    recording stopped 0.5 s after it: octaves 125 Hz to 8 kHz within 1 % of
    the room's.
    """
    sweep = _sweep(6.0)
    t = np.arange(sweep.size) / FS
    reference = {
        "zero-padded": np.concatenate([sweep, np.zeros(FS)]),
        "lead-in": np.concatenate([np.zeros(FS), sweep, np.zeros(2 * FS)]),
        "linear": 0.5 * signal.chirp(t, 20.0, 6.0, 20000.0, method="linear"),
        "exponential": 0.5 * signal.chirp(t, 20.0, 6.0, 20000.0, method="logarithmic"),
    }[excitation]
    limits = (125.0, 8000.0)
    response = _room(1.0, 1, length=1.6)
    played = reference[: np.flatnonzero(reference)[-1] + 1]
    take = _take(response, played, 0.5, 40.0, 9)
    result = room.impulse_response(take, reference[: take.size], FS)
    read = _read(result, limits)[0]
    clean = _read(response, limits)[0]
    assert np.all(read.t20_valid)
    assert np.all(read.t30_valid)
    assert np.max(_deviation(read.t20, clean.t20)) < 0.01
    assert np.max(_deviation(read.t30, clean.t30)) < 0.01


@pytest.mark.parametrize("excitation", ["noise", "binary"])
def test_a_noise_reference_reads_its_bands_as_its_array(excitation: str) -> None:
    """6 s of white noise or of a +-1 sequence, a room of 1 s, 0.5 s of recording after it.

    A noise plays every band to its end, so each band stops nine tenths of
    the reference before the end of the recording; its values equal those
    of the array within 0.75 % (0.60 % at most, the 125 Hz T30 of the +-1
    sequence).
    """
    rng = np.random.default_rng(5 if excitation == "noise" else 6)
    reference = rng.standard_normal(6 * FS)
    reference = 0.3 * reference if excitation == "noise" else 0.5 * np.sign(reference)
    limits = (125.0, 8000.0)
    result = room.impulse_response(
        _take(_room(1.0, 1, length=1.6), reference, 0.5, 40.0, 9), reference, FS
    )
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    for name in ("t20", "t30"):
        assert np.max(_deviation(getattr(read, name), getattr(array, name))) < 0.0075


@pytest.mark.parametrize("below_db", [70.0, 90.0])
def test_a_loopback_reference_reads_as_the_exact_one(below_db: float) -> None:
    """A reference recorded with the take: the sweep, then its own noise to the last sample.

    Its last sample that is not zero is the last of the take, and the
    recording would hold all of it at one lag only; read to where it has
    played all but 60 dB of its energy, it reads as the exact sweep within
    0.001 s, in every octave and in the broadband response.
    """
    response = _room(1.0, 1)
    sweep = _sweep(6.0)
    take = _take(response, sweep, 2.0, 50.0, 3)
    loopback = np.concatenate([sweep, np.zeros(take.size - sweep.size)])
    level = np.sqrt(np.mean(sweep**2)) * 10.0 ** (-below_db / 20.0)
    loopback += level * np.random.default_rng(4).standard_normal(take.size)
    for limits in (OCTAVES, None):
        exact = _read(room.impulse_response(take, sweep, FS), limits)[0]
        looped = _read(room.impulse_response(take, loopback, FS), limits)[0]
        for name in ("t20", "t30"):
            assert np.asarray(getattr(looped, name)) == pytest.approx(
                np.asarray(getattr(exact, name)), abs=0.001
            )


@pytest.mark.parametrize("silence_s", [0.05, 0.5, 2.0])
@pytest.mark.parametrize(
    ("method", "extra"), [("spectral", {}), ("farina", {"f_range": (20.0, 20000.0)})]
)
def test_a_recording_that_holds_noise_alone_reads_no_decay_and_says_why(
    silence_s: float, method: str, extra: dict[str, object]
) -> None:
    """A dead channel: 6 s of sweep and ``silence_s`` after it, all noise.

    No band reads a valid decay time, and an advisory names the cause:
    after 2 s the whole record holds no decay; after 0.05 s and 0.5 s the
    record is not judged as a whole and no band reads a decay time. The bare
    array reads T20 of 1.8 s to 5.8 s, valid, from the noise.
    """
    sweep = _sweep(6.0)
    take = np.random.default_rng(3).standard_normal(sweep.size + int(silence_s * FS))
    result = room.impulse_response(1e-3 * take, sweep, FS, method=method, **extra)
    read, messages = _read(result)
    assert not np.any(read.t20_valid | read.t30_valid | read.edt_valid)
    if silence_s < 1.0:
        assert any(m.startswith("No band reads a valid T20 or T30") for m in messages)
    else:
        assert any(m.startswith("The response holds no decay") for m in messages)


def test_a_later_sound_the_recording_holds_is_named() -> None:
    """A room of 0.4 s that sounds again 0.9 s after its direct sound, 30 % as loud.

    With 2.5 s of recording after the sweep the silence holds the later
    sound, the record says it sounds again, and no band reads a decay time,
    as of the response itself. The bare array reads eight valid T20 of 10 s
    to 14 s and no advisory.
    """
    once = _room(0.4, 1)
    response = once.copy()
    response[int(0.9 * FS) :] += 0.3 * once[: response.size - int(0.9 * FS)]
    sweep = _sweep(6.0)
    result = room.impulse_response(_take(response, sweep, 2.5, 40.0, 3), sweep, FS)
    read, messages = _read(result)
    assert not np.any(read.t20_valid | read.t30_valid)
    assert any(m.startswith("The response sounds again 0.8") for m in messages)


def test_a_take_with_noise_rising_to_the_low_frequencies_reads_its_broadband_decay() -> (
    None
):
    """Pink noise 30 dB under a 6 s sweep, a room of 1 s, 1.6 s of recording after it.

    The broadband response ends where the recording runs out of the sweep,
    on the noise of the division under the start of the sweep; the division
    does not enhance it outside the sweep's range, and T20 and T30 read
    within 0.5 % of the room's, both methods alike.
    """
    response = _room(1.0, 1, length=4.0)
    sweep = _sweep(6.0)
    take = _take(response, sweep, 1.6, 30.0, 1020, "pink")
    clean = _read(response, None)[0]
    for method, extra in (("spectral", {}), ("farina", {"f_range": (20.0, 20000.0)})):
        read, messages = _read(
            room.impulse_response(take, sweep, FS, method=method, **extra), None
        )
        assert not messages
        assert bool(read.t20_valid[0])
        assert bool(read.t30_valid[0])
        assert read.t20[0] == pytest.approx(clean.t20[0], rel=0.005)
        assert read.t30[0] == pytest.approx(clean.t30[0], rel=0.005)


def test_a_long_sweep_with_pink_noise_reads_every_band() -> None:
    """Pink noise 30 dB under a 15 s sweep, a room of 2.5 s, 2.5 s of recording after it.

    Every octave from 63 Hz to 8 kHz reads T20 and T30 valid within 1.5 % of
    the room's and no advisory: the record, read as far as the recording
    holds the whole sweep, ends in its background and is judged as one
    decay. The bare array reads the 63 Hz T30 571 % long, valid, from the
    tail of its deconvolution.
    """
    response = _room(2.5, 1, length=4.0)
    sweep = _sweep(15.0)
    take = _take(response, sweep, 2.5, 30.0, 1111, "pink")
    read, messages = _read(room.impulse_response(take, sweep, FS))
    clean = _read(response)[0]
    assert not messages
    assert np.all(read.t20_valid)
    assert np.all(read.t30_valid)
    assert np.max(_deviation(read.t20, clean.t20)) < 0.015
    assert np.max(_deviation(read.t30, clean.t30)) < 0.015


def test_a_measured_take_reads_the_published_response() -> None:
    """OpenAIR Theatre@41, house centre: the sweep, the take and the response published from it.

    The result of the default call reads T20 and T30 from 63 Hz to 8 kHz
    within 0.002 s of the published response, with no advisory, and its
    broadband T20 and T30 within 0.003 s of it (0.693 and 0.737 for 0.695
    and 0.739).
    """

    def channel(name: str) -> np.ndarray:
        samples, rate = sf.read(DATA / name, dtype="float64", always_2d=True)
        assert rate == FS
        return np.ascontiguousarray(samples[:, 0])

    sweep = channel("Sweep_20_to_20000_48000.wav")
    result = room.impulse_response(channel("houseCenter02_W.wav"), sweep, FS)
    published = channel("C02_W.wav")
    for limits, tolerance in ((OCTAVES, 0.002), (None, 0.003)):
        read, messages = _read(result, limits)
        reference = _read(published, limits)[0]
        assert not messages
        for name in ("t20", "t30"):
            assert np.all(getattr(read, f"{name}_valid"))
            assert np.asarray(getattr(read, name)) == pytest.approx(
                np.asarray(getattr(reference, name)), abs=tolerance
            )


#: One just-noticeable difference of each quantity (ISO 3382-1:2009, Table A.1;
#: C50 is given that of C80).
_JND = {"c50": 1.0, "c80": 1.0, "d50": 0.05, "ts": 0.010}


@pytest.mark.parametrize(
    ("sweep_s", "decay_s", "silence_s", "snr_db", "seed", "limits"),
    [
        (1.0, 2.0, 0.3, 50.0, 3, (125.0, 8000.0)),
        (2.0, 1.0, 0.0, 60.0, 1, (2000.0, 8000.0)),
    ],
)
def test_a_band_that_has_not_met_its_background_at_its_stop_continues_its_decay(
    sweep_s: float,
    decay_s: float,
    silence_s: float,
    snr_db: float,
    seed: int,
    limits: tuple[float, float],
) -> None:
    """C50, C80, D50 and Ts of bands read to a stop their decay has not reached the noise by.

    A short sweep and a short silence leave each band a few tenths of a
    second of its decay: the 1 kHz octave of the room of 2 s is read to
    0.65 s after its direct sound, where its decay has fallen 19 dB. Its
    last tenth there is its
    decay, not a background, and its line is fitted down to the stop, the
    tail continuing it (ISO 3382-1:2009, 5.3.3): every value lies within one
    just-noticeable difference of the room's. Kept 10 dB over the level its
    decay crosses at the stop, the line was drawn through the first few
    decibels after the direct sound, and the 1 kHz octave read C80 -3.02 dB
    and Ts 371 ms for -1.09 dB and 141 ms. The bare array reads past the stop
    into a tail fading band after band: Ts 114 ms at 8 kHz for 143 ms in the
    first take, and C80 4.53 dB and Ts 57 ms at 8 kHz for 3.31 dB and 71 ms
    in the second.
    """
    response = _room(decay_s, seed)
    sweep = _sweep(sweep_s)
    take = _take(response, sweep, silence_s, snr_db, seed)
    result = room.impulse_response(take, sweep, FS)
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    clean = _read(response, limits)[0]
    for name, jnd in _JND.items():
        assert np.all(np.abs(getattr(read, name) - getattr(clean, name)) <= jnd)
    off = np.abs(array.ts - clean.ts) > _JND["ts"]
    assert bool(off[-1])


def test_a_band_whose_line_crosses_its_own_decay_is_read_as_one_that_goes_on() -> None:
    """A 1 s sweep, a room of 0.5 s, the recording stopped with the sweep, noise 50 dB under.

    The 4 kHz octave is read to 0.14 s after its direct sound, where its
    decay stands 28 dB under its maximum and 47 dB over the background the
    band holds before its direct sound. Its 5.3.3 line, drawn steeper than the
    decay, crosses the mean of that last tenth before it: taken for noise,
    that level was taken off every sample and C80 read 10.95 dB for
    9.30 dB. Read as a band that has not met its background, it reads
    9.14 dB, and every C50, C80, D50 and Ts from 63 Hz to 4 kHz lies within
    one just-noticeable difference of the room's.
    """
    limits = (63.0, 4000.0)
    response = _room(0.5, 1)
    sweep = _sweep(1.0)
    result = room.impulse_response(_take(response, sweep, 0.0, 50.0, 1), sweep, FS)
    read = _read(result, limits)[0]
    clean = _read(response, limits)[0]
    for name, jnd in _JND.items():
        assert np.all(np.abs(getattr(read, name) - getattr(clean, name)) <= jnd)
    assert read.c80[-1] == pytest.approx(9.14, abs=0.01)


def test_a_band_with_no_line_up_to_its_stop_is_named() -> None:
    """The 8 kHz octave of a 1 s sweep, a room of 2 s, the recording stopped with the sweep.

    That band is read to 0.044 s after its direct sound, 16 dB down, where
    no line can be fitted to it: nothing is added past the stop, and the
    advisory on C, D and Ts names it, with how far it falls.
    """
    sweep = _sweep(1.0)
    result = room.impulse_response(_take(_room(2.0, 1), sweep, 0.0, 60.0, 1), sweep, FS)
    messages = _read(result, (8000.0, 16000.0))[1]
    assert any(
        m.startswith(
            "The 8k Hz band decays 16 dB before the end of what the recording "
            "holds of it, with no decay line to continue past there"
        )
        for m in messages
    )


def test_a_response_read_short_of_its_end_is_not_said_to_be_read_whole() -> None:
    """The broadband response of a recording stopped 0.15 s after a 1 s sweep.

    It is read to 0.10 s after its direct sound, 25 dB down, over the background
    it holds before it and with no line to continue it by: C80 reads 9.24 dB for
    the 3.27 dB of the room. One advisory says that C, D and Ts leave out what
    comes after that point, and the one on the level it stands at says that they
    hold the samples up to there, not every sample of the record. The first
    knows why the band stops there, and does not say that its level is not shown
    to be background noise.
    """
    sweep, response = _sweep(1.0), _room(1.0, 1)
    result = room.impulse_response(_take(response, sweep, 0.15, 40.0, 1), sweep, FS)
    read, (short, level, _) = _read(result, None)
    assert read.c80[0] == pytest.approx(9.24, abs=0.01)
    assert _read(response, None)[0].c80[0] == pytest.approx(3.27, abs=0.01)
    assert short.startswith(
        "The broadband response decays 25 dB before the end of what the recording "
        "holds of it"
    )
    assert "C, D and Ts leave out all it holds after that point" in short
    assert "not shown to be background noise" not in short
    assert level.startswith(
        "No decay could be told in the broadband response, whose maximum stands 25 dB "
        "above the level it holds at the point it is read to, and the record stands "
        "there over the background it holds before its direct sound"
    )
    assert (
        "Nothing was truncated, taken off or compensated up to there, so EDT, C, D "
        "and Ts hold every sample up to that point and nothing after it"
    ) in level
    assert "every sample of the record" not in level


# --------------------------------------------------------------------------
# ISO 3382-1:2009, Annex A
# --------------------------------------------------------------------------
@functools.cache
def _lateral(decay_s: float) -> np.ndarray:
    """A figure-of-eight response of the room of ``decay_s``: nothing for 54 ms, then sound."""
    omni = _room(decay_s, 1)
    lateral = np.random.default_rng(7).standard_normal(omni.size) * np.abs(omni) * 0.5
    lateral[: int(0.054 * FS)] = 0.0
    return lateral


@pytest.mark.parametrize(("silence", "snr_db"), [(1.6, 30.0), (1.6, 20.0), (0.5, 20.0)])
def test_the_open_integrals_of_annex_a_read_each_band_as_far_as_it_was_recorded(
    silence: float, snr_db: float
) -> None:
    """L_pE and L_J of a room of 1 s, a 6 s sweep, noise 20 or 30 dB under.

    Read against the response the same sweep gives of a take with no noise
    and 3 s of silence: L_pE within 0.02 dB and L_J within 0.01 dB in every
    octave from 63 Hz to 4 kHz, with no advisory. The bare array reads
    L_J at 4 kHz 0.075 dB high under noise 20 dB down: its tail adds energy
    to the late integral.
    """
    limits = (63.0, 4000.0)
    sweep = _sweep(6.0)

    def deconvolved(
        response: np.ndarray, gap: float, snr: float | None, seed: int
    ) -> room.ImpulseResponseResult:
        return room.impulse_response(_take(response, sweep, gap, snr, seed), sweep, FS)

    omni, lateral = _room(1.0, 1), _lateral(1.0)
    exact = (deconvolved(omni, 3.0, None, 0), deconvolved(lateral, 3.0, None, 0))
    taken = (
        deconvolved(omni, silence, snr_db, 11),
        deconvolved(lateral, silence, snr_db, 12),
    )

    def levels(pair: tuple[object, object]) -> tuple[np.ndarray, np.ndarray]:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            exposure = room.sound_pressure_exposure_level(pair[0], FS, limits=limits)
            late = room.late_lateral_sound_level(
                pair[0], pair[1], fs=FS, reference_level=np.zeros(7), limits=limits
            ).levels
        assert not caught
        return np.asarray(exposure), np.asarray(late)

    exposure, late = levels(taken)
    exposure_exact, late_exact = levels((np.asarray(exact[0]), np.asarray(exact[1])))
    assert exposure == pytest.approx(exposure_exact, abs=0.02)
    assert late == pytest.approx(late_exact, abs=0.01)


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize(("direct", "low"), [(0.1, 0.80), (1.0, 0.42)])
def test_a_background_goes_before_the_sweep_and_not_before_the_result(
    direct: float, low: float, seed: int
) -> None:
    """A result joined to a background is an array, and loses its recording.

    A room of 5 s, its direct sound 5 ms into the record, recorded for 0.05 s
    after a sweep of 3 s. The exposure level of the 4 kHz octave is that of the
    room within 0.21 dB as the result gives it and where the recording starts
    0.5 s before the sweep. With 0.5 s of another draw of the noise, deconvolved
    alike, joined to the start of the result it is low, and nothing is said of
    it: by about 0.8 dB where the direct sound holds a tenth of the energy of the
    decay, and by about 0.4 dB where it holds as much as the decay.
    """
    rng = np.random.default_rng(seed)
    n = round(7.5 * FS)
    hall = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS / 5.0)
    hall[0] = np.sqrt(direct * np.sum(hall**2))
    hall = np.concatenate([np.zeros(round(0.005 * FS)), hall / hall[0]])
    sweep = room.sweep_signal(FS, 50.0, 12000.0, 3.0)
    size = sweep.size + round(0.05 * FS)
    level = 1e-3 * np.std(sweep)
    take = signal.fftconvolve(sweep, hall)[:size] + level * rng.standard_normal(size)
    result = room.impulse_response(take, sweep, FS)
    apart = room.impulse_response(level * rng.standard_normal(size), sweep, FS)
    joined = np.concatenate([apart.ir[: FS // 2], result])
    before = level * rng.standard_normal(FS // 2)
    started_before = room.impulse_response(np.concatenate([before, take]), sweep, FS)

    def read(response: object) -> float:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            return float(
                room.sound_pressure_exposure_level(
                    response, FS, limits=(3500.0, 4500.0)
                )[0]
            )

    silence = np.zeros(FS // 10)
    whole = read(np.concatenate([silence, hall, silence]))
    assert read(result) == pytest.approx(whole, abs=0.3)
    assert read(started_before) == pytest.approx(whole, abs=0.3)
    assert whole - read(joined) == pytest.approx(low, abs=0.05)


def test_a_closed_window_past_a_band_s_stop_is_not_read_there() -> None:
    """The late support window closes 1 s after the direct sound; the 8 kHz octave stops sooner.

    A 6 s sweep, the recording stopped 0.05 s after it: the recording holds
    the sweep in the 8 kHz octave to about 0.6 s, so the late support there
    is NaN and one advisory names the band; every other value equals the
    array's. Stopped 0.5 s after the sweep, every band reads.
    """
    limits = (250.0, 8000.0)
    sweep = _sweep(6.0)
    for silence_s, stopped in ((0.05, True), (0.5, False)):
        result = room.impulse_response(
            _take(_room(1.0, 1), sweep, silence_s, 40.0, 11), sweep, FS
        )
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            support = room.stage_support(result, FS, limits=limits)
            array = room.stage_support(np.asarray(result), FS, limits=limits)
            iacc = room.interaural_cross_correlation(
                result, result, FS, window=(0.0, 1.0), limits=limits
            )
        messages = [str(w.message) for w in caught]
        assert all(issubclass(w.category, room.AuditoriumWarning) for w in caught)
        assert np.asarray(support.early) == pytest.approx(
            np.asarray(array.early), abs=0.002
        )
        if not stopped:
            assert not messages
            assert np.all(np.isfinite(support.late))
            continue
        assert np.isnan(support.late[-1])
        assert np.isnan(iacc.coefficient[-1])
        assert np.asarray(support.late[:-1]) == pytest.approx(
            np.asarray(array.late[:-1]), abs=0.002
        )
        assert (
            sum(
                "in the 8k Hz band before the window that closes 1 s" in m
                for m in messages
            )
            == 2
        )


def _unread_from_80_ms(
    n_recorded: int, limits: tuple[float, float] | None
) -> tuple[np.ndarray, np.ndarray, list[str], list[str]]:
    """L_J, the late IACC and what each warns of, a recording of ``n_recorded`` samples.

    A decay of 1 s at 8 kHz, played by a reference of 3400 equal samples: the
    recording holds the broadband response to ``n_recorded - 3400`` samples.
    """
    fs = 8000
    noise = np.random.default_rng(1).standard_normal(fs)
    response = noise * 10.0 ** (-3.0 * np.arange(fs) / fs)
    reference = np.ones(3400)
    take = np.convolve(response, reference)[:n_recorded]
    result = room.impulse_response(take, reference, fs)
    said = []
    values = []
    for measure in (
        lambda: (
            room.late_lateral_sound_level(
                result,
                result,
                fs=fs,
                limits=limits,
                reference_level=0.0,
                onset_time_s=0.0,
            ).levels
        ),
        lambda: (
            room.interaural_cross_correlation(
                result, result, fs, limits=limits, window=(0.08, None), onset_time_s=0.0
            ).coefficient
        ),
    ):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            values.append(np.atleast_1d(np.asarray(measure())))
        assert all(issubclass(w.category, room.AuditoriumWarning) for w in caught)
        said.append([str(w.message) for w in caught])
    return values[0], values[1], said[0], said[1]


@pytest.mark.parametrize(
    ("limits", "where", "unread"),
    [
        (None, "the broadband response", [True]),
        ((125.0, 1000.0), "the 500 Hz, 1k Hz bands", [False, False, True, True]),
    ],
)
def test_a_late_window_the_recording_stops_before_is_unknown_and_not_empty(
    limits: tuple[float, float] | None, where: str, unread: list[bool]
) -> None:
    """The recording ends 75 ms after its reference, and the late window opens at 80 ms.

    What the room gave from there on was not recorded (ISO 18233:2006, B.2):
    L_J is NaN and not the minus infinity of a response that holds nothing,
    the late IACC is NaN, and one advisory each names the bands.
    """
    late, iacc, of_late, of_iacc = _unread_from_80_ms(4000, limits)
    assert list(np.isnan(late)) == unread
    assert np.all(np.isfinite(late[~np.asarray(unread)]))
    assert list(np.isnan(iacc)) == unread
    for said in (of_late, of_iacc):
        assert len(said) == 1
        assert f"played in {where} before the window that opens 0.08 s after" in said[0]


def test_a_late_window_the_recording_reaches_into_is_read() -> None:
    """The same take 200 ms after its reference: every band reads, with no such advisory."""
    late, iacc, of_late, of_iacc = _unread_from_80_ms(5000, (125.0, 1000.0))
    assert np.all(np.isfinite(late))
    assert np.all(np.isfinite(iacc))
    assert not of_late
    assert not of_iacc


def _deconvolved(
    response: np.ndarray, fs: float, reference: np.ndarray
) -> room.ImpulseResponseResult:
    """A response as the deconvolution of a recording of its own length."""
    return room.ImpulseResponseResult(
        response,
        fs,
        "spectral",
        reference=reference,
        n_recorded_samples=response.size,
    )


def test_a_later_sound_past_the_stop_of_a_band_is_not_read_in_it() -> None:
    """The broadband response is read further than a band whose sound comes last.

    A reference that plays 125 Hz for 2 s and then 2 kHz for 2 s, 62 dB
    under it, plays all but one millionth of its energy in its first part:
    the recording holds it whole up to 6.1 s, and the 1 and 2 kHz octaves up
    to 4.6 s only. The sound that comes again at 4.8 s is in the record, so
    the 500 Hz octave reads no T20 in it, and past the stop of the other two,
    which read what the record cut before that sound reads.
    """
    fs = 8000
    window = np.hanning(2 * fs)
    time = np.arange(2 * fs) / fs
    reference = np.concatenate(
        [
            window * np.sin(2.0 * np.pi * 125.0 * time),
            8e-4 * window * np.sin(2.0 * np.pi * 2000.0 * time),
        ]
    )
    rng = np.random.default_rng(3)
    size = 8 * fs
    noise = rng.standard_normal(size)
    seconds = np.arange(size) / fs
    response = noise * 10.0 ** (-3.0 * seconds / 0.4)
    again = int(4.8 * fs)
    held = size - again
    response[again:] += 0.3 * noise[:held] * 10.0 ** (-3.0 * seconds[:held] / 0.3)
    response = np.concatenate([np.zeros(80), response])
    response += 1e-5 * rng.standard_normal(response.size)

    def read(record: object) -> room.RoomAcousticsResult:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = room.room_parameters(record, fs, limits=(500.0, 2000.0))
        assert all(issubclass(w.category, room.RoomAcousticsWarning) for w in caught)
        return result

    result = read(_deconvolved(response, fs, reference))
    cut = read(response[:again])
    assert result.t20_valid.tolist() == [False, True, True]
    for name in ("t20", "t30", "edt", "c80", "ts"):
        assert getattr(result, name)[1:] == pytest.approx(
            getattr(cut, name)[1:], rel=1e-4
        ), name


def test_separate_arrivals_past_the_stop_are_not_read_by_the_annex_a_measures() -> None:
    """Three arrivals of which the recording holds two whole.

    A reference of 1000 equal samples in a recording of 2000 is held whole up
    to the lag 1001; the record is separate arrivals up to there, integrated
    whole with nothing taken off. The arrival at sample 1500 enters neither
    the level nor the open correlation of the two ears, which it would take
    to 0.773 with the opposite sign in one of them.
    """
    fs = 8000
    reference = np.ones(1000)
    response = np.zeros(2000)
    response[[100, 900, 1500]] = 1.0, 0.5, 0.4
    cut = response.copy()
    cut[1500] = 0.0
    other = response.copy()
    other[1500] = -0.4

    def level(record: object) -> float:
        return float(room.sound_pressure_exposure_level(record, fs, limits=None))

    assert level(_deconvolved(response, fs, reference)) == pytest.approx(
        level(cut), abs=1e-9
    )
    assert level(response) == pytest.approx(level(cut) + 0.523, abs=0.001)

    def coefficient(left: object, right: object) -> float:
        result = room.interaural_cross_correlation(left, right, fs, limits=None)
        return float(result.coefficient[0])

    assert coefficient(
        _deconvolved(response, fs, reference), _deconvolved(other, fs, reference)
    ) == pytest.approx(1.0, abs=1e-12)
    assert coefficient(response, other) == pytest.approx(0.773, abs=0.001)


@pytest.mark.parametrize("limits", [None, (500.0, 1000.0)])
@pytest.mark.parametrize(
    ("played", "expected"), [(1600, math.nan), (1000, 1.0)], ids=["before", "after"]
)
def test_separate_arrivals_have_no_definition_past_their_stop(
    limits: tuple[float, float] | None, played: int, expected: float
) -> None:
    """Arrivals at 0 ms and 25 ms, and one at 44 ms past the first stop.

    A reference of 1600 equal samples in a recording of 2000 is held whole up
    to the lag 401, 37.6 ms after the direct sound: what the band holds from
    50 ms on is not known, and D50 is NaN, not 1. With a reference of 1000
    samples the stop is at 112.6 ms, the three arrivals lie before it with
    silence after them, and D50 is 1.
    """
    fs = 8000
    response = np.zeros(2000)
    response[[100, 300, 450]] = 1.0, 0.5, 0.4
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(
            _deconvolved(response, fs, np.ones(played)), fs, limits
        )
    short = ["runs 0.050 s after its reference ends" in str(w.message) for w in caught]
    assert short == ([True] if played == 1600 else [])
    np.testing.assert_allclose(result.d50, expected)
    assert np.all(np.isnan(result.c50))


@pytest.mark.parametrize("limits", [None, (500.0, 1000.0)])
def test_the_silence_after_the_last_arrival_is_recorded_up_to_the_stop(
    limits: tuple[float, float] | None,
) -> None:
    """Two arrivals before the stop at the lag 401, and nothing after them.

    The zeros after the second arrival were recorded up to 37.6 ms after the
    direct sound and no further, so what comes from there to 50 ms is not
    known: D50 is NaN, and so is the correlation of two equal ears over a
    window that closes at 50 ms, which one that closes at 30 ms reads as 1.
    """
    fs = 8000
    response = np.zeros(2000)
    response[[100, 300]] = 1.0, 0.5
    result = _deconvolved(response, fs, np.ones(1600))
    definition = room.room_parameters(result, fs, limits).d50
    assert np.all(np.isnan(definition))

    def coefficient(closes: float) -> np.ndarray:
        return room.interaural_cross_correlation(
            result, result, fs, limits=limits, window=(0.0, closes)
        ).coefficient

    np.testing.assert_allclose(coefficient(0.03), 1.0)
    with pytest.warns(room.AuditoriumWarning, match="before the window that closes"):
        unread = coefficient(0.05)
    assert np.all(np.isnan(unread))


# --------------------------------------------------------------------------
# What the result does not read, and what a bare array reads
# --------------------------------------------------------------------------
@pytest.mark.parametrize("decay_filtering", ["time_reversed", "forward"])
def test_a_bare_array_is_read_to_where_the_level_of_each_band_falls(
    decay_filtering: str,
) -> None:
    """The noise of each band falls at once where the recording stops holding it.

    ``np.asarray(result)``, ``result.ir``, a slice or a file carry the samples
    alone. A room of 1 s, a 6 s sweep, 1.6 s of recording after it, noise 30 dB
    under: past the lag N - M + 1 each band of the response holds less and less
    of the sweep, "a decaying noise tail that is increasingly low-pass filtered
    towards its end" (ISO 18233:2006, B.5). Read to the end of the array, the
    octaves gave T30 up to 3.4 s, all seven valid.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(6.0)
    result = room.impulse_response(_take(response, sweep, 1.6, 30.0, 1), sweep, FS)
    options = {"decay_filtering": decay_filtering}
    read = _read(np.asarray(result), limits, **options)[0]
    clean = _read(response, limits, **options)[0]
    assert np.all(read.t30_valid)
    assert np.all(_deviation(read.t30, clean.t30) <= 0.02)
    assert np.all(_deviation(read.t20, clean.t20) <= 0.02)


def test_a_bare_array_of_a_long_sweep_does_not_sound_again_at_its_end() -> None:
    """The noise under the sweep does not stand over the end of the array.

    ``np.asarray(result)``, ``result.ir``, a slice or a file carry the samples
    alone. A room of 1 s, a 30 s sweep, 2 s of recording after it, noise 30 dB
    under. The noise under 20 Hz is held, so nothing at the end of the response
    is taken for a later sound, each band is asked where its background falls,
    and T30 is valid within 3 % of the noise-free room in the seven octaves.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(30.0)
    result = room.impulse_response(_take(response, sweep, 2.0, 30.0, 1), sweep, FS)
    read = _read(np.asarray(result), limits)[0]
    clean = _read(response, limits)[0]
    assert np.all(read.t30_valid)
    assert np.all(_deviation(read.t30, clean.t30) <= 0.03)


def _divided(take: np.ndarray, sweep: np.ndarray) -> np.ndarray:
    """The plain spectral division of a take by its sweep, as made outside the library.

    Regularised 40 dB under the spectrum of the sweep and nothing more: the
    recording is not held under the first frequency the sweep plays.
    """
    size = take.size + sweep.size
    played = np.fft.rfft(sweep, size)
    power = np.abs(played) ** 2
    frequency = np.fft.rfftfreq(size, 1.0 / FS)
    middle = (frequency > 50.0) & (frequency < 15000.0)
    division = np.fft.rfft(take, size) * np.conj(played)
    division /= power + 1e-4 * np.median(power[middle])
    return np.fft.irfft(division, size)[: take.size]


@pytest.mark.parametrize(("seconds", "snr_db"), [(12.0, 20.0), (30.0, 30.0)])
def test_an_array_deconvolved_elsewhere_ends_where_the_noise_of_each_band_falls(
    seconds: float, snr_db: float
) -> None:
    """The noise under the first frequency of the sweep sounds again at the end.

    It stands over a broadband response whose noise fell band after band as the
    sweep left them, and says nothing of the bands. Each is read to where its own
    background falls (ISO 3382-1:2009, 5.3.3): T20 and T30, where they are read,
    within 5 % of the noise-free room of 1 s from 125 Hz to 8 kHz, and T20 in the
    seven octaves. Read to the end of the array, the 12 s sweep gave no T20 from
    250 Hz to 2 kHz and an 8 kHz T30 of 12.3 s, and the 30 s one a 4 kHz T30 of
    1.6 s, both flagged valid.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(seconds)
    array = _divided(_take(response, sweep, 2.0, snr_db, 1), sweep)
    read, messages = _read(array, limits)
    clean = _read(response, limits)[0]
    assert any("sounds again" in message for message in messages), messages
    assert np.all(read.t20_valid)
    assert np.all(_deviation(read.t20, clean.t20) <= 0.05)
    valid = read.t30_valid
    assert np.count_nonzero(valid) >= 5
    assert np.all(_deviation(read.t30[valid], clean.t30[valid]) <= 0.05)


@pytest.mark.parametrize(
    ("snr_db", "flagged"), [(0.0, 0), pytest.param(10.0, 10, id="10 dB")]
)
def test_the_thirds_of_a_bare_array_with_loud_noise_read_no_decay_of_its_tail(
    snr_db: float, flagged: int
) -> None:
    """A level 15 dB to 35 dB under the peak that scatters as noise is a background.

    A 12 s sweep, a room of 1 s, 2 s of recording after it, with noise as loud
    as the sweep and 10 dB under it. Read to the end of the array, the 13
    one-third octaves gave T20 of 21 s to 48 s and of 24 s to 51 s. Under the
    louder one no T20, T30 or EDT is read, and C80 lies within 0.35 dB of the
    room's; under the other, ten T20 are, within 5.1 % of it.
    """
    limits = (250.0, 4000.0)
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(12.0)
    result = room.impulse_response(_take(response, sweep, 2.0, snr_db, 1), sweep, FS)
    read = _read(np.asarray(result), limits, fraction=3)[0]
    clean = _read(response, limits, fraction=3)[0]
    assert read.t20.size == 13
    assert np.isnan(read.t30).all()
    assert np.count_nonzero(read.t20_valid) == flagged
    np.testing.assert_allclose(read.c80, clean.c80, atol=0.35)
    valid = np.asarray(read.t20_valid)
    assert np.all(_deviation(read.t20, clean.t20)[valid] <= 0.051)
    if not flagged:
        assert np.isnan(read.t20).all()
        assert not np.any(read.edt_valid)


@pytest.mark.parametrize(
    ("seconds", "snr_db", "seed"), [(12.0, 5.0, 3), (20.0, 10.0, 1)]
)
def test_a_level_on_its_way_down_to_what_the_arithmetic_leaves_is_a_background(
    seconds: float, snr_db: float, seed: int
) -> None:
    """A background that already falls where it ends, in an array of full precision.

    The noise of a long sweep covers a room of 1 s from 15 dB to 35 dB under the
    peak of the band, leaves it on a slope and goes on down past 140 dB under that
    peak, to what the arithmetic leaves. The slope scatters more than a steady noise
    does, and the band was read past it to the end of the array: after 12 s of sweep
    with noise 5 dB under it T20 was 28 times the room's at 2 kHz and 15 times at
    8 kHz, and after 20 s with noise 10 dB under it 22 times at 8 kHz, all flagged
    valid, with T30 11 to 22 times too long. What is flagged valid is within 5 % of
    the room, and nothing that is read is a fifth longer than its 1 s. The band is
    integrated to where that noise falls too: C80 at 8 kHz was 2.0 dB under the
    room's after 12 s, and Ts five times as long.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, seed, length=1.6)
    sweep = _sweep(seconds)
    result = room.impulse_response(_take(response, sweep, 2.0, snr_db, seed), sweep, FS)
    array = np.asarray(result)
    octave = signal.butter(6, (5656.9, 11313.7), "band", fs=FS, output="sos")
    power = signal.sosfilt(octave, array) ** 2
    assert np.mean(power[-power.size // 10 :]) < 1e-14 * np.max(power)
    read = _read(array, limits)[0]
    clean = _read(response, limits)[0]
    assert np.count_nonzero(read.t20_valid) >= 3
    for quantity in ("t20", "t30"):
        times = np.asarray(getattr(read, quantity))
        valid = np.asarray(getattr(read, f"{quantity}_valid"))
        off = _deviation(times, getattr(clean, quantity))
        assert np.all(off[valid] <= 0.05)
        assert np.nanmax(times, initial=0.0) <= 1.2
    np.testing.assert_allclose(read.c80, clean.c80, atol=0.2)
    np.testing.assert_allclose(read.ts, clean.ts, atol=0.005)


def test_a_result_rebuilt_from_a_file_reads_as_the_result(tmp_path: Path) -> None:
    """The samples, the reference and the length of the recording are all it holds.

    A file keeps the samples alone. With the reference they were deconvolved by and
    the samples recorded, an :class:`ImpulseResponseResult` built by hand is read
    only as far as the recording holds each band, where the array is read on.
    """
    limits = (125.0, 8000.0)
    response = _room(1.0, 3, length=1.6)
    sweep = _sweep(6.0)
    take = _take(response, sweep, 2.0, 20.0, 3)
    result = room.impulse_response(take, sweep, FS)
    path = tmp_path / "response.wav"
    sf.write(path, np.asarray(result), FS, subtype="DOUBLE")
    rebuilt = room.ImpulseResponseResult(
        sf.read(path)[0],
        FS,
        "spectral",
        reference=sweep,
        n_recorded_samples=take.size,
    )
    read, messages = _read(rebuilt, limits)
    expected, advisories = _read(result, limits)
    assert_same(read, expected)
    assert messages == advisories


def test_a_noise_that_drops_while_the_recording_runs_is_not_read_as_a_decay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The result itself, of a take whose noise falls 20 dB 1.5 s after the sweep.

    The recording holds the sweep in every band to well past there, so that
    its stop does not leave the fall out. Read on the noise after it, the
    octaves from 250 Hz to 4 kHz gave T30 of 7.0 s to 8.6 s, and T20 of 5.1 s
    and 7.2 s in the upper two, for a room of 0.6 s.
    """
    limits = (250.0, 4000.0)
    response = _room(0.6, 1)
    sweep = _sweep(2.0)
    quiet = _take(response, sweep, 6.0, None, 1)
    noise = _take(response, sweep, 6.0, 20.0, 1) - quiet
    noise[round(3.5 * FS) :] *= 0.1
    result = room.impulse_response(quiet + noise, sweep, FS)
    read = _read(result, limits)[0]
    clean = _read(response, limits)[0]
    assert np.all(read.t20_valid)
    assert np.all(_deviation(read.t20, clean.t20) <= 0.02)
    assert np.isnan(read.t30[1:]).all()
    np.testing.assert_allclose(read.ts, clean.ts, atol=5e-4)
    # A band read to where its background fell ends in it, whatever the
    # record holds before the direct sound.
    monkeypatch.setattr(_decay, "_over_its_background", lambda *_: True)
    np.testing.assert_array_equal(_read(result, limits)[0].ts, read.ts)


@pytest.mark.parametrize(
    ("decay_s", "silence_s", "snr_db", "array_t30"),
    [(1.0, 0.1, 60.0, 0.976), (1.0, 0.1, 30.0, 1.002), (2.5, 1.25, 40.0, 2.497)],
)
def test_the_top_band_of_a_short_silence_keeps_10_db_clear_of_its_stop(
    decay_s: float, silence_s: float, snr_db: float, array_t30: float
) -> None:
    """Declared loss: the 8 kHz T30 of a recording stopped soon after a 6 s sweep.

    The sweep has played nine tenths of the 8 kHz octave 0.55 s before it
    ends, so that band is read to 0.61 s after its direct sound (1.76 s for
    the room of 2.5 s), where its decay has fallen 37 dB (42 dB): short of
    the 45 dB its T30 is read to and the 10 dB this library keeps over the
    point a band is truncated at (ISO 3382-1:2009, 5.3.3), so T30 is not
    valid. The bare
    array reads past that point into the tail, and these three values come
    out right (0.998 s and 2.500 s for the room), as every other value of
    that tail does not.
    """
    limits = (125.0, 8000.0)
    length = 1.6 if decay_s < 2.0 else 4.0
    response = _room(decay_s, 1, length=length)
    sweep = _sweep(6.0)
    result = room.impulse_response(
        _take(response, sweep, silence_s, snr_db, 1), sweep, FS
    )
    read, messages = _read(result, limits)
    array = _read(np.asarray(result), limits)[0]
    assert not messages
    assert not bool(read.t30_valid[-1])
    assert bool(array.t30_valid[-1])
    assert array.t30[-1] == pytest.approx(array_t30, abs=0.0015)


@pytest.mark.parametrize(
    ("silence_s", "name", "array_value"), [(0.0, "t20", 1.912), (0.3, "t30", 1.938)]
)
def test_the_top_band_of_a_recording_stopped_soon_after_a_long_sweep(
    silence_s: float, name: str, array_value: float
) -> None:
    """Declared loss: the 8 kHz octave of a room of 2 s, the recording stopped soon after a 10 s sweep.

    The same class as above. The sweep has played nine tenths of the 8 kHz
    octave 0.92 s before it ends, so with the recording stopped with the
    sweep that band is read to 0.88 s after its direct sound, where its decay
    of 2 s has fallen 26 dB, and reads no T20; stopped 0.3 s after the
    sweep, it is read to 1.18 s and 36 dB, and reads T20 (1.983 s for
    1.985 s) but no T30. The bare array reads past that point into the tail:
    T20 1.912 s and T30 1.938 s, valid, for 1.985 s and 1.988 s, 3.7 % and
    2.5 % short.
    """
    limits = (125.0, 8000.0)
    response = _room(2.0, 2)
    sweep = _sweep(10.0)
    result = room.impulse_response(
        _take(response, sweep, silence_s, 60.0, 5), sweep, FS
    )
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    assert not bool(getattr(read, f"{name}_valid")[-1])
    assert bool(getattr(array, f"{name}_valid")[-1])
    assert getattr(array, name)[-1] == pytest.approx(array_value, abs=0.0015)


@pytest.mark.parametrize(
    ("sweep_s", "silence_s", "name", "level_db", "array_value"),
    [(3.0, 0.15, "t30", -44.5, 0.524), (1.0, 0.25, "t20", -34.7, 0.512)],
)
def test_the_top_band_of_a_short_room_on_the_edge_of_its_stop(
    sweep_s: float, silence_s: float, name: str, level_db: float, array_value: float
) -> None:
    """Declared loss: the 8 kHz octave of a room of 0.5 s stopped soon after a short sweep.

    The same class as above, on its edge. Noise 30 dB under. The band is
    read to 0.38 s after its direct sound after a 3 s sweep (0.29 s after a
    1 s sweep), and its decay line, fitted down to that point, leaves a
    tail 44.5 dB (34.7 dB) under the whole energy: within the 10 dB this
    library keeps over it of the 35 dB its T30 is read to (the 25 dB of
    T20), so the value is not valid. The bare array reads past that point
    into the tail, and reads T30 0.524 s (T20 0.512 s), valid, for 0.498 s
    (0.506 s).
    """
    limits = (63.0, 8000.0)
    response = _room(0.5, 1)
    sweep = _sweep(sweep_s)
    result = room.impulse_response(
        _take(response, sweep, silence_s, 30.0, 11), sweep, FS
    )
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    assert read.truncation_level[-1] == pytest.approx(level_db, abs=0.05)
    assert not bool(getattr(read, f"{name}_valid")[-1])
    assert bool(getattr(array, f"{name}_valid")[-1])
    assert getattr(array, name)[-1] == pytest.approx(array_value, abs=0.0015)


def test_the_bands_of_a_1_s_sweep_stopped_with_its_recording() -> None:
    """Declared loss: the same class in every band a short sweep leaves short of its range.

    A 1 s sweep, a room of 1 s, the recording stopped with the sweep, noise
    50 dB under. Each band is read to where the recording stops holding
    what the sweep played in it, 0.77 s after the direct sound at 63 Hz down
    to 0.04 s at 8 kHz, and keeps 10 dB clear of that point: from 250 Hz up no T20
    and from 125 Hz up no T30 is read, and from 250 Hz up no EDT is valid. The
    T20 of 63 Hz and 125 Hz, 1.222 s and 0.992 s, are the room's and are not
    valid: all the part recorded whole shows is that their decay curves start at
    least 41.5 dB and 36.9 dB over the background, of the 41.6 dB and 39.5 dB
    asked of them. The bare array reads
    past it, into a tail that holds the band less and less: T20 and T30 at
    125 Hz and 250 Hz within 5 % (0.987 s and 1.074 s, 0.982 s and 0.960 s,
    for 0.992 s and 1.099 s, 1.006 s and 1.009 s), and from 500 Hz up values
    8 % to 80 % short; EDT at 500 Hz and 1 kHz within 2 % (0.937 s and
    0.917 s for 0.943 s and 0.936 s), and from 2 kHz up 7 % to 57 % short;
    all flagged valid but the T20 and T30 of 8 kHz, 0.255 s and 0.198 s, which
    fall faster further down than one decay does.
    """
    response = _room(1.0, 1)
    sweep = _sweep(1.0)
    result = room.impulse_response(_take(response, sweep, 0.0, 50.0, 11), sweep, FS)
    read = _read(result)[0]
    array = _read(np.asarray(result))[0]
    clean = _read(response)[0]
    assert not np.any(read.t20_valid)
    assert not np.any(read.t30_valid[1:])
    assert read.t20[:2] == pytest.approx(clean.t20[:2], rel=1e-3)
    assert bool(np.all(array.t20_valid[:2]))
    assert _deviation(array.t20, clean.t20)[0] < 0.001
    assert read.decay_range is not None
    assert read.decay_range_is_lower_bound is not None
    assert read.decay_range[:2] == pytest.approx([41.5, 36.9], abs=0.1)
    assert bool(np.all(read.decay_range_is_lower_bound[:2]))
    for name in ("t20", "t30"):
        valid = getattr(array, f"{name}_valid")
        deviation = _deviation(getattr(array, name), getattr(clean, name))
        assert valid[1:].tolist() == [True] * 6 + [False]
        assert np.all(deviation[1:3] <= 0.05)
        assert np.all(deviation[3:] > 0.05)
    assert not np.any(read.edt_valid[2:])
    deviation = _deviation(array.edt, clean.edt)
    assert np.all(array.edt_valid[3:])
    assert np.all(deviation[3:5] <= 0.05)
    assert np.all(deviation[5:] > 0.05)


def test_a_recording_stopped_with_the_sweep_reads_no_broadband_decay_time() -> None:
    """Declared loss: broadband T20, T30 and EDT of a recording stopped with a 10 s sweep.

    A room of 1 s, noise 60 dB under. The broadband response is read only
    as far as the recording runs after the sweep, 0.015 s, which holds no
    decay at all (ISO 18233:2006, B.2), and the advisory says so; 0.3 s
    after the sweep it holds 16 dB, short of the 10 dB EDT is read to and
    the 10 dB kept under it, and reads none either, as the same record cut
    by hand at N - M + 1 does. The bare array reads T20 0.951 s, T30 0.954 s
    and EDT 0.965 s, valid, for 0.998 s, 1.000 s and 1.009 s, 4 % to 5 %
    short, from a response low-passed more and more as the sweep leaves each
    band, and 0.976 s, 0.968 s and 1.008 s with 0.3 s recorded after the
    sweep.
    """
    response = _room(1.0, 2)
    sweep = _sweep(10.0)
    for silence_s, array_values in (
        (0.0, (0.951, 0.954, 0.965)),
        (0.3, (0.976, 0.968, 1.008)),
    ):
        result = room.impulse_response(
            _take(response, sweep, silence_s, 60.0, 5), sweep, FS
        )
        read, messages = _read(result, None)
        array = _read(np.asarray(result), None)[0]
        assert not bool(read.t20_valid[0] | read.t30_valid[0] | read.edt_valid[0])
        assert any(m.startswith("The recording runs") for m in messages)
        assert bool(array.t20_valid[0] & array.t30_valid[0] & array.edt_valid[0])
        read_whole = (array.t20[0], array.t30[0], array.edt[0])
        assert read_whole == pytest.approx(array_values, abs=0.0015)


@pytest.mark.parametrize(
    ("silence_s", "message"),
    [
        (0.0, "The recording runs 0.015 s after its reference ends"),
        (
            0.05,
            "The broadband response decays 19 dB before the end of what the "
            "recording holds of it",
        ),
    ],
)
def test_a_recording_stopped_with_the_sweep_reads_no_broadband_clarity(
    silence_s: float, message: str
) -> None:
    """Declared loss: broadband C50, C80, D50 and Ts of a recording stopped within 0.1 T of a 10 s sweep.

    The same take as above. Read 0.015 s or 0.065 s after its direct sound,
    the broadband response holds no 80 ms: C80 is NaN, and Ts, with no line
    to continue past that point, holds the first milliseconds only, 0 ms
    and 7 ms for 70 ms; an advisory names the cause. The bare array reads
    C80 3.60 dB and 3.51 dB and Ts 67 ms and 68 ms for 3.25 dB and 70 ms,
    from a response low-passed more and more as the sweep leaves each band.
    Recorded 0.3 s after the sweep, the broadband response reads them within
    one just-noticeable difference of the room's.
    """
    response = _room(1.0, 2)
    sweep = _sweep(10.0)
    clean = _read(response, None)[0]
    result = room.impulse_response(
        _take(response, sweep, silence_s, 60.0, 5), sweep, FS
    )
    read, messages = _read(result, None)
    array = _read(np.asarray(result), None)[0]
    assert np.isnan(read.c80[0])
    assert abs(read.ts[0] - clean.ts[0]) > _JND["ts"]
    assert any(m.startswith(message) for m in messages)
    for name, jnd in _JND.items():
        assert abs(getattr(array, name)[0] - getattr(clean, name)[0]) <= jnd
    later = room.impulse_response(_take(response, sweep, 0.3, 60.0, 5), sweep, FS)
    read = _read(later, None)[0]
    for name, jnd in _JND.items():
        assert abs(getattr(read, name)[0] - getattr(clean, name)[0]) <= jnd


def test_the_broadband_response_is_read_only_as_far_as_the_recording_runs() -> None:
    """Declared loss: broadband T20 and T30 of a recording stopped 0.5 s after the sweep.

    The broadband response holds every frequency, the highest ones last, so
    it is read only as far as the recording holds the whole sweep, the gap
    after it (ISO 18233:2006, B.2): 0.5 s of a decay of 1 s, 28 dB, and
    neither T20 nor T30 is read; the advisory says how long the recording
    ran and that the bands are read further. The bare array reads 0.999 s
    and 0.984 s for 0.997 s and 0.998 s, from a response low-passed more
    and more as the sweep leaves each band: 0.3 s after a 3 s sweep it
    reads 0.911 s and 0.885 s, valid.
    """
    response = _room(1.0, 1, length=1.6)
    sweep = _sweep(6.0)
    result = room.impulse_response(_take(response, sweep, 0.5, 40.0, 1), sweep, FS)
    read, messages = _read(result, None)
    array = _read(np.asarray(result), None)[0]
    assert not bool(read.t20_valid[0])
    assert not bool(read.t30_valid[0])
    assert any(
        m.startswith("The recording runs 0.509 s after its reference") for m in messages
    )
    assert (array.t20[0], array.t30[0]) == pytest.approx((0.999, 0.984), abs=0.0015)
    short = _sweep(3.0)
    tail = room.impulse_response(_take(response, short, 0.3, 40.0, 1), short, FS)
    array = _read(np.asarray(tail), None)[0]
    assert bool(array.t20_valid[0])
    assert bool(array.t30_valid[0])
    assert (array.t20[0], array.t30[0]) == pytest.approx((0.911, 0.885), abs=0.0015)


@pytest.mark.parametrize(
    ("decay_s", "sweep_s", "silence_s", "snr_db"),
    [(1.0, 6.0, 1.6, 30.0), (0.5, 6.0, 3.0, 25.0)],
)
def test_a_broadband_decay_the_gap_holds_is_not_sent_to_record_longer(
    decay_s: float, sweep_s: float, silence_s: float, snr_db: float
) -> None:
    """The gap after the sweep holds the whole broadband decay, which ends in its background.

    T30 is not valid for the noise the take holds, not for the length of
    the gap: the broadband response reads what the record cut by hand at
    N - M + 1 reads, within 0.01 %, and no advisory sends the caller to record longer
    after the reference, which would change nothing.
    """
    response = _room(decay_s, 1, length=1.6 if decay_s == 1.0 else 3.0)
    sweep = _sweep(sweep_s)
    take = _take(response, sweep, silence_s, snr_db, 1)
    result = room.impulse_response(take, sweep, FS)
    read, messages = _read(result, None)
    cut = _read(np.asarray(result)[: take.size - sweep.size + 1], None)[0]
    assert bool(read.t20_valid[0])
    assert not bool(read.t30_valid[0])
    assert not any(m.startswith("The recording runs") for m in messages)
    assert not bool(cut.t30_valid[0])
    assert read.t20[0] == pytest.approx(cut.t20[0], rel=1e-4)


def test_after_a_noise_reference_the_silence_must_hold_the_decay() -> None:
    """Declared loss: a reference that is no sweep plays every band to its end.

    6 s of white noise, a room of 1 s, the recording stopped 0.5 s after the
    reference: each band stops nine tenths of the reference before the end
    of the recording, 1.03 s to 1.07 s after its direct sound, and the
    broadband response 0.45 s after it. The broadband T20 and T30 are not read, where the
    bare array reads 0.995 s and 0.990 s for 0.997 s and 0.998 s, and the
    broadband EDT, 0.993 s in both, is not valid: the part recorded whole
    shows its decay curve start at least 27 dB over the background, and
    5.3.2 asks 35 dB. Every T20 and T30 of the octaves is valid, the 125 Hz
    T30 0.987 s where the array reads 0.991 s. Past the lag N - M a
    linear deconvolution returns the response scaled by the share of the
    reference the recording holds, the same in every band of a noise.
    """
    reference = 0.3 * np.random.default_rng(5).standard_normal(6 * FS)
    result = room.impulse_response(
        _take(_room(1.0, 1, length=1.6), reference, 0.5, 40.0, 1), reference, FS
    )
    read = _read(result, None)[0]
    array = _read(np.asarray(result), None)[0]
    assert not bool(read.t20_valid[0])
    assert not bool(read.t30_valid[0])
    assert (array.t20[0], array.t30[0]) == pytest.approx((0.995, 0.990), abs=0.0015)
    bands = _read(result, (125.0, 8000.0))[0]
    array_bands = _read(np.asarray(result), (125.0, 8000.0))[0]
    assert not bool(read.edt_valid[0])
    assert bool(array.edt_valid[0])
    assert (read.edt[0], array.edt[0]) == pytest.approx((0.993, 0.993), abs=0.0015)
    assert np.all(bands.t20_valid & bands.t30_valid & array_bands.t30_valid)
    assert (bands.t30[0], array_bands.t30[0]) == pytest.approx(
        (0.987, 0.991), abs=0.0015
    )


def test_a_short_noise_reference_reads_no_t20() -> None:
    """Declared loss: 1 s of white noise as the reference, a room of 1 s, 0.5 s of recording after it.

    Every band stops 0.54 s to 0.57 s after its direct sound, where the
    response is scaled by a share of the reference that falls from one
    0.45 s after it: no T20 is valid from 125 Hz to 8 kHz, and the advisory
    names the cause. The bare array reads 1.096 0.996 1.007 1.016 0.993
    0.982 s valid from 250 Hz to 8 kHz, for 1.099 1.003 1.030 1.027 1.004
    0.994 s, every one short:
    the taper of the deconvolution bends what lies past 0.5 s. No share
    keeps them and reads sweeps right: one half keeps them, 0.6 % to 4.2 %
    short, and reads the 8 kHz T30 of a 6 s sweep 1.6 % to 2.2 % long, where
    nine tenths reads it within 0.21 %.
    """
    limits = (125.0, 8000.0)
    reference = 0.3 * np.random.default_rng(5).standard_normal(FS)
    result = room.impulse_response(
        _take(_room(1.0, 1, length=1.6), reference, 0.5, 40.0, 1), reference, FS
    )
    read, messages = _read(result, limits)
    array = _read(np.asarray(result), limits)[0]
    assert not np.any(read.t20_valid)
    assert any(m.startswith("No band reads a valid T20 or T30") for m in messages)
    assert np.all(array.t20_valid[1:])
    assert np.asarray(array.t20[1:]) == pytest.approx(
        [1.096, 0.996, 1.007, 1.016, 0.993, 0.982], abs=0.0015
    )


def test_a_2_s_noise_reference_reads_no_t30() -> None:
    """Declared loss: 2 s of white noise as the reference, a room of 1 s, 0.5 s of recording after it.

    The same class as above: every band stops 0.65 s after its direct
    sound with its decay curve at least 37 dB to 39 dB over its noise, short
    of what T30 is read to, so no T30 is valid from 125 Hz to 8 kHz. T20 is
    valid from 250 Hz up, within 0.7 % of the room's, and at 125 Hz, 0.977 s
    for 0.992 s, 2 dB short of the 39.6 dB its band is asked for. The bare
    array reads every T20 valid, and six
    T30, 0.969 0.999 1.008 1.005 0.977 0.974 s at 125 Hz, 250 Hz and 1 kHz
    to 8 kHz, for 1.006 1.009 1.018 1.014 1.002 0.998 s, each short by up
    to 3.7 %.
    """
    limits = (125.0, 8000.0)
    reference = 0.3 * np.random.default_rng(5).standard_normal(2 * FS)
    result = room.impulse_response(
        _take(_room(1.0, 1, length=1.6), reference, 0.5, 40.0, 9), reference, FS
    )
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    assert not np.any(read.t30_valid)
    assert np.array_equal(read.t20_valid, [False] + 6 * [True])
    clean = _read(_room(1.0, 1, length=1.6), limits)[0]
    assert np.all(_deviation(read.t20, clean.t20)[1:] < 0.007)
    assert np.all(array.t20_valid)
    valid = np.array([True, True, False, True, True, True, True])
    assert np.array_equal(array.t30_valid, valid)
    assert np.asarray(array.t30[valid]) == pytest.approx(
        [0.969, 0.999, 1.008, 1.005, 0.977, 0.974], abs=0.0015
    )


@pytest.mark.parametrize(
    ("excitation", "index", "read_db", "array_db"),
    [
        ("linear", 1, 45.96, 46.54),
        ("noise 1 s", 2, 34.08, 36.39),
        ("noise 1 s", 5, 34.82, 35.96),
        ("noise 2 s", 4, 34.73, 36.09),
    ],
)
def test_a_band_read_as_far_as_it_was_recorded_holds_its_own_dynamic_range(
    excitation: str, index: int, read_db: float, array_db: float
) -> None:
    """The tail of a deconvolution lends a band dynamic range the room did not.

    A room of 1 s, 2 s of recording after the reference, noise 20 dB under:
    an unfaded linear chirp of 6 s (the 250 Hz octave), 1 s of white noise
    (500 Hz and 4 kHz) or 2 s of it (2 kHz). Each band is read as far as the
    recording holds what the reference played in it, and its noise floor is
    the noise it holds there. The bare array reads on, where the
    deconvolution scales the noise down with the share of the reference
    recorded, and reads 0.6 dB to 2.3 dB more from that taper, not from the
    room. The flags of the two agree: the 250 Hz T20 of the chirp, 1.121 s
    for 1.099 s, has the range asked of it (37.0 dB of 36.0 dB), and no EDT
    of the noise references starts 35 dB over its noise.
    """
    limits = (125.0, 8000.0)
    t = np.arange(6 * FS) / FS
    reference = {
        "linear": lambda: 0.5 * signal.chirp(t, 20.0, 6.0, 20000.0, method="linear"),
        "noise 1 s": lambda: 0.3 * np.random.default_rng(5).standard_normal(FS),
        "noise 2 s": lambda: 0.3 * np.random.default_rng(5).standard_normal(2 * FS),
    }[excitation]()
    result = room.impulse_response(
        _take(_room(1.0, 1, length=1.6), reference, 2.0, 20.0, 9), reference, FS
    )
    read = _read(result, limits)[0]
    array = _read(np.asarray(result), limits)[0]
    assert read.dynamic_range[index] == pytest.approx(read_db, abs=0.01)
    assert array.dynamic_range[index] == pytest.approx(array_db, abs=0.01)
    for name in ("edt", "t20"):
        valid = excitation == "linear"
        assert bool(getattr(read, f"{name}_valid")[index]) is valid
        assert bool(getattr(array, f"{name}_valid")[index]) is valid
    if excitation == "linear":
        assert read.t20[index] == pytest.approx(1.121, abs=0.001)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known limit: where the recording stops before the response has met "
        "its background, the record is not judged as a whole, and a later "
        "sound past the part it holds whole is not looked for. A room of "
        "0.4 s that sounds again 0.9 s after its direct sound: the recording "
        "stopped 0.3 s after a 6 s sweep, T20 0.348 s to 0.403 s, valid, from "
        "125 Hz to 8 kHz, the decay before the later sound, with no advisory; "
        "stopped 0.05 s after it, T20 0.403 s, valid, at 8 kHz, and at every "
        "other octave that is read T20 of 10.6 s to 13.8 s, both decays read as "
        "one, not flagged valid: their line leaves 674 to 743 permille."
    ),
)
@pytest.mark.parametrize("silence_s", [0.05, 0.3])
def test_a_later_sound_past_the_part_recorded_whole_is_named(silence_s: float) -> None:
    read, messages = _a_later_sound_of(silence_s)
    assert not np.any(read.t20_valid)
    assert any("sounds again" in m for m in messages)


def test_two_decays_read_as_one_are_not_flagged_valid() -> None:
    """The recording of the test before, stopped 1.0 s after the sweep.

    Each octave but the one at 1 kHz, which sounds again and is not read, holds
    both decays and reads T20 of 9.95 s to 13.75 s in a room of 0.4 s. No
    straight line stands for the two: each fit leaves 652 to 743 permille.
    """
    read, messages = _a_later_sound_of(1.0)
    assert any("sounds again" in m for m in messages)
    held = np.isfinite(read.t20)
    assert np.flatnonzero(~held).tolist() == [4]
    assert read.nonlinearity_t20 is not None
    assert np.min(read.nonlinearity_t20[held]) == pytest.approx(652.0, abs=1.0)
    assert np.min(read.t20[held]) == pytest.approx(9.953, abs=0.01)
    assert not np.any(read.t20_valid)
    assert not np.any(read.t30_valid)


def test_a_curve_that_is_not_straight_is_not_laid_to_a_short_recording() -> None:
    """The recording of the two before, stopped 0.05 s after the sweep, to 4 kHz.

    Every T20 read is over the range and the product asked of it and is not
    valid for its line, nor beside a T30 half as long. A longer recording would
    not straighten it, so the advisory that asks for one, given where no band
    reads a valid T20 or T30, is not given.
    """
    read, messages = _a_later_sound_of(0.05, (125.0, 4000.0))
    asked = replace(read, nonlinearity_t20=None, t30=np.full(read.t30.shape, np.nan))
    assert np.any(asked.t20_valid)
    assert not np.any(read.t20_valid | read.t30_valid)
    assert not any(m.startswith("No band reads a valid") for m in messages)


def _a_later_sound_of(
    silence_s: float, limits: tuple[float, float] = OCTAVES
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """A room of 0.4 s that sounds again at 0.9 s, recorded ``silence_s`` past."""
    once = _room(0.4, 1)
    response = once.copy()
    response[int(0.9 * FS) :] += 0.3 * once[: response.size - int(0.9 * FS)]
    sweep = _sweep(6.0)
    result = room.impulse_response(
        _take(response, sweep, silence_s, 40.0, 3), sweep, FS
    )
    return _read(result, limits)


def test_the_thirds_of_a_take_with_noise_20_db_under_read_the_room() -> None:
    """Every one-third octave the object flags lies within 3 % of the room's.

    A room of 1 s, a 6 s sweep, 1.6 s of recording after it, noise 20 dB
    under. The 50 Hz one-third octave is read as far as the recording holds
    the sweep in it, 6.79 s after its direct sound, and its T30, 0.935 s for
    0.939 s, is valid: its decay curve starts 55.3 dB over its noise, of the
    54.7 dB a band 11.5 Hz wide is asked for there, where its peak stands
    only 53.3 dB over it. The bare array reads 0.939 s there, valid too. Read
    to its end it gave 21 T30 of the 24 thirds over 5 % from the room's, up to
    15.6 s; read to where the noise of each band falls, it gives one, 6 % off,
    and none from 1.6 kHz up, where the noise stands too near.
    """
    limits = (50.0, 10000.0)
    response = _room(1.0, 1, length=4.0)
    sweep = _sweep(6.0)
    result = room.impulse_response(_take(response, sweep, 1.6, 20.0, 77), sweep, FS)
    read = _read(result, limits, fraction=3)[0]
    array = _read(np.asarray(result), limits, fraction=3)[0]
    clean = _read(response, limits, fraction=3)[0]
    assert read.t30[0] == pytest.approx(0.935, abs=0.001)
    assert read.dynamic_range[0] == pytest.approx(53.3, abs=0.1)
    assert read.decay_range is not None
    assert read.decay_range[0] == pytest.approx(55.3, abs=0.1)
    assert bool(read.t30_valid[0])
    assert bool(array.t30_valid[0])
    assert array.t30[0] == pytest.approx(0.939, abs=0.001)
    assert np.all(_deviation(read.t30, clean.t30)[read.t30_valid] < 0.03)
    assert np.all(_deviation(read.t20, clean.t20)[read.t20_valid] < 0.03)
