#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Bending-wave plate-junction transmission (Cremer / Craik / Hopkins).

Vibrational power crossing a rigid junction of plates: the transmission
coefficients of a cross, T and corner junction as functions of the
characteristic-impedance ratio, and the vibration reduction index derived from
them.

The oracle is the reciprocity the coefficients must satisfy between the two
directions of a path, plus the equal-plate limit where the answer is known by
symmetry.
"""

from __future__ import annotations

import math

import phonometry as ph

from ..registry import Basis, Outcome, bounded, exact, register

#: quad's default targets, epsabs = epsrel = 1.49e-8: an average it returns is
#: good to the larger of 1.49e-8 and 1.49e-8 of itself.
_QUAD_TARGET = 1.49e-8

_JUNCTION = "Bending-wave plate-junction transmission (Cremer / Craik / Hopkins)"


@register(
    _JUNCTION,
    "Hopkins Eq. 5.12 (identical plates)",
    "X-junction corner tau12(0 deg) = 1/8",
    basis=Basis.CLOSED_FORM,
)
def _chk_junction_x_corner_normal() -> Outcome:
    # chi = psi = 1 -> denominator (J2 psi + chi)**2 = 4, numerator 0.5.
    tau = float(ph.vibration.corner_transmission_coefficient(0.0, 1.0, 1.0, "X"))
    return exact(0.125, tau)


@register(
    _JUNCTION,
    "Hopkins Eqs 5.12 + 5.6 (identical plates)",
    "X-junction corner angular average = 1/12",
    basis=Basis.CLOSED_FORM,
    bound=(
        "quad's default target on the average, an error of 1.49e-8 absolute or "
        "relative, whichever is larger"
    ),
    bound_es=(
        "el objetivo por defecto de quad sobre el promedio, un error de 1.49e-8 "
        "absoluto o relativo, el mayor de los dos"
    ),
)
def _chk_junction_x_average() -> Outcome:
    avg = ph.vibration.angular_average_transmission_coefficient(
        1.0, 1.0, "X", section="corner"
    )
    return bounded(1.0 / 12.0, avg, bound=_QUAD_TARGET)


@register(
    _JUNCTION,
    "Hopkins Eqs 5.12 + 5.6 (identical plates)",
    "L-junction corner angular average = 1/3",
    basis=Basis.CLOSED_FORM,
    bound=(
        "quad's default target on the average, an error of 1.49e-8 absolute or "
        "relative, whichever is larger"
    ),
    bound_es=(
        "el objetivo por defecto de quad sobre el promedio, un error de 1.49e-8 "
        "absoluto o relativo, el mayor de los dos"
    ),
)
def _chk_junction_l_average() -> Outcome:
    avg = ph.vibration.angular_average_transmission_coefficient(
        1.0, 1.0, "L", section="corner"
    )
    return bounded(1.0 / 3.0, avg, bound=_QUAD_TARGET)


@register(
    _JUNCTION,
    "Hopkins Eq. 5.14 (identical plates)",
    "In-line junction tau12(0 deg) = 1",
    basis=Basis.CLOSED_FORM,
)
def _chk_junction_inline_identical() -> Outcome:
    return exact(1.0, ph.vibration.inline_transmission_coefficient(1.0, 1.0))


@register(
    _JUNCTION,
    "Hopkins Eq. 5.7 (SEA consistency)",
    "X-junction reciprocity tau_bar_12 / tau_bar_21 = chi",
    basis=Basis.CLOSED_FORM,
    bound=(
        "quad's default target on each of the two averages, 1.49e-8 absolute or "
        "relative, carried to their ratio"
    ),
    bound_es=(
        "el objetivo por defecto de quad sobre cada uno de los dos promedios, "
        "1.49e-8 absoluto o relativo, llevado a su cociente"
    ),
)
def _chk_junction_reciprocity() -> Outcome:
    chi = 1.5
    fwd = ph.vibration.angular_average_transmission_coefficient(
        chi, 0.8, "X", section="corner"
    )
    rev = ph.vibration.angular_average_transmission_coefficient(
        1.0 / chi, 1.0 / 0.8, "X", section="corner"
    )
    share = _QUAD_TARGET * (max(1.0, fwd) / fwd + max(1.0, rev) / rev)
    return bounded(chi, fwd / rev, bound=chi * share)


@register(
    _JUNCTION,
    "Hopkins Eq. 5.116 (identical plates, fc_j = f_ref)",
    "X-junction vibration reduction index = 10 lg(12)",
    basis=Basis.CLOSED_FORM,
)
def _chk_junction_kij() -> Outcome:
    # fc_j = f_ref = 1000 Hz cancels the 5 lg(fc_j / f_ref) correction term.
    kij = float(ph.vibration.wave_vibration_reduction_index(1.0 / 12.0, 1000.0))
    return exact(10.0 * math.log10(12.0), kij, unit="dB")
