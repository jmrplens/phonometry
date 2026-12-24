#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Consistency of the room analysis on measured responses with no published value.

The records are those of ``tests/data/rir`` whose authors publish no room
parameter (see its README); what they are held to here follows from physics
or from a second measurement of the same thing, not from a printed number,
so none of these checks goes to the conformance report.

- **Theatre@41, the sweep chain.** OpenAIR publishes, for one take in the
  theatre, the exponential sweep played (20 Hz to 20 kHz over 15.2 s), the
  raw B-format recording of it in the room and the authors' impulse response
  of that take. The authors' response is the recording convolved with their
  inverse sweep, normalised: the residual between the two is -99.8 dB. The
  response ``impulse_response`` recovers from the W channel and the sweep
  differs from it in waveform (-20.9 dB, at the band edges, where the two
  deconvolutions regularise differently), but every room parameter of the two,
  per octave from 125 Hz to 4 kHz, agrees within 0.05 JND. The full
  deconvolution also places the harmonic images of a sweep's distortion where
  an exponential sweep puts them: ``T ln(n) / ln(f2/f1)`` before the linear
  response, for the orders 2 to 5.
- **AIR, one position measured twice.** The stairway of the RWTH institute,
  same source and microphone, measured with a maximum length sequence and
  with an exponential sweep. Per third octave from 100 Hz to 5 kHz the two
  agree within one JND in T20, C80, C50, D50 and Ts, and in EDT but at
  2.5 kHz (3.8 JND, which the snapshots pin). T30 is not compared: the MLS
  record is 1.37 s long and leaves it NaN in two bands.
- **Detmold, a dummy head and a figure of eight.** IACC does not change when
  the ears are swapped, and stays in the unit interval; the late IACC lies
  under the early one from 500 Hz up, as the late field is the more diffuse.
  The lateral fractions from a true figure-of-eight microphone (not a
  B-format channel) stay in the unit interval.
- **ChurchIR, weak bands beside strong ones.** The 100 Hz third of its
  omnidirectional response lies 28 dB under the 400 Hz third. The centre time
  of each third octave from 100 to 400 Hz is that of a band filtered forward
  and in reverse by a filter that is not the library's, the half-sum of the
  two centres, in which the delay of one pass is the advance of the other.
- **The shape of a decay.** Where the library marks both T20 and T30 valid
  on a record of one slope, T30 is at most 1.5 times T20, a curvature of 50 %
  where ISO 3382-2:2008, B.3 already calls 10 % suspect. Terry's Factory
  Warehouse breaks it, at 125 Hz (T30 43.3 s against a T20 of 3.5 s, its
  decay runs into a plateau of noise that T30 integrates) and at 4 kHz
  (1.54): a strict expected failure, which a mend turns into a failure that
  asks for this module and the snapshots to be written again. The AIR
  stairway is not held to it: both of its records read T30 1.5 to 1.6 times
  T20 at 125 Hz, so that shape is the room's, measured twice alike. PL001 is
  left out: its record is faded while the decay goes on, and the library reads
  T30 1.5 to 3.1 times T20 in ten bands; which of the two is at fault is
  open, and its snapshot waits on the change that reads such records.
