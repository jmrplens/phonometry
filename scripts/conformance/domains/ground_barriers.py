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

from ..registry import (
    Basis,
    Outcome,
    bounded,
    exact,
    machine_rounding,
    numeric,
    register,
)

_GROUND_BARRIERS = "Spherical ground & barriers (Attenborough / Salomons / Bies)"


@register(
    _GROUND_BARRIERS,
    "Attenborough 2e Eq. (2.40c) (spherical Q, hard-ground limit)",
    "abs(Q) as Z grows large (Rp -> 1 so (1 - Rp) -> 0 and Q -> 1)",
    basis=Basis.CLOSED_FORM,
)
def _chk_hard_ground_q_unity() -> Outcome:
    # Q - 1 = (1 - Rp)(F(w) - 1), and 1 - Rp = 2/(Z cos(theta) + 1) is 4e-19
    # at Z = 1e20 and cos(theta) = 0.05: what the limit neglects is far below
    # machine rounding of 1, so the row holds the limit itself.
    q = ph.environment.spherical_reflection_coefficient(
        frequencies=[500.0],
        normalized_impedance=1e20,
        source_height_m=1.0,
        receiver_height_m=1.5,
        distance=50.0,
    )
    return exact(1.0, float(abs(q[0])), places=6)


@register(
    _GROUND_BARRIERS,
    "Salomons 2001 Sec. 3.4 (two-ray field over a rigid ground)",
    "dL enhancement at small path difference (constructive, +6 dB)",
    basis=Basis.CLOSED_FORM,
)
def _chk_hard_ground_6db() -> Outcome:
    freq, hs, hr, r = 31.5, 0.5, 0.5, 200.0
    res = ph.environment.ground_effect([freq], hs, hr, r, impedance=1e20)
    # Eq. (3.7) with Q = 1 at the same geometry: the "~ 6 dB" of Sec. 3.4 is its
    # R1 ~ R2 limit, which this geometry approaches but does not reach.
    r1, r2 = math.hypot(r, hs - hr), math.hypot(r, hs + hr)
    k = 2.0 * math.pi * freq / ph.materials.ABSORBER_AIR.speed_of_sound
    two_ray = 20.0 * math.log10(abs(1.0 + (r1 / r2) * cmath.exp(1j * k * (r2 - r1))))
    # Z = 1e20 leaves 1 - Rp ~ 2/(Z cos theta) = 4e-19, some 3e-18 dB, far
    # below machine rounding of 6 dB: the row holds the two-ray field itself.
    return exact(two_ray, float(res.excess_attenuation[0]), unit="dB", places=6)


@register(
    _GROUND_BARRIERS,
    "Salomons 2001 Eq. (D.59) (plane-wave Rp, grazing incidence)",
    "Re(Rp) at grazing (hs, hr -> 0, cos(theta) -> 0 so Rp -> -1)",
    basis=Basis.CLOSED_FORM,
    bound=(
        "what the grazing limit neglects past its first term: "
        "Rp + 1 - 2 Z cos(theta) is exactly -2 (Z cos(theta))^2/(1 + Z cos(theta))"
    ),
    bound_es=(
        "lo que desprecia el límite rasante tras su primer término: "
        "Rp + 1 - 2 Z cos(theta) es exactamente -2 (Z cos(theta))^2/(1 + Z cos(theta))"
    ),
)
def _chk_grazing_rp_minus_one() -> Outcome:
    # Rp = (Z c - 1)/(Z c + 1) with c = cos(theta) = 2e-6 here: -1 plus its
    # first term 2 Re(Z c) = 4.8e-5, which the row keeps, and a rest no larger
    # than 2 |Z c|^2/(1 - |Z c|) = 1.4e-9.
    impedance = 12.0 + 6.0j
    res = ph.environment.ground_effect([500.0], 1e-4, 1e-4, 100.0, impedance=impedance)
    zc = impedance * 2e-4 / math.hypot(100.0, 2e-4)
    return bounded(
        -1.0 + 2.0 * zc.real,
        float(res.plane_reflection_coefficient[0].real),
        bound=2.0 * abs(zc) ** 2 / (1.0 - abs(zc)),
        places=6,
    )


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


