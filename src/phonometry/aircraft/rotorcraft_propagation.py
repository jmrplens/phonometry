#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Rotorcraft propagation, ground effect and screening (ECAC Doc 32 / NORAH2).

Between the noise hemisphere that describes a helicopter and the receiver on the
ground lies the path, and the path knows nothing about rotorcraft. The ECAC
Doc 32 propagation chain
:math:`\Delta L_p = \Delta L_\mathrm{s} + \Delta L_\mathrm{a} + \Delta L_\mathrm{g}` adds spherical
spreading, atmospheric absorption and the ground effect of a point source over
an impedance plane; the NORAH2 guidance extends that last term to real terrain,
where a fitted mean ground plane replaces the flat ground and a blocked line of
sight becomes diffraction. Every function here takes a geometry and a spectrum;
:mod:`~phonometry.aircraft.rotorcraft_noise` holds the hemisphere source and the
event chain that call them.

This module provides the propagation primitives of the method (clean-room, from
the NORAH2 guidance SC01.D1.5d, the basis of ECAC Doc 32):

* :func:`spherical_spreading_adjustment`:
  :math:`\Delta L_\mathrm{s} = -20 \cdot \log_{10}(r/60)` (Eq. 24).
* :func:`atmospheric_adjustment`: the band attenuation the SAE method of
  Rickley et al. infers from the pure-tone
  :math:`\alpha(f) \cdot (r - 60)` (Eq. 26/27), with the ISO 9613-1 coefficient
  of :func:`~phonometry.environment.propagation.air_absorption.air_attenuation`.
* :func:`ground_effect_adjustment`: ``ΔLg`` for a point source over an impedance
  plane (Chien-Soroka, Eq. 28-35) with the Delany-Bazley one-parameter impedance
  and the CNOSSOS flow-resistivity classes.
* :func:`mean_ground_plane`: the least-squares plane through a terrain section
  (Eq. 36-40), whose equivalent orthogonal heights carry a varying profile into
  the flat-ground equations.
* :func:`mean_flow_resistivity`: the log-mean flow resistivity of a path that
  crosses several ground types (Eq. 41).
* :func:`diffraction_attenuation`: the pure diffraction attenuation ``ΔLd`` of
  a path difference (Eq. 42-44).
* :func:`terrain_screening_adjustment`: the combined ground-and-screening
  adjustment over a vertical section (§A.4.4-A.4.5, Eq. 45-47): the
  mean-ground-plane ground effect while the line of sight is clear, the
  rubber-band diffraction over the terrain once it is blocked.

ECAC Doc 32, 1st ed., defines no topography or screening at all: its Eq. 12
chain ends at the flat-ground ``ΔLg``. The mean ground plane, the log-mean flow
resistivity and the diffraction of §A.4.4-A.4.5 come from the guidance, whose
diffraction equations follow CNOSSOS-EU.