"""

from __future__ import annotations

import functools
import math
from typing import Literal

import numpy as np
import pytest
import rir_records
from scipy import signal

from phonometry import room

#: The lateral weightings of ``room.early_lateral_energy_fraction``.
_Weighting = Literal["squared", "cosine"]

#: The tests share the measurements of each record on one worker (rule T19).
pytestmark = pytest.mark.xdist_group("rir-consistency")

_THEATRE = "openair/theatre41/"
#: The sweep of Theatre@41: its duration and its frequency ratio.
_SWEEP_SECONDS = 15.2
_SWEEP_RATIO = 20000.0 / 20.0
#: How far a harmonic image may lie from where the sweep puts it, s, and how
#: far it must stand over the level around it, dB.
_IMAGE_SLACK_S = 0.005
_IMAGE_PROMINENCE_DB = 15.0
#: The agreement of the recovered response with the authors', in JNDs.
_CHAIN_JNDS = 0.05


@functools.cache
def _theatre() -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    sweep, fs = rir_records.read(_THEATRE + "Sweep_20_to_20000_48000.wav")
    take, _ = rir_records.read(_THEATRE + "houseCenter02_W.wav")
    published, _ = rir_records.read(_THEATRE + "C02_W.wav")
    return sweep, take, published, fs


def test_the_recovered_response_has_the_room_parameters_of_the_published_one() -> None:
    sweep, take, published, fs = _theatre()
    recovered = room.impulse_response(take, sweep, fs, length=take.size)
    theirs = room.room_parameters(published, fs, limits=(125.0, 4000.0))
    ours = room.room_parameters(
        recovered.ir[: published.size], fs, limits=(125.0, 4000.0)
    )
    for name in ("edt", "t20", "t30", "c80", "c50", "d50", "ts"):
        deviation = rir_records.jnds(name, getattr(ours, name), getattr(theirs, name))
        assert np.all(np.abs(deviation) <= _CHAIN_JNDS), (name, deviation)


def test_the_full_deconvolution_puts_the_harmonic_images_where_the_sweep_does() -> None:
    sweep, take, _, fs = _theatre()
    full = np.asarray(room.impulse_response(take, sweep, fs, return_full=True).ir)
    energy = full**2
    peak = int(np.argmax(energy))
    for order in (2, 3, 4, 5):
        lead = _SWEEP_SECONDS * math.log(order) / math.log(_SWEEP_RATIO)
        # The images come before the linear response, so they wrap to the end.
        centre = full.size + peak - round(lead * fs)
        half = round(_IMAGE_SLACK_S * fs)
        window = energy[centre - half : centre + half]
        around = energy[centre - round(0.5 * fs) : centre - round(0.1 * fs)]
        prominence = 10.0 * math.log10(float(window.max()) / float(np.median(around)))
        assert prominence >= _IMAGE_PROMINENCE_DB, (order, prominence)


@functools.cache
def _air() -> tuple[room.RoomAcousticsResult, room.RoomAcousticsResult]:
    found = []
    for method in ("mls", "logsweep"):
        ir, fs = rir_records.read(f"air/air_stairway_1_1_1_90_{method}.wav")
        result, keys = rir_records.room_measured(ir, fs)
        assert keys == [], method
        found.append(result)
    return found[0], found[1]


#: The cells where the MLS and the sweep differ by more than one JND.
_AIR_BEYOND_ONE_JND = {"edt": (2500,)}


@pytest.mark.parametrize("quantity", ["edt", "t20", "c80", "c50", "d50", "ts"])
def test_the_mls_and_the_sweep_of_one_position_agree(quantity: str) -> None:
    mls, sweep = _air()
    deviation = rir_records.jnds(
        quantity, getattr(mls, quantity), getattr(sweep, quantity)
    )
    for band, jnd in zip(rir_records.BANDS, deviation, strict=True):
        if band in _AIR_BEYOND_ONE_JND.get(quantity, ()):
            assert abs(jnd) > 1.0, (band, jnd)
        else:
            assert abs(jnd) <= 1.0, (band, jnd)


@functools.cache
def _dummy_head() -> tuple[np.ndarray, float]:
    return rir_records.read("detmold/S2R10_dummyhead.wav")


@pytest.mark.parametrize("window", list(rir_records.IACC_WINDOWS.values()))
def test_iacc_does_not_change_when_the_ears_are_swapped(
    window: tuple[float, float | None],
) -> None:
    ears, fs = _dummy_head()
    options = {"window": window, "limits": rir_records.LIMITS, "fraction": 3}
    left_right = room.interaural_cross_correlation(ears[0], ears[1], fs, **options)
    right_left = room.interaural_cross_correlation(ears[1], ears[0], fs, **options)
    np.testing.assert_array_equal(left_right.coefficient, right_left.coefficient)
    coefficient = np.asarray(left_right.coefficient)
    assert np.all((coefficient >= 0.0) & (coefficient <= 1.0))


def test_the_late_iacc_lies_under_the_early_one_from_500_hz() -> None:
    ears, fs = _dummy_head()
    early, late = (
        room.interaural_cross_correlation(
            ears[0],
            ears[1],
            fs,
            window=rir_records.IACC_WINDOWS[name],
            limits=rir_records.LIMITS,
            fraction=3,
        )
        for name in ("early", "late")
    )
    for band, e, lt in zip(
        rir_records.BANDS, early.coefficient, late.coefficient, strict=True
    ):
        if band >= 500:
            assert lt < e, (band, e, lt)


@pytest.mark.parametrize("weighting", ["squared", "cosine"])
def test_a_true_figure_of_eight_gives_fractions_in_the_unit_interval(
    weighting: _Weighting,
) -> None:
    omni, fs = rir_records.read("detmold/S2R10_omni.wav")
    eight, _ = rir_records.read("detmold/S2R10_fig8.wav")
    result = room.early_lateral_energy_fraction(
        omni,
        eight,
        fs,
        weighting=weighting,
        limits=rir_records.LIMITS,
        fraction=3,
    )
    fraction = np.asarray(result.energy_fraction)
    assert np.all((fraction >= 0.0) & (fraction <= 1.0))


#: The most T30 may exceed T20 where both are valid (module docstring).
_MOST_T30_OVER_T20 = 1.5

#: The records of one slope held to it, with the channel read.
_ONE_SLOPE = (
    ("churchir/SL_MC_OMNI_1.wav", 0),
    ("openair/theatre41/C02_W.wav", 0),
    ("openair/creswell-crags/6_r_pinholemouth_s_pinholepath.wav", 0),
    ("detmold/S2R10_omni.wav", 0),
    ("bras/CR1_RIR_DoorAngle1_LS1_MP4_Genelec8020c_LSorientation-04.wav", 0),
)


#: The advisories each record raises, by key (``rir_records.warning_key``).
_ADVISORIES = {
    "openair/terrys-factory-warehouse/terrys_warehouse_omni.wav": [
        "RoomAcousticsWarning: The # Hz band decays # dB before its noise floor "
        "or the end of the record"
    ],
}


def _ratios(relative: str, channel: int) -> list[tuple[int, float]]:
    """The bands where T20 and T30 are both valid, with T30 / T20."""
    samples, fs = rir_records.read(relative)
    ir = samples if samples.ndim == 1 else samples[channel]
    result, keys = rir_records.room_measured(ir, fs)
    assert keys == _ADVISORIES.get(relative, []), keys
    both = np.asarray(result.t20_valid) & np.asarray(result.t30_valid)
    ratio = np.asarray(result.t30) / np.asarray(result.t20)
    return [
        (band, float(r))
        for band, r, valid in zip(rir_records.BANDS, ratio, both, strict=True)
        if valid
    ]


@pytest.mark.parametrize(("relative", "channel"), _ONE_SLOPE)
def test_t30_stays_within_half_again_t20_on_a_record_of_one_slope(
    relative: str, channel: int
) -> None:
    for band, ratio in _ratios(relative, channel):
        assert ratio <= _MOST_T30_OVER_T20, (band, ratio)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Terry's Factory Warehouse: T30 integrates the plateau of noise at 125 Hz "
        "(43.3 s against a T20 of 3.5 s) and reads 1.54 times T20 at 4 kHz, both "
        "marked valid (module docstring)"
    ),
)
def test_t30_stays_within_half_again_t20_in_terrys_warehouse() -> None:
    relative = "openair/terrys-factory-warehouse/terrys_warehouse_omni.wav"
    for band, ratio in _ratios(relative, 0):
        assert ratio <= _MOST_T30_OVER_T20, (band, ratio)


#: The response of ChurchIR, and the centre times the two filterings read in
#: its third octaves from 100 to 400 Hz, ms.
_CHURCH = "churchir/SL_MC_OMNI_1.wav"
_CHURCH_TS_MS = (200.1, 282.5, 257.0, 396.4, 330.1, 237.4, 157.2)


def _centre_both_ways(
    response: np.ndarray, origin: int, fs: float, centre: float
) -> tuple[float, float]:
    """The centre time of a band with no delay, ms, and its energy.

    A Butterworth one-third octave of twelve poles, run forward over the
    response between zeros and in reverse, the mean of the last tenth taken off
    its samples in each: the half-sum of the two centres of gravity.
    """
    edges = [centre * 10.0**-0.05, centre * 10.0**0.05]
    sections = signal.butter(6, edges, "bandpass", fs=fs, output="sos")
    n, pad = response.size, int(3.0 * fs)
    padded = np.pad(response, pad)
    times = np.arange(padded.size) - pad - origin
    recorded = times[pad : pad + n]
    centres, energies = [], []
    for band in (
        signal.sosfilt(sections, padded),
        signal.sosfilt(sections, padded[::-1])[::-1],
    ):
        power = band * band
        noise = float(np.mean(power[pad + n - n // 10 : pad + n]))
        energy = float(np.sum(power)) - noise * n
        moment = float(np.dot(times, power)) - noise * float(np.sum(recorded))
        centres.append(1e3 * moment / energy / fs)
        energies.append(energy)
    return 0.5 * (centres[0] + centres[1]), energies[0]


def test_the_centre_time_of_a_weak_band_beside_a_strong_one_is_its_own() -> None:
    """Ts of ChurchIR's third octaves from 100 to 400 Hz, within 2 ms.

    Against the half-sum of the centres of each band filtered forward and in
    reverse (:func:`_centre_both_ways`), with the response cut 1 ms before its
    onset; measured, 1.0 ms at most. The 100 Hz third lies 28 dB under the
    400 Hz third. 4.1.0 read the filtered band with its delay in it, 243.9 ms
    where the band holds 199.1 ms, and 311.7 ms in the 125 Hz third where it
    holds 282.3 ms. The area under the curve of the response windowed before
    the filter gives 245.1 ms and 312.8 ms: every sample that curve leaves out
    cuts the strong bands open, and what that puts in a weak one is not small
    beside what the band holds.
    """
    samples, fs = rir_records.read(_CHURCH)
    ir = samples if samples.ndim == 1 else samples[0]
    result, _ = rir_records.room_measured(ir, fs)
    power = ir * ir
    onset = int(np.flatnonzero(power >= 0.01 * np.max(power))[0])
    start = onset - int(0.001 * fs)
    energies = []
    for band, stated in enumerate(_CHURCH_TS_MS):
        centre = float(result.frequencies[band])
        independent, energy = _centre_both_ways(ir[start:], onset - start, fs, centre)
        energies.append(energy)
        assert 1e3 * result.ts[band] == pytest.approx(stated, abs=0.1), centre
        assert 1e3 * result.ts[band] == pytest.approx(independent, abs=2.0), centre
    assert 10.0 * math.log10(energies[-1] / energies[0]) == pytest.approx(28.0, abs=0.5)