def _half_plane_terms(
    freq: float, hs: float, xb: float, hb: float, xr: float, hr: float
) -> tuple[float, float, float, float]:
    """X-, X+, the direct path R and the path over the edge R' of Eq. (9.19).

    Attenborough 2e, Eq. (9.19a) on printed p. 406 (PDF page 425) and
    Eqs. (9.19b-e) and (9.20) on printed p. 407 (PDF page 426): the angles are
    taken round the edge from the screen face on the source side, and
    Eq. (9.19d) is used in its angle form
    X = -2 sqrt(2 r0 rr / (lambda R')) cos(Theta / 2).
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

    r_direct = math.hypot(xr, hr - hs)
    return x_of(theta_r - theta_0), x_of(theta_0 + theta_r), r_direct, r_path


def _auxiliary(x: float) -> tuple[float, float]:
    """The auxiliary Fresnel functions f and g of Eq. (9.19e) at x >= 0."""
    s_x, c_x = fresnel(x)
    phase = 0.5 * math.pi * x * x
    f = (0.5 - s_x) * math.cos(phase) - (0.5 - c_x) * math.sin(phase)
    g = (0.5 - c_x) * math.cos(phase) + (0.5 - s_x) * math.sin(phase)
    return f, g


def _a_d(x: float) -> complex:
    """A_D(X) = sgn(X) (f(|X|) - i g(|X|)), Eq. (9.19e)."""
    f, g = _auxiliary(abs(x))
    return (1.0 if x >= 0.0 else -1.0) * complex(f, -g)


def _half_plane_il_eq_9_19(
    freq: float, hs: float, xb: float, hb: float, xr: float, hr: float
) -> float:
    """Insertion loss of a rigid half-plane from Eqs. (9.19a-e)/(9.20) as printed.

    The insertion loss is 20 lg |p_free / p_d| with p_free = exp(ikR) / (4 pi R)
    (Eq. (9.21) without ground), from the X of :func:`_half_plane_terms`. The
    library works in path lengths instead, so the two routes share only the
    Fresnel integrals of scipy.
    """
    x_minus, x_plus, r_direct, r_path = _half_plane_terms(freq, hs, xb, hb, xr, hr)
    ratio = abs((0.5 + 0.5j) * (_a_d(x_minus) + _a_d(x_plus)))
    return -20.0 * math.log10(ratio * r_direct / r_path)


def _shadow_boundary_rounding(
    freq: float, hs: float, xb: float, hb: float, xr: float, hr: float
) -> float:
    """Upper bound of the rounding the library's path difference carries to IL.

    Near the shadow boundary X- goes as the square root of R' - R, which the
    library forms from paths of about 100 m, each exact to machine rounding:
    R' - R is then good to the sum of the two roundings, X- to half that share
    of itself, and the insertion loss moves by
    (20/ln 10) |Re(A_D'(X-)/(A_D(X-) + A_D(X+)))| per unit of X-, with
    A_D'(x) = f'(x) - i g'(x), f' = -pi x g and g' = pi x f - 1 for x > 0.
    """
    x_minus, x_plus, r_direct, r_path = _half_plane_terms(freq, hs, xb, hb, xr, hr)
    f, g = _auxiliary(abs(x_minus))
    slope = complex(-math.pi * abs(x_minus) * g, -(math.pi * abs(x_minus) * f - 1.0))
    sensitivity = (
        20.0 / math.log(10.0) * abs((slope / (_a_d(x_minus) + _a_d(x_plus))).real)
    )
    rounding = machine_rounding(r_path) + machine_rounding(r_direct)
    return sensitivity * abs(x_minus) * rounding / (2.0 * (r_path - r_direct))


# Both sides evaluate the same closed form in double precision, by two routes,
# so they differ by rounding alone, which is machine rounding in the deep
# shadow. At the shadow boundary the library forms R' - R, 2e-8 m, from two
# paths of 100 m, and that difference is ill-conditioned: the row there states
# the bound :func:`_shadow_boundary_rounding` derives, a small fraction of what
# the factor 2 of Eq. (9.19d) moves (0.068 dB at the boundary, 2.46 dB in the
# deep shadow).


@register(
    _GROUND_BARRIERS,
    "Attenborough 2e Eqs. (9.19)-(9.20) (rigid half-plane, shadow boundary)",
    "Thin-screen insertion loss with the edge 1 mm above the sight line, 500 Hz",
    basis=Basis.CLOSED_FORM,
    bound=(
        "machine rounding of the two 100 m paths whose difference R' - R the "
        "library forms, carried through X- to the insertion loss"
    ),
    bound_es=(
        "el redondeo de máquina de los dos caminos de 100 m cuya diferencia "
        "R' - R forma la biblioteca, llevado a través de X- a la pérdida por "
        "inserción"
    ),
)
def _chk_exact_screen_shadow_boundary() -> Outcome:
    # The direct term alone halves the field (6.02 dB); the image term A_D(X+)
    # at X+ = 17.1 adds a little, so Eq. (9.19) gives 5.86 dB here.
    geometry = (1.0, 50.0, 1.0 + 1e-3, 100.0, 1.0)
    il = ph.environment.barrier_insertion_loss([500.0], *geometry, method="exact")
    return bounded(
        _half_plane_il_eq_9_19(500.0, *geometry),
        float(il.insertion_loss[0]),
        bound=_shadow_boundary_rounding(500.0, *geometry),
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
