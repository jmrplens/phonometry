#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Panel & aperture sound insulation (Bies / Hopkins / Cremer).

The transmission loss of a partition from first principles: the mass law and
its incidence variants, the coincidence and critical frequencies, damping and
the plateau method, double-leaf panels with their mass-air-mass resonance,
composite partitions and the leaks and apertures that dominate them.

These are the closed forms the EN 12354 predictions of Domain 7 consume as
element data, checked here against the textbook expressions and their limits.
"""

from __future__ import annotations

import math

import numpy as np
import reference_data as ref

import phonometry as ph

from ..registry import Basis, Outcome, bounded, exact, numeric, register

_PANEL = "Panel & aperture sound insulation (Bies / Hopkins / Cremer)"


@register(
    _PANEL,
    "Bies 5e Eq. 7.40 (mass law)",
    "6 dB per octave (500 -> 1000 Hz)",
    basis=Basis.CLOSED_FORM,
)
def _chk_mass_law_octave_slope() -> Outcome:
    lo = float(ph.building.mass_law_transmission_loss(500.0, 20.0, incidence="normal"))
    hi = float(ph.building.mass_law_transmission_loss(1000.0, 20.0, incidence="normal"))
    z0 = ph.materials.ABSORBER_AIR.density * ph.materials.ABSORBER_AIR.speed_of_sound
    q = math.pi * 500.0 * 20.0 / z0
    expected = 10.0 * math.log10((1.0 + (2.0 * q) ** 2) / (1.0 + q**2))
    return exact(expected, hi - lo, unit="dB", places=6)


@register(
    _PANEL,
    "Bies 5e Eq. 7.40 (mass law)",
    "6 dB per doubling of mass",
    basis=Basis.CLOSED_FORM,
)
def _chk_mass_law_mass_slope() -> Outcome:
    lo = float(ph.building.mass_law_transmission_loss(500.0, 20.0, incidence="normal"))
    hi = float(ph.building.mass_law_transmission_loss(500.0, 40.0, incidence="normal"))
    z0 = ph.materials.ABSORBER_AIR.density * ph.materials.ABSORBER_AIR.speed_of_sound
    q = math.pi * 500.0 * 20.0 / z0
    expected = 10.0 * math.log10((1.0 + (2.0 * q) ** 2) / (1.0 + q**2))
    return exact(expected, hi - lo, unit="dB", places=6)


@register(
    _PANEL,
    "Bies 5e Eq. 7.42 (field incidence)",
    "One-third-octave correction 5.5 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_field_incidence_correction() -> Outcome:
    n = float(ph.building.mass_law_transmission_loss(500.0, 20.0, incidence="normal"))
    fld = float(ph.building.mass_law_transmission_loss(500.0, 20.0, incidence="field"))
    return exact(5.5, n - fld, unit="dB")


@register(
    _PANEL,
    "Hopkins Eq. 2.201 / Bies Eq. 7.3",
    "Coincidence frequency, 6 mm glass",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_coincidence_frequency_glass() -> Outcome:
    bp = ph.vibration.plate_bending_stiffness(
        2500.0 * 5200.0**2 * (1.0 - 0.24**2), 0.006, 0.24
    )
    fc = ph.vibration.coincidence_frequency(2500.0 * 0.006, bp)
    return numeric(2079.0, fc, 0.5, unit="Hz", places=4)


@register(
    _PANEL,
    "Cremer Table 5.1",
    "Thin-plate point impedance Z = 8 sqrt(B' m'')",
    basis=Basis.CLOSED_FORM,
)
def _chk_plate_point_impedance() -> Outcome:
    z = ph.vibration.infinite_plate_impedance(1.0e4, 10.0)
    return exact(8.0 * math.sqrt(1.0e4 * 10.0), z, unit="N.s/m")


@register(
    _PANEL,
    "Cremer Table 5.1",
    "Infinite-beam mobility phase -45 deg",
    basis=Basis.CLOSED_FORM,
)
def _chk_beam_mobility_phase() -> Outcome:
    y = complex(ph.vibration.infinite_beam_mobility(137.0, 200.0, 5.0))
    return exact(-45.0, math.degrees(math.atan2(y.imag, y.real)), unit="deg")


@register(
    _PANEL,
    "Hopkins Eq. 2.229 (Leppington/Maidanik)",
    "Radiation efficiency at f = 2 fc",
    basis=Basis.CLOSED_FORM,
)
def _chk_radiation_above_coincidence() -> Outcome:
    res = ph.vibration.radiation_efficiency([4000.0], 1.5, 1.25, 2000.0)
    return exact(1.0 / math.sqrt(1.0 - 0.5), float(res.radiation_efficiency[0]))


@register(
    _PANEL,
    "Bies Eq. 7.62 / Hopkins Eq. 4.73",
    "Mass-air-mass resonance f0, empty cavity",
    basis=Basis.PROPAGATED,
    terms=1,
)
def _chk_mass_spring_mass() -> Outcome:
    f0 = ph.building.mass_spring_mass_resonance(12.16, 12.16, 0.1)
    expected = 60.0 * math.sqrt((12.16 + 12.16) / (12.16 * 12.16 * 0.1))
    return numeric(expected, f0, 0.5 / 60.0, rel=True, unit="Hz")


@register(
    _PANEL,
    "Bies Eq. 7.64 (double wall)",
    "Below f0 = mass law of the combined mass",
    basis=Basis.CLOSED_FORM,
)
def _chk_double_wall_low_frequency() -> Outcome:
    f0 = ph.building.mass_spring_mass_resonance(12.16, 12.16, 0.1)
    dw = float(
        ph.building.double_wall_transmission_loss(
            [0.5 * f0], 12.16, 12.16, 0.1
        ).transmission_loss[0]
    )
    ml = float(ph.building.mass_law_transmission_loss(0.5 * f0, 24.32))
    return exact(ml, dw, unit="dB")


@register(
    _PANEL,
    "Hopkins Eq. 4.92 (composite)",
    "1 % open area caps R at 10 lg(S/Sa)",
    basis=Basis.CLOSED_FORM,
)
def _chk_composite_open_area_limit() -> Outcome:
    # The 60 dB wall around the opening still transmits 0.99e-6 of the power,
    # which takes exactly 10 lg(1 + 0.99e-4) = 0.0004 dB off the cap
    # 10 lg(S/Sa); the row keeps that term.
    r = float(ph.building.composite_transmission_loss([0.99, 0.01], [60.0, 0.0]))
    neglected = 10.0 / math.log(10.0) * math.log1p(0.99e-6 / 0.01)
    return exact(10.0 * math.log10(1.0 / 0.01) - neglected, r, unit="dB")


@register(
    _PANEL,
    "Vigran Building Acoustics Eq. (3.109), printed p. 96",
    "Flat 1 mm steel plate 1 m x 1 m, f(1,1)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_flat_plate_first_mode() -> Outcome:
    b = ph.vibration.plate_bending_stiffness(2.1e11, 1.0e-3, 0.3)
    f11 = ph.building.orthotropic_plate_resonance(
        1,
        1,
        length_x=1.0,
        length_z=1.0,
        mass_per_area=7.8,
        bending_stiffness_x=b,
        bending_stiffness_z=b,
        bending_stiffness_xz=b,
    )
    return numeric(4.9, f11, 0.05, unit="Hz", places=2)


@register(
    _PANEL,
    "Vigran Eqs. (3.113)/(3.115), printed p. 96",
    "Corrugated 1 mm steel plate (H = 10 mm, L = 100 mm), f(2,2)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_corrugated_plate_mode_22() -> Outcome:
    stiffness = ph.building.corrugated_plate_stiffness(
        1.0e-3, 0.010, 0.100, youngs_modulus=2.1e11, poisson_ratio=0.3
    )
    b_x, b_z, b_xz = stiffness.b_x_n_m, stiffness.b_z_n_m, stiffness.b_xz_n_m
    mass = 7.8 * ph.building.corrugated_plate_mass_factor(0.010, 0.100)
    f22 = ph.building.orthotropic_plate_resonance(
        2,
        2,
        length_x=1.0,
        length_z=1.0,
        mass_per_area=mass,
        bending_stiffness_x=b_x,
        bending_stiffness_z=b_z,
        bending_stiffness_xz=b_xz,
    )
    # Printed "102 Hz" for the corrugated plate: half its last digit.
    return numeric(102.0, f22, 0.5, unit="Hz", places=2)


#: The air Bies works in for the Heckl branches: the density that puts the
#: characteristic impedance at the 414 N s/m3 those equations are written with,
#: at the 343 m/s of the same appendix. Built here rather than imported, so the
#: row stays an oracle independent of the library's own air.
_BIES_414_AIR = ph.fluids.Fluid(
    temperature_c=20.0,
    static_pressure_pa=101_325.0,
    composition={},
    model="Bies 5e Appendix D, the air giving rho c = 414 N s/m3",
    validity="",
    properties={"speed_of_sound": 343.0, "density": 414.0 / 343.0},
)


@register(
    _PANEL,
    "Bies 5e Eq. (7.59) / Vigran Eq. (6.112)",
    "Heckl coincidence-branch constant, dB (rho c = 414)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_heckl_coincidence_constant() -> Outcome:
    f, mass, fc1, fc2 = 800.0, 7.5, 400.0, 4000.0
    tl = float(
        ph.building.orthotropic_transmission_loss(
            [f],
            mass,
            critical_frequency_lower=fc1,
            critical_frequency_upper=fc2,
            method="heckl",
            fluid=_BIES_414_AIR,
        ).transmission_loss[0]
    )
    constant = (
        tl
        - 20.0 * math.log10(f)
        - 10.0 * math.log10(mass)
        + 10.0 * math.log10(fc1)
        + 20.0 * math.log10(math.log(4.0 * f / fc1))
    )
    return numeric(-13.2, constant, 0.05, unit="dB", places=4)


@register(
    _PANEL,
    "Bies 5e Eq. (7.60) / Vigran Eq. (6.112)",
    "Heckl recovery-branch constant, dB (rho c = 414)",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_heckl_recovery_constant() -> Outcome:
    f, mass, fc1, fc2 = 12500.0, 7.5, 400.0, 4000.0
    tl = float(
        ph.building.orthotropic_transmission_loss(
            [f],
            mass,
            critical_frequency_lower=fc1,
            critical_frequency_upper=fc2,
            method="heckl",
            fluid=_BIES_414_AIR,
        ).transmission_loss[0]
    )
    constant = (
        tl
        - 20.0 * math.log10(f)
        - 10.0 * math.log10(mass)
        + 5.0 * math.log10(fc1)
        + 5.0 * math.log10(fc2)
    )
    return numeric(-23.0, constant, 0.5, unit="dB", places=4)


@register(
    _PANEL,
    "Vigran Eq. (6.111) / Bies Eq. (7.38)",
    "Orthotropic diffuse integral below fc1 vs its exact mass-law form",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the stiffness the mass-law form neglects, at most 2 (f/fc1)^2 of tau, "
        "and quad's default absolute targets of 1.49e-8 on the two nested "
        "integrals, carried to decibels"
    ),
    bound_es=(
        "la rigidez que desprecia la forma de la ley de masa, a lo sumo "
        "2 (f/fc1)^2 de tau, y los objetivos absolutos por defecto de quad, "
        "1.49e-8, sobre las dos integrales anidadas, llevados a decibelios"
    ),
)
def _chk_orthotropic_mass_law_integral() -> Outcome:
    mass, f, angle = 7.5, 50.0, 78.0
    tl = float(
        ph.building.orthotropic_transmission_loss(
            [f],
            mass,
            critical_frequency_lower=4.0e5,
            critical_frequency_upper=4.0e6,
            limiting_angle_deg=angle,
        ).transmission_loss[0]
    )
    q = 2.0 * math.pi * f * mass / (2.0 * 1.205 * 343.0)
    u = math.sin(math.radians(angle)) ** 2
    tau = math.log((1.0 + q**2) / (1.0 + q**2 * (1.0 - u))) / q**2
    # The wall impedance keeps 1 - (f/fc)^2 x^2 of its mass term, which moves
    # tau by at most 2 (f/fc1)^2 of itself. The library integrates the inner
    # angle for every azimuth and then the azimuth, each to quad's default
    # absolute target of 1.49e-8, so tau = (2/pi) times the outer integral is
    # good to 1.49e-8 (1 + 2/pi).
    stiffness = 2.0 * (f / 4.0e5) ** 2
    quadrature = 1.49e-8 * (1.0 + 2.0 / math.pi) / tau
    return bounded(
        -10.0 * math.log10(tau),
        tl,
        bound=10.0 / math.log(10.0) * (stiffness + quadrature),
        unit="dB",
        places=6,
    )


@register(
    _PANEL,
    "Hopkins Table A2, printed p. 608",
    "h.fc products of 25 building-material rows, worst deviation",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_hopkins_table_a2_products() -> Outcome:
    rho, nu, h = 2500.0, 0.24, 0.01
    printed = np.array([p for _, p in ref.HOPKINS_TABLE_A2_H_FC])
    computed = np.array(
        [
            h
            * ph.vibration.coincidence_frequency(
                rho * h,
                ph.vibration.plate_bending_stiffness(
                    rho * c_l**2 * (1.0 - nu**2), h, nu
                ),
            )
            for c_l, _ in ref.HOPKINS_TABLE_A2_H_FC
        ]
    )
    i = int(np.argmax(np.abs(computed - printed)))
    return numeric(printed[i], computed[i], 0.05, unit="m.Hz", places=5)


@register(
    _PANEL,
    "Hopkins Eq. 4.99/4.101 (Gomperts slit)",
    "Transmission maximum at first resonance",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the bounded minimiser's stopping rule on both sides, within "
        "2 (sqrt(eps) |f| + xatol/3) of each maximum, xatol = 1e-7 Hz"
    ),
    bound_es=(
        "la regla de parada del minimizador acotado en los dos lados, a menos "
        "de 2 (sqrt(eps) |f| + xatol/3) de cada máximo, xatol = 1e-7 Hz"
    ),
)
def _chk_slit_resonance() -> Outcome:
    from scipy.optimize import minimize_scalar

    fr = float(ph.building.slit_resonance_frequencies(0.1, 0.005, n_orders=1)[0])
    w, d, c0 = 0.005, 0.1, 343.0

    def eq_4_99(f: float) -> float:  # Hopkins Eq. 4.99/4.100, m = 4, n = 1
        kk = 2.0 * math.pi * f / c0 * w
        e = (math.log(8.0 / kk) - 0.57722) / math.pi
        x = d / w
        den = 2.0 * (
            math.sin(kk * x + 2 * kk * e) ** 2 / math.cos(kk * e) ** 2
            + kk**2 / 2.0 * (1.0 + math.cos(kk * x) * math.cos(kk * x + 2 * kk * e))
        )
        return 4.0 * kk * math.cos(kk * e) ** 2 / den

    def lib(f: float) -> float:
        return float(
            ph.building.slit_transmission_coefficient(
                [f], w, d, field="normal"
            ).transmission_coefficient[0]
        )

    opts = {"xatol": 1e-7}
    expected = minimize_scalar(
        lambda f: -eq_4_99(f), bounds=(fr - 50, fr + 50), method="bounded", options=opts
    ).x
    peak = minimize_scalar(
        lambda f: -lib(f), bounds=(fr - 50, fr + 50), method="bounded", options=opts
    ).x
    # The bounded minimiser stops once its bracket lies within
    # 2 (sqrt(2.2e-16) |f| + xatol/3) of its best point, and each side stops
    # on its own.
    stop = 2.0 * (math.sqrt(2.2e-16) * abs(expected) + opts["xatol"] / 3.0)
    return bounded(expected, peak, bound=2.0 * stop, unit="Hz", places=6)
