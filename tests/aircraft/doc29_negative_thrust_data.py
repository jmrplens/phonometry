#  Copyright (c) 2026. Jose Manuel Requena Plens
"""ECAC Doc 29 5th ed. Vol. 2: the arrivals whose thrust is negative, by hand.

Appendix B gives an engine at idle a corrected net thrust that "can even be
negative" (B7.1.2, folio B-34; B7.1.4, folio B-42), and section 4.2 (PDF page
41, folio 28) says what the noise calculation does with it: "the minimum power
should be reset to one pound per engine, before any extrapolation is performed
using Eq. 4-3". No reference case of Volume 3 flies one.

The functions below evaluate the printed equations from the cells of the
published ANP tables, read with :mod:`csv` from the files. Nothing in them
comes from the library.
"""

from __future__ import annotations

import csv
import math
from importlib.resources import files
from typing import NamedTuple


class Node(NamedTuple):
    """The profile point of an arrival that is looked at from below."""

    #: The step of the procedure that starts at the point, counted from 1.
    step: int
    #: Its place among the points of the flown profile, counted from 0.
    point: int


#: The aircraft whose default arrival has a negative thrust at a sea-level
#: aerodrome in the standard atmosphere, with the first point at 3000 ft where
#: it is. The thirteen jets level off there at idle. The ATR72 has no idle step:
#: it slows down there between two flap settings, faster than its drag alone
#: would slow it, so the thrust that balances the forces is negative.
NEGATIVE_ARRIVALS = {
    "737800": Node(2, 1),
    "7378MAX": Node(2, 1),
    "A300-622R": Node(2, 1),
    "A310-304": Node(2, 1),
    "A319-131": Node(2, 1),
    "A320-211": Node(2, 1),
    "A320-232": Node(2, 1),
    "A321-232": Node(2, 1),
    "A330-301": Node(2, 1),
    "A340-211": Node(2, 1),
    "A340-642": Node(2, 1),
    "A380-841": Node(2, 1),
    "A380-861": Node(2, 1),
    "ATR72": Node(3, 4),
}

#: Height of every one of those points above the aerodrome, ft.
NODE_HEIGHT_FT = 3000.0

#: The headwind the performance data hold for (B4.4, folio B-14), kt.
_HEADWIND_KT = 8.0

#: The impedance adjustment of the standard atmosphere, dB: Eq. 4-6 and 4-7
#: (folio 29) at their reference temperature and pressure.
_IMPEDANCE_DB = 10.0 * math.log10(416.86 / 409.81)


def rows(table: str) -> list[dict[str, str]]:
    """The rows of one published table of the ANP database, as text."""
    text = files("phonometry.aircraft.data.anp").joinpath(table)
    return list(
        csv.DictReader(text.read_text(encoding="utf-8-sig").splitlines(), delimiter=";")
    )


def _steps(aircraft_id: str) -> dict[int, dict[str, str]]:
    return {
        int(row["Step Number"]): row
        for row in rows("Default_approach_procedural_steps.csv")
        if row["ACFT_ID"] == aircraft_id
    }


def _aircraft(aircraft_id: str) -> dict[str, str]:
    return next(row for row in rows("Aircraft.csv") if row["ACFT_ID"] == aircraft_id)


def _idle_thrust_lb(aircraft_id: str, cas_kt: float) -> float:
    """Eq. B-9 (folio B-11) at the idle rating and 3000 ft, 15 degC at sea level."""
    engine = next(
        row
        for row in rows("Jet_engine_coefficients.csv")
        if (row["ACFT_ID"], row["Thrust Rating"]) == (aircraft_id, "IdleApproach")
    )
    e, f, ga, gb, h = (float(engine[name]) for name in ("E", "F", "Ga", "Gb", "H"))
    temperature_c = 15.0 - 0.003566 * NODE_HEIGHT_FT / 1.8
    height = NODE_HEIGHT_FT
    return e + f * cas_kt + ga * height + gb * height**2 + h * temperature_c


def _decelerating_thrust_lb(aircraft_id: str, step: int) -> float:
    """Eq. B-63 (folio B-40): level flight that slows down, with the wings level."""
    steps, aircraft = _steps(aircraft_id), _aircraft(aircraft_id)
    now, following = steps[step], steps[step + 1]
    drag_over_lift = next(
        float(row["R"])
        for row in rows("Aerodynamic_coefficients.csv")
        if (row["ACFT_ID"], row["Op Type"], row["Flap_ID"])
        == (aircraft_id, "A", now["Flap_ID"])
    )
    lapse = 1.0 - 0.003566 * NODE_HEIGHT_FT / 518.67
    pressure_ratio = lapse**5.256
    density_ratio = lapse**4.256
    # True airspeed is the calibrated one over the root of the density ratio.
    # The headwind is taken off each, 8 kt unless the aerodrome gives another.
    faster, slower = (
        float(row["Start CAS (kt)"]) / math.sqrt(density_ratio) - _HEADWIND_KT
        for row in (now, following)
    )
    change = slower**2 - faster**2
    deceleration = 1.68781**2 * change / (2.0 * float(now["Distance (ft)"]))
    weight = 0.9 * float(aircraft["Max Gross Landing Weight (lb)"])
    per_engine = weight / pressure_ratio / float(aircraft["Number Of Engines"])
    return per_engine * (drag_over_lift + deceleration / 32.174)


def node_thrust_lb(aircraft_id: str) -> float:
    """Corrected net thrust per engine at the point of :data:`NEGATIVE_ARRIVALS`."""
    step = NEGATIVE_ARRIVALS[aircraft_id].step
    if aircraft_id == "ATR72":
        return _decelerating_thrust_lb(aircraft_id, step)
    cas_kt = float(_steps(aircraft_id)[step]["Start CAS (kt)"])
    return _idle_thrust_lb(aircraft_id, cas_kt)


def level_below_node_db(aircraft_id: str, power_lb: float = 1.0) -> float:
    """Maximum level on the ground right below that point, dB.

    Straight below, the lateral attenuation (Eq. 4-18 and 4-19), the engine
    installation effect (Eq. 4-15) and the directivity are zero, and the maximum
    level of the movement (Eq. 4-10) is that of the point: Eq. 4-3 from the
    first two powers of the LAmax table, Eq. 4-4 between the two tabulated
    distances around 3000 ft, and the impedance adjustment.

    :param aircraft_id: One of :data:`NEGATIVE_ARRIVALS`.
    :param power_lb: The power the table is read at, the pound of section 4.2
        unless another is given.
    """
    npd_id = _aircraft(aircraft_id)["NPD_ID"]
    table = sorted(
        (row for row in rows("NPD_data.csv") if row["NPD_ID"] == npd_id),
        key=lambda row: float(row["Power Setting"]),
    )
    first, second = [
        row for row in table if (row["Noise Metric"], row["Op Mode"]) == ("LAmax", "A")
    ][:2]
    along = math.log10(NODE_HEIGHT_FT / 2000.0) / math.log10(4000.0 / 2000.0)

    def at_height(row: dict[str, str]) -> float:
        near, far = float(row["L_2000ft"]), float(row["L_4000ft"])
        return near + (far - near) * along

    p1, p2 = float(first["Power Setting"]), float(second["Power Setting"])
    slope = (at_height(second) - at_height(first)) / (p2 - p1)
    return at_height(first) + slope * (power_lb - p1) + _IMPEDANCE_DB