Source (clean-room): ECAC Doc 32, 1st ed.; NORAH2 rotorcraft-noise modelling
guidance (EASA.2020.FC.06 SC01.D1.5d), §A.4. The atmospheric term is validated
against the guidance Table 4 (one-third-octave attenuation per km at ICAO
reference conditions) up to 1 kHz, where a 1 km path still reads as the
table's slope, and with the rest of the chain against the hard-ground histories
of the NORAH2 reference implementation. The ground and screening chain is
validated end to end, inside the event chain, against the NORAH2 reference
implementation outputs for the ARP verification cases.
"""

from __future__ import annotations

import math
from dataclasses import KW_ONLY, dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, cast, overload

import numpy as np

from .._internal.frozen import OwnsArrays
from .._internal.types import as_float_or_array
from .._internal.validation import (
    is_scalar,
    real_array,
    real_number,
    refuse_text_beside_choice,
    require_choice,
    require_equal_shapes,
    require_non_negative,
    require_positive,
    require_positive_array,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .atmospheric_absorption import _sae_band

if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import GroundClass, NumericArrayLike, RealScalar, RealValues

__all__ = [
    "MeanGroundPlaneResult",
    "TerrainScreeningResult",
    "atmospheric_adjustment",
    "diffraction_attenuation",
    "ground_effect_adjustment",
    "mean_flow_resistivity",
    "mean_ground_plane",
    "spherical_spreading_adjustment",
    "terrain_screening_adjustment",
]

#: Hemisphere reference distance, in metres (ECAC Doc 32 §A.3.2 / Eq. 24).
_RH = 60.0
#: Speed of sound at ICAO reference conditions, in m/s (Eq. 22).
_C = 346.1
#: CNOSSOS-EU flow resistivity by ground class, in Pa·s/m² (Doc 32 Table 5 / D1.5d Table 5).
_FLOW_RESISTIVITY: dict[str, float] = {
    "A": 12.5e3,  # very soft (snow, moss)
    "B": 31.5e3,  # soft forest floor
    "C": 80.0e3,  # uncompacted loose ground (turf, grass)
    "D": 200.0e3,  # normal uncompacted ground (pasture)
    "E": 500.0e3,  # compacted field and gravel
    "F": 2.0e6,  # compacted dense ground (gravel road, car park)
    "G": 20.0e6,  # hard surfaces (asphalt, concrete)
    "H": 200.0e6,  # very hard and dense (dense asphalt, water)
}
#: The CNOSSOS-EU ground classes a flow resistivity may be given as, A to H.
_GROUND_CLASSES = tuple(_FLOW_RESISTIVITY)
#: Minimum vertex count of a terrain section: two vertices form the single
#: straight segment the continuous least-squares mean-plane fit (Eq. 36-40) needs.
_MIN_SECTION_VERTICES = 2
#: How far, in metres, the section may stop short of the source or the
#: receiver and still count as running from one to the other: the rounding of
#: a distance, not a tolerance of the method.
_COVER_SLACK_M = 1e-9
#: Edge span ``e`` at or below which the multiple-diffraction factor C'' is 1,
#: in metres (guidance Eq. 44).
_SINGLE_DIFFRACTION_MAX_SPAN = 0.3


# --------------------------------------------------------------------------- #
# Spreading, absorption and flat ground (guidance §A.4.3, Eq. 24-35)
# --------------------------------------------------------------------------- #


def spherical_spreading_adjustment(
    distance_m: float,
    *,
    reference_distance_m: float = _RH,
) -> float:
    r"""Spherical-spreading adjustment ``ΔLs`` of the hemisphere level (Eq. 24).

    The hemisphere levels are defined at the reference distance ``rh`` (60 m in
    the standard database), so at slant distance ``r`` the geometric spreading
    adjustment is :math:`\Delta L_\mathrm{s} = -20 \cdot \log_{10}(r/r_\mathrm{h})`.

    :param distance_m: Slant distance ``r`` from the rotorcraft to the observer, in
        metres (``> 0``).
    :param reference_distance_m: Hemisphere reference distance ``rh``, in metres
        (default 60). Pass :attr:`RotorcraftHemisphere.distance_m` when the data
        uses a non-standard polar distance (e.g. 70 m hover rings).
    :return: The spreading adjustment ``ΔLs``, in dB (added to the level).
    :raises ValueError: If a distance is not strictly positive.
    :raises TypeError: if ``distance_m`` or ``reference_distance_m`` is not a single
        number.
    """
    r = require_positive(distance_m, "distance_m")
    rh = require_positive(reference_distance_m, "reference_distance_m")
    return float(-20.0 * np.log10(r / rh))


@overload
def atmospheric_adjustment[S: RealScalar](
    frequencies: S,
    distance_m: float,
    *,
    temperature_c: float = ...,
    relative_humidity_percent: float = ...,
    static_pressure_kpa: float = ...,
    reference_distance_m: float = ...,
) -> float: ...


@overload
def atmospheric_adjustment[V: RealValues](
    frequencies: V,
    distance_m: float,
    *,
    temperature_c: float = ...,
    relative_humidity_percent: float = ...,
    static_pressure_kpa: float = ...,
    reference_distance_m: float = ...,
) -> NDArray[np.float64]: ...


@overload
def atmospheric_adjustment[A: NumericArrayLike](
    frequencies: A,
    distance_m: float,
    *,
    temperature_c: float = ...,
    relative_humidity_percent: float = ...,
    static_pressure_kpa: float = ...,
    reference_distance_m: float = ...,
) -> float | NDArray[np.float64]: ...


def atmospheric_adjustment(
    frequencies: NumericArrayLike,
    distance_m: float,
    *,
    temperature_c: float = 25.0,
    relative_humidity_percent: float = 70.0,
    static_pressure_kpa: float = 101.325,
    reference_distance_m: float = _RH,
) -> float | NDArray[np.float64]:
    r"""Atmospheric-absorption adjustment ``ΔLa`` of a one-third-octave band (Eq. 26/27).

    The hemisphere already includes absorption out to the reference distance
    ``rh``, so only the excess path :math:`r - r_\mathrm{h}` is corrected. ECAC
    Doc 32 §5.2 (guidance §A.4.2) takes the pure-tone attenuation of that path,
    :math:`\delta_\mathrm{t} = \alpha(f) \cdot (r - r_\mathrm{h})` (Eq. 15 / guidance
    Eq. 26), with the ISO 9613-1 coefficient ``α`` at the exact band centre (ICAO
    reference atmosphere by default), and infers the attenuation of the band from
    it by the SAE method of Rickley et al., the ARP 5534 band mapping
    :math:`\Delta L_\mathrm{a} = -\delta_\mathrm{B}(\delta_\mathrm{t})`. The NORAH2
    reference implementation reproduces this reading: on the R22 approach over
    hard ground of its ARP verification cases, the event chain built on it sits
    0.001 dB from the printed levels on average beyond 1.5 km, where the
    pure-tone term alone sits 0.045 dB above them. Within ``rh`` the excess path is negative and the mapping, a polynomial
    in :math:`\delta_\mathrm{t}`, is applied to it as printed, which returns the
    small positive adjustment of a path shorter than the reference one.

    .. note::
        The guidance's Table 4 lists, per km, 1.021376 times Eq. 27 at the
        nominal band frequency: the slope of the SAE mapping at zero
        attenuation. It is the band attenuation of a 1 km path only while
        :math:`\alpha \cdot 1\ \mathrm{km}` is small (6.3 dB at 1 kHz against
        6.27 dB from the mapping, 101.0 dB at 10 kHz against 88.2 dB), so it is
        not applied linearly over the path.

    .. note::
        The sentence under the guidance Eq. 27 gives the symbols
        :math:`f_\mathrm{rN} = 75692` Hz and :math:`f_\mathrm{rO} = 630.7` Hz while
        naming them the oxygen and nitrogen relaxation frequencies, so the
        equation as printed pairs ``6.6928e-6`` with 630.7 Hz and gives
        14.2 dB/km at 500 Hz against Table 4's 3.1. The coefficient here pairs
        ``6.6928e-6`` with the oxygen frequency and ``1.3415e-6`` with 630.7 Hz,
        which reproduces Table 4; do not "fix" the code by transcribing the
        swap.

    Bands below the 50 Hz floor of the ISO 9613-1 tabulation (the NORAH grid
    starts at 10 Hz) use the same analytic formulas; the advisory out-of-range
    warning is suppressed because ``α`` is negligible there (Table 4 lists
    0.0 dB/km for every band up to 50 Hz). The suppression only applies while
    every band stays within the 10 kHz top of the NORAH grid; above that the
    advisory warning propagates, since ``α`` is large and extrapolated.

    :param frequencies: One-third-octave-band centre frequencies, in Hz.
    :param distance_m: Slant distance ``r``, in metres (``> 0``; below ``rh``
        the adjustment is a small positive value, i.e. less absorption than the
        reference path).
    :param temperature_c: Air temperature, in °C (default 25 °C, ICAO reference).
    :param relative_humidity_percent: Relative humidity, in % (default 70 %).
    :param static_pressure_kpa: Ambient pressure, in kPa (default 101.325).
    :param reference_distance_m: Hemisphere reference distance ``rh``, in metres
        (default 60). Pass :attr:`RotorcraftHemisphere.distance_m` when the data
        uses a non-standard polar distance.
    :return: The adjustment ``ΔLa`` per band, in dB (added to the level,
        :math:`\le 0` for :math:`r \ge r_\mathrm{h}`). A ``float`` for a number, an
        array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If a distance is not strictly positive.
    :raises TypeError: if ``distance_m`` or ``reference_distance_m`` is not a single
        number, or ``frequencies`` holds a text or a value that is not a real number.
    """
    f = require_positive_array(frequencies, "frequencies")
    r = require_positive(distance_m, "distance_m")
    rh = require_positive(reference_distance_m, "reference_distance_m")
    alpha = _absorption_coefficient(
        f, temperature_c, relative_humidity_percent, static_pressure_kpa
    )
    return as_float_or_array(-_sae_band(alpha * (r - rh)), like=(frequencies,))


def _absorption_coefficient(
    frequencies: NDArray[np.float64],
    temperature_c: float,
    relative_humidity_percent: float,
    static_pressure_kpa: float,
) -> NDArray[np.float64]:
    """ISO 9613-1 pure-tone ``α`` in dB/m at the exact band centres (Eq. 27).

    The single suppression site for the advisory out-of-range warning of the
    sub-50 Hz bands of the standard NORAH grid (``α`` is negligible there);
    bands above 10 kHz keep the advisory, since ``α`` is large and
    extrapolated. :func:`atmospheric_adjustment` and the event chain share it.
    """
    import warnings

    from .._internal.air_absorption import _FREQ_RANGE
    from ..environment import AtmosphericAbsorptionWarning, air_attenuation

    with warnings.catch_warnings():
        if frequencies.max() <= _FREQ_RANGE[1]:
            warnings.filterwarnings(
                "ignore",
                message="One or more frequencies are outside",
                category=AtmosphericAbsorptionWarning,
            )
        alpha = air_attenuation(
            frequencies,
            temperature_c=temperature_c,
            relative_humidity_percent=relative_humidity_percent,
            static_pressure_kpa=static_pressure_kpa,
            exact_midband=True,
        )
    return np.asarray(alpha, dtype=np.float64)


def _delany_bazley_impedance(
    frequencies: NDArray[np.float64], flow_resistivity: float
) -> NDArray[np.complex128]:
    """Delany-Bazley one-parameter normalised surface impedance ``Zs`` (Eq. 35)."""
    ratio = frequencies / flow_resistivity
    real = 1.0 + 0.0511 * ratio ** (-0.754)
    imag = 0.0768 * ratio ** (-0.732)
    return np.asarray(real + 1j * imag, dtype=np.complex128)


@overload
def ground_effect_adjustment[S: RealScalar](
    frequencies: S,
    source_height_m: float,
    receiver_height_m: float,
    horizontal_distance_m: float,
    *,
    flow_resistivity: float | GroundClass = ...,
) -> float: ...


@overload
def ground_effect_adjustment[V: RealValues](
    frequencies: V,
    source_height_m: float,
    receiver_height_m: float,
    horizontal_distance_m: float,
    *,
    flow_resistivity: float | GroundClass = ...,
) -> NDArray[np.float64]: ...


@overload
def ground_effect_adjustment[A: NumericArrayLike](
    frequencies: A,
    source_height_m: float,
    receiver_height_m: float,
    horizontal_distance_m: float,
    *,
    flow_resistivity: float | GroundClass = ...,
) -> float | NDArray[np.float64]: ...


def ground_effect_adjustment(
    frequencies: NumericArrayLike,
    source_height_m: float,
    receiver_height_m: float,
    horizontal_distance_m: float,
    *,
    flow_resistivity: float | GroundClass = "G",
) -> float | NDArray[np.float64]:
    r"""Ground-effect adjustment ``ΔLg`` over an impedance plane (Eq. 28-35).

    A point source over a locally-reacting impedance ground produces interference
    between the direct and reflected rays. With the spherical reflection
    coefficient ``Q`` (Chien-Soroka) and the Delany-Bazley impedance,
    :math:`\Delta L_\mathrm{g} = 10 \cdot \log_{10}\{1 + (r_1/r_2)^2 \lvert Q \rvert^2
    + 2 (r_1/r_2) \lvert Q \rvert \cdot I\}` (Eq. 29), where ``I``
    (Eq. 30) is the in-band interference factor.

    :param frequencies: One-third-octave-band centre frequencies, in Hz.
    :param source_height_m: Source height above the ground ``hs``, in metres
        (clamped to ``>= 0.1``).
    :param receiver_height_m: Receiver height above the ground ``hr``, in metres
        (clamped to ``>= 0.1``).
    :param horizontal_distance_m: Horizontal source-receiver distance ``dp``, in
        metres (``> 0``).
    :param flow_resistivity: Ground flow resistivity ``σ`` in Pa·s/m², or a
        CNOSSOS class letter ``"A"``-``"H"``. The default ``"G"`` (20e6, hard
        surfaces) is the CNOSSOS class covering the paved surroundings typical
        of heliports; the guidance's own suggestions, concrete
        :math:`\sigma = 65 \times 10^6` for city areas and grass
        :math:`\sigma = 200 \times 10^3` for rural areas (§A.4.3), can be
        passed as numeric values. One of ``"A"``, ``"B"``, ``"C"``, ``"D"``, ``"E"``,
        ``"F"``, ``"G"`` or ``"H"``.
    :return: The adjustment ``ΔLg`` per band, in dB (added to the level). A ``float``
        for a number, an array for a sequence or an array, a zero-dimensional one
        included.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``flow_resistivity``, ``horizontal_distance_m``,
        ``receiver_height_m`` or ``source_height_m`` is not a single number, or
        ``frequencies`` holds a text or a value that is not a real number.
    """
    f = require_positive_array(frequencies, "frequencies")
    hs = require_non_negative(source_height_m, "source_height_m")
    hr = require_non_negative(receiver_height_m, "receiver_height_m")
    dp = require_positive(horizontal_distance_m, "horizontal_distance_m")
    sigma = _resolve_flow_resistivity(flow_resistivity)
    grid = _ground_effect(f, hs, hr, np.asarray([dp], dtype=np.float64), sigma)
    return as_float_or_array(grid[0], like=(frequencies,))


def _resolve_flow_resistivity(flow_resistivity: float | str) -> float:
    """The flow resistivity ``σ`` in Pa·s/m² from a value or CNOSSOS class letter."""
    if isinstance(flow_resistivity, str):
        require_choice(flow_resistivity, "flow_resistivity", tuple(_FLOW_RESISTIVITY))
        return _FLOW_RESISTIVITY[flow_resistivity]
    return require_positive(flow_resistivity, "flow_resistivity")


def _ground_effect(
    frequencies: NDArray[np.float64],
    source_height: float | NDArray[np.float64],
    receiver_height: float,
    horizontal_distances: NDArray[np.float64],
    sigma: float | NDArray[np.float64],
) -> NDArray[np.float64]:
    """``ΔLg`` (Eq. 28-35) for one emission over many receivers, shape ``(G, F)``.

    The validated core of :func:`ground_effect_adjustment`, broadcast over a
    vector of horizontal distances (grid receivers); the source height above
    the local ground and the flow resistivity may vary per receiver as well
    (scalars broadcast). Heights below 0.1 m clamp to 0.1 m (guidance §A.4.4);
    a zero horizontal distance (receiver directly below the source) is
    admitted, the two-ray geometry stays finite there.
    """
    from scipy.special import wofz

    f = frequencies[None, :]
    hs = np.maximum(np.atleast_1d(real_array(source_height, "source_height")), 0.1)[
        :, None
    ]
    hr = max(receiver_height, 0.1)
    dp = horizontal_distances[:, None]

    r1 = np.hypot(dp, hs - hr)  # direct path
    r2 = np.hypot(dp, hs + hr)  # reflected path (image source)
    dr = r2 - r1  # path-length difference ΔR
    cos_xi = (hs + hr) / r2  # incidence angle from the normal
    k = 2.0 * np.pi * f / _C

    sig = np.atleast_1d(real_array(sigma, "sigma"))[:, None]
    zs = _delany_bazley_impedance_grid(np.asarray(frequencies), sig)
    rp = (zs * cos_xi - 1.0) / (zs * cos_xi + 1.0)
    d_num = (1.0 + 1j) / 2.0 * np.sqrt(k * r2) * (1.0 / zs + cos_xi)
    # The boundary-loss factor F(d), which is 1 + i·d·√π·w(d) with w the
    # Faddeeva function that scipy exposes as wofz.
    f_loss = 1.0 + 1j * d_num * np.sqrt(np.pi) * wofz(d_num)
    q = rp + (1.0 - rp) * f_loss
    q_mag = np.abs(q)
    psi = np.angle(q)

    a = 0.727 * f * dr / _C
    sinc = np.sinc(a / np.pi)  # sin(a)/a, = 1 at a = 0
    inter = sinc * np.cos(6.325 * f * dr / _C + psi)  # I (Eq. 30)
    ratio = r1 / r2
    arg = 1.0 + ratio**2 * q_mag**2 + 2.0 * ratio * q_mag * inter
    return np.asarray(10.0 * np.log10(np.maximum(arg, 1e-15)), dtype=np.float64)


def _delany_bazley_impedance_grid(
    frequencies: NDArray[np.float64],
    sigma_column: NDArray[np.float64],
) -> NDArray[np.complex128]:
    """``Zs`` (Eq. 35) broadcast over a ``(G, 1)`` flow-resistivity column."""
    ratio = frequencies[None, :] / sigma_column
    real = 1.0 + 0.0511 * ratio ** (-0.754)
    imag = 0.0768 * ratio ** (-0.732)
    return np.asarray(real + 1j * imag, dtype=np.complex128)


# --------------------------------------------------------------------------- #
# Topography and screening (guidance §A.4.4-A.4.5, Eq. 36-47)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class MeanGroundPlaneResult(OwnsArrays):
    r"""A mean ground plane fitted to a terrain section (guidance Eq. 36-40).

    ECAC Doc 32, 1st ed., assumes flat terrain; its guidance (§A.4.4)
    represents a varying vertical section by the least-squares line
    :math:`z = a \cdot d + b` through the terrain polyline, evaluated in
    closed form from the per-segment integrals (Eq. 37-40). Equivalent source
    and
    receiver heights are then measured orthogonally to this plane and
    substituted into the flat-ground equations.

    :ivar slope: The fitted slope ``a`` (Eq. 37).
    :ivar intercept: The fitted intercept ``b``, in metres (Eq. 38).
    :ivar distances_m: The section distances ``d``, in metres, shape ``(M,)``.
    :ivar heights_m: The terrain heights ``z(d)``, in metres, shape ``(M,)``.
    """

    slope: float
    intercept: float
    distances_m: NDArray[np.float64]
    heights_m: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a section whose vertices do not pair up.

        The guidance fits one line through the whole polyline, so ``slope``
        and ``intercept`` describe exactly the vertices carried here and no
        others. A section with more heights than distances is a profile the
        reported fit was never taken over, and the section plot pairs the two
        arrays vertex by vertex to draw that profile against that same line.

        :raises ValueError: if ``distances_m`` and ``heights_m`` disagree.
        """
        require_ranks(self, distances_m=1, heights_m=1)
        require_same_length(self, "distances_m", "heights_m", axis="section vertex")

    @overload
    def height[S: RealScalar](self, distance_m: S) -> float: ...

    @overload
    def height[V: RealValues](self, distance_m: V) -> NDArray[np.float64]: ...

    @overload
    def height[A: NumericArrayLike](
        self,
        distance_m: A,
    ) -> float | NDArray[np.float64]: ...

    def height(self, distance_m: NumericArrayLike) -> float | NDArray[np.float64]:
        r"""The plane height :math:`a\,d + b` at ``distance_m``, in metres.

        :param distance_m: Distance :math:`d` along the section, in metres
            (scalar or array).
        :return: The height of the plane at each distance, in metres. A ``float`` for a
            number, an array for a sequence or an array, a zero-dimensional one
            included.
        :raises TypeError: if ``distance_m`` holds a text or a value that is not a real
            number.
        """
        return as_float_or_array(
            self.slope * real_array(distance_m, "distance_m") + self.intercept,
            like=(distance_m,),
        )

    def equivalent_height(self, distance_m: float, height_m: float) -> float:
        """The orthogonal (equivalent) height of a point above the plane.

        Positive above the plane; the guidance substitutes these equivalent
        heights, floored at 0.1 m for source and receiver, into the
        flat-ground equations (§A.4.4).

        :raises TypeError: if ``distance_m`` or ``height_m`` is not one real
            number.
        """
        distance = real_number(distance_m, "distance_m")
        height = real_number(height_m, "height_m")
        return float(
            (height - self.slope * distance - self.intercept)
            / math.hypot(1.0, self.slope)
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the terrain section and the fitted mean ground plane.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_mean_ground_plane

        return plot_mean_ground_plane(
            self, ax=ax, language=check_language(language), **kwargs
        )


def mean_ground_plane(
    distances_m: NumericArrayLike,
    heights_m: NumericArrayLike,
) -> MeanGroundPlaneResult:
    r"""The mean ground plane of a terrain section (guidance Eq. 36-40).

    Fits :math:`z = a \cdot d + b` to the polyline of straight segments that
    form the
    terrain profile by continuous least squares (the residual is integrated
    along ``d``, not summed over the vertices), using the closed forms of
    Eq. 37/38 with the segment integrals ``A`` and ``B`` of Eq. 39/40.

    :param distances_m: Section distances ``d``, in metres, strictly
        increasing, shape ``(M,)`` with :math:`M \ge 2` (arbitrary spacing).
    :param heights_m: Terrain heights ``z(d)``, in metres, shape ``(M,)``.
    :return: A :class:`MeanGroundPlaneResult`.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``distances_m`` or ``heights_m`` holds a text or a value that
        is not a real number.
    """
    d, z = _validated_section(distances_m, heights_m)
    a, b = _mean_plane_coefficients(d, z)
    return MeanGroundPlaneResult(slope=a, intercept=b, distances_m=d, heights_m=z)


def _validated_section(
    distances_m: NumericArrayLike,
    heights_m: NumericArrayLike,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """The validated ``(d, z)`` arrays of a terrain section."""
    d = np.atleast_1d(real_array(distances_m, "distances_m"))
    z = np.atleast_1d(real_array(heights_m, "heights_m"))
    if d.ndim != 1 or d.shape != z.shape or d.size < _MIN_SECTION_VERTICES:
        msg = "'distances_m' and 'heights_m' must be 1-D of equal size >= 2."
        raise ValueError(msg)
    if not (np.all(np.isfinite(d)) and np.all(np.isfinite(z))):
        msg = "'distances_m' and 'heights_m' must be finite."
        raise ValueError(msg)
    if np.any(np.diff(d) <= 0.0):
        msg = "'distances_m' must be strictly increasing."
        raise ValueError(msg)
    return d, z


def _mean_plane_coefficients(
    d: NDArray[np.float64],
    z: NDArray[np.float64],
) -> tuple[float, float]:
    """The Eq. 37/38 closed-form least-squares line through a polyline."""
    ak = np.diff(z) / np.diff(d)
    bk = z[:-1] - ak * d[:-1]
    big_a = (2.0 / 3.0) * np.sum(ak * np.diff(d**3)) + np.sum(bk * np.diff(d**2))
    big_b = np.sum(ak * np.diff(d**2)) + 2.0 * np.sum(bk * np.diff(d))
    span = float(d[-1] - d[0])
    a = 3.0 * (2.0 * big_a - big_b * (d[-1] + d[0])) / span**3
    b = (
        2.0 * float(d[-1] ** 3 - d[0] ** 3) / span**4 * big_b
        - 3.0 * (d[-1] + d[0]) / span**3 * big_a
    )
    return float(a), float(b)


def mean_flow_resistivity(
    lengths: NumericArrayLike,
    resistivities: NumericArrayLike,
) -> float:
    r"""Logarithmic mean flow resistivity along a path (guidance Eq. 41).

    When the ground type changes along a terrain profile, the guidance
    averages the flow resistivity by the logarithm, weighted by the length of
    each ground segment:
    :math:`\bar{\sigma} = 10^{\sum d_i \cdot \log_{10}(\sigma_i)
    / \sum d_i}`.

    :param lengths: Segment lengths ``dᵢ``, in metres (``> 0``), shape ``(n,)``.
    :param resistivities: Segment flow resistivities ``σᵢ``, in Pa·s/m²
        (``> 0``), shape ``(n,)``.
    :return: The mean flow resistivity ``σ̄``, in Pa·s/m².
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``lengths`` or ``resistivities`` holds a text or a value that
        is not a real number.
    """
    d = require_positive_array(lengths, "lengths")
    sig = require_positive_array(resistivities, "resistivities")
    require_equal_shapes(
        "mean_flow_resistivity",
        {"lengths": d.shape, "resistivities": sig.shape},
        "segment",
    )
    return float(10.0 ** (np.sum(d * np.log10(sig)) / np.sum(d)))


@overload
def diffraction_attenuation[S: RealScalar](
    frequencies: S,
    path_difference: float,
    *,
    edge_height_m: float,
    edge_span: float = ...,
    capped: bool = ...,
) -> float: ...


@overload
def diffraction_attenuation[V: RealValues](
    frequencies: V,
    path_difference: float,
    *,
    edge_height_m: float,
    edge_span: float = ...,
    capped: bool = ...,
) -> NDArray[np.float64]: ...


@overload
def diffraction_attenuation[A: NumericArrayLike](
    frequencies: A,
    path_difference: float,
    *,
    edge_height_m: float,
    edge_span: float = ...,
    capped: bool = ...,
) -> float | NDArray[np.float64]: ...


def diffraction_attenuation(
    frequencies: NumericArrayLike,
    path_difference: float,
    *,
    edge_height_m: float,
    edge_span: float = 0.0,
    capped: bool = True,
) -> float | NDArray[np.float64]:
    r"""Pure diffraction attenuation ``ΔLd`` per band (guidance Eq. 42-44).

    :math:`\Delta L_\mathrm{d} = 10 \cdot C_h \cdot \log_{10}(3 + (40/\lambda)
    \cdot C'' \cdot \delta)` where the argument is at least 1
    (below it the attenuation is 0),
    :math:`C_h = \min(f_m \cdot h_0/250, 1)` (Eq. 43) and
    :math:`C''` accounts for multiple diffraction (Eq. 44: 1 for a single
    edge or an edge span :math:`e \le 0.3` m,
    :math:`(1 + (5\lambda/e)^2)/(1/3 + (5\lambda/e)^2)` otherwise).
    A negative path difference (edge below the line of sight) still yields a
    small attenuation down to
    :math:`(40/\lambda) \cdot C'' \cdot \delta = -2`; for bands with
    :math:`\delta < -\lambda/20` the screening chain evaluates the
    clear-path ground effect
    instead of the diffraction (§A.4.5). At grazing incidence
    (:math:`\delta = 0`) the attenuation is the classical
    :math:`10 \cdot \log_{10}(3) \approx 4.8` dB.

    The attenuation is returned positive (a loss); in the Doc 32 Eq. 23
    chain, whose adjustments are added to the level, it enters with a minus
    sign. The wavelength uses the Doc 32 reference speed of sound
    :math:`c = 346.1` m/s.

    :param frequencies: One-third-octave-band centre frequencies, in Hz.
    :param path_difference: Path difference ``δ`` between the diffracted and
        the direct path, in metres (negative when the edge lies below the
        line of sight).
    :param edge_height_m: Edge height ``h0`` above the mean ground plane(s), in
        metres (the greatest of the two side values for a terrain edge;
        ``≥ 0``).
    :param edge_span: Distance ``e`` between the first and last diffraction
        edges, in metres (default 0: single diffraction).
    :param capped: Apply the 25 dB upper bound of §A.4.5 (default). The
        image-path terms inside the ground-diffraction weighting (Eq. 46/47)
        are evaluated unbounded.
    :return: The attenuation ``ΔLd`` per band, in dB (``≥ 0``). A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``edge_height_m`` or ``edge_span`` is not a single number, or
        ``frequencies`` holds a text or a value that is not a real number, or
        ``path_difference`` is not a single number.
    """
    require_scalar(path_difference, "path_difference")
    f = require_positive_array(frequencies, "frequencies")
    if not np.isfinite(path_difference):
        msg = "'path_difference' must be finite."
        raise ValueError(msg)
    h0 = require_non_negative(edge_height_m, "edge_height_m")
    e = require_non_negative(edge_span, "edge_span")
    lam = _C / f
    c2 = np.ones_like(f)
    if e > _SINGLE_DIFFRACTION_MAX_SPAN:
        c2 = (1.0 + (5.0 * lam / e) ** 2) / (1.0 / 3.0 + (5.0 * lam / e) ** 2)
    arg = 3.0 + 40.0 / lam * c2 * path_difference
    ch = np.minimum(f * h0 / 250.0, 1.0)
    ld = np.where(arg >= 1.0, 10.0 * ch * np.log10(np.maximum(arg, 1.0)), 0.0)
    if capped:
        ld = np.minimum(ld, 25.0)
    return as_float_or_array(ld, like=(frequencies,))


@dataclass(frozen=True)
class TerrainScreeningResult(OwnsArrays):
    r"""Ground and screening over a terrain section (guidance §A.4.4-A.4.5).

    :ivar frequencies: Band centre frequencies, in Hz, shape ``(F,)``.
    :ivar adjustment: The combined ground-and-screening adjustment per band,
        in dB, added to the received level in the Doc 32 Eq. 23 chain (it
        replaces the flat-ground ``ΔLg``): the mean-ground-plane ground
        effect when the line of sight is clear,
        :math:`-(\Delta L_\mathrm{d} + \Delta L_\mathrm{g})` of Eq. 45
        when terrain blocks it.
    :ivar path_difference: The rubber-band path difference ``δ``, in metres
        (``NaN`` when unscreened).
    :ivar diffraction_points: The diffracting edges ``(d, z)`` on the convex
        propagation path, shape ``(n, 2)`` (empty when unscreened).
    :ivar source: The source ``(d, z)``, in metres.
    :ivar receiver: The receiver ``(d, z)``, in metres.
    :ivar distances_m: The section distances, in metres, shape ``(M,)``.
    :ivar heights_m: The section terrain heights, in metres, shape ``(M,)``.

    Whether the terrain blocks the line of sight (:attr:`screened`) is read
    from the section, the source and the receiver, so it is not a field.
    """

    #: The path difference is a length, in metres, not a level difference.
    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {"path_difference": "m"}
    )

    frequencies: NDArray[np.float64]
    adjustment: NDArray[np.float64]
    _: KW_ONLY
    path_difference: float
    diffraction_points: NDArray[np.float64]
    source: tuple[float, float]
    receiver: tuple[float, float]
    distances_m: NDArray[np.float64]
    heights_m: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a section whose spectrum or profile does not line up.

        Two unrelated axes meet in this result. ``adjustment`` is added to the
        received level band by band in the Doc 32 Eq. 23 chain, where a
        spectrum one entry short or long shifts every band against the
        frequency its attenuation was computed at, and the shifted chain still
        sums to a perfectly ordinary level. ``distances_m`` and ``heights_m`` are
        the section the screening regime was decided on, which the geometry
        plot pairs vertex by vertex to draw the terrain the line of sight was
        tested against.

        The regime is read from the section, so the section has to be the one
        :func:`terrain_screening_adjustment` keeps, cropped to run from the
        source to the receiver (the rubber band runs between them and nowhere
        else), and the path it diffracts over has to agree with it: the
        rubber band's own path difference and diffracting edges exactly when
        the terrain blocks the line of sight, neither when it does not.

        :raises ValueError: if the spectrum or the section vertices disagree,
            the source or the receiver is not a finite point, the source does
            not lie before the receiver, the section does not run from one to
            the other, or the path difference and the diffracting edges are
            not those of the rubber band over the section.
        :raises TypeError: if ``diffraction_points``, ``distances_m`` or ``heights_m``
            holds a text or a value that is not a real number.
        """
        require_ranks(
            self,
            frequencies=1,
            adjustment=1,
            diffraction_points=2,
            distances_m=1,
            heights_m=1,
        )
        require_same_length(self, "frequencies", "adjustment")
        require_same_length(self, "distances_m", "heights_m", axis="section vertex")
        src, rcv = _section_ends(self.source, self.receiver)
        d, z = _validated_section(self.distances_m, self.heights_m)
        if not (
            math.isclose(float(d[0]), src[0], rel_tol=0.0, abs_tol=_COVER_SLACK_M)
            and math.isclose(float(d[-1]), rcv[0], rel_tol=0.0, abs_tol=_COVER_SLACK_M)
        ):
            msg = (
                "TerrainScreeningResult: 'distances_m' must run from the source "
                "to the receiver, the section the line of sight is tested over; "
                f"got {float(d[0])!r} m to {float(d[-1])!r} m for a source at "
                f"{src[0]!r} m and a receiver at {rcv[0]!r} m."
            )
            raise ValueError(msg)
        hull = _convex_path(src, rcv, d, z)
        edges = real_array(self.diffraction_points, "diffraction_points")
        if hull is None:
            agrees = edges.shape[0] == 0 and math.isnan(self.path_difference)
        else:
            band = hull[1:-1]
            agrees = (
                edges.shape == band.shape
                and bool(np.allclose(edges, band, rtol=0.0, atol=_COVER_SLACK_M))
                and math.isclose(
                    self.path_difference,
                    _rubber_band_difference(hull, src, rcv),
                    rel_tol=1e-9,
                    abs_tol=_COVER_SLACK_M,
                )
            )
        if not agrees:
            msg = (
                "TerrainScreeningResult: 'path_difference' and "
                "'diffraction_points' must be those of the rubber band over this "
                "section, which "
                + ("blocks" if hull is not None else "does not block")
                + " the line of sight (NaN and no edge when it does not)."
            )
            raise ValueError(msg)

    @property
    def screened(self) -> bool:
        """Whether terrain blocks the line of sight (guidance Appendix D).

        Only the terrain points above the line of sight are obstacles, so the
        section is screened when one lies strictly above it and the convex
        path over them has a diffracting edge.
        """
        return (
            _convex_path(self.source, self.receiver, self.distances_m, self.heights_m)
            is not None
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the section geometry: terrain, line of sight and sound path.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.aircraft import plot_terrain_screening

        return plot_terrain_screening(
            self, ax=ax, language=check_language(language), **kwargs
        )


def terrain_screening_adjustment(
    source: tuple[float, float],
    receiver: tuple[float, float],
    distances_m: NumericArrayLike,
    heights_m: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
    flow_resistivity: GroundClass | NumericArrayLike = "G",
) -> TerrainScreeningResult:
    r"""Ground effect and terrain screening over a vertical section (§A.4.4-A.4.5).

    The terrain profile between the source and the receiver decides the
    propagation regime:

    * **Line of sight clear** (no profile point strictly above it): the
      section's mean ground plane (Eq. 36-40) supplies equivalent orthogonal
      heights (floored at 0.1 m) and the flat-ground two-ray model of
      §A.4.3 evaluates on the plane, with the log-mean flow resistivity
      (Eq. 41) when it varies along the path. Terrain points below the line
      of sight are never treated as diffracting obstacles (the guidance's
      topography rule, which avoids accidental screening in flat terrain).
    * **Blocked**: the sound follows the shortest convex path over the
      terrain (the guidance's rubber band); its vertices are the diffraction
      edges. The attenuation combines the pure diffraction of the path
      difference ``δ`` (Eq. 42-44, capped at 25 dB) with the source-side and
      receiver-side ground effects weighted by their image-path diffractions
      (Eq. 45-47), each side using its own mean ground plane, equivalent
      heights and log-mean flow resistivity. The ground effect is not
      evaluated separately in this regime; bands with
      :math:`\delta < -\lambda/20` fall
      back to the clear-path evaluation (with terrain-only obstacles
      :math:`\delta > 0`, so the rule engages for constructed screens below
      the line of sight rather than for terrain).

    ECAC Doc 32, 1st ed., defines no screening or topography (its Eq. 12
    propagation chain ends at the flat-ground ``ΔLg``); this implements the
    NORAH2 guidance sections A.4.4/A.4.5 and its noise-path appendices,
    whose diffraction equations follow CNOSSOS-EU.

    :param frequencies: One-third-octave-band centre frequencies, in Hz.
    :param source: Source ``(d, z)`` in the section, in metres.
    :param receiver: Receiver ``(d, z)`` in the section, in metres (the
        microphone point, i.e. ground plus microphone height).
    :param distances_m: Terrain section distances ``d``, in metres, strictly
        increasing, covering ``[source d, receiver d]``.
    :param heights_m: Terrain heights ``z(d)``, in metres.
    :param flow_resistivity: Ground flow resistivity: a value in Pa·s/m², a
        CNOSSOS class letter, or one value per profile segment (shape
        ``(M−1,)``) averaged per sub-path by Eq. 41. One of ``"A"``, ``"B"``, ``"C"``,
        ``"D"``, ``"E"``, ``"F"``, ``"G"`` or ``"H"``.
    :return: A :class:`TerrainScreeningResult`.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``flow_resistivity`` is neither a class letter nor numbers (a
        ``bytes``, ``None``, a complex value, a text among numbers), or ``distances_m``,
        ``frequencies`` or ``heights_m`` holds a text or a value that is not a real
        number.
    """
    f = require_positive_array(frequencies, "frequencies")
    d, z = _validated_section(distances_m, heights_m)
    src, rcv = _section_ends(source, receiver)
    if d[0] > src[0] + _COVER_SLACK_M or d[-1] < rcv[0] - _COVER_SLACK_M:
        msg = "The terrain section must cover [source d, receiver d]."
        raise ValueError(msg)
    sigma_seg = _segment_resistivities(flow_resistivity, d.size - 1)
    d, z, sigma_seg = _cropped_section(d, z, sigma_seg, src[0], rcv[0])
    adjustment, delta, points = _screening_core(f, src, rcv, d, z, sigma_seg)
    return TerrainScreeningResult(
        frequencies=f,
        adjustment=adjustment,
        path_difference=delta,
        diffraction_points=points,
        source=src,
        receiver=rcv,
        distances_m=d,
        heights_m=z,
    )


def _section_ends(
    source: tuple[float, float], receiver: tuple[float, float]
) -> tuple[tuple[float, float], tuple[float, float]]:
    """The source and the receiver as finite ``(d, z)`` points, in that order.

    :raises ValueError: if either is not a finite point, or the source does
        not lie at a smaller section distance than the receiver.
    """
    src = (real_number(source[0], "source"), real_number(source[1], "source"))
    rcv = (real_number(receiver[0], "receiver"), real_number(receiver[1], "receiver"))
    if not (
        np.isfinite(src[0])
        and np.isfinite(src[1])
        and np.isfinite(rcv[0])
        and np.isfinite(rcv[1])
    ):
        msg = "'source' and 'receiver' must be finite (d, z) points."
        raise ValueError(msg)
    if src[0] >= rcv[0]:
        msg = "'source' must lie at a smaller section distance than 'receiver'."
        raise ValueError(msg)
    return src, rcv


def _segment_resistivities(
    flow_resistivity: str | NumericArrayLike,
    n_segments: int,
) -> NDArray[np.float64]:
    """Per-segment ``σ`` from a scalar, class letter or per-segment array.

    A text that is not a ``str`` (a ``bytes``, a text in a sequence or an
    array) is refused before the numbers are read, and one value goes through
    the scalar guard whole, so a ``bytes``, ``None`` or a complex value is a
    :class:`TypeError` naming the parameter rather than what :func:`float`
    makes of it.
    """
    if isinstance(flow_resistivity, str):
        return np.full(n_segments, _resolve_flow_resistivity(flow_resistivity))
    refuse_text_beside_choice(flow_resistivity, "flow_resistivity", _GROUND_CLASSES)
    if is_scalar(flow_resistivity):
        sigma = require_positive(cast("float", flow_resistivity), "flow_resistivity")
        return np.full(n_segments, sigma)
    arr = require_positive_array(flow_resistivity, "flow_resistivity")
    if arr.shape != (n_segments,):
        msg = "Per-segment 'flow_resistivity' must have one value per profile segment."
        raise ValueError(msg)
    return arr


def _cropped_section(
    d: NDArray[np.float64],
    z: NDArray[np.float64],
    sigma_seg: NDArray[np.float64],
    d_lo: float,
    d_hi: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """The section restricted to ``[d_lo, d_hi]`` with interpolated ends."""
    keep = (d > d_lo) & (d < d_hi)
    dd = np.concatenate([[d_lo], d[keep], [d_hi]])
    zz = np.interp(dd, d, z)
    seg_mid = 0.5 * (dd[:-1] + dd[1:])
    idx = np.clip(np.searchsorted(d, seg_mid) - 1, 0, sigma_seg.size - 1)
    return dd, zz, sigma_seg[idx]


def _upper_hull(points: NDArray[np.float64]) -> NDArray[np.float64]:
    """The upper convex hull of ``(d, z)`` points sorted by ``d``."""
    hull: list[NDArray[np.float64]] = []
    for pt in points:
        # The fewest values the step below can work with, not a quantity.
        while len(hull) >= 2:  # noqa: PLR2004
            u, v = hull[-2], hull[-1]
            if (v[0] - u[0]) * (pt[1] - u[1]) - (v[1] - u[1]) * (pt[0] - u[0]) >= 0.0:
                hull.pop()
            else:
                break
        hull.append(pt)
    return np.asarray(hull)


def _side_ground(
    f: NDArray[np.float64],
    d: NDArray[np.float64],
    z: NDArray[np.float64],
    sigma_seg: NDArray[np.float64],
    p_lo: tuple[float, float],
    p_hi: tuple[float, float],
    *,
    clamp_lo: bool,
    clamp_hi: bool,
) -> tuple[NDArray[np.float64], float, float, float]:
    """Mean-plane ground effect between two points of the section.

    Returns the flat-ground adjustment ``ΔLg`` (Eq. 28-35) evaluated with
    the equivalent orthogonal heights over the sub-profile's mean ground
    plane and its Eq. 41 mean resistivity, together with the two equivalent
    heights and the plane's slope (the image-point construction needs it).
    ``clamp_lo``/``clamp_hi`` apply the 0.1 m floor of §A.4.4 to the heights
    handed onward (real sources and receivers; diffraction edges pass
    unfloored so ``h0`` and the images use their true elevation); inside the
    two-ray core itself every height is floored at 0.1 m regardless.
    """
    dd, zz, seg = _cropped_section(d, z, sigma_seg, p_lo[0], p_hi[0])
    a, b = _mean_plane_coefficients(dd, zz)
    scale = math.hypot(1.0, a)
    h_lo = (p_lo[1] - a * p_lo[0] - b) / scale
    h_hi = (p_hi[1] - a * p_hi[0] - b) / scale
    if clamp_lo:
        h_lo = max(h_lo, 0.1)
    if clamp_hi:
        h_hi = max(h_hi, 0.1)
    # Separation of the feet of the orthogonal projections, along the plane.
    s_lo = (p_lo[0] + a * (p_lo[1] - b)) / scale
    s_hi = (p_hi[0] + a * (p_hi[1] - b)) / scale
    lengths = np.hypot(np.diff(dd), np.diff(zz))
    sigma = mean_flow_resistivity(lengths, seg)
    dlg = _ground_effect(f, h_lo, h_hi, np.asarray([abs(s_hi - s_lo)]), sigma)[0]
    return np.asarray(dlg, dtype=np.float64), h_lo, h_hi, a


def _convex_path(
    src: tuple[float, float],
    rcv: tuple[float, float],
    d: NDArray[np.float64],
    z: NDArray[np.float64],
) -> NDArray[np.float64] | None:
    """The convex path over the terrain that blocks the line of sight, or ``None``.

    Only the terrain points strictly above the line of sight are treated as
    obstacles (guidance Appendix D), and the sound follows the shortest
    convex path over them, the rubber band, from the source to the receiver.
    ``None`` when no point is above the line of sight, or when the band
    grazes it so closely that it keeps no diffracting edge.
    """
    interior = slice(1, -1) if d.size > _MIN_SECTION_VERTICES else slice(0, 0)
    los = src[1] + (rcv[1] - src[1]) * (d - src[0]) / (rcv[0] - src[0])
    above = np.zeros(d.size, dtype=bool)
    above[interior] = z[interior] > los[interior]
    if not np.any(above):
        return None
    pts = np.vstack(
        [[src[0], src[1]], np.column_stack([d[above], z[above]]), [rcv[0], rcv[1]]]
    )
    hull = _upper_hull(pts)
    if hull[1:-1].shape[0] == 0:  # numerically grazing: treat as clear
        return None
    return hull


def _rubber_band_difference(
    hull: NDArray[np.float64],
    src: tuple[float, float],
    rcv: tuple[float, float],
) -> float:
    """The path difference ``δ`` of the rubber band ``hull`` over the direct path."""
    seg_len = np.hypot(np.diff(hull[:, 0]), np.diff(hull[:, 1]))
    direct = math.hypot(rcv[0] - src[0], rcv[1] - src[1])
    return float(np.sum(seg_len) - direct)


def _screening_core(
    f: NDArray[np.float64],
    src: tuple[float, float],
    rcv: tuple[float, float],
    d: NDArray[np.float64],
    z: NDArray[np.float64],
    sigma_seg: NDArray[np.float64],
) -> tuple[NDArray[np.float64], float, NDArray[np.float64]]:
    """The combined ground-and-screening adjustment of a section (Eq. 45-47)."""
    # Clear line of sight: mean-ground-plane ground effect over the full path.
    clear, _, _, _ = _side_ground(
        f=f,
        d=d,
        z=z,
        sigma_seg=sigma_seg,
        p_lo=src,
        p_hi=rcv,
        clamp_lo=True,
        clamp_hi=True,
    )
    hull = _convex_path(src, rcv, d, z)
    if hull is None:
        return clear, float("nan"), np.empty((0, 2))

    # Blocked: rubber band over the terrain (the shortest convex path).
    edges = hull[1:-1]
    delta = _rubber_band_difference(hull, src, rcv)
    # e: the distance between the first and last diffraction edges, measured
    # along the intermediate edges (equal to the chord for one or two edges).
    span = float(np.sum(np.hypot(np.diff(edges[:, 0]), np.diff(edges[:, 1]))))

    o_first = (float(edges[0, 0]), float(edges[0, 1]))
    o_last = (float(edges[-1, 0]), float(edges[-1, 1]))
    ag_s, zs, zo_s, a_s = _side_ground(
        f=f,
        d=d,
        z=z,
        sigma_seg=sigma_seg,
        p_lo=src,
        p_hi=o_first,
        clamp_lo=True,
        clamp_hi=False,
    )
    ag_r, zo_r, zr, a_r = _side_ground(
        f=f,
        d=d,
        z=z,
        sigma_seg=sigma_seg,
        p_lo=o_last,
        p_hi=rcv,
        clamp_lo=False,
        clamp_hi=True,
    )
    h0 = max(max(zo_s, 0.0), max(zo_r, 0.0))

    delta_img_s = _image_path_difference(
        hull, _mirrored_point(src, zs, a_s), side="source"
    )
    delta_img_r = _image_path_difference(
        hull, _mirrored_point(rcv, zr, a_r), side="receiver"
    )
    ld = diffraction_attenuation(f, delta, edge_height_m=h0, edge_span=span)
    ld_free = diffraction_attenuation(
        f, delta, edge_height_m=h0, edge_span=span, capped=False
    )
    ld_s = diffraction_attenuation(
        f, delta_img_s, edge_height_m=h0, edge_span=span, capped=False
    )
    ld_r = diffraction_attenuation(
        f, delta_img_r, edge_height_m=h0, edge_span=span, capped=False
    )
    # Eq. 46/47: the side ground attenuations, weighted by their image-path
    # diffractions (A = −ΔLg maps the Eq. 23 adjustments onto attenuations).
    lg_s = -20.0 * np.log10(
        1.0 + (10.0 ** (ag_s / 20.0) - 1.0) * 10.0 ** (-(ld_s - ld_free) / 20.0)
    )
    lg_r = -20.0 * np.log10(
        1.0 + (10.0 ** (ag_r / 20.0) - 1.0) * 10.0 ** (-(ld_r - ld_free) / 20.0)
    )
    total = ld + lg_s + lg_r  # Eq. 45, an attenuation
    # Per-band trigger (§A.4.5): bands with δ < −λ/20 keep the clear path.
    screened_band = delta >= -(_C / f) / 20.0
    adjustment = np.where(screened_band, -total, clear)
    return np.asarray(adjustment, dtype=np.float64), delta, edges


def _mirrored_point(
    point: tuple[float, float],
    equivalent_height: float,
    slope: float,
) -> tuple[float, float]:
    r"""The orthogonal mirror image of a point across a side mean plane.

    The image sits at twice the (orthogonal) equivalent height along the
    plane's downward normal, :math:`p - 2 \cdot h \cdot \hat{n}` with
    :math:`\hat{n} = (-a, 1)/\sqrt{1+a^2}`
    (guidance Figure 8: S′/R′ are the images in relation to the side mean
    ground planes).
    """
    h = max(equivalent_height, 0.0)
    scale = math.hypot(1.0, slope)
    return (point[0] + 2.0 * h * slope / scale, point[1] - 2.0 * h / scale)


def _image_path_difference(
    hull: NDArray[np.float64],
    image: tuple[float, float],
    side: str,
) -> float:
    """The rubber-band path difference from an image point (Eq. 46/47).

    The diffracted path follows the same edges with the source (or receiver)
    replaced by its mirror image across the side mean plane.
    """
    pts = hull.copy()
    if side == "source":
        pts[0] = image
    else:
        pts[-1] = image
    seg_len = np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1]))
    direct = math.hypot(pts[-1, 0] - pts[0, 0], pts[-1, 1] - pts[0, 1])
    return float(np.sum(seg_len) - direct)
