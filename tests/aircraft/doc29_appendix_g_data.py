#  Copyright (c) 2026. Jose Manuel Requena Plens
"""ECAC Doc 29 5th ed. Vol. 2 Appendix G: the printed example rows of the SF340.

The appendix prints one aeroplane whose NPD tables are indexed on a percentage
of thrust, the Saab SF340B. Every value is transcribed as printed, from
ECAC.CEAC Doc 29, 5th edition (2026), Volume 2: Table G-1 on PDF page 150
(folio G-11) and Table G-3 on PDF page 151 (folio G-12). The document is not
redistributed.

No table of the document, and no reference case of its Volume 3, prints the
power of a flown step in percent, so :func:`sf340_power_percent` evaluates it
from the printed values and the printed equations alone: Eq. B-12 (PDF page 85,
folio B-12) for the corrected net thrust of a propeller, which section G3.3
still calls equation B-5, the number it had in the 4th edition; Eq. B-4 (PDF
page 82, folio B-9) for the pressure ratio; and Eq. B-79 (PDF page 120, folio
B-47) solved for the percentage. Nothing in it comes from the library.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

#: Table G-1: Maximum Sea Level Static Thrust, lb per engine.
SF340_MAX_STATIC_THRUST_LB = 4067.0
#: Table G-1: Power Parameter.
SF340_POWER_PARAMETER = "CNT (% of Max Static Thrust)"
#: Table G-3: Propeller Efficiency and Installed Net Propulsive Power (hp), by
#: Thrust Rating as the ANP tables spell it (the page prints "MaxTake-off").
SF340_PROPELLER = {
    "MaxTakeoff": (0.90, 1763.0),
    "MaxClimb": (0.90, 1587.0),
}


def sf340_power_percent(
    rating: str, true_airspeed_kt: float, altitude_ft: float
) -> float:
    """Power of the SF340 in percent of its maximum static thrust.

    At the standard sea-level pressure, 29.92 inHg.

    :param rating: A key of :data:`SF340_PROPELLER`.
    :param true_airspeed_kt: True airspeed of the point, kt.
    :param altitude_ft: Altitude of the point above mean sea level, ft.
    :return: The percentage.
    """
    efficiency, power_hp = SF340_PROPELLER[rating]
    pressure_ratio = (1.0 - 0.003566 * altitude_ft / 518.67) ** 5.256
    thrust_lb = (326.0 * efficiency * power_hp / true_airspeed_kt) / pressure_ratio
    return 100.0 * thrust_lb / SF340_MAX_STATIC_THRUST_LB


def sf340_departure_percent(
    true_airspeed_kt: Sequence[float], altitude_ft: Sequence[float]
) -> list[float]:
    """Power of every point of the default departure of the SF340, in percent.

    The take-off, the first climb and the first acceleration are flown at
    MaxTakeoff, which are the first four points, and the rest at MaxClimb.
    During the ground roll "the minimum value of VT is assumed to be the initial
    climb speed" (folio B-12), which is that of the second point.

    :param true_airspeed_kt: True airspeed of each point, kt.
    :param altitude_ft: Altitude of each point above mean sea level, ft.
    :return: The percentages.
    """
    return [
        sf340_power_percent(
            "MaxTakeoff" if index < 4 else "MaxClimb",
            max(speed, true_airspeed_kt[1]),
            altitude,
        )
        for index, (speed, altitude) in enumerate(
            zip(true_airspeed_kt, altitude_ft, strict=True)
        )
    ]
