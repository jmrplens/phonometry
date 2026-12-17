#  Copyright (c) 2026. Jose Manuel Requena Plens
"""CNOSSOS-EU railway source (Directive 2002/49/EC Annex II, 2.3).

The railway emission model: rolling noise from the combined rail and wheel
roughness through the contact filter and the transfer functions, traction and
aerodynamic noise, impact noise from joints and switches, braking and idling,
assembled into the two equivalent source lines the method defines.

The oracle is the CIRCABC emission test set published with the method, read
through the same wrapper the test suite reads it through so the two cannot
validate against different tables.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
import reference_data as ref

import phonometry as ph

from ..registry import LEVEL_SCALE, Basis, Outcome, count, exact, numeric, register

if TYPE_CHECKING:
    from phonometry.environment import RailwayEmissionResult
    from phonometry.environment.sources.cnossos_rail import (
        BrakeCode,
        RailRoughnessCode,
    )

_CNOSSOS_RAIL = "CNOSSOS-EU railway source (Directive 2002/49/EC Annex II)"


def _cnossos_rail_case(case: dict[str, str]) -> RailwayEmissionResult:
    """One committed workbook case through the shipped model.

    The Commission's source-module test set was computed with the 2015
    coefficient database and the 2015 text of curve squeal, bridges and the
    vertical directivity, so the shipped equations are fed that superseded
    database, the squeal and bridge excesses are read from the case data and
    the roughness speed floor is switched off, which is what the reference
    program does.
    """
    wavelength = ref.cnossos_rail_2015_wavelength_tables()
    frequency = ref.cnossos_rail_2015_frequency_tables()
    vehicle = ref.cnossos_rail_2015_vehicles()[case["vehicle"]]
    lam = np.array([float(w) for w in ref.CNOSSOS_RAIL_2015_WAVELENGTHS])
    idling = case["condition"] == "idling"
    traction = "traction_idling" if idling else "traction_constant"
    stock = ph.environment.RollingStock(
        n_axles=int(vehicle["axles"]),
        wheel_roughness=ph.environment.WavelengthSpectrum(
            wavelengths_mm=lam,
            levels=wavelength[("wheel_roughness", vehicle["wheel_roughness"])],
        ),
        contact_filter=ph.environment.WavelengthSpectrum(
            wavelengths_mm=lam,
            levels=wavelength[("contact_filter", vehicle["contact_filter"])],
        ),
        wheel_transfer=frequency[("wheel_transfer", vehicle["wheel_transfer"], "")],
        superstructure_transfer=frequency[
            ("superstructure_transfer", case["superstructure_transfer"], "")
        ],
        traction=ph.environment.RailSourceSpectra(
            source_a=frequency[(traction, vehicle["traction"], "A")],
            source_b=frequency[(traction, vehicle["traction"], "B")],
        ),
        aerodynamic=ph.environment.RailSourceSpectra(
            source_a=frequency[("aerodynamic", vehicle["aerodynamic"], "A")],
            source_b=frequency[("aerodynamic", vehicle["aerodynamic"], "B")],
        ),
        aerodynamic_alpha=float(case["aero_alpha"]),
    )
    track = ph.environment.RailwayTrack(
        rail_roughness=ph.environment.WavelengthSpectrum(
            wavelengths_mm=lam,
            levels=wavelength[("rail_roughness", case["rail_roughness"])],
        ),
        track_transfer=frequency[("track_transfer", case["track_transfer"], "")],
        impact_roughness=(
            ph.environment.WavelengthSpectrum(
                wavelengths_mm=lam,
                levels=wavelength[("impact_roughness", case["impact_roughness"])],
            )
            if case["impact_roughness"]
            else None
        ),
        joint_density=float(case["joint_density_per_m"]),
        squeal_excess=float(case["squeal_excess_db"])
        + float(case["bridge_constant_db"]),
    )
    return ph.environment.railway_source_power(
        ph.environment.RailwayVehicle(
            stock=stock,
            flow_rate=float(case["flow_veh_per_h"]),
            speed_kmh=float(case["speed_kmh"]),
            condition=(
                ph.environment.RunningCondition.IDLING
                if idling
                else ph.environment.RunningCondition.CONSTANT
            ),
            idling_time=float(case["idling_time_h"]),
        ),
        track,
        psi=float(case["psi_deg"]),
        phi=float(case["phi_deg"]),
        reference_time=12.0,
        min_speed_kmh=0.0,
        directivity_edition=ph.environment.DirectivityEdition.ORIGINAL_2015,
    )


@register(
    _CNOSSOS_RAIL,
    "CIRCABC CNOSSOS-EU railway emission test set",
    "Line power of the 123 committed cases of the published test set, both source heights, 8 octave bands each, dB re 1 pW/m",
    basis=Basis.PROPAGATED,
    terms=2,
)
def _chk_cnossos_rail_workbook() -> Outcome:
    """Worst per-band deviation from the published test workbook."""
    worst = 0.0
    bands = ("63", "125", "250", "500", "1000", "2000", "4000", "8000")
    for case in ref.cnossos_rail_workbook_cases():
        result = _cnossos_rail_case(case)
        row = result.line_power[0 if case["source_height"] == "A" else 1]
        for got, band in zip(row, bands, strict=True):
            worst = max(worst, abs(float(got) - float(case[f"lw_{band}"])))
    return numeric(
        0.0,
        worst,
        0.01,
        unit="dB",
        places=4,
        expected_label="<= 0.01 dB on 984 published band levels (123 cases)",
    )


@register(
    _CNOSSOS_RAIL,
    "Appendix G Tables G-1a and G-1b (roughness)",
    "Wheel roughness by brake type (3 x 32) and rail roughness by class (2 x 35), dB",
    basis=Basis.RECORD,
)
def _chk_cnossos_rail_roughness_tables() -> Outcome:
    bad = 0
    brakes: tuple[tuple[BrakeCode, tuple[float, ...]], ...] = (
        ("c", ref.CNOSSOS_RAIL_G1A_CAST_IRON),
        ("k", ref.CNOSSOS_RAIL_G1A_COMPOSITE),
        ("n", ref.CNOSSOS_RAIL_G1A_NON_TREAD),
    )
    for brake, expected in brakes:
        levels = ph.environment.wheel_roughness(brake).levels
        bad += sum(1 for a, b in zip(levels, expected, strict=True) if a != b)
    classes: tuple[tuple[RailRoughnessCode, tuple[float, ...]], ...] = (
        ("E", ref.CNOSSOS_RAIL_G1B_E),
        ("M", ref.CNOSSOS_RAIL_G1B_M),
    )
    for cls, expected in classes:
        levels = ph.environment.rail_roughness(cls).levels
        bad += sum(1 for a, b in zip(levels, expected, strict=True) if a != b)
    return count(
        166 - bad,
        166,
        subject="coefficients",
        expected_label="166 coefficients identical",
    )


@register(
    _CNOSSOS_RAIL,
    "Directive (EU) 2021/1226 Annex pt (20)(b), Table G-2",
    "Contact filter A3 for 5 wheel load and diameter combinations x 35 wavelengths, dB",
    basis=Basis.RECORD,
)
def _chk_cnossos_rail_table_g2() -> Outcome:
    bad = 0
    for key, expected in ref.CNOSSOS_RAIL_G2.items():
        levels = ph.environment.contact_filter(key).levels
        bad += sum(1 for a, b in zip(levels, expected, strict=True) if a != b)
    return count(
        175 - bad,
        175,
        subject="coefficients",
        expected_label="175 coefficients identical",
    )


@register(
    _CNOSSOS_RAIL,
    "Appendix G Table G-3 (transfer functions)",
    "Track transfer (8 x 24), wheel transfer (4 x 24) and superstructure transfer (24), dB per axle",
    basis=Basis.RECORD,
)
def _chk_cnossos_rail_table_g3() -> Outcome:
    bad = 0
    for key, expected in ref.CNOSSOS_RAIL_G3A.items():
        bad += sum(
            1
            for a, b in zip(ph.environment.track_transfer(key), expected, strict=True)
            if a != b
        )
    for diameter, expected in ref.CNOSSOS_RAIL_G3B.items():
        bad += sum(
            1
            for a, b in zip(
                ph.environment.wheel_transfer(diameter), expected, strict=True
            )
            if a != b
        )
    bad += sum(
        1
        for a, b in zip(
            ph.environment.superstructure_transfer(),
            ref.CNOSSOS_RAIL_G3C,
            strict=True,
        )
        if a != b
    )
    return count(
        312 - bad,
        312,
        subject="coefficients",
        expected_label="312 coefficients identical",
    )


@register(
    _CNOSSOS_RAIL,
    "Appendix G Tables G-4 to G-7",
    "Impact roughness (35), traction (5 x 2 x 24), aerodynamic (2 x 24) and bridge (2 x 24), dB",
    basis=Basis.RECORD,
)
def _chk_cnossos_rail_source_tables() -> Outcome:
    bad = 0
    impact = ph.environment.impact_roughness_single().levels
    bad += sum(1 for a, b in zip(impact, ref.CNOSSOS_RAIL_G4, strict=True) if a != b)
    for vehicle, (low, high) in ref.CNOSSOS_RAIL_G5.items():
        power = ph.environment.traction_sound_power(vehicle)
        got_low, got_high = power.source_a, power.source_b
        bad += sum(1 for a, b in zip(got_low, low, strict=True) if a != b)
        bad += sum(1 for a, b in zip(got_high, high, strict=True) if a != b)
    power = ph.environment.aerodynamic_sound_power()
    got_low, got_high = power.source_a, power.source_b
    bad += sum(1 for a, b in zip(got_low, ref.CNOSSOS_RAIL_G6_A, strict=True) if a != b)
    bad += sum(
        1 for a, b in zip(got_high, ref.CNOSSOS_RAIL_G6_B, strict=True) if a != b
    )
    for bridge, expected in ref.CNOSSOS_RAIL_G7.items():
        bad += sum(
            1
            for a, b in zip(
                ph.environment.bridge_transfer(bridge), expected, strict=True
            )
            if a != b
        )
    return count(
        371 - bad,
        371,
        subject="coefficients",
        expected_label="371 coefficients identical",
    )


@register(
    _CNOSSOS_RAIL,
    "Annex II 2.3.2, formula (2.3.15)",
    "Horizontal dipole directivity along the track: 10 lg(0.01) at phi = 0",
    basis=Basis.CLOSED_FORM,
)
def _chk_cnossos_rail_horizontal_directivity() -> Outcome:
    got = float(ph.environment.horizontal_directivity(0.0)[0])
    return exact(10.0 * math.log10(0.01), got, unit="dB")


@register(
    _CNOSSOS_RAIL,
    "Annex II 2.3.2, formulae (2.3.13) and (2.3.14)",
    "Aerodynamic speed law at v0 = 300 km/h reduces to Table G-6 verbatim",
    basis=Basis.CLOSED_FORM,
)
def _chk_cnossos_rail_aerodynamic_law() -> Outcome:
    power = ph.environment.aerodynamic_sound_power(600.0)
    low, high = power.source_a, power.source_b
    step = ref.CNOSSOS_RAIL_G6_ALPHA * math.log10(2.0)
    worst = max(
        max(
            abs(float(a) - b - step)
            for a, b in zip(low, ref.CNOSSOS_RAIL_G6_A, strict=True)
        ),
        max(
            abs(float(a) - b - step)
            for a, b in zip(high, ref.CNOSSOS_RAIL_G6_B, strict=True)
        ),
    )
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=6,
        expected_label="50 lg 2 = 15.051 dB on every band",
    )


@register(
    _CNOSSOS_RAIL,
    "Annex II 2.3.2, formula (2.3.12)",
    "Impact roughness at the tabulated joint density n_l = 0.01 per m",
    basis=Basis.CLOSED_FORM,
)
def _chk_cnossos_rail_joint_density() -> Outcome:
    single = ph.environment.impact_roughness_single().levels
    frequency_grid = np.asarray(single[:24])
    got = ph.environment.impact_roughness(frequency_grid, 0.01)
    worst = float(np.max(np.abs(got - frequency_grid)))
    return exact(
        0.0,
        worst,
        scale=LEVEL_SCALE,
        unit="dB",
        places=6,
        expected_label="Table G-4 verbatim",
    )
