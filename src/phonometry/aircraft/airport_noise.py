#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Noise-Power-Distance (NPD) event-level interpolation (ECAC Doc 29).

The ECAC Doc 29 airport-noise method describes an aircraft's noise emission with
**Noise-Power-Distance (NPD)** tables: the event noise level (``LAmax`` or the
sound exposure level ``SEL``) of an aircraft in steady straight flight on an
infinite path, tabulated over a grid of engine power settings and slant
distances at reference conditions. Placing an aircraft's noise at a receiver
starts by reading a level from this table for an arbitrary power and distance.

* :func:`npd_level`: the interpolated event level ``L(P, d)``, linear in power
  and log-linear in distance (Eqs. 4-3/4-4), with extrapolation beyond the
  tabulated envelope and an :class:`AirportNoiseWarning` where the power takes
  it more than 5 dB away.
* :func:`npd_curve`: the level over a distance sweep at one power, returned as
  an :class:`NPDLevelResult` with a ``.plot()``.

The single-event stage segments a flight path and adjusts the NPD baseline per
segment (§4.3-4.5): :func:`impedance_adjustment` (Eq. 4-6/4-7),
:func:`lateral_attenuation` (β, ℓ), :func:`engine_installation_correction`
(φ, mounting), :func:`duration_correction`, the finite-segment
:func:`noise_fraction` and, behind takeoff ground-roll segments, the
:func:`start_of_roll_directivity` ``ΔSOR`` (§4.5.7). :func:`event_level`
assembles and sums them into the ``SEL``/``LAmax`` of a movement (mark takeoff
ground-roll segments with the ``ground_roll`` mask of its
:class:`FlightSegmentState`), and :func:`noise_contour`
evaluates it over a ground grid.

Source (clean-room, implemented from the standard text): ECAC Doc 29, 4th ed.,
Vol 2 (2016), §4.2-4.5, and the 5th ed. (2026) for what the 4th does not treat: a
negative power (Eq. 3-2e to 3-2g and the reset of §4.2) and the caution of §4.2
against far power extrapolation. Validated per-term and end-to-end against the
ECAC Doc 29 5th ed. Vol 3 Part 1 reference workbook.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import KW_ONLY, dataclass
from typing import TYPE_CHECKING, Any, Literal, NamedTuple, overload

import numpy as np

