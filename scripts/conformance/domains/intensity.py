#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Domain 5 - Intensity & sound power.

Sound intensity probes and the sound power derived from them: the IEC 61043
p-p probe response and its finite-difference and phase-mismatch errors, the
ISO 9614-1/-2 field indicators and grades of accuracy, and the ISO 3741/3744
sound-power determinations with their environmental and Waterhouse
corrections.

The checks synthesize a plane wave with a known intensity and a known
propagation direction, so the expected value is a closed form rather than a
tabulated one.
"""

from __future__ import annotations

import contextlib
import math
import warnings
from typing import TYPE_CHECKING, Literal

import numpy as np
import reference_data as ref

import phonometry as ph
from phonometry._internal.air_absorption import _pure_tone_terms

from ..registry import (
    ANGLE_SCALE,
    LEVEL_SCALE,
    Basis,
    Outcome,
    aircraft_test_data,
    cell_print,
    count,
    exact,
    numeric,
    printed_cell,
    record,
    register,
    residue_text,
)
from .levels import _FS

if TYPE_CHECKING:
    from collections.abc import Iterator

    from phonometry._internal.types import BandFraction
    from phonometry.emission._sound_power_intensity_points import (
        DeterminationGrade,
    )


def _plane_wave_pair(
    delay_s: float, seconds: float = 4.0
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    n = int(_FS * seconds)
    freqs = np.fft.rfftfreq(n, 1.0 / _FS)
    spec = np.zeros(freqs.size, dtype=complex)
    band = (freqs >= 50.0) & (freqs <= 2000.0)
    spec[band] = np.exp(1j * rng.uniform(0.0, 2.0 * np.pi, int(band.sum())))
    p1 = np.fft.irfft(spec, n)
    p2 = np.fft.irfft(spec * np.exp(-2j * np.pi * freqs * delay_s), n)
    scale = 1.0 / np.sqrt(np.mean(p1**2))
    return p1 * scale, p2 * scale


@register(
    "Intensity & sound power",
    "IEC 61043:1993 Clause 5",
    "Plane-wave intensity I = p^2 / (rho c)",
    basis=Basis.SIMULATION,
)
def _chk_plane_wave_intensity() -> Outcome:
    rho, c, spacing = 1.204, 343.0, 0.012
    p1, p2 = _plane_wave_pair(spacing / c)
    res = ph.emission.sound_intensity(
        p1, p2, _FS, spacing_m=spacing, density=rho, speed_of_sound=c
    )
    n = p1.size
    power = np.abs(np.fft.rfft(p1)) ** 2
    power[1:-1] *= 2.0
    k_dr = 2.0 * np.pi * np.fft.rfftfreq(n, 1.0 / _FS)[1:] * spacing / c
    expected = float(
        np.sum(power[1:] * np.sin(k_dr) / k_dr)
        / np.sum(power[1:] * np.cos(k_dr / 2.0) ** 2)
    )
    mean_square = 10.0 ** (res.total_pressure_level / 10.0) * 4.0e-10
    return numeric(
        expected,
        float(res.total_intensity) * rho * c / mean_square,
        1e-4,
        rel=True,
        places=7,
    )


@register(
    "Intensity & sound power",
    "ISO 3744:2010 Eq. 18",
    "Monopole hemisphere recovers LW (r=4 m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_monopole_lw() -> Outcome:
    lw_true, r = 95.0, 4.0
    lp = lw_true - 10.0 * math.log10(2.0 * math.pi * r**2)
    res = ph.emission.sound_power_pressure(np.full((10, 1), lp), "hemisphere", radius=r)
    return exact(lw_true, float(res.sound_power_level[0]), unit="dB", places=6)


@register(
    "Intensity & sound power",
    "ISO 9614-2:1996 Eq. 12",
    "Intensity scan recovers LW of an enclosed source",
    basis=Basis.CLOSED_FORM,
)
def _chk_intensity_scan_lw() -> Outcome:
    w = 1.0e-3  # 90 dB re 1 pW
    areas = np.array([0.5, 0.5, 0.5, 0.5])
    intensity = np.full((4, 1), w / areas.sum())
    res = ph.emission.sound_power_intensity(intensity, areas)
    return exact(90.0, float(res.sound_power_level[0]), unit="dB", places=6)


@register(
    "Intensity & sound power",
    "IEC 61043:1993 Table 2",
    "Minimum delta_pI0 per band, probe/processor/instrument, class 1/2",
    basis=Basis.RECORD,
)
def _chk_iec61043_table2() -> Outcome:
    """All 22 bands x 3 device kinds x 2 classes against the printed table."""
    columns: dict[Literal["probe", "processor", "instrument"], tuple[int, int]] = {
        "probe": (1, 2),
        "processor": (3, 4),
        "instrument": (5, 6),
    }
    worst = 0.0
    for device, (col1, col2) in columns.items():
        limits = ph.emission.residual_index_limits(device)
        class1, class2 = limits.class_1, limits.class_2
        for i, row in enumerate(ref.IEC61043_TABLE2):
            worst = max(
                worst,
                abs(float(class1[i]) - row[col1]),
                abs(float(class2[i]) - row[col2]),
            )
    n = len(ref.IEC61043_TABLE2) * len(columns) * 2
    # Table 2 is a table of exact minima, so the tolerance is zero: the check
    # asks whether every tabulated figure is reproduced, not how closely.
    return numeric(
        0.0,
        worst,
        0.0,
        unit="dB",
        places=3,
        expected_label=f"{n} tabulated minima reproduced",
        computed_label=f"max absolute deviation {worst:.3f} dB",
    )


@register(
    "Intensity & sound power",
    "IEC 61043:1993 Table 2 Note 1",
    "Separation rule +10 lg(x/25) on all six columns of 25 mm minima (x = 50 mm)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iec61043_spacing_rule() -> Outcome:
    # Note 1 applies to every figure in the table, so the check sweeps all
    # six columns (probe/processor/instrument x class 1/2) over all 22
    # bands rather than one array, so a column that failed to shift cannot
    # hide behind another that did.
    expected = 10.0 * math.log10(2.0)
    offsets: list[float] = []
    for device in ("probe", "processor", "instrument"):
        base = ph.emission.residual_index_limits(device)
        wide = ph.emission.residual_index_limits(device, spacing_m=0.050)
        for cls in (1, 2):
            column = f"class_{cls}"
            offsets.extend(
                (
                    np.asarray(getattr(wide, column))
                    - np.asarray(getattr(base, column))
                ).tolist()
            )
    # Report the single offset furthest from the rule, so one column that
    # failed to shift cannot average out against five that did.
    worst = max(offsets, key=lambda v: abs(v - expected))
    return exact(expected, float(worst), unit="dB", places=6)


@register(
    "Intensity & sound power",
    "Fahy, Sound Intensity 2e, 6.8",
    "delta_pI0 = 20 dB is a phase mismatch of 0.26 deg (1 kHz, 25 mm)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iec61043_phase_mismatch() -> Outcome:
    phi = ph.emission.phase_mismatch_from_residual_index(
        ref.IEC61043_PHASE_INDEX_DB,
        frequency=ref.IEC61043_PHASE_FREQUENCY_HZ,
        spacing_m=ref.IEC61043_PHASE_SPACING_M,
    )
    return numeric(
        ref.IEC61043_PHASE_MISMATCH_DEG, float(phi), 0.005, unit="deg", places=4
    )


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Eqs (A.1)/(A.2)",
    "Temporal variability F1 is the coefficient of variation of M samples",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9614_1_f1() -> Outcome:
    samples = np.array([1.2e-5, 0.9e-5, 1.5e-5, 1.1e-5, 1.3e-5, 1.0e-5])
    # Equations (A.1)/(A.2) written out: sample standard deviation (M - 1
    # denominator) over the algebraic mean of the M short-time samples.
    mean = float(np.sum(samples) / samples.size)
    expected = (
        math.sqrt(float(np.sum((samples - mean) ** 2)) / (samples.size - 1)) / mean
    )
    return exact(
        expected, float(ph.emission.temporal_variability_indicator(samples)), places=6
    )


@register(
    "Intensity & sound power",
    "ISO 4871:1996 clause 3.15 / Annex B",
    "Declared L_WAd = L_WA + K_WA (Annex B, L_WA=88, K_WA=2)",
    basis=Basis.RECORD,
)
def _chk_iso4871_declared_value() -> Outcome:
    mode = ph.emission.OperatingModeDeclaration("Operating mode 1", 88.0, 2.0)
    return numeric(
        90.0, float(mode.declared_sound_power_level), 0.0, unit="dB", places=1
    )


@register(
    "Intensity & sound power",
    "ISO 4871:1996 clause 6.2",
    "Single-machine verification boundary L_1 <= L_WAd",
    basis=Basis.RECORD,
)
def _chk_iso4871_verification() -> Outcome:
    at_boundary = ph.emission.OperatingModeDeclaration(
        "m", 88.0, 2.0, verification_level=90.0
    )
    just_over = ph.emission.OperatingModeDeclaration(
        "m", 88.0, 2.0, verification_level=91.0
    )
    ok = at_boundary.verified is True and just_over.verified is False
    return Outcome(
        expected="L_1=90 verified, L_1=91 rejected (L_WAd=90)",
        computed=f"90->{at_boundary.verified}, 91->{just_over.verified}",
        delta="boundary L_1 = L_WAd",
        passed=ok,
    )


def _reverb_bracket(
    t60: np.ndarray,
    volume: float,
    surface: float,
    freq: np.ndarray,
    theta: float,
    ps: float,
) -> np.ndarray:
    """Independent re-implementation of the ISO 3741 Eq. (20) bracket.

    The two constants below are deliberately different and mirror the library
    (:func:`phonometry.emission._sound_power_reverberation._speed_of_sound` and its C1/C2
    terms): the speed of sound uses the rounded 273 of ISO 3741 clause 9.1.4
    (``c = 20.05*sqrt(273 + theta)``), while the C1/C2 barometric corrections
    use the exact absolute-zero offset 273.15 in their temperature ratios.
    Matching the library keeps the "expected" bracket and the computed value on
    the same convention.
    """
    ps0, theta0, theta1 = 101.325, 314.0, 296.0
    c = 20.05 * math.sqrt(273.0 + theta)  # ISO 3741 clause 9.1.4 (rounded 273)
    a = (55.26 / c) * (volume / t60)
    waterhouse = 10.0 * np.log10(1.0 + surface * c / (8.0 * volume * freq))
    # C1/C2 use 273.15 (absolute temperature ratios), as in the library.
    c1 = -10.0 * math.log10(ps / ps0) + 5.0 * math.log10((273.15 + theta) / theta0)
    c2 = -10.0 * math.log10(ps / ps0) + 15.0 * math.log10((273.15 + theta) / theta1)
    bracket: np.ndarray = (
        10.0 * np.log10(a) + 4.34 * (a / surface) + waterhouse + c1 + c2 - 6.0
    )
    return bracket


@register(
    "Intensity & sound power",
    "ISO 3741:2010 Eq. 20",
    "Reverberation-room method inverts to a known LW",
    basis=Basis.CLOSED_FORM,
)
def _chk_reverberation_lw() -> Outcome:
    volume, surface = 200.0, 210.0
    freqs = np.array([100.0, 500.0, 1000.0, 5000.0, 10000.0])
    t60 = np.array([2.0, 1.8, 1.5, 1.0, 0.6])
    theta, ps = 23.0, 101.325
    lw_target = np.array([80.0, 85.0, 90.0, 82.0, 75.0])
    lp = lw_target - _reverb_bracket(t60, volume, surface, freqs, theta, ps)
    res = ph.emission.sound_power_reverberation(
        lp,
        t60,
        volume,
        surface,
        frequencies=freqs,
        temperature_c=theta,
        static_pressure_kpa=ps,
    )
    worst = float(np.max(np.abs(np.asarray(res.sound_power_level) - lw_target)))
    return exact(
        0.0, worst, scale=LEVEL_SCALE, unit="dB", places=9, expected_label="0 dB error"
    )


@register(
    "Intensity & sound power",
    "ISO 3744:2010 Eq. 23 / clause 3.4 NOTE 1",
    "Sound energy level of a source steady over T = 10 s is LW + 10 lg(T/T0)",
    basis=Basis.CLOSED_FORM,
)
def _chk_sound_energy_identity_iso3744() -> Outcome:
    """The 8.3 chain is the 8.2 chain with L_E for L_p, field by field.

    For p^2 constant over T the integral of clause 3.4 is T p^2, so every
    position level is L_p + 10 lg(T/T0) (NOTE 1), and with the background
    compared as its own exposure over the same T the corrections K1 and K2
    coincide and L_J = L_W + 10 lg(T/T0) exactly. No worked example with L_J
    is printed in the standard; this identity is the closed-form anchor.
    """
    rng = np.random.default_rng(3744)
    freqs = np.array([250.0, 500.0, 1000.0, 2000.0])
    lp = np.array([70.0, 74.0, 78.0, 75.0]) + rng.normal(0.0, 0.5, (10, 4))
    bg = np.array([58.0, 60.0, 62.0, 61.0])
    room = ph.emission.RoomEnvironment(absorption_area=150.0)
    lw = ph.emission.sound_power_pressure(
        lp, "hemisphere", radius=2.0, background_levels=bg, frequencies=freqs, room=room
    )
    lj = ph.emission.sound_energy_pressure(
        lp + 10.0,
        "hemisphere",
        radius=2.0,
        background_levels=bg,
        integration_time=10.0,
        frequencies=freqs,
        room=room,
    )
    worst = float(
        np.max(np.abs(np.asarray(lj.sound_energy_level) - lw.sound_power_level - 10.0))
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="LJ - LW = 10 dB, 0 dB error",
    )


@register(
    "Intensity & sound power",
    "ISO 3744:2010 Eq. 20",
    "One measurement encompassing Ne = 5 events is 10 lg 5 above one event",
    basis=Basis.CLOSED_FORM,
)
def _chk_sound_energy_events_eq20() -> Outcome:
    level = ph.emission.mean_single_event_level(90.0, n_events=5)
    return exact(10.0 * math.log10(5.0), 90.0 - float(level), unit="dB", places=6)


@register(
    "Intensity & sound power",
    "ISO 3741:2010 Eq. 30",
    "Reverberation-room sound energy level inverts to a known LJ",
    basis=Basis.CLOSED_FORM,
)
def _chk_reverberation_lj() -> Outcome:
    volume, surface = 200.0, 210.0
    freqs = np.array([100.0, 500.0, 1000.0, 5000.0, 10000.0])
    t60 = np.array([2.0, 1.8, 1.5, 1.0, 0.6])
    theta, ps = 23.0, 101.325
    lj_target = np.array([90.0, 95.0, 100.0, 92.0, 85.0])
    le = lj_target - _reverb_bracket(t60, volume, surface, freqs, theta, ps)
    res = ph.emission.sound_energy_reverberation(
        le,
        t60,
        volume,
        surface,
        frequencies=freqs,
        temperature_c=theta,
        static_pressure_kpa=ps,
    )
    worst = float(np.max(np.abs(np.asarray(res.sound_energy_level) - lj_target)))
    return exact(
        0.0, worst, scale=LEVEL_SCALE, unit="dB", places=9, expected_label="0 dB error"
    )


@register(
    "Intensity & sound power",
    "ISO 3741:2010 Eq. F.4",
    "Three equal one-third-octave bands sum to an octave level 10 lg 3 higher",
    basis=Basis.CLOSED_FORM,
)
def _chk_octave_band_levels_annex_f() -> Outcome:
    octave = ph.emission.octave_band_levels(
        np.full(3, 90.0), frequencies=np.array([800.0, 1000.0, 1250.0])
    ).levels
    return exact(10.0 * math.log10(3.0), float(octave[0]) - 90.0, unit="dB", places=6)


@register(
    "Intensity & sound power",
    "ISO 3744:2010 Annex G / H.4.2.7",
    "C1 + C2 of Eq. (G.1)/(G.3) vanish at 120 m altitude and 23 C",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_annex_g_zero_at_120m() -> Outcome:
    """H.4.2.7: 'At 120 m altitude and 23 C the correction is zero.'

    Eq. (G.2) gives p_s(120 m) = 99.89 kPa, -10 lg(p_s/p_s0) = 0.062 dB in
    each term, and the temperature terms 5 lg(296.15/314) + 15 lg(296.15/296)
    = -0.124 dB cancel the pair to 4.6e-5 dB. The clause states the zero at
    an altitude printed to the metre and a temperature printed to the
    degree, so the sum is held to what half a unit of each moves it by: the
    temperature through 20 lg(theta) of the two terms, the altitude through
    -20 lg(ps) and the power law of Eq. (G.2).
    """
    a, b = 2.2560e-5, 5.2553  # Eq. (G.2)
    theta = 273.15 + 23.0
    per_kelvin = 20.0 / (math.log(10.0) * theta)
    per_metre = 20.0 * b * a / (math.log(10.0) * (1.0 - a * 120.0))
    corr = ph.emission.reference_atmosphere_correction(23.0, altitude=120.0)
    return numeric(
        0.0, float(corr.total), 0.5 * per_kelvin + 0.5 * per_metre, unit="dB", places=5
    )


def _iso9614_1_band_cells(
    table: list[tuple[float | None, float | None, float | None]],
) -> list[tuple[BandFraction, DeterminationGrade, float, float]]:
    """Every printed per-band cell of an ISO 9614-1 graded table.

    Yields ``(fraction, grade, frequency, value)`` for the cells the print
    fills. Grade 3 fills none of them in any of the three graded tables, so
    the blanks drop out here and are checked as refusals by the test suite
    instead.
    """
    third = (
        50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000,
        1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300,
    )  # fmt: skip
    octave = (63, 125, 250, 500, 1000, 2000, 4000)
    grades: tuple[DeterminationGrade, ...] = (
        "precision",
        "engineering",
        "survey",
    )
    columns: tuple[
        tuple[BandFraction, tuple[float, float] | None, tuple[int, ...]], ...
    ]
    cells: list[tuple[BandFraction, DeterminationGrade, float, float]] = []
    for row, values in zip(ref.ISO9614_1_BAND_ROWS, table, strict=True):
        columns = ((1, row[0], octave), (3, row[1], third))
        for fraction, span, series in columns:
            if span is None:
                continue
            for frequency in (f for f in series if span[0] <= f <= span[1]):
                for grade, value in zip(grades, values, strict=True):
                    if value is not None:
                        cells.append((fraction, grade, float(frequency), value))
    return cells


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Table B.2",
    "Criterion-2 factor C per band and grade, and the A-weighted grade-3 value",
    basis=Basis.RECORD,
)
def _chk_iso9614_1_table_b2() -> Outcome:
    """Every printed cell of Table B.2, in both frequency columns."""
    cells = _iso9614_1_band_cells(ref.ISO9614_1_TABLE_B2_C)
    worst = 0.0
    for fraction, grade, frequency, value in cells:
        computed = ph.emission.position_count_factor(
            grade, frequency, fraction=fraction
        )
        worst = max(worst, abs(computed - value))
    a_weighted = printed_cell(ref.ISO9614_1_TABLE_B2_C_A_WEIGHTED[2])
    worst = max(worst, abs(ph.emission.position_count_factor("survey") - a_weighted))
    # An exact printed table, so the tolerance is zero: the question is whether
    # every cell is reproduced, not how closely.
    return numeric(
        0.0,
        worst,
        0.0,
        places=3,
        expected_label=f"{len(cells) + 1} tabulated values of C reproduced",
        computed_label=f"max absolute deviation {worst:.3f}",
    )


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Table 2",
    "Standard deviation s of the determination per band and grade",
    basis=Basis.RECORD,
)
def _chk_iso9614_1_table_2() -> Outcome:
    """Every printed cell of Table 2, plus its A-weighted grade-3 value."""
    cells = _iso9614_1_band_cells(ref.ISO9614_1_TABLE_2_S)
    worst = 0.0
    for fraction, grade, frequency, value in cells:
        computed = ph.emission.determination_standard_deviation(
            grade, frequency, fraction=fraction
        )
        worst = max(worst, abs(computed - value))
    a_weighted = printed_cell(ref.ISO9614_1_TABLE_2_S_A_WEIGHTED[2])
    worst = max(
        worst,
        abs(ph.emission.determination_standard_deviation("survey") - a_weighted),
    )
    return numeric(
        0.0,
        worst,
        0.0,
        unit="dB",
        places=3,
        expected_label=f"{len(cells) + 1} tabulated values of s reproduced",
        computed_label=f"max absolute deviation {worst:.3f} dB",
    )


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Table B.1",
    "Error factor Delta: 0.20 and 0.29 for all bands, 0.60 A-weighted",
    basis=Basis.RECORD,
)
def _chk_iso9614_1_table_b1() -> Outcome:
    """The three cells Table B.1 fills, and only those three."""
    expected = {
        "precision (all bands)": printed_cell(ref.ISO9614_1_TABLE_B1_ALL_BANDS[0]),
        "engineering (all bands)": printed_cell(ref.ISO9614_1_TABLE_B1_ALL_BANDS[1]),
        "survey (A-weighted)": printed_cell(ref.ISO9614_1_TABLE_B1_A_WEIGHTED[2]),
    }
    computed = {
        "precision (all bands)": ph.emission.error_factor("precision"),
        "engineering (all bands)": ph.emission.error_factor("engineering"),
        "survey (A-weighted)": ph.emission.error_factor("survey", a_weighted=True),
    }
    return record(expected, computed)


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Eq. (12)",
    "Discrete positions tiling a scanned surface give the same LW",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9614_1_power_sum() -> Outcome:
    """The Part 1 sum over positions and the Part 2 sum over segments agree.

    Both are ``sum(In,i * Si)``, so a set of discrete positions standing for
    the segments of an ISO 9614-2 scan, with the same intensities, must give
    the level the scan gives. The two are separate implementations, and this
    is the equality that keeps them one determination.
    """
    areas = np.array([0.5, 0.75, 1.0, 1.25, 1.5, 0.5, 0.75, 1.0, 1.25, 1.5])
    rng = np.random.default_rng(96141)
    intensity = 1.0e-5 * (1.0 + rng.normal(0.0, 0.2, (areas.size, 4)))
    frequencies = np.array([250.0, 500.0, 1000.0, 2000.0])
    with warnings.catch_warnings():
        # Neither determination is qualified here, and both say so: the check
        # is about the power sum alone, so the field indicators and the
        # residual index that would drive their A-weighting screening are not
        # supplied.
        warnings.simplefilter("ignore", ph.emission.SoundPowerWarning)
        points = ph.emission.sound_power_intensity_points(
            intensity, areas, frequencies=frequencies, fraction=1
        )
        scan = ph.emission.sound_power_intensity(
            intensity, areas, frequencies=frequencies, fraction=1
        )
    worst = float(
        np.max(np.abs(np.asarray(points.sound_power_level) - scan.sound_power_level))
    )
    return exact(
        0.0, worst, scale=LEVEL_SCALE, unit="dB", places=12, expected_label="0 dB error"
    )


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Table B.3",
    "Five action codes, each reached by the case Figure B.1 routes to it",
    basis=Basis.RECORD,
)
def _chk_iso9614_1_table_b3() -> Outcome:
    """The action codes a determination hands back, case by case.

    Table B.3 is the part of Annex B that says what to *change*, so the check
    drives one determination per row of the table and reads the codes back.
    """
    areas = np.full(10, 1.0)
    outward = np.full(10, 1.0e-5)
    inward = np.full(10, 1.0e-5)
    inward[0] = -3.2e-5  # (F3 - F2) just past the 3 dB gate of Figure B.1
    moderate = np.full(10, 1.0e-5)
    moderate[0] = -2.04e-5  # (F3 - F2) inside the 1 dB to 3 dB band of row 3
    concentrated = np.array(
        [4e-5, 3e-5, 2e-5, 1e-5, 5e-6, 5e-6, 5e-6, 5e-6, 5e-6, 5e-6]
    )
    wandering = np.array([1.0e-5, 5.0e-5, 2.0e-6, 9.0e-5, 1.0e-6])

    def codes(
        intensity: np.ndarray,
        residual_index: float = 30.0,
        temporal: np.ndarray | None = None,
    ) -> tuple[str, ...]:
        result = ph.emission.sound_power_intensity_points(
            intensity,
            areas,
            pressure_levels=np.full(10, 80.0),
            pressure_residual_index=residual_index,
            temporal_intensity=temporal,
            frequencies=[1000.0],
            grade="precision",
        )
        return tuple(action.value for action in result.required_actions()[0])

    reached = {
        "F1 > 0.6": codes(outward, temporal=wandering),
        "F2 > Ld": codes(outward, residual_index=10.0),
        "(F3 - F2) > 3 dB": codes(inward),
        "criterion 2, 1 dB <= (F3 - F2) <= 3 dB": codes(moderate),
        "criterion 2, (F3 - F2) <= 1 dB": codes(concentrated),
    }
    expected = {
        "F1 > 0.6": ("e",),
        "F2 > Ld": ("a", "b"),
        "(F3 - F2) > 3 dB": ("a", "b"),
        "criterion 2, 1 dB <= (F3 - F2) <= 3 dB": ("c",),
        "criterion 2, (F3 - F2) <= 1 dB": ("d",),
    }
    wrong = [row for row, got in reached.items() if got != expected[row]]
    return Outcome(
        expected="; ".join(f"{row} -> {''.join(c)}" for row, c in expected.items()),
        computed="; ".join(f"{row} -> {''.join(c)}" for row, c in reached.items()),
        delta=f"{len(wrong)} of {len(expected)} rows disagree",
        passed=not wrong,
    )


@register(
    "Intensity & sound power",
    "ISO 9614-1:1993 Eq. (B.4)",
    "New positions N* on the concentrated subset of the measurement surface",
    basis=Basis.RECORD,
)
def _chk_iso9614_1_additional_positions() -> Outcome:
    """B.1.3 written out beside the library's own reading of it.

    The remainder falls away steadily rather than sitting flat, so that
    F4(1 - alpha) is not zero and the whole of Delta_alpha is exercised: a
    uniform remainder cancels the term the standard spends its error budget
    on, and N* would come out of Delta/alpha alone.
    """
    areas = np.full(12, 1.0)
    intensity = np.array(
        [3.0e-5, 2.4e-5, 1.8e-5, 1.4e-5]
        + [1.2e-5, 1.0e-5, 9.0e-6, 8.0e-6, 7.0e-6, 6.0e-6, 5.0e-6, 4.0e-6]
    )
    outcome = ph.emission.partial_power_concentration(
        intensity, areas, grade="engineering"
    )
    # B.1.3's own ranking, transcribed rather than sliced: partial powers in
    # decreasing order, kept until more than half the total is accounted for.
    # On these equal areas the partial powers order as the intensities do, and
    # deriving the split here keeps the check honest if the list above is ever
    # reordered: a hard [:4] would then verify a subset B.1.3 never names.
    order = np.argsort(intensity * areas)[::-1]
    cumulative = np.cumsum((intensity * areas)[order])
    count = int(np.searchsorted(cumulative, 0.5 * cumulative[-1], side="right")) + 1
    subset = intensity[order[:count]]
    remainder = intensity[order[count:]]
    alpha = float(np.sum(subset)) / float(np.sum(intensity))
    f4_subset = float(np.std(subset, ddof=1) / np.mean(subset))
    f4_remainder = float(np.std(remainder, ddof=1) / np.mean(remainder))
    delta = printed_cell(ref.ISO9614_1_TABLE_B1_ALL_BANDS[1])
    delta_alpha = (
        delta - (1.0 - alpha) * (2.0 / math.sqrt(remainder.size)) * f4_remainder
    ) / alpha
    expected = math.ceil(4.0 * (f4_subset / delta_alpha) ** 2)
    return numeric(
        float(expected),
        float(outcome.n_additional_positions),
        0.0,
        places=0,
        expected_label=f"N* = {expected} positions",
        computed_label=f"N* = {outcome.n_additional_positions} positions",
    )


# --- ISO 3747:2010: in situ comparison with a reference sound source ---------
# The standard prints one worked number (the 9.5 EXAMPLE) and three tables the
# library reads or reproduces (Table 2, Table D.1, Table E.1); everything else
# is closed form, anchored here to the printed equations.

_ISO3747_FREQS = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
_ISO3747_LW_RSS = np.array([87.0, 90.5, 92.5, 93.8, 94.0, 93.0, 90.0])
_ISO3747_ST = np.array(
    [
        [80.1, 83.4, 85.0, 84.2, 81.0, 76.5, 70.2],
        [79.0, 82.8, 84.6, 83.9, 80.4, 75.8, 69.5],
        [81.2, 84.0, 85.9, 85.0, 81.9, 77.1, 70.9],
        [80.5, 83.1, 85.3, 84.5, 81.3, 76.2, 70.0],
    ]
)
_ISO3747_RSS = np.array(
    [
        [78.5, 81.9, 83.7, 84.9, 84.8, 83.5, 79.8],
        [77.9, 81.2, 83.1, 84.3, 84.1, 82.9, 79.2],
        [79.3, 82.6, 84.4, 85.5, 85.4, 84.1, 80.3],
        [78.8, 82.1, 83.9, 85.0, 85.0, 83.7, 79.9],
    ]
)
#: The four excesses and the directivity range that earn grade 2 (Table 2).
_ISO3747_EXCESS_GRADE2 = [8.0, 9.5, 7.2, 8.8]
_ISO3747_DIRECTIVITY_GRADE2 = 3.0


@contextlib.contextmanager
def _no_background_levels() -> Iterator[None]:
    """Hold back the one advisory a determination without background levels gives.

    The 9.5 EXAMPLE prints no background levels, and the closed forms below
    need none, so the library says once per call that no band can be reported
    as meeting the requirement of 8.1. The rows are about what it computes
    from the levels they carry; any other advisory still reaches the report.
    """
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message="No background levels were supplied",
            category=ph.emission.SoundPowerWarning,
        )
        yield


@register(
    "Intensity & sound power",
    "ISO 3747:2010 9.5 EXAMPLE",
    "Expanded uncertainty U = 2 sqrt(1.5^2 + 2^2) dB, grade 2 with sigma_omc = 2.0 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_example_uncertainty() -> Outcome:
    with _no_background_levels():
        res = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
            sigma_omc_db=2.0,
            conditions=ph.emission.GradeConditions(excess_levels=_ISO3747_EXCESS_GRADE2, directivity_range=_ISO3747_DIRECTIVITY_GRADE2),
        )  # fmt: skip
    return exact(5.0, float(res.expanded_uncertainty), unit="dB", places=6)


def _iso3747_grades() -> tuple[
    ph.emission.InSituSoundPowerResult, ph.emission.InSituSoundPowerResult
]:
    """The grade 2 and grade 3 determinations of the ISO 3747 rows."""
    with _no_background_levels():
        grade2 = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
            sigma_omc_db=4.0,
            conditions=ph.emission.GradeConditions(excess_levels=_ISO3747_EXCESS_GRADE2, directivity_range=_ISO3747_DIRECTIVITY_GRADE2),
        )  # fmt: skip
        grade3 = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
            conditions=ph.emission.GradeConditions(excess_levels=[8.0, 6.9, 7.2, 8.8], directivity_range=3.0)
        )  # fmt: skip
    return grade2, grade3


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Table 2",
    "sigma_R0 by grade: 1.5 dB (grade 2) and 4.0 dB (grade 3)",
    basis=Basis.RECORD,
)
def _chk_iso3747_table2() -> Outcome:
    grade2, grade3 = _iso3747_grades()
    return record(
        {"sigma_R0 grade 2": 1.5, "sigma_R0 grade 3": 4.0},
        {
            "sigma_R0 grade 2": float(grade2.sigma_r0),
            "sigma_R0 grade 3": float(grade3.sigma_r0),
        },
        unit="dB",
    )


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. 22 / Table E.1",
    "sigma_tot of Table E.1 row 2, sigma_R0 = 1.5 dB and sigma_omc = 4 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso3747_e1() -> Outcome:
    # sqrt(1.5^2 + 4^2) = 4.27 dB, printed 4.3: half a unit of its tenth.
    grade2, _grade3 = _iso3747_grades()
    return numeric(4.3, float(grade2.sigma_tot), 0.05, unit="dB", places=4)


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. 7 / 8.1",
    "K1 at the 6 dB validity margin, -10 lg(1 - 10^-0.6) = 1.2563 dB, and the 1.3 dB cap below it",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_k1_margin_and_cap() -> Outcome:
    background = np.full_like(_ISO3747_ST, 40.0)
    background[1, 3] = _ISO3747_ST[1, 3] - 6.0  # exactly at the validity margin
    background[2, 5] = _ISO3747_ST[2, 5] - 2.0  # far below it: the cap
    res = ph.emission.sound_power_in_situ(
        _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
        background_levels=background,
    )  # fmt: skip
    expected_edge = -10.0 * math.log10(1.0 - 10.0**-0.6)
    worst = max(
        abs(float(res.background_correction[1, 3]) - expected_edge),
        abs(float(res.background_correction[2, 5]) - 1.3),
    )
    flagged = not bool(res.background_requirement_met[5]) and bool(
        res.background_requirement_met[3]
    )
    return exact(
        0.0,
        worst if flagged else float("inf"),
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="K1(6 dB) = 1.2563 dB, K1(2 dB) = 1.3 dB, 4 kHz flagged",
    )


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. 11 vs ISO 3741:2010 Eq. 21",
    "In situ comparison plus C2 equals the reverberation-room comparison (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_eq11_vs_iso3741() -> Outcome:
    with warnings.catch_warnings():  # four positions trip the ISO 3741 advisory
        warnings.simplefilter("ignore", ph.emission.SoundPowerWarning)
        room = ph.emission.sound_power_comparison(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS,
            frequencies=_ISO3747_FREQS, temperature_c=20.0, static_pressure_kpa=100.0,
        )  # fmt: skip
    with _no_background_levels():
        res = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
            temperature_c=20.0, static_pressure_kpa=100.0,
        )  # fmt: skip
    worst = float(
        np.max(
            np.abs(
                res.sound_power_level_at_reference_conditions - room.sound_power_level
            )
        )
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="0 dB difference",
    )


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. 12 / Eq. 20",
    "m identical reference-source locations collapse to Eq. 11 / Eq. 19 (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_locations_collapse() -> Outcome:
    events = np.repeat(_ISO3747_ST[:, None, :], 5, axis=1)
    with _no_background_levels():
        one = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS
        )
        three = ph.emission.sound_power_in_situ(
            _ISO3747_ST,
            np.stack([_ISO3747_RSS] * 3),
            np.stack([_ISO3747_LW_RSS] * 3),
            frequencies=_ISO3747_FREQS,
        )
        one_j = ph.emission.sound_energy_in_situ(
            events, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS
        )
        two_j = ph.emission.sound_energy_in_situ(
            events,
            np.stack([_ISO3747_RSS] * 2),
            _ISO3747_LW_RSS,
            frequencies=_ISO3747_FREQS,
        )
    worst = max(
        float(np.max(np.abs(three.sound_power_level - one.sound_power_level))),
        float(np.max(np.abs(two_j.sound_energy_level - one_j.sound_energy_level))),
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="0 dB difference",
    )


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. 15 / Eq. 17",
    "N events one at a time and one measurement over N events agree (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_event_forms() -> Outcome:
    n_events = 8
    with _no_background_levels():
        one_at_a_time = ph.emission.sound_energy_in_situ(
            np.repeat(_ISO3747_ST[:, None, :], n_events, axis=1),
            _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS,
        )  # fmt: skip
        encompassing = ph.emission.sound_energy_in_situ(
            _ISO3747_ST + 10.0 * math.log10(n_events),
            _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS, n_events=n_events,
        )  # fmt: skip
    worst = float(
        np.max(
            np.abs(encompassing.sound_energy_level - one_at_a_time.sound_energy_level)
        )
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="0 dB difference",
    )


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Annex C",
    "C2 at 101.325 kPa and 23.0 degC is 15 lg(296.15/296) = 0.003 300 dB (theta_ref = 296 K)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_c2_reference_conditions() -> Outcome:
    with _no_background_levels():
        res = ph.emission.sound_power_in_situ(
            _ISO3747_ST, _ISO3747_RSS, _ISO3747_LW_RSS, frequencies=_ISO3747_FREQS
        )
    expected = 15.0 * math.log10(296.15 / 296.0)
    return exact(expected, float(res.c2), unit="dB", places=6)


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. C.2",
    "Static pressure at 500 m, 101.325 (1 - 2.2560e-5 x 500)^5.2553 kPa",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_altitude_pressure() -> Outcome:
    expected = 101.325 * (1.0 - 2.2560e-5 * 500.0) ** 5.2553
    computed = ph.emission.static_pressure_from_altitude(500.0)
    return exact(expected, computed, unit="kPa", places=4)


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Table D.1 / Eq. D.1",
    "LWA of a flat 90 dB octave spectrum, 63 Hz to 8 kHz, with the printed Ck",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_a_weighted_total() -> Outcome:
    freqs = np.array([63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0])
    ck = np.array([-26.2, -16.1, -8.6, -3.2, 0.0, 1.2, 1.0, -1.1])  # Table D.1
    flat = np.full((3, freqs.size), 80.0)
    lw_rss = np.full(freqs.size, 90.0)
    # Equal levels for both sources: LW = LW(RSS) = 90 dB in every band.
    with _no_background_levels():
        res = ph.emission.sound_power_in_situ(flat, flat, lw_rss, frequencies=freqs)
    expected = 90.0 + 10.0 * math.log10(float(np.sum(10.0 ** (0.1 * ck))))
    return exact(expected, float(res.sound_power_level_a), unit="dB", places=4)


@register(
    "Intensity & sound power",
    "ISO 3747:2010 Eq. A.1",
    "Excess over the spherical free field Lp = LW - 11 - 20 lg(r/r0): a level 7 dB above it reads dLf = 7 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso3747_excess_level() -> Outcome:
    lw, r = 92.0, 4.0
    free = lw - 11.0 - 20.0 * math.log10(r)
    computed = ph.emission.excess_sound_pressure_level(free + 7.0, lw, r)
    return exact(7.0, float(computed), unit="dB", places=6)


# ---------------------------------------------------------------------------
# ISO 9295:2015, sound power in the 16 kHz octave band. Oracle: UNE-EN ISO
# 9295:2015, the Spanish adoption of ISO 9295:2015 unchanged, Tables 1 and 2 on
# PDF pages 15 and 16 (printed folios 15 and 16), read on the page. The tables
# are Annex A rounded to four decimals with the temperature converted as
# theta + 273.16 K; the library converts with 273.15 K, which moves 61 of the
# correctly printed cells by one unit of the fourth decimal and none by more.
# 43 cells are misprinted, each a 0 of Annex A set as another digit
# (docs/ERRATA.md); the rows below pin the others and name those.
# Formulae (4) to (10) print no worked example and are pinned in closed form.
# ---------------------------------------------------------------------------
_ISO9295_TABLES = {
    1: (ref.ISO9295_TABLE_1_NP_PER_M, ref.ISO9295_TABLE_1_TEMPERATURES_C),
    2: (ref.ISO9295_TABLE_2_NP_PER_M, ref.ISO9295_TABLE_2_TEMPERATURES_C),
}
_ISO9295_THIRDS = np.array([12500.0, 16000.0, 20000.0])
#: The narrow no-break space ISO 80000-1 digit groups are held together with.
_NNBSP = "\u202f"


def _iso9295_cells(table: int) -> list[tuple[float, float, float, float]]:
    """The printed cells of one table: (Hz, degC, %, alpha as printed)."""
    rows, temperatures = _ISO9295_TABLES[table]
    columns = [(t, rh) for t in temperatures for rh in ref.ISO9295_HUMIDITIES_PERCENT]
    return [
        (frequency, t, rh, printed)
        for frequency, row in zip(ref.ISO9295_FREQUENCIES_HZ, rows, strict=True)
        for (t, rh), printed in zip(columns, row, strict=True)
    ]


def _iso9295_at_table_conversion(frequency: float, t: float, rh: float) -> float:
    """Annex A as the tables were computed: T = theta + 273.16 K, 101.325 kPa."""
    f2, bracket = _pure_tone_terms(
        np.asarray([frequency]), t + ref.ISO9295_TABLE_KELVIN_OFFSET, rh, 101.325
    )
    return float((f2 * bracket)[0])


def _iso9295_printed_cells(table: int) -> Outcome:
    """Every cell of one table the page prints correctly, to its four decimals."""
    cells = [
        cell
        for cell in _iso9295_cells(table)
        if (table, *cell[:3]) not in ref.ISO9295_MISPRINTED_CELLS
    ]
    worst = max(
        (
            _iso9295_at_table_conversion(f, t, rh) - printed
            for f, t, rh, printed in cells
        ),
        key=abs,
    )
    return numeric(
        0.0,
        worst,
        5e-5,
        unit="Np/m",
        places=6,
        cells=len(cells),
        printed=cell_print([cell[3] for cell in cells]),
    )


def _iso9295_zero_set_as_digit_before(annex_a: float) -> float | None:
    """Annex A to four decimals with its first trailing 0 set as the digit before.

    0.027 0 becomes 0.027 7 and 0.030 0 becomes 0.033 0: the one pattern the
    errata entry registers for all 43 misprints. ``None`` for a value that
    does not end in 0, which no misprinted cell can be.
    """
    decimals = f"{annex_a:.4f}".split(".")[1]
    kept = decimals.rstrip("0")
    if len(kept) == len(decimals) or not kept:
        return None
    first_zero = len(kept)
    pattern = decimals[:first_zero] + kept[-1] + decimals[first_zero + 1 :]
    return int(pattern) / 1e4


def _iso9295_misprints(table: int) -> Outcome:
    """The misprinted cells of one table as the page prints them.

    The expected side is what the page prints in each cell; the check counts
    the cells where that print is the library's Annex A (at the tables'
    theta + 273.16 K) with its first trailing 0 set as the digit before it,
    the pattern docs/ERRATA.md registers. A change to Annex A or to the
    transcription breaks the count.
    """
    printed = {
        (table, f, t, rh): value
        for f, t, rh, value in _iso9295_cells(table)
        if (table, f, t, rh) in ref.ISO9295_MISPRINTED_CELLS
    }
    matching = sum(
        1
        for cell, value in printed.items()
        if _iso9295_zero_set_as_digit_before(ref.ISO9295_MISPRINTED_CELLS[cell][1])
        == value
        and abs(
            _iso9295_at_table_conversion(*cell[1:])
            - ref.ISO9295_MISPRINTED_CELLS[cell][1]
        )
        <= 5e-5
    )

    def name(cell: tuple[int, float, float, float]) -> str:
        hertz = f"{int(cell[1]):,}".replace(",", _NNBSP)
        text = ref.ISO9295_MISPRINTED_CELLS[cell][0].replace(" ", _NNBSP)
        return f"{hertz} Hz, {cell[2]:g} degC, {cell[3]:g} %: {text}"

    return count(
        matching,
        len(printed),
        subject="printed cells that are Annex A with a 0 set as the digit before it",
        expected_label="; ".join(name(cell) for cell in printed),
    )


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Table 1 (UNE-EN ISO 9295:2015, PDF page 15, printed folio 15)",
    "Air absorption alpha in Np/m, 18 degC to 22 degC, 40 % to 60 %, 10\u202f000 Hz "
    "to 22\u202f400 Hz: Annex A at theta + 273.16 K, to the four decimals printed, "
    "in the 303 cells the table prints correctly",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso9295_table1() -> Outcome:
    return _iso9295_printed_cells(1)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Table 2 (UNE-EN ISO 9295:2015, PDF page 16, printed folio 16)",
    "Air absorption alpha in Np/m, 23 degC to 27 degC, 40 % to 60 %, 10\u202f000 Hz "
    "to 22\u202f400 Hz: Annex A at theta + 273.16 K, to the four decimals printed, "
    "in the 278 cells the table prints correctly",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso9295_table2() -> Outcome:
    return _iso9295_printed_cells(2)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Table 1 (UNE-EN ISO 9295:2015, PDF page 15, printed folio 15)",
    "The 9 cells Table 1 misprints (docs/ERRATA.md), as printed: each is Annex A "
    "at theta + 273.16 K with its first trailing 0 set as the digit before it",
    basis=Basis.RECORD,
)
def _chk_iso9295_table1_misprints() -> Outcome:
    return _iso9295_misprints(1)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Table 2 (UNE-EN ISO 9295:2015, PDF page 16, printed folio 16)",
    "The 34 cells Table 2 misprints (docs/ERRATA.md), as printed: each is Annex A "
    "at theta + 273.16 K with its first trailing 0 set as the digit before it",
    basis=Basis.RECORD,
)
def _chk_iso9295_table2_misprints() -> Outcome:
    return _iso9295_misprints(2)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Annex A / Tables 1 and 2",
    "The library's air absorption at the tables' conversion theta + 273.16 K "
    "against the 581 correctly printed cells, each to half a unit of its fourth "
    "decimal",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso9295_library_conversion() -> Outcome:
    # The library converts with theta + 273.15 K, so it is asked for the
    # temperature 0.01 degC above each column to stand at the 273.16 K the
    # tables were computed with (docs/ERRATA.md); at its own conversion 61 of
    # the 581 cells move by one unit of the fourth decimal and none by more
    # than 6.3e-5 Np/m, a property of the tables rather than of Annex A.
    offset = ref.ISO9295_TABLE_KELVIN_OFFSET - 273.15
    worst = 0.0
    cells = []
    for table in _ISO9295_TABLES:
        for f, t, rh, printed in _iso9295_cells(table):
            if (table, f, t, rh) in ref.ISO9295_MISPRINTED_CELLS:
                continue
            alpha = ph.emission.air_absorption_np_per_m(
                f, temperature_c=t + offset, relative_humidity_percent=rh
            )
            cells.append(printed)
            worst = max(worst, float(alpha) - printed, key=abs)
    return numeric(
        0.0,
        worst,
        5e-5,
        unit="Np/m",
        places=6,
        cells=len(cells),
        printed=cell_print(cells),
    )


def _closed_forms(
    expected: dict[str, float], computed: dict[str, float], *, unit: str = ""
) -> Outcome:
    """Named closed forms against the library, at machine rounding.

    The row reports the value of the largest relative departure, judged at
    machine rounding of its own expected value.
    """
    worst = max(expected, key=lambda name: abs(computed[name] / expected[name] - 1.0))
    return exact(
        expected[worst],
        computed[worst],
        unit=unit,
        places=9,
        expected_label="; ".join(f"{k} = {v:.9g}" for k, v in expected.items()),
        computed_label="; ".join(f"{k} = {v:.9g}" for k, v in computed.items()),
    )


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formulae (4) and (5)",
    "Room absorption coefficient and room constant from the reverberation time, "
    "V = 200 m3, S = 210 m2, T = 0.70 s: alpha_room = 1 - exp(-0.16 V/(S T)), "
    "R = S alpha_room / (1 - alpha_room) (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_eyring_room_constant() -> Outcome:
    volume, surface, time = 200.0, 210.0, 0.70
    alpha_room = 1.0 - math.exp(-0.16 * volume / (surface * time))
    alpha = ph.emission.room_absorption_coefficient(
        time, volume=volume, surface_area=surface
    )
    room = ph.emission.room_constant_from_reverberation_time(
        time, volume=volume, surface_area=surface
    )
    return _closed_forms(
        {
            "alpha_room": alpha_room,
            "R (m2)": surface * alpha_room / (1.0 - alpha_room),
        },
        {"alpha_room": float(alpha), "R (m2)": float(room)},
    )


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formula (7)",
    "Room constant from the air absorption, 8 alpha V / (1 - 8 alpha V / S), "
    "at 16 kHz, 23 degC, 50 %, V = 200 m3, S = 210 m2 (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_air_room_constant() -> Outcome:
    alpha = float(
        ph.emission.air_absorption_np_per_m(
            16000.0, temperature_c=23.0, relative_humidity_percent=50.0
        )
    )
    expected = 8.0 * alpha * 200.0 / (1.0 - 8.0 * alpha * 200.0 / 210.0)
    room = ph.emission.room_constant_from_air_absorption(
        [16000.0],
        volume=200.0,
        surface_area=210.0,
        temperature_c=23.0,
        relative_humidity_percent=50.0,
    )
    return exact(expected, float(room[0]), unit="m2", places=4)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formula (6) / 10.1",
    "LW = Lp(ST) - 10 lg(4/R) + C1 + C2: R = 40 m2 raises Lp = 60 dB by 10 dB, "
    "plus the C1 and C2 of ISO 3741 at 23 degC and 101.325 kPa and at 30 degC and "
    "90 kPa",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_direct_level() -> Outcome:
    def corrections(theta: float, pressure_kpa: float) -> float:
        pressure = -10.0 * math.log10(pressure_kpa / 101.325)
        kelvin = 273.15 + theta
        c1 = pressure + 5.0 * math.log10(kelvin / 314.0)
        c2 = pressure + 15.0 * math.log10(kelvin / 296.0)
        return c1 + c2

    cases = {"23 degC, 101.325 kPa": (23.0, 101.325), "30 degC, 90 kPa": (30.0, 90.0)}
    expected = {name: 70.0 + corrections(*state) for name, state in cases.items()}
    computed = {
        name: (
            float(
                ph.emission.high_frequency_sound_power(
                    [60.0, 58.0, 55.0],
                    frequencies=_ISO9295_THIRDS,
                    room_constant=40.0,
                    temperature_c=theta,
                    static_pressure_kpa=pressure_kpa,
                ).sound_power_level[0]
            )
        )
        for name, (theta, pressure_kpa) in cases.items()
    }
    worst = max(cases, key=lambda name: abs(computed[name] - expected[name]))
    return exact(expected[worst], computed[worst], unit="dB", places=6)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formulae (8) and (9)",
    "Reference source: LW(FAR) - Lp(FAR) + Lp(ST), and 10 lg(Delta F / 1 Hz) "
    "more for a tone read with a 10 Hz noise bandwidth",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_comparison() -> Outcome:
    broadband = ph.emission.high_frequency_sound_power_comparison(
        [55.0], frequencies=[16000.0],
        reference_pressure_levels=[45.0], reference_sound_power_levels=[50.0],
    )  # fmt: skip
    tonal = ph.emission.high_frequency_sound_power_comparison(
        [55.0], frequencies=[16000.0],
        reference_pressure_levels=[45.0], reference_sound_power_levels=[50.0],
        noise_bandwidth_hz=10.0,
    )  # fmt: skip
    c2 = 15.0 * math.log10(296.15 / 296.0)
    return _closed_forms(
        {"Formula (8)": 60.0 + c2, "Formula (9)": 70.0 + c2},
        {
            "Formula (8)": float(broadband.sound_power_level[0]),
            "Formula (9)": float(tonal.sound_power_level[0]),
        },
        unit="dB",
    )


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formulae (2) and (3)",
    "Moving microphone: Delta f = 2 f v / c at 16 kHz, 0.4 m/s, 345 m/s, and "
    "three equal sidebands summing to 10 lg 3 above one",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_tone_under_moving_microphone() -> Outcome:
    bandwidth = ph.emission.min_analyzer_bandwidth(
        16000.0, microphone_speed_m_s=0.4, speed_of_sound=345.0
    )
    total = ph.emission.tone_level_from_sidebands([50.0, 50.0, 50.0])
    return _closed_forms(
        {
            "Delta f (Hz)": 2.0 * 16000.0 * 0.4 / 345.0,
            "Ltot (dB)": 50.0 + 10.0 * math.log10(3.0),
        },
        {"Delta f (Hz)": float(bandwidth), "Ltot (dB)": float(total)},
    )


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Formula (10)",
    "Free-field absorption correction K_alpha = r alpha at r = 4 m, alpha in dB/m "
    "(8.686 times Annex A), and none at r = 2 m",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso9295_free_field_correction() -> Outcome:
    alpha = ph.emission.air_absorption_np_per_m(
        _ISO9295_THIRDS, temperature_c=23.0, relative_humidity_percent=50.0
    )
    beyond = ph.emission.free_field_absorption_correction(
        _ISO9295_THIRDS,
        radius=4.0,
        temperature_c=23.0,
        relative_humidity_percent=50.0,
    )
    at_two = ph.emission.free_field_absorption_correction(
        _ISO9295_THIRDS,
        radius=2.0,
        temperature_c=23.0,
        relative_humidity_percent=50.0,
    )
    worst = max(
        float(np.max(np.abs(beyond - 4.0 * 8.686 * alpha))),
        float(np.max(np.abs(at_two))),
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="0 dB difference",
    )


#: ISO 9295:2015 Table 3 as printed: (noise from 125 Hz to 8 kHz, noise in the
#: 16 kHz octave) -> the levels to determine, in the words of the
#: identifiers ``high_frequency_levels_to_determine`` returns.
_ISO9295_TABLE_3: tuple[
    tuple[
        tuple[
            Literal["broadband", "narrowband", "none"],
            Literal["none", "broadband", "discrete_tone", "multiple_tones"],
        ],
        tuple[str, ...],
    ],
    ...,
] = (
    (("broadband", "none"), ("a_weighted_sound_power_level",)),
    (
        ("broadband", "broadband"),
        ("a_weighted_sound_power_level", "one_third_octave_band_levels"),
    ),
    (
        ("broadband", "discrete_tone"),
        ("a_weighted_sound_power_level", "tone_level_and_frequency"),
    ),
    (
        ("broadband", "multiple_tones"),
        ("a_weighted_sound_power_level", "tone_levels_within_10_db"),
    ),
    (("none", "discrete_tone"), ("tone_level_and_frequency",)),
    (("none", "multiple_tones"), ("tone_levels_within_10_db",)),
)


@register(
    "Intensity & sound power",
    "ISO 9295:2015 Table 3 (UNE-EN ISO 9295:2015, PDF page 24, printed folio 24)",
    "The sound power levels to determine for each type of noise: the six rows, "
    "from the A-weighted level alone to the tones within 10 dB of the highest",
    basis=Basis.RECORD,
)
def _chk_iso9295_table3() -> Outcome:
    matching = sum(
        1
        for (below, octave), levels in _ISO9295_TABLE_3
        if ph.emission.high_frequency_levels_to_determine(
            noise_125_hz_to_8_khz=below, noise_16_khz_octave=octave
        )
        == levels
    )
    return count(matching, len(_ISO9295_TABLE_3), subject="rows of Table 3")


# ---------------------------------------------------------------------------
# ISO 5136:2003, sound power radiated into a duct by fans (in-duct method)
# ---------------------------------------------------------------------------
@register(
    "Intensity & sound power",
    "ISO 5136:2003 Table D.1",
    "C3,4 of the sampling tube for d = 0.5 m at U = +/-5, +/-15, +/-30 m/s, 27 bands",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso5136_table_d1() -> Outcome:
    """All 162 printed cells against Eq. (7) with the Table A.4 coefficients.

    The table prints to 0.1 dB, so the budget is half of that. The widest
    gap is the 4 000 Hz row at U = +5 m/s, where the polynomial gives 6.151 dB
    against a printed 6.2, which is 0.049 dB and only just inside the budget.
    """
    worst = 0.0
    for band, row in zip(ref.ISO5136_BANDS, ref.ISO5136_TABLE_D1, strict=True):
        for velocity, printed in zip(ref.ISO5136_TABLE_D1_VELOCITIES, row, strict=True):
            computed = float(
                ph.emission.flow_modal_correction(
                    [float(band)], velocity, ref.ISO5136_ANNEX_D_DIAMETER
                )[0]
            )
            worst = max(worst, abs(computed - printed))
    n = len(ref.ISO5136_BANDS) * len(ref.ISO5136_TABLE_D1_VELOCITIES)
    return numeric(
        0.0,
        worst,
        ref.ISO5136_TABLE_D1_TOLERANCE_DB,
        unit="dB",
        places=3,
        expected_label=f"{n} tabulated values reproduced to the printed 0.1 dB",
        computed_label=f"max absolute deviation {worst:.3f} dB",
        cells=n,
        printed=cell_print(ref.ISO5136_TABLE_D1),
    )


@register(
    "Intensity & sound power",
    "ISO 5136:2003 Eqs (D.2)/(D.3)",
    "Worked example: C3,4 = (1.85 + 0.038 U) dB at 1 kHz, U = +15 and -15 m/s",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso5136_annex_d_example() -> Outcome:
    """The two framed cells of the example, to the exact product.

    1.85 + 0.038 x 15 = 2.42 dB (printed "approx. 2,4") and
    1.85 + 0.038 x (-15) = 1.28 dB (printed "approx. 1,3").
    """
    worst = 0.0
    for velocity, _printed in (ref.ISO5136_ANNEX_D_OUTLET, ref.ISO5136_ANNEX_D_INLET):
        exact_value = ref.ISO5136_ANNEX_D_A0 + ref.ISO5136_ANNEX_D_A1 * velocity
        computed = float(
            ph.emission.flow_modal_correction(
                [ref.ISO5136_ANNEX_D_FREQUENCY], velocity, ref.ISO5136_ANNEX_D_DIAMETER
            )[0]
        )
        worst = max(worst, abs(computed - exact_value))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label="2.42 dB at +15 m/s and 1.28 dB at -15 m/s reproduced",
        computed_label=f"max absolute deviation {residue_text(worst, 'dB', '.1e')}",
    )


@register(
    "Intensity & sound power",
    "ISO 5136:2003 Eq. (8)",
    "Nose-cone / foam-ball correction 10 lg[1/(1 - U/c)^2] at U = 20 m/s, c = 340 m/s",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso5136_eq8() -> Outcome:
    """The convective term written out: -20 lg(1 - 20/340) = 0.52658 dB."""
    expected = -20.0 * math.log10(1.0 - 20.0 / ref.ISO5136_C_NORMAL)
    computed = float(
        ph.emission.flow_modal_correction(
            [1000.0], 20.0, ref.ISO5136_ANNEX_D_DIAMETER, shield="nose-cone"
        )[0]
    )
    return exact(expected, computed, unit="dB", places=5)


@register(
    "Intensity & sound power",
    "ISO 5136:2003 Eq. (12)",
    "Plane-wave relation LW - Lp = 10 lg(S/S0) - 10 lg(rho c/400), d = 0.5 m",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso5136_eq12() -> Outcome:
    """The two terms of Eq. (12) written out against the result's own rho c.

    S = pi x 0.5^2 / 4 = 0.196350 m^2, 10 lg S = -7.0697 dB; the duct air at
    20 degC and 101.325 kPa has rho c = 413.25 N s/m^3 (1.2041 kg/m^3 times
    343.20 m/s), so the impedance term is -0.1416 dB and the whole bracket
    -7.2113 dB.

    Half of this row is an oracle and half is an invariant, and the two should
    not be confused. What Eq. (12) prints is the shape of the bracket and the
    two reference quantities in it, S0 = 1 m^2 and (rho c)0 = 400 N s/m^3;
    those are read from the standard and this row pins them. What the standard
    does not print is any formula for the density and the speed of sound of
    the duct air: Table 1 names both as properties of the duct and leaves them
    to the user. So the rho and c below are the library's own engineering
    choice restated, not an independent reading, and that half of the row
    checks that the module wires its own air model into Eq. (12) correctly,
    nothing more.
    """
    res = ph.emission.sound_power_in_duct(
        np.full((3, 1), 80.0),
        frequencies=[1000.0],
        duct_diameter_m=ref.ISO5136_ANNEX_D_DIAMETER,
        flow_velocity=0.0,
    )
    area = math.pi * ref.ISO5136_ANNEX_D_DIAMETER**2 / 4.0
    rho = 101325.0 / (287.05 * 293.15)
    c = 20.05 * math.sqrt(273.0 + 20.0)
    expected = 10.0 * math.log10(area / ref.ISO5136_S0) - 10.0 * math.log10(
        rho * c / ref.ISO5136_RHO_C_0
    )
    computed = float(res.sound_power_level[0] - res.corrected_pressure_level[0])
    return exact(expected, computed, unit="dB", places=4)


@register(
    "Intensity & sound power",
    "ISO 5136:2003 Table 2 / Table 3",
    "Reproducibility sigma_R per band, 50 Hz to 10 kHz, and the extrapolated 12.5 to 20 kHz",
    basis=Basis.RECORD,
)
def _chk_iso5136_table_2() -> Outcome:
    """Every band of the two tables, the ranges of Table 2 unrolled."""
    expected: dict[int, float] = {}
    for low, high, sigma in ref.ISO5136_TABLE_2_SIGMA_R:
        expected.update(
            (band, sigma) for band in ref.ISO5136_BANDS if low <= band <= high
        )
    expected.update(dict(ref.ISO5136_TABLE_3_SIGMA_R))
    bands = [float(band) for band in ref.ISO5136_BANDS]
    computed = ph.emission.in_duct_reproducibility(bands)
    worst = max(
        abs(float(value) - expected[band])
        for band, value in zip(ref.ISO5136_BANDS, computed, strict=True)
    )
    return numeric(
        0.0,
        worst,
        0.0,
        unit="dB",
        places=3,
        expected_label=f"{len(expected)} tabulated values of sigma_R reproduced",
        computed_label=f"max absolute deviation {worst:.3f} dB",
    )


@register(
    "Intensity & sound power",
    "ISO 5136:2003 Annex C Table C.1",
    "A-weighting C_j of the 27 bands, read back as LWA - LW of one band at a time",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso5136_table_c1() -> Outcome:
    """Eq. (C.1) on a single band is LW + C_j, so the difference is the table."""
    worst = 0.0
    for band, cj in zip(ref.ISO5136_BANDS, ref.ISO5136_TABLE_C1, strict=True):
        res = ph.emission.sound_power_in_duct(
            [80.0],
            frequencies=[float(band)],
            duct_diameter_m=ref.ISO5136_ANNEX_D_DIAMETER,
            flow_velocity=0.0,
        )
        worst = max(
            worst, abs(res.sound_power_level_a - float(res.sound_power_level[0]) - cj)
        )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=9,
        expected_label=f"{len(ref.ISO5136_TABLE_C1)} tabulated values of C_j reproduced",
        computed_label=f"max absolute deviation {residue_text(worst, 'dB', '.1e')}",
    )


# ---------------------------------------------------------------------------
# ISO 8297:1994: sound power levels of multisource industrial plants.
#
# The standard prints no worked example, so no printed number anchors the whole
# chain. What it does print is checked: its three tables, the bound of NOTE 11
# on the proximity term, and, through the SAE ARP 866A transcription shared
# with ECAC Doc 29 Appendix D, the ISO 3891 coefficients its Table 3 cites. The
# rest is closed form: the area term of a circular contour is the hemisphere
# over it, so a point source on the ground gives its own power back as the
# microphones come down to the ground (h -> 0), and 10 lg((R^2 + R h)/(R^2 +
# h^2)) more at a height h.
# ---------------------------------------------------------------------------

_PLANT_OCTAVES = (63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)


@register(
    "Intensity & sound power",
    "ISO 3891:1978 Annex A Table 9 (ISO 8297:1994 10.7)",
    "alpha at 15 °C and 70 % in the octave-centre bands 63 Hz to 8 kHz by the "
    "weather path of ISO 8297 10.7, through the shared SAE ARP 866A "
    "transcription, against ISO 3891 Table 9 (printed in dB/100 m to one "
    "decimal); ISO 8297 Table 3 prints other values at 125 Hz, 4 kHz and 8 kHz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8297_air_absorption_iso3891() -> Outcome:
    # Table 3 prints alpha "taken from ISO 3891" and asks for the value at the
    # measured weather when it differs; the weather path evaluates ISO 3891
    # Annex A at the one-third-octave band centred on each octave. ISO 3891
    # Table 9 (PDF page 19, printed p. 16) prints that coefficient, 15 degC
    # column, to one decimal in dB/100 m, and is the source of every expected
    # value here; the row of ISO 8297 Table 3 is its own check below.
    tables = aircraft_test_data("iso3891_tables_data")
    column = tables.TEMPERATURES_C.index(15.0)
    printed = {
        f"{f:g} Hz": float(tables.TABLE_9[tables.FREQUENCIES_HZ.index(f)][column])
        / 100.0
        for f in _PLANT_OCTAVES
    }
    alpha = ph.emission.plant_air_absorption_db_per_m(
        _PLANT_OCTAVES, temperature_c=15.0, relative_humidity_percent=70.0
    )
    computed = {
        f"{f:g} Hz": float(a) for f, a in zip(_PLANT_OCTAVES, alpha, strict=True)
    }
    worst = max(printed, key=lambda name: abs(computed[name] - printed[name]))
    return numeric(printed[worst], computed[worst], 5e-4, unit="dB/m", places=5)


@register(
    "Intensity & sound power",
    "ISO 8297:1994 Table 3",
    "alpha at 15 °C and 70 % by ISO 3891 Annex A, to the printed digit, in the five "
    "rows it reproduces (63 Hz, 250 Hz to 2 kHz; 125 Hz, 4 kHz and 8 kHz are "
    "printed otherwise, see the guide)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8297_table_3() -> Outcome:
    rows = (63.0, 250.0, 500.0, 1000.0, 2000.0)
    table = dict(ref.ISO8297_TABLE_3)
    alpha = ph.emission.plant_air_absorption_db_per_m(
        rows, temperature_c=15.0, relative_humidity_percent=70.0
    )
    # Half a unit of each printed cell: 0 at 63 Hz, 0.01 at 2 kHz, three decimals between.
    half_unit = {63.0: 0.5, 250.0: 5e-4, 500.0: 5e-4, 1000.0: 5e-4, 2000.0: 5e-3}
    got = dict(zip(rows, (float(a) for a in alpha), strict=True))
    worst = max(rows, key=lambda f: abs(got[f] - table[f]) / half_unit[f])
    return numeric(table[worst], got[worst], half_unit[worst], unit="dB/m", places=5)


@register(
    "Intensity & sound power",
    "ISO 8297:1994 10.5 NOTE 11",
    "Proximity term lg(d/(4 sqrt(Sp))) at the two ends 0.5 and 0.05 of 9.1.1 a), "
    "to the printed decimal: -0.9 dB and -1.9 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_iso8297_note_11() -> Outcome:
    area = 10_000.0
    computed: dict[str, float] = {}
    for ratio in ref.ISO8297_NOTE_11_RATIOS:
        res = ph.emission.plant_sound_power(
            [[70.0]], frequencies=[1000.0], measurement_area_m2=4.0 * area,
            contour_length_m=800.0, microphone_height_m=5.0,
            mean_distance_m=ratio * math.sqrt(area), plant_area_m2=area,
        )  # fmt: skip
        computed[f"d/sqrt(Sp) = {ratio:g}"] = float(res.near_field_term_db)
    expected = {
        f"d/sqrt(Sp) = {ratio:g}": value
        for ratio, value in zip(
            ref.ISO8297_NOTE_11_RATIOS, ref.ISO8297_NOTE_11_DB, strict=True
        )
    }
    worst = max(expected, key=lambda name: abs(computed[name] - expected[name]))
    return numeric(expected[worst], computed[worst], 0.05, unit="dB", places=4)


@register(
    "Intensity & sound power",
    "ISO 8297:1994 Table 2",
    "Background correction at differences of 6 to 10 dB and at 12 dB, read through "
    "plant_background_correction",
    basis=Basis.RECORD,
)
def _chk_iso8297_table_2() -> Outcome:
    expected = {f"{d} dB": c for d, c in ref.ISO8297_TABLE_2} | {"12 dB": 0.0}
    computed = {
        f"{d} dB": float(ph.emission.plant_background_correction(float(d)))
        for d in (*(row[0] for row in ref.ISO8297_TABLE_2), 12)
    }
    return record(expected, computed, unit="dB")


@register(
    "Intensity & sound power",
    "ISO 8297:1994 Table 1",
    "Uncertainty of the method, 95 % interval (lower, upper), at the four printed "
    "ratios d/sqrt(Sp)",
    basis=Basis.RECORD,
)
def _chk_iso8297_table_1() -> Outcome:
    expected: dict[str, float] = {}
    computed: dict[str, float] = {}
    for ratio, lower, upper in ref.ISO8297_TABLE_1:
        got = ph.emission.plant_method_uncertainty(ratio)
        expected |= {f"{ratio:g} lower": lower, f"{ratio:g} upper": upper}
        computed |= {f"{ratio:g} lower": got[0], f"{ratio:g} upper": got[1]}
    return record(expected, computed, unit="dB")


@register(
    "Intensity & sound power",
    "ISO 8297:1994 10.4 / 10.8",
    "Point source on the ground at the centre of a circular contour: L_W(ISO 8297) "
    "- L_W(source) = 10 lg((R^2 + R h)/(R^2 + h^2)), 0 as h tends to 0 (closed "
    "form, R = 150 m, h = 5 m)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso8297_point_source() -> Outcome:
    source_lw, radius, height = 120.0, 150.0, 5.0
    lp = source_lw - 10.0 * math.log10(2.0 * math.pi * (radius**2 + height**2))
    # d = 4 sqrt(Sp) sets the proximity term to 0 and alpha is 0 at 63 Hz, so
    # the area term alone carries the level on the rim to the power. The rim
    # is the circle itself, its area and length in closed form, so the row is
    # held to machine rounding.
    res = ph.emission.plant_sound_power(
        np.full((24, 1), lp), frequencies=[63.0], measurement_area_m2=math.pi * radius**2,
        contour_length_m=2.0 * math.pi * radius, microphone_height_m=height,
        mean_distance_m=40.0, plant_area_m2=100.0,
    )  # fmt: skip
    expected = 10.0 * math.log10(
        (radius**2 + radius * height) / (radius**2 + height**2)
    )
    return exact(
        expected,
        float(res.sound_power_level[0]) - source_lw,
        scale=120.0,
        unit="dB",
        places=6,
    )


@register(
    "Intensity & sound power",
    "ISO 8297:1994 9.1.1 b)",
    "Aspect angle of a unit square seen from (0.5; -d): 180 - 2 atan(2 d) degrees at "
    "d = 0.1, 0.5 and 2 (closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso8297_aspect_angle() -> Outcome:
    from phonometry.emission.sound_power_plant import _aspect_angle_deg

    square = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    worst = max(
        abs(
            _aspect_angle_deg(np.array([0.5, -depth]), square)
            - (180.0 - 2.0 * math.degrees(math.atan(2.0 * depth)))
        )
        for depth in (0.1, 0.5, 2.0)
    )
    return exact(
        0.0, worst, scale=ANGLE_SCALE, unit="deg", places=9, expected_label="0 deg"
    )


# ---------------------------------------------------------------------------
# ISO 11200 group: the emission sound pressure level at a work station.
#
# The oracle is ISO 11200:2014 Annex B, four case studies that print every
# intermediate value. Each row below reproduces one printed line through the
# library, so a defect anywhere in the chain fails against the page.
# ---------------------------------------------------------------------------

_WORKSTATION = "Emission sound pressure level (ISO 11200 group)"


def _annex_b_example_2_k3() -> float:
    """K_3 of Table B.2: a work station 1.6 m from the dominating source."""
    surface = 2.0 * math.pi * 1.6**2
    absorption = 0.16 * (11.0 * 8.0 * 4.0) / 1.2
    ratio = ph.emission.environmental_ratio_from_absorption(absorption, surface)
    return float(ph.emission.local_environmental_correction(ratio))


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.2 local environmental correction",
    "K_3A at a work station 1.6 m from the dominating source, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_k3() -> Outcome:
    return numeric(3.7, _annex_b_example_2_k3(), 0.05, unit="dB", places=3)


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.2 emission sound pressure level",
    "L_pA at the work station, the energy mean less K_3A, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_level() -> Outcome:
    readings = np.array([77.5, 76.0, 77.2, 77.7, 75.9])
    mean = float(10.0 * np.log10(np.mean(np.power(10.0, readings / 10.0))))
    level = ph.emission.emission_sound_pressure_level(
        mean, local_correction=_annex_b_example_2_k3()
    )
    return numeric(73.2, float(level), 0.05, unit="dB", places=3)


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.2 expanded uncertainty",
    "U from sigma_R0 = 1.5 dB and sigma_omc = 1.0 dB at k = 1.6, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_uncertainty() -> Outcome:
    sigma = ph.emission.total_standard_deviation(1.5, 1.0)
    return numeric(
        2.9, ph.emission.emission_expanded_uncertainty(sigma), 0.05, unit="dB", places=3
    )


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.3 background-noise correction",
    "K_1A for a 9 dB margin over the background, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_background() -> Outcome:
    k1 = ph.emission.background_noise_correction_at_workstation(79.0, 70.0).correction
    return numeric(0.6, float(k1), 0.05, unit="dB", places=3)


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.3 operating standard deviation",
    "sigma_omc of three readings by Equation (C.1), dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_operating_deviation() -> Outcome:
    # Table B.1 of the same annex divides by N instead and is not reproduced;
    # docs/ERRATA.md records that the two tables disagree.
    got = ph.emission.operating_standard_deviation([79.0, 80.2, 82.9])
    return numeric(2.0, got, 0.05, unit="dB", places=3, printed="2.0")


def _annex_b_example_3_k3() -> float:
    """K_3 of Table B.3: method A.2, from K_2 = 6.5 dB and DI*op,approx = 0.7 dB."""
    ratio = ph.emission.environmental_ratio_from_k2(6.5, 0.7)
    return float(ph.emission.local_environmental_correction(ratio))


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.3 local environmental correction",
    "K_3A of ISO 11202 method A.2 from K_2A = 6.5 dB and DI*op,approx = 0.7 dB, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_workstation_k3_method_a2() -> Outcome:
    return numeric(4.7, _annex_b_example_3_k3(), 0.05, unit="dB", places=3)


@register(
    _WORKSTATION,
    "ISO 11200:2014 Table B.3 accuracy grade",
    "Grade of the method A.2 result for a machine 3 m in its largest dimension",
    basis=Basis.RECORD,
)
def _chk_workstation_grade_method_a2() -> Outcome:
    # The table prints "therefore a grade 3 result is obtained"; ISO 11202:2010
    # A.2.5 sets the margin of Condition (A.6) at 1 dB for 1 m < l_max <= 3 m.
    grade = ph.emission.grade_from_local_correction(
        _annex_b_example_3_k3(), largest_dimension_m=3.0
    )
    return record({"grade": 3.0}, {"grade": 2.0 if grade == "engineering" else 3.0})


@register(
    _WORKSTATION,
    "ISO 11204:2010 A.1.2 the two routes to the ratio z",
    "z from K_2 against z from the absorption area, dimensionless",
    basis=Basis.CLOSED_FORM,
)
def _chk_workstation_ratio_routes() -> Outcome:
    # A.1.2 states the two rest on the same assumptions; under the ISO 3744
    # definition of K_2 they are identically equal, and this is that identity.
    absorption, surface = 47.0, 16.0
    k2 = 10.0 * math.log10(1.0 + 4.0 * surface / absorption)
    return exact(
        float(ph.emission.environmental_ratio_from_absorption(absorption, surface)),
        float(ph.emission.environmental_ratio_from_k2(k2)),
        places=9,
    )
