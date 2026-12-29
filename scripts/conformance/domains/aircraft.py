#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Aircraft and rotorcraft noise, from certification to airport contours.

The certification side: the ICAO Annex 16 effective perceived noise level
chain (noy conversion, tone correction, duration correction) and the IEC 61265
requirements on the equipment that measures it, with the SAE ARP 866A and 5534
atmospheric absorption underneath.

The airport-contour side: the ECAC Doc 29 single-event chain - noise-power
-distance interpolation, the noise fraction of a finite segment, impedance and
directivity adjustments, event assembly - checked against the reference
workbook that ships with the document, and the ECAC Doc 32 rotorcraft chain
with the NORAH2 guidance values for ground plane, flow resistivity and
diffraction.
"""

from __future__ import annotations

import csv
import math
from importlib.resources import files
from typing import TYPE_CHECKING, Literal

import norah2_files as nf
import numpy as np

import phonometry as ph

from ..registry import (
    Basis,
    Outcome,
    aircraft_test_data,
    count,
    exact,
    numeric,
    register,
    within_cells,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from types import ModuleType

    from phonometry.aircraft import ANPNPDCurves, RotorcraftHemisphere

_AIRCRAFT = "Aircraft noise (ICAO Annex 16 / IEC 61265)"


@register(
    _AIRCRAFT,
    "ECAC Doc 29 noise fraction (half path)",
    "Finite-segment correction ΔF for a perpendicular foot at the segment start, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecac_noise_fraction() -> Outcome:
    # A half-infinite segment (Sp at the start) receives half the energy: −3.01 dB.
    got = float(ph.aircraft.noise_fraction(0.0, 1.0e9, 100.0))
    return exact(-10.0 * math.log10(2.0), got, unit="dB", places=4)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 single-event chain",
    "SEL of a long level flyover vs the infinite-path limit LE∞ + ΔI − Λ, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecac_event_level() -> Outcome:
    # A long straight level segment through the CPA reduces to the infinite-path
    # baseline plus the geometry corrections (ΔF → 0, ΔV = 0 at Vref).
    npd_p = [8000.0, 12000.0]
    npd_d = [60.0, 120.0, 240.0, 480.0, 960.0, 1920.0, 3840.0]
    sel = [
        [98.0, 92.0, 86.0, 80.0, 74.0, 68.0, 62.0],
        [102.0, 96.0, 90.0, 84.0, 78.0, 72.0, 66.0],
    ]
    lmax = [
        [94.0, 88.0, 82.0, 76.0, 70.0, 64.0, 58.0],
        [98.0, 92.0, 86.0, 80.0, 74.0, 68.0, 62.0],
    ]
    vref = 160.0 * 0.514444

    xs = np.linspace(-400000.0, 400000.0, 801)
    path = np.column_stack(
        [
            xs,
            np.zeros_like(xs),
            np.full_like(xs, 300.0),
            np.full_like(xs, 10000.0),
            np.full_like(xs, vref),
        ]
    )
    got = ph.aircraft.event_level(
        path, [0.0, 300.0, 0.0], npd_p, npd_d, sel, lmax, metric="exposure"
    ).level
    dp = math.hypot(300.0, 300.0)
    beta = math.degrees(math.acos(300.0 / dp))
    expected = (
        ph.aircraft.npd_level(npd_p, npd_d, sel, 10000.0, dp)
        + ph.aircraft.impedance_adjustment()
        + ph.aircraft.engine_installation_correction(beta, "wing")
        - ph.aircraft.lateral_attenuation(beta, 300.0)
    )
    # The path ends 400 km either side of the CPA, so the finite-segment
    # correction the limit neglects is 10 lg((F(a) - F(-a))/pi) with
    # F(a) = a/(1 + a^2) + atan(a), a = 400 km over the scaled distance
    # d0 10^((SEL - LAmax)/10), d0 = (2/pi) Vref t0 and t0 = 1 s: -6.6e-11 dB,
    # which the row keeps. The energy sum over the 800 segments is good to
    # gamma_800 = 800 u of itself, 3.9e-13 dB, inside machine rounding.
    scaled = 2.0 / math.pi * vref * 1.0 * 10.0 ** ((98.0 - 94.0) / 10.0)
    end = 400000.0 / scaled

    def segment(a: float) -> float:
        return a / (1.0 + a * a) + math.atan(a)

    finite = 10.0 * math.log10((segment(end) - segment(-end)) / math.pi)
    return exact(expected + finite, float(got), unit="dB", places=3)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 impedance adjustment (standard atmosphere)",
    "Acoustic-impedance adjustment of NPD data at 15 °C / 101.325 kPa (Eq. 4-6/4-7), dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_ecac_impedance() -> Outcome:
    # ECAC Doc 29 Vol 2 §4.2.1 states the standard-atmosphere adjustment is
    # +0.074 dB (ρc = 416.86, reference impedance 409.81 N·s/m³).
    return numeric(
        0.074,
        float(ph.aircraft.impedance_adjustment()),
        5e-4,
        unit="dB",
        places=4,
    )


@register(
    _AIRCRAFT,
    "ECAC Doc 29 reference workbook (segment Λ)",
    "Lateral attenuation of a climbing segment vs the ECAC Vol 3 Part 1 workbook, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecac_workbook_segment() -> Outcome:
    # ECAC Doc 29 5th ed. Vol 3 Part 1 reference workbook, sheet
    # B-2_Segment_Results, case JETFAC receptor R02 segment 1 (climbing): the
    # workbook lists β = 4.2226°, lateral displacement 81363.28 ft (24799.6 m)
    # and Λ = 6.3769 dB. Here we anchor the Λ(β, ℓ) formula to those reference
    # values (the β/φ geometry itself is validated in tests/test_airport_noise).
    beta_ref, lateral_m = 4.2225708672848326, 81363.282937365 * 0.3048
    got = float(ph.aircraft.lateral_attenuation(beta_ref, lateral_m))
    return exact(6.376859416549976, got, unit="dB", places=4)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 start-of-roll directivity (jet)",
    "ΔSOR behind a takeoff ground-roll segment vs the Vol 3 Part 1 workbook, dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="ECAC Doc 29 5th ed. Vol 3 Part 1 reference workbook, sheet B-2",
)
def _chk_ecac_start_of_roll() -> Outcome:
    # ECAC Doc 29 5th ed. Vol 3 Part 1 workbook, case JETFDC: at ψ = 112.8895°,
    # dSOR = 217.09 m the turbofan directivity (Eq. 4-24a) is +0.3196 dB. The
    # workbook's cell, read unrounded, is 0.3196123952545804 dB.
    psi = math.degrees(math.acos(-277.0333103634763 / 712.241184677967))
    got = float(
        ph.aircraft.start_of_roll_directivity(psi, 712.2487410040754 * 0.3048, "jet")
    )
    return numeric(0.3196123952545804, got, 1e-11, unit="dB", places=4)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 start-of-roll directivity (turboprop)",
    "ΔSOR behind a takeoff ground-roll segment (turboprop, Eq. 4-24b), dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="ECAC Doc 29 5th ed. Vol 3 Part 1 reference workbook, sheet B-2",
)
def _chk_ecac_start_of_roll_prop() -> Outcome:
    # Same workbook, case PROPDC: at ψ = 128.1824°, dSOR = 254.44 m the turboprop
    # directivity (Eq. 4-24b) is +1.0943 dB; the workbook's cell, read
    # unrounded, is 1.09434433842398 dB.
    got = float(
        ph.aircraft.start_of_roll_directivity(
            math.degrees(math.acos(-516.0232856301305 / 834.7574985665256)),
            834.7639458694055 * 0.3048,
            "turboprop",
        )
    )
    return numeric(1.09434433842398, got, 1e-8, unit="dB", places=4)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 workbook event assembly (JETFDS/R03, behind SOR)",
    "Energy sum of the reference per-segment SELs vs the B-1 event total, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc29_event_assembly() -> Outcome:
    # Doc 29 5th ed. Vol 3 Part 1 workbook, departure case JETFDS receptor R03
    # (centreline behind the start of roll): the Eq. 4-11 energy sum of the 29
    # reference segment SELs must reproduce the B-1 total 74.73 dB. No oracle
    # exists for per-event LAmax, non-zero bank angles or the Annex 16
    # bandsharing adjustment (no ETM worked example); registered gaps.
    workbook = aircraft_test_data("doc29_workbook_data")
    rows = workbook.SEGMENTS[("JETFDS", "R03")]
    total = 10.0 * math.log10(sum(10.0 ** (r[-1] / 10.0) for r in rows))
    return numeric(workbook.B1[("JETFDS", "R03")], total, 0.005, unit="dB", places=4)


# ARP 5534 §3.2.2 splits the SAE Method at a mid-band attenuation of
# δ_t = 150 dB: Eq. 7 below it, Eq. 8 above. The library takes a path length
# rather than a δ_t, so the split is reached by scaling the path: one call at
# unit length returns α, and 150/α is the length at which δ_t lands exactly on
# the split. A hair either side of that length picks one branch or the other,
# and each is then judged against the *other* branch's printed formula, which
# is what continuity at the split means. At 10 kHz the split falls at a slant
# range of about 1.5 km, well inside the certification geometry.
_SPLIT_BAND_HZ = 10000.0


def _arp5534_at_split(offset: float) -> float:
    """Library δ_B (dB) at the path whose δ_t is ``150 (1 + offset)`` dB."""
    alpha = float(
        ph.aircraft.band_attenuation_arp5534([_SPLIT_BAND_HZ], 1.0).midband_attenuation[
            0
        ]
    )
    res = ph.aircraft.band_attenuation_arp5534(
        [_SPLIT_BAND_HZ], 150.0 / alpha * (1.0 + offset)
    )
    return float(res.band_attenuation[0])


@register(
    _AIRCRAFT,
    "SAE ARP 5534 low branch at the split (Eq. 7)",
    "SAE-Method δ_B just below δ_t = 150 dB against Eq. 7 written out, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_arp5534_continuity() -> Outcome:
    # The library on its Eq. 7 branch just below the split, against Eq. 7 with
    # its printed constants at the same δ_t, exact to machine rounding. The two
    # printed branches do not meet to the digit there (123.953 dB against
    # 123.95 dB), so each is held to its own formula.
    a, b, c, d, e = 0.867942, 0.111761, 0.95824, 0.008191, 1.6
    dt = 150.0 * (1.0 - 1e-9)
    eq7 = a * dt * (1.0 + b * (c - d * dt)) ** e
    return exact(eq7, _arp5534_at_split(-1e-9), unit="dB", places=3)


@register(
    _AIRCRAFT,
    "SAE ARP 5534 high branch at the split (Eq. 8)",
    "SAE-Method δ_B just above δ_t = 150 dB against Eq. 8 written out, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_arp5534_high_branch() -> Outcome:
    # The mirror of the row above: the library on its Eq. 8 branch against
    # Eq. 8, so a wrong constant in either printed formula has a row that
    # fails on it.
    eq8 = 9.2 + 0.765 * 150.0 * (1.0 + 1e-9)
    return exact(eq8, _arp5534_at_split(1e-9), unit="dB", places=3)


@register(
    _AIRCRAFT,
    "EASA ANP database round-trip",
    "Interpolated NPD level at a tabulated node vs the published ANP value, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_anp_round_trip() -> Outcome:
    # Independent oracle: the EASA ANP database's own published NPD values
    # (curated subset shipped under aircraft/data/anp). At a tabulated
    # (power, distance) node the loader/interpolation must recover the
    # published value exactly. Boeing 747-100 (JT9DBD), departure SEL,
    # 28000 lb corrected net thrust, 2000 ft slant distance = 98.8 dB.
    curves = ph.aircraft.load_anp_database().npd_curves("747100", "departure", "SEL")
    got = curves.level(28000.0, 2000.0 * 0.3048)
    return exact(98.8, got, unit="dB", places=4)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 NPD interpolation",
    "Log-linear NPD level at the log-midpoint distance (Eq. 4-4), dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ecac_npd() -> Outcome:
    # Log-midpoint distance -> arithmetic mean of the bracketing node levels.
    p, d = [1000.0, 2000.0], [200.0, 400.0, 800.0, 1600.0]
    lv = [[100.0, 94.0, 88.0, 82.0], [110.0, 104.0, 98.0, 92.0]]
    got = ph.aircraft.npd_level(p, d, lv, 1000.0, math.sqrt(200.0 * 400.0))
    return exact(97.0, got, unit="dB", places=4)


_ROTORCRAFT = "Rotorcraft noise (ECAC Doc 32 / NORAH2)"
#: Slant distance beyond which the Case 4 history row judges the steps, in m.
_DOC32_FAR_M = 1500.0


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 atmospheric attenuation (Table 4)",
    "ΔLa over a 1 km excess path at 1 kHz vs the NORAH2 guidance Table 4, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc32_atmospheric() -> Outcome:
    # NORAH2 guidance Table 4: 6.3 dB/km at 1 kHz (ICAO reference conditions),
    # printed to a tenth. The table lists the slope of the SAE band mapping at
    # zero attenuation times Eq. 27 (6.319 dB/km here); the mapping over a
    # 1 km path gives 6.267 dB, and both print as 6.3. The pure-tone term
    # without the mapping gives 6.186 dB, outside the half tenth.
    got = -float(ph.aircraft.atmospheric_adjustment([1000.0], 1000.0 + 60.0)[0])
    return numeric(6.3, got, 0.05, unit="dB", places=3)


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 spherical spreading",
    "ΔLs at ten times the 60 m hemisphere reference distance (Eq. 24), dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_spreading() -> Outcome:
    return exact(
        -20.0,
        float(ph.aircraft.spherical_spreading_adjustment(600.0)),
        unit="dB",
        places=3,
    )


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 ground effect (rigid limit)",
    "ΔLg over a rigid surface at grazing incidence tends to +6 dB (Eq. 29), dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc32_ground() -> Outcome:
    # Over a near-rigid surface (Zs -> inf), coherent reflection at a small path
    # difference reinforces the direct ray towards the +6.02 dB pressure-doubling
    # limit. A low frequency and near-grazing geometry approaches it.
    got = float(
        ph.aircraft.ground_effect_adjustment(
            [20.0], 50.0, 1.2, 400.0, flow_resistivity="H"
        )[0]
    )
    # Eq. (29) states the limit as +6 dB, a whole decibel.
    return numeric(6.0, got, 0.5, unit="dB", places=3)


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 propagation chain (NORAH2 prototype)",
    "LA history of the R22 approach over hard ground vs the NORAH2 prototype,"
    " worst of the steps beyond 1.5 km, dB(A)",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="NORAH2 prototype (EASA.2020.FC.06), LA printed to 0.01 dB",
)
def _chk_doc32_chain() -> Outcome:
    # NORAH2 prototype ARP Case 4 (R22_H1_APP_STD2_NE, microphone at the
    # origin, hr = 0.2 m, sigma = 1e6 Pa·s/m2, EASA.2020.FC.06): the .his file
    # prints LA to a hundredth of a decibel at each step, so each step is
    # held to half a unit of it, 0.005 dB, plus what the terms the guidance
    # does not fix to that precision move a step by. Beyond 1.5 km those are
    # the absorption of each band, which the SAE band mapping and the
    # A-weighting carry: the pure-tone attenuation at the band centre puts
    # the steps 0.045 dB above the print, and the analytic A-weighting at the
    # nominal frequencies in place of the tabulated one 0.032 dB below it. A
    # reading of either within the text moves a step by up to their sum. The
    # 98 nearer steps carry up to 0.021 dB from other terms and are held in
    # tests/aircraft/test_rotorcraft_norah2.py.
    root = nf.committed_release()
    r22 = nf.r22_set(root)
    case = nf.event_case(root / "ARP" / "Case4" / "SE", "R22_H1_APP_STD2_NE", r22)
    res = ph.aircraft.rotorcraft_event_level(
        r22["hemispheres"],
        r22["airspeeds"],
        r22["path_angles_deg"],
        case.path["times"],
        case.path["positions"],
        case.receiver,
        level_offset=case.path["ddb"],
        ground=case.ground,
        track_state=case.track_state,
        interpolation=case.interpolation,
    )
    far = case.rows[:, 5] >= _DOC32_FAR_M
    dev = np.asarray(res.a_levels)[far] - case.rows[far, 9]
    worst = float(dev[int(np.argmax(np.abs(dev)))])
    rms = float(np.sqrt(np.mean(dev**2)))
    return numeric(
        0.0,
        worst,
        0.082,  # 0.005 + 0.045 + 0.032
        unit="dB(A)",
        places=4,
        expected_label="the printed LA at every step beyond 1.5 km",
        computed_label=(
            f"worst step {worst:+.4f} dB(A) over {int(far.sum())} steps; mean "
            f"{float(dev.mean()):+.4f} dB(A), rms {rms:.4f} dB(A)"
        ),
    )


def _uniform_hemisphere(
    level: float, bands: list[float] | None = None
) -> RotorcraftHemisphere:
    """A synthetic hemisphere with one uniform level on the standard 10° grid."""
    freqs = np.asarray(bands if bands is not None else [50.0], dtype=np.float64)
    az = np.arange(-90.0, 91.0, 10.0)
    po = np.arange(0.0, 181.0, 10.0)
    return ph.aircraft.RotorcraftHemisphere(
        frequencies=freqs,
        azimuth_deg=az,
        polar_deg=po,
        levels=np.full((az.size, po.size, freqs.size), level),
    )


@register(
    _ROTORCRAFT,
    "NORAH2 guidance §A.3.5 ring derivation (constant φ)",
    "Hemisphere rim bin (φ, θ) = (+90°, 150°) vs the ring level at +150°, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_hover_ring() -> Outcome:
    # Table 3, Approaches 2/3: the in-ground-hover ring extends to the
    # hemisphere assuming constant directivity in phi, so the starboard rim
    # bin at theta = 150 reads the ring at +150 deg. Ring level = 60 +
    # bearing/10 dB -> 75 dB by hand.
    brg = np.arange(-180.0, 151.0, 30.0)
    h = ph.aircraft.hover_ring_hemisphere(
        frequencies=[500.0], bearings=brg, levels=(60.0 + brg / 10.0)[:, None]
    )
    got = float(ph.aircraft.hemisphere_source_level(h, 90.0, 150.0)[0])
    return exact(75.0, got, unit="dB", places=3)


@register(
    _ROTORCRAFT,
    "NORAH2 guidance §A.3.5 Table 3 (Approach 3 HOGE offset)",
    "Out-of-ground-hover minus in-ground-hover level of a derived bin, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_hover_offset() -> Outcome:
    # Table 3, Approach 3: LA_HOGE(theta) = LA_HIGE(theta) + 12 dB from the
    # in-ground-hover disk. A uniform 80 dB ring derives to 92 dB everywhere;
    # the bin under the aircraft is compared.
    hige = ph.aircraft.hover_ring_hemisphere(
        frequencies=[500.0],
        bearings=np.arange(-180.0, 151.0, 30.0),
        levels=np.full((12, 1), 80.0),
    )
    hoge = ph.aircraft.hover_derived_hemisphere(hige, "out_of_ground_hover")
    got = float(
        ph.aircraft.hemisphere_source_level(hoge, 0.0, 90.0)[0]
        - ph.aircraft.hemisphere_source_level(hige, 0.0, 90.0)[0]
    )
    return exact(12.0, got, unit="dB", places=3)


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 flight-condition interpolation (NORAH2 Eq. 8)",
    "Distance-scaled triangle blend of three uniform hemispheres, hand-checked, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_flight_condition() -> Outcome:
    # Conditions (V, gamma) = (50, 0), (70, 0), (60, 10); query (60, 2.5).
    # Normalised (Eq. 3-6, Ffc = 2, spans 20 kt / 10 deg): points (2.5, 0),
    # (3.5, 0), (3.0, 2), query (3.0, 0.5) -> deltas sqrt(0.5), sqrt(0.5), 1.5
    # (Eq. 7) -> weights 0.404629, 0.404629, 0.190743 (Eq. 8). Uniform levels
    # 100 / 90 / 95 dB blend to 10*lg(sum w*10^(L/10)) = 97.0364 dB.
    inverse = (1.0 / math.sqrt(0.5), 1.0 / math.sqrt(0.5), 1.0 / 1.5)
    weights = [w / sum(inverse) for w in inverse]
    blend = 10.0 * math.log10(
        sum(
            w * 10.0 ** (level / 10.0)
            for w, level in zip(weights, (100.0, 90.0, 95.0), strict=True)
        )
    )
    hems = [
        _uniform_hemisphere(100.0),
        _uniform_hemisphere(90.0),
        _uniform_hemisphere(95.0),
    ]
    got = float(
        ph.aircraft.interpolated_source_level(
            hems, [50.0, 70.0, 60.0], [0.0, 0.0, 10.0], 60.0, 2.5, 0.0, 90.0
        )[0]
    )
    return exact(blend, got, unit="dB", places=10)


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 flight-path kinematics (Eq. 17)",
    "Airspeed of a straight climbing track, 40 m/s ground speed at a 5° path angle, m/s",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_kinematics() -> Outcome:
    # Constant-velocity track: Vg = 40 m/s at heading 30 deg, path angle 5 deg
    # -> VA = 40/cos(5 deg) = 40.152794 m/s (Eq. 16/17).
    t = np.arange(0.0, 10.5, 0.5)
    vg, gamma = 40.0, np.radians(5.0)
    heading = np.radians(30.0)
    pos = np.column_stack(
        [
            vg * np.sin(heading) * t,
            vg * np.cos(heading) * t,
            100.0 + vg * np.tan(gamma) * t,
        ]
    )
    kin = ph.aircraft.flight_path_kinematics(t, pos)
    return exact(
        vg / math.cos(gamma), float(kin.airspeed_m_s[10]), unit="m/s", places=9
    )


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 retarded time (Eq. 22)",
    "Recorded-time delay at 100 m slant distance, r/c with c = 346.1 m/s, s",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_retarded_time() -> Outcome:
    # Level flyover directly over the receiver: at the closest-approach step the
    # slant distance is 101.2 - (0 + 1.2) = 100.0 m and t_r - t_e = 100/346.1
    # = 0.288934 s.
    t = np.arange(0.0, 20.5, 0.5)
    pos = np.column_stack([np.zeros_like(t), 50.0 * (t - 10.0), np.full_like(t, 101.2)])
    res = ph.aircraft.rotorcraft_event_level(
        [_uniform_hemisphere(100.0)],
        [50.0],
        [0.0],
        t,
        pos,
        (0.0, 0.0),
        ground=ph.aircraft.RotorcraftGround(
            receiver_height_m=1.2, flow_resistivity="H"
        ),
    )
    k = int(np.argmin(res.distances_m))
    return exact(
        100.0 / 346.1,
        float(res.times[k] - res.emission_times[k]),
        scale=100.0,
        unit="s",
        places=10,
    )


@register(
    _ROTORCRAFT,
    "ECAC Doc 32 single event (Eq. 27)",
    "SEL − LASmax of a constant-speed level flyover, 10·lg(π·d/V) closed form, dB",
    basis=Basis.SIMULATION,
)
def _chk_doc32_event_sel() -> Outcome:
    # Single 31.5 Hz band over class-H ground with a 0.1 m receiver: dLg stays
    # within 0.03 dB of the +6 dB pressure doubling along the whole path, so the
    # exposure integral is the Lorentzian closed form SEL - LASmax =
    # 10·lg(pi*d/V) = 7.982 dB for d = 100 m and V = 50 m/s (truncation and
    # absorption stay below 0.1 dB with the track spanning +-6 km).
    t = np.arange(0.0, 240.1, 0.5)
    pos = np.column_stack(
        [np.zeros_like(t), 50.0 * (t - 120.0), np.full_like(t, 100.1)]
    )
    res = ph.aircraft.rotorcraft_event_level(
        [_uniform_hemisphere(100.0, [31.5])],
        [50.0],
        [0.0],
        t,
        pos,
        (0.0, 0.0),
        ground=ph.aircraft.RotorcraftGround(
            receiver_height_m=0.1, flow_resistivity="H"
        ),
    )
    return numeric(7.982, res.sel - res.la_max, 0.1, unit="dB", places=3)


@register(
    _ROTORCRAFT,
    "NORAH2 guidance mean ground plane (Eq. 36-40)",
    "Intercept of the plane fitted to a symmetric 20 m roofline, hand-checked, m",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_mean_plane() -> Outcome:
    # Roof (0,0)-(100,20)-(200,0): by symmetry the continuous least-squares
    # line is horizontal at the mean height, area/span = 2000/200 = 10 m.
    res = ph.aircraft.mean_ground_plane([0.0, 100.0, 200.0], [0.0, 20.0, 0.0])
    return exact(10.0, res.intercept, unit="m", places=4)


@register(
    _ROTORCRAFT,
    "NORAH2 guidance mean flow resistivity (Eq. 41)",
    "Log-average of equal 1e4 and 1e6 Pa·s/m2 halves, hand-checked, Pa·s/m2",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_mean_sigma() -> Outcome:
    # Equal lengths: sigma_bar = 10^((log 1e4 + log 1e6)/2) = 1e5 by hand.
    got = ph.aircraft.mean_flow_resistivity([120.0, 120.0], [1.0e4, 1.0e6])
    return exact(1.0e5, got, unit="Pa·s/m²", places=1)


@register(
    _ROTORCRAFT,
    "NORAH2 guidance diffraction at grazing (Eq. 42)",
    "Pure diffraction with the edge on the line of sight, 10·lg 3, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_diffraction_grazing() -> Outcome:
    got = float(
        ph.aircraft.diffraction_attenuation([1000.0], 0.0, edge_height_m=10.0)[0]
    )
    return exact(10.0 * math.log10(3.0), got, unit="dB", places=10)


@register(
    _ROTORCRAFT,
    "NORAH2 guidance screening path difference (§A.4.5)",
    "Rubber-band delta over a 40 m hill, hand-checked geometry, m",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc32_screening_delta() -> Outcome:
    # Source (0, 20), receiver (400, 1.2), single edge at (200, 40):
    # delta = SO + OR - SR = sqrt(200^2+20^2) + sqrt(200^2+38.8^2)
    #         - sqrt(400^2+18.8^2) = 4.28480 m by hand.
    res = ph.aircraft.terrain_screening_adjustment(
        frequencies=[500.0],
        source=(0.0, 20.0),
        receiver=(400.0, 1.2),
        distances_m=[0.0, 190.0, 200.0, 210.0, 400.0],
        heights_m=[0.0, 0.0, 40.0, 0.0, 0.0],
    )
    expected = np.hypot(200.0, 20.0) + np.hypot(200.0, 38.8) - np.hypot(400.0, 18.8)
    return exact(float(expected), res.path_difference, scale=400.0, unit="m", places=5)


def _arp5534_saturation_ratio(temperature_k: float) -> float:
    """ARP 5534 Eqs. 5-6 as page 8 of the 2021 reaffirmation prints them."""
    t01 = 273.16
    v = (
        10.79586 * (1.0 - t01 / temperature_k)
        - 5.02808 * math.log10(temperature_k / t01)
        + 1.50474e-4 * (1.0 - 10.0 ** (-8.29692 * (temperature_k / t01 - 1.0)))
        + 0.42873e-3 * (-1.0 + 10.0 ** (4.76955 * (1.0 - t01 / temperature_k)))
        - 2.2195983
    )
    return float(10.0**v)


@register(
    _AIRCRAFT,
    "SAE ARP 5534 pure-tone coefficient (Eqs. 1-6)",
    "Mid-band α at 1 kHz, 25 °C, 70 % RH, 101.325 kPa, dB/m",
    basis=Basis.CLOSED_FORM,
)
def _chk_arp5534_coefficient() -> Outcome:
    # ARP 5534 §3.1 repeats the ISO 9613-1 coefficient in Eqs. 1-3 and writes
    # the saturation vapour pressure in its own form, Eqs. 5-6. ISO 9613-1
    # evaluated at the humidity that gives the molar concentration of Eq. 4
    # with that pressure is therefore the ARP 5534 coefficient.
    t_k = 298.15
    iso_annex_b = 10.0 ** (-6.8346 * (273.16 / t_k) ** 1.261 + 4.6151)
    same_h = 70.0 * _arp5534_saturation_ratio(t_k) / iso_annex_b
    expected = float(
        ph.environment.air_attenuation(
            1000.0,
            temperature_c=25.0,
            relative_humidity_percent=same_h,
            static_pressure_kpa=101.325,
            exact_midband=True,
        )
    )
    res = ph.aircraft.band_attenuation_arp5534(
        [1000.0], 1000.0, temperature_c=25.0, relative_humidity_percent=70.0
    )
    return exact(expected, float(res.coefficient_db_per_m[0]), unit="dB/m", places=6)


# ICAO Doc 9501 ETM Vol. I (2018) Table 3-7 turbofan spectrum (bands 1-2 blank).
_ETM_SPL_37 = [
    -999.0,
    -999.0,
    70.0,
    62.0,
    70.0,
    80.0,
    82.0,
    83.0,
    76.0,
    80.0,
    80.0,
    79.0,
    78.0,
    80.0,
    78.0,
    76.0,
    79.0,
    85.0,
    79.0,
    78.0,
    71.0,
    60.0,
    54.0,
    45.0,
]
# ICAO Doc 9501 ETM Vol. I (2018) Table 4-4 integrated-method EPNL example.
_ETM_PNLTR_44 = [
    84.62,
    85.84,
    85.37,
    88.57,
    88.82,
    88.03,
    88.76,
    87.06,
    86.92,
    90.39,
    89.89,
    91.00,
    90.08,
    89.71,
    89.61,
    90.21,
    91.14,
    92.10,
    93.68,
    94.89,
    95.87,
    97.06,
    97.40,
    96.23,
    94.73,
    92.30,
    88.75,
    86.96,
    85.41,
    83.88,
    83.01,
]
_ETM_DTR_44 = [
    0.3950,
    0.3950,
    0.3951,
    0.3951,
    0.3952,
    0.3953,
    0.3954,
    0.3956,
    0.3957,
    0.3960,
    0.3963,
    0.3967,
    0.3973,
    0.3981,
    0.3992,
    0.4009,
    0.4033,
    0.4066,
    0.4108,
    0.4153,
    0.4196,
    0.4231,
    0.4256,
    0.4273,
    0.4285,
    0.4294,
    0.4299,
    0.4304,
    0.4307,
    0.4309,
    0.4311,
]


@register(
    _AIRCRAFT,
    "ICAO Annex 16 Vol. I App. 2 Table A2-3",
    "Perceived noisiness at SPL(b), 1 kHz band, in noys",
    basis=Basis.CLOSED_FORM,
)
def _chk_ac_noy() -> Outcome:
    spl = np.full(24, -999.0)
    spl[13] = 40.0  # 1000 Hz, SPL(b) -> n = 1
    return exact(1.0, float(ph.aircraft.perceived_noisiness(spl)[13]), places=4)


@register(
    _AIRCRAFT,
    "ICAO Doc 9501 ETM Vol. I Table 3-7",
    "Tone correction of the turbofan example, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ac_tone() -> Outcome:
    return exact(2.0, ph.aircraft.tone_correction(_ETM_SPL_37), places=4)


@register(
    _AIRCRAFT,
    "ICAO Doc 9501 ETM Vol. I Table 4-4",
    "Integrated-method reference EPNL, EPNdB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_ac_epnl() -> Outcome:
    epnl = ph.aircraft.epnl_from_pnlt(
        np.array(_ETM_PNLTR_44), np.array(_ETM_DTR_44)
    ).epnl
    return numeric(92.61892, epnl, 5e-6, unit="EPNdB", places=6)


@register(
    _AIRCRAFT,
    "IEC 61265:1995 Table 1",
    "Directional-response tolerance at 4 kHz / 90°, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_ac_iec61265() -> Outcome:
    from phonometry.aircraft.measurement_system import (
        _iec61265_directional_limit,
    )

    return exact(2.0, _iec61265_directional_limit(4000.0, 90.0), unit="dB", places=1)


def _doc29_reference_jet() -> ph.aircraft.PerformanceAircraft:
    """The JETW reference turbofan of ECAC Doc 29 5th ed. Vol 3 Part 2.

    A hypothetical two-engine aeroplane invented for that volume's worked
    examples, with the coefficients its sheets C-1 to C-4 publish. Built here
    rather than read from a file because the volume is not redistributable, and
    carried whole -- the three C-2 thrust ratings and all eight C-4 flap
    configurations -- because a partial set does not fail: a procedure whose
    flap is missing would have to be flown in some other configuration, and the
    profile would no longer be the one the reference case names.
    """
    return ph.aircraft.PerformanceAircraft(
        aircraft_id="JETW",
        n_engines=2,
        max_static_thrust_lb=25000.0,
        max_landing_weight_lb=159222.0,
        jet_coefficients={
            "MaxTakeoff": ph.aircraft.JetEngineCoefficients(
                e=25000.0, f=-25.0, ga=0.3, gb=1e-5, h=0.0
            ),
            "MaxClimb": ph.aircraft.JetEngineCoefficients(
                e=16000.0, f=-4.0, ga=0.4, gb=-1e-5, h=0.0
            ),
            "IdleApproach": ph.aircraft.JetEngineCoefficients(
                e=1100.0, f=-6.5, ga=0.17, gb=-1e-5, h=0.0
            ),
        },
        # Sheet C-4, in its own order: drag ratio R, then the ground-roll
        # coefficient B of Eq. B-16 and the speed coefficient C/D of Eq. B-15
        # or Eq. B-75 where the sheet prints one rather than a dash.
        aerodynamic_coefficients={
            ("A", "5"): ph.aircraft.AerodynamicCoefficients(drag_ratio=0.07),
            ("A", "15"): ph.aircraft.AerodynamicCoefficients(drag_ratio=0.075),
            ("A", "25"): ph.aircraft.AerodynamicCoefficients(
                drag_ratio=0.1, ground_roll_coefficient=None, speed_coefficient=0.375
            ),
            ("A", "30"): ph.aircraft.AerodynamicCoefficients(
                drag_ratio=0.12, ground_roll_coefficient=None, speed_coefficient=0.35
            ),
            ("A", "ZERO"): ph.aircraft.AerodynamicCoefficients(drag_ratio=0.055),
            ("D", "1"): ph.aircraft.AerodynamicCoefficients(drag_ratio=0.06),
            ("D", "5"): ph.aircraft.AerodynamicCoefficients(
                drag_ratio=0.07, ground_roll_coefficient=0.0075, speed_coefficient=0.4
            ),
            ("D", "ZERO"): ph.aircraft.AerodynamicCoefficients(drag_ratio=0.055),
        },
    )


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix B take-off ground roll",
    "Equivalent take-off distance of reference case 6 (Eq. B-15/B-16), ft",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc29_takeoff_roll() -> Outcome:
    # Doc 29 5th ed. Vol 3 Part 2 workbook, sheet D2-(Departure_Results), case 6
    # (JETW, ICAO_A, sea level, 15 degC, 8 kt headwind): point 2 sits at
    # 4897.5 ft, the equivalent take-off distance of Eq. B-16 at the rotation
    # speed of Eq. B-15.
    profile = ph.aircraft.departure_profile(
        _doc29_reference_jet(),
        [
            ph.aircraft.DepartureStep(
                step_type="Takeoff", thrust_rating="MaxTakeoff", flap_id="5"
            )
        ],
        weight_lb=165347.0,
        aerodrome=ph.aircraft.Aerodrome(
            elevation_ft=0.0, temperature_c=15.0, headwind_kt=8.0
        ),
    )
    return numeric(4897.5, profile.points[1].distance_ft, 0.05, unit="ft", places=1)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix B approach thrust",
    "Corrected net thrust at the top of reference case 2A (Eq. B-40/B-48), lb",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc29_approach_thrust() -> Outcome:
    # Same workbook, sheet D1-(Arrival_Results), case 2A (JETW, Descend
    # procedure, sea level, 15 degC, no wind): point 1 is 533.1 lb per engine,
    # the descent thrust of Eq. B-40 after the non-standard-headwind correction
    # of Eq. B-48. The whole approach is solved backwards from the Land step,
    # so this number also checks that anchor.
    #
    # The eight steps are sheet C-6.2's Descend rows for JETW, each parameter
    # taken to the one decimal that sheet prints it to.
    steps = [
        ph.aircraft.ApproachStep(
            step_type="Descend",
            flap_id="ZERO",
            start_altitude_ft=6000.0,
            start_calibrated_airspeed_kt=250.0,
            descent_angle_deg=2.8,
        ),
        ph.aircraft.ApproachStep(
            step_type="Descend",
            flap_id="5",
            start_altitude_ft=3000.0,
            start_calibrated_airspeed_kt=180.0,
            descent_angle_deg=3.0,
        ),
        ph.aircraft.ApproachStep(
            step_type="Descend",
            flap_id="25",
            start_altitude_ft=1500.0,
            start_calibrated_airspeed_kt=150.0,
            descent_angle_deg=3.0,
        ),
        ph.aircraft.ApproachStep(
            step_type="Descend",
            flap_id="30",
            start_altitude_ft=1000.0,
            start_calibrated_airspeed_kt=135.0,
            descent_angle_deg=3.0,
        ),
        ph.aircraft.ApproachStep(
            step_type="Descend",
            flap_id="30",
            start_altitude_ft=49.9,
            start_calibrated_airspeed_kt=135.0,
            descent_angle_deg=3.0,
        ),
        ph.aircraft.ApproachStep(
            step_type="Land", flap_id="30", touchdown_roll_ft=304.1
        ),
        ph.aircraft.ApproachStep(
            step_type="Decelerate",
            flap_id="-NONE-",
            start_calibrated_airspeed_kt=129.6,
            distance_ft=3937.0,
            start_thrust_percent=40.0,
        ),
        ph.aircraft.ApproachStep(
            step_type="Decelerate",
            flap_id="-NONE-",
            start_calibrated_airspeed_kt=27.0,
            distance_ft=0.0,
            start_thrust_percent=10.0,
        ),
    ]
    profile = ph.aircraft.approach_profile(
        _doc29_reference_jet(),
        steps,
        aerodrome=ph.aircraft.Aerodrome(
            elevation_ft=0.0, temperature_c=15.0, headwind_kt=0.0
        ),
    )
    return numeric(
        533.1, profile.points[0].corrected_net_thrust_lb, 0.05, unit="lb", places=1
    )


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix B flown power in percent of thrust",
    "Power of the SF340 of Tables G-1 and G-3 at 1000 ft of its take-off climb, %",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc29_percent_power() -> Outcome:
    # Doc 29 5th ed. Vol. 2 prints one aeroplane whose NPD tables are indexed on
    # a percentage of thrust: Table G-1 (folio G-11) gives the SF340 4067 lb and
    # "CNT (% of Max Static Thrust)", Table G-3 (folio G-12) an efficiency of
    # 0.90 and 1763.0 hp at take-off. No reference case prints the power of a
    # flown step in percent, so the expected value is the thrust of Eq. B-12
    # (folio B-12) from those printed numbers over the printed 4067 lb, Eq. B-79
    # (folio B-47) solved for the percentage, at the airspeed the library flies
    # the point at. The library reads the numbers from the ANP tables it ships.
    database = ph.aircraft.load_anp_database()
    aerodrome = ph.aircraft.Aerodrome(elevation_ft=0.0)
    point = database.flight_profile("SF340", "D", aerodrome=aerodrome).points[2]
    path = database.procedural_profile("SF340", "D", aerodrome=aerodrome).path
    expected = aircraft_test_data("doc29_appendix_g_data").sf340_power_percent(
        "MaxTakeoff", point.true_airspeed_kt, 1000.0
    )
    return exact(expected, float(path[2, 3]), unit="%", places=2)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 single-event level in percent of thrust",
    "SEL of the flown SF340 departure at (3000, 300, 4) m, against the chain at "
    "the power of Tables G-1 and G-3, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc29_percent_level() -> Outcome:
    # The row above holds the power of the path; this one holds the power the
    # lookup receives, which is where a wrong unit turns into a wrong level (in
    # pounds this departure reads some 1300 dB too high). The database is asked
    # for the level by the aircraft's name. The expected value is the segment
    # chain, which the reference cases of Volume 3 hold elsewhere in this
    # report, driven with the geometry of the same path and with the power of
    # every point from the printed 4067 lb, 0.90 and 1763.0 or 1587.0 hp.
    database = ph.aircraft.load_anp_database()
    aerodrome = ph.aircraft.Aerodrome(elevation_ft=0.0)
    observer = (3000.0, 300.0, 4.0)
    points = database.flight_profile("SF340", "D", aerodrome=aerodrome).points
    flown = database.procedural_profile("SF340", "D", aerodrome=aerodrome)
    path = flown.path.copy()
    path[:, 3] = aircraft_test_data("doc29_appendix_g_data").sf340_departure_percent(
        [point.true_airspeed_kt for point in points],
        [point.altitude_ft for point in points],
    )
    sel = database.npd_curves("SF340", "D", "SEL")
    lmax = database.npd_curves("SF340", "D", "LAmax")
    expected = ph.aircraft.event_level(
        path,
        observer,
        sel.powers,
        sel.distances_m,
        sel.levels,
        lmax.levels,
        mounting="propeller",
        segments=ph.aircraft.FlightSegmentState(ground_roll=flown.ground_roll),
    ).level
    got = database.event_level("SF340", observer, "D", aerodrome=aerodrome).level
    return exact(float(expected), float(got), unit="dB", places=2)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 negative thrust read at one pound",
    "LAmax 3000 ft below the level-off of the flown A330-301 arrival, where its "
    "idle thrust is negative, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_doc29_negative_thrust() -> Outcome:
    # Doc 29 5th ed. Vol. 2 section 4.2 (folio 28): where the power of Appendix B
    # is negative, "the minimum power should be reset to one pound per engine,
    # before any extrapolation is performed using Eq. 4-3". Fourteen arrivals of
    # the shipped database go below zero at sea level, this one the furthest,
    # at -1861.5 lb per engine, and no reference case of Volume 3 does. Straight
    # below the point every correction but the impedance is zero, so the
    # expected value is Eq. 4-3 at one pound and Eq. 4-4 at 3000 ft from the
    # printed cells of the LAmax table, read from its file, plus Eq. 4-6. Read
    # at the negative power the same table gives 0.36 dB less.
    worked = aircraft_test_data("doc29_negative_thrust_data")
    database = ph.aircraft.load_anp_database()
    aerodrome = ph.aircraft.Aerodrome(elevation_ft=0.0)
    profile = database.flight_profile("A330-301", "A", aerodrome=aerodrome)
    point = profile.points[worked.NEGATIVE_ARRIVALS["A330-301"].point]
    got = database.event_level(
        "A330-301",
        (point.distance_ft * 0.3048, 0.0, 0.0),
        "A",
        aerodrome=aerodrome,
        metric="maximum",
    ).level
    expected = worked.level_below_node_db("A330-301")
    return exact(expected, float(got), unit="dB", places=2)


#: How far the power of a flight path may carry the levels past the top of its
#: NPD table and still be a power in the unit of the table, in dB. Doc 29 Vol. 2
#: section 4.2 (folio 28) tells users to be "cautious of excessive power
#: extrapolation leading to more than 5 dB difference from the NPD envelope";
#: it is a caution and not a limit, and three departures of the shipped database
#: pass it in the right unit (CNA182 5.6 dB, PA30 6.4 dB, PA42 6.8 dB), so the
#: bound is twice that figure. In pounds, the 34 pairs indexed on a percentage
#: start at 16.7 dB (the CNA172 on approach).
_NPD_REACH_DB = 2.0 * 5.0
#: The least share of the lowest power of its table that the highest power of a
#: path may be. The decibels do not serve at this end: a table in pounds read at
#: a percentage falls short of its lowest power by nearly all of it, and yet the
#: level moves by under 10 dB for many of them, while the DHC-8 on arrival moves
#: by 10.6 dB in the right unit. No page gives a share, so this one is the
#: report's own; the lowest of the shipped database is 0.70, of that arrival.
_NPD_LEAST_SHARE = 0.5


def _anp_procedures() -> list[tuple[str, Literal["A", "D"], str, str]]:
    """Every procedure the shipped tables publish: aircraft, operation, profile, stage.

    Read from the files and not from the library, so that a procedure the
    library left out would be asked for all the same. An approach has no stage
    length, and gives a blank one.
    """
    tables = files("phonometry.aircraft.data.anp")
    published: dict[tuple[str, Literal["A", "D"], str, str], None] = {}
    for name in ("departure", "approach"):
        text = tables.joinpath(f"Default_{name}_procedural_steps.csv").read_text(
            encoding="utf-8-sig"
        )
        for row in csv.DictReader(text.splitlines(), delimiter=";"):
            operation: Literal["A", "D"] = "D" if name == "departure" else "A"
            key = (
                row["ACFT_ID"].strip(),
                operation,
                row["Profile_ID"].strip(),
                row.get("Stage Length", "").strip(),
            )
            published[key] = None
    return list(published)


def _power_in_table_unit(path: np.ndarray, tables: Sequence[ANPNPDCurves]) -> bool:
    """Whether the powers of a flight path are in the unit of its NPD tables.

    Eq. 4-3 past the last two tabulated powers, at every tabulated distance.
    The reverse thrust of a landing roll goes past many approach tables and is
    a tabulated percentage of its own, so the upper end holds the airborne
    points only.
    """
    airborne = path[path[:, 2] > 0.0, 3].max()
    for table in tables:
        slope = np.diff(table.levels[-2:], axis=0) / np.diff(table.powers[-2:])
        past_the_top = max(airborne - table.powers[-1], 0.0)
        if np.abs(slope).max() * past_the_top > _NPD_REACH_DB:
            return False
        if path[:, 3].max() < _NPD_LEAST_SHARE * table.powers[0]:
            return False
    return True


@register(
    _AIRCRAFT,
    "EASA ANP database power units",
    "Consistency check of the database, no printed value: aircraft and operations "
    "flown at a power in the unit of their NPD table, pairs",
    basis=Basis.RECORD,
)
def _chk_anp_power_units() -> Outcome:
    # Nothing prints these powers. What is checked is that the power of a flown
    # path and the power its NPD table is indexed on are one quantity in one
    # unit, over every procedure and every stage length of the 277 aircraft and
    # operation pairs that publish steps, at sea level in the standard
    # atmosphere. Read in pounds, the 17 types indexed on a percentage of thrust
    # are extrapolated far past their tables, most of them to hundreds of
    # decibels and a few to a level that looks plausible (the arrival of the
    # SD330 read 1.3 dB low at 3 km), which the 5 dB of the advisory on the
    # lookup lets through. A pair counts when all its procedures do. An arrival
    # whose thrust is negative counts by its highest power; what its levels are
    # read at there is the row above.
    database = ph.aircraft.load_anp_database()
    aerodrome = ph.aircraft.Aerodrome(elevation_ft=0.0)
    pairs: dict[tuple[str, str], bool] = {}
    for aircraft_id, operation, profile_id, stage in _anp_procedures():
        path = database.procedural_profile(
            aircraft_id,
            operation,
            aerodrome=aerodrome,
            stage_length=stage or 1,
            profile_id=profile_id,
        ).path
        tables = [
            database.npd_curves(aircraft_id, operation, "SEL"),
            database.npd_curves(aircraft_id, operation, "LAmax"),
        ]
        pair = (aircraft_id, operation)
        pairs[pair] = pairs.get(pair, True) and _power_in_table_unit(path, tables)
    return count(
        sum(pairs.values()),
        len(pairs),
        subject="pairs",
        expected_label=(
            f"{len(pairs)}/{len(pairs)} pairs at most 10 dB past the top of their "
            "table and at no less than half its lowest power"
        ),
    )


# ECAC Doc 29 5th ed. Vol. 2 Appendix D: the worked example recalculates the SEL
# NPD data of the JETW reference aeroplane for 10 degC, 80 % and 101.325 kPa
# with the spectral classes 103 and 205 of the shipped ANP database, by SAE ARP
# 5534 and by SAE ARP 866A, and prints every intermediate table. The tables are
# transcribed in tests/aircraft/doc29_appendix_d_data.py (PDF pages 128 to 133,
# folios D-4 to D-9) and each row below holds one of them, cell by cell, at the
# precision it is printed to: half a unit of the last digit either way.

#: The atmosphere of the worked example.
_APPENDIX_D_AIR = {"temperature_c": 10.0, "relative_humidity_percent": 80.0}
#: Half a unit of the last printed digit of the attenuation and level tables.
_HALF_MILLI_DB = 0.0005
_HALF_DECI_DB = 0.05


def _appendix_d_tables() -> ModuleType:
    """The transcription module of the printed Appendix D tables."""
    return aircraft_test_data("doc29_appendix_d_data")


def _appendix_d_increment(
    class_id: int, absorption: Literal["arp5534", "arp866a"]
) -> ph.aircraft.NPDAtmosphereIncrement:
    database = ph.aircraft.load_anp_database()
    return ph.aircraft.npd_atmosphere_increment(
        database.spectral_class(class_id), absorption=absorption, **_APPENDIX_D_AIR
    )


def _cells_within(got: object, printed: object, tolerance: object) -> int:
    """How many cells of a table sit within their tolerance of the print.

    A cell exactly half a unit from its print is a tie, which
    :func:`~conformance.registry.within_cells` settles as the builders do.
    """
    deviation = np.asarray(got, dtype=float) - np.asarray(printed, dtype=float)
    return int(np.count_nonzero(within_cells(deviation, np.asarray(tolerance))))


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-2",
    "Spectral classes 103 and 205 corrected back to the source (Eq. D-1), cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d2() -> Outcome:
    printed = np.asarray(_appendix_d_tables().TABLE_D2)
    got = np.column_stack(
        [
            _appendix_d_increment(103, "arp5534").source_spectrum_db,
            _appendix_d_increment(205, "arp5534").source_spectrum_db,
        ]
    )
    matching = _cells_within(got, printed[:, 2:], _HALF_DECI_DB)
    return count(matching, got.size, subject="cells of Table D-2 at source")


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-3a",
    "SAE AIR-1845 attenuation of Table D-1 over the ten NPD distances, cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d3a() -> Outcome:
    printed = np.asarray(_appendix_d_tables().TABLE_D3A)
    got = _appendix_d_increment(103, "arp5534").reference_attenuation
    matching = _cells_within(got, printed, _HALF_MILLI_DB)
    return count(matching, printed.size, subject="cells of Table D-3a")


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-3b",
    "SAE ARP 866A attenuation at 10 °C, 80 % over the NPD distances, cells",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_doc29_table_d3b() -> Outcome:
    # ISO 3891:1978 Annex A.2 with eta interpolated linearly in its Table 1.
    # 208 cells agree to the last printed digit; the other 32 are the longest
    # paths at the highest frequencies, which the page prints about 6 ppm
    # below the formula (0.0045 dB of 745 dB at most). A common factor between
    # 0.9999934 and 0.9999942 on the formula reproduces all 240, which points
    # at a units constant of the program that printed the table rather than at
    # the absorption model; SAE ARP 866A itself is not available to settle it,
    # so the tolerance is widened by 7 ppm of the printed value and says so.
    printed = np.asarray(_appendix_d_tables().TABLE_D3B)
    got = _appendix_d_increment(103, "arp866a").specified_attenuation
    matching = _cells_within(got, printed, _HALF_MILLI_DB + 7e-6 * printed)
    return count(
        matching,
        printed.size,
        subject="cells of Table D-3b",
        expected_label=(
            f"{printed.size}/{printed.size} cells of Table D-3b within half a "
            "unit of the last digit plus 7 ppm"
        ),
    )


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-3c",
    "SAE ARP 5534 attenuation at 10 °C, 80 %, 101.325 kPa over the NPD distances, cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d3c() -> Outcome:
    # Every cell to the last digit, which takes the saturation vapour pressure
    # of ARP 5534 Eqs. 5-6: the ISO 9613-1 Annex B form leaves 57 cells up to
    # 0.036 dB off.
    printed = np.asarray(_appendix_d_tables().TABLE_D3C)
    got = _appendix_d_increment(103, "arp5534").specified_attenuation
    matching = _cells_within(got, printed, _HALF_MILLI_DB)
    return count(matching, printed.size, subject="cells of Table D-3c")


def _appendix_d_levels(absorption: Literal["arp5534", "arp866a"]) -> np.ndarray:
    """``LA,ref``, ``LA,atm`` and the increment for 103 then 205, as printed."""
    columns = []
    for class_id in (103, 205):
        inc = _appendix_d_increment(class_id, absorption)
        columns += [
            inc.reference_levels_dba,
            inc.specified_levels_dba,
            inc.increment_db,
        ]
    return np.column_stack(columns)


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-4",
    "A-weighted levels and increment ΔL with SAE ARP 5534 (Eq. D-4), cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d4() -> Outcome:
    printed = np.asarray(_appendix_d_tables().TABLE_D4)
    matching = _cells_within(_appendix_d_levels("arp5534"), printed, _HALF_DECI_DB)
    return count(matching, printed.size, subject="cells of Table D-4")


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-5",
    "A-weighted levels and increment ΔL with SAE ARP 866A (Eq. D-4), cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d5() -> Outcome:
    printed = np.asarray(_appendix_d_tables().TABLE_D5)
    matching = _cells_within(_appendix_d_levels("arp866a"), printed, _HALF_DECI_DB)
    return count(matching, printed.size, subject="cells of Table D-5")


def _appendix_d_revised(
    absorption: Literal["arp5534", "arp866a"],
) -> tuple[np.ndarray, np.ndarray]:
    """The JETW NPD data of Table D-6a revised by one route, and Table D-6a's rows."""
    tables = _appendix_d_tables()
    database = ph.aircraft.load_anp_database()
    distances = np.asarray(tables.DISTANCES_FT) * 0.3048
    revised = []
    operations: tuple[tuple[Literal["A", "D"], int], ...] = (("A", 205), ("D", 103))
    for operation, class_id in operations:
        rows = [r for r in tables.TABLE_D6A if r[0] == operation]
        curves = ph.aircraft.ANPNPDCurves(
            aircraft_id="JETW",
            npd_id="JETW",
            metric="SEL",
            operation=operation,
            power_parameter="CNT (lb)",
            powers=np.array([r[1] for r in rows]),
            distances_m=distances,
            levels=np.array([r[2] for r in rows]),
        )
        revised.append(
            ph.aircraft.revise_npd_curves(
                curves,
                database.spectral_class(class_id),
                absorption=absorption,
                **_APPENDIX_D_AIR,
            ).revised.levels
        )
    return np.vstack(revised), np.asarray([r[2] for r in tables.TABLE_D6A])


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-6b",
    "JETW SEL NPD data revised end to end with SAE ARP 5534, cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d6b() -> Outcome:
    got, _ = _appendix_d_revised("arp5534")
    printed = np.asarray([r[2] for r in _appendix_d_tables().TABLE_D6B])
    matching = _cells_within(got, printed, _HALF_DECI_DB)
    return count(matching, printed.size, subject="cells of Table D-6b")


