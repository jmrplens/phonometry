#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Underwater acoustics: quantities, propagation and the numerical solvers.

The ISO 18405 terminology quantities and the radiated-noise measurement
standards ISO 17208-1/-2 and ISO 18406, then the propagation that carries
them: sound speed in sea water (UNESCO/Chen-Millero, Del Grosso, Mackenzie,
Medwin), absorption (Thorp, Francois-Garrison, Ainslie-McColm), spreading laws
and the Weston flux-theory regimes, ambient noise (Wenz, Mellen), the
JOMOPANS-ECHO ship source level and the NMFS/Southall marine-mammal auditory
weighting.

The numerical solvers close it: normal modes, ray tracing and the parabolic
equation, from Jensen et al. Their oracles are analytic - the ideal waveguide,
an image-source sum, a linear-gradient ray family, free field - because a
solver checked against another solver is only checked against a shared
mistake.
"""

from __future__ import annotations

import math

import numpy as np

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

_UNDERWATER = "Underwater acoustics (ISO 18405/17208/18406)"


@register(
    _UNDERWATER,
    "ISO 18405:2017 / ISO 18406 Formula 7",
    "Sound pressure level of a synthetic tone, dB re 1 µPa",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_spl() -> Outcome:
    fs = 48000
    t = np.arange(fs) / fs
    amp = 2.0  # Pa
    x = amp * np.sin(2.0 * np.pi * 500.0 * t)
    expected = 20.0 * math.log10((amp / math.sqrt(2.0)) / 1e-6)
    return exact(expected, ph.underwater.sound_pressure_level(x), places=4)


@register(
    _UNDERWATER,
    "ISO 18405:2017 / ISO 18406 Formulae 3-4",
    "Sound exposure level of a 2 s tone, dB re 1 µPa²·s",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_sel() -> Outcome:
    fs = 48000
    t = np.arange(2 * fs) / fs
    amp = 1.0
    x = amp * np.sin(2.0 * np.pi * 500.0 * t)
    spl = 20.0 * math.log10((amp / math.sqrt(2.0)) / 1e-6)
    expected = spl + 10.0 * math.log10(2.0)
    return exact(expected, ph.underwater.sound_exposure_level(x, fs), places=4)


@register(
    _UNDERWATER,
    "ISO 18406:2017 (6.4.2.1.3)",
    "Peak sound pressure level of a known waveform, dB re 1 µPa",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_peak() -> Outcome:
    fs = 48000
    t = np.arange(fs) / fs
    amp = 3.0
    x = amp * np.sin(2.0 * np.pi * 500.0 * t)
    expected = 20.0 * math.log10(amp / 1e-6)
    return exact(expected, ph.underwater.peak_sound_pressure_level(x), places=4)


@register(
    _UNDERWATER,
    "ISO 17208-1:2016",
    "Radiated noise level from RMS pressure and distance, dB re 1 µPa·m",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_rnl() -> Outcome:
    expected = 20.0 * math.log10(2.0) + 40.0  # p = 2 µPa, r = 100 m
    return exact(expected, ph.underwater.radiated_noise_level(2e-6, 100.0), places=4)


@register(
    _UNDERWATER,
    "ISO 17208-2:2019 (Formula 3)",
    "Lloyd's-mirror surface correction ΔL at a known k·d_s",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_delta_l() -> Outcome:
    draught, c, f = 10.0, 1500.0, 200.0
    ds = 0.7 * draught
    u = 2.0 * math.pi * f / c * ds
    expected = -10.0 * math.log10((2 * u**4 + 14 * u**2) / (14 + 2 * u**2 + u**4))
    res = ph.underwater.monopole_source_level(
        120.0, frequency=f, draft_m=draught, speed_of_sound=c
    )
    # The closed form of the surface correction, exact to machine rounding.
    return exact(expected, float(res.surface_correction[0]), places=4)


@register(
    _UNDERWATER,
    "ISO 18406:2017 (Formulae 8-9)",
    "Cumulative SEL of N identical strikes = SEL_ss + 10·lg(N)",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_cumulative_sel() -> Outcome:
    return exact(
        180.0 + 10.0 * math.log10(50),
        ph.underwater.cumulative_sel_identical(180.0, 50),
        places=4,
    )


# ===========================================================================
# Underwater sound propagation (propagation loss, closed-form)
# ===========================================================================
_UW_PROP = "Underwater sound propagation (propagation loss)"


@register(
    _UW_PROP,
    "Mackenzie (1981) nine-term equation",
    "Speed of sound at 25 °C, 35 ‰, 1000 m (canonical check value), m/s",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwp_mackenzie() -> Outcome:
    return numeric(
        1550.744,
        ph.fluids.sea_water_sound_speed(25.0, 35.0, 1000.0, model="mackenzie"),
        5e-4,
        unit="m/s",
        places=3,
    )


@register(
    _UW_PROP,
    "UNESCO/Chen-Millero vs Mackenzie",
    "Sound-speed agreement at 10 °C, 35 ‰, 1000 m (cross-model), m/s",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwp_unesco() -> Outcome:
    from phonometry.fluids.water import _unesco

    return numeric(
        1506.348, float(_unesco(10.0, 35.0, 100.0)), 5e-4, unit="m/s", places=4
    )


@register(
    _UW_PROP,
    "Del Grosso (1974) vs Mackenzie",
    "Sound-speed agreement at 10 °C, 35 ‰, 1000 m (cross-model), m/s",
    basis=Basis.CLAUSE,
    clause="Mackenzie (1981) standard error 0.070 m/s",
)
def _chk_uwp_del_grosso() -> Outcome:
    # Two empirical equations, so their difference is the models', not a
    # numerical error. Mackenzie fitted his nine terms to the Del Grosso and
    # Mader (1972) equation, the forerunner of Del Grosso's, as truth, with a
    # standard error of estimate of 0.070 m/s (J. Acoust. Soc. Am. 70(3),
    # 1981, p. 808): the limit of their agreement.
    expected = ph.fluids.sea_water_sound_speed(10.0, 35.0, 1000.0, model="mackenzie")
    got = ph.fluids.sea_water_sound_speed(10.0, 35.0, 1000.0, model="del_grosso")
    return numeric(expected, got, 0.07, unit="m/s", places=3)


@register(
    _UW_PROP,
    "Spherical spreading 20·lg(R)",
    "Geometrical spreading loss at R = 1000 m, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_spreading() -> Outcome:
    return exact(
        20.0 * math.log10(1000.0),
        float(ph.underwater.spreading_loss([1000.0], law="spherical")[0]),
        unit="dB",
        places=4,
    )


@register(
    _UW_PROP,
    "Thorp (1967) absorption",
    "Volume absorption α at 10 kHz (cold deep water), dB/km",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_thorp() -> Outcome:
    f = 10.0  # kHz
    expected = 1.0936 * (0.1 * f**2 / (1 + f**2) + 40 * f**2 / (4100 + f**2))
    got = float(ph.underwater.seawater_absorption(10_000.0, model="thorp"))
    return exact(expected, got, unit="dB/km", places=4)


@register(
    _UW_PROP,
    "Ainslie-McColm (1998) vs Francois-Garrison (1982)",
    "Absorption agreement at 10 kHz, 10 °C, 35 ‰, 0 m, pH 8, dB/km",
    basis=Basis.CLAUSE,
    clause="Ainslie-McColm (1998), its stated agreement with Francois-Garrison",
)
def _chk_uwp_absorption_agreement() -> Outcome:
    kw = {"temperature_c": 10.0, "salinity": 35.0, "depth": 0.0, "ph": 8.0}
    fg = float(
        ph.underwater.seawater_absorption(10_000.0, model="francois-garrison", **kw)
    )
    am = float(
        ph.underwater.seawater_absorption(10_000.0, model="ainslie-mccolm", **kw)
    )
    return numeric(fg, am, 0.1 * fg, unit="dB/km", places=4)


@register(
    _UW_PROP,
    "Francois-Garrison (1982) Part II Table IV",
    "Absorption α at 100 kHz, 10 °C, 35 ‰, 0 m, pH 8 (printed value), dB/km",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwp_fg_printed_table() -> Outcome:
    # Oracle: the printed absorption table of the source paper (J. Acoust.
    # Soc. Am. 72(6), 1982); tolerance is half a unit of the last printed
    # digit, i.e. the print's own rounding.
    kw = {"temperature_c": 10.0, "salinity": 35.0, "depth": 0.0, "ph": 8.0}
    got = float(
        ph.underwater.seawater_absorption(100_000.0, model="francois-garrison", **kw)
    )
    return numeric(33.6, got, 0.05, unit="dB/km", places=3)


@register(
    _UW_PROP,
    "Del Grosso refit (Wong-Zhu 1995 Table IV)",
    "c(t90 = 20 °C, S = 35, P = 500 bar) vs the printed check table, m/s",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwp_del_grosso_printed_check() -> Outcome:
    # Oracle: the printed ITS-90 check table of the refit the module
    # implements (J. Acoust. Soc. Am. 97(3), 1995); the table lists pressure
    # in bars, Del Grosso's polynomial takes kg/cm² (1 bar = 1.019716 kg/cm²).
    from phonometry.fluids.water import _del_grosso

    got = float(_del_grosso(20.0, 35.0, 500.0 * 1.019716))
    return numeric(1603.679, got, 5e-4, unit="m/s", places=4)


@register(
    _UW_PROP,
    "Wales-Heitmeyer (2002) ensemble spectrum",
    "Merchant-ship source PSD at 100 Hz (printed equation), dB re 1 µPa²/Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_wales_heitmeyer() -> Outcome:
    # Oracle: the mean-spectrum closed form printed in J. Acoust. Soc. Am.
    # 111(3), 2002, hand-evaluated at 100 Hz.
    s = ph.underwater.ship_source_spectrum(model="wales-heitmeyer", frequencies=[100.0])
    f = 100.0
    closed = (
        230.0
        - 10.0 * math.log10(f**3.594)
        + 10.0 * math.log10((1.0 + (f / 340.0) ** 2) ** 0.917)
    )
    return exact(closed, float(s.source_psd[0]), unit="dB", places=4)


@register(
    _UW_PROP,
    "Passive sonar equation (Urick/Etter)",
    "Figure of merit SL − (NL − DI) − DT, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_sonar() -> Outcome:
    res = ph.underwater.passive_sonar_equation(
        140.0, 80.0, 60.0, directivity_index=10.0, detection_threshold=5.0
    )
    return exact(85.0, res.figure_of_merit, unit="dB", places=4)


@register(
    _UW_PROP,
    "Seabed reflection (Rayleigh, normal incidence)",
    "Bottom loss at 90° grazing, sand ρ=1900 c=1650 over water, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_seabed() -> Outcome:
    # Normal-incidence oracle: R = (Z2 − Z1)/(Z2 + Z1), BL = −20·lg|R|.
    z1, z2 = 1000.0 * 1500.0, 1900.0 * 1650.0
    expected = -20.0 * math.log10(abs((z2 - z1) / (z2 + z1)))
    res = ph.underwater.bottom_reflection_loss(
        90.0, rho1=1000.0, c1=1500.0, rho2=1900.0, c2=1650.0
    )
    return exact(expected, float(res.reflection_loss[0]), unit="dB", places=4)


@register(
    _UW_PROP,
    "Wenz wind noise (rule of fives)",
    "Wind spectrum level at 1 kHz, 5 kt (canonical anchor), dB re 1 µPa²/Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_wind_noise() -> Outcome:
    # Wenz/Knudsen "25 dB (5 x 5)" is re 0.0002 dyn/cm2 = 20 uPa; re 1 uPa
    # (ISO 18405) the anchor is 25 + 20*lg(20) = 51.0206 dB (matches the
    # published Wenz chart: ~50 dB at 1 kHz for 4-6 kt).
    got = float(ph.underwater.wind_noise_spectrum(1000.0, 5.0))
    return exact(25.0 + 20.0 * math.log10(20.0), got, unit="dB", places=4)


@register(
    _UW_PROP,
    "Mellen thermal noise",
    "Thermal spectrum level at 50 kHz, 16.85 °C (physical), dB re 1 µPa²/Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_thermal_noise() -> Outcome:
    f, t, rho, c = 5.0e4, 16.85, 1025.0, 1500.0
    p2 = 4.0 * math.pi * 1.380649e-23 * (t + 273.15) * rho * f**2 / c
    expected = 10.0 * math.log10(p2 / (1e-6) ** 2)
    got = float(
        ph.underwater.thermal_noise_spectrum(
            f, temperature_c=t, density=rho, speed_of_sound=c
        )
    )
    return exact(expected, got, unit="dB", places=4)


@register(
    _UW_PROP,
    "JOMOPANS-ECHO ship source level",
    "Bulker V=13.5 kt L=211 m band level at 1 kHz (File S1 oracle), dB re 1 µPa m",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwp_ship_traffic() -> Outcome:
    # Oracle: authors' Excel reference calculator (File S1), decidecade band.
    s = ph.underwater.ship_source_spectrum(
        13.5, length_m=211.0, vessel_class="bulker", model="jomopans-echo"
    )
    idx = int(
        min(range(len(s.frequencies)), key=lambda i: abs(s.frequencies[i] - 1000.0))
    )
    return exact(161.39371035134158, float(s.band_level[idx]), unit="dB", places=4)


# ===========================================================================
# Underwater numerical propagation (Jensen et al., modes / rays / PE)
# ===========================================================================
@register(
    _UW_PROP,
    "UNESCO sound speed (EOS-80 canonical value)",
    "SVEL(S = 40, T68 = 40 °C, P = 1000 bar) vs Fofonoff & Millard 1983, m/s",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwp_unesco_canonical() -> Outcome:
    # Published canonical check of the UNESCO algorithm; the module implements
    # the Wong-Zhu ITS-90 refit, so T90 = T68/1.00024 and the tolerance covers
    # the published refit residual.
    from phonometry.fluids.water import _unesco

    got = float(_unesco(40.0, 40.0, 1000.0))
    return numeric(1732.017, got, 5e-4, unit="m/s", places=4)


@register(
    _UW_PROP,
    "Medwin (1975) sound speed (Ainslie Eqs. 1.2-1.4)",
    "∂c/∂T at 10 °C, neglecting the bracketed terms, m/s per °C",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the central difference of step h = 1e-5, h^2 |c'''|/6, and machine "
        "rounding of the two speeds carried over 2h"
    ),
    bound_es=(
        "la diferencia central de paso h = 1e-5, h^2 |c'''|/6, y el redondeo de "
        "máquina de las dos velocidades llevado a 2h"
    ),
)
def _chk_uwp_medwin_derivative() -> Outcome:
    # Oracle: Ainslie prints "∂c/∂T ≈ 4.6 − 0.110·T", i.e. 3.5 m/s per °C at
    # 10 °C (printed p. 20). The cubic term sits inside the brackets the
    # published derivative excludes, so it is removed before comparing.
    from phonometry.fluids.water import sea_water_sound_speed

    h = 1e-5
    grad = (
        sea_water_sound_speed(10.0 + h, 35.0, 0.0, model="medwin")
        - sea_water_sound_speed(10.0 - h, 35.0, 0.0, model="medwin")
    ) / (2.0 * h)
    # h^2 |c'''|/6 is 2.9e-14 here. Each speed is a direct evaluation, exact
    # to machine rounding of its 1490 m/s, and the two roundings carried over
    # 2h are the rest of the bound, 1.1e-6.
    speed = sea_water_sound_speed(10.0, 35.0, 0.0, model="medwin")
    bound = h**2 * 6.0 * 2.9e-4 / 6.0 + 2.0 * machine_rounding(speed) / (2.0 * h)
    return bounded(
        3.5, grad - 3.0 * 2.9e-4 * 100.0, bound=bound, unit="m/s per °C", places=4
    )


_UW_WESTON = "Underwater propagation regimes (Weston flux theory)"


@register(
    _UW_WESTON,
    "Ainslie (2010) Table 9.1, medium sand",
    "Reflection loss gradient η from Equation (9.51), Np/rad",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uww_eta_sand() -> Outcome:
    # Oracle: the printed value 0.28 Np/rad of Table 9.1 (printed p. 454).
    return numeric(
        0.28,
        float(ph.underwater.reflection_loss_gradient("sand")),
        5e-3,
        unit="Np/rad",
        places=4,
    )


@register(
    _UW_WESTON,
    "Ainslie (2010) Table 9.1, mud",
    "Reflection loss gradient η from Equation (9.53) at 1 Hz, Np/rad",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uww_eta_mud() -> Outcome:
    # Oracle: Table 9.1 prints η_mud = 0.021·f̂ Np/rad.
    got = float(ph.underwater.reflection_loss_gradient("mud", frequency_hz=1.0))
    return numeric(0.021, got, 5e-4, unit="Np/rad", places=5)


@register(
    _UW_WESTON,
    "Normal modes vs ideal waveguide",
    "Range-averaged PL in an ideal 100 m waveguide at 100 Hz, 20-30 km, against "
    "the sum of its 13 modes, dB",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the grid convergence index of the library's modes between 2000 and "
        "8000 depth points (Fs = 3, order 2)"
    ),
    bound_es=(
        "el índice de convergencia de malla de los modos de la biblioteca entre "
        "2000 y 8000 puntos en profundidad (Fs = 3, orden 2)"
    ),
)
def _chk_uww_flux_vs_modes() -> Outcome:
    """The range-averaged field of the library's normal modes against the sum
    of the 13 modes of an ideal waveguide written out, gamma_n = n pi/D, both
    averaged over the same ranges and receiver depths. The tolerance is the
    grid convergence index of the library's modes between 2000 and 8000
    depth points (Fs = 3, order 2), 1.8e-4 dB.
    """
    ranges = np.linspace(20_000.0, 30_000.0, 1001)
    depths = np.linspace(10.0, 90.0, 9)
    energies = [
        np.mean(
            10.0
            ** (
                -ph.underwater.normal_modes(
                    100.0,
                    [0.0, 100.0],
                    [1500.0, 1500.0],
                    source_depth=41.0,
                    receiver_depth=float(zr),
                    ranges_m=ranges,
                    n_depth_points=8000,
                ).propagation_loss
                / 10.0
            )
        )
        for zr in depths
    ]
    numeric_pl = -10.0 * math.log10(float(np.mean(energies)))
    k = 2.0 * math.pi * 100.0 / 1500.0
    gam = np.arange(1, 14) * math.pi / 100.0
    kr = np.sqrt(k * k - gam * gam)
    ana = []
    for zr in depths:
        p = 0.25j * np.sum(
            ((2.0 / 100.0) * np.sin(gam * 41.0) * np.sin(gam * zr))[:, None]
            * np.sqrt(2.0 / (math.pi * kr[:, None] * ranges[None, :]))
            * np.exp(1j * (kr[:, None] * ranges[None, :] - math.pi / 4.0)),
            axis=0,
        )
        ana.append(np.mean(np.abs(4.0 * math.pi * p) ** 2))
    expected = -10.0 * math.log10(float(np.mean(ana)))
    return bounded(expected, numeric_pl, bound=1.8e-4, unit="dB", places=5)


_UW_FAUNA = "Marine-mammal auditory weighting (NMFS / Southall)"


@register(
    _UW_FAUNA,
    "NMFS (2018) Appendix D worked example",
    "Weighting factor adjustment W(1 kHz) for high-frequency cetaceans, dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwf_appendix_d() -> Outcome:
    # Oracle: the published worked example (printed p. 130) lists W(1 kHz) for
    # the five hearing groups; the HF value is -37.55 dB.
    got = float(
        ph.underwater.auditory_weighting(1000.0, "HF", guidance="nmfs-2018").weighting[
            0
        ]
    )
    return numeric(-37.55, got, 0.005, unit="dB", places=4)


@register(
    _UW_FAUNA,
    "NMFS (2024) v3.0 Table 5, otariid C",
    "C recomputed as the peak of W(f) for the OW row (printed 1.37, corrected 1.36), dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwf_otariid_c() -> Outcome:
    # NMFS's own footnote states the printed 1.37 should read 1.36; recomputing
    # C = -max W(f) from the same row's a/b/f1/f2 gives 1.3643 dB.

    params = ph.underwater.weighting_parameters("OW", guidance="nmfs-2024")
    freqs = np.logspace(0.0, 6.0, 400_001)
    shape = (
        ph.underwater.auditory_weighting(freqs, "OW", guidance="nmfs-2024").weighting
        - params.c_db
    )
    return numeric(1.36, -float(np.max(shape)), 0.005, unit="dB", places=4)


@register(
    _UW_FAUNA,
    "Ainslie (2010) Equation (11.159), orca audiogram",
    "Hearing threshold at 50 kHz (third branch), dB re 1 µPa",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_uwf_orca() -> Outcome:
    # Oracle: "The threshold ... at the pulse center frequency (50 kHz) is
    # 51.2 dB re µPa²" (printed p. 619); the second branch would give 50.5 dB.
    return numeric(
        51.2,
        float(ph.underwater.orca_audiogram(50e3).threshold[0]),
        0.05,
        unit="dB",
        places=3,
    )


@register(
    _UW_FAUNA,
    "Ainslie (2010) §11.4.6, orca versus salmon",
    "Noise-limited figure of merit (SL + TS − NL + AG − DT)/2, dB re m²",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwf_orca_fom() -> Outcome:
    # Oracle: Table 11.7 (printed p. 624) prints FOM_NL = 51.0 dB re m².
    res = ph.underwater.active_sonar_equation(
        198.2,
        [0.0],
        -29.0,
        75.0,
        directivity_index=16.5,
        detection_threshold=8.7,
    )
    return exact(51.0, res.figure_of_merit, unit="dB", places=3)


_UW_NUM = "Underwater numerical propagation (modes / rays / PE)"


@register(
    _UW_NUM,
    "Normal modes vs ideal waveguide",
    "Fundamental horizontal wavenumber kr1 at 20 Hz, 100 m (analytic), rad/m",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the three-point depth grid, (pi/D)^4 h^2/(24 kr1), and the eigensolver's "
        "rounding of the operator"
    ),
    bound_es=(
        "la malla de tres puntos en profundidad, (pi/D)^4 h^2/(24 kr1), y el "
        "redondeo del operador en el cálculo de autovalores"
    ),
)
def _chk_uwn_modes() -> Outcome:
    d, c, f = 100.0, 1500.0, 20.0
    k = 2.0 * math.pi * f / c
    kr1 = math.sqrt(k**2 - (math.pi / d) ** 2)
    res = ph.underwater.normal_modes(
        f,
        [0.0, d],
        [c, c],
        source_depth=36.0,
        receiver_depth=46.0,
        bottom="pressure-release",
        n_depth_points=800,
    )
    # 800 points from the surface to the bottom: 799 steps. The three-point
    # depth operator has the eigenvalue (2/h)^2 sin^2(gamma h/2) for the
    # gamma = pi/D of the continuum, short of gamma^2 by at most
    # gamma^4 h^2/12, so kr moves up by at most gamma^4 h^2/(24 kr1). The
    # tridiagonal eigensolver adds machine rounding of the operator's norm,
    # 4/h^2 + k^2, carried to kr through 1/(2 kr1).
    h = d / 799
    grid = (math.pi / d) ** 4 * h**2 / (24.0 * kr1)
    solver = machine_rounding(4.0 / h**2 + k**2) / (2.0 * kr1)
    return bounded(
        kr1, float(res.wavenumbers[0]), bound=grid + solver, unit="rad/m", places=12
    )


@register(
    _UW_NUM,
    "Normal modes vs image-source oracle",
    "Absolute PL at 1 km in the ideal waveguide (converged image sum), dB",
    basis=Basis.REFERENCE_IMPLEMENTATION,
    clause="a converged image-source sum, at the truncation of the mode sum",
)
def _chk_uwn_modes_absolute() -> Outcome:
    # Independent absolute anchor (does not share the Eq. 5.14 prefactor with
    # the implementation): converged image-source sum for D = 100 m, f = 20 Hz,
    # zs = 36 m, zr = 46 m gives PL(1 km) = 48.238 dB.
    res = ph.underwater.normal_modes(
        20.0,
        [0.0, 100.0],
        [1500.0, 1500.0],
        source_depth=36.0,
        receiver_depth=46.0,
        ranges_m=[1000.0],
        n_depth_points=3000,
    )
    return numeric(
        48.23795161673771, float(res.propagation_loss[0]), 0.002, unit="dB", places=5
    )


@register(
    _UW_NUM,
    "Ray tracing vs linear gradient",
    "Turning depth of a 10° ray, c = 1500 + 0.05z (circular arc), m",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the ray sampled every dr, its apex within dr/2 of a sample: the "
        "sagitta (dr/2)^2/(2R) of the circular arc"
    ),
    bound_es=(
        "el rayo muestreado cada dr, con el vértice a menos de dr/2 de una "
        "muestra: la sagita (dr/2)^2/(2R) del arco de circunferencia"
    ),
)
def _chk_uwn_rays() -> Outcome:
    c0, g = 1500.0, 0.05
    xi = math.cos(math.radians(10.0)) / c0
    z_turn = (1.0 / xi - c0) / g
    res = ph.underwater.ray_trace(
        [0.0, 2000.0],
        [c0, c0 + g * 2000.0],
        source_depth=0.0,
        launch_angles_deg=[10.0],
        max_range=10_500.0,
        n_steps=20_000,
    )
    radius = 1.0 / (xi * g)
    tol = (10_500.0 / 20_000 / 2.0) ** 2 / (2.0 * radius)
    return bounded(z_turn, float(res.depths[0].max()), bound=tol, unit="m", places=8)


@register(
    _UW_NUM,
    "Ray travel time vs iso-gradient closed form",
    "Travel time of a 10° ray at 10 km, c = 1500 + 0.05z (Medwin & Clay Eq. 3.3.20), s",
    basis=Basis.CLOSED_FORM,
)
def _chk_uwn_ray_time() -> Outcome:
    # Oracle: Medwin & Clay, Fundamentals of Acoustical Oceanography (1998),
    # Eq. (3.3.20) p. 88, which in this library's horizontal-angle convention
    # reads t = (1/g) ln[(c2/c1)(1 + sin th1)/(1 + sin th2)], with the ray angle
    # at range r from their companion Eq. (3.3.21), sin th2 = sin th1 - xi g r.
    c0, g, th = 1500.0, 0.05, math.radians(10.0)
    xi = math.cos(th) / c0
    sin_th2 = math.sin(th) - xi * g * 10_000.0
    c2 = math.sqrt(1.0 - sin_th2**2) / xi
    t = math.log((c2 / c0) * (1.0 + math.sin(th)) / (1.0 + sin_th2)) / g
    res = ph.underwater.ray_trace(
        [0.0, 2000.0],
        [c0, c0 + g * 2000.0],
        source_depth=0.0,
        launch_angles_deg=[10.0],
        max_range=10_000.0,
        n_steps=20_001,
    )
    return exact(t, float(res.travel_times[0, -1]), unit="s", places=6)


@register(
    _UW_NUM,
    "Parabolic equation vs free field",
    "PE propagation loss at 2 km, homogeneous medium (spherical spreading), dB",
    basis=Basis.CLOSED_FORM,
    bound=(
        "the grid convergence index of the parabolic equation's 8193-point "
        "depth grid against 16385 points (Fs = 3, order 2)"
    ),
    bound_es=(
        "el índice de convergencia de malla de la malla en profundidad de 8193 "
        "puntos de la ecuación parabólica frente a 16385 puntos (Fs = 3, orden 2)"
    ),
)
def _chk_uwn_pe() -> Outcome:
    """Spherical spreading on the axis of the source, at the depth of a node.

    8193 depth points put a node at the source depth, so the field is read on
    its axis. What the PE leaves there does not depend on the grid: its field
    goes as the Hankel function of the cylindrical spreading it is built on,
    whose far-field form departs from 20 lg r by 20 lg(e)/(4 k^2 r^2),
    1.2376e-5 dB at 2 km and 50 Hz, the residue measured to four figures at
    500 m and 1000 m as well. The row expects 20 lg r with that departure,
    and holds it to the depth grid: 8193 points read 1.40e-9 dB from 16385,
    whose own residue is 3.3e-11 dB, and the grid convergence index of the
    coarser grid, Fs |e| r^p/(r^p - 1) with Fs = 3, r = 2 and p = 2, is
    5.6e-9 dB. The grid converges faster than second order (4097 points read
    2.3e-3 dB), so the index overstates the error rather than understating it.
    """
    frequency, distance, sound_speed = 50.0, 2000.0, 1500.0
    res = ph.underwater.parabolic_equation(
        frequency,
        [0.0, 20_000.0],
        [sound_speed, sound_speed],
        source_depth=10_000.0,
        max_range=3000.0,
        range_step=2.0,
        n_depth_points=8193,
    )
    zi = int(np.argmin(np.abs(res.depths - 10_000.0)))
    ri = int(np.argmin(np.abs(res.ranges - distance)))
    r = math.hypot(float(res.ranges[ri]), float(res.depths[zi]) - 10_000.0)
    k = 2.0 * math.pi * frequency / sound_speed
    far_field = 20.0 * math.log10(math.e) / (4.0 * k**2 * r**2)
    refined = 1.40e-9
    gci = 3.0 * refined * 2.0**2 / (2.0**2 - 1.0)
    return bounded(
        20.0 * math.log10(r) + far_field,
        float(res.propagation_loss[zi][ri]),
        bound=gci,
        unit="dB",
        places=3,
        expected_label=(
            f"20 lg r + 20 lg(e)/(4 k^2 r^2) = {20.0 * math.log10(r):.6f} + "
            f"{far_field:.4e} dB"
        ),
    )


# ---------------------------------------------------------------------------
# Sonar processing gain and detection threshold (Ainslie 2010).
#
# The oracles are the limits the book states in closed form, which are exact
# rather than fitted: Section 6.1.2.1 gives the directivity index as
# 10 log10(2L/lambda) at high frequency away from endfire and 10 log10(4L/lambda)
# near endfire, and Equation (11.22) gives the detection threshold in closed
# form from the false-alarm probability.
# ---------------------------------------------------------------------------
_UW_SONAR = "Sonar processing gain and detection (Ainslie 2010)"


def _long_array_di(x: float) -> tuple[float, float]:
    """The long-array expansion of DI = 10 lg(x/Phi(x)) and the bound of its rest.

    Phi(x), the integral of sin^2 u/u^2 from 0 to x, is pi/2 less the tail
    from x on, which integrating by parts three times writes as 1/(2x) +
    sin(2x)/(4x^2) - cos(2x)/(4x^3), with a rest no larger than 3/(4x^4). The
    first two terms are the limit 10 lg(2x/pi) and the correction
    -10 lg(1 - 1/(pi x)) the book gives; the next two are kept here, so the
    rest is what the row is held to, carried to decibels.
    """
    phi = (
        math.pi / 2.0
        - 1.0 / (2.0 * x)
        - math.sin(2.0 * x) / (4.0 * x**2)
        + math.cos(2.0 * x) / (4.0 * x**3)
    )
    rest = 3.0 / (4.0 * x**4)
    return 10.0 * math.log10(x / phi), 10.0 / math.log(10.0) * rest / (phi - rest)


@register(
    _UW_SONAR,
    "Ainslie (2010) Sect. 6.1.2.1, printed folio 267",
    "Line-array DI at broadside, high-frequency limit 10 log10(2L/lambda), dB",
    basis=Basis.CLOSED_FORM,
    bound="the rest of the long-array expansion after its terms in 1/x^3, 3/(4x^4)",
    bound_es="el resto del desarrollo de la agrupación larga tras sus términos en 1/x^3, 3/(4x^4)",
)
def _chk_uw_di_broadside() -> Outcome:
    # x = pi L/lambda, so 10 lg(2x/pi) is 10 lg(2L/lambda).
    length, wavelength = 100.0, 1.0
    expected, rest = _long_array_di(math.pi * length / wavelength)
    return bounded(
        expected,
        ph.underwater.array_directivity_index(length, wavelength),
        bound=rest,
        unit="dB",
        places=3,
    )


@register(
    _UW_SONAR,
    "Ainslie (2010) Sect. 6.1.2.1, printed folio 267",
    "Line-array DI at endfire, where the footprint halves: 10 log10(4L/lambda), dB",
    basis=Basis.CLOSED_FORM,
    bound="the rest of the long-array expansion after its terms in 1/x^3, 3/(4x^4)",
    bound_es="el resto del desarrollo de la agrupación larga tras sus términos en 1/x^3, 3/(4x^4)",
)
def _chk_uw_di_endfire() -> Outcome:
    # Endfire doubles the argument, x = 2 pi L/lambda, so the limit
    # 10 lg(2x/pi) is 10 lg(4L/lambda).
    length, wavelength = 100.0, 1.0
    expected, rest = _long_array_di(2.0 * math.pi * length / wavelength)
    return bounded(
        expected,
        ph.underwater.array_directivity_index(
            length, wavelength, steer_angle_rad=math.pi / 2.0
        ),
        bound=rest,
        unit="dB",
        places=3,
    )


@register(
    _UW_SONAR,
    "Ainslie (2010) Eqs. (6.54) and (6.58)",
    "Unsteered DI of a line array at 2L/lambda = 20 against Eq. (6.58), Phi of Eq. (6.54) by quadrature",
    basis=Basis.CLOSED_FORM,
    bound="quad's error on Phi, at its absolute target of 1e-14, carried to decibels",
    bound_es=(
        "el error de quad sobre Phi, a su objetivo absoluto de 1e-14, llevado a "
        "decibelios"
    ),
)
def _chk_uw_di_against_approximation() -> Outcome:
    """DI = 10 lg(x/Phi(x)), x = pi G0/2, with Phi the integral of sin^2 u/u^2
    from 0 to x, evaluated here by adaptive quadrature to an absolute
    target of 1e-14.
    """
    from scipy.integrate import quad

    g0 = 20.0
    x = math.pi * g0 / 2.0
    phi, error = quad(
        lambda v: (math.sin(v) / v) ** 2 if v else 1.0, 0.0, x, limit=400, epsabs=1e-14
    )
    approximation = 10.0 * math.log10(x / phi)
    return bounded(
        approximation,
        ph.underwater.array_directivity_index(g0 / 2.0, 1.0),
        bound=10.0 / math.log(10.0) * max(error, 1e-14) / phi,
        unit="dB",
        places=2,
    )


@register(
    _UW_SONAR,
    "Ainslie (2010) Eq. (11.22), printed folio 581",
    "Detection threshold at 50 % detection probability, p_fa = 1e-4, dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_uw_detection_threshold() -> Outcome:
    p_fa = 1.0e-4
    return exact(
        10.0 * math.log10(math.log2(1.0 / (2.0 * p_fa))) - 0.8,
        ph.underwater.detection_threshold(p_fa),
        unit="dB",
        places=4,
    )
