#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Sound absorbers: porous, multilayer and slow-sound.

The empirical and phenomenological models of a porous layer - Delany-Bazley,
Miki, Johnson-Champoux-Allard - and what is built out of them: multilayer
assemblies with air gaps, limp and rigid backings, microperforated panels
(Maa) and the transfer-matrix machinery of Allard & Atalla. All are evaluated
at the one digitization point the printed curves are read at, with the
Bies Appendix D air state, so a model and its published figure meet at the
same abscissa.

The slow-sound perfect absorbers of Jimenez et al. (slitted panels loaded with
Helmholtz resonators) close the module: same transfer-matrix formalism, same
air state, driven to the critical-coupling condition where the reflection
vanishes.
"""

from __future__ import annotations

import dataclasses
import math
from typing import TYPE_CHECKING

import numpy as np
import reference_data as ref

import phonometry as ph

from ..registry import (
    Basis,
    Outcome,
    bounded,
    exact,
    machine_rounding,
    numeric,
    record,
    register,
)

if TYPE_CHECKING:
    from phonometry.materials import (
        BiotWavesResult,
        PoroelasticLayer,
        PorousMediumResult,
    )

_POROUS = "Porous & multilayer absorbers (Mechel / Bies / Cox & D'Antonio)"

# Shared porous-domain constants: the digitization point X = rho f / sigma
# = 0.1 with sigma = 20 kPa s/m2 and the Bies 5e Appendix D air state.
_PA_SIGMA = 20000.0
_PA_RHO0 = 1.205
_PA_C0 = 343.0


@register(
    _POROUS,
    "Bies 5e App. D Table D.1 / Mechel 2e G.11 (2)",
    "Delany-Bazley normalised Zc at X = 0.1, real part",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_db_real() -> Outcome:
    f = np.array([0.1 * _PA_SIGMA / _PA_RHO0])
    res = ph.materials.delany_bazley(f, _PA_SIGMA, fluid=ph.materials.ABSORBER_AIR)
    return exact(
        ref.POROUS_DB_ZC_EXPECTED.real, float(res.normalized_impedance[0].real)
    )


@register(
    _POROUS,
    "Bies 5e App. D Table D.1 / Mechel 2e G.11 (2)",
    "Delany-Bazley normalised Zc at X = 0.1, imaginary part",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_db_imag() -> Outcome:
    f = np.array([0.1 * _PA_SIGMA / _PA_RHO0])
    res = ph.materials.delany_bazley(f, _PA_SIGMA, fluid=ph.materials.ABSORBER_AIR)
    return exact(
        ref.POROUS_DB_ZC_EXPECTED.imag, float(res.normalized_impedance[0].imag)
    )


@register(
    _POROUS,
    "Miki 1990 Eqs. (30)-(34)",
    "Miki normalised wavenumber at f/sigma = 0.1, real part",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_miki() -> Outcome:
    f = np.array([0.1 * _PA_SIGMA])
    res = ph.materials.miki(f, _PA_SIGMA, fluid=ph.materials.ABSORBER_AIR)
    return exact(
        ref.POROUS_MIKI_K_EXPECTED.real, float(res.normalized_wavenumber[0].real)
    )


@register(
    _POROUS,
    "Johnson et al. 1987 / Cox & D'Antonio 3e Eq. (6.19)",
    "JCA static viscous limit j w rho_e -> sigma, Pa s/m2",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_jca_dc() -> Outcome:
    f = np.array([1e-3])
    res = ph.materials.johnson_champoux_allard(
        f,
        _PA_SIGMA,
        porosity=0.95,
        tortuosity=1.3,
        viscous_length_m=6e-5,
        thermal_length_m=1.2e-4,
        fluid=ph.materials.ABSORBER_AIR,
    )
    value = float((1j * 2.0 * math.pi * f * res.effective_density)[0].real)
    # The real part of j w rho_e is sigma Re sqrt(1 + j e), with
    # e = 4 alpha^2 eta rho0 w/(sigma^2 Lambda^2 phi^2) = 7.2e-7 at 1e-3 Hz:
    # sigma (1 + e^2/8 - 5 e^4/128 + ...). The term in e^2 is kept, and the
    # rest, 5 e^4/128 of sigma, is 2e-25 Pa s/m2, far below machine rounding.
    air = ph.materials.ABSORBER_AIR
    e = (
        4.0
        * 1.3**2
        * air.viscosity
        * air.density
        * 2.0
        * math.pi
        * float(f[0])
        / (_PA_SIGMA**2 * 6e-5**2 * 0.95**2)
    )
    return exact(_PA_SIGMA * (1.0 + e**2 / 8.0), value, unit="Pa s/m2", places=6)


@register(
    _POROUS,
    "Mechel 2e Sect. D.3 Eq. (1)",
    "Hard-backed layer: TMM vs -j Zc cot(kd), max rel deviation",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_rigid_backed() -> Outcome:
    f = np.linspace(200.0, 4000.0, 200)
    med = ph.materials.delany_bazley(f, _PA_SIGMA, fluid=ph.materials.ABSORBER_AIR)
    res = ph.materials.layered_absorber(
        f,
        [ph.materials.PorousLayer(thickness_m=0.05, medium=med)],
        fluid=ph.materials.ABSORBER_AIR,
    )
    zs_ref = -1j * med.characteristic_impedance / np.tan(med.wavenumber * 0.05)
    dev = float(np.max(np.abs(res.surface_impedance - zs_ref) / np.abs(zs_ref)))
    return exact(0.0, dev, scale=1.0, places=4)


@register(
    _POROUS,
    "Lossless-layer limit (Mechel 2e Sect. D.3-D.4)",
    "Air cavity over a rigid wall at lambda/4: alpha",
    basis=Basis.CLOSED_FORM,
)
def _chk_porous_air_cavity() -> Outcome:
    d = 0.1
    f = np.array([_PA_C0 / (4.0 * d)])
    res = ph.materials.layered_absorber(
        f,
        [ph.materials.AirLayer(thickness_m=d)],
        fluid=ph.materials.ABSORBER_AIR,
    )
    return exact(0.0, float(res.absorption[0]), scale=1.0, places=4)


@register(
    _POROUS,
    "Mechel 2e Sect. D.5",
    "Maximum statistical absorption of a locally reacting plane",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_porous_statistical_max() -> Outcome:
    z = np.linspace(1.0, 3.0, 2001).astype(complex)
    value = float(np.max(ph.materials.statistical_absorption(z)))
    return numeric(ref.POROUS_STATISTICAL_ALPHA_MAX, value, 5e-4, places=5)


@register(
    _POROUS,
    "Cox & D'Antonio 3e Eq. (7.9)",
    "Membrane resonance 60/sqrt(m d), m = 5 kg/m2, d = 5 cm, Hz",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_porous_membrane_resonance() -> Outcome:
    value = ph.materials.membrane_resonance_frequency(
        surface_density=5.0,
        cavity_depth=0.05,
        fluid=ph.materials.ABSORBER_AIR,
    )
    return numeric(
        60.0 / math.sqrt(5.0 * 0.05), value, 0.5 / 60.0, rel=True, unit="Hz", places=4
    )


@register(
    _POROUS,
    "Maa 1998 Fig. 5 / Cox & D'Antonio 3e Fig. 7.28",
    "Microperforated panel (d=t=0.2 mm, b=2.5 mm, D=6 cm): peak alpha",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_porous_mpp_peak() -> Outcome:
    eps = (math.pi / 4.0) * (ref.MAA_FIG5_DIAMETER / ref.MAA_FIG5_SEPARATION) ** 2
    f = np.linspace(100.0, 4000.0, 2000)
    res = ph.materials.layered_absorber(
        f,
        [
            ph.materials.MicroperforatedPlateLayer(
                thickness_m=ref.MAA_FIG5_THICKNESS,
                hole_radius=ref.MAA_FIG5_DIAMETER / 2.0,
                open_area=eps,
            ),
            ph.materials.AirLayer(thickness_m=ref.MAA_FIG5_CAVITY),
        ],
        fluid=ph.materials.ABSORBER_AIR,
    )
    return numeric(0.95, float(np.max(res.absorption)), 0.01, places=4)


@register(
    _POROUS,
    "Maa 1998 Eqs. (5a)/(10)",
    "MPP peak absorption vs 4r/(1+r)^2 with Maa's printed resistance",
    basis=Basis.CLAUSE,
)
def _chk_porous_maa_peak_closed_form() -> Outcome:
    # Independent expected value: the relative resistance r comes from
    # Maa's printed wide-range approximation Eq. (5a) (with the surface
    # end correction), not from the library's exact Bessel kernel; the
    # peak absorption must then satisfy Eq. (10), alpha0 = 4r/(1+r)^2,
    # within the paper's stated ~6 % accuracy of the approximation.
    eta = 1.84e-5
    d = ref.MAA_FIG5_DIAMETER
    t = ref.MAA_FIG5_THICKNESS
    eps = (math.pi / 4.0) * (d / ref.MAA_FIG5_SEPARATION) ** 2
    f = np.linspace(400.0, 1200.0, 4000)
    res = ph.materials.layered_absorber(
        f,
        [
            ph.materials.MicroperforatedPlateLayer(
                thickness_m=t, hole_radius=d / 2.0, open_area=eps
            ),
            ph.materials.AirLayer(thickness_m=ref.MAA_FIG5_CAVITY),
        ],
        fluid=ph.materials.ABSORBER_AIR,
    )
    i = int(np.argmax(res.absorption))
    omega = 2.0 * math.pi * float(f[i])
    k_perf = d * math.sqrt(omega * _PA_RHO0 / (4.0 * eta))
    k_r = math.sqrt(1.0 + k_perf**2 / 32.0) + (math.sqrt(2.0) / 32.0) * k_perf * (d / t)
    r_rel = 32.0 * eta * t * k_r / (eps * _PA_RHO0 * _PA_C0 * d**2)
    expected = 4.0 * r_rel / (1.0 + r_rel) ** 2
    tol = max(
        abs(4.0 * s * r_rel / (1.0 + s * r_rel) ** 2 - expected) for s in (0.94, 1.06)
    )
    return numeric(
        expected,
        float(res.absorption[i]),
        tol,
        places=3,
        expected_label=f"4r/(1+r)^2 = {expected:.3f}",
    )


# Limp-frame equivalent fluid (Allard & Atalla 2e Sect. 11.3.4). The book
# publishes no table of computed limp densities (every comparison is a figure),
# so the anchor is the printed Eq. (11.55) itself, transcribed term by term in
# tests/materials/absorbers/test_limp_frame.py. The two limits the book states in prose on
# printed p. 253 and checked below corroborate that transcription without
# pinning it: a sign-flipped variant of Eq. (11.55) satisfies both. The
# decoupling frequency of the Table 6.1 glass wool is pure arithmetic on three
# columns that table prints.
#
# Both specimens are read from the published objects, which carry the page they
# came off; nothing here retypes a printed number.
_SOFT_FIBROUS = ph.materials.PUBLISHED_POROUS_MATERIALS[
    "allard-2009-table-11-2/soft_fibrous"
]
_GLASS_WOOL = ph.materials.PUBLISHED_POROUS_MATERIALS[
    "allard-2009-table-6-1/domisol_coffrage"
]
frame = _GLASS_WOOL.frame_constants()
_GLASS_WOOL_SHEAR, _GLASS_WOOL_POISSON = frame.shear_modulus_pa, frame.poisson_ratio
# Every quantity of a catalogue row is optional, because the pages print
# different columns, so the four these rows take part with are narrowed
# once here rather than at each of the sixteen call sites below.
_GLASS_WOOL_SIGMA = _GLASS_WOOL.printed("flow_resistivity_pa_s_m2")
_GLASS_WOOL_POROSITY = _GLASS_WOOL.printed("porosity")
_GLASS_WOOL_TORTUOSITY = _GLASS_WOOL.printed("tortuosity")
_GLASS_WOOL_FRAME_DENSITY = _GLASS_WOOL.printed("frame_density_kg_m3")
_SOFT_FIBROUS_POROSITY = _SOFT_FIBROUS.printed("porosity")
_SOFT_FIBROUS_FRAME_DENSITY = _SOFT_FIBROUS.printed("frame_density_kg_m3")


@register(
    _POROUS,
    "Allard & Atalla 2e Sect. 11.3.4 (Eq. 6.90), Table 6.1 glass wool",
    "Zwikker-Kosten decoupling frequency Fd, Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_limp_decoupling_frequency() -> Outcome:
    fd = ph.materials.decoupling_frequency(
        _GLASS_WOOL_SIGMA,
        porosity=_GLASS_WOOL_POROSITY,
        frame_density=_GLASS_WOOL_FRAME_DENSITY,
    )
    return numeric(43.27, fd, 0.005, unit="Hz", places=3)


@register(
    _POROUS,
    "Allard & Atalla 2e Eq. (11.55), printed p. 253 (prose limit)",
    "Limp effective density at DC = apparent total density rho_t, kg/m3",
    basis=Basis.CLOSED_FORM,
)
def _chk_limp_low_frequency_limit() -> Outcome:
    # (rho_t rho_eq - rho0^2)/(rho_t + rho_eq - 2 rho0) is exactly
    # rho_t - (rho_t - rho0)^2/(rho_t + rho_eq - 2 rho0): the limit rho_t and
    # the term it neglects, which at 1e-4 Hz moves the real part by 1.7e-11
    # kg/m3 and is kept here, so the row holds the identity at machine
    # rounding rather than the limit at a tolerance.
    rigid = _SOFT_FIBROUS.medium(np.array([1.0e-4]))
    rho1 = _SOFT_FIBROUS_FRAME_DENSITY
    limp = ph.materials.limp_frame(rigid, rho1, porosity=_SOFT_FIBROUS_POROSITY)
    total = rho1 + _SOFT_FIBROUS_POROSITY * _PA_RHO0
    rho_eq = complex(rigid.effective_density[0])
    neglected = (total - _PA_RHO0) ** 2 / (total + rho_eq - 2.0 * _PA_RHO0)
    return exact(
        total - neglected.real,
        float(np.real(limp.effective_density[0])),
        unit="kg/m3",
        places=6,
    )


@register(
    _POROUS,
    "Allard & Atalla 2e Eq. (11.55), printed p. 253 (prose limit)",
    "Heavy frame recovers the rigid-frame Zc (relative deviation)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "what the heavy-frame limit neglects: rho_limp/rho_eq is exactly 1 - d, "
        "d = (rho_eq - rho0)^2/(rho_eq (rho_t + rho_eq - 2 rho0)), and "
        "|sqrt(1 - d) - 1| <= |d|"
    ),
    bound_es=(
        "lo que desprecia el límite de esqueleto pesado: rho_limp/rho_eq es "
        "exactamente 1 - d, d = (rho_eq - rho0)^2/(rho_eq (rho_t + rho_eq - 2 rho0)), "
        "y |sqrt(1 - d) - 1| <= |d|"
    ),
)
def _chk_limp_heavy_frame_limit() -> Outcome:
    f = np.array([50.0, 125.0, 500.0, 2000.0])
    rigid = _SOFT_FIBROUS.medium(f)
    frame = 1.0e12
    limp = ph.materials.limp_frame(rigid, frame, porosity=_SOFT_FIBROUS_POROSITY)
    deviation = float(
        np.max(
            np.abs(limp.characteristic_impedance / rigid.characteristic_impedance - 1.0)
        )
    )
    rho_eq = np.asarray(rigid.effective_density)
    total = frame + _SOFT_FIBROUS_POROSITY * _PA_RHO0
    d = (rho_eq - _PA_RHO0) ** 2 / (rho_eq * (total + rho_eq - 2.0 * _PA_RHO0))
    return bounded(0.0, deviation, bound=float(np.max(np.abs(d))), scale=1.0, places=8)


@register(
    _POROUS,
    "Allard & Atalla 2e printed p. 254 (Doutres et al. 2007)",
    "Limp-frame bulk-modulus limit for air, kPa",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_limp_frame_criterion_limit() -> Outcome:
    # The book states "lower than 20 kPa" for |Kc/Kf| < 0.2 with Kf = P0, a
    # strict inequality: the limit itself is not limp. The ratio is judged
    # settled to nine decimals, so the probe inside the limit is a millionth
    # of it rather than a part in a billion.
    limit = 0.2 * 101325.0
    ok = (
        ph.materials.check_limp_frame(limit * (1.0 - 1e-6)).passes
        and not ph.materials.check_limp_frame(limit).passes
    )
    return numeric(
        20.0, limit / 1000.0 if ok else float("nan"), 0.5, unit="kPa", places=3
    )


# Biot poroelastic layer (Allard & Atalla 2e, ch. 6 and 11). The book prints
# no table of computed surface impedances, so these rows pin the closed forms
# it does print, the three output digits its Sect. 6.5.4 states in prose for the
# 'Domisol Coffrage' glass wool, and the two exact limits (rigid frame onto the
# digit-anchored JCA equivalent fluid, and the chapter 11 assembly onto the
# chapter 6 closed form Eq. (6.107)).
#
# That specimen is not fully specified by Table 6.1 alone: folio 124 prints the
# tortuosity, the frame density, the flow resistivity, the porosity, the complex
# shear modulus and the Poisson coefficient, and neither characteristic length.
# The two lengths are printed in the prose of Sect. 6.5.4 on the facing folio
# 123. Both pages are named in the published object's `source`, which is where
# the rows below read the specimen from.


def _aa_glass_wool_waves(frequency: np.ndarray) -> BiotWavesResult:
    return ph.materials.biot_waves(
        _GLASS_WOOL.medium(frequency),
        porosity=_GLASS_WOOL_POROSITY,
        tortuosity=_GLASS_WOOL_TORTUOSITY,
        frame_density=_GLASS_WOOL_FRAME_DENSITY,
        shear_modulus=_GLASS_WOOL_SHEAR,
    )


def _aa_glass_wool_layer(
    medium: PorousMediumResult, thickness: float, scale: float = 1.0
) -> PoroelasticLayer:
    """The same material as a poroelastic layer, optionally frozen stiff."""
    return ph.materials.PoroelasticLayer(
        thickness_m=thickness,
        medium=medium,
        porosity=_GLASS_WOOL_POROSITY,
        tortuosity=_GLASS_WOOL_TORTUOSITY,
        frame_density=_GLASS_WOOL_FRAME_DENSITY * scale,
        shear_modulus=_GLASS_WOOL_SHEAR * scale,
    )


@register(
    _POROUS,
    "Allard & Atalla 2e Eq. (6.110), Table 6.1 glass wool",
    "Frame lambda/4 resonance of a 10 cm layer, Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_biot_frame_resonance() -> Outcome:
    value = ph.materials.frame_quarter_wave_resonance(
        0.10,
        shear_modulus=_GLASS_WOOL_SHEAR,
        poisson_ratio=_GLASS_WOOL_POISSON,
        frame_density=_GLASS_WOOL_FRAME_DENSITY,
    )
    return numeric(459.9, value, 0.05, unit="Hz", places=2)


def _airborne_root_crossing() -> float:
    """Where the airborne wave changes root, by bisection to 1e-9 Hz."""
    grid = np.arange(400.0, 600.0, 0.1)
    second = _aa_glass_wool_waves(grid).airborne_is_second
    swap = np.flatnonzero(np.diff(second.astype(int)) != 0)
    if swap.size != 1:
        return math.nan
    lo, hi = float(grid[swap[0]]), float(grid[swap[0] + 1])
    while hi - lo > 1e-9:
        mid = 0.5 * (lo + hi)
        if bool(_aa_glass_wool_waves(np.array([mid])).airborne_is_second[0]):
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


@register(
    _POROUS,
    "Allard & Atalla 2e Sect. 6.5.4 (Biot model output), pp. 124-125",
    "Airborne compressional wave on root 1 below 495 Hz and on root 2 at 1500 Hz, "
    "changing once",
    basis=Basis.RECORD,
)
def _chk_biot_branch_crossing() -> Outcome:
    """The three facts the sentence states, as a record.

    The section says the airborne wave is the first root "for frequencies
    lower than 495 Hz" and the second above, and its Figure 6.3 shows it at
    1500 Hz. The crossing itself depends on an air density the section does
    not print: it moves 0.52 Hz for every 0.001 kg/m3, and the one density
    the book prints, 1.213 kg/m3, puts it at 500.18 Hz. So the row holds the
    sentence, and states the crossing the library's air gives in its label.
    """
    below = np.arange(20.0, 495.0, 0.5)
    sweep = np.arange(20.0, 5000.0, 0.5)
    changes = np.count_nonzero(
        np.diff(_aa_glass_wool_waves(sweep).airborne_is_second.astype(int))
    )
    density = float(_GLASS_WOOL.medium(np.array([500.0])).air_density)
    return record(
        {"root 1 below 495 Hz": 1.0, "root 2 at 1500 Hz": 1.0, "one change": 1.0},
        {
            "root 1 below 495 Hz": float(
                not np.any(_aa_glass_wool_waves(below).airborne_is_second)
            ),
            "root 2 at 1500 Hz": float(
                bool(_aa_glass_wool_waves(np.array([1500.0])).airborne_is_second[0])
            ),
            "one change": float(changes == 1),
        },
        label=(
            "root 1 at every frequency below 495 Hz, root 2 at 1500 Hz, one "
            "change between 20 Hz and 5 kHz"
        ),
        computed_label=(
            f"crossing at {_airborne_root_crossing():.4f} Hz with rho0 = "
            f"{density:.3f} kg/m3; {changes} change(s) between 20 Hz and 5 kHz"
        ),
    )


@register(
    _POROUS,
    "Allard & Atalla 2e Sect. 6.5.4 (Biot model output), pp. 124-125",
    "Frame-borne velocity ratio Re(mu_b) at 1500 Hz (see ERRATA)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_biot_frame_borne_ratio() -> Outcome:
    waves = _aa_glass_wool_waves(np.array([1500.0]))
    value = float(np.real(waves.frame_borne_velocity_ratio[0]))
    # The sentence quotes the real part of mu_b, not its modulus, and its
    # 0.82 at 1500 Hz is a hundredth above what Eq. (6.71) gives there, 0.811
    # (see ERRATA): the row compares with 0.81 at half a unit of that digit.
    return numeric(
        0.81,
        value,
        0.005,
        places=5,
        expected_label="0.81 (+/-0.005; printed 0.82, see ERRATA)",
    )


@register(
    _POROUS,
    "Allard & Atalla 2e Sect. 6.6.3 (Biot model output), p. 129",
    "Surface-impedance peak of a 5.6 cm layer, Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_biot_impedance_peak() -> Outcome:
    from scipy.optimize import minimize_scalar

    grid = np.arange(500.0, 1200.0, 0.25)
    impedance = ph.materials.biot_surface_impedance(_aa_glass_wool_waves(grid), 0.056)
    coarse = float(grid[int(np.argmax(impedance.imag))])
    peak = minimize_scalar(
        lambda f: (
            -float(
                ph.materials.biot_surface_impedance(
                    _aa_glass_wool_waves(np.array([f])), 0.056
                ).imag[0]
            )
        ),
        bounds=(coarse - 0.5, coarse + 0.5),
        method="bounded",
        options={"xatol": 1e-6},
    ).x
    # The peak is read to the ten hertz the book gives it to.
    return numeric(860.0, peak, 5.0, unit="Hz", places=4, printed="8.6E+2")


@register(
    _POROUS,
    "Allard & Atalla 2e Sect. 11.3.4 (rigid-frame limit)",
    "Stiff, heavy frame recovers the JCA layer (max rel deviation)",
    basis=Basis.CLOSED_FORM,
)
def _chk_biot_rigid_frame_limit() -> Outcome:
    # The frame's share of the motion falls as 1/s with the scale s of its
    # density and shear modulus: 3.3859e-7 at s = 1e6, 3.3859e-9 at 1e8,
    # 3.3858e-11 at 1e10 and 3.3839e-13 at 1e12. At s = 1e16 what the
    # rigid-frame limit neglects is about 3.4e-17, below machine rounding, and
    # the deviation is the rounding of the two assemblies alone.
    frequency = np.geomspace(50.0, 5000.0, 40)
    medium = _GLASS_WOOL.medium(frequency)
    reference = ph.materials.layered_absorber(
        frequency,
        [ph.materials.PorousLayer(thickness_m=0.05, medium=medium)],
        angle_rad=math.pi / 4.0,
    ).surface_impedance
    frozen = ph.materials.layered_absorber(
        frequency,
        [_aa_glass_wool_layer(medium, 0.05, 1e16)],
        angle_rad=math.pi / 4.0,
    ).surface_impedance
    deviation = float(np.max(np.abs(frozen / reference - 1.0)))
    return exact(0.0, deviation, scale=1.0, places=10)


@register(
    _POROUS,
    "Allard & Atalla 2e Eq. (6.107) vs Sect. 11.5 assembly",
    "Two independent derivations of Zs (max rel deviation)",
    basis=Basis.CLOSED_FORM,
)
def _chk_biot_assembly_vs_closed_form() -> Outcome:
    frequency = np.geomspace(20.0, 5000.0, 80)
    medium = _GLASS_WOOL.medium(frequency)
    closed = ph.materials.biot_surface_impedance(_aa_glass_wool_waves(frequency), 0.10)
    assembled = ph.materials.layered_absorber(
        frequency, [_aa_glass_wool_layer(medium, 0.10)]
    ).surface_impedance
    deviation = float(np.max(np.abs(assembled / closed - 1.0)))
    return exact(0.0, deviation, scale=1.0, places=12)


# ===========================================================================
# Slow-sound slit + Helmholtz-resonator perfect absorbers (Jimenez et al.)
# ===========================================================================
_SLOW_SOUND = "Slow-sound perfect absorbers (Jimenez et al. Appl. Sci. 2017)"


@register(
    _SLOW_SOUND,
    "Jimenez et al. Appl. Sci. 2017 Eq. (9)",
    "Critical coupling: alpha at the design frequency (300 Hz, normal)",
    basis=Basis.CLOSED_FORM,
)
def _chk_slow_sound_perfect_absorption() -> Outcome:
    res = ph.materials.HelmholtzResonator(
        neck_length_m=1.0e-3,
        neck_side_m=3.0e-3,
        cavity_length_m=30.0e-3,
        cavity_side_m=27.0e-3,
    )
    air = ph.materials.ABSORBER_AIR
    design = ph.materials.critical_coupling_design(
        300.0,
        res,
        lattice_step_m=3.0e-2,
        period_m=5.0e-2,
        fluid=air,
    )

    def absorption(cavity: float, slit: float) -> float:
        out = ph.materials.slit_helmholtz_absorber(
            np.array([300.0]),
            dataclasses.replace(design.resonator, cavity_length_m=cavity),
            slit_height_m=slit,
            lattice_step_m=3.0e-2,
            period_m=5.0e-2,
            fluid=air,
        )
        return float(out.absorption[0])

    # The check requires the solver to have converged: a non-converged design
    # fails the check outright rather than silently reporting its (imperfect)
    # absorption. The solver stops within a relative 1e-10 of the geometry
    # that absorbs perfectly, and 1 - alpha = |R|^2 is quadratic in the
    # distance from it, so the row reads alpha at the design and at the design
    # moved by that tolerance either way in each of its two lengths: the worst
    # of them still reads 1 to machine rounding, so the iteration leaves no
    # error of its own.
    cavity, slit = design.resonator.cavity_length_m, design.slit_height_m
    readings = [absorption(cavity, slit)] + [
        absorption(cavity * (1.0 + a), slit * (1.0 + b))
        for a, b in ((1e-10, 0.0), (-1e-10, 0.0), (0.0, 1e-10), (0.0, -1e-10))
    ]
    worst = max(readings, key=lambda value: abs(value - 1.0))
    computed = worst if design.converged else float("nan")
    return exact(1.0, computed, places=4)


@register(
    _SLOW_SOUND,
    "Poiseuille limit (Stinson 1991)",
    "Slit: j w rho_s -> 12 eta / h^2 as w -> 0 (h = 1.2 mm)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "machine rounding of tanh(l)/l carried through the condition of "
        "1 - tanh(l)/l, 3/|l|^2, with l^2 = j omega rho0 h^2/(4 eta)"
    ),
    bound_es=(
        "el redondeo de máquina de tanh(l)/l llevado a través del "
        "condicionamiento de 1 - tanh(l)/l, 3/|l|^2, con l^2 = j omega rho0 h^2/(4 eta)"
    ),
)
def _chk_slow_sound_slit_resistivity() -> Outcome:
    air = ph.materials.ABSORBER_AIR
    eta = air.viscosity
    h = 1.2e-3
    f = np.array([1.0e-2])
    rho_s = ph.materials.slit_effective_properties(
        f,
        slit_height_m=h,
        fluid=air,
    ).effective_density
    sigma = float((1j * 2.0 * math.pi * f * rho_s)[0].real)
    # rho_s = rho0/(1 - tanh(l)/l), l^2 = j e with e = omega rho0 h^2/(4 eta),
    # so j omega rho_s = (12 eta/h^2)(1 + 2 j e/5 + e^2/525 + ...): the term
    # in e^2 is kept and the rest is 2e-17 of the value. What is left is the
    # library's own rounding: tanh(l)/l is 1 to within 5e-4 here, and the
    # subtraction from 1 multiplies its rounding by 3/|l|^2.
    e = 2.0 * math.pi * float(f[0]) * air.density * h**2 / (4.0 * eta)
    poiseuille = 12.0 * eta / h**2
    condition = 3.0 / e
    return bounded(
        poiseuille * (1.0 + e**2 / 525.0),
        sigma,
        bound=poiseuille * condition * machine_rounding(1.0),
        unit="Pa s/m2",
        places=8,
    )


@register(
    _SLOW_SOUND,
    "Poiseuille limit (Stinson 1991)",
    "Square duct: j w rho -> 28.454 eta / w^2 as w -> 0 (w = 3 mm)",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_slow_sound_duct_resistivity() -> Outcome:
    air = ph.materials.ABSORBER_AIR
    eta = air.viscosity
    side = 3.0e-3
    f = np.array([1.0e-2])
    rho = ph.materials.rectangular_duct_properties(
        f,
        side_m=side,
        fluid=air,
    ).effective_density
    sigma = float((1j * 2.0 * math.pi * f * rho)[0].real)
    return numeric(
        28.454 * eta / side**2,
        sigma,
        0.0005 / 28.454,
        rel=True,
        unit="Pa s/m2",
        places=6,
    )
