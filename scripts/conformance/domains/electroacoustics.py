#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Electroacoustics: the baffled piston (Beranek & Mellow 2e).

The radiation impedance of a rigid circular piston in an infinite baffle - the
resistance and reactance functions and their small- and large-argument limits -
its far-field directivity and directivity index, and the on-axis pressure.

The expected values are the series and Bessel-function forms printed in
Beranek & Mellow, evaluated at the arguments the book tabulates.
"""

from __future__ import annotations

import math

from scipy import special

import phonometry as ph

from ..registry import Basis, Outcome, exact, register

_ELECTROACOUSTICS = "Electroacoustics"


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eq. (13.117)",
    "Piston resistance R1(x) = 1 - 2 J1(x)/x at x = 2ka = 2",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_resistance() -> Outcome:
    # At x = 2 the form is 1 - J1(2), evaluated unrounded.
    return exact(
        1.0 - float(special.j1(2.0)),
        float(ph.electroacoustics.piston_resistance(2.0)),
        places=10,
    )


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eq. (13.118)",
    "Piston reactance X1(x) = 2 H1(x)/x at x = 2ka = 2",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_reactance() -> Outcome:
    # At x = 2 the form is H1(2), the Struve function, evaluated unrounded.
    return exact(
        float(special.struve(1, 2.0)),
        float(ph.electroacoustics.piston_reactance(2.0)),
        places=10,
    )


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eq. (13.117) (low-frequency limit)",
    "R1 -> (ka)^2/2 as ka -> 0 (x = 0.02, ka = 0.01)",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_resistance_limit() -> Outcome:
    # R1(x) = 1 - 2 J1(x)/x = x^2/8 - x^4/192 + x^6/9216 - x^8/737280 + ...,
    # an alternating series of falling terms: the limit (ka)^2/2 = x^2/8 and
    # the two terms after it are kept, and the rest, at most
    # x^8/737280 = 3.5e-20, is below machine rounding of 5e-5.
    ka = 0.01
    x = 2.0 * ka
    return exact(
        x**2 / 8.0 - x**4 / 192.0 + x**6 / 9216.0,
        float(ph.electroacoustics.piston_resistance(x)),
        places=8,
    )


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eq. (4.151)",
    "Radiation mass M = 8 rho a^3 / 3  (a = 0.1 m, rho = 1.206)",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_radiation_mass() -> Outcome:
    res = ph.electroacoustics.radiating_piston(0.1, [100.0], density=1.206)
    return exact(8.0 * 1.206 * 0.1**3 / 3.0, res.radiation_mass, unit="kg", places=8)


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eq. (13.102), Table 14.1",
    "First directivity null at ka sin(theta) = 3.8317 (first zero of J1)",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_directivity_null() -> Outcome:
    # ka sin(theta) = 3.8317 at ka = 3.8317, theta = pi/2.
    d = float(ph.electroacoustics.piston_directivity(3.8317059702075125, math.pi / 2.0))
    return exact(0.0, d, scale=1.0, places=8)


#: Tolerance of the directivity-index row, dB. The book prints no figure for
#: it but "Q = 2, DI = 3 dB" below ka = 0.5 (Section 4.16), so the row holds
#: the library to Eq. (4.143) evaluated here, and the limit is numerical: the
#: series below sums to within a few roundings of 1/2, which is about 1e-15
#: dB once it is a level, and 1e-9 dB keeps six orders above that while a
#: hemisphere quadrature on a 2001-point grid, 2.2e-7 dB high at this ka,
#: falls 220 times outside it.
_DIRECTIVITY_INDEX_TOLERANCE_DB = 1e-9


@register(
    _ELECTROACOUSTICS,
    "Beranek & Mellow 2e Eqs. (4.143), (13.117), (A2.71)",
    "Directivity index DI = 10 lg[(ka)^2 / R1(2ka)] at ka = 1.83e-4 "
    "(a = 0.01 m, f = 1 Hz), the half-space 10 lg 2 = 3.01 dB as ka -> 0",
    basis=Basis.CLOSED_FORM,
)
def _chk_piston_directivity_index() -> Outcome:
    res = ph.electroacoustics.radiating_piston(0.01, [1.0])
    ka = float(res.ka[0])
    # R1(2ka) / (ka)^2 from the series of J1, Eq. (A2.71) with nu = 1:
    # sum over m >= 0 of (-1)^m (ka)^(2m) / ((m + 1)! (m + 2)!). At this ka
    # the third term is already 1e-17 of the first; six terms are exact.
    ratio = math.fsum(
        (-1.0) ** m * ka ** (2 * m) / (math.factorial(m + 1) * math.factorial(m + 2))
        for m in range(6)
    )
    return exact(
        -10.0 * math.log10(ratio), float(res.directivity_index[0]), unit="dB", places=10
    )


@register(
    _ELECTROACOUSTICS,
    "Long, Architectural Acoustics 2e, Eq. (18.21)",
    "Omnidirectional mic at Zs = -6 dB: L(H-M) <= L(H-L) - 4 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_feedback_omnidirectional() -> Outcome:
    res = ph.electroacoustics.feedback_stability(-6.0, 76.0, 80.0)
    return exact(80.0 - 4.0, res.max_level_at_microphone, unit="dB", places=6)


@register(
    _ELECTROACOUSTICS,
    "Long, Architectural Acoustics 2e, Eq. (18.22)",
    "Cardioid mic (DM = -2 dB) at Zs = -6 dB: L(H-M) <= L(H-L) - 2 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_feedback_cardioid() -> Outcome:
    res = ph.electroacoustics.feedback_stability(
        -6.0, 78.0, 80.0, microphone_directivity=-2.0
    )
    return exact(80.0 - 2.0, res.max_level_at_microphone, unit="dB", places=6)


@register(
    _ELECTROACOUSTICS,
    "Long, Architectural Acoustics 2e, Eq. (18.23)",
    "Number-of-open-microphones correction 10 lg Nm at Nm = 4",
    basis=Basis.CLOSED_FORM,
)
def _chk_open_microphone_correction() -> Outcome:
    return exact(
        10.0 * math.log10(4.0),
        ph.electroacoustics.open_microphone_correction(4),
        unit="dB",
        places=6,
    )