@register(
    _AIRCRAFT,
    "ECAC Doc 29 Appendix D Table D-6c",
    "JETW SEL NPD data revised end to end with SAE ARP 866A, cells",
    basis=Basis.RECORD,
)
def _chk_doc29_table_d6c() -> Outcome:
    # The last row (departure, 22 500 lb) is printed as a copy of the last row
    # of Table D-6b, and eight of its ten cells are not what Table D-6a plus
    # the Table D-5 increments give; it is in docs/ERRATA.md and left out here.
    got, _ = _appendix_d_revised("arp866a")
    printed = np.asarray([r[2] for r in _appendix_d_tables().TABLE_D6C])
    matching = _cells_within(got[:-1], printed[:-1], _HALF_DECI_DB)
    total = printed[:-1].size
    return count(
        matching,
        total,
        subject="cells of Table D-6c",
        expected_label=(
            f"{total}/{total} cells of Table D-6c outside its misprinted last row"
        ),
    )


@register(
    _AIRCRAFT,
    "ISO 3891:1978 Annex C",
    "Tone correction worked example: background and excess F in 22 bands, fields",
    basis=Basis.RECORD,
)
def _chk_iso3891_annex_c() -> Outcome:
    # The same spectrum as ICAO ETM Table 3-7, whose row checks the correction
    # C = 2 alone. This one checks every step the example prints: the smoothed
    # background and the excess in each of the 22 bands. ISO 3891 step 9 has
    # no 1.5 dB threshold where ICAO Annex 16 has one; the largest correction,
    # F = 6 dB at 2 500 Hz, is F/3 = 2 under both.
    # The printed columns (PDF page 26, printed p. 23) are read from the test
    # suite's transcription, in thirds of a decibel as the page prints them.
    from phonometry.aircraft.certification import _tone_background

    example = aircraft_test_data("iso3891_annex_c_data")
    background, excess = _tone_background([0.0, 0.0, *example.LEVELS_DB])
    fields = [
        *zip(background[2:], example.BACKGROUND_THIRDS, strict=True),
        *zip(np.maximum(excess[2:], 0.0), example.EXCESS_THIRDS, strict=True),
    ]
    matching = sum(1 for got, thirds in fields if abs(got - thirds / 3.0) <= 1e-9)
    return count(matching, len(fields), subject="printed background and excess values")


@register(
    _AIRCRAFT,
    "ISO 3891:1978 Annex A Table 10",
    "SAE ARP 866A coefficient at 80 % from -10 °C to 40 °C, 50 Hz to 10 kHz, cells",
    basis=Basis.RECORD,
)
def _chk_iso3891_table_10() -> Outcome:
    # The formula of A.2 with eta read from Table 1 by the three-point
    # quadratic of attenuation_arp866a, against the table ISO 3891 prints from
    # it (PDF page 19, printed p. 16), to its one decimal. Linear interpolation
    # misses 11 of the 264 cells. The 12 500 Hz row the table also prints has
    # no evaluation frequency in Table 2 and is not a band of the function.
    tables = aircraft_test_data("iso3891_tables_data")
    printed = np.asarray(tables.TABLE_10)
    got = np.column_stack(
        [
            ph.aircraft.attenuation_arp866a(
                tables.FREQUENCIES_HZ,
                temperature_c=t,
                relative_humidity_percent=80.0,
            ).coefficient_db_per_100m
            for t in tables.TEMPERATURES_C
        ]
    )
    matching = _cells_within(got, printed, _HALF_DECI_DB)
    return count(matching, printed.size, subject="cells of Table 10")
