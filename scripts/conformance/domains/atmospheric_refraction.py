#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Atmospheric refraction (Salomons rays / GFPE).

Sound bent by a sound-speed gradient: the ray solution for a linear profile,
whose turning-point range and curvature radius are closed forms, and the
Green's-function parabolic equation, checked in the homogeneous limit where it
must reproduce the coherent two-ray field over a rigid ground.
"""

from __future__ import annotations

import cmath
import math

import numpy as np

import phonometry as ph

from ..registry import Basis, Outcome, bounded, machine_rounding, numeric, register

_ATM_REFRACTION = "Atmospheric refraction (Salomons rays / GFPE)"

# The two GFPE rows compare a numerical solution with a closed form, so their
# tolerance is the numerical one of a convergence study of the two cases (no
# print carries one). Over grid tops of 80 m to 1200 m, range steps of one to a
# quarter wavelength and height steps of a tenth to a twentieth of one, with
# the receiver on a node of the grid or between two, the level at 500 m stays
# within -0.0015 dB to +0.0072 dB of Weyl-Van der Pol over grassland and within
# -0.0052 dB to +0.0082 dB of the two-ray sum over a rigid ground; 0.01 dB
# bounds both. A top of 40 m is not converged over grassland (-0.014 dB), nor
# one of 20 m (+0.28 dB), so the rows use 150 m, inside the converged range.
_PE_CONVERGED_HEIGHT_M = 150.0
_PE_CONVERGED_TOL_DB = 0.01


@register(
    _ATM_REFRACTION,
    "Salomons Sec. 4.4 (ray turning height, linear profile)",
    "Turning height of a 10 deg ray vs Rc(1 - cos theta0) (circular arc), m",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the march of 8000 RK4 steps: machine rounding of the height at every "
        "step, and the truncation L h^4 15/Rc^4 of a circular arc"
    ),
    bound_es=(
        "la marcha de 8000 pasos de RK4: el redondeo de máquina de la altura en "
        "cada paso, y el truncamiento L h^4 15/Rc^4 de un arco de circunferencia"
    ),
)
def _chk_atm_ray_turning() -> Outcome:
    c0, gradient, angle = 343.0, 0.2, 10.0
    rc = c0 / (gradient * math.cos(math.radians(angle)))
    turn = rc * (1.0 - math.cos(math.radians(angle)))
    prof = ph.environment.linear_sound_speed_profile(
        gradient, ground_speed_of_sound=c0, max_height_m=3000.0
    )
    res = ph.environment.atmospheric_ray_paths(
        prof,
        source_height_m=0.0,
        launch_angles_deg=[angle],
        max_range=600.0,
        n_steps=8000,
    )
    heights, ranges = res.heights_m[0], res.ranges[0]
    i = int(np.argmax(heights))
    # The closed-form arc at the very range the ray was sampled at: the sampled
    # maximum misses the apex by up to dr^2 / (8 Rc), 4e-7 m here, which is
    # geometry and not the tracer. Left over is the march: every step rounds
    # the height, and RK4 truncates the arc at L h^4 times its fifth
    # derivative, at most 15/Rc^4, which is below 1e-15 m here.
    x_apex = rc * math.sin(math.radians(angle))
    arc = math.sqrt(rc**2 - (float(ranges[i]) - x_apex) ** 2) - rc * math.cos(
        math.radians(angle)
    )
    steps, step = 8000, 600.0 / (8000 - 1)
    march = steps * machine_rounding(turn) + 600.0 * step**4 * 15.0 / rc**4
    return bounded(
        arc,
        float(heights[i]),
        bound=march,
        unit="m",
        places=9,
        expected_label=f"{turn:.4f} m apex; arc at sample {arc:.9f} m",
    )


@register(
    _ATM_REFRACTION,
    "Salomons Eq. (3.4) (GFPE vs spherical-wave ground effect, homogeneous)",
    "PE relative level at 500 m over grassland vs Weyl-Van der Pol, dB",
    basis=Basis.SIMULATION,
)
def _chk_atm_pe_ground_effect() -> Outcome:
    freq, zs, zr, z = 250.0, 1.0, 1.0, 11.0 + 8.0j
    flat = ph.environment.linear_sound_speed_profile(
        1e-12, ground_speed_of_sound=343.0, max_height_m=200.0
    )
    pe = ph.environment.atmospheric_parabolic_equation(
        freq,
        flat,
        source_height_m=zs,
        impedance=z,
        max_range=520.0,
        max_height_m=_PE_CONVERGED_HEIGHT_M,
    )
    i = int(min(range(pe.ranges.size), key=lambda k: abs(pe.ranges[k] - 500.0)))
    got = float(pe.level_at_height(zr)[i])
    oracle = float(
        ph.environment.ground_effect(
            [freq],
            zs,
            zr,
            float(pe.ranges[i]),
            impedance=z,
            fluid=ph.materials.ABSORBER_AIR,
        ).excess_attenuation[0]
    )
    return numeric(oracle, got, _PE_CONVERGED_TOL_DB, unit="dB", places=4)


@register(
    _ATM_REFRACTION,
    "Salomons Eq. (3.4) (GFPE hard ground vs two-ray, homogeneous)",
    "PE relative level at 500 m over a rigid ground vs the coherent two-ray, dB",
    basis=Basis.SIMULATION,
)
def _chk_atm_pe_hard_ground() -> Outcome:
    freq, zs, zr = 500.0, 2.0, 2.0
    flat = ph.environment.linear_sound_speed_profile(
        1e-12, ground_speed_of_sound=343.0, max_height_m=200.0
    )
    pe = ph.environment.atmospheric_parabolic_equation(
        freq,
        flat,
        source_height_m=zs,
        impedance=1e6 + 0j,
        max_range=520.0,
        max_height_m=_PE_CONVERGED_HEIGHT_M,
    )
    i = int(min(range(pe.ranges.size), key=lambda k: abs(pe.ranges[k] - 500.0)))
    r = float(pe.ranges[i])
    r1, r2 = math.hypot(r, zs - zr), math.hypot(r, zs + zr)
    k = 2.0 * math.pi * freq / 343.0
    two_ray = 20.0 * math.log10(abs(1.0 + (r1 / r2) * cmath.exp(1j * k * (r2 - r1))))
    return numeric(
        two_ray,
        float(pe.level_at_height(zr)[i]),
        _PE_CONVERGED_TOL_DB,
        unit="dB",
        places=4,
    )
