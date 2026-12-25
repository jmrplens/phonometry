#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Industrial noise control (Bies 5e; silencers, HVAC, enclosures).

The engineering calculations of a noise-control design: dissipative and
reactive silencers and their insertion loss, duct-borne sound in an HVAC path
(breakout, elbows, end reflection, ASHRAE regenerated noise), machine
enclosures and their required transmission loss, and the room correction that
turns a sound power into a level at a receiver.

Every check is a closed form of Bies 5th edition, Long or the ASHRAE
Applications handbook, evaluated on a plant room sized like a real one.
"""

from __future__ import annotations

import math

import numpy as np
from reference_data import workroom_prediction as barron

import phonometry as ph

from ..registry import LEVEL_SCALE, Basis, Outcome, cell_print, exact, numeric, register

_NOISE_CONTROL = "Industrial noise control"


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.111)",
    "Expansion-chamber peak TL = 10 lg[1 + (1/4)(m - 1/m)^2], m = 4 at kL = pi/2",
    basis=Basis.CLOSED_FORM,
)
def _chk_expansion_chamber_peak() -> Outcome:
    c, length, s_duct = 343.0, 0.3, 0.01
    f = np.array([c / (4.0 * length)])  # kL = pi/2
    res = ph.noise_control.expansion_chamber(
        f, length, 4.0 * s_duct, s_duct, speed_of_sound=c
    )
    expected = 10.0 * math.log10(1.0 + 0.25 * (4.0 - 0.25) ** 2)
    return exact(expected, float(res.transmission_loss[0]), unit="dB")


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.111)",
    "Expansion-chamber trough TL = 0 at kL = pi (chamber transparent)",
    basis=Basis.CLOSED_FORM,
)
def _chk_expansion_chamber_trough() -> Outcome:
    c, length, s_duct = 343.0, 0.3, 0.01
    f = np.array([c / (2.0 * length)])  # kL = pi
    res = ph.noise_control.expansion_chamber(
        f, length, 4.0 * s_duct, s_duct, speed_of_sound=c
    )
    return exact(0.0, float(res.transmission_loss[0]), scale=LEVEL_SCALE, unit="dB")


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.44) / Example 8.1",
    "Quarter-wave tube tuning f = c/(4 l_e), l_e = 1.516 m -> 56.6 Hz",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_quarter_wave_tuning() -> Outcome:
    area = math.pi * 0.05**2 / 4.0
    res = ph.noise_control.quarter_wave_resonator(
        [100.0], area, 1.516, area, speed_of_sound=343.24
    )
    assert res.resonances is not None
    return numeric(56.6, float(res.resonances[0]), 0.05, unit="Hz", places=3)


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.46)",
    "Helmholtz resonance f0 = (c/2pi) sqrt(S/(l_e V))  (S=1e-4, l_e=0.02, V=1e-3)",
    basis=Basis.CLOSED_FORM,
)
def _chk_helmholtz_resonance() -> Outcome:
    c = 343.0
    res = ph.noise_control.helmholtz_resonator(
        [100.0], 0.01, 1e-4, 0.02, 1e-3, speed_of_sound=c
    )
    assert res.resonances is not None
    expected = c / (2.0 * math.pi) * math.sqrt(1e-4 / (0.02 * 1e-3))
    return exact(expected, float(res.resonances[0]), unit="Hz", places=3)


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.73)",
    "Side-branch TL = 20 lg abs(1 + rho c/(2 Sd Zb)) (QWT branch, closed form)",
    basis=Basis.CLOSED_FORM,
)
def _chk_side_branch_closed_form() -> Outcome:
    from phonometry.noise_control import silencers as _sl

    f = np.array([120.0])
    zb = _sl.quarter_wave_impedance(f, 0.5, 0.002)
    t = _sl.shunt_matrix(zb)
    tl = float(
        np.asarray(_sl.transmission_loss(t, inlet_area=0.01, outlet_area=0.01))[0]
    )
    closed = 20.0 * math.log10(abs(1.0 + 1.206 * 343.0 / (2.0 * 0.01 * zb[0])))
    return exact(closed, tl, unit="dB")


@register(
    _NOISE_CONTROL,
    "Bies 5e Eqs. (8.141)/(8.148) (four-pole insertion loss)",
    "Insertion loss = transmission loss for the anechoic reference Zs=Zr=rho c/S",
    basis=Basis.CLOSED_FORM,
)
def _chk_insertion_loss_equals_tl() -> Outcome:
    from phonometry.noise_control import silencers as _sl

    c, rho, s = 343.0, 1.206, 0.01
    z = rho * c / s
    f = np.array([232.0])  # a frequency with a substantial, positive TL
    t = _sl.expansion_chamber(f, 0.3, 0.04, s).transfer_matrix
    tl = float(np.asarray(_sl.transmission_loss(t, inlet_area=s, outlet_area=s))[0])
    il = float(
        np.asarray(_sl.insertion_loss(t, source_impedance=z, radiation_impedance=z))[0]
    )
    return exact(tl, il, unit="dB", expected_label=f"{tl:.4f} dB (= TL)")


@register(
    _NOISE_CONTROL,
    "Bies 5e Eq. (8.275) (Wells' plenum method)",
    "Plenum TL = -10 lg[S_out(cos0/pi r^2 + (1-a)/(Sw a))] (S_out=.1,r=1,Sw=20,a=.2)",
    basis=Basis.CLOSED_FORM,
)
def _chk_plenum_wells() -> Outcome:
    tl = float(ph.noise_control.plenum_attenuation(0.1, 1.0, 20.0, 0.2))
    direct = 1.0 / (math.pi * 1.0**2)
    reverb = (1.0 - 0.2) / (20.0 * 0.2)
    expected = -10.0 * math.log10(0.1 * (direct + reverb))
    return exact(expected, tl, unit="dB")


@register(
    _NOISE_CONTROL,
    "Bies 5e Table 8.14 (ASHRAE end reflection, flush)",
    "Duct end reflection D = 200 mm at 125 Hz = 10 dB (table node)",
    basis=Basis.CLOSED_FORM,
)
def _chk_end_reflection_table() -> Outcome:
    res = ph.noise_control.end_reflection_loss([125.0], 0.200, termination="flush")
    return exact(10.0, float(res.values[0]), unit="dB")


@register(
    _NOISE_CONTROL,
    "Long 2e Eq. 13.1 with Table 13.5 (ASHRAE 1987 fan model)",
    "Forward-curved fan at Q_REF, P_REF, peak efficiency -> K_F + C_BFI at 500 Hz",
    basis=Basis.CLOSED_FORM,
)
def _chk_fan_sound_power_reference_point() -> Outcome:
    res = ph.noise_control.fan_sound_power(
        0.472e-3,
        fan_static_pressure_pa=249.0,
        fan_type="forward_curved",
        relative_efficiency_percent=100.0,
    )
    # Table 13.5 forward-curved 500 Hz entry (36 dB) plus the Table 13.7
    # blade frequency increment of the 500 Hz octave (2 dB).
    return exact(38.0, float(res.values[3]), unit="dB")


@register(
    _NOISE_CONTROL,
    "Harris (1995) Table 42.10 (worked fan of an HVAC system, total sound power)",
    "12 m3/s at 622 Pa, forward curved, 6 dB off peak -> "
    "111/111/101/96/94/89/84 dB, 63 Hz to 4 kHz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_fan_sound_power_harris() -> Outcome:
    # Harris (1995), PDF page 1019 (printed p. 42.29), step 1, row f.
    # The row above sits at the reference pressure, where the pressure term is
    # 0 dB whatever its coefficient. This duty is not, and Long prints that
    # coefficient wrong (docs/ERRATA.md, "Eq. 13.1").
    printed = np.array([111, 111, 101, 96, 94, 89, 84], dtype=float)
    res = ph.noise_control.fan_sound_power(
        12.0,
        fan_static_pressure_pa=622.0,
        fan_type="forward_curved",
        relative_efficiency_percent=80.0,
        frequencies=[63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0],
    )
    return numeric(
        0.0,
        float(np.max(np.abs(res.values - printed))),
        0.5,
        unit="dB",
        expected_label="max abs(L_W - printed) <= 0.5 dB over the seven bands",
        cells=printed.size,
        printed=cell_print(printed),
    )


@register(
    _NOISE_CONTROL,
    "Long 2e Eq. 14.12 with Table 14.2 (Reynolds lined rectangular duct)",
    "18 x 12 in duct, 6 ft, 1 in lining at 1 kHz -> 1.77 (10/3)^0.695 6 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_lined_rectangular_duct() -> Outcome:
    res = ph.noise_control.lined_rectangular_duct_attenuation(
        None, 18.0 * 0.0254, 12.0 * 0.0254, 6.0 * 0.3048, 0.0254
    )
    expected = 1.7700 * (10.0 / 3.0) ** 0.695 * 6.0
    return exact(expected, float(res.values[4]), unit="dB")


@register(
    _NOISE_CONTROL,
    "Long 2e Table 14.4 (ASHRAE 1995 lined flexible duct)",
    "8 in diameter, 9 ft long -> 6/8/16/25/28/28/18 dB (table node)",
    basis=Basis.CLOSED_FORM,
)
def _chk_flexible_duct_table() -> Outcome:
    res = ph.noise_control.flexible_duct_insertion_loss(
        None, 8.0 * 0.0254, 9.0 * 0.3048
    )
    printed = np.array([6, 8, 16, 25, 28, 28, 18], dtype=float)
    worst = float(np.max(np.abs(res.values - printed)))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        expected_label="0 dB (max |diff| over the 7 bands)",
    )


@register(
    _NOISE_CONTROL,
    "Long 2e Eq. 14.17 (branch power division)",
    "25 per cent split with area-matched branches -> -10 lg 0.25 = 6.02 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_split_loss() -> Outcome:
    loss = ph.noise_control.split_loss(0.6, [0.15, 0.15, 0.15, 0.15], branch=0)
    return exact(-10.0 * math.log10(0.25), loss, unit="dB")


@register(
    _NOISE_CONTROL,
    "Long 2e Table 14.9 (worked duct-borne sheet, supply path)",
    "Fan to room, 8 octave bands -> 52/42/30/18/9/-2/-2/-1 dB at the receiver",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_duct_path_table_14_9() -> Outcome:
    from phonometry.noise_control import DuctElement, duct_path
    from phonometry.noise_control.hvac import _OCTAVE_BANDS

    res = duct_path(
        frequencies=_OCTAVE_BANDS,
        source_level=[90.0, 86.0, 82.0, 79.0, 77.0, 75.0, 71.0, 61.0],
        elements=[
            DuctElement(
                label="Elbow",
                attenuation=[0, 1, 2, 3, 3, 3, 3, 3],
                self_noise=[41, 39, 36, 29, 20, 6, 0, 0],
            ),
            DuctElement(
                label="Silencer",
                attenuation=[7, 12, 16, 28, 35, 35, 28, 17],
                self_noise=[49, 43, 44, 42, 42, 45, 35, 24],
            ),
            DuctElement(
                label="Lined duct 36x24", attenuation=[2, 2, 3, 7, 15, 12, 11, 9]
            ),
            DuctElement(label="Split 25%", attenuation=6.0),
            DuctElement(
                label="Lined duct 18x12", attenuation=[3, 3, 5, 11, 25, 22, 16, 13]
            ),
            DuctElement(
                label="Flexible duct", attenuation=[14, 14, 16, 15, 17, 22, 16, 13]
            ),
            DuctElement(
                label="Diffuser",
                attenuation=0.0,
                self_noise=[33, 32, 29, 23, 15, 4, 0, 0],
            ),
        ],
        room_effect=[6, 6, 5, 5, 6, 7, 6, 6],
    )
    printed = np.array([52, 42, 30, 18, 9, -2, -2, -1], dtype=float)
    # The computed levels are compared as they come: rounded to whole
    # decibels first, the departure could only read 0 or 1 dB, and a level
    # 1.5 dB off would round onto the print and pass. The sheet carries whole
    # decibels and adds element rows it has already rounded (supply row 3
    # prints a Sum of 49 dB at 500 Hz where 76 - 28 = 48, docs/ERRATA.md,
    # "Long Table 14.9 element rows"), so the comparison runs at the 1 dB the
    # sheet carries; at 4000 Hz the exact cascade gives -2.59 dB.
    worst = float(np.max(np.abs(res.received_level - printed)))
    return numeric(
        0.0,
        worst,
        1.0,
        unit="dB",
        expected_label="0 dB +/-1 (max |diff| over the 8 bands)",
    )


@register(
    _NOISE_CONTROL,
    "Long 2e Eqs. 13.27-13.33 (Reynolds diffuser self-noise)",
    "24 x 24 in rectangular diffuser, 312 cfm, 0.05 in pd -> the 33/32/29/23/15 dB "
    "row of Table 14.9",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_diffuser_sound_power() -> Outcome:
    res = ph.noise_control.diffuser_sound_power(
        None, (24.0 * 0.0254) ** 2, 312.0 * 0.0004719474432, 0.05 * 249.0
    )
    printed = np.array([33.0, 32.0, 29.0, 23.0, 15.0])
    worst = float(np.max(np.abs(res.values[:5] - printed)))
    return numeric(
        0.0,
        worst,
        1.0,
        unit="dB",
        expected_label="0 dB +/-1 (max |diff| over the five bands)",
    )


@register(
    _NOISE_CONTROL,
    "ASHRAE 2019 Applications Ch. 49 Table 9",
    "Max neck velocity of a supply outlet for design RC(30) -> 2.2 m/s",
    basis=Basis.CLOSED_FORM,
)
def _chk_air_terminal_velocity() -> Outcome:
    return exact(2.2, ph.noise_control.air_terminal_velocity_limit(30), unit="m/s")


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e Eqs. 7.6/7.8/7.9 (problem 7.1 answer)",
    "254 mm duct, steam, 200 m/s: (1,0) cut-on 812 Hz and k_x = -8.23 1/m",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_duct_cut_on_with_flow() -> Outcome:
    res = ph.noise_control.circular_duct_cut_on(
        0.254, flow_velocity=200.0, speed_of_sound=405.0, n_modes=1
    )
    worst = max(
        abs(float(res.cut_on[0]) - 812.0),
        abs(float(res.axial_wavenumber[0]) + 8.23) * 100.0,
    )
    return numeric(0.0, worst, 1.0, expected_label="0 +/-1 (Hz, and 1/m x100)")


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e Eq. 7.10 (problem 7.2 answer)",
    "0.65 x 0.4 m duct, 15 m/s: first three cut-on 264 / 428 / 503 Hz",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_rectangular_duct_cut_on() -> Outcome:
    res = ph.noise_control.rectangular_duct_cut_on(
        0.65, 0.4, flow_velocity=15.0, n_modes=3
    )
    printed = np.array([264.0, 428.0, 503.0])
    worst = float(np.max(np.abs(res.cut_on - printed)))
    return numeric(
        0.0,
        worst,
        0.5,
        unit="Hz",
        places=3,
        expected_label="0 Hz +/-0.5 (max |diff| over the 3 modes)",
        cells=printed.size,
        printed=cell_print(printed),
    )


@register(
    _NOISE_CONTROL,
    "Bies 5e Eqs. (7.103), (7.111) (enclosure, fully absorbing limit)",
    "Enclosure correction C -> 10 lg 0.3 = -5.23 dB as alpha_i -> 1",
    basis=Basis.CLOSED_FORM,
)
def _chk_enclosure_floor() -> Outcome:
    # alpha_i = 1 - 1e-12: the correction is the limit 10 lg 0.3 plus exactly
    # the term it drops, 10 lg(1 + S_E (1 - a)/(0.3 S_i a)), 1.7e-11 dB here,
    # which the row keeps.
    alpha = 1.0 - 1e-12
    res = ph.noise_control.enclosure_insertion_loss([40.0], 6.0, 5.0, alpha)
    neglected = (
        10.0 / math.log(10.0) * math.log1p(6.0 * (1.0 - alpha) / (0.3 * 5.0 * alpha))
    )
    return exact(
        10.0 * math.log10(0.3) + neglected,
        float(res.correction[0]),
        unit="dB",
        places=12,
    )


# --- Room-to-room chain (Norton & Karczub 2e Chapter 4; Barron 2003, 7.5.2) ---

#: Receiving room of Norton problem 4.21: 8 x 9 x 3 m, printed absorption
#: coefficients of the walls, floor and ceiling over 125 Hz to 4 kHz.
_N421_BANDS = np.array([125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0])
_N421_SURFACES = (
    (
        2.0 * (8.0 * 3.0) + 2.0 * (9.0 * 3.0),
        np.array([0.04, 0.04, 0.09, 0.15, 0.17, 0.23]),
    ),
    (72.0, np.array([0.02, 0.06, 0.14, 0.37, 0.60, 0.66])),
    (72.0, np.array([0.30, 0.20, 0.15, 0.05, 0.05, 0.05])),
)


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e Eq. (4.101) (problem 4.21 answer)",
    "Double brick wall into an 8 x 9 x 3 m room -> NR 37.5/40.8/49.0/62.8/65.3/65.9 dB",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_room_to_room_noise_reduction() -> Outcome:
    res = ph.noise_control.room_to_room_transmission(
        frequencies=_N421_BANDS,
        transmission_loss=[37.0, 41.0, 48.0, 60.0, 61.0, 61.0],
        partition_area=8.0 * 3.0,
        receiving_absorption=ph.room.equivalent_absorption_area(_N421_SURFACES),
        source=ph.noise_control.SourceRoom(level=90.0),
    )
    printed = np.array([37.5, 40.8, 49.0, 62.8, 65.3, 65.9])
    worst = float(np.max(np.abs(np.asarray(res.noise_reduction) - printed)))
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        expected_label="0 dB +/-0.05 (max |diff| over the 6 bands)",
        cells=printed.size,
        printed=cell_print(printed),
    )


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e 4.6/4.9 (problem 4.18 answer)",
    "Blower in a plant room to the operator room -> 72.3/60.4/41.4/41.0/33.8/30.7 dB",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_room_to_room_chain() -> Outcome:
    ceiling = np.array([0.07, 0.20, 0.40, 0.52, 0.60, 0.67])
    walls = np.array([0.03, 0.03, 0.03, 0.04, 0.05, 0.07])
    plant = (
        (80.0, np.array([0.01, 0.01, 0.015, 0.02, 0.02, 0.02])),
        (80.0, ceiling),
        (108.0, walls),
    )
    operator = (
        (25.0, np.array([0.08, 0.24, 0.57, 0.69, 0.71, 0.73])),
        (25.0, ceiling),
        (60.0, walls),
    )
    res = ph.noise_control.room_to_room_transmission(
        frequencies=_N421_BANDS,
        transmission_loss=[39.0, 42.0, 50.0, 58.0, 63.0, 67.0],
        partition_area=15.0,
        receiving_absorption=ph.room.equivalent_absorption_area(operator),
        source=ph.noise_control.SourceRoom(
            power_level=[105.0, 103.0, 98.0, 108.0, 107.0, 109.0],
            room_constant=ph.room.room_constant(268.0, ph.room.mean_absorption(plant)),
            directivity=4.0,
            model="constant_volume",
        ),
    )
    printed = np.array([72.3, 60.4, 41.4, 41.0, 33.8, 30.7])
    worst = float(np.max(np.abs(np.asarray(res.received_level) - printed)))
    return numeric(
        0.0,
        worst,
        0.1,
        unit="dB",
        expected_label="0 dB +/-0.1 (max |diff| over the 6 bands)",
    )


@register(
    _NOISE_CONTROL,
    "Barron (2003) Example 7-6 with Eqs. (7-71) and (7-72), printed folios 297 "
    "and 298, PDF pages 309 and 310",
    "Refiner room to an operator 1.5 m from a 16 m2 wall (inside r* = 1.596 m) "
    "-> L_p2 = 61.7 dB",
    basis=Basis.PRINTED_DIGIT,
)
def _chk_room_to_room_near_the_wall() -> Outcome:
    # Barron writes the reverberant term of the receiving room over its room
    # constant R2, so R2 is what goes in as the receiving absorption. The
    # 0.1 dB of rho_0 c W_ref / p_ref^2 that Barron adds to every level
    # (folio 295) is left out by the library and added back here. The example
    # carries one number rather than a spectrum, so one band stands for it.
    source_constant = ph.room.room_constant(
        barron.BARRON_EXAMPLE_7_6_SOURCE_SURFACE_M2,
        barron.BARRON_EXAMPLE_7_6_SOURCE_ABSORPTION,
    )
    res = ph.noise_control.room_to_room_transmission(
        frequencies=[1000.0],
        transmission_loss=barron.BARRON_EXAMPLE_7_6_TRANSMISSION_LOSS_DB,
        partition_area=barron.BARRON_EXAMPLE_7_6_WALL_M2,
        receiving_absorption=ph.room.room_constant(
            barron.BARRON_EXAMPLE_7_6_RECEIVING_SURFACE_M2,
            barron.BARRON_EXAMPLE_7_6_RECEIVING_ABSORPTION,
        ),
        source=ph.noise_control.SourceRoom(
            power_level=barron.BARRON_EXAMPLE_7_6_POWER_LEVEL_DB,
            room_constant=source_constant,
            directivity=barron.BARRON_EXAMPLE_7_6_DIRECTIVITY,
        ),
        receiver_distance_m=barron.BARRON_EXAMPLE_7_6_OPERATOR_DISTANCE_M,
    )
    return numeric(
        barron.BARRON_EXAMPLE_7_6_OPERATOR_LEVEL_DB,
        float(res.received_level[0]) + barron.BARRON_IMPEDANCE_TERM_DB,
        0.05,
        unit="dB",
        places=2,
    )


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e Eq. (4.115) (problem 4.16 answer)",
    "Lined compressor enclosure against NC-45 -> required TL "
    "14.4/25.2/28.9/34.4/35.2/34.7/34.7/31.6 dB",
    basis=Basis.WORST_OF_CELLS,
)
def _chk_enclosure_required_transmission_loss() -> Outcome:
    external = 2.0 * (2.5 * 2.5) + 2.0 * (3.5 * 2.5) + 2.5 * 3.5
    machine = 2.0 * (1.5 * 1.5) + 2.0 * (2.5 * 1.5) + 1.5 * 2.5
    bare_floor = 2.5 * 3.5 - 1.5 * 2.5
    wool = np.array([0.10, 0.20, 0.45, 0.65, 0.75, 0.80, 0.80, 0.80])
    concrete = np.array([0.01, 0.01, 0.01, 0.02, 0.02, 0.02, 0.03, 0.03])
    lp1 = np.array([72.0, 79.0, 81.0, 84.0, 83.0, 81.0, 80.0, 75.0])
    lp2 = np.array([67.0, 60.0, 54.0, 49.0, 46.0, 44.0, 43.0, 41.0])
    res = ph.noise_control.enclosure_required_transmission_loss(
        lp1 - lp2,
        external,
        external + bare_floor + machine,
        ph.room.mean_absorption(((external, wool), (bare_floor + machine, concrete))),
        frequencies=[63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0],
        model="norton",
    )
    printed = np.array([14.4, 25.2, 28.9, 34.4, 35.2, 34.7, 34.7, 31.6])
    # 63, 125 and 4000 Hz are the three cells the answer does not reproduce
    # (docs/ERRATA.md): 4000 and 8000 Hz share one absorption and an insertion
    # loss 3 dB apart, so their transmission losses are 3 dB apart, not 3.1.
    kept = np.array([False, False, True, True, True, True, False, True])
    worst = float(np.max(np.abs(res.panel_transmission_loss - printed)[kept]))
    return numeric(
        0.0,
        worst,
        0.05,
        unit="dB",
        places=3,
        expected_label="0 dB +/-0.05 (max |diff| over the 5 bands that reproduce)",
        cells=int(np.count_nonzero(kept)),
        printed=cell_print(printed[kept]),
    )


@register(
    _NOISE_CONTROL,
    "Norton & Karczub 2e Table 4.5 (constant-volume source power)",
    "Source in the intersection of two flat surfaces (Q = 4) -> +10 lg 4 = 6.02 dB",
    basis=Basis.CLOSED_FORM,
)
def _chk_constant_volume_source_model() -> Outcome:
    base = float(ph.room.steady_state_spl(100.0, None, 40.0, directivity=4.0))
    raised = float(
        ph.room.steady_state_spl(
            100.0, None, 40.0, directivity=4.0, source_model="constant_volume"
        )
    )
    return exact(10.0 * math.log10(4.0), raised - base, unit="dB")
