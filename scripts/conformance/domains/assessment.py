#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Judging a measured noise, and the confidence and consequence of the judgement.

The metrics that turn a level into a verdict: impulsive-sound prominence
(NT ACOU 112 and ISO/PAS 1996-3) and the ANSI S12.2-2019 room-noise ratings.
With them the quantities a verdict is only meaningful against - the hearing
threshold by age and its reference levels (ISO 7029, ISO 389-7), the
measurement uncertainty machinery of the GUM and its Supplement 1, and the
noise-induced hearing loss statistics of ISO 1999.

The ISO 2631-5 multiple-shock whole-body vibration checks and the EN 12354-6
equivalent absorption area close the module: both are assessment quantities
computed from a measured series or a surface list, and both were registered
here in the order the report reads them.
"""

from __future__ import annotations

import dataclasses
import math
import warnings
from typing import TYPE_CHECKING

import numpy as np
import reference_data as ref
from scipy import signal as sg

import phonometry as ph

from ..registry import (
    Basis,
    Outcome,
    cell_print,
    count,
    numeric,
    record,
    register,
    within,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from phonometry.environment import ImpulseOnset
    from phonometry.hearing._real_ear_attenuation import FrequencyRange, Protector
    from phonometry.metrology import UncertaintyResult

_NTA = "Impulsive-sound prominence (NT ACOU 112)"


@register(
    _NTA,
    "NT ACOU 112:2002 Formula 1",
    "Predicted prominence, OR=1000 dB/s, LD=30 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_impulse_prominence() -> Outcome:
    value = float(ph.environment.predicted_prominence(1000.0, 30.0))
    # Formula 1 in closed form, P = 3 lg OR + 2 lg LD: compared at a
    # numerical tolerance.
    closed = 3.0 * math.log10(1000.0) + 2.0 * math.log10(30.0)
    return numeric(closed, value, 1e-9, places=4)


@register(
    _NTA,
    "NT ACOU 112:2002 Formula 2",
    "Adjustment KI to LAeq at prominence P=10",
    basis=Basis.CLOSED_FORM,
)
def _chk_impulse_adjustment() -> Outcome:
    value = float(ph.environment.impulse_adjustment(10.0))
    return numeric(ref.NTACOU112_ADJUSTMENT_P10, value, 1e-9, unit="dB", places=3)


_ISO1996_3 = "Impulsive-sound prominence (ISO/PAS 1996-3)"


def _iso1996_3_ramp_onset() -> ImpulseOnset:
    """Detected onset of a 30 dB LpAF ramp over 0.30 s (dt = 20 ms)."""
    from phonometry.environment.assessment.impulsive_sound import detect_onsets

    dt = 0.02
    pre = np.full(round(0.2 / dt), 40.0)
    rise = 40.0 + 30.0 * (np.arange(1, round(0.3 / dt) + 1) / round(0.3 / dt))
    post = np.full(round(0.3 / dt), 70.0)
    return detect_onsets(np.concatenate([pre, rise, post]), dt)[0]


@register(
    _ISO1996_3,
    "ISO/PAS 1996-3:2022 3.5",
    "Onset rate of a 30 dB ramp over 0.30 s",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso1996_3_onset_rate() -> Outcome:
    return numeric(
        ref.ISO1996_3_RAMP_ONSET_RATE,
        _iso1996_3_ramp_onset().onset_rate,
        1e-6,
        unit="dB/s",
    )


@register(
    _ISO1996_3,
    "ISO/PAS 1996-3:2022 Formula 3",
    "Adjustment KI of the ramp onset",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso1996_3_adjustment() -> Outcome:
    value = float(ph.environment.impulse_adjustment(_iso1996_3_ramp_onset().prominence))
    return numeric(ref.ISO1996_3_RAMP_ADJUSTMENT, value, 1e-6, unit="dB", places=4)


_RN = "Room noise (ANSI S12.2-2019)"


@register(
    _RN,
    "ANSI S12.2-2019 Table 1",
    "NC-40 curve, tangency self-consistency",
    basis=Basis.CLOSED_FORM,
)
def _chk_rn_nc_self() -> Outcome:
    rating = ph.room.noise_criterion(ph.room.nc_curve(40.0)).tangency_rating
    return numeric(ref.ANSIS12_2_NC40_SELF, rating, 1e-9, places=3)


@register(
    _RN,
    "ANSI S12.2-2019 Table D.1",
    "RC-31 Mark II curve, 63 Hz level",
    basis=Basis.CLOSED_FORM,
)
def _chk_rn_rc_curve() -> Outcome:
    return numeric(
        ref.ANSIS12_2_RC31_63HZ,
        float(ph.room.rc_curve(31.0)[2]),
        1e-9,
        places=3,
    )


@register(
    _RN,
    "ANSI S12.2-2019 clause D.4",
    "RC-35 curve, mid-frequency average LMF",
    basis=Basis.CLOSED_FORM,
)
def _chk_rn_rc_lmf() -> Outcome:
    return numeric(
        ref.ANSIS12_2_RC35_LMF,
        ph.room.room_criterion(ph.room.rc_curve(35.0)).lmf,
        1e-9,
        places=3,
    )


_HEAR = "Hearing threshold (ISO 7029 / ISO 389-7)"


@register(
    _HEAR,
    "ISO 7029:2017 Table 1, Annex B, B.2 step 2",
    "Median threshold, male age 60 at 4 kHz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_hearing_median() -> Outcome:
    # B.2 step 2 prints the worked value, 20.21 dB.
    value = float(ph.hearing.age_threshold(60, "male", 0.5).median[8])
    return numeric(
        ref.ISO7029_B2_MEDIAN_MALE_60_4KHZ_DB, value, 0.005, unit="dB", places=2
    )


@register(
    _HEAR,
    "ISO 7029:2017 Table 2, Annex B, B.2 step 4",
    "Upper spread su, male age 60 at 4 kHz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_hearing_spread() -> Outcome:
    # B.2 step 4 prints the worked value, 18.22 dB.
    value = float(ph.hearing.age_threshold(60, "male", 0.5).spread_upper[8])
    return numeric(ref.ISO7029_B2_SU_MALE_60_4KHZ_DB, value, 0.005, unit="dB", places=2)


@register(
    _HEAR,
    "ISO 389-7:2005 Table 1",
    "Free-field reference threshold at 1 kHz",
    basis=Basis.CLOSED_FORM,
)
def _chk_hearing_reference() -> Outcome:
    value = float(ph.hearing.reference_threshold("free")[4])
    return numeric(ref.ISO389_7_REF_FREE_1KHZ, value, 1e-9, unit="dB", places=3)


@register(
    _HEAR,
    "ISO 389-1:1998 Table 1 (coupler, IEC 60303)",
    "RETSPL of the two named earphones at 1 kHz, and the TDH 39 at 125 Hz",
    basis=Basis.RECORD,
)
def _chk_earphone_coupler() -> Outcome:
    printed = {
        "DT 48, 1 kHz": ref.ISO389_1_DT48_1KHZ,
        "TDH 39, 1 kHz": ref.ISO389_1_TDH39_1KHZ,
        "TDH 39, 125 Hz": ref.ISO389_1_TDH39_125HZ,
    }
    computed = {
        "DT 48, 1 kHz": float(
            ph.hearing.earphone_reference_level("DT 48", [1000.0])[0]
        ),
        "TDH 39, 1 kHz": float(
            ph.hearing.earphone_reference_level("TDH 39", [1000.0])[0]
        ),
        "TDH 39, 125 Hz": float(
            ph.hearing.earphone_reference_level("TDH 39", [125.0])[0]
        ),
    }
    return record(printed, computed, unit="dB")


@register(
    _HEAR,
    "ISO 389-1:1998 Table 2 (artificial ear, IEC 60318)",
    "RETSPL of any other supra-aural earphone at 6.3 kHz",
    basis=Basis.CLOSED_FORM,
)
def _chk_earphone_artificial_ear() -> Outcome:
    value = float(ph.hearing.earphone_reference_level("other supra-aural", [6300.0])[0])
    return numeric(ref.ISO389_1_OTHER_6300HZ, value, 1e-9, unit="dB", places=3)


@register(
    _HEAR,
    "ISO 389-1:1998 Clause 3.7 (hearing level against the audiometric zero)",
    "40 dB HL at 4 kHz on a TDH 39 is the reference level plus 40 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_hearing_level_definition() -> Outcome:
    reference = float(ph.hearing.earphone_reference_level("TDH 39", [4000.0])[0])
    value = float(
        ph.hearing.hearing_level_to_coupler_spl([40.0], "TDH 39", frequencies=[4000.0])[
            0
        ]
    )
    return numeric(reference + 40.0, value, 1e-9, unit="dB", places=3)


_GUM = "Measurement uncertainty (GUM / Supplement 1)"


@register(
    _GUM,
    "ISO/IEC Guide 98-3-1 clause 9.2",
    "Combined uncertainty, additive model",
    basis=Basis.CLOSED_FORM,
)
def _chk_gum_additive() -> Outcome:
    quantities = [ph.metrology.Quantity(value=0.0, uncertainty=1.0) for _ in range(4)]
    result = ph.metrology.uncertainty_propagation(
        lambda a, b, c, d: a + b + c + d, quantities
    )
    return numeric(ref.GUM_ADDITIVE_UC, result.combined_uncertainty, 1e-9, places=4)


@register(
    _GUM,
    "ISO/IEC Guide 98-3 Table G.2",
    "Coverage factor, p=0.99, v=16",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_gum_coverage() -> Outcome:
    from phonometry.metrology.uncertainty import coverage_factor

    return numeric(ref.GUM_COVERAGE_K99_16, coverage_factor(0.99, 16), 5e-3, places=3)


@register(
    _GUM,
    "ISO/IEC Guide 98-3 Annex G.4",
    "Welch-Satterthwaite effective dof",
    basis=Basis.CLOSED_FORM,
)
def _chk_gum_welch() -> Outcome:
    quantities = [
        ph.metrology.Quantity(value=0.0, uncertainty=1.0, dof=10) for _ in range(4)
    ]
    result = ph.metrology.uncertainty_propagation(
        lambda a, b, c, d: a + b + c + d, quantities
    )
    return numeric(ref.GUM_WELCH_VEFF, result.effective_dof, 1e-6, places=3)


def _gum_h1_result() -> UncertaintyResult:
    quantities = [
        ph.metrology.Quantity(value=v, uncertainty=unc, dof=dof)
        for v, unc, dof in ref.GUM_H1_INPUTS
    ]
    with warnings.catch_warnings():
        # alphaS and theta are genuinely flat directions at the H.1 estimates.
        warnings.simplefilter("ignore")
        return ph.metrology.uncertainty_propagation(
            lambda ls, d, a_s, th, da, dth: ls + d - ls * (da * th + a_s * dth),
            quantities,
        )


@register(
    _GUM,
    "ISO/IEC Guide 98-3 Annex H.1",
    "End-gauge combined uncertainty uc, nm",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_gum_h1_uc() -> Outcome:
    # H.1.4 prints uc = 32 nm.
    result = _gum_h1_result()
    return numeric(
        ref.GUM_H1_UC_PRINTED_NM,
        result.combined_uncertainty,
        0.5,
        unit="nm",
        places=3,
    )


@register(
    _GUM,
    "ISO/IEC Guide 98-3 Annex H.1",
    "End-gauge expanded uncertainty U99, nm",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_gum_h1_u99() -> Outcome:
    # H.1.6 truncates veff to the next lower integer before it reads
    # t99(veff) from Table G.2, and prints U99 = 93 nm; the row follows that
    # path through the library.
    result = _gum_h1_result()
    k = ph.metrology.coverage_factor(0.99, math.floor(result.effective_dof))
    big = result.expanded(0.99, coverage_factor_override=k).expanded_uncertainty
    return numeric(ref.GUM_H1_U99_PRINTED_NM, big, 0.5, unit="nm", places=3)


@register(
    _GUM,
    "ISO/IEC Guide 98-3 Annex H.2 (Table H.3)",
    "Correlated V/I/phi budget: uc(R), ohm",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_gum_h2_correlated() -> Outcome:
    obs = np.array(ref.GUM_H2_OBSERVATIONS)
    obs[:, 1] *= 1e-3  # mA -> A
    means = obs.mean(axis=0)
    u_means = obs.std(axis=0, ddof=1) / math.sqrt(obs.shape[0])
    r = np.corrcoef(obs.T)
    quantities = [
        ph.metrology.Quantity(value=m, uncertainty=s)
        for m, s in zip(means, u_means, strict=True)
    ]
    result = ph.metrology.uncertainty_propagation(
        lambda v, i, p: v / i * math.cos(p), quantities, correlation=r
    )
    return numeric(
        ref.GUM_H2_RESULTS["R"][1],
        result.combined_uncertainty,
        5e-4,
        unit="ohm",
        places=3,
    )


@register(
    _GUM,
    "ISO/IEC Guide 98-3-1 Table 3 (clause 9.2.3)",
    "Seeded Monte Carlo, rectangular sum: 95 % interval endpoint",
    basis=Basis.SIMULATION,
)
def _chk_gum_s1_table3_monte_carlo() -> Outcome:
    trials = 1_000_000
    quantities = [
        ph.metrology.Quantity(value=0.0, uncertainty=1.0, distribution="rectangular")
        for _ in range(4)
    ]
    mc = ph.metrology.monte_carlo(
        lambda a, b, c, d: a + b + c + d,
        quantities,
        n_trials=trials,
        coverage=0.95,
        seed=1996,
    )
    endpoint = 0.5 * (mc.interval[1] - mc.interval[0])
    # Each limit is half a unit of the hundredth Table 3 prints plus three
    # standard errors of what the draws estimate. The sum of four rectangular
    # inputs of unit standard deviation is 2 sqrt(3) (S - 2), S an Irwin-Hall
    # variable of order 4, whose upper tail is (4 - S)^4 / 24: the 97.5 %
    # point lies where 4 - S = 0.6^(1/4), the density there is
    # (4 - S)^3 / 6 / (2 sqrt(3)) = 0.0328, and the sampling error of a
    # quantile, sqrt(p (1 - p) / M) over that density, is 4.8e-3. The
    # endpoint is half the width between two such quantiles, so 3.4e-3. The
    # standard deviation of M draws errs by u sqrt((kappa - 1) / (4 M)), with
    # kappa = 3 - 1.2 / 4 the kurtosis of the sum: 1.3e-3.
    tail = 0.6**0.25
    density = tail**3 / 6.0 / (2.0 * math.sqrt(3.0))
    endpoint_error = math.sqrt(0.025 * 0.975 / (2.0 * trials)) / density
    u_error = ref.GUMS1_TABLE3_U * math.sqrt((3.0 - 1.2 / 4.0 - 1.0) / (4.0 * trials))
    ok_u = abs(mc.standard_uncertainty - ref.GUMS1_TABLE3_U) <= 0.005 + 3.0 * u_error
    outcome = numeric(
        ref.GUMS1_TABLE3_INTERVAL_95,
        endpoint,
        0.005 + 3.0 * endpoint_error,
        places=3,
    )
    return dataclasses.replace(
        outcome,
        expected=f"+/-{ref.GUMS1_TABLE3_INTERVAL_95} (u = {ref.GUMS1_TABLE3_U})",
        computed=f"+/-{endpoint:.3f} (u = {mc.standard_uncertainty:.3f})",
        passed=outcome.passed and ok_u,
    )


_NIHL = "Noise-induced hearing loss (ISO 1999)"


@register(
    _NIHL,
    "ISO 1999:2013 Table D.2",
    "Median NIPTS, 4 kHz, 90 dB, 20 yr",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_nihl_median() -> Outcome:
    value = float(ph.hearing.nipts(90.0, 20.0, 0.5).value[4])
    return numeric(ref.ISO1999_N50_4K_90_20, value, 0.5, unit="dB", places=1)


@register(
    _NIHL,
    "ISO 1999:2013 Table D.2",
    "Worst-10 % NIPTS, 4 kHz, 90 dB, 20 yr",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_nihl_fractile() -> Outcome:
    value = float(ph.hearing.nipts(90.0, 20.0, 0.9).value[4])
    return numeric(ref.ISO1999_N10_4K_90_20, value, 0.5, unit="dB", places=1)


@register(
    _NIHL,
    "ISO 1999:2013 Table D.4",
    "Worst-10 % NIPTS, 3 kHz, 100 dB, 40 yr",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_nihl_high() -> Outcome:
    value = float(ph.hearing.nipts(100.0, 40.0, 0.9).value[3])
    return numeric(ref.ISO1999_N10_3K_100_40, value, 0.5, unit="dB", places=1)


@register(
    _NIHL,
    "ISO 1999:2013 Annex C, Formulae (C.6) to (C.8)",
    "NIPTS at 1/2/4 kHz, 90 dB, 30 yr, Q = 10 % (annex inputs)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_nihl_annex_c_nipts() -> Outcome:
    """The Table D.2 shifts the Annex C example takes as its noise input.

    The annex prints them as integers, so each is held to half a decibel.
    """
    value = np.asarray(
        ph.hearing.nipts(90.0, 30.0, 0.9, frequencies=[1000.0, 2000.0, 4000.0]).value,
        dtype=float,
    )
    expected = np.asarray(ref.ISO1999_ANNEX_C_N, dtype=float)
    return numeric(
        0.0,
        float(np.max(np.abs(value - expected))),
        0.5,
        unit="dB",
        places=3,
        expected_label=", ".join(f"{v:.0f}" for v in expected) + " dB, each +/-0.5 dB",
        computed_label=", ".join(f"{v:.3f}" for v in value) + " dB",
        cells=expected.size,
        printed=cell_print(expected),
    )


@register(
    _NIHL,
    "ISO 1999:2013 Annex C, Formula (C.5)",
    "Compressed 4 kHz shift, Formula (1) with the annex's H = 36 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_nihl_annex_c_compression() -> Outcome:
    """The annex reduces the 19 dB shift at 4 kHz by the H*N/120 term."""
    h = ref.ISO1999_ANNEX_C_H[2]
    n = ref.ISO1999_ANNEX_C_N[2]
    # H' - H is what Formula (1) leaves of the noise component at that band.
    value = float(ph.hearing.age_and_noise_threshold(h, n)) - h
    return numeric(
        ref.ISO1999_ANNEX_C_N_4K_COMPRESSED, value, 0.05, unit="dB", places=1
    )


@register(
    _NIHL,
    "ISO 1999:2013 Annex C, Formula (C.11)",
    "Hearing threshold level with age and noise, 1/2/4 kHz mean, Q = 10 %",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_nihl_annex_c_htlan() -> Outcome:
    """The end of the annex chain: the mean H plus the mean compressed shift.

    The age component is the annex's own Table A.3 selection rather than the
    library's ISO 7029:2017 evaluation, so this exercises the Formula (1)
    combination on the standard's stated inputs (see the source note the
    ISO 1999 fiche prints). The annex applies the compression term only where
    it matters, taking the shift straight from Table D.2 "when (H + N) < 40 dB"
    (its Formula (C.4) approximation); here that leaves only the 4 kHz band
    compressed.
    """
    h = np.asarray(ref.ISO1999_ANNEX_C_H, dtype=float)
    n = np.asarray(ref.ISO1999_ANNEX_C_N, dtype=float)
    compressed = ph.hearing.age_and_noise_threshold(h, n) - h
    noise = np.where(h + n > ref.ISO1999_ANNEX_C_COMPRESSION_FENCE, compressed, n)
    value = float(np.mean(h) + np.mean(noise))
    return numeric(ref.ISO1999_ANNEX_C_HTLAN, value, 0.05, unit="dB", places=1)


_REAT = "Hearing protector attenuation (ISO 4869-1)"


def _reat_budget_mismatches(
    library: Mapping[
        Protector, Mapping[FrequencyRange, ph.hearing.ProtectorUncertaintyBudget]
    ],
    printed: Mapping[Protector, list[tuple[float, float, float, float, float]]],
) -> tuple[float, int]:
    """Largest deviation of the library's budgets from Table A.2 or B.2.

    The components are compared as transcribed, and the combined and expanded
    rows at full precision against the one decimal the table prints them to
    (the NOTE under each table).

    :return: ``(worst deviation in dB, cells)``.
    """
    worst = 0.0
    cells = 0
    for protector, columns in printed.items():
        for name, (meth, eq, env, u, u95) in zip(
            ph.hearing.REAT_FREQUENCY_RANGES, columns, strict=True
        ):
            budget = library[protector][name]
            pairs = (
                (budget.method_uncertainty_db, meth),
                (budget.equipment_uncertainty_db, eq),
                (budget.environment_uncertainty_db, env),
                (budget.combined_uncertainty_db, u),
                (budget.expanded_uncertainty_db, u95),
            )
            cells += len(pairs)
            worst = max(worst, *(abs(got - want) for got, want in pairs))
    return worst, cells


@register(
    _REAT,
    "ISO 4869-1:2018 Annex A, Table A.2",
    "Within-laboratory budget: u and U95 from the three components",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_reat_table_a2() -> Outcome:
    """Table A.2 from its components, earplug and earmuff, three ranges each."""
    worst, cells = _reat_budget_mismatches(
        ph.hearing.REAT_WITHIN_LABORATORY_UNCERTAINTY, ref.ISO4869_1_TABLE_A2
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=f"{cells} cells of Table A.2, each +/-0.05 dB",
        cells=cells,
        printed=cell_print(ref.ISO4869_1_TABLE_A2),
    )


@register(
    _REAT,
    "ISO 4869-1:2018 Annex B, Table B.2",
    "Between-laboratory budget: u and U95 from the three components",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_reat_table_b2() -> Outcome:
    """Table B.2 the same way: every cell against its printed decimal."""
    worst, cells = _reat_budget_mismatches(
        ph.hearing.REAT_BETWEEN_LABORATORY_UNCERTAINTY, ref.ISO4869_1_TABLE_B2
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=f"{cells} cells of Table B.2, each +/-0.05 dB",
        cells=cells,
        printed=cell_print(ref.ISO4869_1_TABLE_B2),
    )


@register(
    _REAT,
    "ISO 4869-1:2018 Annex A, Table A.3",
    "Earmuff on 16 subjects: mean, sigma, u = sigma/4 and U95, 7 bands",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_reat_table_a3() -> Outcome:
    """All 28 derived cells at full precision, against the one decimal of NOTE 2."""
    result = ph.hearing.real_ear_attenuation(ref.ISO4869_1_TABLE_A3)
    rows = (
        (result.mean_attenuation, ref.ISO4869_1_TABLE_A3_MEAN),
        (result.standard_deviation_db, ref.ISO4869_1_TABLE_A3_SIGMA),
        (result.standard_uncertainty_db, ref.ISO4869_1_TABLE_A3_U),
        (result.expanded_uncertainty_db, ref.ISO4869_1_TABLE_A3_U95),
    )
    worst = max(
        float(np.max(np.abs(np.asarray(values) - np.asarray(printed))))
        for values, printed in rows
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="Table A.3 derived rows, 28 cells, each +/-0.05 dB",
        cells=sum(np.size(printed) for _, printed in rows),
        printed=cell_print([printed for _, printed in rows]),
    )


#: Table B.1's difference row against the full-precision m1 and the printed
#: m2: the m2 behind the printed difference lies within 0.05 dB of the printed
#: one, and the printed difference rounds that again, so a consistent cell is
#: at most 0.1 dB away.
_REAT_B1_DIFFERENCE_TOLERANCE_DB = 0.1


@register(
    _REAT,
    "ISO 4869-1:2018 Annex B, Table B.1",
    "Two tests of one earmuff: criterion row, difference row and verdict",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_reat_table_b1() -> Outcome:
    """The criterion row, the difference row and 'significant at 8 kHz only'.

    Test 2 is printed rounded, so its mean and U95 enter as printed; test 1 is
    Table A.3 at full precision. The criterion row is held to half a unit of
    the printed decimal, and the difference row and the verdict gate the row.
    The difference row can only agree within 0.1 dB:
    six cells round to the print, and at 8 kHz the full-precision m1 of
    34.956 dB against the printed m2 of 38.9 dB gives 3.944 dB where the table
    prints 4.0, 0.056 dB off because m2 is printed rounded.
    """
    result = ph.hearing.assess_attenuation_difference(
        ph.hearing.real_ear_attenuation(ref.ISO4869_1_TABLE_A3),
        ref.ISO4869_1_TABLE_B1_MEAN_2,
        second_expanded_uncertainty_db=ref.ISO4869_1_TABLE_B1_U95_2,
    )
    worst = float(
        np.max(
            np.abs(
                np.asarray(result.significance_limit_db)
                - np.asarray(ref.ISO4869_1_TABLE_B1_CRITERION)
            )
        )
    )
    difference = float(
        np.max(
            np.abs(result.difference - np.asarray(ref.ISO4869_1_TABLE_B1_DIFFERENCE))
        )
    )
    significant = result.significant_frequencies.tolist()
    out = numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=(
            "criterion row +/-0.05 dB; difference row within 0.1 dB of the "
            "rounded m2; significant at 8000 Hz only"
        ),
        computed_label=(
            f"criterion max deviation {worst:.4f} dB; difference max deviation "
            f"{difference:.4f} dB; significant at "
            f"{', '.join(f'{f:g}' for f in significant) or 'none'} Hz"
        ),
        cells=np.size(ref.ISO4869_1_TABLE_B1_CRITERION),
        printed=cell_print(ref.ISO4869_1_TABLE_B1_CRITERION),
    )
    return dataclasses.replace(
        out,
        passed=out.passed
        and difference <= _REAT_B1_DIFFERENCE_TOLERANCE_DB
        and significant == ref.ISO4869_1_TABLE_B1_SIGNIFICANT,
    )


@register(
    _REAT,
    "ISO 4869-1:2018 B.1.1 and B.2",
    "Minimum significant difference sqrt(2) x U95, 250 Hz to 4 kHz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_reat_minimum_differences() -> Outcome:
    """3.3 and 2.3 dB within, 9.3 and 6.9 dB between laboratories.

    The text evaluates the rule on the U95 its tables print rounded, and writes
    that input out ("sqrt(2) x 2,3 dB = 3,3 dB"), so the rounded U95 is what
    goes in here, and each result is held to half a unit of its printed
    decimal. From the unrounded budgets the earplug values would be 3.21 dB
    and 9.37 dB; the earmuff ones round the same either way.
    """
    worst = max(
        abs(float(ph.hearing.min_significant_difference(u95)) - printed)
        for u95, printed in ref.ISO4869_1_MINIMUM_DIFFERENCES.values()
    )
    printed = ", ".join(
        f"{value:g}" for _u95, value in ref.ISO4869_1_MINIMUM_DIFFERENCES.values()
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=f"{printed} dB, each +/-0.05 dB",
        cells=len(ref.ISO4869_1_MINIMUM_DIFFERENCES),
        printed=cell_print(
            [value for _u95, value in ref.ISO4869_1_MINIMUM_DIFFERENCES.values()]
        ),
    )


@register(
    _REAT,
    "ISO 4869-1:2018 Table 1",
    "Allowable sound-field variation by microphone free-field rejection",
    basis=Basis.RECORD,
)
def _chk_reat_table_1() -> Outcome:
    """Each row read at its lower edge, and the 10 dB floor below which none fits."""
    matching = sum(
        abs(ph.hearing.allowable_field_variation(lowest) - allowed) <= 1e-9
        for lowest, allowed in ref.ISO4869_1_TABLE_1
    )
    floor = min(lowest for lowest, _allowed in ref.ISO4869_1_TABLE_1)
    try:
        ph.hearing.allowable_field_variation(floor - 0.1)
    except ValueError:
        matching += 1
    rows = len(ref.ISO4869_1_TABLE_1) + 1
    return count(
        matching,
        rows,
        subject="rows of Table 1",
        expected_label=f"{rows}/{rows} rows of Table 1, the last one 'not suitable'",
    )


_HPD = "Hearing protectors (ISO 4869-2)"


@register(
    _HPD,
    "ISO 4869-2:2018 Annex A, Table A.1",
    "Assumed protection: mean and spread over 16 subjects, 8 bands",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_hpd_annex_a() -> Outcome:
    """Formula (1) against the printed distribution of the worked example.

    The annex's own ``APV`` row is the difference of the rounded ``m_f`` and
    ``s_f`` it displays, which is 0.1 dB from Formula (1) applied to the
    attenuations in three of the eight bands, so what is pinned here is the
    pair the annex computes from, band for band, each at full precision
    against half a unit of its printed decimal.
    """
    result = ph.hearing.assumed_protection_value(ref.ISO4869_2_ATTENUATION)
    mean = np.asarray(ref.ISO4869_2_MEAN, dtype=float)
    spread = np.asarray(ref.ISO4869_2_STANDARD_DEVIATION, dtype=float)
    worst = max(
        float(np.max(np.abs(np.asarray(result.mean_attenuation) - mean))),
        float(np.max(np.abs(np.asarray(result.standard_deviation) - spread))),
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="m_f and s_f of Table A.1, all 8 bands, each +/-0.05 dB",
        cells=mean.size + spread.size,
        printed=cell_print(mean, spread),
    )


@register(
    _HPD,
    "ISO 4869-2:2018 Formula (2), Annex B",
    "Octave-band method: Table B.1 net levels and L'p,A84",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_hpd_octave_band() -> Outcome:
    """The most faithful of the three methods, on the annex's own spectrum."""
    result = ph.hearing.octave_band_protected_level(
        ref.ISO4869_2_ANNEX_B_NOISE, ref.ISO4869_2_APV84_PRINTED
    )
    assert result.band_levels is not None
    net = np.asarray(ref.ISO4869_2_ANNEX_B_NET, dtype=float)
    band_worst = float(np.max(np.abs(np.asarray(result.band_levels) - net)))
    level = float(result.effective_level)
    out = numeric(
        0.0,
        max(band_worst, abs(level - ref.ISO4869_2_ANNEX_B_EFFECTIVE)),
        0.05,
        unit="dB",
        places=3,
        expected_label=(
            f"Table B.1 rows and L'p,A84 = {ref.ISO4869_2_ANNEX_B_EFFECTIVE} dB, "
            f"each +/-0.05 dB; reported {ref.ISO4869_2_ANNEX_B_REPORTED} dB"
        ),
        computed_label=(
            f"rows within {band_worst:.4f} dB; {level:.4f} dB; "
            f"reported {result.reported_level} dB"
        ),
        cells=net.size + 1,
        printed=cell_print(net, ref.ISO4869_2_ANNEX_B_EFFECTIVE),
    )
    return dataclasses.replace(
        out,
        passed=out.passed and result.reported_level == ref.ISO4869_2_ANNEX_B_REPORTED,
    )


