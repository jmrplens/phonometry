#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Domain 7 - Building prediction & uncertainty.

The EN 12354 series predicting what Domain 6 measures: airborne insulation
between rooms and its flanking paths (Part 1), impact insulation (Part 2),
facade insulation against outdoor sound (Part 3) and the sound radiated by a
building into the outdoors (Part 4), each checked against the worked example
of its own annex.

The ISO 12999 uncertainty checks belong here rather than with the measurements
because what they qualify is the comparison: how far a predicted or measured
single-number rating may sit from another before the difference means
anything.
"""

from __future__ import annotations

import dataclasses

import numpy as np
import reference_data as ref

import phonometry as ph

from ..registry import Basis, Outcome, cell_print, numeric, register


def _annex_h3_paths() -> list[ph.building.FlankingPath]:
    """The EN 12354-1 Annex H.3 flanking paths from the shared input table."""
    ss = ref.EN12354_1_ANNEX_H3_SEPARATING_AREA
    paths: list[ph.building.FlankingPath] = []
    for label, rw, kff, kfd, lf in ref.EN12354_1_ANNEX_H3_ELEMENTS:
        ff, df, fd = ph.building.flanking_element(
            label=label,
            r_flanking=rw,
            r_separating=ref.EN12354_1_ANNEX_H3_R_DIRECT,
            k_ff=kff,
            k_fd=kfd,
            k_df=kfd,
            separating_area=ss,
            coupling_length=lf,
        )
        paths += [ff, df, fd]
    return paths


@register(
    "Building prediction & uncertainty",
    "EN 12354-1:2000 Annex H.3",
    "Airborne prediction R'w (direct + 12 flanking paths)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_en12354_1_airborne() -> Outcome:
    res = ph.building.predicted_airborne_insulation(
        r_direct=ref.EN12354_1_ANNEX_H3_R_DIRECT, flanking_paths=_annex_h3_paths()
    )
    computed = float(res.r_prime_w)
    paths_ok = len(res.paths) == ref.EN12354_1_ANNEX_H3_NUM_PATHS
    # H.3 prints "R'w = 52,2 = 52 dB": the one-decimal value is the finer print.
    out = numeric(52.2, computed, 0.05, unit="dB", places=4)
    return dataclasses.replace(out, passed=out.passed and paths_ok)


@register(
    "Building prediction & uncertainty",
    "EN 12354-1:2000 Annex H.3 (paths)",
    "All 12 printed flanking-path values Rij,w",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_en12354_1_h3_paths() -> Outcome:
    res = ph.building.predicted_airborne_insulation(
        r_direct=ref.EN12354_1_ANNEX_H3_R_DIRECT, flanking_paths=_annex_h3_paths()
    )
    by_label = {p.label: p.r_w for p in res.paths}
    worst = 0.0
    for element, (r_ff, r_cross) in ref.EN12354_1_ANNEX_H3_PATH_RW.items():
        for suffix, expected in (("Ff", r_ff), ("Fd", r_cross), ("Df", r_cross)):
            worst = max(worst, abs(by_label[f"{element}-{suffix}"] - expected))
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="max abs(Rij,w - printed) <= 0.05 dB",
        cells=3 * len(ref.EN12354_1_ANNEX_H3_PATH_RW),
        printed=cell_print(ref.EN12354_1_ANNEX_H3_PATH_RW),
    )


@register(
    "Building prediction & uncertainty",
    "EN 12354-1:2000 Formula (5b) / Annex H.3",
    "DnT,w closure from R'w (both H.3 examples -> 54 dB)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_en12354_1_dnt_closure() -> Outcome:
    v = ref.EN12354_1_ANNEX_H3_VOLUME
    ss = ref.EN12354_1_ANNEX_H3_SEPARATING_AREA
    first = float(ph.building.standardized_level_difference(52.2, v, ss))
    second = float(ph.building.standardized_level_difference(52.7, v, ss))
    # H.3 evaluates (5b) as 10 lg[V/(3 Ss)] where the formula prints
    # 10 lg(0.32 V/Ss), so its 53.8 and 54.3 sit 0.18 dB above (5b); the
    # rounded 54 dB of both is what (5b) is held to.
    worst = max(
        abs(first - ref.EN12354_1_ANNEX_H3_DNT_W),
        abs(second - ref.EN12354_1_ANNEX_H3_DNT_W_SECOND),
    )
    return numeric(
        0.0,
        worst,
        0.5,
        unit="dB",
        places=4,
        expected_label="DnT,w 54 dB in both examples (+/-0.5 dB)",
        computed_label=f"DnT,w {first:.2f} / {second:.2f} dB",
        cells=2,
        printed=cell_print(
            ref.EN12354_1_ANNEX_H3_DNT_W, ref.EN12354_1_ANNEX_H3_DNT_W_SECOND
        ),
    )


@register(
    "Building prediction & uncertainty",
    "EN 12354-2:2000 Annex E.3",
    "Impact prediction L'n,w = Ln,w,eq - dLw + K",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_en12354_2_impact() -> Outcome:
    ln_eq = ph.building.equivalent_impact_level(ref.EN12354_2_ANNEX_E3_MASS)
    k = ph.building.impact_flanking_correction(
        ref.EN12354_2_ANNEX_E3_MASS, ref.EN12354_2_ANNEX_E3_FLANKING_MEAN_MASS
    )
    res = ph.building.predicted_impact_insulation(
        ln_w_eq=ln_eq,
        delta_l_w=ref.EN12354_2_ANNEX_E3_DELTA_LW,
        k_correction=k,
    )
    k_ok = abs(float(k) - ref.EN12354_2_ANNEX_E3_K) <= 1e-12
    computed = float(res.l_prime_n_w)
    # E.3 prints Ln,w,eq = 76.2 = 76 dB and L'n,w = 45 dB.
    share = max(abs(float(ln_eq) - 76.2) / 0.05, abs(computed - 45.0) / 0.5)
    out = numeric(
        0.0,
        share,
        1.0,
        places=4,
        expected_label="Ln,w,eq 76.2 dB (+/-0.05), L'n,w 45 dB (+/-0.5), K = 2 dB",
        computed_label=f"Ln,w,eq {float(ln_eq):.3f} dB, L'n,w {computed:.3f} dB",
        cells=2,
        share=True,
    )
    return dataclasses.replace(out, passed=out.passed and k_ok)


@register(
    "Building prediction & uncertainty",
    "EN 12354-2:2000 Formula (3) / Annex E.3",
    "Standardized impact level L'nT,w (exact 0.032 V form -> 43 dB)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_en12354_2_standardized() -> Outcome:
    # Exact Formula (3): 45 - 10 lg(0.032 x 50) = 42.96 dB. The E.3 chain's own
    # "10 lg(V/30)" rounding gives 42.8 dB; both round to 43 dB.
    lnt = float(ph.building.standardized_impact_level(45.0, 50.0))
    return numeric(43.0, lnt, 0.5, unit="dB", places=4)


def _en12354_3_annex_f() -> ph.building.FacadePredictionResult:
    """The EN 12354-3 Annex F facade prediction from the shared input table."""
    elements = [
        ph.building.FacadeElement(name=name, area=area, r=r)
        for name, area, r in ref.EN12354_3_ANNEX_F_ELEMENTS
    ]
    elements.append(
        ph.building.FacadeElement(name="inlet", dn_e=ref.EN12354_3_ANNEX_F_INLET_DNE)
    )
    return ph.building.facade_sound_reduction(
        elements,
        area=ref.EN12354_3_ANNEX_F_AREA,
        volume=ref.EN12354_3_ANNEX_F_VOLUME,
        frequencies=ref.EN12354_3_ANNEX_F_BANDS,
        fraction=1,
    )


@register(
    "Building prediction & uncertainty",
    "EN 12354-3:2000 Annex F",
    "Facade airborne prediction (R'tr,s,w / D2m,nT,w single numbers)",
    basis=Basis.RECORD,
)
def _chk_en12354_3_facade() -> Outcome:
    res = _en12354_3_annex_f()
    # Anchor on the digit-exact low bands and the single-number ratings.
    low_ok = np.allclose(
        np.asarray(res.r_prime)[:3], ref.EN12354_3_ANNEX_F_RPRIME_LOW, atol=0.05
    )
    nums_ok = (
        res.r_tr_s_w == ref.EN12354_3_ANNEX_F_RTRS_W
        and res.c_tr == ref.EN12354_3_ANNEX_F_CTR
        and res.d_2m_nt_w == ref.EN12354_3_ANNEX_F_D2MNT_W
    )
    return Outcome(
        expected=(
            f"R'tr,s,w {ref.EN12354_3_ANNEX_F_RTRS_W} "
            f"(Ctr {ref.EN12354_3_ANNEX_F_CTR}); D2m,nT,w {ref.EN12354_3_ANNEX_F_D2MNT_W} dB"
        ),
        computed=f"R'tr,s,w {res.r_tr_s_w} (Ctr {res.c_tr}); D2m,nT,w {res.d_2m_nt_w} dB",
        delta="0",
        passed=bool(low_ok and nums_ok),
    )


@register(
    "Building prediction & uncertainty",
    "EN 12354-4:2000 Annex G / Formula (2)",
    "Radiated LW of a wall+door segment (side 1, low bands)",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_en12354_4_radiated() -> Outcome:
    res = ph.building.radiated_sound_power(
        [
            ph.building.FacadeElement(
                name="wall",
                area=ref.EN12354_4_ANNEX_G_SEGMENT_AREA
                - ref.EN12354_4_ANNEX_G_DOOR_AREA,
                r=ref.EN12354_4_ANNEX_G_CONCRETE_R,
            ),
            ph.building.FacadeElement(
                name="door",
                area=ref.EN12354_4_ANNEX_G_DOOR_AREA,
                r=ref.EN12354_4_ANNEX_G_DOOR_R,
            ),
        ],
        lp_in=ref.EN12354_4_ANNEX_G_LP_IN,
        area=ref.EN12354_4_ANNEX_G_SEGMENT_AREA,
        c_d=ref.EN12354_4_ANNEX_G_CD,
        r_prime_cap=ref.EN12354_4_ANNEX_G_RPRIME_CAP,
        octave_bands=[int(f) for f in ref.EN12354_4_ANNEX_G_BANDS],
    )
    rp_ok = np.allclose(
        np.asarray(res.r_prime)[:3], ref.EN12354_4_ANNEX_G_SIDE1_RPRIME_LOW, atol=0.05
    )
    lw = np.asarray(res.l_w)[:2]
    exp = np.asarray(ref.EN12354_4_ANNEX_G_SIDE1_LW_LOW)
    out = numeric(0.0, float(np.max(np.abs(lw - exp))), 0.1, unit="dB", places=3)
    return dataclasses.replace(
        out,
        expected=f"LW 63/125 Hz {ref.EN12354_4_ANNEX_G_SIDE1_LW_LOW} dB (+/-0.1)",
        computed=f"LW {np.round(lw, 1).tolist()} dB",
        passed=bool(rp_ok and out.passed),
    )


@register(
    "Building prediction & uncertainty",
    "EN 12354-4:2000 Annex E / Table G.9",
    "Exterior level of all four Table G.9 reception cells",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_en12354_4_propagation() -> Outcome:
    # (width, height, distance, printed A'tot, side LWA, printed Lp).
    cells = [
        (
            *ref.EN12354_4_ANNEX_G_ATTENUATION[0],
            ref.EN12354_4_ANNEX_G_SIDE1_LWA,
            ref.EN12354_4_ANNEX_G_LP_SIDE1_D5,
        ),
        (
            *ref.EN12354_4_ANNEX_G_ATTENUATION[1],
            ref.EN12354_4_ANNEX_G_SIDE1_LWA,
            ref.EN12354_4_ANNEX_G_LP_SIDE1_D25,
        ),
        (
            *ref.EN12354_4_ANNEX_G_ATTENUATION[2],
            ref.EN12354_4_ANNEX_G_SIDE4_LWA,
            ref.EN12354_4_ANNEX_G_LP_SIDE4_D5,
        ),
        (
            *ref.EN12354_4_ANNEX_G_ATTENUATION[3],
            ref.EN12354_4_ANNEX_G_SIDE4_LWA,
            ref.EN12354_4_ANNEX_G_LP_SIDE4_D25,
        ),
    ]
    worst = 0.0
    computed_lp = []
    for w, h, d, a_tot, lwa, lp_expected in cells:
        att = float(ph.building.outdoor_attenuation(w, h, d))
        lp = float(ph.building.outdoor_level(lwa, att))
        worst = max(worst, abs(att - a_tot), abs(lp - lp_expected))
        computed_lp.append(lp)
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="Lp 36,6 / 28,5 / 44,6 / 37,3 dB (+/-0.05)",
        computed_label="Lp " + " / ".join(f"{v:.1f}" for v in computed_lp) + " dB",
        # Each receiver prints its total attenuation and its level.
        cells=2 * len(cells),
        printed=cell_print([(cell[3], cell[5]) for cell in cells]),
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-1:2020 Table 2",
    "Airborne band uncertainty, situation A @ 1 kHz",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso12999_table2_band() -> Outcome:
    res = ph.building.band_uncertainty("airborne", "A")
    idx = list(res.frequencies).index(1000)
    computed = float(res.uncertainties[idx])
    return numeric(
        ref.ISO12999_1_TABLE2_AIRBORNE_A_1000HZ, computed, 1e-9, unit="dB", places=3
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-1:2020 Annex B, Table B.2",
    "One-decimal single numbers Rw / Rw+C50-5000 / Rw+Ctr,50-5000",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso12999_annex_b_values() -> Outcome:
    res = ph.building.weighted_rating_extended(
        ref.ISO12999_1_ANNEX_B_RI,
        frequencies=ref.ISO12999_1_ANNEX_B_FREQ,
        one_decimal=True,
    )
    assert res.c_50_5000 is not None
    assert res.ctr_50_5000 is not None
    rw = float(res.rating)
    rw_c = rw + float(res.c_50_5000)
    rw_ctr = rw + float(res.ctr_50_5000)
    printed = (
        ref.ISO12999_1_ANNEX_B_RW,
        ref.ISO12999_1_ANNEX_B_RW_C50_5000,
        ref.ISO12999_1_ANNEX_B_RW_CTR50_5000,
    )
    worst = max(
        abs(got - want) for got, want in zip((rw, rw_c, rw_ctr), printed, strict=True)
    )
    # Each of the three single numbers is printed to one decimal, so each is
    # held to half a unit of it.
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=2,
        expected_label=" / ".join(f"{v:.1f}" for v in printed) + " dB",
        computed_label=f"{rw:.1f} / {rw_c:.1f} / {rw_ctr:.1f} dB",
        cells=len(printed),
        printed=cell_print(printed),
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-1:2020 Annex B, Formulae (B.2)/(B.6)",
    "Single-number uncertainties (uncorrelated 0.6/0.8; correlated u(Rw) 1.9)",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_iso12999_annex_b_uncertainties() -> Outcome:
    from phonometry.building.measurement.ratings import (
        _SPECTRUM1_50_5000,
        _SPECTRUM2_50_5000,
    )

    ri = np.asarray(ref.ISO12999_1_ANNEX_B_RI, dtype=float)
    ui = np.asarray(ref.ISO12999_1_ANNEX_B_UI, dtype=float)
    u_c = float(
        ph.building.single_number_uncertainty_uncorrelated(
            ui, np.asarray(_SPECTRUM1_50_5000, dtype=float) - ri
        )
    )
    u_ctr = float(
        ph.building.single_number_uncertainty_uncorrelated(
            ui, np.asarray(_SPECTRUM2_50_5000, dtype=float) - ri
        )
    )
    up = ph.building.weighted_rating_extended(
        ri + ui, frequencies=ref.ISO12999_1_ANNEX_B_FREQ, one_decimal=True
    ).rating
    down = ph.building.weighted_rating_extended(
        ri - ui, frequencies=ref.ISO12999_1_ANNEX_B_FREQ, one_decimal=True
    ).rating
    u_rw = (float(up) - float(down)) / 2.0
    worst = max(
        abs(u_c - ref.ISO12999_1_ANNEX_B_U_UNCORR_C),
        abs(u_ctr - ref.ISO12999_1_ANNEX_B_U_UNCORR_CTR),
        abs(u_rw - ref.ISO12999_1_ANNEX_B_U_CORR_RW),
    )
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=4,
        expected_label=(
            f"u_uncorr {ref.ISO12999_1_ANNEX_B_U_UNCORR_C} / "
            f"{ref.ISO12999_1_ANNEX_B_U_UNCORR_CTR} dB; "
            f"u_corr(Rw) {ref.ISO12999_1_ANNEX_B_U_CORR_RW} dB, each +/-0.05 dB"
        ),
        computed_label=f"{u_c:.4f} / {u_ctr:.4f} dB; {u_rw:.4f} dB",
        cells=3,
        printed=cell_print(
            ref.ISO12999_1_ANNEX_B_U_UNCORR_C,
            ref.ISO12999_1_ANNEX_B_U_UNCORR_CTR,
            ref.ISO12999_1_ANNEX_B_U_CORR_RW,
        ),
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-1:2020 Clause 8 / Table 8",
    "Expanded uncertainty U = 1.96 u (95 % two-sided, Rw sit. A)",
    basis=Basis.CLOSED_FORM,
)
def _chk_iso12999_expanded() -> Outcome:
    u = ref.ISO12999_1_RW_A_STANDARD_UNCERTAINTY
    expected = ref.ISO12999_1_COVERAGE_K_95 * u
    computed = float(ph.building.insulation_expanded_uncertainty(u, coverage=0.95))
    return numeric(expected, computed, 1e-9, unit="dB", places=6)


@register(
    "Building prediction & uncertainty",
    "ISO 12999-2:2020 Table 4 / Formula (1)",
    "Absorption coefficient +/-U (k=2), reproducibility, 20 x 1/3-oct bands",
    basis=Basis.RECORD,
)
def _chk_iso12999_2_table4() -> Outcome:
    res = ph.materials.sound_absorption_coefficient_uncertainty(
        ref.ISO12999_2_TABLE4_ALPHA_S,
        frequencies=ref.ISO12999_2_TABLE4_FREQ,
        coverage=0.95,
    )
    got = res.reported_expanded_uncertainty
    expected = np.asarray(ref.ISO12999_2_TABLE4_U_K2, dtype=float)
    ok = bool(np.array_equal(got, expected))
    return Outcome(
        expected=f"U(k=2) = {expected.tolist()}",
        computed=f"U(k=2) = {got.tolist()}",
        delta="exact",
        passed=ok,
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-2:2020 Table 5 / Formula (4)",
    "Practical coefficient +/-U (k=2), reproducibility, 5 octave bands",
    basis=Basis.RECORD,
)
def _chk_iso12999_2_table5() -> Outcome:
    res = ph.materials.practical_coefficient_uncertainty(
        ref.ISO12999_2_TABLE5_ALPHA_P, frequencies=ref.ISO12999_2_TABLE5_FREQ
    )
    got = res.reported_expanded_uncertainty
    expected = np.asarray(ref.ISO12999_2_TABLE5_U_K2, dtype=float)
    ok = bool(np.array_equal(got, expected))
    return Outcome(
        expected=f"U(k=2) = {expected.tolist()}",
        computed=f"U(k=2) = {got.tolist()}",
        delta="exact",
        passed=ok,
    )


@register(
    "Building prediction & uncertainty",
    "ISO 12999-2:2020 Clause 7, Examples 1/2",
    "Single-number U (k=2): alpha_w and DLalpha,NRD",
    basis=Basis.RECORD,
)
def _chk_iso12999_2_single_numbers() -> Outcome:
    u_aw = float(
        ph.materials.weighted_coefficient_uncertainty(
            ref.ISO12999_2_ALPHA_W_EXAMPLE
        ).reported_expanded_uncertainty[0]
    )
    u_dl = float(
        ph.materials.single_number_rating_uncertainty(
            ref.ISO12999_2_DLALPHA_EXAMPLE
        ).reported_expanded_uncertainty[0]
    )
    ok = u_aw == ref.ISO12999_2_ALPHA_W_U_K2 and u_dl == ref.ISO12999_2_DLALPHA_U_K2
    return Outcome(
        expected=f"alpha_w +/-{ref.ISO12999_2_ALPHA_W_U_K2}, "
        f"DLalpha +/-{ref.ISO12999_2_DLALPHA_U_K2} dB",
        computed=f"alpha_w +/-{u_aw}, DLalpha +/-{u_dl} dB",
        delta="exact",
        passed=ok,
    )
