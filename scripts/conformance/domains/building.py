#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Domain 6 - Room & building acoustics, as measured.

Everything the standards ask a laboratory or a field team to measure and rate:
reverberation time and its evaluation ranges (ISO 3382-2, ISO 18233), the
single-number ratings of airborne and impact insulation (ISO 717-1/-2),
absorption in a reverberation room (ISO 354), speech level distribution in
open-plan offices (ISO 3382-3), the field and laboratory insulation methods
(ISO 10140, ISO 16283, ISO 10052, ISO 15186-1, ISO 16251-1) and the flanking
measurement of ISO 10848.

With them come the structural quantities the prediction models need as inputs
and that have their own measurement standards: dynamic stiffness of resilient
materials (EN 29052-1), mechanical mobility and receptance (ISO 7626), dynamic
transfer stiffness of resilient elements (ISO 10846), sound power from surface
vibration (ISO/TS 7849) and structure-borne sound power of building equipment
(EN 15657, EN 12354-5). Suspended-ceiling plenum flanking is anchored on
published ASTM E1414 laboratory reports.

The analysis of an impulse response by bands (ISO 3382-1, ISO 3382-2) has a
second domain of its own. Neither part prints a worked decay time or energy
ratio, so the error of the analysis is measured against responses whose truth
is a closed form, and tabulated by quantity, way of filtering, band, product
B T and decay range: the mean of the error and its standard deviation, from
seeded generators.
"""

from __future__ import annotations

import dataclasses
import functools
import math
import warnings
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, NamedTuple

import numpy as np
import reference_data as ref
from scipy import signal as sg

import phonometry as ph
from phonometry.room._shared import BandBank

from ..registry import (
    LEVEL_SCALE,
    Basis,
    Outcome,
    _fmt,
    bounded,
    cell_print,
    count,
    exact,
    mask,
    numeric,
    record,
    register,
    residue_text,
)
from .levels import _FS

#: The 18 one-third-octave bands of ISO 10140, 100 Hz to 5000 Hz.
_LAB_BANDS_18 = [
    *(100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0, 500.0, 630.0),
    *(800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0),
]

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import ArrayLike

    from phonometry.building import InSituElementResult
    from phonometry.building.measurement.ratings import ReferenceFloor

_A60 = 6.0 * math.log(10.0)


def _exponential_ir(t60: float, seconds: float) -> np.ndarray:
    t = np.arange(round(seconds * _FS)) / _FS
    return np.asarray(np.exp(-0.5 * _A60 * t / t60))


@register(
    "Room & building acoustics",
    "ISO 3382-2:2008 5.3.3",
    "T30 from a synthetic exponential decay (T=1.0 s)",
    basis=Basis.CLOSED_FORM,
)
def _chk_room_t30() -> Outcome:
    t60 = 1.0
    res = ph.room.room_parameters(_exponential_ir(t60, 3.0 * t60), _FS, limits=None)
    return exact(t60, float(res.t30[0]), unit="s", places=4)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.1)",
    "Sound strength of a response scaled against its free-field reference",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_sound_strength_ratio() -> Outcome:
    # G is a ratio of energies, so a response that is the reference times k
    # has G = 20 lg k whatever the waveform. k = 2 is exact in binary
    # floating point, which leaves only the logarithm.
    reference = np.zeros(round(0.2 * _FS))
    reference[round(0.01 * _FS)] = 1.0
    res = ph.room.sound_strength(2.0 * reference, reference, _FS, limits=None)
    return exact(20.0 * math.log10(2.0), float(res.strength[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.2)",
    "Sound pressure exposure level of a 1 Pa burst held for 0.5 s",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_exposure_level() -> Outcome:
    # E = 0.5 Pa^2 s over T0 = 1 s and p0 = 20 uPa.
    burst = np.ones(round(0.5 * _FS))
    expected = 10.0 * math.log10(0.5 / (1.0 * (2.0e-5) ** 2))
    computed = float(
        np.asarray(ph.room.sound_pressure_exposure_level(burst, _FS, limits=None))[()]
    )
    return exact(expected, computed, unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) A.2.1",
    "A calibration shared by both responses cancels out of G",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_shared_calibration() -> Outcome:
    # A.2.1 asks for a calibrated source because G is not scale-free, but
    # what it needs calibrated is the RATIO: a factor applied to the room
    # response and to the free-field one alike is the microphone's gain, and
    # Equation (A.1) divides it out. A factor on one of them does not cancel,
    # and the check would see it.
    reference = np.zeros(round(0.3 * _FS))
    reference[round(0.03 * _FS)] = 1.0
    t = np.arange(round(2.0 * _FS)) / _FS
    rng = np.random.default_rng(3382)
    room_ir = rng.standard_normal(t.size) * np.exp(-3.0 * math.log(10.0) * t)
    plain = ph.room.sound_strength(room_ir, reference, _FS)
    gained = ph.room.sound_strength(7.5 * room_ir, 7.5 * reference, _FS)
    worst = float(np.max(np.abs(gained.strength - plain.strength)))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=6,
        expected_label="0 dB shift",
        computed_label=f"max shift over 6 bands {residue_text(worst, 'dB')}",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eqs. (A.4)/(A.8)",
    "Free-field reference referred from 5 m to 10 m",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_free_field_reference() -> Outcome:
    expected = 20.0 * math.log10(0.5)
    computed = float(np.asarray(ph.room.free_field_reference_level(0.0, 5.0))[()])
    return exact(expected, computed, unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.5)",
    "Reverberation-room reference level, A = 0.16 V/T = 10 m2",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_reverberation_room_reference() -> Outcome:
    # Equation (A.6) with the printed 0.16: V = 200 m3 and T = 3.2 s give
    # A = 10 m2 exactly, so 10 lg(A/S0) = 10 dB and the printed 37 dB leaves
    # the reference 27 dB below the room level.
    area = 0.16 * 200.0 / 3.2
    computed = float(
        np.asarray(ph.room.reverberation_room_reference_level(80.0, area))[()]
    )
    return exact(53.0, computed, unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eqs. (A.5)/(A.9)",
    "The two printed routes to G span the 0.0206 dB their integers force",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_route_closure() -> Outcome:
    # 10 lg(1600 pi) = 37.0127 dB and 10 lg(400 pi) = 30.9921 dB differ by
    # 10 lg 4 = 6.0206 dB; the printed integers differ by 6. Both roundings
    # are correct on their own, so the library's two routes to the same G
    # must disagree by exactly the difference and by nothing else.
    #
    # The comparison is a derived identity, not a printed one. (A.5) is
    # printed for the exposure level of an impulsive source and (A.9) for
    # the level of a stationary one; the diffuse-to-free-field ratio the two
    # offsets carry is the same either way, which is why the annex prints
    # (A.7) and (A.8) as the stationary twins of (A.1) and (A.4).
    power_level, pressure_level = 100.0, 80.0
    area = 0.16 * 200.0 / 2.0
    diffuse_level = power_level + 10.0 * math.log10(4.0 / area)
    via_room = pressure_level - float(
        np.asarray(ph.room.reverberation_room_reference_level(diffuse_level, area))[()]
    )
    via_power = float(
        np.asarray(ph.room.sound_strength_from_power(pressure_level, power_level))[()]
    )
    return exact(
        10.0 * math.log10(4.0) - 6.0,
        via_power - via_room,
        scale=100.0,
        unit="dB",
        places=6,
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) A.2.1 note",
    "Energy mean of a cosine directivity over a full turn",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_directivity_energy_mean() -> Outcome:
    # The mean of cos^2 over N uniform bearings is exactly 1/2 for every
    # N >= 3, so the energy-mean level is 10 lg(1/2) below the on-axis one
    # and the answer does not depend on how the turn was sampled.
    bearings = 29
    angles = np.arange(bearings) * 2.0 * np.pi / bearings
    levels = 20.0 * np.log10(np.abs(np.cos(angles)) + 1e-300)
    return exact(
        10.0 * math.log10(0.5),
        float(np.asarray(ph.room.directivity_energy_average(levels))),
        unit="dB",
        places=6,
    )


def _lateral_pair(
    angles_deg: list[float], amplitudes: list[float], times: list[float]
) -> tuple[np.ndarray, np.ndarray]:
    """An omnidirectional and a figure-of-eight response of known geometry.

    The direct sound is a unit arrival the figure-of-eight microphone does
    not see, because ISO 3382-1:2009 A.2.4 points its null at the source.
    Each reflection reaches the omnidirectional microphone at its amplitude
    and the figure-of-eight one at that amplitude times the cosine of its
    angle of incidence, which is the law A.2.4 prints beside (A.14).
    """
    n = round(0.3 * _FS)
    omni, lateral = np.zeros(n), np.zeros(n)
    omni[100] = 1.0
    for angle, amplitude, time in zip(angles_deg, amplitudes, times, strict=True):
        index = 100 + round(time * _FS)
        omni[index] += amplitude
        lateral[index] += amplitude * math.cos(math.radians(angle))
    return omni, lateral


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.14)",
    "Early lateral energy fraction of one reflection at 45 degrees",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_lateral_fraction() -> Outcome:
    # Early energy 1 + 0.25; the lateral share is that 0.25 times cos^2(45).
    omni, lateral = _lateral_pair([45.0], [0.5], [0.020])
    expected = 0.25 * math.cos(math.radians(45.0)) ** 2 / 1.25
    res = ph.room.early_lateral_energy_fraction(omni, lateral, _FS, limits=None)
    return exact(expected, float(res.energy_fraction[0]), places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.15)",
    "Cosine-weighted lateral fraction of two mirror-image reflections",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_lateral_fraction_cosine() -> Outcome:
    # The modulus is printed in the numerator. Two reflections of equal
    # amplitude at +45 and -45 degrees reach the figure-of-eight microphone
    # with opposite sign, so without it the numerator is exactly zero; with
    # it their contributions add.
    omni, lateral = _lateral_pair([45.0, 135.0], [0.5, 0.5], [0.020, 0.030])
    expected = 2.0 * 0.25 * math.cos(math.radians(45.0)) / 1.5
    res = ph.room.early_lateral_energy_fraction(
        omni, lateral, _FS, weighting="cosine", limits=None
    )
    return exact(expected, float(res.energy_fraction[0]), places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.16)",
    "Late lateral sound level of one arrival past the early window",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_late_lateral_level() -> Outcome:
    # One lateral arrival of amplitude 0.25 at 120 ms against a unit
    # free-field reference: the level is 20 lg 0.25 with nothing else in it.
    omni, lateral = _lateral_pair([90.0], [0.5], [0.020])
    omni = np.concatenate([omni, np.zeros(round(0.2 * _FS))])
    lateral = np.concatenate([lateral, np.zeros(round(0.2 * _FS))])
    lateral[100 + round(0.120 * _FS)] = 0.25
    reference = np.zeros(round(0.2 * _FS))
    reference[480] = 1.0
    res = ph.room.late_lateral_sound_level(omni, lateral, reference, _FS, limits=None)
    return exact(20.0 * math.log10(0.25), float(res.levels[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.17)",
    "Energy average of the four late lateral octave bands",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_late_lateral_average() -> Outcome:
    # 0, 0, 0 and 6.0206 dB are energies 1, 1, 1 and 4, so a quarter of
    # their sum is 1.75 and the average is 10 lg 1.75. The arithmetic mean
    # of the same four values is 1.5051 dB, which the check separates from.
    levels = [0.0, 0.0, 0.0, 20.0 * math.log10(2.0)]
    return exact(
        10.0 * math.log10(1.75),
        ph.room.late_lateral_average(levels),
        unit="dB",
        places=6,
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex B (informative) Eqs. (B.1)/(B.2)",
    "Interaural correlation of two channels in anti-phase",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_interaural_correlation() -> Outcome:
    # The square root of (B.1) is what bounds the function by one, and the
    # modulus of (B.2) is what makes two anti-phase ears give 1: the
    # function itself reaches -1 and never +1.
    t = np.arange(round(0.5 * _FS)) / _FS
    rng = np.random.default_rng(3382)
    x = rng.standard_normal(t.size) * np.exp(-3.0 * math.log(10.0) * t)
    res = ph.room.interaural_cross_correlation(x, -x, _FS, limits=None)
    iacc = float(res.coefficient[0])
    lowest = float(np.min(res.correlation[0]))
    # Both are exact on paper; the limit is machine rounding.
    return exact(
        0.0,
        max(abs(iacc - 1.0), abs(lowest + 1.0)),
        scale=1.0,
        places=12,
        expected_label="IACC 1 and min IACF -1",
        computed_label=f"IACC {iacc:.12f}, min IACF {lowest:.12f}",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex C (informative) Eqs. (C.1)/(C.2)",
    "Stage support of one arrival in each printed window",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_stage_support() -> Outcome:
    # Both supports divide by the same unit direct sound, so each is just
    # 20 lg of the amplitude that landed inside its own window: 0.2 at 50 ms
    # for the early one, 0.1 at 400 ms for the late one.
    response = np.zeros(round(2.0 * _FS))
    response[100] = 1.0
    response[100 + round(0.050 * _FS)] = 0.2
    response[100 + round(0.400 * _FS)] = 0.1
    res = ph.room.stage_support(response, _FS, limits=None)
    early, late = float(res.early[0]), float(res.late[0])
    # Both are exact on paper; the limit is machine rounding.
    return exact(
        0.0,
        max(abs(early - 20.0 * math.log10(0.2)), abs(late - 20.0 * math.log10(0.1))),
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="ST_Early 20 lg 0.2 and ST_Late 20 lg 0.1 dB",
        computed_label=f"ST_Early {early:.9f} dB, ST_Late {late:.9f} dB",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 C.2.4",
    "The two printed stage-support standard deviations close on 12 readings",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso3382_1_stage_support_uncertainty() -> Outcome:
    # C.2.4 estimates 1 dB for one band in one position and 0.3 dB for the
    # single number, which is that over the root of the four bands times
    # three positions it averages: 1/sqrt(12) = 0.2887.
    readings = len(ph.room.STAGE_SUPPORT_BANDS_HZ) * ph.room.STAGE_SUPPORT_POSITIONS
    naive = ph.room.STAGE_SUPPORT_STANDARD_DEVIATION_DB / math.sqrt(readings)
    return numeric(
        ph.room.STAGE_SUPPORT_SINGLE_NUMBER_STANDARD_DEVIATION_DB,
        naive,
        0.05,
        unit="dB",
        places=4,
        computed_label=f"1 dB / sqrt({readings}) = {naive:.4f} dB",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Eq. (5)",
    "Standard deviation of T30, 2 s in the 1 kHz octave, n = 10, N = 12",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_decay_uncertainty() -> Outcome:
    expected = 0.55 * 2.0 * math.sqrt((1.0 + 1.52 / 10.0) / (12.0 * 710.0 * 2.0))
    computed = float(
        np.asarray(
            ph.room.reverberation_time_standard_deviation(
                2.0,
                ph.room.filter_bandwidth(1000.0),
                evaluation_range=30.0,
                decays=10,
                positions=12,
            )
        )
    )
    return exact(expected, computed, unit="s", places=8)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Eqs. (4)/(5)",
    "The two evaluation ranges differ by the printed 0.88/0.55 and decay terms",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_decay_uncertainty_ratio() -> Outcome:
    # 0.88/0.55 is exactly 1.6, so the whole ratio at equal T, B and N is
    # 1.6 sqrt((1 + 1.90/n)/(1 + 1.52/n)), which is 1.6262 at n = 10. It is
    # also the ISO 3382-2:2008 Table A.1 pair G = 88 %, H = 1.90 against
    # G = 55 %, H = 1.52 in its gamma = 5 column.
    common = {
        "bandwidth": ph.room.filter_bandwidth(1000.0),
        "decays": 10,
        "positions": 12,
    }
    wide = float(
        np.asarray(
            ph.room.reverberation_time_standard_deviation(
                2.0, evaluation_range=20.0, **common
            )
        )
    )
    narrow = float(
        np.asarray(
            ph.room.reverberation_time_standard_deviation(
                2.0, evaluation_range=30.0, **common
            )
        )
    )
    return exact(1.6 * math.sqrt(1.19 / 1.152), wide / narrow, places=8)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Eqs. (6)/(7)",
    "Shortest reliable decay time of a 125 Hz octave forward analysis",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_reliable_limit() -> Outcome:
    # B = 0.71 * 125 = 88.75 Hz, so Equation (6) puts the limit at
    # 16/88.75 = 0.1803 s, well above the 2 T_det of a fast detector.
    bandwidth = float(np.asarray(ph.room.filter_bandwidth(125.0)))
    computed = float(
        np.asarray(ph.room.min_reliable_reverberation_time(bandwidth, 0.02))
    )
    return exact(16.0 / 88.75, computed, unit="s", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Table A.1",
    "The single number of each quantity averages the bands the table names",
    basis=Basis.RECORD,
)
def _chk_iso3382_1_single_number_bands() -> Outcome:
    # A.5 prints two examples for exactly this reason: G_m averages the two
    # mid octaves and J_LFm averages four bands from 125 Hz, both under the
    # same subscript. A library that hard-codes the mid pair gets the second
    # wrong, so the check drives both through one call.
    freqs = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
    values = np.array([0.2, 0.3, 0.4, 0.5, 9.0, 9.0])
    return record(
        {"G_m": 0.45, "J_LFm": 0.35},
        {
            "G_m": ph.room.single_number_average("G", values, frequencies=freqs),
            "J_LFm": ph.room.single_number_average("J_LF", values, frequencies=freqs),
        },
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Table A.1 footnote a",
    "Only the late lateral level is energy averaged, and it differs",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_energy_average_exception() -> Outcome:
    # Footnote a sends L_J to Equation (A.17) and every other row to an
    # arithmetic mean. On four bands that disagree, the two answers are
    # nearly 3 dB apart, so the exception is not cosmetic.
    freqs = np.array([125.0, 250.0, 500.0, 1000.0])
    values = np.array([-14.0, -8.0, -5.0, 1.0])
    energetic = ph.room.single_number_average("L_J", values, frequencies=freqs)
    return exact(
        10.0 * math.log10(0.25 * float(np.sum(10.0 ** (values / 10.0)))),
        energetic,
        unit="dB",
        places=6,
        computed_label=f"{energetic:.4f} dB, against {float(np.mean(values)):.4f} dB arithmetic",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Table A.2",
    "Minimum receiver positions at the three printed hall sizes",
    basis=Basis.RECORD,
)
def _chk_iso3382_1_receiver_positions() -> Outcome:
    return record(
        {"500 seats": 6.0, "1000 seats": 8.0, "2000 seats": 10.0},
        {
            f"{seats} seats": float(np.asarray(ph.room.min_receiver_positions(seats)))
            for seats in (500, 1000, 2000)
        },
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 4.2.1",
    "A gliding directivity survey references the whole-turn energy mean",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_directivity_reference() -> Outcome:
    # 4.2.1 puts the reference at "a 360 degree energetic average in the
    # measurement plane", so the energy mean of the deviations is exactly
    # one whatever the pattern: every arc is measured against the same turn.
    bearings = round(360.0 / ph.room.DIRECTIVITY_STEP_DEG)
    angles = np.arange(bearings) * 2.0 * math.pi / bearings
    levels = 20.0 * np.log10(np.abs(np.cos(angles)) + 1e-9)
    deviations = ph.room.gliding_directivity_deviation(levels)
    return exact(
        1.0,
        float(np.mean(10.0 ** (deviations / 10.0))),
        places=9,
        expected_label="1",
    )


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Clause 9.1",
    "A one-third-octave fiche averages the six bands, not two of them",
    basis=Basis.RECORD,
)
def _chk_iso3382_1_third_octave_mid() -> Outcome:
    # 9.1 prints two routes to a single-number reverberation time and no
    # third: the two octave bands, or "averages over the six one-third-octave
    # bands from 400 Hz to 1 250 Hz". What a one-third-octave analysis must
    # not do is average the two one-third-octave bands that happen to be
    # called 500 Hz and 1 kHz, which is a sixth of the band the octave route
    # covers. The check is on which bands the route selects, because that is
    # what the two readings differ in.
    t60 = 1.4
    t = np.arange(round(4.0 * t60 * _FS)) / _FS
    rng = np.random.default_rng(3382)
    decay = rng.standard_normal(t.size) * np.exp(-0.5 * _A60 * t / t60)
    res = ph.room.room_parameters(decay, _FS, limits=(100.0, 5000.0), fraction=3)
    freqs = np.asarray(res.frequencies, dtype=np.float64)
    picked = [
        float(freqs[int(np.argmin(np.abs(freqs - band)))])
        for band in ph.room.MID_FREQUENCY_THIRD_OCTAVES_HZ
    ]
    return record(
        {
            f"band {index + 1}": band
            for index, band in enumerate((400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0))
        },
        {
            f"band {index + 1}": _nominal_third_octave(centre)
            for index, centre in enumerate(picked)
        },
        unit="Hz",
    )


def _nominal_third_octave(centre: float) -> float:
    """The nominal one-third-octave centre nearest an exact band centre."""
    from phonometry._internal.bands import _nominal_freq_for_band

    return float(_nominal_freq_for_band(centre, 3.0))


# --- ISO 3382-1 / ISO 3382-2: the analysis of one band of a response --------
#
# Neither part prints a worked decay time, clarity or centre time, so each row
# below takes a response whose answer is a closed form through the whole chain
# of one band: a damped mode at the band centre decays in the time it was
# built with, two impulses split their energy as their squares, and an
# exponential is a straight line in decibels. The bands are those of the
# default bank, each taken alone by ``limits``, and B is the bandwidth 7.1 of
# both parts prints: "For an octave filter, B = 0,71 fc, and for
# one-third-octave filter, B = 0,23 fc".

#: The octave ratio of IEC 61260-1:2014, 5.2.
_OCTAVE_RATIO = 10.0**0.3

#: Silence before the direct sound of every synthetic response, in seconds.
_PRE_ROLL_S = 0.05

_Filtering = Literal["time_reversed", "forward"]


class _DecayBand(NamedTuple):
    """One band of the analysis and the ``limits`` that select it alone."""

    name: str
    fraction: int
    limits: tuple[float, float]
    centre: float

    @property
    def bandwidth(self) -> float:
        """B of ISO 3382-1:2009, 7.1: 0.71 fc or 0.23 fc."""
        return (0.71 if self.fraction == 1 else 0.23) * self.centre

    @property
    def width(self) -> float:
        """Distance in hertz between the two band edges."""
        half = 1.0 / (2.0 * self.fraction)
        return float(self.centre * (_OCTAVE_RATIO**half - _OCTAVE_RATIO**-half))


_OCTAVE_63 = _DecayBand("63 Hz octave", 1, (60.0, 66.0), 1000.0 * _OCTAVE_RATIO**-4)
_OCTAVE_125 = _DecayBand("125 Hz octave", 1, (120.0, 130.0), 1000.0 * _OCTAVE_RATIO**-3)
_OCTAVE_250 = _DecayBand("250 Hz octave", 1, (240.0, 260.0), 1000.0 * _OCTAVE_RATIO**-2)
_OCTAVE_1K = _DecayBand("1 kHz octave", 1, (990.0, 1010.0), 1000.0)
_THIRD_100 = _DecayBand("100 Hz one-third octave", 3, (99.0, 101.0), 100.0)


def _damped_mode(
    band: _DecayBand,
    decay_time: float,
    phase: float = 0.5 * math.pi,
    *,
    seconds: float = 0.0,
) -> np.ndarray:
    """A mode at the band centre that decays 60 dB in ``decay_time``.

    ``sin(2 pi fc t + phase)`` under ``10^(-3 t / T)``, after the silence of
    :data:`_PRE_ROLL_S`. With the default phase the direct sound starts at its
    maximum. The record is three decay times long, 180 dB, and at least 0.5 s.
    """
    t = np.arange(round(max(seconds, 3.0 * decay_time, 0.5) * _FS)) / _FS
    mode = np.sin(2.0 * np.pi * band.centre * t + phase) * 10.0 ** (
        -3.0 * t / decay_time
    )
    return np.concatenate([np.zeros(round(_PRE_ROLL_S * _FS)), mode])


def _band_parameters(
    band: _DecayBand,
    response: np.ndarray,
    *,
    decay_filtering: _Filtering = "time_reversed",
    onset_time_s: float | None = None,
) -> ph.room.RoomAcousticsResult:
    """The room parameters of ``response`` in ``band`` alone."""
    return ph.room.room_parameters(
        response,
        _FS,
        limits=band.limits,
        fraction=band.fraction,
        decay_filtering=decay_filtering,
        onset_time_s=onset_time_s,
    )


def _two_impulses() -> np.ndarray:
    """A unit impulse and one of half its amplitude 100 ms later."""
    response = np.zeros(round(1.5 * _FS))
    first = round(_PRE_ROLL_S * _FS)
    response[first] = 1.0
    response[first + round(0.100 * _FS)] = 0.5
    return response


@register(
    "Room & building acoustics",
    "ISO 3382-2:2008 7.3 NOTE",
    "T20 of a damped mode at B T = 5 in the 125 Hz octave, time-reversed analysis, "
    "within the 2.5 % of an octave band of ISO 3382-2:2008 4.3.4",
    basis=Basis.CLAUSE,
    clause="ISO 3382-2:2008 4.3.4",
)
def _chk_iso3382_2_time_reversed_limit() -> Outcome:
    # The NOTE gives the time-reversed analysis its own limit: "the lower
    # limit conditions for reliable results are BT > 4 and T > Tdet/4". A mode
    # that decays in 5/B, 56 ms in this band, is inside it and far under the
    # B T > 16 of a forward analysis, which reads this same response 22 %
    # long, and 62 % long when the mode starts at zero. The NOTE prints no
    # figure for "reliable"; the one ISO 3382-2 prints for the accuracy of a
    # decay time is that of the precision method, 4.3.4: "better than 2,5 %
    # in octave bands". The row compares with the decay time of the mode
    # itself at that limit.
    decay_time = 5.0 / _OCTAVE_125.bandwidth
    res = _band_parameters(_OCTAVE_125, _damped_mode(_OCTAVE_125, decay_time))
    return numeric(decay_time, float(res.t20[0]), 0.025, unit="s", rel=True, places=5)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Eq. (6)",
    "T20 of a damped mode at B T = 16 in the 125 Hz octave, forward analysis, "
    "within the 2.5 % of an octave band of ISO 3382-2:2008 4.3.4",
    basis=Basis.CLAUSE,
    clause="ISO 3382-2:2008 4.3.4",
)
def _chk_iso3382_1_forward_limit() -> Outcome:
    # "Using traditional forward analysis, the lower limits for reliable
    # results shall be according to Equations (6) and (7)", and Equation (6)
    # is BT > 16. Reliable is held to the accuracy ISO 3382-2:2008 4.3.4
    # prints for the precision method, "better than 2,5 % in octave bands",
    # against the decay time of the mode, 16/B = 179 ms.
    decay_time = 16.0 / _OCTAVE_125.bandwidth
    res = _band_parameters(
        _OCTAVE_125, _damped_mode(_OCTAVE_125, decay_time), decay_filtering="forward"
    )
    return numeric(decay_time, float(res.t20[0]), 0.025, unit="s", rel=True, places=5)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) A.2.2",
    "EDT of a damped mode at B T = 16 in the 125 Hz octave, within the "
    "relative 5 % just noticeable difference of ISO 3382-1:2009 Table A.1",
    basis=Basis.CLAUSE,
    clause="ISO 3382-1:2009 Table A.1",
)
def _chk_iso3382_1_early_decay_time() -> Outcome:
    # A.2.2 takes the early decay time from the "best-fit linear regression
    # line of the initial 10 dB (between 0 dB and -10 dB) of the decay", which
    # on a single exponential is the decay time itself. The figure ISO 3382-1
    # prints for EDT is its just noticeable difference, "Rel. 5 %" in
    # Table A.1.
    decay_time = 16.0 / _OCTAVE_125.bandwidth
    res = _band_parameters(_OCTAVE_125, _damped_mode(_OCTAVE_125, decay_time))
    return numeric(decay_time, float(res.edt[0]), 0.05, unit="s", rel=True, places=5)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.10)",
    "C80 of two impulses 100 ms apart in the 125 Hz octave",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_clarity_band() -> Outcome:
    # The second impulse has half the amplitude of the first and arrives after
    # the 80 ms limit, so the early-to-late ratio is 1/0.25 and C80 = 20 lg 2
    # in any band: by A.3.4 "The early and late components of the impulse
    # response are filtered separately", and the filter rings the same way
    # on each.
    res = _band_parameters(_OCTAVE_125, _two_impulses())
    return exact(20.0 * math.log10(2.0), float(res.c80[0]), unit="dB", places=4)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.11)",
    "D50 of two impulses 100 ms apart in the 63 Hz octave",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_definition_band() -> Outcome:
    # Early energy 1 of a total 1.25: D50 = 0.8, in the 63 Hz octave, the
    # band of these rows whose filter rings longest.
    res = _band_parameters(_OCTAVE_63, _two_impulses())
    return exact(0.8, float(res.d50[0]), places=4)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.13)",
    "Centre time of two impulses 100 ms apart in the 125 Hz octave, within the "
    "10 ms just noticeable difference of ISO 3382-1:2009 Table A.1",
    basis=Basis.CLAUSE,
    clause="ISO 3382-1:2009 Table A.1",
)
def _chk_iso3382_1_centre_time_band() -> Outcome:
    # The centre of gravity of energies 1 at 0 and 0.25 at 100 ms is
    # 0.025/1.25 s = 20 ms after the direct sound. The octave filter rings on
    # both impulses, and the product of its two answers, where they overlap,
    # puts energy between them or takes it out, which moves the centre by what
    # the filter is, and the standard does not fix the filter; the figure
    # ISO 3382-1 prints for the centre time is its just noticeable difference,
    # 10 ms in Table A.1. The row of two impulses in the 100 Hz one-third
    # octave below holds the centre that the filter gives.
    res = _band_parameters(_OCTAVE_125, _two_impulses())
    return numeric(20.0, 1000.0 * float(res.ts[0]), 10.0, unit="ms", places=3)


# A band integrated whole holds all the energy the filter passes of each
# arrival, so the ratio of the two below is the ratio of their squared
# amplitudes whatever the filter, and the library meets it to machine
# rounding.


def _reflection_at_200_ms(amplitude: float) -> np.ndarray:
    """A unit impulse and one reflection 200 ms later, and nothing after it.

    The record ends on the reflection: digital silence between the two
    arrivals and no background noise anywhere, as in a response computed
    from image sources.
    """
    first = round(_PRE_ROLL_S * _FS)
    response = np.zeros(first + round(0.200 * _FS) + 1)
    response[first] = 1.0
    response[-1] = amplitude
    return response


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.13)",
    "Centre time of a reflection of half the amplitude 200 ms after the direct "
    "sound, in the 1 kHz octave, the record ending on it",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_centre_time_of_separate_arrivals() -> Outcome:
    # Energies 1 at 0 and 0.25 at 200 ms: Ts = 0.05/1.25 s = 40 ms. A record
    # that ends in separate arrivals holds no background noise for 5.3.3 to
    # truncate at and no decay to continue past its end, so the band is
    # integrated whole. A line fitted through the ringing of the two
    # impulses and continued past the record read 1016 ms.
    res = _band_parameters(_OCTAVE_1K, _reflection_at_200_ms(0.5))
    return exact(40.0, 1000.0 * float(res.ts[0]), unit="ms", places=4)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex A (informative) Eq. (A.11)",
    "D50 of a reflection of 0.3 of the amplitude 200 ms after the direct "
    "sound, in the 1 kHz octave, forward analysis, the record ending on it",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_definition_of_separate_arrivals() -> Outcome:
    # Early energy 1 of a total 1.09: D50 = 0.91743. Filtered forward, the
    # ringing of the direct sound decays to nothing before the reflection,
    # and a line fitted to it met that nothing 50 ms after the direct sound
    # and cut the reflection off, which left no late part to read: NaN.
    res = _band_parameters(
        _OCTAVE_1K, _reflection_at_200_ms(0.3), decay_filtering="forward"
    )
    return exact(1.0 / 1.09, float(res.d50[0]), places=5)


@register(
    "Room & building acoustics",
    "ISO 3382-1:2009 Annex C (informative) Eq. (C.1)",
    "Early stage support of one reflection at 50 ms in the 250 Hz octave",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_1_stage_support_band() -> Outcome:
    # The row of Equations (C.1)/(C.2) above is broadband; this is the lowest
    # band of the default range, where the filter rings longest against the
    # 10 ms of the direct sound. A reflection of amplitude 0.2 inside the
    # early window reads 20 lg 0.2 against the unit direct sound.
    response = np.zeros(round(2.0 * _FS))
    response[100] = 1.0
    response[100 + round(0.050 * _FS)] = 0.2
    res = ph.room.stage_support(
        response, _FS, limits=_OCTAVE_250.limits, fraction=_OCTAVE_250.fraction
    )
    return exact(20.0 * math.log10(0.2), float(res.early[0]), unit="dB", places=4)


@register(
    "Room & building acoustics",
    "ISO 3382-2:2008 Annex B (informative) Eq. (B.3)",
    "Degree of non-linearity of an exponential decay",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3382_2_nonlinearity() -> Outcome:
    # Equation (B.3) is 1000 (1 - r²) of the least-squares fit, in permille,
    # and Annex B reads it so: "Typical values of ξ are 0 ‰ to 5 ‰". A decay
    # that is exponential is a straight line and has none; the larger of the
    # T20 and T30 readings is reported.
    res = ph.room.room_parameters(_exponential_ir(1.0, 3.0), _FS, limits=None)
    readings = (res.nonlinearity_t20, res.nonlinearity_t30)
    if readings[0] is None or readings[1] is None:  # pragma: no cover - always set
        msg = "room_parameters returned no degree of non-linearity"
        raise AssertionError(msg)
    worst = max(float(readings[0][0]), float(readings[1][0]), key=abs)
    return exact(0.0, worst, scale=1000.0, unit="‰", places=4)


# --- The error of that analysis, measured against a known truth -------------
#
# The rows above are single responses. The domain below is the error budget of
# the analysis, a table: for each quantity, way of filtering, band, product
# B T and decay range, the mean of the error over a set of responses whose
# true value is known, and its standard deviation. Two rows per cell, so that
# both are data a later build is compared with.
#
# Four kinds of response, each with its truth:
#
# - a damped mode at the band centre, at eight starting phases k pi/8: it
#   decays in the T it was built with, and the split of its energy at 50 ms
#   and 80 ms is a closed form (``_tone_truth``); the centre of gravity of
#   what the band passes of it follows from its spectrum and the modulus of
#   the response of the band filter (``_band_centre_ms``);
# - that mode under stationary Gaussian noise, at a stated decay range,
#   the one the result reports and its validity flags are read from: still T;
# - two impulses, at eight positions on the sample grid, whose centre of
#   gravity in the band is a closed form of the autocorrelation of its filter;
# - exponentially decaying Gaussian noise, whose ensemble decays in T and
#   splits its energy as the exponential does. One draw of it is not the
#   ensemble, so its rows state how many draws were averaged.
#
# Every generator is seeded and the seeds are written here, so the table is
# the same on every run. No standard prints a limit for the error of the band
# analysis itself, so each cell is held to the figure ISO 3382 prints for the
# accuracy of its quantity. A cell of modes holds no draw, and its mean and
# its spread are held to: for T20 and T30, the nominal accuracy of the
# precision method, "better than 2,5 % in octave bands and better than 5 % in
# one-third-octave bands" (ISO 3382-2:2008, 4.3.4, stated in Annex A as the
# coefficient of variation of the decay time); for EDT, C80 and D50, the just
# noticeable difference of ISO 3382-1:2009, Table A.1 (rel. 5 %, 1 dB and
# 0.05), C50 borrowing that of C80, the only clarity the table gives; and for
# the centre time, whose truth is a sum over the same samples, one sample
# period, the resolution of the record. A cell of draws
# holds its mean to three standard errors, 3 s / sqrt(n) with s the standard
# deviation of its n draws, and its spread to the equation the clause gives
# for it where there is one: Equations (4) and (5) of ISO 3382-1:2009, 7.1
# for T20 and T30, and Equation (A.4) with Table A.1 of ISO 3382-2:2008 for
# EDT. The spread of C80 and of stage support has no such equation and no
# row.
#
# The last row of each band of damped modes is the forward analysis under its
# limit, and it is read the other way: its error against the truth has to be
# there, and it is the reason 7.3 asks B T > 16 of that analysis.

_DECAY_ERROR = "Error of the ISO 3382 band analysis against a known decay"

#: The starting phases of the damped modes.
_MODE_PHASES = tuple(k * math.pi / 8.0 for k in range(8))

#: First seed of every ensemble; draw ``d`` uses ``_SEED + d``.
_SEED = 3382

_A80 = "ISO 3382-1:2009 Annex A (informative) Eq. (A.10)"
_A11 = "ISO 3382-1:2009 Annex A (informative) Eq. (A.11)"
_A13 = "ISO 3382-1:2009 Annex A (informative) Eq. (A.13)"
_EDT = "ISO 3382-1:2009 Annex A (informative) A.2.2"


@functools.cache
def _damped_mode_errors(
    band: _DecayBand, product: float, filtering: _Filtering
) -> dict[str, np.ndarray]:
    """Errors of T20, T30 and EDT over the eight phases, in % of the truth.

    The advisories of 7.3 are kept out of the rows: at B T = 4 the
    time-reversed analysis is at its own limit, and the forward cells under
    B T = 16 are there to show what that limit is for.
    """
    decay_time = product / band.bandwidth
    readings = []
    for phase in _MODE_PHASES:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ph.room.RoomAcousticsWarning)
            res = _band_parameters(
                band,
                _damped_mode(band, decay_time, phase),
                decay_filtering=filtering,
            )
        readings.append((float(res.t20[0]), float(res.t30[0]), float(res.edt[0])))
    errors = 100.0 * (np.array(readings) / decay_time - 1.0)
    return {"T20": errors[:, 0], "T30": errors[:, 1], "EDT": errors[:, 2]}


#: Flagged values of each cell of a damped mode under noise.
_NOISY_DRAWS = 16

#: Most draws of noise looked through for them.
_MOST_NOISY_DRAWS = 96

#: Most the mean decay range of the draws of a cell may differ from its name,
#: in dB.
_RANGE_TOLERANCE_DB = 0.5


@functools.cache
def _noisy_mode_draw(
    band: _DecayBand, sigma: float, draw: int
) -> ph.room.RoomAcousticsResult:
    """The parameters of a 1 s mode under one draw of noise.

    White Gaussian noise of standard deviation ``sigma`` on the mode of unit
    amplitude. The start of the direct sound is given: found on the broadband
    record, it would be found in noise the band does not have.
    """
    mode = _damped_mode(band, 1.0, 0.0)
    rng = np.random.default_rng(_SEED + draw)
    with warnings.catch_warnings():
        # Down to 35 dB of decay a band can hold less than an advisory asks.
        warnings.simplefilter("ignore", ph.room.RoomAcousticsWarning)
        return _band_parameters(
            band,
            mode + sigma * rng.standard_normal(mode.size),
            onset_time_s=_PRE_ROLL_S,
        )


def _judged_range(res: ph.room.RoomAcousticsResult, quantity: str) -> float:
    """The decay range the flag of ``quantity`` is read from, in dB."""
    ranges = res.early_decay_range if quantity == "EDT" else res.decay_range
    if ranges is None:  # pragma: no cover
        msg = "room_parameters returned no decay range"
        raise AssertionError(msg)
    return float(ranges[0])


def _nominal_noise(band: _DecayBand, range_db: float) -> float:
    """Standard deviation of the noise a 1 s mode decays ``range_db`` into.

    The start of the decay curve is the energy of the mode, ``0.5 / k`` with
    ``k = 6 ln 10 / T`` for a sine of unit amplitude, and the tail C under it
    is the noise power over ``k``. White noise of standard deviation ``s``
    holds ``2 s^2 / _FS`` per hertz, so the ratio is ``0.25 _FS / (s^2 B)``
    with ``B`` the width between the edges of ``band``.
    """
    return math.sqrt(10.0 ** (-range_db / 10.0) * 0.25 * _FS / band.width)


def _noise_for_range(band: _DecayBand, quantity: str, range_db: float) -> float:
    """Standard deviation of the noise that leaves ``band`` that decay range.

    The range is the one the result reports and its flag for ``quantity``
    reads: how far the start of the decay curve stands over the tail C it was
    compensated with (ISO 3382-1:2009, 5.3.2 and 5.3.3, Equation (3)). Sixteen
    draws at the noise :func:`_nominal_noise` gives measure what separates
    the two in the mean, and the noise is scaled by it.
    """
    nominal = _nominal_noise(band, range_db)
    ranges = [
        _judged_range(_noisy_mode_draw(band, nominal, draw), quantity)
        for draw in range(_NOISY_DRAWS)
    ]
    surplus = float(np.mean(ranges)) - range_db
    return float(nominal * 10.0 ** (surplus / 20.0))


@functools.cache
def _noisy_mode_errors(band: _DecayBand, quantity: str, range_db: float) -> np.ndarray:
    """Errors of ``quantity`` of a 1 s mode under noise, 16 flagged values, in %.

    The noise is that of :func:`_noise_for_range`, so the draws lie about the
    decay range the cell is named after, which is the level the flag of the
    quantity asks for, and about half of them fall under it. The first 16 the
    flag accepts are the cell.
    """
    sigma = _noise_for_range(band, quantity, range_db)
    name = quantity.lower()
    ranges, values = [], []
    for draw in range(_MOST_NOISY_DRAWS):
        res = _noisy_mode_draw(band, sigma, draw)
        ranges.append(_judged_range(res, quantity))
        if bool(getattr(res, f"{name}_valid")[0]):
            values.append(float(getattr(res, name)[0]))
        if len(values) == _NOISY_DRAWS:
            break
    reported = float(np.mean(ranges))
    if (
        len(values) < _NOISY_DRAWS or abs(reported - range_db) > _RANGE_TOLERANCE_DB
    ):  # pragma: no cover
        msg = (
            f"the {band.name} flags {len(values)} {quantity} valid of "
            f"{len(ranges)} at a decay range of {reported:.2f} dB, in the cell "
            f"named after {range_db:g} dB"
        )
        raise AssertionError(msg)
    percent: np.ndarray = 100.0 * (np.array(values) - 1.0)
    return percent


@functools.cache
def _decaying_noise_errors(
    band: _DecayBand, decay_time: float, draws: int
) -> dict[str, np.ndarray]:
    """Errors of decaying Gaussian noise against the truth of its ensemble.

    T20, T30 and EDT in % of the decay time, and C80 in dB against
    ``10 lg((1 - r)/r)`` with ``r = 10^(-6 x 0.08/T)``, the share of an
    exponential that is left after 80 ms. The advisory of 7.3 is kept out of
    the rows: the decay of 0.3 s is there for its C80, and some draws of it
    read a T20 at the limit B T = 4 of the one-third octave.
    """
    t = np.arange(round(max(3.0 * decay_time, 1.0) * _FS)) / _FS
    envelope = 10.0 ** (-3.0 * t / decay_time)
    late = 10.0 ** (-6.0 * 0.080 / decay_time)
    clarity = 10.0 * math.log10((1.0 - late) / late)
    silence = np.zeros(round(_PRE_ROLL_S * _FS))
    readings = []
    for draw in range(draws):
        rng = np.random.default_rng(_SEED + draw)
        noise = rng.standard_normal(t.size) * envelope
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ph.room.RoomAcousticsWarning)
            res = _band_parameters(
                band, np.concatenate([silence, noise]), onset_time_s=_PRE_ROLL_S
            )
        readings.append(
            (
                100.0 * (float(res.t20[0]) / decay_time - 1.0),
                100.0 * (float(res.t30[0]) / decay_time - 1.0),
                100.0 * (float(res.edt[0]) / decay_time - 1.0),
                float(res.c80[0]) - clarity,
            )
        )
    errors = np.array(readings)
    return {
        "T20": errors[:, 0],
        "T30": errors[:, 1],
        "EDT": errors[:, 2],
        "C80": errors[:, 3],
    }


def _tone_energy(
    band: _DecayBand, decay_time: float, phase: float, until: float | None
) -> float:
    """Energy of ``sin^2(w t + phase) e^(-a t)`` from 0 to ``until``, exactly.

    ``until=None`` is the whole energy: the primitive vanishes at infinity.
    """
    a, w = _A60 / decay_time, 2.0 * math.pi * band.centre

    def primitive(u: float) -> float:
        swing = -a * math.cos(2.0 * (w * u + phase)) + 2.0 * w * math.sin(
            2.0 * (w * u + phase)
        )
        return -math.exp(-a * u) * (0.5 / a + 0.5 * swing / (a * a + 4.0 * w * w))

    return (0.0 if until is None else primitive(until)) - primitive(0.0)


@functools.cache
def _band_gain(band: _DecayBand, size: int) -> np.ndarray:
    """``|H|^2`` of the sixth-order Butterworth filter of a band, by SciPy.

    The band-pass of ``scipy.signal.butter`` at the band edges of
    IEC 61260-1:2014, from its impulse response, on the ``size``-point
    transform.
    """
    half = 0.3 / (2.0 * band.fraction)
    edges = [band.centre * 10.0**-half, band.centre * 10.0**half]
    sections = sg.butter(6, edges, "bandpass", fs=_FS, output="sos")
    impulse = np.zeros(round(120.0 / band.bandwidth * _FS))
    impulse[0] = 1.0
    return np.asarray(np.abs(np.fft.rfft(sg.sosfilt(sections, impulse), size)) ** 2)


def _band_centre_ms(band: _DecayBand, response: np.ndarray) -> float:
    """Centre of gravity of the squared response of a band, in ms.

    With X the transform of the response x[n] from the direct sound on and D
    that of n x[n], the band filtered with the modulus of the response of its
    filter and no phase has its first moment at ``sum |H|^2 Re(conj(X) D)`` by
    Parseval's theorem, and its energy is ``sum |H|^2 |X|^2``: Equation (A.13)
    with no filter delay (ISO 3382-1:2009, A.3.4).
    """
    size = 4 * response.size
    spectrum = np.fft.rfft(response, size)
    moment = np.fft.rfft(np.arange(response.size) * response, size)
    weight = 2.0 * _band_gain(band, size)
    weight[[0, -1]] *= 0.5
    energy = float(np.sum(weight * np.abs(spectrum) ** 2))
    first = float(np.sum(weight * np.real(np.conj(spectrum) * moment)))
    return 1000.0 * first / energy / _FS


def _tone_truth(band: _DecayBand, decay_time: float, phase: float) -> dict[str, float]:
    """C50 and C80 in dB, and D50, of a damped mode, in closed form."""
    total = _tone_energy(band, decay_time, phase, None)
    early_50 = _tone_energy(band, decay_time, phase, 0.050)
    early_80 = _tone_energy(band, decay_time, phase, 0.080)
    return {
        "C50": 10.0 * math.log10(early_50 / (total - early_50)),
        "C80": 10.0 * math.log10(early_80 / (total - early_80)),
        "D50": early_50 / total,
    }


@functools.cache
def _tone_errors(band: _DecayBand, decay_time: float) -> dict[str, np.ndarray]:
    """Errors of C50, C80, D50 and Ts of a damped mode over the eight phases.

    The start of the direct sound is given, so that what is measured is the
    split of the energy and not where a sine that starts at zero was found.
    The truth of Ts is the centre of gravity of what the band passes of the
    mode (:func:`_band_centre_ms`): it lies after that of the unfiltered mode,
    by 4.9 ms in the 100 Hz one-third octave with T = 0.5 s and by 1.2 ms in
    the 125 Hz octave with T = 0.3 s, as the band passes less of the onset.
    """
    silence = round(_PRE_ROLL_S * _FS)
    readings = []
    for phase in _MODE_PHASES:
        response = _damped_mode(
            band, decay_time, phase, seconds=max(3.0 * decay_time, 1.5)
        )
        res = _band_parameters(band, response, onset_time_s=_PRE_ROLL_S)
        truth = _tone_truth(band, decay_time, phase)
        readings.append(
            (
                float(res.c50[0]) - truth["C50"],
                float(res.c80[0]) - truth["C80"],
                float(res.d50[0]) - truth["D50"],
                1000.0 * float(res.ts[0]) - _band_centre_ms(band, response[silence:]),
            )
        )
    errors = np.array(readings)
    return {
        "C50": errors[:, 0],
        "C80": errors[:, 1],
        "D50": errors[:, 2],
        "Ts": errors[:, 3],
    }


def _two_impulse_centre_ms(band: _DecayBand) -> float:
    """Centre of gravity of the pair of :func:`_two_impulses` in a band, in ms.

    With r the autocorrelation of the impulse response of the band filter, the
    band holds r(0) at the first impulse, r(0)/4 at the second and r(d), the
    product of its two answers, midway between them: a closed form,
    ``d (r(0)/4 + r(d)/2) / (5 r(0)/4 + r(d))``. The impulse response is that
    of the filter the room analysis reads the band through, whose centre this
    is, rung out for 60 reciprocal bandwidths.
    """
    bank = BandBank(_FS, band.limits, band.fraction)
    rings = math.ceil(60.0 / band.bandwidth * _FS)
    response = bank.filter(0, np.ones(1), lead=bank.pad(0), trail=rings)
    lag = round(0.100 * _FS)
    own = float(np.dot(response, response))
    shared = float(np.dot(response[:-lag], response[lag:]))
    moment = 100.0 * (0.25 * own + 0.5 * shared)
    return moment / (1.25 * own + shared)


@functools.cache
def _two_impulse_readings(band: _DecayBand) -> dict[str, np.ndarray]:
    """C80, D50 and Ts in ms of two impulses at eight places on the grid.

    The pair of :func:`_two_impulses`, started 1 ms and 50 ms into the record
    and moved by 0, 1, 5 and 7 samples.
    """
    readings = []
    for start in (48, 2400):
        for shift in (0, 1, 5, 7):
            response = np.zeros(round(1.5 * _FS))
            response[start + shift] = 1.0
            response[start + shift + round(0.100 * _FS)] = 0.5
            res = _band_parameters(band, response)
            readings.append(
                (float(res.c80[0]), float(res.d50[0]), 1000.0 * float(res.ts[0]))
            )
    values = np.array(readings)
    return {"C80": values[:, 0], "D50": values[:, 1], "Ts": values[:, 2]}


#: The three octaves of the stage-support ensemble, read in one call.
_STAGE_BANDS = (_OCTAVE_63, _OCTAVE_125, _OCTAVE_250)


@functools.cache
def _stage_support_levels() -> dict[str, np.ndarray]:
    """ST_Early and ST_Late of 40 platform responses re the truth, in dB.

    A direct sound and, from 12 ms on, Gaussian noise that decays in 1.5 s:
    the reflected energy of each window is the integral of the exponential
    over it, and the direct energy is set 12 dB above that of the early
    window. Shape (40, 3) each, one column per band of :data:`_STAGE_BANDS`.
    """
    a = _A60 / 1.5
    t = np.arange(round(4.5 * _FS)) / _FS

    def reflected(start: float, stop: float) -> float:
        return (math.exp(-a * start) - math.exp(-a * stop)) / a

    direct = reflected(0.020, 0.100) * 10.0**1.2
    early, late = [], []
    for draw in range(40):
        rng = np.random.default_rng(_SEED + draw)
        response = rng.standard_normal(t.size) * np.exp(-0.5 * a * t) / math.sqrt(_FS)
        response[: round(0.012 * _FS)] = 0.0
        response[0] = math.sqrt(direct)
        res = ph.room.stage_support(
            np.concatenate([np.zeros(round(0.1 * _FS)), response]),
            _FS,
            limits=(_STAGE_BANDS[0].limits[0], _STAGE_BANDS[-1].limits[1]),
            fraction=1,
        )
        early.append(np.asarray(res.early, dtype=float))
        late.append(np.asarray(res.late, dtype=float))
    return {
        "ST_Early": np.array(early)
        - 10.0 * math.log10(reflected(0.020, 0.100) / direct),
        "ST_Late": np.array(late) - 10.0 * math.log10(reflected(0.100, 1.000) / direct),
    }


def _energy_mean(levels: np.ndarray) -> float:
    """The level of the mean energy of ``levels``, in dB."""
    return 10.0 * math.log10(float(np.mean(10.0 ** (levels / 10.0))))


def _register_error_cell(
    standard: str,
    subject: str,
    errors: Callable[[], np.ndarray],
    *,
    unit: str,
    mean_limit: float | None,
    spread_limit: float | None,
    places: int = 2,
    energetic: bool = False,
    spread_standard: str | None = None,
    spread_basis: str = "",
) -> None:
    """Two rows of the table: the mean of the errors and their spread.

    :param standard: The clause or equation that defines the quantity.
    :param subject: Quantity, responses, band and conditions of the cell.
    :param errors: The errors of the cell, one per response.
    :param unit: Unit of the errors.
    :param mean_limit: Limit on the magnitude of the mean error, or ``None``
        for three standard errors of the mean of the draws.
    :param spread_limit: Limit on the standard deviation of the errors, or
        ``None`` where no clause gives one, and the cell has no spread row.
    :param places: Decimals both rows are reported at.
    :param energetic: Average the errors as energies, for levels whose
        truth is a ratio of mean energies.
    :param spread_standard: The clause the spread limit comes from, when it
        is not ``standard``.
    :param spread_basis: What the spread limit is, said after it.
    """

    def mean_row() -> Outcome:
        values = errors()
        mean = _energy_mean(values) if energetic else float(np.mean(values))
        # A cell of draws: three standard errors of its mean, from the draws.
        limit = (
            3.0 * float(np.std(values, ddof=1)) / math.sqrt(values.size)
            if mean_limit is None
            else mean_limit
        )
        return numeric(0.0, mean, limit, unit=unit, places=places)

    mean_name = "error of the mean energy" if energetic else "mean error"
    # A clause's limit where one is given; otherwise the limit is the sampling
    # error the draws themselves set, three standard errors of their mean.
    register(
        _DECAY_ERROR,
        standard,
        f"{subject}: {mean_name}",
        basis=Basis.SIMULATION if mean_limit is None else Basis.CLAUSE,
    )(mean_row)
    if spread_limit is None:
        return
    upper = spread_limit

    def spread_row() -> Outcome:
        spread = float(np.std(errors()))
        basis = f" ({spread_basis})" if spread_basis else ""
        return mask(
            expected=f"at most {_fmt(upper, unit, places)}{basis}",
            computed=_fmt(spread, unit, places),
            deviation=spread,
            upper=upper,
            unit=unit,
            places=places,
        )

    register(
        _DECAY_ERROR,
        spread_standard or standard,
        f"{subject}: standard deviation of the error",
        basis=Basis.MASK,
    )(spread_row)


_NOTE_7_3 = "ISO 3382-2:2008 7.3 NOTE"
_EQ_6 = "ISO 3382-1:2009 Eq. (6)"
_NOISE_5_3_2 = "ISO 3382-1:2009 5.3.2"


#: Where the limit of a decay time comes from: the nominal accuracy of the
#: precision method for T20 and T30, and the just noticeable difference for
#: EDT.
_PRECISION_METHOD = "ISO 3382-2:2008 4.3.4 and Annex A (informative)"
_EDT_JND = "ISO 3382-1:2009 Annex A (informative) Table A.1"

#: The nominal accuracy of the precision method, in %, by band: "better than
#: 2,5 % in octave bands and better than 5 % in one-third-octave bands"
#: (ISO 3382-2:2008, 4.3.4).
_PRECISION_ACCURACY: dict[_DecayBand, float] = {
    _OCTAVE_125: 2.5,
    _OCTAVE_1K: 2.5,
    _THIRD_100: 5.0,
}

#: The just noticeable difference of EDT, "Rel. 5 %" (ISO 3382-1:2009,
#: Table A.1), in %.
_EDT_JND_PERCENT = 5.0


def _decay_time_limit(quantity: str, band: _DecayBand) -> tuple[float, str]:
    """The limit in % on the error of a decay time, and where it is printed."""
    if quantity == "EDT":
        return _EDT_JND_PERCENT, _EDT_JND
    return _PRECISION_ACCURACY[band], _PRECISION_METHOD


class _ModeCell(NamedTuple):
    """One cell of damped modes: quantity, clause, filtering and B T."""

    quantity: str
    standard: str
    filtering: _Filtering
    product: int


#: The cells of damped modes of each band; each is held to
#: :func:`_decay_time_limit` on its mean and on its spread.
_MODE_CELLS: dict[_DecayBand, tuple[_ModeCell, ...]] = {
    band: (
        _ModeCell("T20", _NOTE_7_3, "time_reversed", 4),
        _ModeCell("T20", _NOTE_7_3, "time_reversed", 5),
        _ModeCell("T20", _NOTE_7_3, "time_reversed", 8),
        _ModeCell("T20", _NOTE_7_3, "time_reversed", 16),
        _ModeCell("T30", _NOTE_7_3, "time_reversed", 5),
        _ModeCell("T30", _NOTE_7_3, "time_reversed", 16),
        _ModeCell("EDT", _EDT, "time_reversed", 8),
        _ModeCell("EDT", _EDT, "time_reversed", 16),
        _ModeCell("T20", _EQ_6, "forward", 16),
        _ModeCell("T20", _EQ_6, "forward", 32),
    )
    for band in (_OCTAVE_125, _THIRD_100)
}


def _register_damped_mode_cells() -> None:
    """Decay times of the damped modes, by band, filtering and B T."""
    for band, cells in _MODE_CELLS.items():
        for cell in cells:
            _register_mode_cell(band, cell)
        _register_forward_under_limit(band, _PRECISION_ACCURACY[band])


def _register_mode_cell(band: _DecayBand, cell: _ModeCell) -> None:
    analysis = "time-reversed" if cell.filtering == "time_reversed" else "forward"
    limit, basis = _decay_time_limit(cell.quantity, band)
    _register_error_cell(
        cell.standard,
        f"{cell.quantity} of 8 damped modes, {band.name}, B T = {cell.product}, "
        f"{analysis} analysis, within {limit:g} % ({basis})",
        lambda: _damped_mode_errors(band, cell.product, cell.filtering)[cell.quantity],
        unit="%",
        mean_limit=limit,
        spread_limit=limit,
        places=3,
        spread_standard=basis,
    )


def _register_forward_under_limit(band: _DecayBand, least: float) -> None:
    """The forward analysis at B T = 5, judged against the truth alone.

    Its error has no closed form, and the row does not ask for a value: it
    asks that the error be there. ISO 3382-2:2008, 7.3 keeps the forward
    analysis to B T > 16 because "the decay curve can be influenced by the
    filter", and a build whose forward analysis read these modes as well as
    the time-reversed one does, 0.5 % long, would not be running the
    traditional analysis the option names. The row reads the reliability the
    in-limit rows hold the other way round: the error is at least the
    accuracy ISO 3382-2:2008, 4.3.4 prints for the precision method in the
    band, 2.5 % in an octave and 5 % in a one-third octave.
    """

    def under_limit_row() -> Outcome:
        mean = float(np.mean(_damped_mode_errors(band, 5, "forward")["T20"]))
        return mask(
            expected=f"at least {_fmt(least, '%', 1)}",
            computed=_fmt(mean, "%", 1),
            deviation=mean,
            lower=least,
            unit="%",
            places=1,
        )

    register(
        _DECAY_ERROR,
        "ISO 3382-2:2008 Eq. (4)",
        f"T20 of 8 damped modes, {band.name}, B T = 5, forward analysis "
        f"under its limit: mean error, at least {least:g} % ({_PRECISION_METHOD})",
        basis=Basis.MASK,
    )(under_limit_row)


#: The cells of a damped mode under noise: band, quantity, clause and decay
#: range in dB, the least one the flag of the quantity asks for there: the
#: levels of ISO 3382-1:2009, 5.3.2, and in the 100 Hz one-third octave, whose
#: product of bandwidth and decay time is 23, what the library asks over them.
#: The mean is held to three standard errors of its draws and the spread to
#: :func:`_decay_time_limit`.
_NOISY_CELLS = (
    (_OCTAVE_1K, "T20", _NOISE_5_3_2, 35.0),
    (_OCTAVE_1K, "T30", _NOISE_5_3_2, 45.0),
    (_OCTAVE_1K, "EDT", _EDT, 35.0),
    (_THIRD_100, "T20", _NOISE_5_3_2, 45.4),
    (_THIRD_100, "T30", _NOISE_5_3_2, 51.4),
    (_THIRD_100, "EDT", _EDT, 37.2),
)


def _register_noisy_mode_cells() -> None:
    """Decay times of a 1 s mode under stationary noise, by decay range."""
    for band, quantity, standard, range_db in _NOISY_CELLS:
        _register_noisy_mode_cell(band, quantity, standard, range_db)


def _register_noisy_mode_cell(
    band: _DecayBand, quantity: str, standard: str, range_db: float
) -> None:
    limit, basis = _decay_time_limit(quantity, band)
    _register_error_cell(
        standard,
        f"{quantity} of a damped mode of 1 s, {band.name}, decay range "
        f"{range_db:g} dB, {_NOISY_DRAWS} values flagged valid",
        lambda: _noisy_mode_errors(band, quantity, range_db),
        unit="%",
        mean_limit=None,
        spread_limit=limit,
        spread_standard=basis,
    )


#: The coefficients ISO 3382-1:2009, 7.1 prints in Equations (4) and (5),
#: G and H of sigma = G T sqrt((1 + H/n)/(N B T)), for T20 and T30.
_EQ_4_5 = MappingProxyType({"T20": (0.88, 1.90), "T30": (0.55, 1.52)})

#: The decays an integrated impulse response is worth for the uncertainty,
#: ISO 3382-1:2009, 7.2.
_DECAYS_7_2 = 10

#: G and H of ISO 3382-2:2008, Equation (A.4), for an evaluation range of
#: 10 dB, that of EDT, and gamma = 5 (Table A.1): 175 % and 3.32.
_TABLE_A1_D10 = (1.75, 3.32)


def _expected_spread_percent(
    quantity: str, band: _DecayBand, decay_time: float
) -> float:
    """Relative standard deviation of one decay time by Equation (4) or (5).

    One position (N = 1) and the n = 10 that 7.2 gives an integrated impulse
    response for the evaluation of the uncertainty.
    """
    prefactor, decay_term = _EQ_4_5[quantity]
    product = band.bandwidth * decay_time
    return 100.0 * prefactor * math.sqrt((1.0 + decay_term / _DECAYS_7_2) / product)


def _register_decaying_noise_cells() -> None:
    """Decaying noise: one draw is not the ensemble, and the rows say so.

    The spread of T20 and T30 is held to the standard deviation that
    Equations (4) and (5) of ISO 3382-1:2009, 7.1 give one decay time with
    the n = 10 of 7.2 (3.60 % and 2.22 % in the 1 kHz octave at T = 1 s,
    14.15 % and 8.70 % in the 100 Hz one-third octave at T = 2 s; with n
    infinite, 3.30 %, 2.06 %, 12.97 % and 8.11 %). The spread of EDT, which
    ISO 3382-1 gives no equation for, is held to Equation (A.4) of
    ISO 3382-2:2008 with the G and H its Table A.1 prints for an evaluation
    range of 10 dB, with N = 1 and the same n = 10: 7.58 % in the 1 kHz
    octave at T = 1 s. The mean of every cell is held to three standard
    errors of its draws, and the spread of C80 has no row.
    """
    for quantity, band, decay_time in (
        ("T20", _OCTAVE_1K, 1.0),
        ("T30", _OCTAVE_1K, 1.0),
        ("EDT", _OCTAVE_1K, 1.0),
        ("T20", _THIRD_100, 2.0),
        ("T30", _THIRD_100, 2.0),
    ):
        if quantity == "EDT":
            prefactor, decay_term = _TABLE_A1_D10
            product = band.bandwidth * decay_time
            _register_decaying_noise_cell(
                _EDT,
                quantity,
                band,
                decay_time,
                32,
                unit="%",
                mean_limit=None,
                spread_limit=100.0
                * prefactor
                * math.sqrt((1.0 + decay_term / _DECAYS_7_2) / product),
                spread_standard="ISO 3382-2:2008 Annex A (informative) Eq. (A.4) "
                "and Table A.1",
                spread_basis="Eq. (A.4), D = 10 dB, N = 1, n = 10",
            )
            continue
        _register_decaying_noise_cell(
            "ISO 3382-1:2009 Eq. (1)",
            quantity,
            band,
            decay_time,
            32,
            unit="%",
            mean_limit=None,
            spread_limit=_expected_spread_percent(quantity, band, decay_time),
            spread_standard="ISO 3382-1:2009 7.1 Eq. (4), (5) and 7.2",
            spread_basis="Eq. (4) and (5), N = 1, n = 10",
        )
    for band in (_OCTAVE_1K, _THIRD_100):
        _register_decaying_noise_cell(
            _A80, "C80", band, 0.3, 60, unit="dB", mean_limit=None, spread_limit=None
        )


def _register_decaying_noise_cell(
    standard: str,
    quantity: str,
    band: _DecayBand,
    decay_time: float,
    draws: int,
    *,
    unit: str,
    mean_limit: float | None,
    spread_limit: float | None,
    spread_standard: str | None = None,
    spread_basis: str = "",
) -> None:
    product = round(band.bandwidth * decay_time)
    _register_error_cell(
        standard,
        f"{quantity} of decaying noise, T = {decay_time:g} s, {band.name}, "
        f"B T = {product}, {draws} draws",
        lambda: _decaying_noise_errors(band, decay_time, draws)[quantity],
        unit=unit,
        mean_limit=mean_limit,
        spread_limit=spread_limit,
        spread_standard=spread_standard,
        spread_basis=spread_basis,
    )


#: One sample period in ms: the resolution of the record the centre time of a
#: damped mode is read from.
_ONE_SAMPLE_MS = 1000.0 / _FS

#: Clause, unit, decimals, the limit on mean and spread of each energy
#: quantity of a damped mode, and where the limit comes from: the just
#: noticeable difference of ISO 3382-1:2009, Table A.1 (1 dB for C80, which
#: C50 borrows as the table prints none for it, and 0.05 for D50) and one
#: sample period for the centre time.
_TONE_CELLS = (
    ("C50", _A80, "dB", 3, 1.0, "JND of C80, ISO 3382-1:2009 Table A.1; none for C50"),
    ("C80", _A80, "dB", 3, 1.0, "JND, ISO 3382-1:2009 Table A.1"),
    ("D50", _A11, "", 4, 0.05, "JND, ISO 3382-1:2009 Table A.1"),
    (
        "Ts",
        _A13,
        "ms",
        4,
        _ONE_SAMPLE_MS,
        "one sample period, against the centre of gravity of the band",
    ),
)


def _register_tone_cells() -> None:
    """Energy ratios and centre time of a damped mode, start given."""
    for band, decay_time in ((_THIRD_100, 0.5), (_OCTAVE_125, 0.3)):
        for quantity, standard, unit, places, limit, basis in _TONE_CELLS:
            _register_tone_cell(
                band, decay_time, quantity, standard, unit, places, (limit, basis)
            )


def _register_tone_cell(
    band: _DecayBand,
    decay_time: float,
    quantity: str,
    standard: str,
    unit: str,
    places: int,
    limit: tuple[float, str],
) -> None:
    value, basis = limit
    _register_error_cell(
        standard,
        f"{quantity} of 8 damped modes, T = {decay_time:g} s, {band.name}, "
        f"within {_fmt(value, unit, 6)} ({basis})",
        lambda: _tone_errors(band, decay_time)[quantity],
        unit=unit,
        mean_limit=value,
        spread_limit=value,
        places=places,
    )


def _register_two_impulse_cells() -> None:
    """Two impulses in the narrowest band: the worst of the eight places.

    The energy ratios are exact to the sixth decimal and their limits are the
    floors; the centre time is the closed form of the band
    (:func:`_two_impulse_centre_ms`), 21.326 ms and not 20 ms because the two
    answers of so narrow a filter overlap.
    """
    for quantity, standard, unit, truth, places in (
        ("C80", _A80, "dB", 20.0 * math.log10(2.0), 4),
        ("D50", _A11, "", 0.8, 5),
    ):
        _register_two_impulse_cell(quantity, standard, unit, truth, places)

    def centre_row() -> Outcome:
        expected = _two_impulse_centre_ms(_THIRD_100)
        readings = _two_impulse_readings(_THIRD_100)["Ts"]
        worst = float(readings[int(np.argmax(np.abs(readings - expected)))])
        # The operands are the moments about the first impulse, up to 100 ms.
        return exact(
            expected, worst, scale=100.0, unit="ms", places=3, cells=readings.size
        )

    register(
        _DECAY_ERROR,
        _A13,
        f"Ts of two impulses 100 ms apart, {_THIRD_100.name}: the reading "
        "furthest from the centre of gravity of the band, of 8 positions on "
        "the sample grid",
        basis=Basis.CLOSED_FORM,
    )(centre_row)


def _register_two_impulse_cell(
    quantity: str, standard: str, unit: str, truth: float, places: int
) -> None:
    def worst_row() -> Outcome:
        errors = _two_impulse_readings(_THIRD_100)[quantity] - truth
        worst = float(errors[int(np.argmax(np.abs(errors)))])
        return numeric(0.0, worst, 1e-4, unit=unit, places=places)

    register(
        _DECAY_ERROR,
        standard,
        f"{quantity} of two impulses 100 ms apart, {_THIRD_100.name}: "
        "largest error of 8 positions on the sample grid",
        # The energy ratios are exact on paper, but the band filter spills a
        # little of each arrival across the boundary: estimates through a
        # filter, which no closed form bounds.
        basis=Basis.SIMULATION,
    )(worst_row)


def _register_stage_support_cells() -> None:
    """Stage support of the ensemble, in the bands under the default range."""
    for quantity, standard in (
        ("ST_Early", "ISO 3382-1:2009 Annex C (informative) Eq. (C.1)"),
        ("ST_Late", "ISO 3382-1:2009 Annex C (informative) Eq. (C.2)"),
    ):
        for column, band in enumerate(_STAGE_BANDS):
            _register_stage_support_cell(quantity, standard, band, column)


def _register_stage_support_cell(
    quantity: str, standard: str, band: _DecayBand, column: int
) -> None:
    _register_error_cell(
        standard,
        f"{quantity} of a direct sound and decaying noise, T = 1.5 s, {band.name}, "
        "40 draws",
        lambda: _stage_support_levels()[quantity][:, column],
        unit="dB",
        mean_limit=None,
        spread_limit=None,
        energetic=True,
    )


_register_damped_mode_cells()
_register_noisy_mode_cells()
_register_decaying_noise_cells()
_register_tone_cells()
_register_two_impulse_cells()
_register_stage_support_cells()


@register(
    "Room & building acoustics",
    "ISO 18233:2006 (swept-sine method)",
    "Sweep deconvolution recovers a known IIR response",
    basis=Basis.SIMULATION,
)
def _chk_iso18233_sweep_deconvolution() -> Outcome:
    # Closed-form identity: an exponential sweep through a known Butterworth
    # band-pass, deconvolved back, must reproduce the filter's freqz response.
    b, a = sg.butter(4, [200.0, 2000.0], btype="band", fs=_FS)
    x = ph.room.sweep_signal(_FS, 20.0, 20000.0, 2.0)
    y = sg.lfilter(b, a, x)
    ir = np.asarray(ph.room.impulse_response(y, x, _FS, length=16384))
    freqs = np.fft.rfftfreq(ir.size, d=1.0 / _FS)
    h_est = np.fft.rfft(ir)
    _, h_true = sg.freqz(b, a, worN=freqs, fs=_FS)
    mask = (freqs >= 300.0) & (freqs <= 1500.0)
    worst = float(
        np.max(
            np.abs(
                20.0 * np.log10(np.abs(h_est[mask]))
                - 20.0 * np.log10(np.abs(h_true[mask]))
            )
        )
    )
    # Linear deconvolution is exact in-band up to windowing/regularisation
    # leakage; 0.1 dB is the demonstrated in-band bound (tests/room/test_impulse_response.py)
    # with the same 300-1500 Hz evaluation band, well inside the sweep edges.
    return numeric(
        0.0,
        worst,
        0.1,
        unit="dB",
        places=4,
        expected_label="0 dB in-band error (+/-0.1 dB)",
    )


@register(
    "Room & building acoustics",
    "ISO 717-1 Annex C, Table C.1",
    "Weighted sound reduction index Rw (C;Ctr)",
    basis=Basis.RECORD,
)
def _chk_iso717_rw() -> Outcome:
    exp = ref.ISO717_1_ANNEX_C_EXPECTED
    res = ph.building.weighted_rating(ref.ISO717_1_ANNEX_C_R)
    # Three integers read off one printed table, compared exactly: the standard
    # does the rounding itself, so a tolerance here would be a second opinion
    # about a number the standard has already settled. The unfavourable sum is
    # a second quantity, not a deviation, so it travels as one.
    return record(
        {"Rw": exp["rw"], "C": exp["c"], "Ctr": exp["ctr"]},
        {"Rw": res.rating, "C": res.c, "Ctr": res.ctr},
        label=f"Rw {exp['rw']} (C {exp['c']}; Ctr {exp['ctr']})",
        computed_label=(
            f"Rw {res.rating} (C {res.c}; Ctr {res.ctr}), "
            f"unfavourable sum {res.unfavorable_sum:.1f} dB"
        ),
    )


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex C, Table C.2",
    "Enlarged range 50-5000 Hz: Rw (C; Ctr; C50-5000; Ctr,50-5000)",
    basis=Basis.RECORD,
)
def _chk_iso717_1_extended() -> Outcome:
    exp = ref.ISO717_1_ANNEX_C2_EXPECTED
    freqs = [
        50,
        63,
        80,
        100,
        125,
        160,
        200,
        250,
        315,
        400,
        500,
        630,
        800,
        1000,
        1250,
        1600,
        2000,
        2500,
        3150,
        4000,
        5000,
    ]
    res = ph.building.weighted_rating_extended(
        ref.ISO717_1_ANNEX_C2_R_50_5000, frequencies=freqs
    )
    ok = (
        res.rating == exp["rw"]
        and res.c == exp["c"]
        and res.ctr == exp["ctr"]
        and res.c_50_5000 == exp["c_50_5000"]
        and res.ctr_50_5000 == exp["ctr_50_5000"]
    )
    # Not a `record` check, unlike its Table C.1 sibling above: the two
    # enlarged-range terms are optional in the result type, and a `None` there
    # is a different failure from a wrong number. Converting it means giving
    # that its own verdict first.
    return Outcome(
        expected=(
            f"Rw {exp['rw']} (C {exp['c']}; Ctr {exp['ctr']}; "
            f"C50-5000 {exp['c_50_5000']}; Ctr,50-5000 {exp['ctr_50_5000']})"
        ),
        computed=(
            f"Rw {res.rating:g} (C {res.c:g}; Ctr {res.ctr:g}; "
            f"C50-5000 {res.c_50_5000:g}; Ctr,50-5000 {res.ctr_50_5000:g})"
        ),
        delta="exact",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 717-2 Annex C, Table C.1",
    "Weighted impact sound pressure level Ln,w (CI)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_lnw() -> Outcome:
    # Worked example: Ln,w = 79 dB, CI = -11 dB, unfavourable sum 28.0 dB.
    # CI = -11 is the ISO 717-2:2013 Annex C print; the 2020 reprint of this
    # example is internally inconsistent with its own A.2.1 (it sums the
    # 3 150 Hz band into Ln,sum and prints CI = -10).
    # Integer ratings and CI must match exactly; the unfavourable sum is a
    # one-decimal tabulated intermediate, so 1e-9 = exact up to float noise.
    exp = ref.ISO717_2_ANNEX_C1_EXPECTED
    res = ph.building.weighted_impact_rating(ref.ISO717_2_ANNEX_C1_LN)
    sum_ok = abs(res.unfavorable_sum - exp["unfavorable_sum"]) <= 1e-9
    ok = res.rating == exp["ln_w"] and res.ci == exp["ci"] and sum_ok
    return Outcome(
        expected=f"Ln,w {exp['ln_w']} (CI {exp['ci']}; sum {exp['unfavorable_sum']:.1f} dB)",
        computed=f"Ln,w {res.rating} (CI {res.ci}; sum {res.unfavorable_sum:.1f} dB)",
        delta=f"{res.rating - exp['ln_w']:+d} dB",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 717-2 Annex C, Table C.1 (covered)",
    "Weighted impact level of the floor WITH covering Ln,w (CI)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_lnw_covered() -> Outcome:
    exp = ref.ISO717_2_ANNEX_C1_COVERED_EXPECTED
    res = ph.building.weighted_impact_rating(ref.ISO717_2_ANNEX_C1_COVERED_LN)
    sum_ok = abs(res.unfavorable_sum - exp["unfavorable_sum"]) <= 1e-9
    ok = res.rating == exp["ln_w"] and res.ci == exp["ci"] and sum_ok
    return Outcome(
        expected=f"Ln,w {exp['ln_w']} (CI {exp['ci']}; sum {exp['unfavorable_sum']:.1f} dB)",
        computed=f"Ln,w {res.rating} (CI {res.ci}; sum {res.unfavorable_sum:.1f} dB)",
        delta=f"{res.rating - exp['ln_w']:+d} dB",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 717-2 Annex C, Table C.2",
    "Floor-covering improvement ΔLw and CI,Δ (Formulae (2)/(A.4); CI,Δ from"
    " the normative Table 4 floor, not the 2020 print's misprinted C.2 chain)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_c2_improvement() -> Outcome:
    dlw = ph.building.weighted_impact_improvement(ref.ISO717_2_ANNEX_C2_DELTA_L)
    ci_d = ph.building.impact_improvement_adaptation_term(ref.ISO717_2_ANNEX_C2_DELTA_L)
    ok = (
        dlw == ref.ISO717_2_ANNEX_C2_DELTA_LW and ci_d == ref.ISO717_2_ANNEX_C2_CI_DELTA
    )
    return Outcome(
        expected=(
            f"ΔLw {ref.ISO717_2_ANNEX_C2_DELTA_LW} dB; "
            f"CI,Δ {ref.ISO717_2_ANNEX_C2_CI_DELTA} dB (Table 4 reference floor)"
        ),
        computed=f"ΔLw {dlw} dB; CI,Δ {ci_d} dB",
        delta=f"{dlw - ref.ISO717_2_ANNEX_C2_DELTA_LW:+d} dB",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 354:2003 Eq. 5/8",
    "Sabine inversion recovers absorption area",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso354_absorption() -> Outcome:
    v, c, t = 200.0, 343.0, 3.5
    expected = 55.3 * v / (c * t)
    computed = float(
        np.asarray(ph.materials.absorption_area(t, v, speed_of_sound=c))[()]
    )
    return exact(expected, computed, unit="m^2", places=6)


@register(
    "Room & building acoustics",
    "ISO 3382-3:2012 Clause 6.2",
    "Open-plan spatial decay rate D2,S (-6 dB/doubling)",
    basis=Basis.CLOSED_FORM,
)
def _chk_open_plan_d2s() -> Outcome:
    r = np.array([2.0, 4.0, 8.0, 16.0])
    lp = 70.0 - 6.0 * np.log2(r)
    sti = 0.6 - 0.02 * r
    res = ph.room.open_plan_metrics(r, lp, sti)
    return exact(6.0, float(res.d2s), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 16283-3:2016 Clause 3.12",
    "Facade R'45 isolates the -1.5 dB incidence correction (S=A)",
    basis=Basis.CLOSED_FORM,
)
def _chk_facade_r45() -> Outcome:
    # With S = A the 10 lg(S/A) coupling term vanishes, so R' = L1,s - L2 - 1.5.
    n = 3
    res = ph.building.facade_insulation(
        np.full(n, 55.0),
        np.full(n, ref.ISO16283_3_R45_RECEIVE_LEVEL_DB),
        np.full(n, ref.ISO16283_3_R45_REVERB_TIME_S),
        area=ref.ISO16283_3_R45_AREA_M2,
        volume=ref.ISO16283_3_R45_VOLUME_M3,
        surface_level=np.full(n, ref.ISO16283_3_R45_SURFACE_LEVEL_DB),
    )
    assert res.r_prime is not None
    # The expected value is rebuilt from its components, so the -1.5 dB
    # oblique-incidence correction constant is exercised explicitly.
    expected = (
        ref.ISO16283_3_R45_SURFACE_LEVEL_DB
        - ref.ISO16283_3_R45_RECEIVE_LEVEL_DB
        - ref.ISO16283_3_R45_LOUDSPEAKER_CORRECTION_DB
    )
    assert expected == ref.ISO16283_3_R45_EXPECTED_DB
    computed = float(np.asarray(res.r_prime)[0])
    return exact(expected, computed, unit="dB", places=6)


# --- ISO 16283 low-frequency procedure (Clause 8 / 7.3 and Clause 10.4 / 8.4)
#
# No part of ISO 16283 publishes a worked example of this procedure: Annex B of
# Part 1 and Annex C of Part 2 are blank recording forms and the "Examples" of
# Annexes D and E are loudspeaker-position drawings. The checks below therefore
# judge the printed numbers (the 25 m3 trigger, the three bands) and the closed
# forms of Formula (13), never a tabulated result, and the combination is
# recomputed here from the printed expression rather than from the library.


def _printed_formula_13(default: float, corner: float) -> float:
    """Formula (13) as printed, transcribed here and not read from the library."""
    return 10.0 * math.log10(
        (10.0 ** (0.1 * corner) + (2.0 * 10.0 ** (0.1 * default))) / 3.0
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Clause 8.1 / -2:2020 Clause 8.1 / -3:2016 Clause 7.3.1",
    "Low-frequency trigger: V < 25 m³ to the nearest cubic metre",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso16283_low_frequency_trigger() -> Outcome:
    # "smaller than 25 m3 (calculated to the nearest cubic metre)", strictly:
    # rounding half away from zero, 24.49 m3 is the last volume that triggers
    # and 24.5 m3 the first that does not, and 25 m3 exactly never does.
    agree = sum(
        ph.building.low_frequency_procedure_applies(volume) is required
        for volume, required in ref.ISO16283_LF_TRIGGER_CASES
    )
    return count(
        agree,
        len(ref.ISO16283_LF_TRIGGER_CASES),
        subject="room volumes on either side of 25 m³",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Clause 5 / -2:2020 Clause 5.1 / -3:2016 Clause 5",
    "Low-frequency band set is 50 Hz, 63 Hz and 80 Hz",
    basis=Basis.RECORD,
)
def _chk_iso16283_low_frequency_bands() -> Outcome:
    printed = ref.ISO16283_LF_BANDS_HZ
    computed = list(ph.building.LOW_FREQUENCY_PROCEDURE_BANDS_HZ)
    return record(
        {f"band {i + 1}": v for i, v in enumerate(printed)},
        {f"band {i + 1}": v for i, v in enumerate(computed)},
        unit="Hz",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Formula (12) / -2:2020 Formula (15)",
    "Corner level is the highest corner per band, energy-averaged over q",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso16283_corner_level() -> Outcome:
    # Two source positions, the second 6 dB louder than the first, so the
    # energy mean of Formula (12) is exercised as well as the per-band maximum.
    first = np.asarray(ref.ISO16283_LF_CORNER_LEVELS, dtype=float)
    positions = np.stack([first, first + 6.0])
    computed = ph.building.corner_level(positions)
    maxima = np.asarray(ref.ISO16283_LF_CORNER_MAXIMA, dtype=float)
    expected = 10.0 * np.log10(
        (10.0 ** (0.1 * maxima) + 10.0 ** (0.1 * (maxima + 6.0))) / 2.0
    )
    worst = float(np.max(np.abs(computed - expected)))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="Formula (12) over q = 2 positions (closed form)",
        computed_label=f"max deviation {worst:.9f} dB",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Formula (13) / -2:2020 (16) / -3:2016 (5)",
    "L_LF combines the corner and default levels one third to two thirds",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso16283_low_frequency_level() -> Outcome:
    computed = ph.building.low_frequency_level(
        ref.ISO16283_LF_DEFAULT_LEVELS, ref.ISO16283_LF_CORNER_MAXIMA
    )
    expected = [
        _printed_formula_13(d, c)
        for d, c in zip(
            ref.ISO16283_LF_DEFAULT_LEVELS, ref.ISO16283_LF_CORNER_MAXIMA, strict=True
        )
    ]
    worst = float(np.max(np.abs(np.asarray(computed) - np.asarray(expected))))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="the printed Formula (13) (closed form)",
        computed_label=f"max deviation {worst:.9f} dB",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Formula (13) / -2:2020 (16) / -3:2016 (5)",
    "L_LF degenerates to L when the corner level equals it",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso16283_low_frequency_degenerate() -> Outcome:
    # The weights are 1/3 and 2/3 and sum to one, so equal inputs come back
    # unchanged. No worked example exists; this closed form stands in for one.
    level = np.asarray(ref.ISO16283_LF_DEFAULT_LEVELS, dtype=float)
    computed = ph.building.low_frequency_level(level, level)
    worst = float(np.max(np.abs(computed - level)))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=12,
        expected_label="L_LF = L for L_Corner = L (closed form)",
        computed_label=f"max deviation {worst:.12f} dB",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Formula (13) / -2:2020 (16) / -3:2016 (5)",
    "L_LF floor at 10 lg(2/3) below L as the corners fall silent",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso16283_low_frequency_floor() -> Outcome:
    # Two thirds of the default energy survives whatever the corners do, so the
    # combination is bounded below by 10 lg(2/3) + L = L - 1.76 dB.
    default = 50.0
    floor_db = 10.0 * math.log10(2.0 / 3.0) + default
    computed = float(ph.building.low_frequency_level([default], [-200.0])[0])
    return exact(
        floor_db,
        computed,
        unit="dB",
        places=6,
        expected_label=f"{floor_db:.6f} dB (closed form)",
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Formula (13) / -2:2020 (16) / -3:2016 (5)",
    "L_LF rises strictly with the corner level, over 80 dB of it",
    basis=Basis.RECORD,
)
def _chk_iso16283_low_frequency_monotonic() -> Outcome:
    # The third closed form the guide page names, and the one that says a
    # louder corner is never averaged away: sweeping L_Corner from 40 dB below
    # the default level to 40 dB above it in 0.2 dB steps, every step is a rise.
    # The 1/3 weight makes the rise very small at the quiet end - about 1e-6 dB
    # per step at L_Corner = L - 40 dB - and float64 still resolves it.
    default = 50.0
    corners = np.arange(default - 40.0, default + 40.2, 0.2)
    computed = ph.building.low_frequency_level(np.full(corners.size, default), corners)
    steps = corners.size - 1
    rising = int(np.count_nonzero(np.diff(computed) > 0.0))
    return count(
        rising,
        steps,
        subject="steps rising with the corner level",
        expected_label=(
            f"{steps}/{steps} steps rising with the corner level (closed form)"
        ),
    )


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 Clause 10.4 / -2:2020 Clause 10.4 / -3:2016 Clause 8.4",
    "63 Hz octave T replaces exactly the 50 Hz, 63 Hz and 80 Hz bands",
    basis=Basis.RECORD,
)
def _chk_iso16283_63_hz_octave_substitution() -> Outcome:
    freqs = [*ref.ISO16283_LF_BANDS_HZ, 100.0, 125.0]
    times = [0.60, 0.55, 0.50, 0.45, 0.40]
    levels = [*ref.ISO16283_LF_DEFAULT_LEVELS, 45.0, 44.0]
    result = ph.building.apply_low_frequency_procedure(
        levels,
        frequencies=freqs,
        procedure=ph.building.LowFrequencyProcedure(
            volume=18.0,
            corner_levels=ref.ISO16283_LF_CORNER_LEVELS,
            reverberation_63_octave=ref.ISO16283_LF_T63_OCTAVE_S,
        ),
        reverberation_time=times,
    )
    substituted = result.reverberation_time
    if substituted is None:  # pragma: no cover - the receiving call always sets it
        msg = "the receiving-room call returned no substituted reverberation time"
        raise RuntimeError(msg)
    wanted = [ref.ISO16283_LF_T63_OCTAVE_S] * 3 + times[3:]
    agree = sum(
        abs(float(got) - want) < 1e-12
        for got, want in zip(substituted, wanted, strict=True)
    )
    return count(agree, len(wanted), subject="reverberation-time bands")


@register(
    "Room & building acoustics",
    "ISO 16283-1:2014 (13) / -2:2020 (16) / -3:2016 (5)",
    "Airborne, impact and facade run one low-frequency implementation",
    basis=Basis.RECORD,
)
def _chk_iso16283_low_frequency_shared() -> Outcome:
    freqs = [*ref.ISO16283_LF_BANDS_HZ, 100.0, 125.0]
    times = [0.60, 0.55, 0.50, 0.45, 0.40]
    l2 = [*ref.ISO16283_LF_DEFAULT_LEVELS, 45.0, 44.0]
    l1 = [80.0, 82.0, 79.0, 75.0, 74.0]
    procedure = ph.building.LowFrequencyProcedure(
        volume=18.0,
        corner_levels=ref.ISO16283_LF_CORNER_LEVELS,
        reverberation_63_octave=ref.ISO16283_LF_T63_OCTAVE_S,
    )
    records = [
        ph.building.airborne_insulation(
            l1, l2, times, frequencies=freqs, receiver_low_frequency=procedure
        ).receiver_low_frequency,
        ph.building.impact_insulation(
            l2, times, frequencies=freqs, low_frequency=procedure
        ).low_frequency,
        ph.building.facade_insulation(
            l1, l2, times, frequencies=freqs, low_frequency=procedure
        ).low_frequency,
    ]
    reference = records[0]
    if reference is None:  # pragma: no cover - the call above always sets it
        msg = "the airborne call produced no low-frequency record"
        raise RuntimeError(msg)
    agree = sum(
        other is not None and bool(np.array_equal(other.l_lf, reference.l_lf))
        for other in records
    )
    return count(agree, len(records), subject="parts reaching the same L_LF")


@register(
    "Room & building acoustics",
    "ISO 10140-2:2010 Formula (2)",
    "Lab airborne R on the ISO 717-1 reference shape -> Rw = 54",
    basis=Basis.RECORD,
)
def _chk_lab_airborne_rw() -> Outcome:
    # S = A (A = 0.16*50/0.8 = 10 = area) => R = L1 - L2 = the reference curve.
    ref_r = np.asarray(ref.ISO10140_2_REF_AIRBORNE_R, dtype=float)
    res = ph.building.laboratory_airborne_insulation(
        np.full(16, 90.0), 90.0 - ref_r, np.full(16, 0.8), area=10.0, volume=50.0
    )
    assert res.rating is not None
    # R lands exactly on the reference; guard that before reading the rating.
    on_curve = bool(np.allclose(np.asarray(res.r), ref_r))
    expected = ref.ISO10140_2_REF_AIRBORNE_RW
    return Outcome(
        expected=f"Rw {expected} dB",
        computed=f"Rw {res.rating.rating} dB",
        delta=f"{res.rating.rating - expected:+d} dB",
        passed=on_curve and res.rating.rating == expected,
    )


#: The 16 core rating bands and the 21 bands of ISO 717-1:2020 Table E.1, in Hz.
_CORE_BANDS = tuple(float(f) for f in ref.ISO717_2_REFERENCE_FLOOR_FREQ)
_TABLE_E1_BANDS = (50.0, 63.0, 80.0, *_CORE_BANDS, 4000.0, 5000.0)


def _table_e1_matches(*, one_decimal: bool) -> tuple[int, int]:
    """Printed terms of Table E.1 the published curves reproduce, and how many."""
    matching = total = 0
    column = 1 if one_decimal else 0
    for element, printed in ref.ISO717_1_TABLE_E1_PRINTED.items():
        table = ph.building.LINING_REFERENCE_ELEMENTS[element]
        curve = np.asarray([table[f] for f in _TABLE_E1_BANDS])
        rated = ph.building.weighted_rating_extended(
            curve, frequencies=_TABLE_E1_BANDS, one_decimal=one_decimal
        )
        for term, values in printed.items():
            total += 1
            matching += abs(float(getattr(rated, term)) - values[column]) <= 1e-9
    return matching, total


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex E, Table E.1",
    "Standard basic elements: printed Rw and eight adaptation terms of all three",
    basis=Basis.RECORD,
)
def _chk_iso717_1_table_e1() -> Outcome:
    # The curves are the library's published table (ISO 10140-5:2010+A1 printed
    # them as Table B.1); the oracle is the single numbers printed under them.
    matching, total = _table_e1_matches(one_decimal=False)
    return count(matching, total, subject="printed single numbers")


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex E, Table E.1",
    "Standard basic elements to one decimal place (the printed values in parentheses)",
    basis=Basis.RECORD,
)
def _chk_iso717_1_table_e1_one_decimal() -> Outcome:
    matching, total = _table_e1_matches(one_decimal=True)
    return count(matching, total, subject="printed single numbers")


def _table_4_matches(*, one_decimal: bool) -> tuple[int, int]:
    """Printed Ln,r,0,w and CI,r,0 of Table 4 reproduced, and how many."""
    matching = total = 0
    column = 1 if one_decimal else 0
    for floor in ("heavyweight", "lightweight_1", "lightweight_3"):
        rating, ci = ref.ISO717_2_TABLE4_PRINTED[floor]
        curve = np.asarray(list(ph.building.IMPACT_REFERENCE_FLOORS[floor].values()))
        rated = ph.building.weighted_impact_rating_extended(
            curve, one_decimal=one_decimal
        )
        total += 2
        matching += abs(float(rated.rating) - rating[column]) <= 1e-9
        matching += abs(float(rated.ci) - ci[column]) <= 1e-9
    return matching, total


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Table 4",
    "Reference floors: printed Ln,r,0,w (CI) of the heavyweight and both lightweight curves",
    basis=Basis.RECORD,
)
def _chk_iso717_2_table_4() -> Outcome:
    # ISO 10140-5:2010+A1 printed the lightweight curves as Table C.1; its 2021
    # edition refers to this table.
    matching, total = _table_4_matches(one_decimal=False)
    return count(matching, total, subject="printed single numbers")


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Table 4",
    "Reference floors to one decimal: 77.6 (-10.3), 71.8 (0.0) and 75.0 (-2.8)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_table_4_one_decimal() -> Outcome:
    matching, total = _table_4_matches(one_decimal=True)
    return count(matching, total, subject="printed single numbers")


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex E, Table E.1",
    "Standard basic elements: the 63 band values of the three curves as printed",
    basis=Basis.RECORD,
)
def _chk_iso717_1_table_e1_bands() -> Outcome:
    # A single number under a curve does not respond to every band (a 1 dB
    # typo at 4000 Hz of the heavy floor moves none of them), so the curves
    # are also compared, band by band, with an independent reading of the page.
    matching = total = 0
    for element, printed in ref.ISO717_1_TABLE_E1_CURVES.items():
        table = ph.building.LINING_REFERENCE_ELEMENTS[element]
        for band, value in zip(ref.ISO717_1_TABLE_E1_BANDS, printed, strict=True):
            total += 1
            matching += band in table and abs(table[band] - value) <= 1e-9
    return count(matching, total, subject="printed band values")


#: The floors that read each printed column of ISO 717-2:2020 Table 4.
_TABLE_4_COLUMNS: dict[str, tuple[ReferenceFloor, ...]] = {
    "heavyweight": ("heavyweight",),
    "lightweight_1_and_2": ("lightweight_1", "lightweight_2"),
    "lightweight_3": ("lightweight_3",),
}


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Table 4",
    "Reference floors: the 48 band values of the three printed columns, "
    "floors No 1 and No 2 both on the shared one",
    basis=Basis.RECORD,
)
def _chk_iso717_2_table_4_bands() -> Outcome:
    matching = total = 0
    for column, printed in ref.ISO717_2_TABLE4_CURVES.items():
        tables = [
            ph.building.IMPACT_REFERENCE_FLOORS[floor]
            for floor in _TABLE_4_COLUMNS[column]
        ]
        for band, value in zip(_CORE_BANDS, printed, strict=True):
            total += 1
            matching += all(
                band in table and abs(table[band] - value) <= 1e-9 for table in tables
            )
    return count(matching, total, subject="printed band values")


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex D, Formulas (D.3) and (D.4)",
    "Lining on the heavy wall with Rref,with on the Table 3 shape + 20 dB -> ΔRw = 21",
    basis=Basis.RECORD,
)
def _chk_iso717_1_lining_rating() -> Outcome:
    # Rref,with laid on the ISO 717-1 Table 3 curve raised by 20 dB has no
    # unfavourable deviation; the shift search then goes two steps further
    # (16 bands x 2 dB = 32 dB), so Rw,with = 52 + 22 = 74 and, with the
    # printed Rw = 53 of the bare heavy wall, ΔRw = 21.
    table = ph.building.LINING_REFERENCE_ELEMENTS["heavy_wall"]
    without = np.asarray([table[f] for f in _CORE_BANDS])
    shape = np.asarray(
        [33, 36, 39, 42, 45, 48, 51, 52, 53, 54, 55, 56, 56, 56, 56, 56], dtype=float
    )
    rating = ph.building.weighted_reduction_improvement(shape + 20.0 - without)
    return numeric(21.0, float(rating.delta_rw), 0.0, unit="dB", places=0)


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Clauses 5 and 6, Formulas (A.4) and (A.6)",
    "Sloped ΔL on each of the four reference floors -> ΔLw or ΔLt,n,w and CIΔ, "
    "rated independently: 20 (-10), 6 (-1), 6 (-1), 11 (-3)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_sloped_improvement() -> Outcome:
    # A flat ΔL gives the same ΔLw on every curve; a sloped one tells the four
    # reference floors apart. The expected pairs come from a rater written from
    # the printed clauses (Table 3, 4.3.1, A.2.1 to A.2.3), not from the library.
    dl = np.asarray(ref.ISO717_2_SLOPED_DELTA_L, dtype=float)
    matching = total = 0
    for floor, expected in ref.ISO717_2_SLOPED_EXPECTED.items():
        got = (
            ph.building.weighted_impact_improvement(dl, reference_floor=floor),
            ph.building.impact_improvement_adaptation_term(dl, reference_floor=floor),
        )
        total += 2
        matching += (got[0] == expected[0]) + (got[1] == expected[1])
    return count(matching, total, subject="single numbers")


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Annex D, Formulas (D.3) and (D.4)",
    "Two non-flat ΔR on each standard element -> ΔRw, Δ(Rw + C), Δ(Rw + Ctr) "
    "and the six enlarged-range terms, rated independently",
    basis=Basis.RECORD,
)
def _chk_iso717_1_sloped_lining() -> Outcome:
    # Only a sloped ΔR tells C from Ctr, and one element from another; only one
    # that weighs in 50 Hz to 80 Hz and 4 000 Hz to 5 000 Hz tells each
    # enlarged range from its neighbour, which the dipped lining does for every
    # two of the nine terms on at least one element.
    terms = (
        "delta_rw",
        "delta_rw_c",
        "delta_rw_ctr",
        "delta_rw_c_50_3150",
        "delta_rw_c_50_5000",
        "delta_rw_c_100_5000",
        "delta_rw_ctr_50_3150",
        "delta_rw_ctr_50_5000",
        "delta_rw_ctr_100_5000",
    )
    matching = total = 0
    for delta_r, table in (
        (ref.ISO717_1_SLOPED_DELTA_R, ref.ISO717_1_SLOPED_EXPECTED),
        (ref.ISO717_1_DIPPED_DELTA_R, ref.ISO717_1_DIPPED_EXPECTED),
    ):
        for element, expected in table.items():
            rating = ph.building.weighted_reduction_improvement(
                delta_r,
                frequencies=ref.ISO717_1_TABLE_E1_BANDS,
                basic_element=element,
            )
            for term, value in zip(terms, expected, strict=True):
                total += 1
                matching += getattr(rating, term) == value
    return count(matching, total, subject="single numbers")


@register(
    "Room & building acoustics",
    "ISO 717-1:2020 Formula (D.2)",
    "Direct differences of a sloped lining on a measured wall: "
    "ΔRw,direct = 6, Δ(Rw + C)direct = 5, Δ(Rw + Ctr)direct = 3",
    basis=Basis.RECORD,
)
def _chk_iso717_1_direct_difference() -> Outcome:
    without = np.asarray(ref.ISO717_1_MEASURED_WALL_R, dtype=float)
    res = ph.building.laboratory_lining_improvement(
        without,
        without + np.asarray(ref.ISO717_1_SLOPED_DELTA_R, dtype=float),
        frequencies=ref.ISO717_1_TABLE_E1_BANDS,
        basic_element=None,
    )
    got = (res.delta_rw_direct, res.delta_rw_c_direct, res.delta_rw_ctr_direct)
    expected = ref.ISO717_1_MEASURED_WALL_DIRECT
    return Outcome(
        expected=" / ".join(f"{v} dB" for v in expected),
        computed=" / ".join(f"{v} dB" for v in got),
        delta="exact" if got == expected else "differs",
        passed=got == expected,
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (H.1)",
    "ISO 717-2 Table C.2 improvement through the Annex H front end -> ΔLw = 15 as "
    "printed, CIΔ = -9 from the Table 4 floor (the print's C.2 chain gives -8)",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_annex_h() -> Outcome:
    dl = np.asarray(ref.ISO717_2_ANNEX_C2_DELTA_L, dtype=float)
    bare = np.full(16, 75.0)
    res = ph.building.laboratory_floor_covering_improvement(
        bare, bare - dl, frequencies=_CORE_BANDS
    )
    expected = (ref.ISO717_2_ANNEX_C2_DELTA_LW, ref.ISO717_2_ANNEX_C2_CI_DELTA)
    got = (res.delta_lw, res.ci_delta)
    return Outcome(
        expected=f"ΔLw = {expected[0]} dB, CIΔ = {expected[1]} dB",
        computed=f"ΔLw = {got[0]} dB, CIΔ = {got[1]} dB",
        delta="exact" if got == expected else "differs",
        passed=got == expected,
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 G.4",
    "Curing example: two measurements within 1 d may start 3 d after construction; "
    "on the same bound, 2.1 d after 6.3 d passes too",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_curing_example() -> Outcome:
    # 3 x 2.1 is 6.300000000000001 in binary: the decimal pair sits on the
    # inclusive bound of G.4 as the printed one does.
    on_bound = ph.building.check_lining_curing(3.0, 1.0)
    early = ph.building.check_lining_curing(2.9, 1.0)
    decimal = ph.building.check_lining_curing(6.3, 2.1)
    ok = on_bound.passes and not early.passes and decimal.passes
    return Outcome(
        expected="3 d passes, 2.9 d fails, 6.3 d with 2.1 d passes",
        computed=f"3 d {'passes' if on_bound.passes else 'fails'}, "
        f"2.9 d {'passes' if early.passes else 'fails'}, "
        f"6.3 d with 2.1 d {'passes' if decimal.passes else 'fails'}",
        delta="exact" if ok else "differs",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Table K.2",
    "The 18 C_j are the IEC 61672-1 A-weighting at the exact midband "
    "frequencies of the nominal bands, to 0.1 dB",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso10140_1_table_k2() -> Outcome:
    from phonometry._internal.weighting_tables import _analytic_weighting_db

    # The library's IEC 61672-1:2013 Annex E design goal at the exact base-ten
    # midband frequency of each nominal band (100 Hz is band 20), rounded to
    # 0.1 dB as Table K.2 prints it.
    exact_value = 10.0 ** (np.arange(20, 38) / 10.0)
    design = _analytic_weighting_db("A", exact_value)
    printed = np.fromiter(ph.building.RAINFALL_A_WEIGHTING.values(), dtype=float)
    return numeric(
        0.0,
        float(np.max(np.abs(design - printed))),
        0.05,
        unit="dB",
        places=4,
        expected_label="max abs(A(f_exact) - C_j) <= 0.05 dB",
        cells=printed.size,
        printed=cell_print(printed),
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (K.2) with Table K.2",
    "Flat LI = 50 dB in the 18 bands -> LIA = 50 + 10 lg sum 10^(0.1 C_j), printed C_j",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10140_1_formula_k2() -> Outcome:
    # The expected value is built from the 18 C_j as the page prints them, the
    # computed one from the library's published table through Formula (K.2):
    # a mistyped C_j or a wrong energetic sum would both show.
    printed = np.asarray(ref.ISO10140_1_TABLE_K2_CJ, dtype=float)
    expected = 50.0 + 10.0 * math.log10(float(np.sum(10.0 ** (0.1 * printed))))
    bands = list(ph.building.RAINFALL_A_WEIGHTING)
    res = ph.building.rainfall_sound_from_intensity(
        np.full(len(bands), 50.0),
        frequencies=bands,
        measuring_area_m2=1.0,
        excited_area_m2=1.0,
    )
    if res.l_ia is None:
        return Outcome(
            expected=f"LIA = {expected:.6f} dB",
            computed="no A-weighted level",
            delta="differs",
            passed=False,
        )
    return exact(expected, res.l_ia, unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (K.1)",
    "Rain in a 100 m³ room, T = 2 s, Se = 4 m²: "
    "LI = Lpr - 10 lg 2 + 10 lg 100 - 14 - 10 lg 4",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10140_1_formula_k1() -> Outcome:
    # Every term away from zero, so a wrong sign on any of them shows: the
    # expected value is Formula (K.1) with its printed constant 14 dB.
    expected = (
        60.0 - 10.0 * math.log10(2.0) + 10.0 * math.log10(100.0) - 14.0
    ) - 10.0 * math.log10(4.0)
    res = ph.building.rainfall_sound(
        [60.0], [2.0], frequencies=[1000.0], volume=100.0, excited_area_m2=4.0
    )
    return exact(expected, float(res.l_i[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (K.4)",
    "Direct intensity over Sm = 4 m² of a 1 m² specimen: LI = LIm + 10 lg 4",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10140_1_formula_k4() -> Outcome:
    res = ph.building.rainfall_sound_from_intensity(
        [50.0], frequencies=[1000.0], measuring_area_m2=4.0, excited_area_m2=1.0
    )
    return exact(50.0 + 10.0 * math.log10(4.0), float(res.l_i[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (J.1)",
    "A 5.4 m joint, L1 - L2 = 37 dB over A = 8 m2: Rs = 37 + 10 lg(1 m2 x 5.4 m / (8 m2 x 1 m))",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10140_1_formula_j1() -> Outcome:
    # Every term away from zero and the joint length away from the reference
    # length, so a swapped ratio or a dropped normalization shows.
    expected = 37.0 + 10.0 * math.log10((1.0 * 5.4) / (8.0 * 1.0))
    got = ph.building.joint_sound_reduction_index(
        [92.0], [55.0], [8.0], joint_length_m=5.4
    )
    return exact(expected, float(got[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Formula (J.2) with ISO 10140-2:2021 A.3",
    "The fixed 1.3 dB below a 6 dB margin over Rs,max is Formula (J.2) at 6 dB, "
    "to the printed decimal",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso10140_1_formula_j2_limit() -> Outcome:
    # ISO 10140-2:2021 A.3 prints the correction and the margin it stands for;
    # Formula (J.2) at that margin has to round to the printed value, and the
    # library has to apply exactly the printed value just below it.
    margin = ref.ISO10140_1_J1_LIMIT_MARGIN_DB
    at_six = ph.building.laboratory_joint_insulation(
        [50.0], [50.0 + margin], frequencies=[1000.0]
    )
    below = ph.building.laboratory_joint_insulation(
        [50.0], [50.0 + margin - 0.1], frequencies=[1000.0]
    )
    formula = float(at_six.r_s[0]) - 50.0
    applied = float(below.r_s[0]) - 50.0
    printed = ref.ISO10140_1_J1_LIMIT_CORRECTION_DB
    out = numeric(
        printed,
        formula,
        0.05,
        unit="dB",
        places=4,
        computed_label=(
            f"Formula (J.2) at {margin:g} dB {formula:.4f} dB, "
            f"applied below {applied:.4f} dB"
        ),
    )
    return dataclasses.replace(
        out, passed=out.passed and abs(applied - printed) <= 1e-12
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 J.1",
    "R's within 3 dB of Rs,max = 50.4 dB: the lower limit as printed, (Rs >= 50.4 dB)",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_j1_lower_limit() -> Outcome:
    maximum = ref.ISO10140_1_J1_EXAMPLE_MINIMUM_DB
    res = ph.building.laboratory_joint_insulation(
        [maximum - 2.5], [maximum], frequencies=[1000.0]
    )
    got = float(res.r_s[0])
    ok = res.regime == ("maximum",) and math.isclose(got, maximum)
    return Outcome(
        expected=f"(Rs >= {maximum} dB)",
        computed=f"Rs = {got:.1f} dB, a minimum value"
        if ok
        else f"Rs = {got:.1f} dB, {res.regime[0]}",
        delta="exact" if ok else "differs",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 J.1 with ISO 717-1:2020 4.4 and 4.5",
    "Indicative bands 400 Hz to 800 Hz rated again as infinitely high, by hand: "
    "Rs,w = 51 dB becomes 59 dB with C = 0 dB, more than 1 dB, so in brackets",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_j1_open_bands() -> Outcome:
    # Rs,max is 70 dB with a 44 dB dip from 400 Hz to 800 Hz, and R's lies
    # 12 dB below it, 2 dB in the dip: the dip is indicative and set to Rs,max.
    # By hand, ISO 717-1:2020 4.4 on 100 Hz to 3150 Hz: directly, the reference
    # shifted by -1 dB leaves 6 + 7 + 8 + 9 = 30 dB of unfavourable deviations
    # in the dip and an unshifted one 34 dB, so Rs,w = 52 - 1 = 51 dB. With the
    # dip infinitely high the twelve other bands sit at 58 dB; +7 dB leaves
    # 4 dB at 1000 Hz and 5 dB at each of the five bands from 1250 Hz, 29 dB,
    # where +8 dB leaves 35 dB, so 59 dB. 4.5 with spectrum No 1 over those
    # twelve bands: XA = 58 - 10 lg 0.7787 = 59.1 dB, which rounds to 59, so
    # C = 0 dB. 59 - 51 is more than the 1 dB of J.1.
    maximum = np.full(18, 70.0)
    maximum[6:10] = 44.0
    measured = maximum - 12.0
    measured[6:10] = 42.0
    res = ph.building.laboratory_joint_insulation(
        measured, maximum, frequencies=_LAB_BANDS_18
    )
    direct = None if res.rating is None else res.rating.rating
    opened = res.open_band_rating
    open_rw = None if opened is None else opened.r_s_w
    open_c = None if opened is None else opened.c
    ok = (direct, open_rw, open_c, res.bracketed) == (51, 59, 0, True)
    return Outcome(
        expected="Rs,w = 51 dB; opened 59 dB, C = 0 dB; in brackets",
        computed=(
            f"Rs,w = {direct} dB; opened {open_rw} dB, C = {open_c} dB; "
            + ("in brackets" if res.bracketed else "not in brackets")
        ),
        delta="exact" if ok else "differs",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 10140-2:2021 Table A.1",
    "The printed R'F of the small test opening, carried through the joint front end "
    "uncorrected: R'F,w (C; Ctr) = 59 (-2; -7) dB as printed",
    basis=Basis.RECORD,
)
def _chk_iso10140_2_table_a1() -> Outcome:
    measured = np.asarray(ref.ISO10140_2_TABLE_A1_R_F, dtype=float)
    res = ph.building.laboratory_joint_insulation(
        measured, measured + 20.0, frequencies=_LAB_BANDS_18
    )
    rating = res.rating
    expected = dict(
        zip(("Rw", "C", "Ctr"), ref.ISO10140_2_TABLE_A1_RATING, strict=True)
    )
    computed = (
        {"Rw": rating.rating, "C": rating.c, "Ctr": rating.ctr}
        if rating is not None
        else {"Rw": float("nan"), "C": float("nan"), "Ctr": float("nan")}
    )
    return record(expected, computed, unit="dB")


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 J.2.1, J.2.2",
    "Joint longer than 1 m (1 m fails), at most 50 mm wide (50 mm passes), a window "
    "or door gap at least 5.0 m (5.0 m passes); four gap readings within 0.3 mm",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_j2_bounds() -> Outcome:
    cases = [
        (ph.building.check_joint_test_element(1.0, 20.0).passes, False),
        (ph.building.check_joint_test_element(1.01, 50.0).passes, True),
        (ph.building.check_joint_test_element(2.0, 50.1).passes, False),
        (
            ph.building.check_joint_test_element(
                5.0, 5.0, window_or_door_gap=True
            ).passes,
            True,
        ),
        (
            ph.building.check_joint_test_element(
                4.99, 5.0, window_or_door_gap=True
            ).passes,
            False,
        ),
        (ph.building.check_gap_width([4.6, 4.9, 4.7, 4.8]).passes, True),
        (ph.building.check_gap_width([4.6, 4.95, 4.7, 4.8]).passes, False),
        (ph.building.check_gap_width([4.7, 4.8, 4.75]).passes, False),
    ]
    matching = sum(1 for got, expected in cases if got is expected)
    return count(matching, len(cases), subject="bounds")


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 J.4",
    "A variable slit at bmin, bn = 5 mm (taken when unknown) and bn + 3 = 8 mm "
    "passes; without 8 mm, without bmin named, or at 6 mm nominal without 9 mm it fails",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_j4_widths() -> Outcome:
    # J.4 a) "if unknown bn = 5 mm is to be taken", c) "a gap width 3 mm more
    # than nominal". The same rated result stands at every width: only the
    # widths the series names are judged.
    maximum = np.full(18, 60.0)
    rated = ph.building.laboratory_joint_insulation(
        maximum - 12.0, maximum, frequencies=_LAB_BANDS_18
    )

    def passes(widths: list[float], **kwargs: float) -> bool:
        series = ph.building.joint_gap_series(widths, [rated] * len(widths), **kwargs)
        return ph.building.check_joint_gap_series(series).passes

    cases = [
        (passes([3.0, 5.0, 8.0], min_gap_mm=3.0), True),
        (passes([3.0, 5.0], min_gap_mm=3.0), False),
        (passes([3.0, 5.0, 8.0]), False),
        (passes([3.0, 6.0, 8.0], nominal_gap_mm=6.0, min_gap_mm=3.0), False),
        (passes([3.0, 6.0, 9.0], nominal_gap_mm=6.0, min_gap_mm=3.0), True),
    ]
    matching = sum(1 for got, expected in cases if got is expected)
    return count(matching, len(cases), subject="series")


@register(
    "Room & building acoustics",
    "ISO 10140-5:2021 Table I.1",
    "Reference pane: the 36 cells, 10 lg(ηref) and LIc,ref in 18 bands, as printed",
    basis=Basis.RECORD,
)
def _chk_iso10140_5_table_i1() -> Outcome:
    loss = ph.building.RAINFALL_REFERENCE_LOSS_FACTOR_DB
    level = ph.building.RAINFALL_REFERENCE_INTENSITY_LEVELS
    matching = total = 0
    for band, eta_ref_db, l_ic_reference in ref.ISO10140_5_TABLE_I1:
        total += 2
        matching += band in loss and abs(loss[band] - eta_ref_db) <= 1e-9
        matching += band in level and abs(level[band] - l_ic_reference) <= 1e-9
    return count(matching, total, subject="printed cells")


@register(
    "Room & building acoustics",
    "ISO 10140-5:2021 Annex I, Formulas (I.1) to (I.3)",
    "Reference pane at twice the reference loss factor and at the printed LIc,ref: "
    "ΔLIc = 10 lg 2 in all 18 bands",
    basis=Basis.RECORD,
)
def _chk_iso10140_5_reference_pane() -> Outcome:
    # Built from the page transcription of Table I.1, not from the library's
    # table: Ts is Formula (I.1) solved for twice the printed reference loss
    # factor and the level is the printed LIc,ref, so Formula (I.2) adds
    # 10 lg 2 and Formula (I.3) subtracts LIc,ref again. A wrong sign or a
    # wrong cell in either published column moves the band off 10 lg 2.
    bands = np.asarray([row[0] for row in ref.ISO10140_5_TABLE_I1])
    eta_ref = 10.0 ** (np.asarray([row[1] for row in ref.ISO10140_5_TABLE_I1]) / 10.0)
    level = np.asarray([row[2] for row in ref.ISO10140_5_TABLE_I1])
    # Half the reference time is f Ts = 11 at 100 Hz, under the 70/(4 f) of
    # ISO 10848-1:2017, 7.3.5, so the call advises on it; the row is about
    # the arithmetic of the three formulas, which the advisory leaves alone.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ph.building.ReverberationTimeWarning)
        res = ph.building.rainfall_reference_correction(
            level, 2.2 / (bands * 2.0 * eta_ref), frequencies=bands
        )
    target = 10.0 * math.log10(2.0)
    matching = int(np.sum(np.abs(res.correction - target) <= 1e-9))
    return count(matching, bands.size, subject="bands")


@register(
    "Room & building acoustics",
    "ISO 10140-5:2021 Tables H.1 and H.2",
    "Intense and heavy rain: rate, drop diameter, fall velocity, holes, hole "
    "density and fall height as printed",
    basis=Basis.RECORD,
)
def _chk_iso10140_5_tables_h1_h2() -> Outcome:
    matching = total = 0
    for rain, printed in ref.ISO10140_5_TABLES_H1_H2.items():
        row = ph.building.ARTIFICIAL_RAIN[rain]
        got = (
            row.rainfall_rate_mm_h,
            row.median_drop_diameter_mm,
            row.fall_velocity_m_s,
            row.hole_diameter_mm,
            row.holes_per_m2,
            row.fall_height_m,
        )
        for value, cell in zip(got, printed, strict=True):
            total += 1
            matching += value == cell
    return count(matching, total, subject="printed cells")


@register(
    "Room & building acoustics",
    "ISO 10140-1:2021 Table K.1",
    "Moderate, intense, heavy and cloudburst rain: rate, drop diameter and fall "
    "velocity ranges as printed",
    basis=Basis.RECORD,
)
def _chk_iso10140_1_table_k1() -> Outcome:
    matching = total = 0
    for name, printed in ref.ISO10140_1_TABLE_K1.items():
        row = ph.building.RAINFALL_CLASSIFICATION[name]
        got = (row.rainfall_rate_mm_h, row.drop_diameter_mm, row.fall_velocity_m_s)
        for value, cell in zip(got, printed, strict=True):
            total += 1
            matching += value == cell
    return count(matching, total, subject="printed cells")


@register(
    "Room & building acoustics",
    "ISO 10140-5:2021 H.1",
    "Heavy rain of Table H.1, 40 mm/h, within the ±2 mm/h of the H.1 text: "
    "38 and 42 pass, and 38 collected as 3.8 L on 0.1 m² in one hour; "
    "37.9 and 42.1 fail",
    basis=Basis.RECORD,
)
def _chk_iso10140_5_rain_rate() -> Outcome:
    # The collected rate divides out to 37.99999999999999 mm/h: still on the
    # inclusive bound.
    collected = ph.building.rainfall_rate(3.8, 0.1, 3600.0)
    verdicts = [
        ph.building.verify_rain_generator(rate).passes
        for rate in (38.0, 42.0, collected, 37.9, 42.1)
    ]
    ok = verdicts == [True, True, True, False, False]
    return Outcome(
        expected="pass, pass, pass, fail, fail",
        computed=", ".join("pass" if v else "fail" for v in verdicts),
        delta="exact" if ok else "differs",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 15186-1:2000 Formula (7)",
    "Intensity RI on the ISO 717-1 reference shape -> RI,w = 30",
    basis=Basis.RECORD,
)
def _chk_intensity_ri_rw() -> Outcome:
    # Hand-computed scalar anchor pinning the Formula (7) constants (the
    # curve construction below inverts the same formula, so -6 dB and
    # 10 lg(Sm/S) would cancel there): Lp1 = 80, LIn = 40, Sm = S
    # -> RI = 80 - 6 - 40 - 0 = 34 dB exactly.
    scalar = ph.building.intensity_sound_reduction(
        [80.0], [40.0], measurement_area=10.0, area=10.0
    )
    scalar_ok = abs(float(scalar.r_i[0]) - 34.0) <= 1e-9
    # Choose LIn so that RI = Lp1 - 6 - [LIn + 10 lg(Sm/S)] lands exactly on
    # the ISO 717-1 Annex C curve; the rating engine must then return Rw = 30.
    ref_ri = np.asarray(ref.ISO15186_1_REF_RI, dtype=float)
    lp1, sm, s = ref.ISO15186_1_REF_LP1, ref.ISO15186_1_REF_SM, ref.ISO15186_1_REF_S
    lin = lp1 - 6.0 - 10.0 * np.log10(sm / s) - ref_ri
    res = ph.building.intensity_sound_reduction(
        np.full(16, lp1), lin, measurement_area=sm, area=s
    )
    assert res.rating is not None
    on_curve = bool(np.allclose(np.asarray(res.r_i), ref_ri))
    expected = ref.ISO15186_1_REF_RIW
    return Outcome(
        expected=f"RI,w {expected} dB (scalar anchor RI = 34 dB)",
        computed=f"RI,w {res.rating.rating} dB (RI = {float(scalar.r_i[0]):g} dB)",
        delta=f"{res.rating.rating - expected:+d} dB",
        passed=scalar_ok and on_curve and res.rating.rating == expected,
    )


@register(
    "Room & building acoustics",
    "ISO 15186-1:2000 Annex B, Table B.1",
    "Adaptation term Kc: all 21 printed rows; (B.1) reduces to (B.2)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_intensity_kc_annexb() -> Outcome:
    # The printed Table B.1 (21 one-third-octave rows, one decimal) is the
    # independent oracle; additionally Formula (B.1) with Sb2 = 117 m²,
    # V2 = 81 m³, c = 340 m/s must reduce to (B.2) Kc = 10 lg(1 + 61.4/f).
    b2 = ph.building.adaptation_term_kc(ref.ISO15186_1_KC_BANDS)
    b1 = ph.building.adaptation_term_kc(
        ref.ISO15186_1_KC_BANDS, boundary_area=117.0, volume=81.0
    )
    printed = np.asarray(ref.ISO15186_1_KC_B1_PRINTED, dtype=float)
    worst = float(np.max(np.abs(b2 - printed)))
    delta = float(np.max(np.abs(b1 - b2)))
    out = numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="max abs(Kc - Table B.1) <= 0.05 dB (1 dp print)",
        computed_label=f"{worst:.3f} dB (B.1 vs B.2: {delta:.2e} dB)",
        cells=printed.size,
        printed=cell_print(printed),
    )
    # (B.1) has to reduce to (B.2) as well, to a numerical tolerance.
    return dataclasses.replace(out, passed=out.passed and delta <= 1e-3)


@register(
    "Room & building acoustics",
    "ISO 15186-3:2002 Annex A, Table A.1",
    "Limp-panel qualification: the printed plaster-board column",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_low_frequency_limp_panel() -> Outcome:
    # Annex A is normative and Table A.1 is the only worked calculation in
    # the document. Its plaster-board column (10 kg/m2 over a 10 m2 test
    # opening, 1 013 hPa, 23 degC) is the oracle of Formulas (A.1) to (A.5).
    # The steel-sandwich column of the same table is NOT used: it cannot be
    # reproduced from the inputs printed beside it (see docs/ERRATA.md).
    calculated = ph.building.limp_panel_reduction_index(
        ref.ISO15186_3_ANNEX_A_BANDS,
        surface_mass=ref.ISO15186_3_PLASTER_SURFACE_MASS,
        area=ref.ISO15186_3_PLASTER_AREA,
        temperature_c=ref.ISO15186_3_ANNEX_A_TEMPERATURE,
        static_pressure_pa=ref.ISO15186_3_ANNEX_A_PRESSURE,
    )
    printed = np.asarray(ref.ISO15186_3_PLASTER_TABLE_A1, dtype=float)
    worst = float(np.max(np.abs(calculated - printed)))
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="max abs(R - Table A.1) <= 0.05 dB (1 dp print)",
        computed_label=f"{worst:.3f} dB over 50 Hz to 160 Hz",
        cells=printed.size,
        printed=cell_print(printed),
    )


@register(
    "Room & building acoustics",
    "ISO 15186-3:2002 Formula (7)",
    "Low-frequency RI subtracts 9 dB, three more than part 1",
    basis=Basis.RECORD,
)
def _chk_low_frequency_intensity_ri() -> Outcome:
    # Hand-computed anchor: LpS = 84, LIn = 60, Sm = S -> RI = 84 - 9 - 60
    # = 15 dB exactly. The same levels through part 1 give 18 dB, and the
    # 3 dB between them is the pressure doubling at the surface of the
    # specimen, which is the whole difference between the two parts.
    part3 = ph.building.low_frequency_intensity_reduction(
        [84.0], [60.0], measurement_area=10.0, area=10.0, l_p=[68.0]
    )
    part1 = ph.building.intensity_sound_reduction(
        [84.0], [60.0], measurement_area=10.0, area=10.0
    )
    # Clause 6.4.2: FpI = 68 - 60 = 8 dB, within the 10 dB of a reflecting
    # specimen and outside the 6 dB of an absorbing one.
    absorbing = ph.building.low_frequency_intensity_reduction(
        [84.0],
        [60.0],
        measurement_area=10.0,
        area=10.0,
        l_p=[68.0],
        absorbing_specimen_surface=True,
    )
    assert part3.qualified is not None
    assert absorbing.qualified is not None
    ri = float(part3.r_i[0])
    gap = float(part1.r_i[0]) - ri
    passed = (
        abs(ri - 15.0) <= 1e-9
        and abs(gap - 3.0) <= 1e-9
        and bool(part3.qualified[0])
        and not bool(absorbing.qualified[0])
    )
    return Outcome(
        expected="RI = 15 dB, 3 dB below part 1; FpI = 8 dB qualifies at 10 not 6",
        computed=f"RI = {ri:g} dB, part 1 - part 3 = {gap:g} dB",
        delta=f"{ri - 15.0:+.3f} dB",
        passed=passed,
    )


@register(
    "Room & building acoustics",
    "ISO 15186-3:2002 Clause 3.9, Formula (8)",
    "Low-frequency DI,n,e; the series' own +10 lg N sign",
    basis=Basis.RECORD,
)
def _chk_low_frequency_element() -> Outcome:
    # Sm = A0 = 10 m2 and N = 1 leave DI,n,e = LpS - 9 - LIn = 21 dB. The
    # unit count then enters as +10 lg N, which is the sign ISO 15186-1
    # prints subtracted (see docs/ERRATA.md) and this part prints the other
    # way round; the two parts disagree on the page.
    single = ph.building.low_frequency_element_normalized_difference(
        [90.0], [60.0], measurement_area=10.0
    )
    four = ph.building.low_frequency_element_normalized_difference(
        [90.0], [60.0], measurement_area=10.0, n_elements=4
    )
    base = float(single.d_i_n_e[0])
    lift = float(four.d_i_n_e[0]) - base
    expected_lift = 10.0 * np.log10(4.0)
    passed = abs(base - 21.0) <= 1e-9 and abs(lift - expected_lift) <= 1e-9
    return Outcome(
        expected=f"DI,n,e = 21 dB; N = 4 adds {expected_lift:.3f} dB",
        computed=f"{base:g} dB; N = 4 adds {lift:.3f} dB",
        delta=residue_text(lift - expected_lift, "dB", "+.3e"),
        passed=passed,
    )


@register(
    "Room & building acoustics",
    "ISO 10052:2021 Clause 3.6",
    "Survey R' applies the V/7.5 minimum-area rule",
    basis=Basis.CLOSED_FORM,
)
def _chk_survey_rprime_area_rule() -> Outcome:
    # V/7.5 = 120/7.5 = 16 m^2 > S = 5 m^2, so the larger value replaces S.
    # With k = 0 (T = T0), R' = D + 10 lg(16 * T0 / (0.16 V)).
    v, s, d = 120.0, 5.0, 30.0
    res = ph.building.survey_airborne_insulation(
        np.full(5, 70.0), np.full(5, 40.0), np.zeros(5), volume=v, area=s
    )
    assert res.r_prime is not None
    s_eff = v / 7.5
    expected = d + 10.0 * np.log10(s_eff * 0.5 / (0.16 * v))
    return exact(expected, float(res.r_prime[0]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10052:2021 Clause 3.16",
    "Service-equipment LXY is the 3-position energy average",
    basis=Basis.CLOSED_FORM,
)
def _chk_survey_service_equipment() -> Outcome:
    # Energy average of 35 / 30 / 32 dB(A), then standardized by k.
    levels = [35.0, 30.0, 32.0]
    res = ph.building.survey_service_equipment_level(levels, 3.0, volume=50.0)
    expected = 10.0 * np.log10(sum(10.0 ** (0.1 * x) for x in levels) / 3.0)
    return exact(expected, float(np.asarray(res.l_xy)[()]), unit="dB", places=6)


@register(
    "Room & building acoustics",
    "ISO 10052:2021 Table 4",
    "Reverberation-index estimate (35 <= V < 60, type g)",
    basis=Basis.RECORD,
)
def _chk_survey_reverberation_estimate() -> Outcome:
    # Table 4 row 'g' for 35 <= V < 60: 4.5 / 5 / 5.5 / 5.5 / 5.5 dB.
    expected = [4.5, 5.0, 5.5, 5.5, 5.5]
    got = np.asarray(ph.building.estimate_reverberation_index(50.0, "g"), dtype=float)
    ok = bool(np.array_equal(got, expected))
    return Outcome(
        expected=f"k = {expected} dB",
        computed=f"k = {got.tolist()} dB",
        delta="exact",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Table 4 / Clause 5.2",
    "Reference-floor weighted level Ln,r,0,w and CI (ISO 16251-1 ΔLw anchor)",
    basis=Basis.RECORD,
)
def _chk_iso717_2_reference_floor() -> Outcome:
    heavy = ph.building.IMPACT_REFERENCE_FLOORS["heavyweight"]
    res = ph.building.weighted_impact_rating(list(heavy.values()))
    ok = (
        res.rating == ref.ISO717_2_REFERENCE_FLOOR_LN_R0_W
        and res.ci == ref.ISO717_2_REFERENCE_FLOOR_CI
    )
    return Outcome(
        expected=f"Ln,r,0,w = {ref.ISO717_2_REFERENCE_FLOOR_LN_R0_W} dB, "
        f"CI = {ref.ISO717_2_REFERENCE_FLOOR_CI} dB",
        computed=f"Ln,r,0,w = {res.rating} dB, CI = {res.ci} dB",
        delta="exact",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 16251-1:2014 / ISO 717-2 Formula (2)",
    "Floor-covering ΔLw: zero improvement gives ΔLw = 0",
    basis=Basis.RECORD,
)
def _chk_iso16251_zero_improvement() -> Outcome:

    dlw = ph.building.weighted_impact_improvement(np.zeros(16))
    return Outcome(
        expected="ΔLw = 0 dB (ΔL = 0 -> Ln,r = Ln,r,0)",
        computed=f"ΔLw = {dlw} dB",
        delta="exact",
        passed=(dlw == 0),
    )


@register(
    "Room & building acoustics",
    "ISO 16251-1 / ISO 717-2 (Foret et al. 2011, carpet)",
    "Measured textile-carpet improvement rates to ΔLw = 29 dB",
    basis=Basis.RECORD,
)
def _chk_iso16251_carpet_foret2011() -> Outcome:
    # Real measurement: the Delta-L spectrum digitized from Figure 4 (vector
    # chart) of Foret, Chene & Guigou-Carter, Forum Acusticum 2011, run through
    # the full ISO 16251-1 improvement path (a flat bare-plate level minus the
    # measured Delta-L reconstructs the specimen level), then rated per ISO
    # 717-2 on the 100-3150 Hz sub-range. See tests/reference_data/ for the
    # provenance and the +/- 0.5 dB digitization tolerance.
    bare = np.full(len(ref.FORET2011_CARPET_FREQ), 100.0)
    delta_l = np.asarray(ref.FORET2011_CARPET_ISO16251_DELTA_L, dtype=float)
    res = ph.building.impact_improvement(
        bare, bare - delta_l, frequencies=ref.FORET2011_CARPET_FREQ
    )
    dlw = res.delta_lw
    return Outcome(
        expected=f"ΔLw = {ref.FORET2011_CARPET_ISO16251_DELTA_LW} dB (paper, ISO 16251-1)",
        computed=f"ΔLw = {dlw} dB",
        delta=f"{(dlw or 0) - ref.FORET2011_CARPET_ISO16251_DELTA_LW:+d} dB",
        passed=(dlw == ref.FORET2011_CARPET_ISO16251_DELTA_LW),
    )


@register(
    "Room & building acoustics",
    "ISO 10848-1:2006 Formula (14)",
    "Flanking Kij (simplified) matches closed form",
    basis=Basis.RECORD,
)
def _chk_iso10848_kij_simplified() -> Outcome:
    # No worked example in the standard; anchor on the closed form recomputed
    # independently here (delta is "exact" to keep the report byte-stable).
    res = ph.building.vibration_reduction_index(
        [ref.ISO10848_KIJ_DBAR],
        ref.ISO10848_KIJ_LIJ,
        ref.ISO10848_KIJ_AREA,
        ref.ISO10848_KIJ_AREA,
    )
    computed = float(res.k_ij[0])
    expected = ref.ISO10848_KIJ_DBAR + 10.0 * math.log10(
        ref.ISO10848_KIJ_LIJ / math.sqrt(ref.ISO10848_KIJ_AREA**2)
    )
    return Outcome(
        expected=f"Kij = {expected:.4f} dB",
        computed=f"Kij = {computed:.4f} dB",
        delta="exact",
        passed=abs(computed - expected) < 1e-9,
    )


@register(
    "Room & building acoustics",
    "ISO 10848-1:2006 Formula (12)",
    "Flanking equivalent absorption length aj at f_ref",
    basis=Basis.RECORD,
)
def _chk_iso10848_absorption_length() -> Outcome:
    a = ph.building.equivalent_absorption_length(
        ref.ISO10848_ABS_AREA,
        ref.ISO10848_ABS_TS,
        frequencies=[1000.0],
        speed_of_sound=ref.ISO10848_ABS_C0,
    )
    computed = float(a[0])
    # aj at f = f_ref (sqrt(f_ref/f) = 1): aj = 2.2·π²·S/(Ts·c0).
    expected = (
        2.2
        * math.pi**2
        * ref.ISO10848_ABS_AREA
        / (ref.ISO10848_ABS_TS * ref.ISO10848_ABS_C0)
    )
    return Outcome(
        expected=f"aj = {expected:.4f} m",
        computed=f"aj = {computed:.4f} m",
        delta="exact",
        passed=abs(computed - expected) < 1e-9,
    )


@register(
    "Room & building acoustics",
    "ISO 10848-1:2006 Clause 7.3.1",
    "Flanking total loss factor η = 2.2/(f·Ts)",
    basis=Basis.RECORD,
)
def _chk_iso10848_loss_factor() -> Outcome:
    eta = ph.building.total_loss_factor(
        frequencies=[1000.0], structural_reverberation_time=[0.5]
    )
    computed = float(eta[0])
    expected = 2.2 / (1000.0 * 0.5)
    return Outcome(
        expected=f"η = {expected:.4f}",
        computed=f"η = {computed:.4f}",
        delta="exact",
        passed=abs(computed - expected) < 1e-12,
    )


@register(
    "Room & building acoustics",
    "ISO 12354-1:2017 B.3 (key of Formula (B.2)) vs Hopkins Eq. 2.201 (6 mm glass)",
    "Flanking critical frequency (c0²/1.8·cL·h) vs plate coincidence "
    "(c0²/2π · sqrt(m''/B')) times (2π/√12)/1.8",
    basis=Basis.CLOSED_FORM,
)
def _chk_flanking_critical_frequency() -> Outcome:
    # The 1.8 of the key rounds 2π/√12 = 1.8138, so for a plate whose bending
    # stiffness and mass are mutually consistent the key's frequency is the
    # coincidence frequency times (2π/√12)/1.8 exactly: held to machine
    # rounding, which holds the library to the printed 1.8.
    e, rho, nu, h, c0 = 6.2e10, 2500.0, 0.24, 0.006, 343.0
    c_l = math.sqrt(e / (rho * (1.0 - nu**2)))
    fc_flank = ph.building.critical_frequency(c_l, h, speed_of_sound=c0)
    fc_coinc = ph.vibration.coincidence_frequency(
        rho * h,
        ph.vibration.plate_bending_stiffness(e, h, nu),
        speed_of_sound=c0,
    )
    exact_value = fc_coinc * (2.0 * math.pi / math.sqrt(12.0)) / 1.8
    return exact(exact_value, fc_flank, unit="Hz", places=1)


# --- Dynamic stiffness of resilient materials (EN 29052-1:1992) ---
@register(
    "Room & building acoustics",
    "EN 29052-1:1992 Formula 4",
    "Apparent dynamic stiffness s't = 4π²·m't·fr²  (m't=200 kg/m², fr=25 Hz)",
    basis=Basis.CLOSED_FORM,
)
def _chk_en29052_apparent() -> Outcome:
    computed = float(ph.materials.apparent_dynamic_stiffness(25.0, 200.0)) / 1e6
    expected = 4.0 * math.pi**2 * 200.0 * 25.0**2 / 1e6
    return exact(expected, computed, unit="MN/m³", places=6)


@register(
    "Room & building acoustics",
    "EN 29052-1:1992 clause 8.2 NOTE",
    "Enclosed-gas stiffness s'a·d = 111 MN·mm/m³ (p₀=0.1 MPa, ε=0.9)",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_en29052_enclosed_gas() -> Outcome:
    # NOTE: s'a = 111/d MN/m3 for d in mm; the closed form gives 100/0.9 = 111.11.
    sa_mn = float(ph.materials.enclosed_gas_stiffness(0.020, 0.9)) / 1e6  # d = 20 mm
    return numeric(111.0 / 20.0, sa_mn, 0.5 / 20.0, unit="MN/m³", places=5)


@register(
    "Room & building acoustics",
    "EN 29052-1:1992 Formula 2",
    "Floating-floor natural frequency f0 = (1/2π)√(s'/m')  (s'=10 MN/m³, m'=100 kg/m²)",
    basis=Basis.CLOSED_FORM,
)
def _chk_en29052_resonance() -> Outcome:
    computed = float(ph.materials.natural_frequency(10.0e6, 100.0))
    expected = math.sqrt(10.0e6 / 100.0) / (2.0 * math.pi)
    return exact(expected, computed, unit="Hz", places=5)


# --- Mechanical mobility (ISO 7626-1:2011) ---
# Closed-form SDOF resonator (consistent with the ISO 7626-1 Table 1 / 3.1.2
# FRF definitions): m=2 kg, k=8000 N/m, c=5 N.s/m; f0 = sqrt(k/m)/(2pi).
_MOB_M, _MOB_K, _MOB_C = 2.0, 8000.0, 5.0
_MOB_F0 = math.sqrt(_MOB_K / _MOB_M) / (2.0 * math.pi)


@register(
    "Room & building acoustics",
    "ISO 7626-1:2011 Table 1 / 3.1.2",
    "Closed-form SDOF driving-point mobility peak mag(Y(f0)) = 1/c  (c=5 N·s/m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_mobility_peak() -> Outcome:
    y0 = complex(ph.vibration.sdof_mobility(_MOB_F0, _MOB_M, _MOB_K, _MOB_C))
    return exact(1.0 / _MOB_C, abs(y0), unit="m/(N·s)", places=6)


@register(
    "Room & building acoustics",
    "ISO 7626-1:2011 Table 1 / 3.1.2",
    "Closed-form SDOF static receptance H(0) = 1/k  (k=8000 N/m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_static_receptance() -> Outcome:
    # Re H = (1/k)(1 - x)/((1 - x)^2 + y^2) with x = m w^2/k and y = c w/k,
    # which is (1/k)(1 + x - y^2 + ...): at 1e-6 Hz the terms in x and y^2,
    # 1e-14 and 1.5e-20 of 1/k, are kept, and the rest, of order x^2, is
    # far below machine rounding.
    omega = 2.0 * math.pi * 1e-6
    x, y = _MOB_M * omega**2 / _MOB_K, _MOB_C * omega / _MOB_K
    h = complex(ph.vibration.sdof_receptance(1e-6, _MOB_M, _MOB_K, _MOB_C))
    return exact((1.0 + x - y**2) / _MOB_K, h.real, unit="m/N", places=8)


@register(
    "Room & building acoustics",
    "ISO 7626-1:2011 Table 1",
    "FRF reciprocity: impedance × mobility = 1  (at 37 Hz)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_reciprocity() -> Outcome:
    y = complex(ph.vibration.sdof_mobility(37.0, _MOB_M, _MOB_K, _MOB_C))
    z = complex(
        ph.vibration.convert_frf(
            y, frequency=37.0, source="mobility", target="impedance"
        )
    )
    return exact(1.0, abs(z * y), expected_label="1 (= Z·Y)")


# --- Heavy and soft impact sources (ISO 16283-2 / JIS A 1418-2 / ISO 717-2) ---
#: ISO 717-2:2020 Table D.4 (printed p. 22): a field measurement in octave
#: bands, Li,Fmax at 63/125/250/500 Hz, rated LiA,Fmax = 55.350 66... = 55 dB.
_ISO717_2_D4_LEVELS = (65.3, 64.5, 58.0, 55.8)
#: ISO 717-2:2020 Table D.3 (printed p. 21): the A-weighting Aj of the octave
#: bands 63 Hz to 500 Hz, dB.
_ISO717_2_D3_OCTAVE_A = (-26.2, -16.2, -8.7, -3.2)


@register(
    "Room & building acoustics",
    "ISO 717-2:2020 Table D.4",
    "A-weighted maximum impact level LiA,Fmax of the Annex D worked example",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso717_2_annex_d_rating() -> Outcome:
    res = ph.building.a_weighted_max_impact_level(_ISO717_2_D4_LEVELS)
    # Formula (D.1) on the printed levels and weights; the table prints the
    # sum cut short and rates it 55 dB.
    expected = 10.0 * math.log10(
        sum(
            10.0 ** ((level + weight) / 10.0)
            for level, weight in zip(
                _ISO717_2_D4_LEVELS, _ISO717_2_D3_OCTAVE_A, strict=True
            )
        )
    )
    out = exact(
        expected,
        res.unrounded,
        unit="dB",
        places=10,
        expected_label="55.350 66... dB (rated 55 dB)",
    )
    return dataclasses.replace(out, passed=out.passed and res.rating == 55)


@register(
    "Room & building acoustics",
    "ISO 16283-2:2020 Table A.1 / JIS A 1418-2:2019 Table A.2",
    "Rubber-ball impact force exposure level LFE, five octave bands",
    basis=Basis.RECORD,
)
def _chk_iso16283_2_rubber_ball_spectrum() -> Outcome:
    # ISO 16283-2 Table A.1, ISO 10140-5 Table F.1 and JIS A 1418-2 Table A.2
    # print the same five values; the tolerance band is +/-1.0 / 1.5 / 1.5 /
    # 2.0 / 2.0 dB, and a source on the nominal must conform in every band.
    limits = ph.building.heavy_impact_source_limits("rubber_ball")
    freqs, lower, upper = limits.frequencies, limits.lower, limits.upper
    nominal = 0.5 * (lower + upper)
    check = ph.building.check_heavy_impact_source(nominal)
    printed = "39,0 / 31,0 / 23,0 / 17,0 / 12,5 dB re 1 N"
    return Outcome(
        expected=f"{printed} at 31.5 to 500 Hz",
        computed=" / ".join(f"{v:g}" for v in nominal) + " dB re 1 N",
        delta=f"max |dev| {float(np.max(np.abs(check.deviation))):.3f} dB",
        passed=bool(
            check.passes
            and np.allclose(freqs, ph.building.HEAVY_IMPACT_OCTAVE_BANDS_HZ)
            and np.allclose(upper - lower, [2.0, 3.0, 3.0, 4.0, 4.0])
        ),
    )


@register(
    "Room & building acoustics",
    "ISO 16283-2:2020 Formulae (4), (5), (6)",
    "Standardized maximum impact level reduces to 10 lg(V/V0) at T = T0",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso16283_2_standardization_identity() -> Outcome:
    # Li,Fmax = 70 dB in a 100 m3 room at the reference T0 = 0.5 s: the Fast
    # correction term is identically zero, leaving 10 lg(100/50) = 3.0103 dB.
    res = ph.building.standardized_max_impact_level([70.0], 100.0, 0.5)
    return exact(
        70.0 + 10.0 * math.log10(2.0),
        float(res.standardized[0]),
        unit="dB",
        places=6,
        expected_label="73.0103 dB (= 70 + 10 lg(100/50))",
    )


# --- Suspended-ceiling plenum flanking (ASTM E1414/E413, ISO 140-9, Vigran) ---
#: Acoustic Laboratories Australia report ALA 16-091-4 (2016), tested to
#: ASTM E1414/E1414M-11a: the printed one-third-octave Dn,c of a 28 mm plaster
#: acoustic tile, 125 Hz to 4 kHz, rated CAC 34 in the report.
_ALA_DNC = (
    14.4,
    18.6,
    21.7,
    24.1,
    23.4,
    30.3,
    33.7,
    35.2,
    41.6,
    44.2,
    42.1,
    36.8,
    35.7,
    36.0,
    36.9,
    37.9,
)
#: Intertek report J7488.04-113-11-R0 (2019), tested to ASTM E1414: printed
#: Dn,c of ceiling planks, rated CAC 25 with a sum of deficiencies of 24 dB.
_INTERTEK_DNC = (8, 13, 15, 15, 19, 23, 24, 21, 23, 26, 26, 27, 29, 32, 34, 36)


@register(
    "Room & building acoustics",
    "ASTM E413-22 clause 5 (ASTM E1414 CAC)",
    "Ceiling attenuation class of two accredited E1414 test reports",
    basis=Basis.RECORD,
)
def _chk_astm_e413_cac() -> Outcome:
    ala = ph.building.ceiling_attenuation_class(_ALA_DNC)
    intertek = ph.building.ceiling_attenuation_class(_INTERTEK_DNC)
    ok = (
        ala.rating == 34
        and intertek.rating == 25
        and abs(intertek.deficiency_sum - 24.0) < 1e-9
    )
    return Outcome(
        expected="CAC 34 (ALA 16-091-4); CAC 25, sum 24 dB (Intertek J7488.04)",
        computed=(
            f"CAC {ala.rating}; CAC {intertek.rating}, "
            f"sum {intertek.deficiency_sum:.1f} dB"
        ),
        delta="exact",
        passed=ok,
    )


@register(
    "Room & building acoustics",
    "ISO 140-9:1985 clause 3.3",
    "Normalized ceiling attenuation Dn,c = D - 10 lg(A/A0), A0 = 10 m2",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso140_9_normalization() -> Outcome:
    dnc = ph.building.normalized_ceiling_attenuation([90.0], [50.0], 5.0)
    return exact(40.0 + 10.0 * math.log10(2.0), float(dnc[0]), unit="dB")


@register(
    "Room & building acoustics",
    "Vigran (2008) Eqs. (9.18)-(9.20)",
    "Plenum model: Eq. (9.18) converges to Eq. (9.20) as the damping vanishes",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the attenuation the undamped limit neglects, 20 lg(e) a L for "
        "a = 1e-5 per metre over the 4.75 m ceiling"
    ),
    bound_es=(
        "la atenuación que desprecia el límite sin amortiguamiento, 20 lg(e) a L "
        "para a = 1e-5 por metro sobre el techo de 4.75 m"
    ),
)
def _chk_vigran_plenum_convergence() -> Outcome:
    # Vigran prints the geometry of his own example (LS = LR = 4.75 m,
    # h = 0.43 m, eps = 2) but no numeric output anywhere in Section 9.2.3, so
    # the check is structural rather than a transcribed value: the full
    # attenuated form of Eq. (9.18) has to reproduce its own small-attenuation
    # limit, Eq. (9.20). That fails outright on the printed reading of the
    # receiving-side coefficient (see docs/ERRATA.md).
    undamped = ph.building.plenum_flanking_reduction_index(
        [50.0], [100.0], ceiling_length=4.75, plenum_height_m=0.43
    )
    attenuation = 1e-5
    attenuated = ph.building.plenum_flanking_reduction_index(
        [50.0],
        [100.0],
        ceiling_length=4.75,
        plenum_height_m=0.43,
        attenuation_source_per_m=[attenuation],
        attenuation_receiving_per_m=[attenuation],
    )
    # The attenuation raises the index by 20 lg(e) a L to first order, 4.1e-4
    # dB, and the second-order term lowers it: the first-order term bounds
    # what the limit neglects.
    return bounded(
        float(undamped.reduction_index[0]),
        float(attenuated.reduction_index[0]),
        bound=20.0 / math.log(10.0) * attenuation * 4.75,
        unit="dB",
        places=4,
        expected_label="Eq. (9.20) value, reproduced by Eq. (9.18)",
    )


# --- Masonry cavity-wall ties (Hopkins 2007) ---
@register(
    "Room & building acoustics",
    "Hopkins (2007) Eq. 4.89 / Fig. 4.35",
    "Mass-spring-mass resonance of a masonry cavity wall without and with ties",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_hopkins_wall_tie_resonance() -> Outcome:
    # Fig. 4.35: two 140 kg/m2 leaves, empty 75 mm cavity, then 2.5 ties/m2 of
    # s_75mm = 2e6 N/m. The caption prints fmsm = 26 Hz and fmsm = 50 Hz.
    ties = ph.building.wall_tie_stiffness_per_area(2.5, 2.0e6)
    untied = ph.building.mass_spring_mass_resonance(140.0, 140.0, 0.075)
    tied = ph.building.mass_spring_mass_resonance(
        140.0, 140.0, 0.075, tie_stiffness_per_area=ties
    )
    worst = max(abs(untied - 26.0), abs(tied - 50.0))
    return numeric(
        0.0,
        worst,
        0.5,
        unit="Hz",
        places=3,
        expected_label="26 Hz (no ties) / 50 Hz (ties), each +/-0.5 Hz",
        computed_label=f"{untied:.2f} Hz / {tied:.2f} Hz",
        cells=2,
        printed=cell_print((26.0, 50.0)),
    )


@register(
    "Room & building acoustics",
    "Hopkins (2007) Table A4",
    "Dynamic stiffness of four wall ties (butterfly, double-triangle, twist)",
    basis=Basis.RECORD,
)
def _chk_hopkins_wall_tie_table() -> Outcome:
    printed: dict[
        Literal[
            "butterfly", "double_triangle", "vertical_twist", "vertical_twist_100mm"
        ],
        tuple[float, float],
    ] = {
        "butterfly": (0.050, 1.7e6),
        "double_triangle": (0.050, 16.1e6),
        "vertical_twist": (0.050, 94.0e6),
        "vertical_twist_100mm": (0.100, 43.4e6),
    }
    computed = {name: ph.building.wall_tie_stiffness(name) for name in printed}
    ok = all(
        abs(computed[n].cavity_width_m - x) < 1e-12
        and abs(computed[n].stiffness - k) < 1e-3
        for n, (x, k) in printed.items()
    )
    return Outcome(
        expected="1,7 / 16,1 / 94,0 MN/m at 50 mm; 43,4 MN/m at 100 mm",
        computed=" / ".join(f"{computed[n].stiffness / 1e6:g}" for n in printed)
        + " MN/m",
        delta="exact",
        passed=ok,
    )


# --- Dynamic transfer stiffness of resilient elements (ISO 10846) ---
@register(
    "Room & building acoustics",
    "ISO 10846-2:2008 3.17",
    "Transfer-stiffness level Lk = 20 lg(|k|/k0), k0 = 1 N/m  (|k| = 1 MN/m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_level() -> Outcome:
    lk = float(ph.vibration.transfer_stiffness_level(1.0e6))
    return exact(120.0, lk, unit="dB")


@register(
    "Room & building acoustics",
    "ISO 10846-3:2002 Formula (1)",
    "Indirect method k2,1 = -(2πf)²·m2·T  (f=500 Hz, m2=10 kg, T=0.01)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_indirect() -> Outcome:
    f, m2, t = 500.0, 10.0, 0.01
    expected = -((2.0 * math.pi * f) ** 2) * m2 * t
    computed = complex(
        ph.vibration.transfer_stiffness_indirect(
            frequency=f, transmissibility=t + 0j, blocking_mass=m2
        )
    ).real
    return exact(expected, computed, unit="N/m", places=1)


@register(
    "Room & building acoustics",
    "ISO 10846-1:2008 Table A.2",
    "FRF relation k = jω·Z at 250 Hz  (|k| recovered from impedance)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_stiffness_impedance() -> Outcome:
    f = 250.0
    w = 2.0 * math.pi * f
    k = 1.0e6 + 1j * 5.0e4
    z = complex(
        ph.vibration.convert_frf(
            k, frequency=f, source="dynamic_stiffness", target="impedance"
        )
    )
    return exact(abs(k), abs(1j * w * z), unit="N/m", places=1)


@register(
    "Room & building acoustics",
    "ISO 7626-2:2015 7.5.2",
    "Rigid-mass calibration: accelerance mag(A) = 1/m  (m=10 kg)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_2_rigid_mass_accelerance() -> Outcome:
    res = ph.vibration.verify_rigid_mass_calibration(
        [ref.ISO7626_2_CAL_ACCELERANCE],
        frequencies=[100.0],
        mass=ref.ISO7626_2_CAL_MASS_KG,
    )
    value = float(res.expected[0]) if res.passes else math.nan
    return exact(ref.ISO7626_2_CAL_ACCELERANCE, value, unit="1/kg", places=3)


@register(
    "Room & building acoustics",
    "ISO 7626-2:2015 7.5.2",
    "Rigid-mass calibration: mobility mag(Y) = 1/(2πf·m) at 100 Hz  (m=10 kg)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_2_rigid_mass_mobility() -> Outcome:
    res = ph.vibration.verify_rigid_mass_calibration(
        [ref.ISO7626_2_CAL_MOBILITY_100HZ],
        frequencies=[100.0],
        mass=ref.ISO7626_2_CAL_MASS_KG,
        quantity="mobility",
    )
    value = float(res.expected[0]) if res.passes else math.nan
    return exact(
        1.0 / (2.0 * math.pi * 100.0 * ref.ISO7626_2_CAL_MASS_KG),
        value,
        unit="m/(N·s)",
        places=12,
    )


@register(
    "Room & building acoustics",
    "ISO 7626-2:2015 Annex A",
    "Normalized random error ε = √((1−γ²)/(2nγ²)): γ²=0.8, n=75 → 4.08 % (< 5 %)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso7626_2_random_error() -> Outcome:
    eps = float(ph.vibration.random_error_percent(0.8, 75))
    return numeric(ref.ISO7626_2_RANDOM_ERROR_PCT, eps, 0.005, unit="%", places=2)


@register(
    "Room & building acoustics",
    "ISO 7626-1:2011 Table 1",
    "Rigid 1 kg mass at ω = 1000 rad/s: mobility 1e-3, compliance 1e-6 (decades)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_decade_identity() -> Outcome:
    f = ref.ISO7626_1_DECADE_FREQ_HZ
    y = abs(
        complex(
            ph.vibration.convert_frf(
                1.0, frequency=f, source="apparent_mass", target="mobility"
            )
        )
    )
    h = abs(
        complex(
            ph.vibration.convert_frf(
                1.0, frequency=f, source="apparent_mass", target="receptance"
            )
        )
    )
    ok = abs(h - ref.ISO7626_1_DECADE_COMPLIANCE) <= 1e-15
    return exact(
        ref.ISO7626_1_DECADE_MOBILITY, y if ok else math.nan, unit="m/(N·s)", places=4
    )


# --- Mobility by impact excitation (ISO 7626-5:2019) ---
# The part prints no worked example. Every row below is anchored in a closed
# form: a 2 kg resonator at 40 Hz struck by a Gaussian force pulse, whose
# response is the exact convolution of reference_data.sdof_gaussian_impact.


def _iso7626_5_sdof(zeta: float) -> tuple[float, float, float]:
    """Mass, stiffness and viscous damping of the reference resonator."""
    m = ref.ISO7626_5_MASS_KG
    k = m * (2.0 * math.pi * ref.ISO7626_5_NATURAL_FREQUENCY_HZ) ** 2
    return m, k, 2.0 * zeta * math.sqrt(k * m)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.6",
    "Averaged impact estimate of a 10 % resonator: mag(Y) at 40 Hz = closed form",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_averaged_estimate() -> Outcome:
    force, response = ref.sdof_gaussian_impact(0.1)
    forces = np.array([force * (1.0 + 0.25 * i) for i in range(3)])
    responses = np.array([response * (1.0 + 0.25 * i) for i in range(3)])
    res = ph.vibration.impact_mobility(forces, responses, ref.ISO7626_5_FS_HZ)
    index = int(np.argmin(np.abs(res.frequencies - 40.0)))
    m, k, c = _iso7626_5_sdof(0.1)
    expected = abs(complex(ph.vibration.sdof_mobility(40.0, m, k, c)))
    return numeric(
        expected, float(res.magnitude[index]), 1e-7, rel=True, unit="m/(N·s)", places=7
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.6",
    "Three noisy impacts: estimate = averaged cross-spectrum / averaged force auto-spectrum",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_averaging_definition() -> Outcome:
    force, response = ref.sdof_gaussian_impact(0.1)
    scales = np.array([1.0, 1.25, 1.5])[:, np.newaxis]
    rng = np.random.default_rng(7626)
    noise = (
        0.05 * float(np.max(np.abs(response))) * rng.standard_normal((3, force.size))
    )
    forces = scales * force
    responses = scales * response + noise
    res = ph.vibration.impact_mobility(forces, responses, ref.ISO7626_5_FS_HZ)
    # 8.6 in its own words, from the raw transforms: the averaged
    # cross-spectrum of response and force over the averaged force
    # auto-spectrum, an accelerance, divided by j*omega for the mobility.
    f_spec = np.fft.rfft(forces, axis=-1)
    x_spec = np.fft.rfft(responses, axis=-1)
    freqs = np.fft.rfftfreq(force.size, d=1.0 / ref.ISO7626_5_FS_HZ)
    k = int(np.argmin(np.abs(freqs - 40.0)))
    accelerance = np.sum(x_spec[:, k] * np.conj(f_spec[:, k])) / np.sum(
        np.abs(f_spec[:, k]) ** 2
    )
    expected = abs(complex(accelerance / (2j * math.pi * freqs[k])))
    index = int(np.argmin(np.abs(res.frequencies - 40.0)))
    return exact(expected, float(res.magnitude[index]), unit="m/(N·s)", places=7)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 Annex A Formula (A.2)",
    "Exponential window on force and response: windowed accelerance = A(s + a)",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_pole_shift() -> Outcome:
    zeta, rate = 0.005, 20.0
    force, response = ref.sdof_gaussian_impact(zeta)
    res = ph.vibration.impact_mobility(
        force, response, ref.ISO7626_5_FS_HZ, exponential_decay_rate_per_s=rate
    )
    band = res.frequencies <= 500.0
    s = 2j * np.pi * res.frequencies[band] + rate
    omega_n = 2.0 * math.pi * ref.ISO7626_5_NATURAL_FREQUENCY_HZ
    shifted = s**2 / (
        ref.ISO7626_5_MASS_KG * (s**2 + 2.0 * zeta * omega_n * s + omega_n**2)
    )
    deviation = float(np.max(np.abs(res.to("accelerance")[band] / shifted - 1.0)))
    return numeric(
        0.0,
        deviation,
        1e-7,
        expected_label="0 (A(s + a) below 500 Hz)",
        computed_label=f"max relative deviation {deviation:.1e}",
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 Annex A Formula (A.3)",
    "Damping of a 0.5 % resonator after a 5 1/s window, corrected by (A.3) as printed",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_formula_a3() -> Outcome:
    zeta, rate = 0.005, 5.0
    force, response = ref.sdof_gaussian_impact(zeta, samples=4 * ref.ISO7626_5_SAMPLES)
    res = ph.vibration.impact_mobility(
        force, response, ref.ISO7626_5_FS_HZ, exponential_decay_rate_per_s=rate
    )
    correction = res.fit_mode((30.0, 50.0)).correction
    # The window moves the pole from -sigma + j*omega_d to -(sigma + a) +
    # j*omega_d, so the apparent damping ratio is (sigma + a)/|pole|, and
    # (A.3) as printed subtracts a/omega_d from it. That leaves (A.3)'s own
    # first-order residual, -(zeta_hat**3 - zeta**3)/2 = -7.6e-6, in the
    # expected value; the tolerance holds only the 2e-6 the truncation of a
    # 1 s record adds, so the exact pole shift would fail the row.
    omega_n = 2.0 * math.pi * ref.ISO7626_5_NATURAL_FREQUENCY_HZ
    sigma, omega_d = zeta * omega_n, omega_n * math.sqrt(1.0 - zeta**2)
    apparent = (sigma + rate) / math.hypot(sigma + rate, omega_d)
    return numeric(
        apparent - rate / omega_d, float(correction.damping_ratio[0]), 1e-12, places=7
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 Annex A",
    "Damping back from a 20 1/s window, the pole moved back by a: 0.5 %",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_exact_damping() -> Outcome:
    force, response = ref.sdof_gaussian_impact(0.005)
    res = ph.vibration.impact_mobility(
        force, response, ref.ISO7626_5_FS_HZ, exponential_decay_rate_per_s=20.0
    )
    correction = res.fit_mode((30.0, 50.0)).correction
    return numeric(
        0.005, float(correction.exact_damping_ratio[0]), 1e-6, rel=True, places=7
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 Annex A",
    "Corrected mobility peak of a 0.5 % resonator after a 20 1/s window = 1/c",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_corrected_peak() -> Outcome:
    zeta = 0.005
    force, response = ref.sdof_gaussian_impact(zeta, quantity="velocity")
    res = ph.vibration.impact_mobility(
        force,
        response,
        ref.ISO7626_5_FS_HZ,
        response_quantity="velocity",
        exponential_decay_rate_per_s=20.0,
    )
    _, _, c = _iso7626_5_sdof(zeta)
    f0 = ref.ISO7626_5_NATURAL_FREQUENCY_HZ
    peak = abs(complex(res.fit_mode((30.0, 50.0)).corrected_mobility(f0)))
    return numeric(1.0 / c, peak, 1e-5, rel=True, unit="m/(N·s)", places=5)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 6.4 (Figure 5)",
    "Two equal impacts 62.5 ms apart: notches every 1/τ = 16 Hz, zero at 8, 24, 40 Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_double_hit_notches() -> Outcome:
    force, _ = ref.sdof_gaussian_impact(0.1)
    shift = 256
    double = force + np.roll(force, shift)
    fs = ref.ISO7626_5_FS_HZ
    esd = ph.vibration.energy_spectral_density(double, fs).density
    single = ph.vibration.energy_spectral_density(force, fs).density
    notches = (2 * np.arange(3) + 1) * (ref.ISO7626_5_SAMPLES // (2 * shift))
    zeros = bool(np.all(esd[notches] <= 1e-20 * single[notches]))
    check = ph.vibration.check_double_hit(double, fs)
    spacing = check.notch_spacing_hz if (zeros and not check.passes) else None
    return exact(
        fs / shift, math.nan if spacing is None else spacing, unit="Hz", places=3
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 6.4",
    "Second impact 0.6 of the first: ripple 20 lg(1.6/0.4) = 12.04 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_double_hit_ripple() -> Outcome:
    force, _ = ref.sdof_gaussian_impact(0.1)
    check = ph.vibration.check_double_hit(
        force + 0.6 * np.roll(force, 245), ref.ISO7626_5_FS_HZ
    )
    return exact(20.0 * math.log10(1.6 / 0.4), check.ripple_db, unit="dB", places=3)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 7.2 (ISO 7626-2:2015 7.5.2)",
    "Rigid 3 kg block through both windows: accelerance 1/m = 0.3333 1/kg",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_rigid_block() -> Outcome:
    force, _ = ref.sdof_gaussian_impact(0.1)
    block_kg = 3.0
    res = ph.vibration.impact_mobility(
        force,
        force / block_kg,
        ref.ISO7626_5_FS_HZ,
        exponential_decay_rate_per_s=10.0,
        force_window_s=0.02,
    )
    band = res.frequencies <= 500.0
    accelerance = np.abs(res.to("accelerance")[band])
    check = ph.vibration.verify_rigid_mass_calibration(
        accelerance, frequencies=res.frequencies[band], mass=block_kg
    )
    worst = float(accelerance[int(np.argmax(np.abs(accelerance - 1.0 / block_kg)))])
    return exact(
        1.0 / block_kg, worst if check.passes else math.nan, unit="1/kg", places=4
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.5.2 (Figure 10)",
    "Exponential window that decays to 5 % at the end of the record",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_window_end_value() -> Outcome:
    n, fs = ref.ISO7626_5_SAMPLES, ref.ISO7626_5_FS_HZ
    rate = ph.vibration.exponential_decay_rate(
        n, fs, final_value=ref.ISO7626_5_FIGURE10_FINAL_VALUE
    )
    window = ph.vibration.exponential_window(n, fs, decay_rate_per_s=rate)
    return exact(ref.ISO7626_5_FIGURE10_FINAL_VALUE, float(window[-1]), places=4)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.3, 8.5.2",
    "Response decaying to 1 % at the end reads 10 % at the midpoint",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_midpoint_check() -> Outcome:
    n, fs = ref.ISO7626_5_SAMPLES, ref.ISO7626_5_FS_HZ
    t = np.arange(n) / fs
    record = np.exp(-math.log(1.0 / ref.ISO7626_5_RESPONSE_END_RATIO) * t) * np.cos(
        2.0 * math.pi * 200.0 * t
    )
    check = ph.vibration.check_response_decay(record, fs, segment_s=0.01)
    return exact(ref.ISO7626_5_RESPONSE_MIDPOINT_RATIO, check.midpoint_ratio, places=4)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.3, 8.5.2",
    "Response whose envelope ends at 1 %: level at the last sample = 1 %, passes",
    basis=Basis.SIMULATION,
)
def _chk_iso7626_5_end_of_record() -> Outcome:
    n, fs = ref.ISO7626_5_SAMPLES, ref.ISO7626_5_FS_HZ
    t = np.arange(n) / fs
    end = ref.ISO7626_5_RESPONSE_END_RATIO
    record = np.exp(math.log(end) * t / t[-1]) * np.cos(2.0 * math.pi * 200.0 * t)
    check = ph.vibration.check_response_decay(record, fs)
    # A segment peak is read off samples of a 200 Hz carrier: up to
    # 1 - cos(pi f/fs) below the envelope, and up to half a carrier period
    # after the segment start, 1 - exp(-rate/2f) lower again. end_ratio
    # carries the last segment peak to the end with weight 1 + k against the
    # midpoint one, k = (segment - 1)/span.
    segment = round(n / 10)
    k = (segment - 1) / (n - segment - n // 2)
    rate = -math.log(end) / t[-1]
    bound = (1.0 + k) * (
        (1.0 - math.cos(math.pi * 200.0 / fs)) + (1.0 - math.exp(-rate / 400.0))
    )
    return numeric(
        end, check.end_ratio if check.passes else math.nan, bound, rel=True, places=4
    )


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 3.3, 3.4",
    "Force ESD of a 0.5 ms Gaussian: fall across 1 Hz to 500 Hz in closed form",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_force_spectrum_drop() -> Outcome:
    force, _ = ref.sdof_gaussian_impact(0.1)
    check = ph.vibration.check_force_spectrum(
        force, ref.ISO7626_5_FS_HZ, frequency_range_hz=(1.0, 500.0), max_drop_db=20.0
    )
    sigma = ref.ISO7626_5_PULSE_SIGMA_S
    expected = 10.0 * (2.0 * math.pi * sigma) ** 2 * (500.0**2 - 1.0) / math.log(10.0)
    return exact(expected, check.drop_db, unit="dB", places=4)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 9.1",
    "Noise-free records: coherence 1 over the range; five records pass",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7626_5_coherence() -> Outcome:
    force, response = ref.sdof_gaussian_impact(0.1)
    records = ref.ISO7626_5_COHERENCE_RECORDS
    res = ph.vibration.impact_mobility(
        np.tile(force, (records, 1)),
        np.tile(response, (records, 1)),
        ref.ISO7626_5_FS_HZ,
    )
    check = ph.vibration.check_coherence(res, frequency_range_hz=(1.0, 500.0))
    lowest = float(np.min(check.coherence)) if check.passes else math.nan
    return exact(1.0, lowest, places=6)


@register(
    "Room & building acoustics",
    "ISO 7626-5:2019 8.1, 8.3, 8.5.2, 9.1",
    "The printed limits: channel match, response decay and coherence",
    basis=Basis.RECORD,
)
def _chk_iso7626_5_printed_limits() -> Outcome:
    expected = {
        "channel magnitude": ref.ISO7626_5_CHANNEL_MAGNITUDE,
        "channel phase deg": ref.ISO7626_5_CHANNEL_PHASE_DEG,
        "end of record": ref.ISO7626_5_RESPONSE_END_RATIO,
        "midpoint": ref.ISO7626_5_RESPONSE_MIDPOINT_RATIO,
        "windowed end": ref.ISO7626_5_WINDOWED_END_RATIO,
        "high coherence": ref.ISO7626_5_HIGH_COHERENCE,
        "coherence records": float(ref.ISO7626_5_COHERENCE_RECORDS),
    }
    computed = {
        "channel magnitude": ph.vibration.CHANNEL_MAGNITUDE_TOLERANCE,
        "channel phase deg": ph.vibration.CHANNEL_PHASE_TOLERANCE_DEG,
        "end of record": ph.vibration.RESPONSE_END_RATIO,
        "midpoint": ph.vibration.RESPONSE_MIDPOINT_RATIO,
        "windowed end": ph.vibration.WINDOWED_RESPONSE_END_RATIO,
        "high coherence": ph.vibration.HIGH_COHERENCE,
        "coherence records": float(ph.vibration.COHERENCE_RECORDS),
    }
    return record(expected, computed)


@register(
    "Room & building acoustics",
    "ISO 10846-3:2002 6.1 Inequality (2)",
    "Indirect-method validity limit mag(T) = 0.1 ↔ ΔL1,2 = 20 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_3_validity_threshold() -> Outcome:
    delta_l = 20.0 * math.log10(1.0 / ph.vibration.TRANSMISSIBILITY_LIMIT)
    return exact(ref.ISO10846_3_LIMIT_DELTA_L_DB, delta_l, unit="dB", places=1)


@register(
    "Room & building acoustics",
    "ISO 10846-3:2002 6.1",
    "Model bias at the validity limit: k_ind/k = 1.1 (0.83 dB ≤ 1 dB, 10 % ≤ 12 %)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_3_validity_bias() -> Outcome:
    # Undamped mass-spring model at omega^2 m = 11 k, i.e. T = -0.1 exactly.
    k, m = 1.0e6, 1.0
    f = math.sqrt(11.0 * k / m) / (2.0 * math.pi)
    t = complex(ph.vibration.base_transmissibility(f, m, k))
    k_ind = abs(
        complex(
            ph.vibration.transfer_stiffness_indirect(
                frequency=f, transmissibility=t, blocking_mass=m
            )
        )
    )
    ratio = k_ind / k
    bias_ok = (
        20.0 * math.log10(ratio) <= ref.ISO10846_3_ACCURACY_DB
        and ratio - 1.0 <= ref.ISO10846_3_ACCURACY_FRACTION
    )
    return exact(
        ref.ISO10846_3_LIMIT_BIAS_RATIO, ratio if bias_ok else math.nan, places=4
    )


@register(
    "Room & building acoustics",
    "ISO 10846-1:2008 Equation (6)",
    "Delivered/blocking force F2/F2,b = 1/1.1 at mag(k2,2/kt) = 0.1 (within 10 %)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_1_blocking_force() -> Outcome:
    value = abs(complex(ph.vibration.blocking_force_ratio(1.0e5, 1.0e6)))
    return exact(ref.ISO10846_1_EQ6_FORCE_RATIO, value, places=4)


@register(
    "Room & building acoustics",
    "ISO 10846-2:2008 7.7 / -3:2002 7.6",
    "Linearity: ΔLk ≤ 1.5 dB for input spectra 10 dB apart (linear element: 0)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_linearity() -> Outcome:
    k, u_a = 1.0e6 + 3.0e4j, 1.0e-6 + 0j
    u_b = u_a * 10.0 ** (-ref.ISO10846_LINEARITY_STEP_DB / 20.0)
    lk_a = float(
        ph.vibration.transfer_stiffness_level(
            ph.vibration.transfer_stiffness_direct(k * u_a, u_a)
        )
    )
    lk_b = float(
        ph.vibration.transfer_stiffness_level(
            ph.vibration.transfer_stiffness_direct(k * u_b, u_b)
        )
    )
    # A linear element gives the same level at both drives exactly, so the
    # difference is held to machine rounding; the 1.5 dB of 7.7 c) is
    # the criterion a measured element is judged by, not a limit on this
    # closed form.
    return exact(
        0.0,
        abs(lk_a - lk_b),
        scale=LEVEL_SCALE,
        unit="dB",
        places=3,
        expected_label=f"ΔLk = 0 dB; 7.7 c) of -2 and 7.6 c) of -3 accept "
        f"up to {ref.ISO10846_LINEARITY_TOL_DB:g} dB",
    )


# --- ISO 10846-4 and -5: no worked example, closed forms (see reference_data) ---
#: A 1 MN/m element seen by the 0.2 Hz lines of ISO 10846-5 7.5, from 1 Hz up.
_ISO10846_5_SWEEP_HZ = np.arange(1.0, 400.0, 0.2)
_ISO10846_5_OMEGA = 2.0 * math.pi * _ISO10846_5_SWEEP_HZ
_ISO10846_K = 1.0e6
_ISO10846_5_PLATE_KG = 2.0


def _iso10846_5_driven(
    stiffness: ArrayLike,
) -> ph.vibration.DrivingPointStiffnessResult:
    """k1,1 of a 1 µm input displacement into ``stiffness`` (Formula (3))."""
    u1 = 1.0e-6
    force = np.asarray(stiffness, dtype=np.complex128) * u1
    accel = -(_ISO10846_5_OMEGA**2) * u1 * np.ones(_ISO10846_5_SWEEP_HZ.size)
    return ph.vibration.driving_point_stiffness(
        frequencies=_ISO10846_5_SWEEP_HZ,
        input_force_n=force,
        input_acceleration_m_s2=accel,
    )


def _iso10846_5_mass_loaded() -> ph.vibration.DrivingPointStiffnessResult:
    """A massless spring under a 2 kg force distribution plate: k1,1 = k - w^2 m_p."""
    return _iso10846_5_driven(_ISO10846_K - _ISO10846_5_OMEGA**2 * _ISO10846_5_PLATE_KG)


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 Formula (11) / ISO 10846-5:2008 Formula (6)",
    "A band of five identical lines averages to that line (closed form, 1 MN/m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_band_average_identity() -> Outcome:
    f = np.array([900.0, 950.0, 1000.0, 1050.0, 1100.0])
    bands = ph.vibration.band_averaged_stiffness(
        frequencies=f, stiffness=np.full(f.size, _ISO10846_K + 0j)
    )
    return exact(_ISO10846_K, float(bands.stiffness[0]), unit="N/m", places=1)


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 Formula (11)",
    "Squared-magnitude average of |k| = 1 to 5 MN/m is √11 MN/m (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_band_average_rms() -> Outcome:
    f = np.array([900.0, 950.0, 1000.0, 1050.0, 1100.0])
    k = 1.0e6 * np.array([1.0, 2.0j, -3.0, 4.0, 5.0]) * np.exp(0.3j)
    bands = ph.vibration.band_averaged_stiffness(frequencies=f, stiffness=k)
    return exact(
        math.sqrt(11.0) * 1.0e6, float(bands.stiffness[0]), unit="N/m", places=1
    )


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 8.3 / ISO 10846-5:2008 8.2",
    "A band of four lines has no band value: n ≥ 5 frequencies",
    basis=Basis.RECORD,
)
def _chk_iso10846_band_minimum_lines() -> Outcome:
    f = np.array([900.0, 950.0, 1000.0, 1050.0])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ph.vibration.TransferStiffnessWarning)
        bands = ph.vibration.band_averaged_stiffness(
            frequencies=f, stiffness=np.full(f.size, _ISO10846_K)
        )
    undetermined = int(not bool(bands.determined[0]))
    ok = ph.vibration.MIN_FREQUENCIES_PER_BAND == ref.ISO10846_MIN_FREQUENCIES_PER_BAND
    return count(
        undetermined if ok else 0,
        1,
        subject="band of four lines left undetermined",
    )


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 Formula (3)",
    "A massless spring gives a flat k1,1 = k from 1 Hz to 400 Hz, f_UL never reached",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_5_massless_spring() -> Outcome:
    res = _iso10846_5_driven(np.full(_ISO10846_5_SWEEP_HZ.size, _ISO10846_K + 0j))
    deviation = float(np.max(np.abs(res.magnitude - _ISO10846_K)))
    reached = res.upper_limiting_frequency_hz is not None
    return exact(
        0.0,
        math.inf if reached else deviation,
        scale=1000000.0,
        unit="N/m",
        places=6,
        expected_label="0 N/m (flat |k|, no f_UL)",
    )


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 6.2",
    "f_UL of a 1 MN/m spring under a 2 kg plate: 2 dB below the 1 Hz to 20 Hz value (closed form)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the chord between the two sweep lines the crossing falls between, "
        "(du^2/8) max|M''| over the least slope, times f"
    ),
    bound_es=(
        "la cuerda entre las dos líneas del barrido entre las que cae el cruce, "
        "(du^2/8) max|M''| entre la menor pendiente, por f"
    ),
)
def _chk_iso10846_5_upper_limiting_frequency() -> Outcome:
    res = _iso10846_5_mass_loaded()
    lines = (_ISO10846_5_SWEEP_HZ >= 1.0) & (_ISO10846_5_SWEEP_HZ <= 20.0)
    k11 = _ISO10846_K - _ISO10846_5_OMEGA[lines] ** 2 * _ISO10846_5_PLATE_KG
    low = 10.0 * math.log10(float(np.mean(k11**2)))
    target = 10.0 ** ((low - ref.ISO10846_5_DRIVING_POINT_TOL_DB) / 20.0)
    expected = math.sqrt((_ISO10846_K - target) / _ISO10846_5_PLATE_KG) / (
        2.0 * math.pi
    )
    f_ul = res.upper_limiting_frequency_hz
    return bounded(
        expected,
        math.nan if f_ul is None else f_ul,
        bound=_chord_bound(
            lambda f: (
                20.0
                * np.log10(
                    np.abs(_ISO10846_K - (2.0 * np.pi * f) ** 2 * _ISO10846_5_PLATE_KG)
                )
            ),
            _ISO10846_5_SWEEP_HZ,
            expected,
        ),
        unit="Hz",
        places=6,
    )


def _chord_bound(
    level: Callable[[np.ndarray], np.ndarray], grid: ArrayLike, crossing: float
) -> float:
    """Worst error in Hz of a crossing read off a chord between two grid lines.

    The library finds where a level crosses its threshold on a grid of
    frequencies and interpolates linearly in ln f between the two lines around
    it. A chord of a smooth curve is off it by at most (du^2/8) max|M''| over
    the interval, du its width in ln f; divided by the least slope there,
    that is the error in ln f of the crossing, and times f the error in Hz.

    :param level: The level against its threshold, as a function of f in Hz.
    :param grid: The frequencies the library reads the level at.
    :param crossing: The exact crossing, in Hz.
    :return: The bound, in Hz.
    """
    lines = np.asarray(grid, dtype=float)
    i = int(np.searchsorted(lines, crossing))
    u = np.linspace(math.log(lines[i - 1]), math.log(lines[i]), 2001)
    m = level(np.exp(u))
    d1 = np.gradient(m, u)
    d2 = np.gradient(d1, u)
    du = math.log(lines[i] / lines[i - 1])
    return float(du**2 / 8.0 * np.max(np.abs(d2)) / np.min(np.abs(d1)) * crossing)


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 Formula (7)",
    "Every band of k1,1 at or below f_UL is within 2 dB of k2,1 (2 kg plate on 1 MN/m)",
    basis=Basis.CLAUSE,
)
def _chk_iso10846_5_formula_7() -> Outcome:
    res = _iso10846_5_mass_loaded()
    bands = res.band_average()
    levels = bands.levels[bands.determined]
    worst = float(np.max(np.abs(levels - 20.0 * math.log10(_ISO10846_K))))
    return numeric(
        0.0,
        worst,
        ref.ISO10846_5_DRIVING_POINT_TOL_DB,
        unit="dB",
        places=3,
        expected_label="within 2 dB (8.3)",
    )


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 Inequality (3)",
    "Output mass limit 0.06·|F2|/|a2|: LF2 = 120 dB, La2 = 100 dB gives 0.6 kg",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_4_output_mass_limit() -> Outcome:
    check = ph.vibration.check_output_mass(
        frequencies=[100.0],
        output_mass_kg=0.0,
        output_force_level=[120.0],
        output_acceleration_level=[100.0],
    )
    expected = ref.ISO10846_4_OUTPUT_MASS_FACTOR * 10.0 ** ((120.0 - 100.0) / 20.0)
    return exact(expected, float(check.mass_limit_kg[0]), unit="kg", places=3)


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 6.2 NOTE 1",
    "m0 on the Inequality (3) bound: worst-case force-level bias -20 lg 0.94 = 0.537 dB, "
    "the 0.5 dB NOTE 1 prints to one decimal (1 dp print)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso10846_4_output_mass_bias() -> Outcome:
    # NOTE 1 states the bias to one decimal, so the printed 0.5 dB is held
    # with the half unit of that decimal: the exact worst case, with the
    # inertia force opposing the measured one, is -20 lg(1 - 0.06) = 0.537 dB.
    limit = ref.ISO10846_4_OUTPUT_MASS_FACTOR * 10.0
    check = ph.vibration.check_output_mass(
        frequencies=[100.0],
        output_mass_kg=limit,
        output_force_level=[120.0],
        output_acceleration_level=[100.0],
    )
    bias = float(check.bias_bound_db[0])
    return numeric(
        ref.ISO10846_4_NOTE1_BIAS_DB,
        bias,
        0.05,
        unit="dB",
        places=3,
        expected_label="0.5 dB (1 dp print, +/-0.05 dB)",
    )


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 Formula (6)",
    "A rigid 25 kg block: m2,eff = |2F2/(a'1 + a''1)| = m2 at every frequency",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_4_rigid_block() -> Outcome:
    f = np.geomspace(10.0, 5000.0, 50)
    force = np.full(f.size, 10.0 + 0j)
    a = force / 25.0
    em = ph.vibration.effective_blocking_mass(
        frequencies=f,
        force_n=force,
        first_acceleration_m_s2=a,
        second_acceleration_m_s2=a,
        blocking_mass=25.0,
    )
    worst = float(np.max(np.abs(em.effective_mass_kg - 25.0)))
    return exact(0.0, worst, scale=1.0, unit="kg", places=6)


@register(
    "Room & building acoustics",
    "ISO 10846-4:2003 Inequality (5) / ISO 10846-3:2002 Inequality (3)",
    "f3 of m2,eff = m2(1 + (f/3 kHz)²): the 1 dB crossing, 3000·√(10^(1/20) - 1) Hz",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the chord between the two sweep lines the crossing falls between, "
        "(du^2/8) max|M''| over the least slope, times f"
    ),
    bound_es=(
        "la cuerda entre las dos líneas del barrido entre las que cae el cruce, "
        "(du^2/8) max|M''| entre la menor pendiente, por f"
    ),
)
def _chk_iso10846_4_f3() -> Outcome:
    fc, m2 = 3000.0, 20.0
    f = np.geomspace(40.0, 5000.0, 4000)
    ones = np.ones(f.size, dtype=complex)
    m_eff = m2 * (1.0 + (f / fc) ** 2)
    em = ph.vibration.effective_blocking_mass(
        frequencies=f,
        force_n=m_eff * ones,
        first_acceleration_m_s2=ones,
        second_acceleration_m_s2=ones,
        blocking_mass=m2,
    )
    expected = fc * math.sqrt(
        10.0 ** (ref.ISO10846_4_EFFECTIVE_MASS_TOL_DB / 20.0) - 1.0
    )
    f3 = em.upper_frequency_limit_hz
    bound = _chord_bound(
        lambda x: 1.0 - 20.0 * np.log10(1.0 + (x / fc) ** 2), f, expected
    )
    return bounded(
        expected, math.nan if f3 is None else f3, bound=bound, unit="Hz", places=6
    )


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 Inequalities (1) and (2)",
    "20 dB and 15 dB hold at equality and fail 0.1 dB below",
    basis=Basis.RECORD,
)
def _chk_iso10846_5_inequalities() -> Outcome:
    f = [100.0, 200.0]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", ph.vibration.TransferStiffnessWarning)
        blocked = ph.vibration.check_blocked_output(
            frequencies=f,
            input_acceleration_level=[100.0, 100.0],
            output_acceleration_level=[
                100.0 - ref.ISO10846_5_BLOCKED_OUTPUT_DB,
                80.1,
            ],
        )
        unwanted = ph.vibration.check_unwanted_input(
            frequencies=f,
            excitation_level=[100.0, 100.0],
            unwanted_level=[100.0 - ref.ISO10846_5_UNWANTED_INPUT_DB, 85.1],
        )
    verdicts = [*blocked.holds.tolist(), *unwanted.holds.tolist()]
    right = sum(
        v == e for v, e in zip(verdicts, [True, False, True, False], strict=True)
    )
    return count(right, 4, subject="verdicts at and below the limits")


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 Formulas (B.2) and (B.3)",
    "Budget from the B.3 expressions: u = 1.394 dB, U = 2u = 2.789 dB (no repeatability spread)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_5_budget() -> Outcome:
    budget = ph.vibration.driving_point_uncertainty(120.0, repeatability_range_db=0.0)
    terms = [
        0.3,
        0.5,
        1.0 / (2.0 * math.sqrt(3.0)),
        2.0 / math.sqrt(3.0),
        1.5 / (2.0 * math.sqrt(3.0)),
    ]
    expected = ref.ISO10846_5_COVERAGE_FACTOR * math.sqrt(sum(t * t for t in terms))
    return exact(expected, budget.expanded_uncertainty_db, unit="dB", places=4)


@register(
    "Room & building acoustics",
    "ISO 10846-5:2008 Table B.1",
    "The Table B.1 inputs (B.3 expressions rounded up to one decimal) give u = √2.12 = 1.456 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso10846_5_table_b1() -> Outcome:
    signal, ins, rig, dps, lin = ref.ISO10846_5_TABLE_B1_U_DB
    budget = ph.vibration.driving_point_uncertainty(
        120.0,
        repeatability_range_db=0.0,
        signal_uncertainty_db=signal,
        instrumentation_uncertainty_db=ins,
        test_rig_uncertainty_db=rig,
        discrepancy_uncertainty_db=dps,
        linearity_uncertainty_db=lin,
    )
    expected = math.sqrt(sum(u * u for u in ref.ISO10846_5_TABLE_B1_U_DB))
    return exact(expected, budget.combined_uncertainty_db, unit="dB", places=4)


# --- Sound power from surface vibration (ISO/TS 7849-1/-2) ---
@register(
    "Room & building acoustics",
    "ISO/TS 7849-1:2009 Formula (8)",
    "Calibration L_v from â = 9.81 m/s² at 100 Hz  (standard's EXAMPLE)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso7849_calibration() -> Outcome:
    lv = float(ph.emission.velocity_level_from_acceleration(9.81, frequency=100.0))
    return numeric(106.9, lv, 0.05, unit="dB", places=1)


@register(
    "Room & building acoustics",
    "ISO/TS 7849-2:2009 Formula (15)",
    "L_W from L_v via measured radiation factor = 10 lg(P/P0)  (round-trip)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7849_power_round_trip() -> Outcome:
    p, s, v2 = 3.0e-4, 2.0, (1.0e-3) ** 2
    eps = float(ph.emission.radiation_factor(p, s, v2))
    lv = float(ph.emission.velocity_level(math.sqrt(v2)))
    lw = float(ph.emission.radiated_sound_power_level(lv, s, radiation_factor=eps))
    return exact(10.0 * math.log10(p / 1e-12), lw, unit="dB", places=3)


@register(
    "Room & building acoustics",
    "ISO/TS 7849-1:2009 Formula (12)",
    "Impedance term: L_W − L_v = 10 lg(411/400) at ε = 1, S = S0",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso7849_impedance_term() -> Outcome:
    lw = float(ph.emission.radiated_sound_power_level(80.0, 1.0))
    return exact(10.0 * math.log10(411.0 / 400.0), lw - 80.0, scale=80.0, unit="dB")


# --- Structure-borne sound power of building equipment (EN 15657) ---
@register(
    "Room & building acoustics",
    "UNE-EN 15657:2018 Formula (14)",
    "Reception-plate L_Ws = resonant-plate power P = ωη(mS)⟨v²⟩  (round-trip)",
    basis=Basis.CLOSED_FORM,
)
def _chk_en15657_power_balance() -> Outcome:
    lv, f, m, s, eta = 82.0, 800.0, 15.0, 1.5, 0.02
    lw = float(
        ph.building.structure_borne_power_level(
            lv, frequency=f, mass_per_area=m, area=s, loss_factor=eta
        )
    )
    v2 = (1e-9) ** 2 * 10.0 ** (0.1 * lv)
    p = 2.0 * math.pi * f * eta * (m * s) * v2
    return exact(10.0 * math.log10(p / 1e-12), lw, unit="dB", places=3)


@register(
    "Room & building acoustics",
    "UNE-EN 15657:2018 Formula (13)",
    "Plate loss factor η = 2.2/(f·Ts) at 1 kHz, Ts = 0.3 s",
    basis=Basis.CLOSED_FORM,
)
def _chk_en15657_loss_factor() -> Outcome:
    eta = float(
        ph.building.plate_loss_factor(frequency=[1000.0], reverberation_time=0.3)[0]
    )
    return exact(2.2 / (1000.0 * 0.3), eta)


@register(
    "Room & building acoustics",
    "UNE-EN 15657:2018 Formulae (15)/(17) + EN 12354-5 Annex I.3",
    "Source conversion chain reproduces Table I.8 (wall, installed)",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_en15657_conversion_chain() -> Outcome:
    # Measured plate power (Y_plate = 5.34e-6) -> blocked force (15) ->
    # characteristic reception-plate level (17, Y_R,inf,low = 5e-6) ->
    # Annex I mobility correction to the wall (Y_wall = 24.1e-6). The printed
    # Table I.8 row is the oracle (one-decimal intermediates, +/-0.15 dB).
    lwsn = ph.building.characteristic_reception_plate_power(
        ph.building.equivalent_blocked_force_level(
            ref.EN12354_5_I8_WALL_LWS, ref.EN12354_5_I8_PLATE_MOBILITY
        )
    )
    installed = ph.building.installed_power_from_reception_plate(
        lwsn, ref.EN12354_5_I8_Y_WALL
    )
    worst = float(
        np.max(
            np.abs(np.asarray(installed) - np.asarray(ref.EN12354_5_I8_WALL_INSTALLED))
        )
    )
    return numeric(
        0.0,
        worst,
        2.0 * _I_HALF,
        unit="dB",
        places=4,
        expected_label="max abs(L_Ws,inst - Table I.8) <= 0.05 + 0.05 dB "
        "(the cell and the measured level it is computed from)",
    )


@register(
    "Room & building acoustics",
    "ISO 9611:1996 eq. (9)",
    "Mean free velocity level (energy mean, v0 = 5e-8 m/s)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9611_mean_velocity() -> Outcome:
    computed = float(ph.building.mean_free_velocity_level(ref.ISO9611_MEAN_LEVELS))
    return exact(ref.ISO9611_MEAN_EXPECTED, computed, unit="dB", places=4)


# --- Detailed per-band building prediction (ISO 12354-1/-2:2017) ---
def _iso12354_detailed_situ() -> tuple[
    np.ndarray, dict[str, InSituElementResult], np.ndarray
]:
    """The Annex L / Annex G building evaluated in situ, per band."""
    import iso12354_building as bld

    bands = np.asarray(ref.ISO12354_ANNEX_L_BANDS, dtype=np.float64)
    situ = {k: ph.building.in_situ_element(e, bands) for k, e in bld.elements().items()}
    delta = ph.building.floating_floor_improvement(
        bands, resonance_frequency=bld.floating_floor_resonance()
    )
    return bands, situ, delta


@register(
    "Room & building acoustics",
    "ISO 12354-1:2017 Annex L, Tables L.2 to L.4",
    "In-situ element chain: 10 lg sigma, 10 lg sigma_f, eta_tot, Rsitu, a_situ "
    "(21 bands x 5 elements)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso12354_annex_l_elements() -> Outcome:
    # Each cell against half a unit of its own last printed decimal: four
    # for the two radiation factors and the loss factor, one for the
    # absorption length and Rsitu. Reported as the largest share of it.
    _bands, situ, _delta = _iso12354_detailed_situ()
    tables = (
        (ref.ISO12354_ANNEX_L2_SIGMA, "radiation_factor", 5e-5),
        (ref.ISO12354_ANNEX_L2_SIGMA_F, "forced_radiation_factor", 5e-5),
        (ref.ISO12354_ANNEX_L3_ETA, "total_loss_factor", 5e-5),
        (ref.ISO12354_ANNEX_L4_ABSORPTION, "absorption_length", 0.05),
        (ref.ISO12354_ANNEX_L3_R_SITU, "sound_reduction_index", 0.05),
    )
    worst = 0.0
    for table, attribute, half_unit in tables:
        for label, printed in table.items():
            computed = np.asarray(getattr(situ[label], attribute))
            worst = max(
                worst, float(np.max(np.abs(computed - np.asarray(printed)))) / half_unit
            )
    return numeric(
        0.0,
        worst,
        1.0,
        places=4,
        expected_label="every cell within half a unit of its last printed decimal",
        cells=sum(
            np.size(printed) for table, _, _ in tables for printed in table.values()
        ),
        share=True,
    )


@register(
    "Room & building acoustics",
    "ISO 12354-1:2017 Annex L, Table L.1",
    "Detailed airborne model: 13 paths + R' per band, R'w = 57 dB",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_iso12354_annex_l1() -> Outcome:
    import iso12354_building as bld

    bands, situ, delta = _iso12354_detailed_situ()
    result = ph.building.detailed_airborne_prediction(
        bands,
        direct_index=ph.building.direct_reduction_index(
            situ["floor"].sound_reduction_index, delta_r_source=delta
        ),
        flanking_paths=bld.airborne_paths(situ, delta),
    )
    worst = max(
        float(
            np.max(np.abs(p.values - np.asarray(ref.ISO12354_ANNEX_L1_PATHS[p.label])))
        )
        for p in result.paths
    )
    worst = max(
        worst,
        float(
            np.max(np.abs(result.r_prime - np.asarray(ref.ISO12354_ANNEX_L1_R_PRIME)))
        ),
    )
    rating = result.rating.rating if result.rating is not None else None
    out = numeric(0.0, worst, 0.1, unit="dB", places=3)
    return dataclasses.replace(
        out,
        expected=f"max path/total dev <= 0.1 dB; R'w = "
        f"{ref.ISO12354_ANNEX_L1_R_PRIME_W} dB",
        computed=f"{worst:.3f} dB; {rating} dB",
        passed=out.passed and rating == ref.ISO12354_ANNEX_L1_R_PRIME_W,
    )


@register(
    "Room & building acoustics",
    "ISO 12354-2:2017 Annex G, Tables G.3, G.4 and G.1",
    "Detailed impact model: Ln,situ, Ln,Dd, Ln,Df, L'n per band, L'n,w = 41 dB",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_iso12354_annex_g1() -> Outcome:
    import iso12354_building as bld

    bands, situ, delta = _iso12354_detailed_situ()
    result = ph.building.detailed_impact_prediction(
        bands,
        direct_level=ph.building.direct_impact_level(
            situ["floor"].impact_level, delta_l=delta
        ),
        flanking_paths=bld.impact_paths(situ, delta),
    )
    worst = float(
        np.max(
            np.abs(
                situ["floor"].impact_level - np.asarray(ref.ISO12354_ANNEX_G3_LN_SITU)
            )
        )
    )
    by_label = {p.label: np.asarray(p.values) for p in result.paths}
    worst = max(
        worst,
        float(np.max(np.abs(by_label["Dd"] - np.asarray(ref.ISO12354_ANNEX_G4_LN_DD)))),
    )
    worst = max(
        worst,
        float(
            np.max(np.abs(by_label["Df1"] - np.asarray(ref.ISO12354_ANNEX_G4_LN_DF)))
        ),
    )
    # Table G.1's flanking columns disagree with Table G.4 below 100 Hz; see
    # docs/ERRATA.md. The total is compared over the same 100 Hz to 5 kHz range.
    worst = max(
        worst,
        float(
            np.max(
                np.abs(
                    result.l_prime_n[3:]
                    - np.asarray(ref.ISO12354_ANNEX_G1_L_PRIME_N[3:])
                )
            )
        ),
    )
    rating = result.rating
    out = numeric(0.0, worst, 0.1, unit="dB", places=3)
    ok = (
        out.passed
        and rating is not None
        and rating.rating == ref.ISO12354_ANNEX_G1_L_PRIME_N_W
        and rating.ci == ref.ISO12354_ANNEX_G1_CI
    )
    printed = f"{ref.ISO12354_ANNEX_G1_L_PRIME_N_W} ({ref.ISO12354_ANNEX_G1_CI})"
    got = "n/a" if rating is None else f"{rating.rating} ({rating.ci})"
    return dataclasses.replace(
        out,
        expected=f"max path/total dev <= 0.1 dB; L'n,w (CI) = {printed} dB",
        computed=f"{worst:.3f} dB; {got} dB",
        passed=ok,
    )


# --- Resilient-layer prediction (tapping force, coverings, floating floors) ---
def _hopkins_plate(
    density: float, longitudinal: float, poisson: float, thickness: float
) -> tuple[float, float]:
    """``(contact stiffness, driving-point impedance)`` of a Hopkins Table A2 plate."""
    modulus = density * longitudinal**2 * (1.0 - poisson**2)
    stiffness = float(
        ph.building.plate_contact_stiffness(modulus, poisson_ratio=poisson)
    )
    impedance = float(
        ph.vibration.infinite_plate_impedance(
            ph.vibration.plate_bending_stiffness(modulus, thickness, poisson),
            density * thickness,
        )
    )
    return stiffness, impedance


@register(
    "Room & building acoustics",
    "Hopkins (2007) 3.6.3.1 / 4.4.3.1, printed pp. 276-282 and 513-514",
    "Tapping machine: vo, cut-off frequencies fco of a bare slab and two soft "
    "coverings (7 000 / 2 300 / 100 Hz)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_hopkins_tapping_cut_off() -> Outcome:
    _stiffness, impedance = _hopkins_plate(2200.0, 3800.0, 0.2, 0.14)
    # Half a unit of each printed value's last digit: 0.886 m/s, "≈ 7000 Hz"
    # (one figure), "≈ 2300 Hz" (two), "= 100 Hz" (to the hertz).
    worst = abs(float(ph.building.hammer_impact_velocity()) - 0.886) / 0.0005
    printed = ((None, 7000.0, 500.0), (1.5e11, 2300.0, 50.0), (2.8e8, 100.0, 0.5))
    for modulus_over_thickness, expected, half_unit in printed:
        if modulus_over_thickness is None:
            stiffness = _stiffness
        else:
            stiffness = float(
                ph.building.covering_contact_stiffness(
                    modulus_over_thickness * 0.005, 0.005
                )
            )
        computed = float(ph.building.tapping_cut_off_frequency(stiffness, impedance))
        worst = max(worst, abs(computed - expected) / half_unit)
    return numeric(
        0.0,
        worst,
        1.0,
        places=4,
        expected_label="each within half a unit of its last printed digit",
        cells=1 + len(printed),
        share=True,
    )


@register(
    "Room & building acoustics",
    "Hopkins (2007) Figs. 3.30/3.31 and 4.73, printed pp. 281 and 524",
    "Over/under-critical case of four walking surfaces; double floating-floor "
    "resonances 74 Hz and 195 Hz",
    basis=Basis.RECORD,
)
def _chk_hopkins_resilient_layers() -> Outcome:
    plates = (
        ("concrete", 2200.0, 3800.0, 0.2, 0.14, False),
        ("screed", 2000.0, 3250.0, 0.2, 0.065, False),
        ("chipboard", 760.0, 2200.0, 0.3, 0.022, True),
        ("osb", 590.0, 2570.0, 0.3, 0.015, True),
    )
    cases_ok = True
    for _label, rho, c_l, nu, thickness, over in plates:
        stiffness, impedance = _hopkins_plate(rho, c_l, nu, thickness)
        result = ph.building.tapping_force_spectrum([100.0], stiffness, impedance)
        cases_ok = cases_ok and result.over_critical is over
    mass_per_area = 710.0 * 0.018
    lower, upper = ph.building.double_floating_floor_resonances(
        7.25e6, mass_per_area, 7.25e6, mass_per_area
    )
    worst = max(abs(lower / 74.0 - 1.0), abs(upper / 195.0 - 1.0))
    return Outcome(
        expected="4/4 critical cases; fmsms = 74 / 195 Hz (+/-2%)",
        computed=f"{'4/4' if cases_ok else 'mismatch'}; {lower:.1f} / {upper:.1f} Hz",
        delta=f"{worst * 100.0:.2f}%",
        passed=cases_ok and worst <= 0.02,
    )


@register(
    "Room & building acoustics",
    "ISO 12354-2:2017 Annex C / Annex G Table G.4",
    "Floating floor: fo = 160 sqrt(s'/m') = 52.8 Hz, DeltaL = 30 lg(f/fo) over "
    "21 bands, DeltaLw = 32.2 dB",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso12354_2_floating_floor() -> Outcome:
    bands = np.asarray(ref.ISO12354_ANNEX_L_BANDS, dtype=np.float64)
    stiffness = ref.ISO12354_ANNEX_L_FLOATING_STIFFNESS * 1e6
    mass = ref.ISO12354_ANNEX_L_FLOATING_MASS
    f0 = float(ph.building.floating_floor_resonance_frequency(stiffness, mass))
    spectrum = ph.building.floating_floor_improvement_spectrum(
        bands, resonance_frequency=f0
    )
    printed = np.asarray(ref.ISO12354_ANNEX_G4_DELTA_L)
    worst = float(np.max(np.abs(spectrum.improvement - printed)))
    # The printed table is quoted to 0.1 dB, so a residual under 0.05 dB is
    # the most any correct model can be asked for; requiring the computed
    # values to round *onto* the printed ones is the exact statement, and
    # stops the row passing on a near-miss inside the rounding quantum.
    if not np.array_equal(np.round(spectrum.improvement, 1), printed):
        worst = float("inf")
    delta_lw = float(ph.building.weighted_floating_floor_improvement(mass, stiffness))
    worst = max(worst, abs(delta_lw - ref.ISO12354_ANNEX_G10_DELTA_LW))
    # The resonance frequency is in hertz, so it is verified separately rather
    # than folded into the decibel residual reported below.
    if abs(f0 - ref.ISO12354_ANNEX_L_FLOATING_F0) > 0.05:
        worst = float("inf")
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        cells=printed.size + 1,
        printed=cell_print(printed, ref.ISO12354_ANNEX_G10_DELTA_LW),
    )


@register(
    "Room & building acoustics",
    "ISO 12354-1:2017 Annex D / Hopkins (2007) Fig. 4.48, printed p. 486",
    "Lining resonance (Formula D.1) 542 Hz and the Table D.1 improvement branches",
    basis=Basis.RECORD,
)
def _chk_iso12354_1_annex_d() -> Outcome:
    f0 = float(
        ph.building.lining_resonance_frequency(51.0, 6.3, dynamic_stiffness=65e6)
    )
    worst = abs(f0 / 542.0 - 1.0)
    table_ok = all(
        ph.building.weighted_lining_improvement(resonance, 45.0) == expected
        for resonance, expected in (
            (200.0, -1.0),
            (250.0, -3.0),
            (315.0, -5.0),
            (400.0, -7.0),
            (500.0, -9.0),
            (1000.0, -10.0),
            (2000.0, -5.0),
        )
    )
    branch = float(ph.building.weighted_lining_improvement(100.0, 40.0))
    table_ok = table_ok and abs(branch - (74.4 - 40.0 - 20.0)) <= 1e-9
    return Outcome(
        expected="fo = 542 Hz (+/-1%); 8/8 Table D.1 rows",
        computed=f"{f0:.1f} Hz; {'8/8' if table_ok else 'mismatch'}",
        delta=f"{worst * 100.0:.2f}%",
        passed=table_ok and worst <= 0.01,
    )


# --- Installed structure-borne sound from equipment (EN 12354-5) ---
#: Half a unit of the one-decimal levels of the Annex I tables.
_I_HALF = 0.05


def _worst_share(computed: ArrayLike, printed: ArrayLike, allowance: float) -> float:
    """Largest deviation of a printed row as a share of its allowance."""
    return float(np.max(np.abs(np.asarray(computed) - np.asarray(printed))) / allowance)


@register(
    "Room & building acoustics",
    "EN 12354-5:2009 Formula (19b/19c)",
    "Coupling term → force-source limit 10 lg(mag(Ys)/Re{Yi}) as mag(Ys) ≫ mag(Yi)",
    basis=Basis.CLOSED_FORM,
)
def _chk_en12354_5_coupling_limit() -> Outcome:
    # 10 lg(|Ys + Yi|^2/(|Ys| Re{Yi})) is the limit 10 lg(|Ys|/Re{Yi}) plus
    # 20 lg|1 + Yi/Ys| exactly, the term the limit neglects (8.7e-12 dB
    # here), which the row keeps.
    ys, yi = 1e-3 + 0j, 1e-15 + 0j
    dc = float(ph.building.coupling_term(ys, yi))
    limit = float(ph.building.coupling_term_force_source(ys, yi))
    neglected = 20.0 / math.log(10.0) * math.log1p((yi / ys).real)
    return exact(limit + neglected, dc, unit="dB", places=12)


@register(
    "Room & building acoustics",
    "EN 12354-5:2009 Annex I.3, Table I.9",
    "Flushing cistern: four paths + Formula (17) total -> 29 dB(A)",
    basis=Basis.PROPAGATED,
    terms=7,
)
def _chk_en12354_5_annex_i9() -> Outcome:
    # The standard's own end-to-end worked example (replaces the former
    # formula-restatement checks of Formulae (18a)/(18b), which could not
    # catch a mistranscribed constant): both power components through
    # D_C (Table I.9), Formula (18a) per path and the energetic total.
    inst_wall = ph.building.installed_structure_borne_power_level(
        ref.EN12354_5_I8_WALL_LWSC, ref.EN12354_5_I9_DC_WALL
    )
    inst_floor = ph.building.installed_structure_borne_power_level(
        ref.EN12354_5_I8_FLOOR_LWSC, ref.EN12354_5_I9_DC_FLOOR
    )
    paths = [
        (
            inst_wall,
            ref.EN12354_5_I9_DSA_WALL,
            ref.EN12354_5_I9_R_WALL_FLOOR,
            ref.EN12354_5_I9_S_WALL,
            ref.EN12354_5_I9_LNS_WALL_FLOOR,
        ),
        (
            inst_wall,
            ref.EN12354_5_I9_DSA_WALL,
            ref.EN12354_5_I9_R_WALL_WALL,
            ref.EN12354_5_I9_S_WALL,
            ref.EN12354_5_I9_LNS_WALL_WALL,
        ),
        (
            inst_floor,
            ref.EN12354_5_I9_DSA_FLOOR,
            ref.EN12354_5_I9_R_FLOOR_FLOOR,
            ref.EN12354_5_I9_S_FLOOR,
            ref.EN12354_5_I9_LNS_FLOOR_FLOOR,
        ),
        (
            inst_floor,
            ref.EN12354_5_I9_DSA_FLOOR,
            ref.EN12354_5_I9_R_FLOOR_WALL,
            ref.EN12354_5_I9_S_FLOOR,
            ref.EN12354_5_I9_LNS_FLOOR_WALL,
        ),
    ]
    # Each path from the four one-decimal operands Table I.9 prints for it
    # (LWsc, Dc, Dsa, Rij), the cell itself, and the two constants the table
    # prints rounded beside them, 10 lg(Si/Sref) and 10 lg(Aref/4) = 4.0.
    worst = 0.0
    for inst, dsa, rij, s_i, expected in paths:
        lns = ph.building.structure_borne_pressure_level_path(inst, dsa, rij, s_i)
        constants = abs(
            round(10.0 * math.log10(s_i / 10.0), 1) - 10.0 * math.log10(s_i / 10.0)
        ) + abs(4.0 - 10.0 * math.log10(10.0 / 4.0))
        worst = max(worst, _worst_share(lns, expected, 5 * _I_HALF + constants))
    # The total from the four printed paths: each carries its half unit with
    # weights that sum to one, and the total its own.
    printed_paths = np.vstack([np.asarray(row[-1]) for row in paths])
    total = ph.building.total_structure_borne_pressure_level(printed_paths)
    worst = max(worst, _worst_share(total, ref.EN12354_5_I9_LNS_TOTAL, 2 * _I_HALF))
    a_weights = np.array([-26.2, -16.1, -8.6, -3.2, 0.0, 1.2])
    lns_a = float(
        10.0
        * np.log10(
            np.sum(10.0 ** (0.1 * (np.asarray(ref.EN12354_5_I9_LNS_TOTAL) + a_weights)))
        )
    )
    worst = max(worst, abs(lns_a - ref.EN12354_5_I9_LNS_TOTAL_A) / (0.5 + _I_HALF))
    return numeric(
        0.0,
        worst,
        1.0,
        places=4,
        expected_label="every printed cell within its own half unit and those "
        "of the printed operands it is computed from",
        computed_label=f"worst share {worst:.4f}; total {lns_a:.2f} dB(A)",
    )


@register(
    "Room & building acoustics",
    "EN 12354-5:2009 Annex I.2, Table I.6a",
    "Whirlpool floor component: mobility correction + path 11",
    basis=Basis.PROPAGATED,
    terms=5,
)
def _chk_en12354_5_annex_i6a() -> Outcome:
    inst = ph.building.installed_power_from_reception_plate(
        ref.EN12354_5_I6A_LWSN_FLOOR, ref.EN12354_5_I6A_Y_FLOOR
    )
    # Source (installed) from the printed laboratory level; the path from the
    # three printed operands beside it and the "- 4" the reduced (18a) prints
    # for 10 lg(Aref/4) = 3.98 dB.
    share_inst = _worst_share(inst, ref.EN12354_5_I6A_LWSN_INST_FLOOR, 2 * _I_HALF)
    lns = ph.building.structure_borne_pressure_level_path(
        ref.EN12354_5_I6A_LWSN_INST_FLOOR,
        ref.EN12354_5_I6A_DSA_FLOOR,
        ref.EN12354_5_I6A_R11,
        10.0,
    )
    share_path = _worst_share(
        lns,
        ref.EN12354_5_I6A_LNS_11,
        4 * _I_HALF + (4.0 - 10.0 * math.log10(10.0 / 4.0)),
    )
    worst = max(share_inst, share_path)
    return numeric(
        0.0,
        worst,
        1.0,
        places=4,
        expected_label="every printed cell within its own half unit and those "
        "of the printed operands it is computed from",
    )
