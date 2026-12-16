#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Spherical ground effect & barriers (Attenborough / Salomons / Bies).

Sound over an impedance ground and around a screen: the Weyl-Van der Pol
spherical-wave reflection with its boundary-loss factor, and the barrier
diffraction models from the Kurze-Anderson engineering curve to the exact
thin-screen solution.

The oracles are the analytic limits these models are required to collapse to -
the two-ray interference over a rigid ground, the 10 dB per decade of Fresnel
number - and, for the rigid half-plane, Eq. (9.19) of Attenborough evaluated
here from its printed angle form, rather than digitized curves.
"""

from __future__ import annotations

import cmath
import dataclasses
import math

import numpy as np
from scipy.special import fresnel

import phonometry as ph

from ..registry import Basis, Outcome, exact, numeric, register

_GROUND_BARRIERS = "Spherical ground & barriers (Attenborough / Salomons / Bies)"


@register(
    _GROUND_BARRIERS,
    "Attenborough 2e Eq. (2.40c) (spherical Q, hard-ground limit)",
    "abs(Q) as Z grows large (Rp -> 1 so (1 - Rp) -> 0 and Q -> 1)",
    basis=Basis.CLOSED_FORM,
    bound="the first term the hard-ground limit neglects at an impedance of 1e12",
)
def _chk_hard_ground_q_unity() -> Outcome:
    q = ph.environment.spherical_reflection_coefficient(
        frequencies=[500.0],
        normalized_impedance=1e12,
        source_height_m=1.0,
        receiver_height_m=1.5,
        distance=50.0,
    )
    return numeric(1.0, float(abs(q[0])), 1e-6, places=6)


@register(
    _GROUND_BARRIERS,
    "Salomons 2001 Sec. 3.4 (two-ray field over a rigid ground)",
    "dL enhancement at small path difference (constructive, +6 dB)",
    basis=Basis.CLOSED_FORM,
    bound="1 - Rp ~ 2/(Z cos theta) = 4e-10 at an impedance of 1e12, about 3e-9 dB",
)
def _chk_hard_ground_6db() -> Outcome:
    freq, hs, hr, r = 31.5, 0.5, 0.5, 200.0
    res = ph.environment.ground_effect([freq], hs, hr, r, impedance=1e12)
    # Eq. (3.7) with Q = 1 at the same geometry: the "~ 6 dB" of Sec. 3.4 is its
    # R1 ~ R2 limit, which this geometry approaches but does not reach.
    r1, r2 = math.hypot(r, hs - hr), math.hypot(r, hs + hr)
    k = 2.0 * math.pi * freq / ph.materials.ABSORBER_AIR.speed_of_sound
    two_ray = 20.0 * math.log10(abs(1.0 + (r1 / r2) * cmath.exp(1j * k * (r2 - r1))))
    # Z = 1e12 leaves 1 - Rp ~ 2/(Z cos theta) = 4e-10, about 3e-9 dB.
    return numeric(two_ray, float(res.excess_attenuation[0]), 1e-6, unit="dB", places=6)


@register(
    _GROUND_BARRIERS,
    "Salomons 2001 Eq. (D.59) (plane-wave Rp, grazing incidence)",
    "Re(Rp) at grazing (hs, hr -> 0, cos(theta) -> 0 so Rp -> -1)",
    basis=Basis.CLOSED_FORM,
    bound="the first term the grazing limit neglects at an angle of 1e-4, 4.8e-5",
)
def _chk_grazing_rp_minus_one() -> Outcome:
    res = ph.environment.ground_effect(
        [500.0], 1e-4, 1e-4, 100.0, impedance=12.0 + 6.0j
    )
    return numeric(-1.0, float(res.plane_reflection_coefficient[0].real), 1e-4)


@register(
    _GROUND_BARRIERS,
    "Salomons 2001 Fig. D.3 (grassland ground dip, sigma = 200 kPa s/m2)",
    "Minimum dL for hs = hr = 2 m, r = 100 m (dip near 395 Hz), dB",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_salomons_fig_d3_dip() -> Outcome:
    freqs = np.arange(300.0, 500.0, 0.5)
    # Sec. C.4 / Eqs. (C.12)-(C.13): Attenborough's four-parameter model with the
    # book's parameters, g = 0.5, Omega = 0.3, Npr = 0.7, sf^2/rho = 0.75^2/1.19.
    c0, rho, omega_p, g, npr, gamma, sf = 340.0, 1.19, 0.3, 0.5, 0.7, 1.4, 0.75
    w = 2.0 * np.pi * freqs
    q2 = omega_p ** (-g)
    k = (
        (w / c0)
        * np.sqrt(gamma * omega_p)
        * np.sqrt(
            (4.0 / 3.0 - (gamma - 1.0) / gamma * npr) * q2 / omega_p
            + 1j * sf**2 * 2e5 / (rho * w)
        )
    )
    z = (4.0 * q2 / (3.0 * omega_p) + 1j * sf**2 * 2e5 / (rho * w)) * (w / c0) / k
    air = dataclasses.replace(
        ph.materials.ABSORBER_AIR,
        properties={**ph.materials.ABSORBER_AIR.properties, "speed_of_sound": c0},
    )
    res = ph.environment.ground_effect(freqs, 2.0, 2.0, 100.0, impedance=z, fluid=air)
    # Read off the local-reaction line at 300 dpi: bottom of the line 9.81 dB
    # below 0 (41.9 px/dB, a 3 px line), so +/-0.1 dB.
    return numeric(-9.8, float(res.excess_attenuation.min()), 0.1, unit="dB", places=2)


@register(
    _GROUND_BARRIERS,
    "Bies 5e Eq. (5.138) (Kurze-Anderson, N -> 0)",
    "Barrier attenuation at the shadow boundary N = 0",
    basis=Basis.CLOSED_FORM,
)
def _chk_kurze_anderson_zero() -> Outcome:
    return exact(5.0, float(ph.environment.kurze_anderson_attenuation(0.0)), unit="dB")


@register(
    _GROUND_BARRIERS,
    "Bies 5e Eq. (5.138) (Kurze-Anderson, large-N slope)",
    "Delta(N=10) - Delta(N=1) vs the 10 lg(10) = 10 dB decade growth",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_kurze_anderson_slope() -> Outcome:
    d1 = float(ph.environment.kurze_anderson_attenuation(1.0))
    d10 = float(ph.environment.kurze_anderson_attenuation(10.0))
    return numeric(10.0, d10 - d1, 0.5, unit="dB")


def _half_plane_il_eq_9_19(
    freq: float, hs: float, xb: float, hb: float, xr: float, hr: float
) -> float:
    """Insertion loss of a rigid half-plane from Eqs. (9.19a-e)/(9.20) as printed.

    Attenborough 2e, Eq. (9.19a) on printed p. 406 (PDF page 425) and
    Eqs. (9.19b-e) and (9.20) on printed p. 407 (PDF page 426): the angles are
    taken round the edge from the screen face on the source side, Eq. (9.19d)
    is used in its angle form
    X = -2 sqrt(2 r0 rr / (lambda R')) cos(Theta / 2), and the insertion loss is
    20 lg |p_free / p_d| with p_free = exp(ikR) / (4 pi R) (Eq. (9.21) without
    ground). The library works in path lengths instead, so the two routes share
    only the Fresnel integrals of scipy.
    """
    lam = ph.materials.ABSORBER_AIR.speed_of_sound / freq
    src, rcv = (-xb, hs - hb), (xr - xb, hr - hb)
    theta_0 = math.atan2(-src[0], -src[1]) % (2.0 * math.pi)
    theta_r = math.atan2(-rcv[0], -rcv[1]) % (2.0 * math.pi)
    r_0, r_r = math.hypot(*src), math.hypot(*rcv)
    r_path = r_0 + r_r

    def x_of(theta: float) -> float:
        return (
            -2.0 * math.sqrt(2.0 * r_0 * r_r / (lam * r_path)) * math.cos(theta / 2.0)
        )

    def a_d(x: float) -> complex:
        s_x, c_x = fresnel(abs(x))
        phase = 0.5 * math.pi * x * x
        f = (0.5 - s_x) * math.cos(phase) - (0.5 - c_x) * math.sin(phase)
        g = (0.5 - c_x) * math.cos(phase) + (0.5 - s_x) * math.sin(phase)
        return (1.0 if x >= 0.0 else -1.0) * complex(f, -g)

    x_plus, x_minus = x_of(theta_0 + theta_r), x_of(theta_r - theta_0)
    ratio = abs((0.5 + 0.5j) * (a_d(x_minus) + a_d(x_plus)))
    r_direct = math.hypot(xr, hr - hs)
    return -20.0 * math.log10(ratio * r_direct / r_path)


# Both sides evaluate the same closed form in double precision, by two routes,
# so they differ by rounding alone. It is largest where the library forms
# R' - R from two 100 m paths rounded to 1e-14 m: 2e-8 m at the shadow
# boundary below, good to 5e-7 of itself, which leaves about 1e-10 dB. The
# limit is the six decimals the rows report at, a numerical tolerance and not a
# reading, and over 1e4 times smaller than what the factor 2 of Eq. (9.19d)
# moves (0.068 dB at the boundary, 2.46 dB in the deep shadow).
_EQ_9_19_TOLERANCE_DB = 1e-6


@register(
    _GROUND_BARRIERS,
    "Attenborough 2e Eqs. (9.19)-(9.20) (rigid half-plane, shadow boundary)",
    "Thin-screen insertion loss with the edge 1 mm above the sight line, 500 Hz",
    basis=Basis.CLOSED_FORM,
    bound="rounding times the condition of R' - R from two 100 m paths, about 1e-10 dB",
)
def _chk_exact_screen_shadow_boundary() -> Outcome:
    # The direct term alone halves the field (6.02 dB); the image term A_D(X+)
    # at X+ = 17.1 adds a little, so Eq. (9.19) gives 5.86 dB here.
    geometry = (1.0, 50.0, 1.0 + 1e-3, 100.0, 1.0)
    il = ph.environment.barrier_insertion_loss([500.0], *geometry, method="exact")
    return numeric(
        _half_plane_il_eq_9_19(500.0, *geometry),
        float(il.insertion_loss[0]),
        _EQ_9_19_TOLERANCE_DB,
        unit="dB",
        places=6,
    )


@register(
    _GROUND_BARRIERS,
    "Attenborough 2e Eqs. (9.19)-(9.20) (rigid half-plane, deep shadow)",
    "Thin-screen insertion loss, 5 m edge midway on a 100 m path, 500 Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_exact_screen_deep_shadow() -> Outcome:
    # Source and receiver 1 m high, 100 m apart, the edge 4 m above the sight
    # line: X- = 1.36 and X+ = 17.1, well into the shadow.
    geometry = (1.0, 50.0, 5.0, 100.0, 1.0)
    il = ph.environment.barrier_insertion_loss([500.0], *geometry, method="exact")
    return exact(
        _half_plane_il_eq_9_19(500.0, *geometry),
        float(il.insertion_loss[0]),
        unit="dB",
        places=6,
    )