@register(
    _HPD,
    "ISO 4869-2:2018 Formulae (12) to (15), Annex C",
    "HML method: 16 subject triples, statistics and H84/M84/L84",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_hpd_hml() -> Outcome:
    """All 48 printed per-subject values plus the six statistics they reduce to.

    The two cells Table C.1 misprints against Table 2 are what the sixth
    reference noise is sensitive to, and Table 2 is the reading that
    reproduces the annex (see docs/ERRATA.md).
    """
    rating = ph.hearing.hml_rating(ref.ISO4869_2_ATTENUATION)
    per_subject = max(
        float(np.max(np.abs(np.asarray(values) - np.asarray(printed, dtype=float))))
        for values, printed in (
            (rating.subject_high, ref.ISO4869_2_ANNEX_C_H),
            (rating.subject_medium, ref.ISO4869_2_ANNEX_C_M),
            (rating.subject_low, ref.ISO4869_2_ANNEX_C_L),
            (rating.predicted_reduction[:, 5], ref.ISO4869_2_ANNEX_C_PNR_NOISE6),
        )
    )
    out = numeric(
        0.0,
        per_subject,
        0.05,
        unit="dB",
        places=3,
        expected_label=(
            f"Table C.2, each +/-0.05 dB; H84/M84/L84 = "
            f"{ref.ISO4869_2_ANNEX_C_HML84} dB"
        ),
        computed_label=f"within {per_subject:.4f} dB; {rating.reported} dB",
        cells=sum(
            np.size(table)
            for table in (
                ref.ISO4869_2_ANNEX_C_H,
                ref.ISO4869_2_ANNEX_C_M,
                ref.ISO4869_2_ANNEX_C_L,
                ref.ISO4869_2_ANNEX_C_PNR_NOISE6,
            )
        ),
        printed=cell_print(
            ref.ISO4869_2_ANNEX_C_H,
            ref.ISO4869_2_ANNEX_C_M,
            ref.ISO4869_2_ANNEX_C_L,
            ref.ISO4869_2_ANNEX_C_PNR_NOISE6,
        ),
    )
    return dataclasses.replace(
        out, passed=out.passed and rating.reported == ref.ISO4869_2_ANNEX_C_HML84
    )


@register(
    _HPD,
    "ISO 4869-2:2018 Formulae (16) to (24)",
    "HML and SNR applications land on the annexes' 82 dB",
    basis=Basis.RECORD,
)
def _chk_hpd_applications() -> Outcome:
    """The same protector in the same noise, by the two rating methods.

    Clause 7.2 and Clause 8.2 both round their ratings to the nearest integer
    before the application formulas see them, which is what makes Annex C's
    PNR84 come out at 22.5 dB rather than at the unrounded fit.
    """
    attenuation = ref.ISO4869_2_ATTENUATION
    hml = ph.hearing.hml_protected_level(
        ref.ISO4869_2_ANNEX_B_LPA,
        ref.ISO4869_2_ANNEX_B_LPC,
        ph.hearing.hml_rating(attenuation),
    )
    pnr = hml.noise_reduction
    if pnr is None:
        msg = "the HML method reported no PNR, though it was given the A-weighted level"
        raise ValueError(msg)
    snr_rating = ph.hearing.snr_rating(attenuation)
    by_c = ph.hearing.snr_protected_level(snr_rating, l_p_c=ref.ISO4869_2_ANNEX_B_LPC)
    by_a = ph.hearing.snr_protected_level(
        snr_rating,
        l_p_a=ref.ISO4869_2_ANNEX_B_LPA,
        c_minus_a=ref.ISO4869_2_ANNEX_B_LPC - ref.ISO4869_2_ANNEX_B_LPA,
    )
    passed = (
        abs(pnr - ref.ISO4869_2_ANNEX_C_PNR84) <= 1e-9
        and hml.reported_level == ref.ISO4869_2_ANNEX_C_REPORTED
        and snr_rating.reported == ref.ISO4869_2_ANNEX_D_SNR84
        and by_c.reported_level == ref.ISO4869_2_ANNEX_D_REPORTED
        and by_a.reported_level == ref.ISO4869_2_ANNEX_D_REPORTED
    )
    return Outcome(
        expected="PNR84 = 22.5 dB; SNR84 = 21 dB; both report 82 dB",
        computed=(
            f"{pnr:.1f} dB; {snr_rating.reported} dB; "
            f"{hml.reported_level} and {by_c.reported_level} dB"
        ),
        delta=f"{pnr - ref.ISO4869_2_ANNEX_C_PNR84:+.3f} dB",
        passed=passed,
    )


_ANR = "Active noise reduction earmuffs (ISO 4869-6)"


def _anr_workbook_insertion_loss() -> ph.hearing.ActiveInsertionLossResult:
    return ph.hearing.active_insertion_loss(
        passive_levels=ref.ISO4869_6_WORKBOOK_PASSIVE_LEVELS,
        active_levels=ref.ISO4869_6_WORKBOOK_ACTIVE_LEVELS,
    )


def _anr_workbook_total() -> ph.hearing.ANRTotalAttenuationResult:
    return ph.hearing.anr_total_attenuation(
        ref.ISO4869_6_WORKBOOK_REAT, _anr_workbook_insertion_loss()
    )


@register(
    _ANR,
    "ISO 4869-6:2019 Annex A, Table A.2",
    "Within-laboratory budget of the mean active insertion loss",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_anr_table_a2() -> Outcome:
    """u = 0.78 dB and U95 = 1.6 dB, derived from the three components.

    The components are the printed inputs and are held exactly; u and U95 at
    full precision against half a unit of the decimals the table prints
    them to, and the row reports U95, which spends the larger share.
    """
    budget = ph.hearing.ANR_WITHIN_LABORATORY_UNCERTAINTY
    meth, eq, env, u, u95 = ref.ISO4869_6_TABLE_A2
    components = (
        budget.method_uncertainty_db == meth
        and budget.equipment_uncertainty_db == eq
        and budget.environment_uncertainty_db == env
    )
    out = numeric(u95, budget.expanded_uncertainty_db, 0.05, unit="dB", places=3)
    return dataclasses.replace(
        out,
        passed=out.passed
        and components
        and within(budget.combined_uncertainty_db - u, 0.005),
    )


@register(
    _ANR,
    "ISO 4869-6:2019 Annex A, Table A.3",
    "Active insertion loss of 16 subjects: mean and sigma, 8 bands",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_anr_table_a3_spread() -> Outcome:
    """The mean and sigma rows, at full precision against their printed decimal."""
    result = ph.hearing.active_insertion_loss(ref.ISO4869_6_TABLE_A3)
    worst = max(
        float(
            np.max(
                np.abs(
                    np.asarray(result.mean_insertion_loss)
                    - np.asarray(ref.ISO4869_6_TABLE_A3_MEAN)
                )
            )
        ),
        float(
            np.max(
                np.abs(
                    np.asarray(result.standard_deviation_db)
                    - np.asarray(ref.ISO4869_6_TABLE_A3_SIGMA)
                )
            )
        ),
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="16 cells of the mean and sigma rows, each +/-0.05 dB",
        cells=16,
        printed=cell_print(ref.ISO4869_6_TABLE_A3_MEAN, ref.ISO4869_6_TABLE_A3_SIGMA),
    )


@register(
    _ANR,
    "ISO 4869-6:2019 Annex A, Table A.3",
    "u = sigma/4 and U95 = 2u, as the table forms them from its rounded rows",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_anr_table_a3_uncertainty() -> Outcome:
    """The u and U95 rows of the library against the table, corrected.

    The table forms u from the sigma it prints and U95 from the u it prints,
    which no note says; at full precision, as A.1 and A.2 define them, one u
    cell and six U95 cells are a tenth lower (see docs/ERRATA.md). The library
    returns full precision, and is held to half a unit of each printed cell,
    the seven registered cells read a tenth lower.
    """
    result = ph.hearing.active_insertion_loss(ref.ISO4869_6_TABLE_A3)
    corrected_u = np.asarray(ref.ISO4869_6_TABLE_A3_U, dtype=float)
    corrected_u[list(ref.ISO4869_6_TABLE_A3_U_ROUNDED_FROM_SIGMA)] -= 0.1
    corrected_u95 = np.asarray(ref.ISO4869_6_TABLE_A3_U95, dtype=float)
    corrected_u95[list(ref.ISO4869_6_TABLE_A3_U95_ROUNDED_FROM_U)] -= 0.1
    worst = max(
        float(np.max(np.abs(np.asarray(result.standard_uncertainty_db) - corrected_u))),
        float(
            np.max(np.abs(np.asarray(result.expanded_uncertainty_db) - corrected_u95))
        ),
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=(
            "16 cells of the u and U95 rows, each +/-0.05 dB, the 7 the table "
            "forms from its rounded rows read a tenth lower (see ERRATA)"
        ),
        cells=corrected_u.size + corrected_u95.size,
        printed=cell_print(ref.ISO4869_6_TABLE_A3_U, ref.ISO4869_6_TABLE_A3_U95),
    )


@register(
    _ANR,
    "ISO 4869-6:2019 5.5 b), calculation example",
    "Lower-ear active insertion loss from the MIRE levels, 16 x 24 cells",
    basis=Basis.RECORD,
)
def _chk_anr_workbook_lower_ear() -> Outcome:
    """Passive minus active per ear, and the lower ear per band (rows 134-149)."""
    result = _anr_workbook_insertion_loss()
    workbook = np.asarray(ref.ISO4869_6_WORKBOOK_LOWER_EAR)
    matching = int(np.sum(np.abs(result.insertion_loss - workbook) <= 1e-9))
    return count(matching, workbook.size, subject="cells of rows 134-149")


@register(
    _ANR,
    "ISO 4869-6:2019 5.5 a), calculation example",
    "REAT interpolated linearly in hertz into 24 one-third octaves",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_anr_workbook_interpolation() -> Outcome:
    """Rows 182-197, which the workbook rounds to 0.1 dB, at half a unit.

    23 of the 384 cells sit exactly half a unit from the library's value,
    where the workbook's ROUND took the half up; they are ties, which the
    builder settles.
    """
    result = _anr_workbook_total()
    workbook = np.asarray(ref.ISO4869_6_WORKBOOK_REAT_THIRDS)
    worst = float(
        np.max(np.abs(np.asarray(result.reat_third_octave_attenuation) - workbook))
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label=f"{workbook.size} cells of rows 182-197, each +/-0.05 dB",
        cells=workbook.size,
        printed=cell_print(workbook),
    )


#: 5.5 c): the workbook adds its rounded interpolation (rows 182-197) to the
#: lower ear, so its sums sit within the 0.05 dB of that rounding.
_ANR_THIRDS_TOLERANCE_DB = 0.05
#: Formula (1) and 5.5 e): two roundings of up to 0.05 dB each.
_ANR_OCTAVE_TOLERANCE_DB = 0.1


@register(
    _ANR,
    "ISO 4869-6:2019 5.5 c), calculation example",
    "Total attenuation per one-third octave, 16 x 24 cells",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_anr_workbook_thirds() -> Outcome:
    """Rows 206-221 within the 0.05 dB the workbook's rounding of a) leaves.

    The workbook sums its rounded interpolation (rows 182-197) and the lower
    ear (rows 134-149) and does not round the sum; the library interpolates
    at full precision.
    """
    result = _anr_workbook_total()
    workbook = np.asarray(ref.ISO4869_6_WORKBOOK_TOTAL_THIRDS)
    worst = float(np.max(np.abs(result.total_third_octave_attenuation - workbook)))
    return numeric(
        0.0,
        worst,
        _ANR_THIRDS_TOLERANCE_DB,
        unit="dB",
        places=3,
        expected_label="384 cells of rows 206-221, each +/-0.05 dB",
        cells=workbook.size,
        printed=cell_print(workbook),
    )


@register(
    _ANR,
    "ISO 4869-6:2019 Formula (1), calculation example",
    "Octave-band total attenuation of 16 subjects, 8 bands",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_anr_workbook_octaves() -> Outcome:
    """Rows 230-245 within the 0.1 dB the workbook's two roundings leave.

    The workbook rounds the interpolated passive value and the octave result,
    each by up to 0.05 dB; the library rounds neither.
    """
    result = _anr_workbook_total()
    workbook = np.asarray(ref.ISO4869_6_WORKBOOK_TOTAL_OCTAVES)
    worst = float(np.max(np.abs(result.total_octave_attenuation - workbook)))
    return numeric(
        0.0,
        worst,
        _ANR_OCTAVE_TOLERANCE_DB,
        unit="dB",
        places=3,
        expected_label="128 cells of rows 230-245, within 0.1 dB",
        computed_label=f"max deviation {worst:.3f} dB",
    )


@register(
    _ANR,
    "ISO 4869-6:2019 5.5 e), calculation example",
    "Mean, SD and APV84 of the octave totals",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_anr_workbook_statistics() -> Outcome:
    """Rows 247-248 to half a unit of 0.1 dB, and APV84 against row 249.

    The mean and SD rows are the library's values at full precision against
    the one decimal the workbook rounds them to. Row 249 is the rounded mean
    less the rounded SD (=D247-D248), which carries both roundings; the
    library's APV84 is Formula (1) of ISO 4869-2 at full precision and is held
    to 0.1 dB of it (63 Hz: 31.62 dB against the row's 31.7), as a gate.
    """
    apv = _anr_workbook_total().assumed_protection
    rows = max(
        float(
            np.max(
                np.abs(
                    np.asarray(apv.mean_attenuation)
                    - np.asarray(ref.ISO4869_6_WORKBOOK_MEAN)
                )
            )
        ),
        float(
            np.max(
                np.abs(
                    np.asarray(apv.standard_deviation)
                    - np.asarray(ref.ISO4869_6_WORKBOOK_SD)
                )
            )
        ),
    )
    worst = float(np.max(np.abs(apv.apv - np.asarray(ref.ISO4869_6_WORKBOOK_APV84))))
    out = numeric(
        0.0,
        rows,
        0.05,
        unit="dB",
        places=3,
        expected_label=(
            "16 cells of rows 247-248, each +/-0.05 dB; APV84 within 0.1 dB of row 249"
        ),
        computed_label=(
            f"rows within {rows:.4f} dB; APV84 max deviation {worst:.4f} dB"
        ),
        cells=16,
        printed=cell_print(ref.ISO4869_6_WORKBOOK_MEAN, ref.ISO4869_6_WORKBOOK_SD),
    )
    return dataclasses.replace(
        out, passed=out.passed and worst <= _ANR_OCTAVE_TOLERANCE_DB
    )


_MSV = "Multiple-shock whole-body vibration (ISO 2631-5)"


@register(
    _MSV,
    "ISO 2631-5:2018 Formula 3",
    "Daily acceleration dose, 5 x 40 m/s2 peaks",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_multiple_shock_dose() -> Outcome:
    value = ph.vibration.dose_from_peaks([40.0] * 5)
    return numeric(ref.ISO2631_5_DZD_MALE, value, 0.005, unit="m/s2", places=3)


@register(
    _MSV,
    "ISO 2631-5:2018 Formula C.3",
    "Stress variable R, Annex C male example",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_multiple_shock_risk() -> Outcome:
    sd = ph.vibration.compression_dose(ph.vibration.dose_from_peaks([40.0] * 5))
    value = ph.vibration.injury_risk(
        sd, start_age=20, exposure_duration_years=20, days_per_year=120, sex="male"
    )
    return numeric(ref.ISO2631_5_R_MALE, value, 0.005, places=3)


@register(
    _MSV,
    "ISO 2631-5:2018 Formula C.5",
    "Injury probability, Annex C male example",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_multiple_shock_probability() -> Outcome:
    sd = ph.vibration.compression_dose(ph.vibration.dose_from_peaks([40.0] * 5))
    r = ph.vibration.injury_risk(
        sd, start_age=20, exposure_duration_years=20, days_per_year=120, sex="male"
    )
    return numeric(
        ref.ISO2631_5_PI_MALE,
        float(ph.vibration.injury_probability(r)),
        0.005,
        places=3,
    )


@register(
    _MSV,
    "ISO 2631-5:2018 Annex C NOTE 5",
    "Compressive stress Sd, female example",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_multiple_shock_female_sd() -> Outcome:
    from phonometry.vibration.human.multiple_shock import _MZ_FEMALE

    sd = ph.vibration.compression_dose(
        ph.vibration.dose_from_peaks([40.0] * 5), mz=_MZ_FEMALE
    )
    return numeric(
        ref.ISO2631_5_SD_FEMALE, sd, 0.005, unit="MPa", places=3, printed="1.40"
    )


@register(
    _MSV,
    "ISO 2631-5:2018 Annex C NOTE 5",
    "Stress variable R, female example",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_multiple_shock_female_r() -> Outcome:
    from phonometry.vibration.human.multiple_shock import _MZ_FEMALE

    sd = ph.vibration.compression_dose(
        ph.vibration.dose_from_peaks([40.0] * 5), mz=_MZ_FEMALE
    )
    r = ph.vibration.injury_risk(
        sd, start_age=20, exposure_duration_years=20, days_per_year=120, sex="female"
    )
    # NOTE 5 prints 0.97, one unit of its last digit above Formula (C.3) on
    # its own inputs (see ERRATA); the row compares with the corrected 0.96.
    return numeric(
        ref.ISO2631_5_R_FEMALE_CORRECTED,
        r,
        0.005,
        places=3,
        expected_label=(
            f"{ref.ISO2631_5_R_FEMALE_CORRECTED:.2f} (+/-0.005; printed "
            f"{ref.ISO2631_5_R_FEMALE:.2f}, see ERRATA)"
        ),
    )


@register(
    _MSV,
    "ISO 2631-5:2018 Formula 1 vs Annex D Table D.1",
    "Seat-to-spine transfer vs the 256 Hz digital filter (0.5-80 Hz)",
    basis=Basis.SIMULATION,
)
def _chk_multiple_shock_annex_d_filter() -> Outcome:
    freqs = np.array([0.5, 2.0, 5.0, 10.0, 20.0, 40.0, 60.0, 80.0])
    formula = np.abs(ph.vibration.seat_to_spine_transfer(freqs))
    _, h = sg.freqz(
        ref.ISO2631_5_ANNEX_D_B,
        ref.ISO2631_5_ANNEX_D_A,
        worN=2.0 * np.pi * freqs / ref.ISO2631_5_ANNEX_D_FS,
    )
    worst = float(np.max(np.abs(formula - np.abs(h))))
    return numeric(
        0.0,
        worst,
        0.04,
        places=3,
        expected_label="max abs(Formula 1 - filter) ≤ 0.04",
    )


_ABS = "Sound absorption in enclosed spaces (EN 12354-6)"


@register(
    _ABS,
    "EN 12354-6:2003 Formula 1",
    "Equivalent absorption area, Annex E bare room",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_enclosed_space_area() -> Outcome:
    value = float(
        ph.room.equivalent_absorption_area(ref.EN12354_6_ANNEX_E_BARE_SURFACES)
    )
    return numeric(ref.EN12354_6_A_BARE, value, 0.005, unit="m2", places=3)


@register(
    _ABS,
    "EN 12354-6:2003 Formula 5",
    "Reverberation time, Annex E bare room",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_enclosed_space_rt() -> Outcome:
    area = ph.room.equivalent_absorption_area(ref.EN12354_6_ANNEX_E_BARE_SURFACES)
    value = float(ph.room.reverberation_time(area, ref.EN12354_6_ANNEX_E_VOLUME))
    return numeric(ref.EN12354_6_T_BARE, value, 0.05, unit="s", places=1)