from .._internal.boundary import settled
from .._internal.display import RichDisplay
from .._internal.frozen import OwnsArrays, read_only
from .._internal.types import as_float_or_array
from .._internal.validation import (
    real_array,
    real_number,
    require_above_absolute_zero,
    require_choice,
    require_equal_counts,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, warn_caller

if TYPE_CHECKING:
    from collections.abc import Iterator

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, RealScalar, RealValues

Mounting = Literal["wing", "fuselage", "propeller"]

#: The engine mountings of Eq. 4-15/4-16, as :data:`Mounting` spells them.
_MOUNTINGS: tuple[Mounting, ...] = ("wing", "fuselage", "propeller")

__all__ = [
    "AerodromeAtmosphere",
    "AirportNoiseWarning",
    "FlightSegmentState",
    "FlyoverResult",
    "NPDLevelResult",
    "NoiseContourResult",
    "duration_correction",
    "engine_installation_correction",
    "event_level",
    "impedance_adjustment",
    "lateral_attenuation",
    "noise_contour",
    "noise_fraction",
    "npd_curve",
    "npd_level",
    "start_of_roll_directivity",
]


class AirportNoiseWarning(PhonometryWarning):
    """A level that rests on powers far outside its noise-power-distance table.

    ECAC Doc 29 (5th ed., Vol. 2, section 4.2, folio 28) extrapolates the NPD
    table to any power outside it, and tells users to be "cautious of excessive
    power extrapolation leading to more than 5 dB difference from the NPD
    envelope that may result in unrealistic noise levels". Emitted by
    :func:`npd_level`, :func:`npd_curve`, :func:`event_level` and
    :func:`noise_contour`, and by the methods of the ANP database that call
    them, when the level they return is more than 5 dB from the one read with
    every power held at the nearest end of the table. The level is returned as
    Doc 29 computes it.
    """


#: Engine-installation coefficients (a, b, c) by mounting (Eq. 4-15).
_INSTALLATION = {
    "wing": (0.0039, 0.062, 0.8786),
    "fuselage": (0.1225, 0.329, 1.0),
}
#: Lateral displacement ℓ beyond which the ground-effect distance factor Γ(ℓ)
#: saturates at 1 (Eq. 4-18/4-19).
_ELL_SAT_M = 914.0
#: Elevation angle β above which the air-to-ground attenuation Λ(β) is zero
#: (Eq. 4-18/4-19).
_BETA_CUTOFF_DEG = 50.0
#: Azimuth ψ from which the rearward start-of-roll directivity ΔSOR applies
#: (90° ≤ ψ ≤ 180°, §4.5.7); ahead of the aircraft it is zero.
_SOR_PSI_MIN_DEG = 90.0


def lateral_attenuation(elevation_deg: float, lateral_m: float) -> float:
    """Excess lateral attenuation ``Λ(β, ℓ)`` over soft ground (Eq. 4-18/4-19).

    :param elevation_deg: Elevation angle ``β`` of the (equivalent level) path,
        in degrees.
    :param lateral_m: Lateral displacement ``ℓ`` from the ground track, in metres.
    :return: The lateral attenuation ``Λ``, in dB (subtracted from the level).
    :raises ValueError: If ``lateral_m`` is negative or non-finite.
    :raises TypeError: if ``elevation_deg`` or ``lateral_m`` is not a single number.
    """
    require_scalar(lateral_m, "lateral_m")
    ell = float(lateral_m)
    require_scalar(elevation_deg, "elevation_deg")
    beta = float(elevation_deg)
    if not np.isfinite(ell) or ell < 0.0 or not np.isfinite(beta):
        msg = "'lateral_m' must be non-negative and inputs finite."
        raise ValueError(msg)
    gamma = 1.089 * (1.0 - np.exp(-0.00274 * ell)) if ell <= _ELL_SAT_M else 1.0
    if beta < 0.0:
        lam = 10.857
    elif beta <= _BETA_CUTOFF_DEG:
        lam = 1.137 - 0.0229 * beta + 9.72 * np.exp(-0.142 * beta)
    else:
        lam = 0.0
    return float(gamma * lam)


def engine_installation_correction(
    depression_deg: float, mounting: Mounting = "wing"
) -> float:
    """Engine-installation lateral-directivity correction ``ΔI(φ)`` (Eq. 4-15/4-16).

    :param depression_deg: Depression angle ``φ`` (from the wing plane), in degrees.
    :param mounting: ``"wing"``, ``"fuselage"`` or ``"propeller"``.
    :return: The correction ``ΔI``, in dB (added to the level).
    :raises ValueError: If ``mounting`` is unknown or the angle is non-finite.
    :raises TypeError: if ``depression_deg`` is not a single number, or
        ``mounting`` is not a text.
    """
    require_scalar(depression_deg, "depression_deg")
    phi = float(depression_deg)
    if not np.isfinite(phi):
        msg = "'depression_deg' must be finite."
        raise ValueError(msg)
    key = require_choice(mounting, "mounting", _MOUNTINGS)
    if key == "propeller":
        return 0.0
    a, b, c = _INSTALLATION[key]
    phi_eff = np.radians(max(phi, 0.0))  # for φ<0, ΔI(φ)=ΔI(0)
    num = (a * np.cos(phi_eff) ** 2 + np.sin(phi_eff) ** 2) ** b
    den = c * np.sin(2.0 * phi_eff) ** 2 + np.cos(2.0 * phi_eff) ** 2
    return float(10.0 * np.log10(num / den))


def duration_correction(reference_speed_m_s: float, segment_speed_m_s: float) -> float:
    r"""Duration correction (Eq. 4-14, exposure only).

    :math:`\Delta V = 10 \cdot \log_{10}(V_{\mathrm{ref}}/V_{\mathrm{seg}})`.

    :param reference_speed_m_s: NPD reference speed ``Vref``, in m/s, the unit
        :func:`event_level` passes; only the ratio enters, so two speeds in
        any one unit give the same correction.
    :param segment_speed_m_s: Segment speed ``Vseg``, in the unit of
        ``reference_speed_m_s``.
    :return: The duration correction ``ΔV``, in dB.
    :raises ValueError: If a speed is not strictly positive.
    :raises TypeError: if ``reference_speed_m_s`` or ``segment_speed_m_s`` is not a
        single number.
    """
    require_scalar(reference_speed_m_s, "reference_speed_m_s")
    vref = float(reference_speed_m_s)
    require_scalar(segment_speed_m_s, "segment_speed_m_s")
    vseg = float(segment_speed_m_s)
    if not (np.isfinite(vref) and vref > 0.0 and np.isfinite(vseg) and vseg > 0.0):
        msg = "'reference_speed_m_s' and 'segment_speed_m_s' must be positive."
        raise ValueError(msg)
    return float(10.0 * np.log10(vref / vseg))


def noise_fraction(q: float, segment_length: float, scaled_distance_m: float) -> float:
    """Finite-segment correction (noise fraction) ``ΔF`` (Eq. 4-20, exposure only).

    :param q: Signed distance from the segment start ``S1`` to the perpendicular
        foot ``Sp``, in metres (negative behind the segment).
    :param segment_length: Segment length ``λ``, in metres (``> 0``).
    :param scaled_distance_m: The scaled distance ``dλ`` (Appendix E), in metres
        (``> 0``).
    :return: The finite-segment correction ``ΔF``, in dB (``<= 0``, floored at
        −150 dB).
    :raises ValueError: If ``segment_length`` or ``scaled_distance_m`` is not
        positive.
    :raises TypeError: if ``q``, ``scaled_distance_m`` or ``segment_length`` is not a
        single number.
    """
    require_scalar(q, "q")
    require_scalar(segment_length, "segment_length")
    lam = float(segment_length)
    require_scalar(scaled_distance_m, "scaled_distance_m")
    dl = float(scaled_distance_m)
    if not (np.isfinite(lam) and lam > 0.0 and np.isfinite(dl) and dl > 0.0):
        msg = "'segment_length' and 'scaled_distance_m' must be positive."
        raise ValueError(msg)
    # Relative distances from the perpendicular foot Sp to the segment ends,
    # scaled by dλ: to the start S1 (−q) and to the end S2 (λ−q). The full
    # infinite path (α1→−∞, α2→+∞) then gives F=1, i.e. ΔF=0.
    a1 = -float(q) / dl
    a2 = (lam - float(q)) / dl
    frac = (
        a2 / (1.0 + a2**2) + np.arctan(a2) - a1 / (1.0 + a1**2) - np.arctan(a1)
    ) / np.pi
    if frac <= 0.0:
        return -150.0
    return float(max(10.0 * np.log10(frac), -150.0))


#: Reference specific acoustic impedance of the NPD (ANP) data, in N·s/m³
#: (Eq. 4-6). #: Air impedance at the standard atmosphere (δ = θ = 1), Eq. 4-7.
_ZC_REF = 409.81
_ZC_STD = 416.86
#: Standard mean-sea-level pressure (kPa) and temperature (°C) of ECAC Doc 29
#: Eq. 4-7.
_P0_KPA = 101.325
_T0_C = 15.0


def impedance_adjustment(
    *, temperature_c: float = _T0_C, static_pressure_kpa: float = _P0_KPA
) -> float:
    r"""Acoustic-impedance adjustment of the standard NPD data (Eq. 4-6/4-7).

    The ANP NPD levels are normalised to a reference specific acoustic impedance
    of 409.81 N·s/m³. At the aerodrome's temperature and pressure the air
    impedance is :math:`\rho c = 416.86 \cdot (\delta/\sqrt{\theta})` with
    :math:`\delta = p/p_0` and
    :math:`\theta = (T+273.15)/(T_0+273.15)`, and the adjustment
    :math:`10 \cdot \log_{10}(\rho c/409.81)` is
    added to the NPD levels. Under the standard atmosphere it is +0.074 dB.

    :param temperature_c: Aerodrome air temperature ``T``, in °C (default 15 °C).
    :param static_pressure_kpa: Aerodrome air pressure ``p``, in kPa (default 101.325 kPa).
    :return: The impedance adjustment, in dB (added to the NPD level).
    :raises ValueError: If the pressure is not positive, the temperature is at
        or below -273.15 degC, or either input is non-finite.
    :raises TypeError: if ``static_pressure_kpa`` or ``temperature_c`` is not a single
        number.
    """
    require_scalar(temperature_c, "temperature_c")
    t = float(temperature_c)
    require_scalar(static_pressure_kpa, "static_pressure_kpa")
    p = float(static_pressure_kpa)
    if not (np.isfinite(t) and np.isfinite(p) and p > 0.0):
        msg = "'static_pressure_kpa' must be positive and inputs finite."
        raise ValueError(msg)
    require_above_absolute_zero(t, "temperature_c")
    delta = p / _P0_KPA
    theta = (t + 273.15) / (_T0_C + 273.15)
    zc = _ZC_STD * delta / np.sqrt(theta)
    return float(10.0 * np.log10(zc / _ZC_REF))


@dataclass(frozen=True, kw_only=True)
class AerodromeAtmosphere(RichDisplay):
    """The aerodrome air the NPD levels are corrected to (Eq. 4-6/4-7).

    The two quantities :func:`impedance_adjustment` needs, at the standard
    atmosphere by default, so an event at reference conditions needs no
    atmosphere at all.

    The Doc 32 rotorcraft chain keeps its own
    :class:`~phonometry.aircraft.rotorcraft_noise.RotorcraftAtmosphere`
    instead of sharing this one: it propagates band by band, so it also needs
    the humidity and the absorption method, and its reference conditions are
    the ICAO 25 °C/70 % of the hemisphere database, not the 15 °C of Eq. 4-7.

    :ivar temperature_c: Aerodrome air temperature ``T``, in °C (default 15).
    :ivar static_pressure_kpa: Aerodrome air pressure ``p``, in kPa (default 101.325).
    """

    temperature_c: float = _T0_C
    static_pressure_kpa: float = _P0_KPA


#: The standard atmosphere (δ = θ = 1), the default of the event entry points.
#: One shared instance: the bundle is frozen, so it cannot be mutated by a call.
_STANDARD_ATMOSPHERE = AerodromeAtmosphere()


#: Normalising distance for the start-of-roll directivity scaling (762 m), Eq. 4-25.
_DSOR0_M = 762.0


def start_of_roll_directivity(
    azimuth_deg: float, distance_m: float, engine: Literal["jet", "turboprop"] = "jet"
) -> float:
    r"""Start-of-roll (ground-roll) directivity correction ``ΔSOR`` (Eq. 4-22/4-25).

    Behind a takeoff ground-roll segment, jet-exhaust noise radiates a lobed
    rearward pattern. ``ΔSOR`` adjusts the segment level relative to the level to
    the side of the start of roll, as a function of the azimuth ``ψ`` between the
    aircraft forward axis and the observer (Eq. 4-24a for turbofan jets, 4-24b for
    turboprops), scaled beyond 762 m by :math:`d_{\mathrm{SOR},0}/d_\mathrm{SOR}` (Eq. 4-25).
    It is only
    applied behind takeoff ground-roll segments
    (:math:`90^\circ \le \psi \le 180^\circ`); ahead of the
    aircraft (:math:`\psi < 90^\circ`) it is zero.

    :param azimuth_deg: Azimuth ``ψ`` from the forward axis to the observer, in
        degrees (:math:`\psi = \arccos(q/d_\mathrm{SOR})`, in ``[90, 180]`` behind
        the aircraft).
        Values below 90° return 0; values above 180° are clamped to 180°.
    :param distance_m: Distance ``dSOR`` from the observer to the segment start,
        in metres.
    :param engine: ``"jet"`` (turbofan, Eq. 4-24a) or ``"turboprop"`` (Eq. 4-24b).
    :return: The directivity correction ``ΔSOR``, in dB (added to the level).
    :raises ValueError: If ``engine`` is unknown or the inputs are invalid.
    :raises TypeError: if ``azimuth_deg`` or ``distance_m`` is not a single
        number, or ``engine`` is not a text.
    """
    require_scalar(azimuth_deg, "azimuth_deg")
    psi = float(azimuth_deg)
    require_scalar(distance_m, "distance_m")
    dsor = float(distance_m)
    if not (np.isfinite(psi) and np.isfinite(dsor) and dsor > 0.0):
        msg = "'distance_m' must be positive and inputs finite."
        raise ValueError(msg)
    key = require_choice(engine, "engine", ("jet", "turboprop"))
    if psi < _SOR_PSI_MIN_DEG:  # ahead of / abeam the aircraft: no rearward directivity
        return 0.0
    psi = min(psi, 180.0)
    if key == "jet":
        r = np.pi * psi / 180.0
        d0 = (
            2329.44
            - 8.0573 * psi
            + 11.51 * np.exp(r)
            - 3.4601 * psi / np.log(r)
            - 17403338.3 * np.log(r) / psi**2
        )
    else:
        d0 = (
            -34643.898
            + 30722161.987 / psi
            - 11491573930.510 / psi**2
            + 2349285669062.0 / psi**3
            - 283584441904272.0 / psi**4
            + 20227150391251300.0 / psi**5
            - 790084471305203000.0 / psi**6
            + 13050687178273800000.0 / psi**7
        )
    if dsor > _DSOR0_M:
        d0 *= _DSOR0_M / dsor
    return float(d0)


def _clean_table(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    name: str = "levels",
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """The NPD table read: its powers, its distances and the levels at each pair.

    :param name: The caller's name for *levels*, which a refusal gives.
    """
    p = real_array(powers, "powers").ravel()
    d = real_array(distances_m, "distances_m").ravel()
    lv = real_array(levels, name)
    # The fewest values the step below can work with, not a quantity.
    if p.size < 2 or d.size < 2:  # noqa: PLR2004
        msg = "'powers' and 'distances_m' must each have at least two values."
        raise ValueError(msg)
    if lv.shape != (p.size, d.size):
        msg = f"'{name}' must have shape (len(powers), len(distances_m))."
        raise ValueError(msg)
    if not (
        np.all(np.isfinite(p)) and np.all(np.isfinite(d)) and np.all(np.isfinite(lv))
    ):
        msg = f"'powers', 'distances_m' and '{name}' must be finite."
        raise ValueError(msg)
    if np.any(d <= 0.0):
        msg = "'distances_m' must be strictly positive (slant range in m)."
        raise ValueError(msg)
    if np.any(np.diff(p) <= 0.0):
        msg = "'powers' must be strictly increasing."
        raise ValueError(msg)
    if np.any(np.diff(d) <= 0.0):
        msg = "'distances_m' must be strictly increasing."
        raise ValueError(msg)
    return p, d, lv


def _interp_distance(
    logd_tab: NDArray[np.float64], row: NDArray[np.float64], logd: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Log-linear interpolation/extrapolation of one NPD row over distance (Eq. 4-4)."""
    idx = np.clip(np.searchsorted(logd_tab, logd) - 1, 0, logd_tab.size - 2)
    x0 = logd_tab[idx]
    x1 = logd_tab[idx + 1]
    y0 = row[idx]
    y1 = row[idx + 1]
    return np.asarray(y0 + (y1 - y0) / (x1 - x0) * (logd - x0), dtype=np.float64)


@dataclass(frozen=True)
class NPDLevelResult(OwnsArrays):
    """NPD event level over a distance sweep at one power (ECAC Doc 29).

    :ivar distances_m: Slant distances, in metres.
    :ivar levels: Interpolated event level per distance, in dB.
    :ivar power: The engine power setting queried.
    :ivar table_distances_m: The tabulated slant distances, in metres.
    :ivar table_levels: The tabulated levels at the queried power, in dB.
    """

    distances_m: NDArray[np.float64]
    levels: NDArray[np.float64]
    power: float
    table_distances_m: NDArray[np.float64]
    table_levels: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a curve whose levels do not run over the distances beside them.

        The figure draws two distance axes: the interpolated sweep, 200 points
        wide by default, and the tabulated points of the NPD table itself, ten
        of them in the ANP database. They are independent, so each level array
        is pinned to the
        distances it belongs with and never to the other's. Left unchecked, a
        level array of the wrong length reaches ``ax.plot`` as the y of an x it
        does not match, and matplotlib's complaint is about two shapes, naming
        neither the field nor which of the two axes it came from.

        :raises ValueError: if a level array disagrees with its own distances.
        """
        require_ranks(
            self, distances_m=1, levels=1, table_distances_m=1, table_levels=1
        )
        require_same_length(self, "distances_m", "levels", axis="query distance")
        require_same_length(
            self, "table_distances_m", "table_levels", axis="tabulated distance"
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the interpolated level versus slant distance (log axis).

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_npd_level

        return plot_npd_level(self, ax=ax, language=check_language(language), **kwargs)


@overload
def npd_level[S: RealScalar](
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: S,
) -> float: ...


@overload
def npd_level[V: RealValues](
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: V,
) -> NDArray[np.float64]: ...


@overload
def npd_level[A: NumericArrayLike](
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: A,
) -> float | NDArray[np.float64]: ...


def npd_level(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    distance_m: NumericArrayLike,
) -> float | NDArray[np.float64]:
    """Interpolated NPD event level ``L(P, d)`` (ECAC Doc 29 §4.2, Eqs. 4-3/4-4).

    Interpolates log-linearly in slant distance (Eq. 4-4) at the two bracketing
    tabulated powers, then linearly in power (Eq. 4-3). Queries outside the
    tabulated envelope are extrapolated from the terminal segments.

    :param powers: Tabulated engine power settings (1-D, strictly increasing).
    :param distances_m: Tabulated slant distances, in metres (1-D, strictly
        increasing, positive).
    :param levels: Tabulated event levels, shape ``(len(powers), len(distances))``,
        in dB.
    :param power: Query engine power setting ``P``, in the unit of ``powers``, read
        as given. Doc 29 Vol. 2 (5th ed.) §4.2 resets a negative thrust to one pound
        per engine before this lookup; :func:`event_level` does it with its
        ``min_power``.
    :param distance_m: Query slant distance(s) ``d``, in metres.
    :return: The interpolated event level per query distance, in dB. A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the table or inputs are invalid.
    :raises TypeError: if ``power`` is not a single number, or ``distance_m``,
        ``distances_m``, ``levels`` or ``powers`` holds a text or a value that is not a
        real number.
    :warns AirportNoiseWarning: if ``power`` lies outside ``powers`` and a level is
        more than 5 dB from the one at the nearest tabulated power (section 4.2).
    """
    p, d, lv = _clean_table(powers, distances_m, levels)
    pq, dq = _checked_query(power, distance_m)
    result = _npd_lookup(p, d, lv, pq, dq)
    _advise_on_lookup(p, d, lv, pq, dq, result)
    return as_float_or_array(result, like=(distance_m,))


def _checked_query(
    power: float, distance_m: NumericArrayLike
) -> tuple[float, NDArray[np.float64]]:
    """The power and the distances an NPD table is asked for, read and in range."""
    dq = np.atleast_1d(real_array(distance_m, "distance_m"))
    if dq.size == 0 or not np.all(np.isfinite(dq)) or np.any(dq <= 0.0):
        msg = "'distance_m' must be finite and strictly positive."
        raise ValueError(msg)
    require_scalar(power, "power")
    pq = float(power)
    if not np.isfinite(pq):
        msg = "'power' must be finite."
        raise ValueError(msg)
    return pq, dq


def _npd_lookup(
    p: NDArray[np.float64],
    d: NDArray[np.float64],
    lv: NDArray[np.float64],
    pq: float,
    dq: NDArray[np.float64],
) -> NDArray[np.float64]:
    """The level ``L(P, d)`` of Eqs. 4-3/4-4 from a table and a query already read."""
    return _npd_between(p, _npd_rows(d, lv, dq), pq)


def _npd_rows(
    d: NDArray[np.float64], lv: NDArray[np.float64], dq: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Every tabulated power row, log-linear in the distance (Eq. 4-4)."""
    logd_tab = np.log10(d)
    logdq = np.log10(dq)
    return np.array([_interp_distance(logd_tab, row, logdq) for row in lv])


def _npd_between(
    p: NDArray[np.float64], rows: NDArray[np.float64], pq: float
) -> NDArray[np.float64]:
    """Interpolate, or extrapolate, between the two rows about a power (Eq. 4-3)."""
    j = int(np.clip(np.searchsorted(p, pq) - 1, 0, p.size - 2))
    frac = (pq - p[j]) / (p[j + 1] - p[j])
    return np.asarray(rows[j] + (rows[j + 1] - rows[j]) * frac, dtype=np.float64)


#: Difference from the level at the end of the NPD table past which Doc 29 tells
#: users to be cautious of the power extrapolation, in dB (5th ed., Vol. 2,
#: section 4.2, folio 28).
_NPD_CAUTION_DB = 5.0

#: How the advisories name the NPD table that is being read: the ANP database
#: puts the aircraft and its power parameter here for the length of a call.
_NPD_TABLE_NAME: ContextVar[str] = ContextVar(
    "phonometry_npd_table_name", default="the NPD table"
)


@contextmanager
def _npd_table_named(name: str) -> Iterator[None]:
    """Name the NPD table in the advisories of the block, for a caller that knows it."""
    token = _NPD_TABLE_NAME.set(name)
    try:
        yield
    finally:
        _NPD_TABLE_NAME.reset(token)


def _held(power: float, p: NDArray[np.float64]) -> float:
    """The power held at the nearest end of the table, itself where it lies within."""
    return min(max(power, float(p[0])), float(p[-1]))


def _reaches_outside(powers: NDArray[np.float64], p: NDArray[np.float64]) -> bool:
    """Whether any of the powers lies outside the tabulated ones."""
    return bool(powers.min() < p[0] or powers.max() > p[-1])


def _past_the_caution(shift: NDArray[np.float64]) -> NDArray[np.bool_]:
    """Whether each difference from the envelope is more than the 5 dB of section 4.2."""
    return settled(np.abs(shift)) > _NPD_CAUTION_DB


def _may_pass_the_caution(
    pts: NDArray[np.float64],
    obs: NDArray[np.float64],
    tables: _NpdTables,
    *,
    maximum: bool,
) -> bool:
    r"""Whether holding the powers at the table can move an event by over 5 dB.

    A bound read at a dozen distances, so that no segment of the flights it
    clears is read at two powers. An event moves by no more than the segment that
    moves most. With the exposure and maximum levels of the table shifted by
    :math:`\Delta_E` and :math:`\Delta_m`, a segment moves by
    :math:`\Delta_E + k(\Delta_E - \Delta_m)`, where :math:`k` is the slope of
    the noise fraction (Eq. 4-20) against the scaled distance, both in
    decibels, and :math:`-1 \le k \le 3`: the fraction is the integral of
    :math:`2/(1+\alpha^2)^2` between the ends of the segment, whose slope is
    :math:`4\alpha^2/(1+\alpha^2) - 1` times itself. The two shifts are linear
    in the power past the end of the table and piecewise linear in the logarithm
    of the distance, so the extreme powers of the path, at the tabulated
    distances and at the furthest one a lookup can reach, hold their extremes.
    A power below the least one of ``tables`` is read there, and is bounded there.
    """
    p, d, le, lm, floor = tables
    read = pts[:, 3] if floor is None else np.maximum(pts[:, 3], floor)
    span = np.maximum(
        obs.max(axis=0) - pts[:, :3].min(axis=0),
        pts[:, :3].max(axis=0) - obs.min(axis=0),
    )
    reach = np.array([_NPD_FLOOR_M, max(float(np.linalg.norm(span)), _NPD_FLOOR_M)])
    at = np.concatenate((d, reach))
    for power in (float(read.min()), float(read.max())):
        end = _held(power, p)
        of_max = _npd_lookup(p, d, lm, power, at) - _npd_lookup(p, d, lm, end, at)
        bound = np.abs(of_max)
        if not maximum:
            of_sel = _npd_lookup(p, d, le, power, at) - _npd_lookup(p, d, le, end, at)
            bound = np.maximum(bound, np.abs(4.0 * of_sel - 3.0 * of_max))
        if _past_the_caution(bound).any():
            return True
    return False


def _shift_from_envelope(
    level: NDArray[np.float64], held: NDArray[np.float64]
) -> NDArray[np.float64]:
    """How far each level is from the one with the power held at the table, in dB.

    Two levels that are both without sound, or both past the largest number,
    say nothing of the power and count as no shift.
    """
    with np.errstate(invalid="ignore"):
        shift = level - held
    return np.where(np.isnan(shift), 0.0, shift)


def _warn_extrapolated(
    what: str, power: float, p: NDArray[np.float64], shift: float
) -> None:
    """Say how far a level is from the envelope, at which power and past which table.

    :param what: The level the advisory is about, up to "read at a power of".
    """
    side = "above" if settled(shift) > 0.0 else "below"
    msg = (
        f"{what} read at a power of {power:.6g}, and {_NPD_TABLE_NAME.get()} runs "
        f"from {p[0]:.6g} to {p[-1]:.6g}. The level is extrapolated, and is "
        f"{abs(shift):.1f} dB {side} the one with every power held at the end of the "
        "table; past 5 dB it may be unrealistic (ECAC Doc 29 Vol. 2 section 4.2). "
        "Check that the power is in the unit of the table."
    )
    warn_caller(msg, AirportNoiseWarning)


def _advise_on_lookup(
    p: NDArray[np.float64],
    d: NDArray[np.float64],
    lv: NDArray[np.float64],
    pq: float,
    dq: NDArray[np.float64],
    level: NDArray[np.float64],
) -> None:
    """Warn of an NPD level more than 5 dB from the end of its table (section 4.2)."""
    if p[0] <= pq <= p[-1]:
        return
    held = _npd_lookup(p, d, lv, _held(pq, p), dq)
    shift = _shift_from_envelope(level, held).ravel()
    worst = int(np.argmax(np.abs(shift)))
    if not _past_the_caution(shift).any():
        return
    _warn_extrapolated(
        f"the NPD level at {dq.ravel()[worst]:.6g} m is", pq, p, float(shift[worst])
    )


def npd_curve(
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    levels: NumericArrayLike,
    power: float,
    *,
    query_distances_m: NumericArrayLike | None = None,
) -> NPDLevelResult:
    """NPD event level over a distance sweep at one power setting.

    :param powers: Tabulated engine power settings.
    :param distances_m: Tabulated slant distances, in metres.
    :param levels: Tabulated event levels, shape ``(len(powers), len(distances))``.
    :param power: Query engine power setting.
    :param query_distances_m: Distances to evaluate, in metres; defaults to a log
        sweep across the tabulated envelope.
    :return: An :class:`NPDLevelResult`.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``power`` is not a single number, or ``distances_m``,
        ``levels``, ``powers`` or ``query_distances_m`` holds a text or a value that is
        not a real number.
    :warns AirportNoiseWarning: as :func:`npd_level` does, once for the whole curve.
    """
    p, d, lv = _clean_table(powers, distances_m, levels)
    if query_distances_m is None:
        dq = np.logspace(np.log10(d[0]), np.log10(d[-1]), 200)
    else:
        dq = np.atleast_1d(real_array(query_distances_m, "query_distances_m"))
    pq, dq = _checked_query(power, dq)
    level = _npd_lookup(p, d, lv, pq, dq)
    row = _npd_lookup(p, d, lv, pq, d)  # tabulated levels at the queried power
    curve = NPDLevelResult(
        distances_m=dq,
        levels=level,
        power=pq,
        table_distances_m=d,
        table_levels=row,
    )
    _advise_on_lookup(
        p, d, lv, pq, np.concatenate((dq, d)), np.concatenate((level, row))
    )
    return curve


# ===========================================================================
# Single-event flight-path calculation (ECAC Doc 29 §4.3-4.5)
# ===========================================================================

#: Reference speed 160 kt in m/s and the noise-fraction d0 = (2/π)·Vref·t0 (m).
_VREF_MS = 160.0 * 0.514444
_D0_M = (2.0 / np.pi) * _VREF_MS * 1.0
#: Recommended lower limit on NPD lookup distances, in metres (Doc 29 §4.2).
_NPD_FLOOR_M = 30.0


def _ground_track_offset(
    seg: NDArray[np.float64],
    s1: NDArray[np.float64],
    obs: NDArray[np.float64],
) -> float:
    """Horizontal perpendicular distance to the ground track (projected to z = 0)."""
    seg_g = seg.copy()
    seg_g[2] = 0.0
    gl = float(np.linalg.norm(seg_g))
    if gl <= 0.0:  # vertical ground track (degenerate): horizontal offset from s1
        return float(np.hypot(obs[0] - s1[0], obs[1] - s1[1]))
    ug = seg_g / gl
    og = obs - s1
    og[2] = 0.0
    return float(np.linalg.norm(og - np.dot(og, ug) * ug))


def _segment_angles(
    u: NDArray[np.float64],
    s1: NDArray[np.float64],
    obs: NDArray[np.float64],
    q: float,
    length: float,
    dp: float,
    lateral: float,
    z_foot: float,
    z_near: float,
    bank_deg: float,
) -> tuple[float, float]:
    r"""Elevation ``beta`` and depression ``phi`` for one segment, in degrees.

    §4.5.5 equivalent level path (Fig. 4-6): rotating the observer-segment
    triangle about the ground track makes the elevation of the perpendicular
    point :math:`\beta = \arccos(\ell/d_\mathrm{p})`, which differs from
    :math:`\operatorname{atan2}(z, \ell)` on inclined
    segments. Alongside the segment ``β`` uses that equivalent angle; behind or
    ahead it uses the nearest segment end over the same horizontal offset.
    The engine-installation depression angle
    :math:`\phi = \beta \pm \varepsilon` uses the equivalent
    angle of the perpendicular point on the EXTENDED line (Eq. 4-17): the sign
    is positive for observers to starboard (right of the flight direction) and
    negative for observers to port (§4.5.2), with the bank angle ``ε`` measured
    counter-clockwise about the roll axis (positive in a left turn, starboard
    wing up).
    """
    # Observer side: +1 to starboard (right of the flight direction, where the
    # z-component of the horizontal cross product u × (obs − s1) is negative),
    # −1 to port, 0 on the ground track (§4.5.2: φ = β + ε to starboard,
    # φ = β − ε to port).
    side = -float(np.sign(u[0] * (obs[1] - s1[1]) - u[1] * (obs[0] - s1[0])))
    if lateral <= 0.0:  # directly overhead: elevation/depression are ±90°
        beta = 90.0 if z_near >= 0.0 else -90.0
        return beta, (90.0 if z_foot >= 0.0 else -90.0) + side * real_number(
            bank_deg, "bank_deg"
        )
    eq_angle = (
        float(np.degrees(np.arccos(np.clip(lateral / dp, 0.0, 1.0))))
        if dp > 0.0
        else 90.0
    )
    eq_angle = eq_angle if z_foot >= 0.0 else -eq_angle
    if 0.0 <= q <= length:
        beta = eq_angle
    else:
        beta = float(np.degrees(np.arctan2(z_near, lateral)))
    phi = eq_angle + side * real_number(bank_deg, "bank_deg")
    return beta, phi


def _segment_geometry(
    s1: NDArray[np.float64],
    s2: NDArray[np.float64],
    obs: NDArray[np.float64],
    bank_deg: float = 0.0,
) -> tuple[float, float, float, float, float, float, float]:
    """Return ``(length, q, dp, ds, beta_deg, phi_deg, lateral_m)`` for a segment.

    ``s1``, ``s2`` and ``obs`` are 3-D points ``(x, y, z)`` (any consistent unit);
    the flight direction is ``s1 -> s2`` (ECAC Doc 29 Fig. 4-2). ``beta`` is the
    elevation angle for lateral attenuation (from the nearest actual segment
    point) and ``phi`` the depression angle for the engine-installation effect
    (from the perpendicular foot on the extended segment line), per §4.5.4-4.5.5.
    """
    seg = s2 - s1
    length = float(np.linalg.norm(seg))
    if length <= 0.0:  # degenerate (duplicate waypoints): caller skips it
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    u = seg / length
    q = float(np.dot(obs - s1, u))
    foot = s1 + q * u
    dp = float(np.linalg.norm(obs - foot))
    d1 = float(np.linalg.norm(obs - s1))
    d2 = float(np.linalg.norm(obs - s2))
    # Behind the segment, past it, or alongside it: the nearest actual point is
    # the near end, the far end or the perpendicular foot respectively.
    if q < 0.0:
        ds, near_z = d1, s1[2]
    elif q > length:
        ds, near_z = d2, s2[2]
    else:
        ds, near_z = dp, foot[2]
    lateral = _ground_track_offset(seg, s1, obs)
    z_foot = float(foot[2] - obs[2])
    z_near = float(near_z - obs[2])
    beta, phi = _segment_angles(
        u, s1, obs, q, length, dp, lateral, z_foot, z_near, bank_deg
    )
    return length, q, dp, ds, beta, phi, lateral


@dataclass(frozen=True)
class FlightSegmentState(OwnsArrays):
    r"""What each segment of a flight path is doing (§4.5.2/4.5.5-4.5.7).

    One entry per segment, so every field an ``N``-point path fills has length
    ``N-1``. Everything left unset describes an airborne, unbanked movement.

    :ivar ground_roll: Optional boolean mask marking takeoff ground-roll
        segments; these receive the start-of-roll directivity ``ΔSOR`` and
        reduced noise fraction behind the aircraft (§4.5.6-4.5.7).
    :ivar landing_roll: Optional boolean mask marking landing rollout
        segments; ahead of them the reduced fraction (Eq. 4-21b), the
        nearest-end lateral geometry and no directivity term apply
        (§4.5.5-4.5.6).
    :ivar bank: Optional per-segment bank angle ``ε`` in degrees, measured
        counter-clockwise about the roll axis (positive in a left turn,
        starboard wing up); the depression angle becomes
        :math:`\phi = \beta + \varepsilon` for observers to starboard (right)
        of the track and
        :math:`\phi = \beta - \varepsilon` for observers to port (§4.5.2).
    """

    _: KW_ONLY
    ground_roll: NDArray[np.bool_] | None = None
    landing_roll: NDArray[np.bool_] | None = None
    bank: NDArray[np.float64] | None = None

    if TYPE_CHECKING:

        def __init__(
            self,
            *,
            ground_roll: NumericArrayLike | None = None,
            landing_roll: NumericArrayLike | None = None,
            bank: NumericArrayLike | None = None,
        ) -> None: ...

    def __post_init__(self) -> None:
        """Hold each field read-only, and reject one segment count against another.

        A mask or a bank angle given as a list is held as the read-only array
        the event entry points read it as (``bool`` for a mask, ``float64``
        for an angle), so a list kept as given cannot be appended to after
        the bundle is built.

        All three say something about the same segments of one path, so a
        bundle whose fields disagree with each other is wrong for every path
        there is, not just for the one it is eventually passed with. The event
        entry points do compare each field against the path they were handed,
        but one at a time and only there, so the first field they happen to
        validate is the one blamed, and a bundle built once and reused across
        several paths is re-reported against each of them in turn. Checking
        here names the two fields that disagree, at the point where they were
        put together.

        The count is the number of values, not the shape they arrive in. Both
        entry points ravel these fields before they look at them, so a column
        of one value per segment is as good as a row and neither the check nor
        the reader has any business preferring one.

        :raises ValueError: if two of the fields cover different segment counts.
        """
        for name, dtype in (
            ("ground_roll", np.bool_),
            ("landing_roll", np.bool_),
            ("bank", np.float64),
        ):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(
                    self, name, read_only(np.asarray(value, dtype=dtype))
                )
        counts = {
            name: int(np.size(value))
            for name in ("ground_roll", "landing_roll", "bank")
            if (value := getattr(self, name)) is not None
        }
        require_equal_counts(type(self).__name__, counts, "segment")


#: An airborne, unbanked movement: the default of the event entry points (one
#: shared instance, as the bundle is frozen).
_AIRBORNE = FlightSegmentState()

#: The single-event level reported: "exposure" (SEL) or "maximum" (LAmax).
EventMetric = Literal["exposure", "maximum"]


#: The single-event levels :data:`EventMetric` names.
_METRICS: tuple[EventMetric, ...] = ("exposure", "maximum")


def _checked_metric(metric: object) -> EventMetric:
    """The requested event-level metric, as written."""
    return require_choice(metric, "metric", _METRICS)


@dataclass(frozen=True)
class FlyoverResult(OwnsArrays):
    """Single-event noise level of an aircraft movement at a receiver.

    :ivar level: The event level, in dB (SEL for ``metric="exposure"``, else the
        maximum level).
    :ivar metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
    :ivar segment_levels: Per-segment contribution, in dB.
    :ivar observer: Receiver position ``(x, y, z)``, in metres.
    """

    level: float
    metric: EventMetric
    segment_levels: NDArray[np.float64]
    observer: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Pin how many axes the event's two arrays have, and tie neither to the other.

        They measure different things: ``segment_levels`` runs over the
        segments of the flight path and ``observer`` over the three coordinates
        of one receiver. The two lengths coincide for the four-point path that
        happens to make three segments, and a check that read that coincidence
        as a shared axis would reject every path of any other length.

        The rank is worth pinning even so, though a second axis costs the two
        fields different things. On ``segment_levels`` it reaches the bar
        chart, which numbers one bar per entry and then hands those numbers and
        the two-dimensional heights to ``ax.bar``. Matplotlib refuses them
        there in one of two voices, depending on the shape: two shapes it
        cannot broadcast against each other for a grid of several columns, and
        a bar's line width that came out an array for a single column or row.
        Neither message names this result or the field that carried the extra
        axis. ``observer`` is read nowhere in the library, so nothing there
        refuses it at all; the extra axis rides out untouched to whatever the
        reader places on a map.

        ``metric`` is pinned to the two values the type states, because the
        figure asks only one question of it: ``== "exposure"``, and anything
        else falls into the LAmax branch. The entry points route every metric
        through ``_checked_metric``, so an unknown tag can only be written in
        by hand, and left unpinned it would not fail at all; it would label
        the y-axis and the total line of a rendered figure as a maximum level
        the result never claimed to hold.

        :raises ValueError: if either array has more than one axis, or
            ``metric`` is not ``"exposure"`` or ``"maximum"``.
        :raises TypeError: if ``metric`` is not a text.
        """
        require_ranks(self, segment_levels=1, observer=1)
        require_choice(self.metric, "metric", ("exposure", "maximum"))

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the per-segment contributions to the event level.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_flyover

        return plot_flyover(self, ax=ax, language=check_language(language), **kwargs)


def _checked_min_power(min_power: float | None) -> float | None:
    """The power a lower one is reset to (Doc 29 §4.2), or ``None`` for no reset."""
    if min_power is None:
        return None
    floor = real_number(min_power, "min_power")
    if not (np.isfinite(floor) and floor > 0.0):
        msg = "'min_power' must be positive and finite."
        raise ValueError(msg)
    return floor


def _validate_path(
    path: NumericArrayLike,
    floor: float | None,
) -> NDArray[np.float64]:
    """Coerce and validate a flight path to a finite ``(N, 5)`` array.

    A negative power passes only with a *floor* to reset it to.
    """
    pts = real_array(path, "path")
    # The number is a count of array axes, not a quantity.
    if pts.ndim != 2 or pts.shape[1] != 5 or pts.shape[0] < 2:  # noqa: PLR2004
        msg = "'path' must have shape (N, 5) with N >= 2 (x,y,z,power,speed)."
        raise ValueError(msg)
    if not np.all(np.isfinite(pts)):
        msg = "'path' must contain only finite values."
        raise ValueError(msg)
    if floor is None and np.any(pts[:, 3] < 0.0):
        msg = (
            "'path' power settings (column 4) must be non-negative unless "
            "'min_power' is given. ECAC Doc 29 Vol. 2 (5th ed.) section 4.2 "
            "resets a negative power to one pound of thrust per engine: pass that "
            "pound in the unit of 'powers', which is 1.0 where they are in pounds "
            "and 100 over the maximum static thrust in pounds where they are a "
            "percentage of it."
        )
        raise ValueError(msg)
    if np.any(pts[:, 4] < 0.0):
        msg = "'path' speeds (column 5) must be non-negative."
        raise ValueError(msg)
    return pts


def _validate_ground_roll(
    ground_roll: NDArray[np.bool_] | None,
    n_points: int,
) -> NDArray[np.bool_] | None:
    """Coerce and validate the ground-roll segment mask (length ``N-1``)."""
    if ground_roll is None:
        return None
    gr = np.asarray(ground_roll, dtype=bool).ravel()
    if gr.shape != (n_points - 1,):
        msg = f"'ground_roll' must have length {n_points - 1} (one per segment)."
        raise ValueError(msg)
    return gr


def _validate_bank(
    bank: NDArray[np.float64] | None,
    n_points: int,
) -> NDArray[np.float64] | None:
    """Coerce an optional per-segment bank-angle array (length ``N-1``)."""
    if bank is None:
        return None
    bk = real_array(bank, "bank").ravel()
    if bk.shape != (n_points - 1,):
        msg = f"'bank' must have length {n_points - 1} (one per segment)."
        raise ValueError(msg)
    return bk


def _attenuation_geometry(
    s1: NDArray[np.float64],
    s2: NDArray[np.float64],
    obs: NDArray[np.float64],
    q: float,
    length: float,
    beta: float,
    phi: float,
    lateral: float,
    key: str,
    *,
    roll_behind: bool,
    roll_ahead: bool,
) -> tuple[float, float, float]:
    r"""Lateral-attenuation and installation angles for one segment (§4.5.5).

    Returns ``(beta_att, ell_att, phi_att)``: the general equivalent-path
    values, or the nearest-end geometry (:math:`\beta_1 = \arcsin(z_1/d_1)`,
    :math:`l = OC_1 = \sqrt{d_1^2 - z_1^2}` and the d2/z2 analogues) for
    maximum-level
    metrics behind/ahead of the segment and for exposure metrics behind
    takeoff / ahead of landing ground roll.
    """
    behind, ahead = q < 0.0, q > length
    use_end = (key == "maximum" and (behind or ahead)) or roll_behind or roll_ahead
    if not use_end:
        return beta, lateral, phi
    end = s2 if ahead else s1
    d_end = float(np.linalg.norm(obs - end))
    z_end = float(end[2] - obs[2])
    if d_end <= 0.0:
        return 90.0, 0.0, 90.0
    beta_end = float(np.degrees(np.arcsin(np.clip(z_end / d_end, -1.0, 1.0))))
    oc = float(np.hypot(obs[0] - end[0], obs[1] - end[1]))
    return beta_end, oc, beta_end


def _segment_noise_fraction(
    q: float,
    length: float,
    d_lambda: float,
    *,
    roll_behind: bool,
    roll_ahead: bool,
) -> float:
    """Finite-segment fraction: general Eq. 4-20 or the reduced roll forms."""
    if roll_behind:
        return noise_fraction(0.0, length, d_lambda)  # Eq. 4-21a
    if roll_ahead:
        return noise_fraction(length, length, d_lambda)  # Eq. 4-21b
    return noise_fraction(q, length, d_lambda)  # Eq. 4-20


def _start_of_roll_correction(
    q: float,
    ds: float,
    engine: Literal["jet", "turboprop"],
    *,
    roll_behind: bool,
) -> float:
    """Start-of-roll directivity, zero away from the takeoff roll (Eq. 4-22/4-25)."""
    if not roll_behind:
        return 0.0
    azimuth_deg = float(np.degrees(np.arccos(np.clip(q / ds, -1.0, 1.0))))
    return start_of_roll_directivity(azimuth_deg, max(ds, 1e-9), engine)


def _npd_slant_distance(ds: float, dp: float, *, nearest: bool) -> float:
    """NPD lookup distance: to the ``nearest`` segment point, else perpendicular.

    The nearest point is that of a maximum level (Eq. 4-8) and of a runway roll.
    """
    return max(ds if nearest else dp, _NPD_FLOOR_M)


def _segment_speed(v1: float, v2: float, frac: float, *, on_roll: bool) -> float:
    """Mean segment speed, in m/s, for the duration correction (Eq. 4-13b)."""
    if on_roll:
        # Eq. 4-13b: runway segments use the arithmetic mean speed, regardless
        # of the observer position (V = 0 endpoints are legitimate at the very
        # start of the takeoff roll).
        v_seg = 0.5 * (v1 + v2)
    else:
        v_seg = float(np.sqrt(max(v1**2 + frac * (v2**2 - v1**2), 0.0)))
    if v_seg <= 0.0:
        msg = "segment with zero mean speed (stationary segment in 'path')."
        raise ValueError(msg)
    return v_seg


def _segment_power(
    p1: float,
    p2: float,
    frac: float | NDArray[np.float64],
    floor: float | None,
) -> NDArray[np.float64]:
    """Power of a segment at the fraction *frac* of its length (Eq. 4-12).

    The power varies linearly with time along the segment, and with distance as
    Eq. 3-2d says between two powers that are not negative. The 5th edition adds
    Eq. 3-2e to 3-2g (folio 20) for the ends that are, because a square root
    loses the sign. The power goes from here to the NPD table, so the reset of
    §4.2 (folio 28) comes last: "the minimum power should be reset to one pound
    per engine, before any extrapolation is performed". Footnote 13 of folio 20
    resets the ends in place of the interpolated value and calls the two
    equivalent; between two ends of opposite sign they are close and not equal,
    and the text is what is followed.
    """
    if p1 < 0.0 < p2:
        power = p1 + (p2 - p1) * np.sqrt(frac)  # Eq. 3-2f
    elif p2 < 0.0 < p1:
        power = p2 + (p1 - p2) * np.sqrt(1.0 - frac)  # Eq. 3-2g
    else:
        size = np.sqrt(np.maximum(p1**2 + frac * (p2**2 - p1**2), 0.0))
        power = -size if min(p1, p2) < 0.0 else size  # Eq. 3-2e, Eq. 3-2d
    return np.asarray(
        power if floor is None else np.maximum(power, floor), dtype=np.float64
    )


def _segment_powers(
    p1: float, p2: float, frac: float, tables: _NpdTables, *, compare: bool
) -> list[float]:
    """Power of a segment beside the observer, and with ``compare`` that one held.

    The second is given only where it differs: a power within the table is
    already the one held at its ends.
    """
    p = tables.powers
    power = float(_segment_power(p1, p2, frac, tables.floor))
    powers = [power]
    if compare and not p[0] <= power <= p[-1]:
        powers.append(_held(power, p))
    return powers


def _combine_segment_levels(seg_arr: NDArray[np.float64], key: str) -> float:
    """Event level from the segment contributions: the loudest, or their energy sum."""
    if seg_arr.size == 0:
        return float("-inf")
    if key == "maximum":
        return float(np.max(seg_arr))
    return float(10.0 * np.log10(np.sum(10.0 ** (seg_arr / 10.0))))


class _EventLevels(NamedTuple):
    """An event level, and what each segment that made it was read at.

    ``held`` is the level of each segment with its power held at the nearest end
    of the NPD table, the same as in ``segments`` where that was not asked for.
    """

    total: float
    segments: NDArray[np.float64]
    held: NDArray[np.float64]
    powers: list[float]


class _NpdTables(NamedTuple):
    """The SEL and LAmax tables of an event, over the powers and distances they share.

    ``floor`` is the least power they are read at (Doc 29 §4.2), where there is one.
    """

    powers: NDArray[np.float64]
    distances: NDArray[np.float64]
    sel: NDArray[np.float64]
    lmax: NDArray[np.float64]
    floor: float | None


class _EventSegment(NamedTuple):
    """What one segment adds to its NPD level at the observer, whatever its power."""

    q: float
    length: float
    dist: float
    roll_behind: bool
    roll_ahead: bool
    imp: float
    dv: float
    di: float
    lam_att: float
    sor: float


def _levels_at_powers(
    tables: _NpdTables, seg: _EventSegment, powers: list[float], *, maximum: bool
) -> list[float]:
    """Level of one segment (Eq. 4-8/4-9) at each of the powers given.

    The table is looked up at the distance once and read at every power.
    """
    p, d, le, lm, _ = tables
    dist = np.array([seg.dist])
    max_rows = _npd_rows(d, lm, dist)
    if maximum:
        return [
            float(_npd_between(p, max_rows, power)[0])
            + seg.imp
            + seg.di
            - seg.lam_att
            + seg.sor
            for power in powers
        ]
    sel_rows = _npd_rows(d, le, dist)
    levels = []
    for power in powers:
        le_d = float(_npd_between(p, sel_rows, power)[0])
        lm_d = float(_npd_between(p, max_rows, power)[0])
        df = _segment_noise_fraction(
            q=seg.q,
            length=seg.length,
            d_lambda=_D0_M * 10.0 ** ((le_d - lm_d) / 10.0),
            roll_behind=seg.roll_behind,
            roll_ahead=seg.roll_ahead,
        )
        levels.append(le_d + seg.imp + seg.dv + seg.di - seg.lam_att + df + seg.sor)
    return levels


def _event_level_core(
    pts: NDArray[np.float64],
    obs: NDArray[np.float64],
    tables: _NpdTables,
    vref: float,
    imp: float,
    mounting: Mounting,
    key: str,
    ground_roll: NDArray[np.bool_] | None = None,
    landing_roll: NDArray[np.bool_] | None = None,
    bank: NDArray[np.float64] | None = None,
    *,
    compare: bool,
) -> _EventLevels:
    """Segment loop and summation of :func:`event_level`.

    ``pts`` must be pre-validated and ``tables`` pre-cleaned. With
    ``compare`` a segment whose power lies outside the table is read at the
    nearest tabulated power too, which is the envelope section 4.2 compares an
    extrapolated level with. ``ground_roll`` marks takeoff ground-roll
    segments (start-of-roll directivity and reduced noise fraction behind the
    aircraft, Eq. 4-21a/4-22..4-25) and ``landing_roll`` marks landing rollout
    segments (reduced fraction Eq. 4-21b ahead, semi-circular directivity, no
    SOR); both use the §4.5.5 nearest-end lateral geometry and the Eq. 4-13b
    average segment speed. NPD lookups clamp to the recommended 30 m floor
    and to the least power of ``tables``, where there is one (Doc 29 §4.2).
    """
    maximum = key == "maximum"
    engine: Literal["jet", "turboprop"] = (
        "turboprop" if mounting == "propeller" else "jet"
    )
    n_segments = max(pts.shape[0] - 1, 0)
    # Unbanked flight is the default; resolving it once keeps the per-segment
    # loop (one pass per contour grid point) free of the None test.
    bank_deg = np.zeros(n_segments) if bank is None else bank
    seg_levels = []
    seg_held = []
    seg_powers = []
    for i in range(n_segments):
        s1, s2 = pts[i, :3], pts[i + 1, :3]
        p1, p2 = pts[i, 3], pts[i + 1, 3]
        v1, v2 = pts[i, 4], pts[i + 1, 4]
        eps = real_number(bank_deg[i], "bank_deg")
        length, q, dp, ds, beta, phi, lateral = _segment_geometry(
            s1, s2, obs, bank_deg=eps
        )
        if length <= 0.0:
            continue
        is_takeoff = ground_roll is not None and bool(ground_roll[i])
        is_landing = landing_roll is not None and bool(landing_roll[i])
        roll_behind = is_takeoff and q < 0.0  # behind the start of roll
        roll_ahead = is_landing and q > length  # ahead of the landing rollout
        beta_att, ell_att, phi_att = _attenuation_geometry(
            s1=s1,
            s2=s2,
            obs=obs,
            q=q,
            length=length,
            beta=beta,
            phi=phi,
            lateral=lateral,
            key=key,
            roll_behind=roll_behind,
            roll_ahead=roll_ahead,
        )
        frac = np.clip(q / length, 0.0, 1.0)
        at_observer = _EventSegment(
            q=q,
            length=length,
            dist=_npd_slant_distance(
                ds=ds, dp=dp, nearest=maximum or roll_behind or roll_ahead
            ),
            roll_behind=roll_behind,
            roll_ahead=roll_ahead,
            imp=imp,
            dv=0.0
            if maximum
            else duration_correction(
                vref, _segment_speed(v1, v2, frac, on_roll=is_takeoff or is_landing)
            ),
            di=engine_installation_correction(phi_att, mounting),
            lam_att=lateral_attenuation(beta_att, ell_att),
            sor=_start_of_roll_correction(
                q=q, ds=ds, engine=engine, roll_behind=roll_behind
            ),
        )
        powers = _segment_powers(p1, p2, frac, tables, compare=compare)
        levels = _levels_at_powers(tables, at_observer, powers, maximum=maximum)
        seg_levels.append(levels[0])
        seg_held.append(levels[-1])
        seg_powers.append(powers[0])

    seg_arr = np.asarray(seg_levels, dtype=np.float64)
    return _EventLevels(
        total=_combine_segment_levels(seg_arr, key),
        segments=seg_arr,
        held=np.asarray(seg_held, dtype=np.float64),
        powers=seg_powers,
    )


def _weightiest_power(event: _EventLevels) -> float:
    """The power of the segment that moves an event the most when it is held.

    Compared by energy, against the loudest segment of the two so that no level
    is too high for the exponential.
    """
    loudest = max(float(event.segments.max()), float(event.held.max()))
    moved = 10.0 ** ((event.segments - loudest) / 10.0) - 10.0 ** (
        (event.held - loudest) / 10.0
    )
    return event.powers[int(np.argmax(np.abs(moved)))]


def _advise_on_event(event: _EventLevels, key: str, p: NDArray[np.float64]) -> None:
    """Warn of an event more than 5 dB from the one with every power held (section 4.2)."""
    held = _combine_segment_levels(event.held, key)
    shift = _shift_from_envelope(np.array(event.total), np.array(held))
    if not _past_the_caution(shift).any():
        return
    _warn_extrapolated(
        "the event level at this receiver rests on a segment",
        _weightiest_power(event),
        p,
        float(shift),
    )


def _advise_on_contour(
    obs: NDArray[np.float64],
    shift: NDArray[np.float64],
    power: float,
    p: NDArray[np.float64],
) -> None:
    """Warn once of the grid points more than 5 dB from the power held (section 4.2)."""
    worst = int(np.argmax(np.abs(shift)))
    x, y = obs[worst, :2]
    moved = int(np.count_nonzero(_past_the_caution(shift)))
    _warn_extrapolated(
        f"{moved} of the {shift.size} grid points move by more than 5 dB where the "
        f"power is extrapolated; the furthest, x = {x:z.0f} m and y = {y:z.0f} m, "
        "rests on a segment",
        power,
        p,
        float(shift[worst]),
    )


def _npd_rows_grid(
    lv: NDArray[np.float64],
    logd_tab: NDArray[np.float64],
    j: NDArray[np.intp],
    dq: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """The tabulated rows ``j`` and ``j + 1`` at each observer's distance (Eq. 4-4).

    Same arithmetic as :func:`npd_level`, expression for expression, so the
    scalar and grid paths agree to machine precision; ``j`` and ``dq`` are 1-D
    arrays of equal length.
    """
    logdq = np.log10(dq)
    k = np.clip(np.searchsorted(logd_tab, logdq) - 1, 0, logd_tab.size - 2)
    x0, x1 = logd_tab[k], logd_tab[k + 1]
    row_j = lv[j, k] + (lv[j, k + 1] - lv[j, k]) / (x1 - x0) * (logdq - x0)
    row_j1 = lv[j + 1, k] + (lv[j + 1, k + 1] - lv[j + 1, k]) / (x1 - x0) * (logdq - x0)
    return row_j, row_j1


def _grid_segment_frame(
    s1: NDArray[np.float64],
    s2: NDArray[np.float64],
    u: NDArray[np.float64],
    length: float,
    obs: NDArray[np.float64],
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.bool_],
    NDArray[np.bool_],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Per-observer geometry of one segment, the array form of :func:`_segment_geometry`.

    Returns ``(q, dp, ds, behind, ahead, lateral, z_foot, z_near)`` with one
    entry per observer row of ``obs``.
    """
    q = (obs - s1) @ u
    foot = s1 + q[:, None] * u
    dp_ = np.linalg.norm(obs - foot, axis=1)
    behind, ahead = q < 0.0, q > length
    ds = np.where(
        behind,
        np.linalg.norm(obs - s1, axis=1),
        np.where(ahead, np.linalg.norm(obs - s2, axis=1), dp_),
    )
    # _ground_track_offset over all observers.
    seg_g = (s2 - s1).copy()
    seg_g[2] = 0.0
    gl = float(np.linalg.norm(seg_g))
    if gl > 0.0:
        ug = seg_g / gl
        og = obs - s1
        og[:, 2] = 0.0
        lateral = np.linalg.norm(og - np.outer(og @ ug, ug), axis=1)
    else:  # vertical ground track (degenerate)
        lateral = np.hypot(obs[:, 0] - s1[0], obs[:, 1] - s1[1])
    z_foot = foot[:, 2] - obs[:, 2]
    z_near = np.where(behind, s1[2], np.where(ahead, s2[2], foot[:, 2])) - obs[:, 2]
    return q, dp_, ds, behind, ahead, lateral, z_foot, z_near


def _grid_angles(
    u: NDArray[np.float64],
    s1: NDArray[np.float64],
    obs: NDArray[np.float64],
    dp_: NDArray[np.float64],
    lateral: NDArray[np.float64],
    z_foot: NDArray[np.float64],
    z_near: NDArray[np.float64],
    behind: NDArray[np.bool_],
    ahead: NDArray[np.bool_],
    eps: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """``beta``/``phi`` per observer (§4.5.2/4.5.5), array form of :func:`_segment_angles`."""
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(dp_ > 0.0, lateral / np.where(dp_ > 0.0, dp_, 1.0), 0.0)
        eq_angle = np.where(
            dp_ > 0.0, np.degrees(np.arccos(np.clip(ratio, 0.0, 1.0))), 90.0
        )
    eq_angle = np.where(z_foot >= 0.0, eq_angle, -eq_angle)
    beta = np.where(behind | ahead, np.degrees(np.arctan2(z_near, lateral)), eq_angle)
    # Observer side: +1 to starboard, −1 to port, 0 on the ground track
    # (§4.5.2: φ = β + ε to starboard, φ = β − ε to port).
    side = -np.sign(u[0] * (obs[:, 1] - s1[1]) - u[1] * (obs[:, 0] - s1[0]))
    phi = eq_angle + side * eps
    overhead = lateral <= 0.0
    beta = np.where(overhead, np.where(z_near >= 0.0, 90.0, -90.0), beta)
    phi = np.where(overhead, np.where(z_foot >= 0.0, 90.0, -90.0) + side * eps, phi)
    return beta, phi


def _grid_attenuation_geometry(
    s1: NDArray[np.float64],
    s2: NDArray[np.float64],
    obs: NDArray[np.float64],
    beta: NDArray[np.float64],
    phi: NDArray[np.float64],
    lateral: NDArray[np.float64],
    ahead: NDArray[np.bool_],
    use_end: NDArray[np.bool_],
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Nearest-end ``beta``/``l``/``phi`` (§4.5.5), array form of :func:`_attenuation_geometry`."""
    end = np.where(ahead[:, None], s2, s1)
    d_end = np.linalg.norm(obs - end, axis=1)
    z_end = end[:, 2] - obs[:, 2]
    degenerate = d_end <= 0.0
    with np.errstate(divide="ignore", invalid="ignore"):
        beta_end = np.degrees(
            np.arcsin(
                np.clip(
                    np.where(degenerate, 0.0, z_end / np.where(degenerate, 1.0, d_end)),
                    -1.0,
                    1.0,
                )
            )
        )
    beta_end = np.where(degenerate, 90.0, beta_end)
    oc = np.where(
        degenerate, 0.0, np.hypot(obs[:, 0] - end[:, 0], obs[:, 1] - end[:, 1])
    )
    return (
        np.where(use_end, beta_end, beta),
        np.where(use_end, oc, lateral),
        np.where(use_end, beta_end, phi),
    )


def _grid_lateral_attenuation(
    beta_att: NDArray[np.float64],
    ell_att: NDArray[np.float64],
) -> NDArray[np.float64]:
    """``Λ(β, ℓ)`` (Eq. 4-18/4-19), the array form of :func:`lateral_attenuation`."""
    gamma = np.where(
        ell_att <= _ELL_SAT_M, 1.089 * (1.0 - np.exp(-0.00274 * ell_att)), 1.0
    )
    lam = np.where(
        beta_att < 0.0,
        10.857,
        np.where(
            beta_att <= _BETA_CUTOFF_DEG,
            1.137 - 0.0229 * beta_att + 9.72 * np.exp(-0.142 * beta_att),
            0.0,
        ),
    )
    return np.asarray(gamma * lam, dtype=np.float64)


def _grid_installation(
    phi_att: NDArray[np.float64],
    mount_key: str,
) -> NDArray[np.float64]:
    """``ΔI(φ)`` (Eq. 4-15/4-16), the array form of :func:`engine_installation_correction`."""
    if mount_key == "propeller":
        return np.zeros_like(phi_att, dtype=np.float64)
    a_i, b_i, c_i = _INSTALLATION[mount_key]
    phi_eff = np.radians(np.maximum(phi_att, 0.0))
    num = (a_i * np.cos(phi_eff) ** 2 + np.sin(phi_eff) ** 2) ** b_i
    den = c_i * np.sin(2.0 * phi_eff) ** 2 + np.cos(2.0 * phi_eff) ** 2
    return np.asarray(10.0 * np.log10(num / den), dtype=np.float64)


def _grid_sor(
    q: NDArray[np.float64],
    ds: NDArray[np.float64],
    roll_behind: NDArray[np.bool_],
    *,
    engine_jet: bool,
) -> NDArray[np.float64]:
    """``ΔSOR`` (Eq. 4-22..4-25), the array form of :func:`start_of_roll_directivity`."""
    with np.errstate(divide="ignore", invalid="ignore"):
        psi = np.degrees(
            np.arccos(np.clip(q / np.where(ds > 0.0, ds, 1e-9), -1.0, 1.0))
        )
    psi_c = np.clip(psi, 90.0, 180.0)
    if engine_jet:
        r = np.pi * psi_c / 180.0
        d0 = (
            2329.44
            - 8.0573 * psi_c
            + 11.51 * np.exp(r)
            - 3.4601 * psi_c / np.log(r)
            - 17403338.3 * np.log(r) / psi_c**2
        )
    else:
        d0 = (
            -34643.898
            + 30722161.987 / psi_c
            - 11491573930.510 / psi_c**2
            + 2349285669062.0 / psi_c**3
            - 283584441904272.0 / psi_c**4
            + 20227150391251300.0 / psi_c**5
            - 790084471305203000.0 / psi_c**6
            + 13050687178273800000.0 / psi_c**7
        )
    dsor = np.maximum(ds, 1e-9)
    d0 = np.where(dsor > _DSOR0_M, d0 * (_DSOR0_M / dsor), d0)
    return np.asarray(
        np.where(roll_behind & (psi >= _SOR_PSI_MIN_DEG), d0, 0.0), dtype=np.float64
    )


def _grid_noise_fraction(
    q: NDArray[np.float64],
    length: float,
    d_lambda: NDArray[np.float64],
    roll_behind: NDArray[np.bool_],
    roll_ahead: NDArray[np.bool_],
) -> NDArray[np.float64]:
    """``ΔF`` (Eq. 4-20/4-21a/4-21b), the array form of :func:`_segment_noise_fraction`."""
    qf = np.where(roll_behind, 0.0, np.where(roll_ahead, length, q))
    a1 = -qf / d_lambda
    a2 = (length - qf) / d_lambda
    frac = (
        a2 / (1.0 + a2**2) + np.arctan(a2) - a1 / (1.0 + a1**2) - np.arctan(a1)
    ) / np.pi
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.asarray(
            np.where(
                frac <= 0.0,
                -150.0,
                np.maximum(10.0 * np.log10(np.where(frac > 0.0, frac, 1.0)), -150.0),
            ),
            dtype=np.float64,
        )


class _GridContext(NamedTuple):
    """Per-call constants of the vectorised contour kernel."""

    obs: NDArray[np.float64]
    p: NDArray[np.float64]
    le: NDArray[np.float64]
    lm: NDArray[np.float64]
    logd_tab: NDArray[np.float64]
    vref: float
    imp: float
    mount_key: str
    engine_jet: bool
    maximum: bool
    floor: float | None


class _GridSegment(NamedTuple):
    """What one segment adds to its NPD level at each observer, whatever its power."""

    q: NDArray[np.float64]
    length: float
    dist: NDArray[np.float64]
    roll_behind: NDArray[np.bool_]
    roll_ahead: NDArray[np.bool_]
    dv: NDArray[np.float64] | float
    di: NDArray[np.float64]
    lam_att: NDArray[np.float64]
    sor: NDArray[np.float64] | float


def _grid_levels_at_powers(
    ctx: _GridContext, seg: _GridSegment, powers: tuple[NDArray[np.float64], ...]
) -> list[NDArray[np.float64]]:
    """Per-observer level of one segment (Eq. 4-8/4-9) at each of the powers given.

    The first is the power the segment has beside each observer and any other is
    that one held at the table, which Eq. 4-3 reads between the same two rows, so
    the distances are looked up once.
    """
    j = np.clip(np.searchsorted(ctx.p, powers[0]) - 1, 0, ctx.p.size - 2)
    p0, p1 = ctx.p[j], ctx.p[j + 1]
    max_rows = _npd_rows_grid(ctx.lm, ctx.logd_tab, j, seg.dist)
    sel_rows = (
        max_rows if ctx.maximum else _npd_rows_grid(ctx.le, ctx.logd_tab, j, seg.dist)
    )
    levels = []
    for power in powers:
        frac = (power - p0) / (p1 - p0)
        lm_d = max_rows[0] + (max_rows[1] - max_rows[0]) * frac
        if ctx.maximum:
            levels.append(lm_d + ctx.imp + seg.di - seg.lam_att + seg.sor)
            continue
        le_d = sel_rows[0] + (sel_rows[1] - sel_rows[0]) * frac
        d_lambda = _D0_M * 10.0 ** ((le_d - lm_d) / 10.0)
        df = _grid_noise_fraction(
            seg.q, seg.length, d_lambda, seg.roll_behind, seg.roll_ahead
        )
        levels.append(le_d + ctx.imp + seg.dv + seg.di - seg.lam_att + df + seg.sor)
    return levels


def _grid_duration(
    ctx: _GridContext,
    v1: float,
    v2: float,
    frac: NDArray[np.float64],
    *,
    on_roll: bool,
) -> NDArray[np.float64]:
    """``ΔV`` (Eq. 4-13b/4-14), the array form of :func:`duration_correction`."""
    if on_roll:
        # Eq. 4-13b: runway segments use the arithmetic mean speed.
        v_seg = np.full(frac.shape, 0.5 * (v1 + v2))
    else:
        v_seg = np.sqrt(np.maximum(v1**2 + frac * (v2**2 - v1**2), 0.0))
    if np.any(v_seg <= 0.0):
        msg = "segment with zero mean speed (stationary segment in 'path')."
        raise ValueError(msg)
    return np.asarray(10.0 * np.log10(ctx.vref / v_seg), dtype=np.float64)


def _grid_segment_level(
    ctx: _GridContext,
    seg_pts: NDArray[np.float64],
    eps: float,
    *,
    is_takeoff: bool,
    is_landing: bool,
    compare: bool,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Per-observer event level of one non-degenerate segment (Eq. 4-8/4-9).

    Assembles the NPD baseline and every correction through the ``_grid_*``
    helpers, mirroring one iteration of the scalar :func:`_event_level_core`
    loop expression for expression. Returns that level and, with ``compare``,
    the one with the power held at the nearest end of the NPD table; it is the
    same array without, or where the segment never leaves the table.
    """
    s1, s2 = seg_pts[0, :3], seg_pts[1, :3]
    seg = s2 - s1
    length = float(np.linalg.norm(seg))
    u = seg / length
    obs = ctx.obs
    q, dp_, ds, behind, ahead, lateral, z_foot, z_near = _grid_segment_frame(
        s1, s2, u, length, obs
    )
    beta, phi = _grid_angles(
        u, s1, obs, dp_, lateral, z_foot, z_near, behind, ahead, eps
    )
    roll_behind = behind & is_takeoff
    roll_ahead = ahead & is_landing
    use_end = roll_behind | roll_ahead
    if ctx.maximum:
        use_end = use_end | behind | ahead
    beta_att, ell_att, phi_att = _grid_attenuation_geometry(
        s1, s2, obs, beta, phi, lateral, ahead, use_end
    )
    frac = np.clip(q / length, 0.0, 1.0)
    p1, p2 = seg_pts[0, 3], seg_pts[1, 3]
    p_seg = _segment_power(p1, p2, frac, ctx.floor)
    at_observers = _GridSegment(
        q=q,
        length=length,
        dist=np.maximum(np.where(use_end, ds, dp_), _NPD_FLOOR_M),
        roll_behind=roll_behind,
        roll_ahead=roll_ahead,
        dv=0.0
        if ctx.maximum
        else _grid_duration(
            ctx, seg_pts[0, 4], seg_pts[1, 4], frac, on_roll=is_takeoff or is_landing
        ),
        di=_grid_installation(phi_att, ctx.mount_key),
        lam_att=_grid_lateral_attenuation(beta_att, ell_att),
        sor=_grid_sor(q=q, ds=ds, roll_behind=roll_behind, engine_jet=ctx.engine_jet)
        if is_takeoff
        else 0.0,
    )
    if not compare or not _reaches_outside(seg_pts[:, 3], ctx.p):
        (level,) = _grid_levels_at_powers(ctx, at_observers, (p_seg,))
        return level, level
    powers = (p_seg, np.clip(p_seg, ctx.p[0], ctx.p[-1]))
    level, held = _grid_levels_at_powers(ctx, at_observers, powers)
    return level, held


def _grid_add(
    total: NDArray[np.float64], level: NDArray[np.float64], *, maximum: bool
) -> NDArray[np.float64]:
    """One more segment in the running maximum, or in the running energy."""
    if maximum:
        return np.maximum(total, level)
    return np.asarray(total + 10.0 ** (level / 10.0), dtype=np.float64)


def _grid_total(total: NDArray[np.float64], *, maximum: bool) -> NDArray[np.float64]:
    """The event level the segments of :func:`_grid_add` came to."""
    if maximum:
        return total
    with np.errstate(divide="ignore"):
        return np.asarray(10.0 * np.log10(total), dtype=np.float64)


def _grid_event_levels(
    pts: NDArray[np.float64],
    obs: NDArray[np.float64],
    tables: _NpdTables,
    vref: float,
    imp: float,
    mounting: Mounting,
    key: str,
    ground_roll: NDArray[np.bool_] | None = None,
    landing_roll: NDArray[np.bool_] | None = None,
    bank: NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Vectorised counterpart of :func:`_event_level_core` over many observers.

    ``obs`` has shape ``(G, 3)``; returns the event level per observer, shape
    ``(G,)``, and the level with every power held at the ends of the NPD table,
    which is the same array where the two cannot be 5 dB apart. One pass per segment
    with every quantity broadcast over the observers through
    :func:`_grid_segment_level` and the ``_grid_*`` helpers,
    each of which mirrors its scalar counterpart expression for expression, so
    both paths agree to machine precision; the golden baseline and the
    scalar-equivalence test guard that.
    """
    require_scalar(vref, "vref")
    mount_key = require_choice(mounting, "mounting", _MOUNTINGS)
    if not (np.isfinite(vref) and vref > 0.0):
        msg = "'reference_speed_m_s' must be positive."
        raise ValueError(msg)
    maximum = key == "maximum"
    ctx = _GridContext(
        obs,
        tables.powers,
        tables.sel,
        tables.lmax,
        np.log10(tables.distances),
        vref,
        imp,
        mount_key,
        mount_key not in ("propeller", "prop"),
        maximum,
        tables.floor,
    )
    compare = _may_pass_the_caution(pts, obs, tables, maximum=maximum)
    # No segment at all leaves the level at minus infinity either way.
    total = np.full(obs.shape[0], -np.inf if maximum else 0.0)
    held_total = total
    for i in range(pts.shape[0] - 1):
        if float(np.linalg.norm(pts[i + 1, :3] - pts[i, :3])) <= 0.0:
            continue  # degenerate (duplicate waypoints): skip
        eps = real_number(bank[i], "bank") if bank is not None else 0.0
        level, held = _grid_segment_level(
            ctx=ctx,
            seg_pts=pts[i : i + 2],
            eps=eps,
            is_takeoff=ground_roll is not None and bool(ground_roll[i]),
            is_landing=landing_roll is not None and bool(landing_roll[i]),
            compare=compare,
        )
        total = _grid_add(total, level, maximum=maximum)
        if compare:
            held_total = _grid_add(held_total, held, maximum=maximum)
    levels = _grid_total(total, maximum=maximum)
    if not compare:
        return levels, levels
    return levels, _grid_total(held_total, maximum=maximum)


def event_level(
    path: NumericArrayLike,
    observer: NumericArrayLike,
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    exposure_levels: NumericArrayLike,
    max_levels: NumericArrayLike,
    *,
    reference_speed_m_s: float = _VREF_MS,
    mounting: Mounting = "wing",
    metric: EventMetric = "exposure",
    atmosphere: AerodromeAtmosphere = _STANDARD_ATMOSPHERE,
    segments: FlightSegmentState = _AIRBORNE,
    min_power: float | None = None,
) -> FlyoverResult:
    r"""Single-event noise level of a flight path at a receiver (ECAC Doc 29).

    Assembles the segment event levels (Eq. 4-8/4-9), the NPD baseline plus the
    duration, engine-installation, lateral-attenuation and finite-segment
    (noise-fraction) corrections, and the start-of-roll directivity behind takeoff
    ground-roll segments, and combines them into the exposure level ``SEL``
    (energy sum, Eq. 4-11) or the maximum level (Eq. 4-10).

    :param path: Flight-path points, shape ``(N, 5)``: columns ``x, y, z`` (m),
        engine power setting, in the unit of ``powers``, and speed (m/s).
        ``N-1`` segments are formed.
    :param observer: Receiver position ``(x, y, z)``, in metres.
    :param powers: NPD tabulated power settings.
    :param distances_m: NPD tabulated slant distances, in metres.
    :param exposure_levels: NPD exposure (SEL) levels, shape ``(P, D)``.
    :param max_levels: NPD maximum levels, shape ``(P, D)``.
    :param reference_speed_m_s: NPD reference speed, in m/s (default 160 kt).
    :param mounting: Engine mounting (``"wing"``/``"fuselage"``/``"propeller"``).
    :param metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
    :param atmosphere: Aerodrome air temperature and pressure, an
        :class:`AerodromeAtmosphere` (default: the standard atmosphere); they
        set the impedance adjustment.
    :param segments: What each segment is doing, a
        :class:`FlightSegmentState` (default: airborne and unbanked): the
        takeoff ground-roll and landing-rollout masks and the per-segment bank
        angle.
    :param min_power: One pound of thrust per engine in the unit of
        ``powers``. The performance model of Appendix B can give a negative
        thrust, at idle or where a step slows the aircraft faster than it would
        slow with no thrust, and Doc 29 Vol. 2 (5th ed.) §4.2 resets a power
        below that pound to it before the table is read: ``1.0`` for a table in
        pounds, ``100.0 / max_static_thrust_lb`` for one in percent of the
        maximum static thrust. The power is first interpolated along the
        segment with its sign (Eq. 3-2d to 3-2g). ``None`` (default) resets
        nothing and refuses a negative power, since the unit of ``powers`` is
        not known here.
    :return: A :class:`FlyoverResult`. If every segment is degenerate
        (zero length) the level is ``-inf``.
    :raises ValueError: If the inputs are invalid, a negative power without a
        ``min_power`` included.
    :raises TypeError: if ``metric`` or ``mounting`` is not a text, or ``distances_m``,
        ``exposure_levels``, ``max_levels``, ``observer``, ``path`` or ``powers`` holds
        a text or a value that is not a real number.
        ``reference_speed_m_s`` and ``min_power`` are refused the same way
        when they are not one real number.
    :warns AirportNoiseWarning: if powers outside ``powers`` put the level more than
        5 dB from the one with every power held at the nearest end of the table
        (section 4.2), a power below ``min_power`` read at it in both. A segment read
        far outside the table that adds little to the event is not told of.
    """
    floor = _checked_min_power(min_power)
    pts = _validate_path(path, floor)
    obs = real_array(observer, "observer").ravel()
    if obs.shape != (3,) or not np.all(np.isfinite(obs)):
        msg = "'observer' must be a finite (x, y, z) point."
        raise ValueError(msg)
    key = _checked_metric(metric)
    require_choice(mounting, "mounting", _MOUNTINGS)
    gr = _validate_ground_roll(segments.ground_roll, pts.shape[0])
    lr = _validate_ground_roll(segments.landing_roll, pts.shape[0])
    bk = _validate_bank(segments.bank, pts.shape[0])
    p, d, le = _clean_table(powers, distances_m, exposure_levels, "exposure_levels")
    _, _, lm = _clean_table(powers, distances_m, max_levels, "max_levels")
    imp = impedance_adjustment(
        temperature_c=atmosphere.temperature_c,
        static_pressure_kpa=atmosphere.static_pressure_kpa,
    )

    vref = real_number(reference_speed_m_s, "reference_speed_m_s")
    tables = _NpdTables(p, d, le, lm, floor)
    compare = _may_pass_the_caution(pts, obs[None, :], tables, maximum=key == "maximum")
    event = _event_level_core(
        pts,
        obs,
        tables,
        vref,
        imp,
        mounting,
        key,
        gr,
        lr,
        bk,
        compare=compare,
    )
    result = FlyoverResult(
        level=event.total, metric=key, segment_levels=event.segments, observer=obs
    )
    if compare:
        _advise_on_event(event, key, p)
    return result


@dataclass(frozen=True)
class NoiseContourResult(OwnsArrays):
    """Single-event noise level over a ground grid (ECAC Doc 29).

    :ivar x: Grid x coordinates, in metres.
    :ivar y: Grid y coordinates, in metres.
    :ivar levels: Event level over the grid ``(len(y), len(x))``, in dB.
    :ivar metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
    """

    x: NDArray[np.float64]
    y: NDArray[np.float64]
    levels: NDArray[np.float64]
    metric: EventMetric

    def __post_init__(self) -> None:
        """Reject a contour whose level grid does not match the axes beside it.

        ``contourf`` is handed ``x``, ``y`` and the grid together and reads the
        grid as ``(len(y), len(x))``. A grid off by a row or a column does
        reach it and does fail there, but as a ``TypeError`` out of the drawing
        code, comparing a bare length with a count of rows and naming neither
        this result nor the field that fell short. The two axes are pinned
        separately because they are independent: a sweep asks for as many x as
        it likes and as many y, and one count over both would reject every grid
        that is not square.

        ``metric`` is pinned for the same reason as on
        :class:`FlyoverResult`: the colorbar reads it as ``== "exposure"``
        with LAmax as the fallback, so an unknown tag would label a rendered
        contour map with a metric the grid was never computed in.

        :raises ValueError: if the level grid disagrees with the x or y axis,
            or ``metric`` is not ``"exposure"`` or ``"maximum"``.
        :raises TypeError: if ``metric`` is not a text.
        """
        require_ranks(self, x=1, y=1, levels=2)
        require_same_length(self, "y", ("levels", 0), axis="grid row")
        require_same_length(self, "x", ("levels", 1), axis="grid column")
        require_choice(self.metric, "metric", ("exposure", "maximum"))

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot filled noise contours over the ground plane.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_noise_contour

        return plot_noise_contour(
            self, ax=ax, language=check_language(language), **kwargs
        )


def noise_contour(
    path: NumericArrayLike,
    powers: NumericArrayLike,
    distances_m: NumericArrayLike,
    exposure_levels: NumericArrayLike,
    max_levels: NumericArrayLike,
    *,
    x: NumericArrayLike,
    y: NumericArrayLike,
    reference_speed_m_s: float = _VREF_MS,
    mounting: Mounting = "wing",
    metric: EventMetric = "exposure",
    atmosphere: AerodromeAtmosphere = _STANDARD_ATMOSPHERE,
    segments: FlightSegmentState = _AIRBORNE,
    min_power: float | None = None,
) -> NoiseContourResult:
    """Single-event noise level over a ground grid (ECAC Doc 29 contour).

    Evaluates :func:`event_level` at every grid point ``(xi, yj, 0)``.

    :param path: Flight-path points, shape ``(N, 5)`` (see :func:`event_level`).
    :param powers: NPD tabulated power settings.
    :param distances_m: NPD tabulated slant distances, in metres.
    :param exposure_levels: NPD exposure (SEL) levels, shape ``(P, D)``.
    :param max_levels: NPD maximum levels, shape ``(P, D)``.
    :param x: Grid x coordinates, in metres.
    :param y: Grid y coordinates, in metres.
    :param reference_speed_m_s: NPD reference speed, in m/s.
    :param mounting: Engine mounting. One of ``"wing"``, ``"fuselage"`` or
        ``"propeller"``.
    :param metric: ``"exposure"`` (SEL) or ``"maximum"`` (LAmax).
    :param atmosphere: Aerodrome air temperature and pressure, an
        :class:`AerodromeAtmosphere` (impedance adjustment).
    :param segments: What each segment is doing, a
        :class:`FlightSegmentState` (see :func:`event_level`).
    :param min_power: One pound of thrust per engine in the unit of
        ``powers``, which a lower power is reset to (see :func:`event_level`);
        ``None`` (default) refuses a negative power.
    :return: A :class:`NoiseContourResult`.
    :raises ValueError: If the inputs are invalid, a negative power without a
        ``min_power`` included.
    :raises TypeError: if ``metric`` or ``mounting`` is not a text, or ``distances_m``,
        ``exposure_levels``, ``max_levels``, ``path``, ``powers``, ``x`` or ``y`` holds
        a text or a value that is not a real number.
        ``reference_speed_m_s`` and ``min_power`` are refused the same way
        when they are not one real number.
    :warns AirportNoiseWarning: as :func:`event_level` does, once for the whole grid,
        with how many of its points are more than 5 dB away and the furthest.
    """
    gx = real_array(x, "x").ravel()
    gy = real_array(y, "y").ravel()
    # The fewest values the step below can work with, not a quantity.
    if gx.size < 2 or gy.size < 2:  # noqa: PLR2004
        msg = "'x' and 'y' must each have at least two grid points."
        raise ValueError(msg)
    # Validate and clean the shared inputs once, not per grid point.
    floor = _checked_min_power(min_power)
    pts = _validate_path(path, floor)
    key = _checked_metric(metric)
    gr = _validate_ground_roll(segments.ground_roll, pts.shape[0])
    lr = _validate_ground_roll(segments.landing_roll, pts.shape[0])
    bk = _validate_bank(segments.bank, pts.shape[0])
    p, d, le = _clean_table(powers, distances_m, exposure_levels, "exposure_levels")
    _, _, lm = _clean_table(powers, distances_m, max_levels, "max_levels")
    vref = real_number(reference_speed_m_s, "reference_speed_m_s")
    imp = impedance_adjustment(
        temperature_c=atmosphere.temperature_c,
        static_pressure_kpa=atmosphere.static_pressure_kpa,
    )
    # One vectorised pass per flight-path segment over the whole grid (the
    # per-point scalar loop is O(grid × segments) Python calls; this is
    # numerically identical, see _grid_event_levels).
    xx, yy = np.meshgrid(gx, gy)
    obs = np.zeros((xx.size, 3))
    obs[:, 0] = xx.ravel()
    obs[:, 1] = yy.ravel()
    tables = _NpdTables(p, d, le, lm, floor)
    levels, held = _grid_event_levels(
        pts, obs, tables, vref, imp, mounting, key, gr, lr, bk
    )
    contour = NoiseContourResult(
        x=gx,
        y=gy,
        levels=levels.reshape(gy.size, gx.size),
        metric=key,
    )
    shift = _shift_from_envelope(levels, held)
    worst = int(np.argmax(np.abs(shift)))
    if _past_the_caution(shift).any():
        furthest = _event_level_core(
            pts,
            obs[worst],
            tables,
            vref,
            imp,
            mounting,
            key,
            gr,
            lr,
            bk,
            compare=True,
        )
        _advise_on_contour(obs, shift, _weightiest_power(furthest), p)
    return contour
