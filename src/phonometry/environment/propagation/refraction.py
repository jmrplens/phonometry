#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Atmospheric refraction: ray tracing and the parabolic equation (PE).

Sound propagation outdoors is bent by vertical gradients of the effective sound
speed :math:`c_\mathrm{eff}(z) = c(z) + u(z)` (the adiabatic sound speed plus the
component of the wind in the propagation direction, Salomons Eq. (4.4)). This
module
predicts that refraction with two complementary models, clean-room from
Salomons, *Computational Atmospheric Acoustics* (Springer, 2001) and
Attenborough & Van Renterghem, *Predicting Outdoor Sound* (2e, CRC, 2021,
Ch. 11), and it is the refracting-atmosphere counterpart of the range-independent
ocean solvers in :mod:`phonometry.underwater.propagation.numerical`:

* :func:`atmospheric_ray_paths`: geometrical acoustics. Integrates Snell's law
  for sound rays (Salomons Eq. (4.3)) with a fixed-step Runge-Kutta scheme,
  returning the curved ray paths, their turning points, travel times and ground
  reflections. It shares its ray core with the ocean ``ray_trace``: the
  atmospheric version reflects at the ground (:math:`z = 0`) instead of the sea
  surface and marches an upward-open half space.
* :func:`atmospheric_parabolic_equation`: the Green's Function Parabolic
  Equation (GFPE, Salomons Appendix H). Marches the one-way wave equation in
  range with the split-step Fourier algorithm (the same range-marching family
  as the ocean ``parabolic_equation``), a Gaussian starter (Salomons
  Eq. (G.64)), an absorbing layer at the top of the grid (Salomons Sec. G.9)
  and a finite-impedance ground condition through the plane-wave reflection
  coefficient :math:`R(k_z) = (k_z Z - k_0)/(k_z Z + k_0)` plus the
  surface-wave residue of its pole (Salomons Eqs. (H.28), (H.49)); the pole
  is integrated in closed form, so the step stays accurate on a ground too
  hard for the wavenumber grid to resolve. It returns the relative sound
  level (dB re free field) over the range-height plane.

For a linear effective sound-speed profile the ray paths are exact circular
arcs of radius :func:`ray_curvature_radius`, and an upward-refracting linear
profile has a closed-form :func:`shadow_zone_distance`; both anchor the ray
model. The PE is anchored against the spherical-wave ground effect
(:func:`phonometry.environment.ground_effect`) in the homogeneous limit
(gradient zero).

The ground impedance is taken in the :math:`\mathrm{e}^{-i \omega t}` convention of
Salomons (a passive ground has :math:`\operatorname{Im}(Z) > 0`), shared with
:mod:`phonometry.environment.propagation.ground_barriers`. The porous models of
:mod:`phonometry.materials` work in the opposite :math:`\mathrm{e}^{+j \omega t}`
convention (:math:`\operatorname{Im}(Z) < 0`), so an impedance derived from
them (``flow_resistivity_pa_s_m2=`` or a
``PorousMediumResult``) is conjugated internally before entering the PE ground
condition. Heights and ranges are in metres, sound speeds in m/s and
frequencies in Hz.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, overload

import numpy as np

from ..._internal.frozen import OwnsArrays, handed_over
from ..._internal.rays import march_rays
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    real_array,
    real_number,
    require_choice,
    require_count,
    require_equal_shapes,
    require_positive,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ...materials import ABSORBER_AIR

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import NumericArrayLike, RealScalar, RealValues
    from ...fluids import Fluid
    from ...materials.absorbers.porous import PorousMediumResult

__all__ = [
    "AtmosphericPEResult",
    "AtmosphericRayResult",
    "EffectiveSoundSpeedProfile",
    "atmospheric_parabolic_equation",
    "atmospheric_ray_paths",
    "linear_sound_speed_profile",
    "log_linear_sound_speed_profile",
    "ray_curvature_radius",
    "shadow_zone_distance",
]

#: Default reference speed of sound ``c`` in air at the ground, in m/s (matches
#: the environmental domain).
_C_SOUND = 343.0
#: Fewest samples of a piecewise-linear profile: two nodes define its segment.
_MIN_POLYLINE_NODES = 2
#: Slack, in metres, within which the first profile height counts as the ground
#: z = 0 (float round-off in user-built grids, not a physical height).
_ORIGIN_SLACK_M = 1e-9
#: The vertical, in degrees from the horizontal: exclusive launch-angle bound
#: (at 90 the ray is vertical and the Snell invariant cos(theta0)/c degenerates).
_VERTICAL_DEG = 90.0
#: Fewest range steps per marched ray: the launch sample plus one step.
_MIN_RAY_STEPS = 2


# ===========================================================================
# Effective sound-speed profiles
# ===========================================================================
@dataclass(frozen=True, kw_only=True)
class EffectiveSoundSpeedProfile(OwnsArrays):
    r"""Vertical profile of the effective sound speed ``c_eff(z)``.

    The profile is sampled on a strictly increasing height grid starting at the
    ground (:math:`z = 0`); intermediate heights are taken as piecewise linear,
    so a two-point profile represents an exact linear gradient.

    :ivar heights_m: Heights ``z`` above the ground, in metres (from
        :math:`z = 0`).
    :ivar speeds_of_sound: Effective sound speed at each height, in m/s.
    :ivar description: Short human-readable label (e.g. ``"linear, +0.1 s^-1"``).
    """

    heights_m: NDArray[np.float64]
    speeds_of_sound: NDArray[np.float64]
    description: str = ""

    def __post_init__(self) -> None:
        """Reject a profile with more heights than speeds, or the reverse.

        A profile is a polyline: each height is a node and each sound speed is
        the value at that node, and the atmosphere between them is whatever
        the interpolation makes of the pair. The tracer and the solver both
        re-derive this check on the way in, because a profile they cannot
        interpolate is no profile at all; making it here means the profile
        that reaches them, and the one a reader plots or samples with
        :meth:`speed_at`, was already a polyline when it was built.

        :raises ValueError: if ``heights_m`` and ``speeds_of_sound`` disagree.
        """
        require_ranks(self, heights_m=1, speeds_of_sound=1)
        require_same_length(self, "heights_m", "speeds_of_sound", axis="profile node")

    @overload
    def speed_at[S: RealScalar](self, height_m: S) -> float: ...

    @overload
    def speed_at[V: RealValues](self, height_m: V) -> NDArray[np.float64]: ...

    @overload
    def speed_at[A: NumericArrayLike](
        self,
        height_m: A,
    ) -> float | NDArray[np.float64]: ...

    def speed_at(self, height_m: NumericArrayLike) -> float | NDArray[np.float64]:
        """Piecewise-linear effective sound speed at one or more heights.

        :param height_m: Height above the ground, in metres.
        :return: The effective sound speed at each height, in metres per second. A
            ``float`` for a number, an array for a sequence or an array, a
            zero-dimensional one included.
        :raises TypeError: if ``height_m`` holds a text or a value that is not a real
            number.
        """
        z = real_array(height_m, "height_m")
        return as_float_or_array(
            np.interp(z, self.heights_m, self.speeds_of_sound), like=(height_m,)
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the effective sound-speed profile (height on the vertical axis).

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.environment import plot_sound_speed_profile

        return plot_sound_speed_profile(
            self, ax=ax, language=check_language(language), **kwargs
        )


def linear_sound_speed_profile(
    gradient_per_s: float,
    *,
    ground_speed_of_sound: float = _C_SOUND,
    max_height_m: float = 100.0,
) -> EffectiveSoundSpeedProfile:
    r"""Linear effective sound-speed profile (constant vertical gradient).

    The profile is :math:`c_\mathrm{eff}(z) = c_0 + \text{gradient} \cdot z`. A
    positive ``gradient_per_s`` (sound speed increasing with height) refracts sound
    downward (favourable propagation); a negative gradient refracts it upward
    and creates an acoustic shadow near the ground (Salomons Sec. 4.2).

    :param gradient_per_s: Vertical gradient ``dc/dz``, in s^-1 (m/s per m).
    :param ground_speed_of_sound: Sound speed ``c0`` at the ground, in m/s.
    :param max_height_m: Top of the sampled profile, in metres.
    :return: A two-point :class:`EffectiveSoundSpeedProfile`.
    :raises ValueError: If ``max_height_m`` or ``ground_speed_of_sound`` is not positive, or
        the profile turns non-positive within ``[0, max_height_m]``.
    :raises TypeError: if ``gradient_per_s``, ``ground_speed_of_sound`` or
        ``max_height_m`` is not a single number.
    """
    require_scalar(gradient_per_s, "gradient_per_s")
    c0 = require_positive(ground_speed_of_sound, "ground_speed_of_sound")
    h = require_positive(max_height_m, "max_height_m")
    if not np.isfinite(gradient_per_s):
        msg = "'gradient_per_s' must be finite."
        raise ValueError(msg)
    top = c0 + gradient_per_s * h
    if top <= 0.0:
        msg = (
            "the linear profile reaches a non-positive sound speed within "
            "'max_height_m'; reduce 'max_height_m' or the gradient magnitude."
        )
        raise ValueError(msg)
    sign = "+" if gradient_per_s >= 0 else "-"
    return EffectiveSoundSpeedProfile(
        heights_m=np.array([0.0, h], dtype=np.float64),
        speeds_of_sound=np.array([c0, top], dtype=np.float64),
        description=f"linear, {sign}{abs(gradient_per_s):g} s^-1",
    )


def log_linear_sound_speed_profile(
    b: float,
    *,
    ground_speed_of_sound: float = 340.0,
    roughness_length: float = 0.1,
    max_height_m: float = 100.0,
    n_points: int | np.integer[Any] = 128,
) -> EffectiveSoundSpeedProfile:
    r"""Logarithmic effective sound-speed profile (surface layer).

    The profile is :math:`c_\mathrm{eff}(z) = c_0 + b \ln(1 + z/z_0)`, the realistic
    surface-layer profile of Salomons Eq. (4.5): ``b`` is
    the strength of the gradient (``+1 m/s`` for a typical downward-refracting
    atmosphere, ``-1 m/s`` for an upward-refracting one) and ``z0`` is the
    aerodynamic roughness length (about 0.1 m for grassland). The steep gradient
    near the ground is resolved by sampling the height grid logarithmically.

    :param b: Profile strength ``b``, in m/s (positive: downward refraction).
    :param ground_speed_of_sound: Sound speed ``c0`` at the ground, in m/s.
    :param roughness_length: Aerodynamic roughness length ``z0``, in metres.
    :param max_height_m: Top of the sampled profile, in metres.
    :param n_points: Number of samples of the height grid (>= 2).
    :return: An :class:`EffectiveSoundSpeedProfile`.
    :raises ValueError: On non-positive ``c0``, ``z0`` or ``max_height_m``, fewer
        than two points, or a profile that turns non-positive.
    :raises TypeError: if ``b``, ``ground_speed_of_sound``, ``max_height_m`` or
        ``roughness_length`` is not a single number, or ``n_points`` is a flag, a text
        or an array where a count goes.
    """
    require_scalar(b, "b")
    c0 = require_positive(ground_speed_of_sound, "ground_speed_of_sound")
    z0 = require_positive(roughness_length, "roughness_length")
    h = require_positive(max_height_m, "max_height_m")
    if not np.isfinite(b):
        msg = "'b' must be finite."
        raise ValueError(msg)
    require_scalar(n_points, "n_points")
    if require_count(n_points, "n_points", at_least=None) < _MIN_POLYLINE_NODES:
        msg = "'n_points' must be at least 2."
        raise ValueError(msg)
    # Logarithmic height grid from the ground to max_height (z = 0 included).
    z = np.concatenate(
        (
            [0.0],
            np.geomspace(
                min(z0, h) * 0.1,
                h,
                require_count(n_points, "n_points", at_least=None) - 1,
            ),
        )
    )
    z = np.unique(np.clip(z, 0.0, h))
    c = c0 + b * np.log1p(z / z0)
    if np.any(c <= 0.0):
        msg = (
            "the logarithmic profile reaches a non-positive sound speed within "
            "'max_height_m'; reduce 'max_height_m' or |b|."
        )
        raise ValueError(msg)
    sign = "+" if b >= 0 else "-"
    return EffectiveSoundSpeedProfile(
        heights_m=np.asarray(z, dtype=np.float64),
        speeds_of_sound=np.asarray(c, dtype=np.float64),
        description=f"log-linear, b={sign}{abs(b):g} m/s, z0={z0:g} m",
    )


def _clean_profile(
    profile: EffectiveSoundSpeedProfile,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Validate and return the height/speed arrays of a profile."""
    z = np.asarray(profile.heights_m, dtype=np.float64)
    c = np.asarray(profile.speeds_of_sound, dtype=np.float64)
    if z.ndim != 1 or z.size < _MIN_POLYLINE_NODES:
        msg = "the profile must have at least two height samples."
        raise ValueError(msg)
    require_equal_shapes(
        "EffectiveSoundSpeedProfile",
        {"heights_m": z.shape, "speeds_of_sound": c.shape},
        "profile node",
    )
    if not (np.all(np.isfinite(z)) and np.all(np.isfinite(c))):
        msg = "the profile heights and speeds must be finite."
        raise ValueError(msg)
    if abs(float(z[0])) > _ORIGIN_SLACK_M:
        msg = "the profile must start at the ground z = 0."
        raise ValueError(msg)
    if np.any(np.diff(z) <= 0.0):
        msg = "the profile heights must be strictly increasing."
        raise ValueError(msg)
    if np.any(c <= 0.0):
        msg = "the profile sound speeds must be strictly positive."
        raise ValueError(msg)
    return z, c


# ===========================================================================
# Closed-form ray geometry (linear profile)
# ===========================================================================
def ray_curvature_radius(
    gradient_per_s: float,
    *,
    ground_speed_of_sound: float = _C_SOUND,
    launch_angle_deg: float = 0.0,
) -> float:
    r"""Radius of curvature of a sound ray in a linear sound-speed gradient.

    In a linear effective sound-speed profile a sound ray is an exact circular
    arc of radius :math:`R_\mathrm{c} = 1/(|\text{gradient}| \, \xi)` with the Snell
    invariant :math:`\xi = \cos(\theta_0)/c`, evaluated at the launch height
    (Salomons Sec. 4.4; Attenborough Ch. 11). For a ray launched from the
    height where the speed is ``ground_speed_of_sound`` (:math:`c_0`),
    :math:`R_\mathrm{c} = c_0 / (|\text{gradient}| \cos\theta_0)`.

    :param gradient_per_s: Vertical gradient ``dc/dz``, in s^-1 (must be non-zero).
    :param ground_speed_of_sound: Sound speed at the launch height, in m/s.
    :param launch_angle_deg: Launch angle from the horizontal, in degrees.
    :return: The radius of curvature ``Rc``, in metres (always positive).
    :raises ValueError: If the gradient is zero (a straight ray) or the launch
        angle is not within ``(-90, 90)`` degrees.
    :raises TypeError: if ``gradient_per_s``, ``ground_speed_of_sound`` or
        ``launch_angle_deg`` is not a single number.
    """
    require_scalar(gradient_per_s, "gradient_per_s")
    require_scalar(launch_angle_deg, "launch_angle_deg")
    c0 = require_positive(ground_speed_of_sound, "ground_speed_of_sound")
    if not (np.isfinite(gradient_per_s) and abs(gradient_per_s) > 0.0):
        msg = "'gradient_per_s' must be finite and non-zero (a curved ray)."
        raise ValueError(msg)
    if not np.isfinite(launch_angle_deg) or abs(launch_angle_deg) >= _VERTICAL_DEG:
        msg = "'launch_angle_deg' must be within (-90, 90) degrees."
        raise ValueError(msg)
    return float(c0 / (abs(gradient_per_s) * np.cos(np.radians(launch_angle_deg))))


def shadow_zone_distance(
    gradient_per_s: float,
    source_height_m: float,
    receiver_height_m: float,
    *,
    ground_speed_of_sound: float = _C_SOUND,
) -> float:
    r"""Distance to the acoustic shadow boundary, upward-refracting profile.

    For a linear upward-refracting profile (``gradient < 0``) the ground-level
    ray that just grazes the surface bounds a region beyond which no direct or
    once-reflected ray arrives (Salomons Sec. 4.4; Attenborough Ch. 11). With a
    ray radius :math:`R_\mathrm{c} = c_0/|\text{gradient}|` the limiting horizontal
    distance is the closed form:

    .. math::

       x_\mathrm{shadow} = \sqrt{2 R_\mathrm{c}} \left( \sqrt{h_\mathrm{s}} + \sqrt{h_\mathrm{r}} \right)

    valid for source and receiver heights :math:`h_\mathrm{s}`, :math:`h_\mathrm{r}` small
    compared with :math:`R_\mathrm{c}`.

    :param gradient_per_s: Vertical gradient ``dc/dz``, in s^-1 (must be negative for a
        shadow zone to exist).
    :param source_height_m: Source height ``hs``, in metres (>= 0).
    :param receiver_height_m: Receiver height ``hr``, in metres (>= 0).
    :param ground_speed_of_sound: Sound speed ``c0`` at the ground, in m/s.
    :return: The horizontal shadow-boundary distance, in metres.
    :raises ValueError: If the gradient is not negative, or a height is negative.
    :raises TypeError: if ``gradient_per_s``, ``ground_speed_of_sound``,
        ``receiver_height_m`` or ``source_height_m`` is not a single number.
    """
    require_scalar(gradient_per_s, "gradient_per_s")
    require_scalar(receiver_height_m, "receiver_height_m")
    require_scalar(source_height_m, "source_height_m")
    c0 = require_positive(ground_speed_of_sound, "ground_speed_of_sound")
    if not np.isfinite(gradient_per_s) or gradient_per_s >= 0.0:
        msg = (
            "'gradient_per_s' must be negative (an upward-refracting profile) for an "
            "acoustic shadow zone to exist."
        )
        raise ValueError(msg)
    if source_height_m < 0.0 or receiver_height_m < 0.0:
        msg = "Source and receiver heights must be non-negative."
        raise ValueError(msg)
    rc = c0 / abs(gradient_per_s)
    return float(
        np.sqrt(2.0 * rc) * (np.sqrt(source_height_m) + np.sqrt(receiver_height_m))
    )


# ===========================================================================
# Ray tracing (Snell's law, RK4)
# ===========================================================================
@dataclass(frozen=True)
class AtmosphericRayResult(OwnsArrays):
    """Ray-tracing solution through an effective sound-speed profile.

    :ivar launch_angles_deg: Launch angles from the horizontal, in degrees.
    :ivar ranges: Per-ray horizontal ranges, in metres, shape
        ``(n_rays, n_steps)``.
    :ivar heights_m: Per-ray heights, in metres, shape ``(n_rays, n_steps)``.
    :ivar travel_times: Per-ray cumulative travel times, in seconds, shape
        ``(n_rays, n_steps)``.
    :ivar turning_points: Number of turning points (height extrema) per ray.
    :ivar ground_reflections: Number of ground reflections per ray.
    :ivar source_height_m: Source height, in metres.
    """

    launch_angles_deg: NDArray[np.float64]
    ranges: NDArray[np.float64]
    heights_m: NDArray[np.float64]
    travel_times: NDArray[np.float64]
    turning_points: NDArray[np.int_]
    ground_reflections: NDArray[np.int_]
    source_height_m: float

    def __post_init__(self) -> None:
        """Reject a solution whose rays and marched paths do not line up.

        Two axes run through this result and neither is safe to leave open.
        Along the first, one ray: the figure draws ray ``i`` from row ``i`` of
        the ranges and row ``i`` of the heights, and the turning points and
        ground reflections beside it count what happened on that same ray. An
        array carrying a ray more than the rest is simply not drawn, and the
        turning points and reflections of the ray nobody sees are still there
        to be counted. Along the second, one range sample: the range and the
        height of a sample are read as a pair, and a path traced over a
        different number of samples than the ranges it is drawn against is not
        a shorter path but a differently shaped one. The samples are the
        columns the shared marcher lays down, launch point included, so the
        axis is one longer than the steps that made it and is named for what
        it counts, as it is on the ocean tracer this one shares that marcher
        with.

        :raises ValueError: if the per-ray or per-sample axes disagree.
        """
        require_ranks(
            self,
            launch_angles_deg=1,
            ranges=2,
            heights_m=2,
            travel_times=2,
            turning_points=1,
            ground_reflections=1,
        )
        require_same_length(
            self,
            "launch_angles_deg",
            "ranges",
            "heights_m",
            "travel_times",
            "turning_points",
            "ground_reflections",
            axis="ray",
        )
        require_same_length(
            self,
            ("ranges", 1),
            ("heights_m", 1),
            ("travel_times", 1),
            axis="range sample",
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the curved ray paths (height on the vertical axis).

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.environment import plot_atmospheric_rays

        return plot_atmospheric_rays(
            self, ax=ax, language=check_language(language), **kwargs
        )


def atmospheric_ray_paths(
    profile: EffectiveSoundSpeedProfile,
    *,
    source_height_m: float,
    launch_angles_deg: NumericArrayLike,
    max_range: float = 1000.0,
    n_steps: int | np.integer[Any] = 2000,
) -> AtmosphericRayResult:
    r"""Trace sound rays through a refracting atmosphere over a ground surface.

    Integrates Snell's law for sound rays (Salomons Eq. (4.3),
    :math:`\cos(\gamma)/c(z) = \text{const}`) with a fixed-step fourth-order
    Runge-Kutta scheme, marching in range and reflecting specularly at the
    ground (:math:`z = 0`). The state is the height ``z`` and the vertical
    slowness :math:`\zeta = \sin(\gamma)/c`; with the range-invariant
    :math:`\xi = \cos(\gamma_0)/c(z_\mathrm{s})` the equations are
    :math:`dz/dr = \zeta/\xi` and
    :math:`d\zeta/dr = -(dc/dz)/(c^3 \xi)`, the same ray core as the ocean
    :func:`~phonometry.underwater.propagation.numerical.ray_trace` (with a ground
    reflection in place of the sea surface). The travel time is a third state of
    the same Runge-Kutta step, :math:`dt/dr = 1/(\xi c^2)`, so it is integrated
    with the very stages that place the ray rather than run over the finished
    path; a ground reflection is instantaneous and leaves it continuous.

    :param profile: The effective sound-speed profile (see
        :func:`linear_sound_speed_profile` /
        :func:`log_linear_sound_speed_profile`).
    :param source_height_m: Source height ``zs``, in metres (>= 0).
    :param launch_angles_deg: Launch angles from the horizontal, in degrees
        (positive upward), within ``(-90, 90)``.
    :param max_range: Maximum horizontal range to trace, in metres.
    :param n_steps: Number of range steps per ray (>= 2).
    :return: An :class:`AtmosphericRayResult`.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``max_range`` or ``source_height_m`` is not a single number,
        or ``n_steps`` is a flag, a text or an array where a count goes, or
        ``launch_angles_deg`` holds a text or a value that is not a real number.
    """
    z_prof, c_prof = _clean_profile(profile)
    top = float(z_prof[-1])
    require_scalar(source_height_m, "source_height_m")
    zs = float(source_height_m)
    if zs < 0.0:
        msg = "'source_height_m' must be non-negative."
        raise ValueError(msg)
    rmax = require_positive(max_range, "max_range")
    require_scalar(n_steps, "n_steps")
    if require_count(n_steps, "n_steps", at_least=None) < _MIN_RAY_STEPS:
        msg = "'n_steps' must be at least 2."
        raise ValueError(msg)
    angles = real_array(launch_angles_deg, "launch_angles_deg").ravel()
    if angles.size == 0 or not np.all(np.isfinite(angles)):
        msg = "'launch_angles_deg' must be finite and non-empty."
        raise ValueError(msg)
    if np.any(np.abs(angles) >= _VERTICAL_DEG):
        msg = "'launch_angles_deg' must be within (-90, 90) degrees."
        raise ValueError(msg)

    # Piecewise-constant gradient per profile segment (sharp kinks preserved);
    # above the profile top the atmosphere is taken as homogeneous (gradient 0).
    seg_grad = np.diff(c_prof) / np.diff(z_prof)

    def _grad_at(zq: NDArray[np.float64]) -> NDArray[np.float64]:
        seg = np.clip(
            np.searchsorted(z_prof, zq, side="right") - 1, 0, seg_grad.size - 1
        )
        g = seg_grad[seg]
        return np.asarray(np.where(zq > top, 0.0, g), dtype=np.float64)

    def _speed_at(zq: NDArray[np.float64]) -> NDArray[np.float64]:
        return np.asarray(np.interp(zq, z_prof, c_prof), dtype=np.float64)

    ns = require_count(n_steps, "n_steps", at_least=None)
    ranges = np.linspace(0.0, rmax, ns)
    c0 = float(np.interp(zs, z_prof, c_prof))
    th = np.radians(angles)
    xi = np.cos(th) / c0

    # State is (z, zeta, t, s): dz/dr = zeta/xi, dzeta/dr = -(dc/dz)/(c^3 xi),
    # dt/dr = 1/(xi c^2) and ds/dr = 1/(xi c). The time shares the sound speed
    # the other two derivatives already need, so carrying it through the same
    # four stages costs one multiply per stage and gives it the RK4 order of
    # the geometry. The arc length is the marcher's fourth state (the ocean
    # solvers charge volume absorption along it); this tracer integrates it at
    # the cost of a division per stage and does not expose it.
    def deriv(
        z_arr: NDArray[np.float64],
        zeta_arr: NDArray[np.float64],
        xi_arr: NDArray[np.float64],
        /,
    ) -> tuple[
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
        NDArray[np.float64],
    ]:
        cc = _speed_at(z_arr)
        return (
            zeta_arr / xi_arr,
            -_grad_at(z_arr) / (cc**3 * xi_arr),
            1.0 / (xi_arr * cc**2),
            1.0 / (xi_arr * cc),
        )

    # The ground is the only boundary: the atmosphere is open above, so a ray
    # that climbs out of the profile simply keeps climbing. The march splits
    # every step at the ground rather than folding the overshoot back after a
    # whole one, which is what keeps a reflected ray at the order the rest of
    # the path is integrated with; it is the same core the ocean solver runs on.
    march = march_rays(
        deriv,
        xi=xi,
        z0=np.full(angles.size, zs),
        zeta0=np.sin(th) / c0,
        range_step=rmax / (ns - 1),
        n_steps=ns,
        lower=0.0,
    )
    ray_z, ray_t = march.positions, march.times
    bounces = march.reflections.sum(axis=1)
    # Turning points: a sign change of the vertical slowness between samples
    # that a ground reflection did not cause.
    sign = np.sign(march.verticals)
    turns = (
        (sign[:, 1:] != sign[:, :-1])
        & (march.reflections[:, 1:] == 0)
        & (sign[:, :-1] != 0)
    ).sum(axis=1)
    ray_r = np.broadcast_to(ranges, ray_z.shape)

    return AtmosphericRayResult(
        launch_angles_deg=angles,
        ranges=ray_r,
        heights_m=ray_z,
        travel_times=ray_t,
        turning_points=turns,
        ground_reflections=bounces,
        source_height_m=zs,
    )


# ===========================================================================
# Parabolic equation (Green's Function PE, split-step Fourier)
# ===========================================================================
@dataclass(frozen=True)
class AtmosphericPEResult(OwnsArrays):
    r"""Parabolic-equation relative-level field in a refracting atmosphere.

    :ivar frequency: Source frequency, in Hz.
    :ivar ranges: Range grid, in metres.
    :ivar heights_m: Height grid of the output field, in metres.
    :ivar relative_level: Relative sound level :math:`\Delta L(z, r)` (dB re
        free field), shape ``(n_heights, n_ranges)``.
    :ivar source_height_m: Source height, in metres.
    :ivar normalized_impedance: Normalized ground impedance used (complex).
    """

    frequency: float
    ranges: NDArray[np.float64]
    heights_m: NDArray[np.float64]
    relative_level: NDArray[np.float64]
    source_height_m: float
    normalized_impedance: complex

    def __post_init__(self) -> None:
        """Reject a field that does not fit the grid it is quoted on.

        The field is drawn as one image stretched over the extent of the two
        grids, from the first range to the last and the first height to the
        last, so a field of the wrong shape draws without complaint and every
        level in the picture is read off at a range and a height that are not
        its own. :meth:`level_at_height` fails the same quiet way: it finds
        the rows around a height by searching ``heights_m`` and reads the
        field between them, which for a mismatched pair is an
        ordinary-looking level-versus-range curve taken at some other height
        than the one asked for. The search takes the heights in increasing
        order, so a grid that is not would read the same wrong rows.

        :raises ValueError: if the field disagrees with either grid, or the
            heights do not increase strictly.
        """
        require_ranks(self, ranges=1, heights_m=1, relative_level=2)
        require_same_length(self, "heights_m", "relative_level", axis="height")
        require_same_length(self, "ranges", ("relative_level", 1), axis="range")
        if not np.all(np.diff(self.heights_m) > 0.0):
            msg = "'heights_m' must increase strictly."
            raise ValueError(msg)

    def level_at_height(self, height_m: float) -> NDArray[np.float64]:
        """Relative sound level versus range at the height ``height_m``.

        Between two heights of the grid the relative amplitude
        :math:`10^{L/20}`, the pressure over the free-field pressure at each
        of the two heights, is interpolated linearly and the level read from
        it; at a height of the grid the level is the one stored there. Below
        the lowest height of the grid (half a step above the ground) and above
        the highest, the level is that of the nearest one.

        :param height_m: Height above the ground, in metres.
        :return: The relative level at each range, in dB re free field.
        :raises TypeError: if ``height_m`` is not one real number.
        """
        z = self.heights_m
        h = real_number(height_m, "height_m")
        upper = int(np.clip(np.searchsorted(z, h), 1, max(z.size - 1, 1)))
        lower = upper - 1
        if z.size < _MIN_POLYLINE_NODES or h <= z[lower]:
            return np.asarray(self.relative_level[lower], dtype=np.float64)
        if h >= z[upper]:
            return np.asarray(self.relative_level[upper], dtype=np.float64)
        weight = (h - z[lower]) / (z[upper] - z[lower])
        with np.errstate(divide="ignore"):
            amplitude = (1.0 - weight) * 10.0 ** (
                self.relative_level[lower] / 20.0
            ) + weight * 10.0 ** (self.relative_level[upper] / 20.0)
            return np.asarray(20.0 * np.log10(amplitude), dtype=np.float64)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the relative-level field over the range-height plane.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.environment import plot_atmospheric_pe

        return plot_atmospheric_pe(
            self, ax=ax, language=check_language(language), **kwargs
        )


def _resolve_pe_impedance(
    frequency: float,
    impedance: NumericArrayLike | PorousMediumResult | None,
    flow_resistivity: float | None,
    model: str,
    fluid: Fluid,
) -> complex:
    """Resolve a single complex normalized ground impedance at ``frequency``."""
    from .ground_barriers import _normalized_ground_impedance

    f = np.array([real_number(frequency, "frequency")], dtype=np.float64)
    z = _normalized_ground_impedance(f, impedance, flow_resistivity, model, fluid)
    return complex(z[0])


def atmospheric_parabolic_equation(
    frequency_hz: float,
    profile: EffectiveSoundSpeedProfile,
    *,
    source_height_m: float,
    impedance: NumericArrayLike | PorousMediumResult | None = None,
    flow_resistivity_pa_s_m2: float | None = None,
    model: Literal["delany_bazley", "miki"] = "delany_bazley",
    max_range: float = 1000.0,
    max_height_m: float = 100.0,
    range_step: float | None = None,
    height_step_m: float | None = None,
    fluid: Fluid = ABSORBER_AIR,
) -> AtmosphericPEResult:
    r"""Relative-level field from the Green's Function Parabolic Equation (GFPE).

    Marches the split-step Fourier solution of the one-way wave equation
    (Salomons Appendix H) in range. Each step transforms the field to the
    vertical-wavenumber domain, applies the free-space propagator
    :math:`\exp\!\left[ i \, dr \left( \sqrt{k_a^2 - k_z^2} - k_a \right)
    \right]` together with the ground reflection
    :math:`R(k_z) = (k_z Z - k_0)/(k_z Z + k_0)` (Eq. (H.28)) and the
    surface wave of its pole at :math:`k_z = -k_0/Z` (the third term of
    Eq. (H.49), present for a passive ground, :math:`\operatorname{Im}(Z) > 0`),
    transforms back and applies the refraction phase screen
    :math:`\exp\!\left[ i \, dr \left( k(z) - k_a \right) \right]`
    (Eq. (H.58)). The source is a Gaussian starter with its ground image
    (Eqs. (G.64), (G.76)) and an absorbing layer at the top of the grid
    (Sec. G.9) suppresses top-boundary reflections. The reference wavenumber
    :math:`k_a = k_0` is taken at the ground.

    The pole of :math:`R(k_z)` is integrated in closed form, by the residue
    theorem of Eqs. (H.32)-(H.37), where it cancels the surface wave; the
    discrete transform of Eq. (H.76) integrates what is left, which has no
    pole. Sampled with the rest, the pole would not be: :math:`R(0) = -1` for
    any finite impedance, and on a ground hard enough for :math:`|k_0/Z|` to
    come near the spacing :math:`\pi/z_\mathrm{top}` of the wavenumber grid
    (:math:`z_\mathrm{top}` the top of the grid, absorbing layer included) the
    samples near it would move the level by tenths of a dB or more, more with
    every step.

    The relative sound level re the free field is
    :math:`\Delta L(z, r) = 20 \log_{10}(|p(z, r)| \, R_1)` with :math:`R_1` the
    direct source-receiver distance (Salomons Eq. (3.6)); in a homogeneous
    atmosphere it reproduces the spherical-wave ground effect of
    :func:`ground_effect`. With source and receiver 1 m to 2 m high and
    500 m apart, at 250 Hz over grassland (:math:`Z = 11 + 8i`) and at 500 Hz
    over a rigid ground, a ``max_height_m`` of 80 m to 1200 m, with range
    steps of one to a quarter wavelength and height steps of a tenth to a
    twentieth of one, gives the level within 0.01 dB of the closed form; a
    top of 40 m reads up to 0.014 dB off over grassland and one of 20 m 0.28 dB.

    The field is kept at every height of the grid up to ``max_height_m``,
    which takes ``8 * n_heights * n_ranges`` bytes. On the default grid, whose
    steps follow the wavelength, that grows with the square of the frequency:
    about 70 MB at 1 kHz, 1.1 GB at 4 kHz and 4.4 GB at 8 kHz. A smaller
    ``max_range`` or ``max_height_m`` bounds it.

    The ground surface impedance is either supplied through ``impedance`` (a
    normalized complex value/array, or a
    :class:`~phonometry.materials.PorousMediumResult`) or derived from an
    effective ``flow_resistivity_pa_s_m2`` (Pa s/m2) via the ``model`` porous model.
    Exactly one of the two must be given. A plain ``impedance`` value is taken
    in the :math:`\mathrm{e}^{-i \omega t}` convention (:math:`\operatorname{Im}(Z) > 0`
    for a passive ground); a ``PorousMediumResult`` or ``flow_resistivity_pa_s_m2`` is
    conjugated internally from the materials' :math:`\mathrm{e}^{+j \omega t}`
    convention.

    :param frequency_hz: Source frequency, in Hz.
    :param profile: The effective sound-speed profile.
    :param source_height_m: Source height ``zs``, in metres (> 0).
    :param impedance: Normalized ground impedance, or a ``PorousMediumResult``.
    :param flow_resistivity_pa_s_m2: Effective flow resistivity ``sigma`` (Pa s/m2), as
        an alternative to ``impedance``.
    :param model: Porous model for ``flow_resistivity_pa_s_m2``.
    :param max_range: Maximum range, in metres.
    :param max_height_m: Top of the output height grid, in metres (the receiver
        region of interest; an absorbing layer is added above it).
    :param range_step: Range marching step ``dr``, in metres. Default
        (``None``): one wavelength.
    :param height_step_m: Vertical grid spacing ``dz``, in metres. Default
        (``None``): a tenth of a wavelength (Salomons Sec. G.2).
    :param fluid: The medium, a :class:`~phonometry.fluids.Fluid`
        (Default: :data:`ABSORBER_AIR`, dry air at 20 degC at textbook
        values). Pass a computed one, such as ``fluids.air(temperature_c=30.0,
        relative_humidity_percent=70.0)``, to work in the air of the room.
    :return: An :class:`AtmosphericPEResult`.
    :raises ValueError: If the inputs are invalid or the impedance is unspecified.
    :raises TypeError: if ``frequency_hz``, ``height_step_m``, ``max_height_m``,
        ``max_range``, ``range_step`` or ``source_height_m`` is not a single number, or
        ``model`` is not a text.
    """
    require_choice(model, "model", ("delany_bazley", "miki"))
    f = require_positive(frequency_hz, "frequency_hz")
    z_prof, c_prof = _clean_profile(profile)
    require_scalar(source_height_m, "source_height_m")
    zs = float(source_height_m)
    if zs <= 0.0:
        msg = "'source_height_m' must be positive."
        raise ValueError(msg)
    rmax = require_positive(max_range, "max_range")
    zmax = require_positive(max_height_m, "max_height_m")
    c_ref = float(c_prof[0])  # reference speed at the ground (ka = k0)
    lam = c_ref / f
    dz = (
        require_positive(height_step_m, "height_step_m")
        if height_step_m is not None
        else lam / 10.0
    )
    # The vertical grid samples midpoints z = (j + 0.5) dz, so the first node
    # sits at dz / 2: a step of 2 * max_height or more leaves the output band
    # [0, zmax] without a single node, and the empty field only failed later,
    # in whatever read it, with a message naming neither parameter.
    if dz >= 2.0 * zmax:
        msg = (
            "'height_step_m' must be less than twice 'max_height_m' "
            "(the first grid node lies at half a step above the ground)."
        )
        raise ValueError(msg)
    dr = require_positive(range_step, "range_step") if range_step is not None else lam
    if dr > rmax:
        msg = "'range_step' must not exceed 'max_range'."
        raise ValueError(msg)
    # The ground impedance is evaluated in the caller's air at the speed the
    # profile actually has there, which is not the same as the air's own: a
    # temperature gradient is the whole point of a refracting atmosphere.
    ground_air = dataclasses.replace(
        fluid, properties={**fluid.properties, "speed_of_sound": c_ref}
    )
    z_imp = _resolve_pe_impedance(
        f, impedance, flow_resistivity_pa_s_m2, model, ground_air
    )

    # Grid: physical region [0, zmax] plus a 50-wavelength absorbing layer, then
    # padded to N = 2M so only the lower half carries the (positive-height) field
    # and the Fourier wrap-around is discarded each step (Salomons Sec. H.11).
    absorber = 50.0 * lam
    z_top = zmax + absorber
    m = int(np.ceil(z_top / dz))
    n = 2 * m
    j = np.arange(n)
    z = (j + 0.5) * dz  # midpoint grid (Salomons Eq. (H.76))
    k0 = 2.0 * np.pi * f / c_ref
    ka = k0

    # Effective wavenumber profile with the top absorbing layer (Sec. G.9): an
    # imaginary term i*At*((z - zt)/(zM - zt))^2 grows quadratically to the top.
    c_eff = np.interp(np.clip(z, 0.0, z_prof[-1]), z_prof, c_prof)
    kprof = (2.0 * np.pi * f / c_eff).astype(np.complex128)
    zt = z[m - 1] - absorber
    at = _absorbing_strength(f)
    in_layer = (z >= zt) & (j < m)
    denom = max(z[m - 1] - zt, dz)
    kprof[in_layer] += 1j * at * ((z[in_layer] - zt) / denom) ** 2

    dk = 2.0 * np.pi / (n * dz)
    kz = np.where(j < n // 2, j * dk, (j - n) * dk)
    sq = np.sqrt(ka**2 - kz**2 + 0j)
    sq = np.where(sq.imag < 0.0, -sq, sq)  # decaying (evanescent) branch
    propagator = np.exp(1j * dr * (sq - ka))
    refraction = np.exp(1j * dr * (kprof - ka))
    # The ground-reflected wave and the surface wave of Eq. (H.49), with the
    # pole of R(kz) = (kz - beta)/(kz + beta), beta = k0/Z, taken in closed
    # form (see _reflected_propagator): what multiplies Psi(r, -kz) has no
    # pole left, and the step carries no separate surface-wave term.
    reflected = _reflected_propagator(kz, sq, k0 / z_imp, ka=ka, dr=dr)

    # Gaussian starter with the ground image (Eqs. (G.64), (G.76)); the normal-
    # incidence plane-wave reflection coefficient weights the image (Eq. (G.77)).
    cp = (z_imp - 1.0) / (z_imp + 1.0)
    starter = np.sqrt(1j * ka) * (
        np.exp(-0.5 * ka**2 * (z - zs) ** 2) + cp * np.exp(-0.5 * ka**2 * (z + zs) ** 2)
    )
    psi = starter.astype(np.complex128)
    psi[m:] = 0.0

    n_r = int(np.ceil(rmax / dr)) + 1
    ranges = np.arange(n_r) * dr
    # Output the physical height band [0, zmax] at every node of the grid: a
    # level read between two stored heights is interpolated, and a coarser
    # store would read the field near the ground off a height metres away.
    phys = int(np.searchsorted(z, zmax))
    out_idx = np.arange(phys)
    out_heights = z[out_idx]
    field = np.zeros((out_idx.size, n_r), dtype=np.float64)

    mid_fwd = np.exp(-1j * kz * 0.5 * dz)
    mid_inv = np.exp(1j * kz * 0.5 * dz)
    for step in range(n_r):
        r = ranges[step]
        if r <= 0.0:
            # The source range is physically singular; NaN is masked by
            # matplotlib and by reductions, unlike +inf which breaks autoscale.
            field[:, step] = np.nan
        else:
            r1 = np.hypot(r, out_heights - zs)
            with np.errstate(divide="ignore"):
                field[:, step] = 20.0 * np.log10(np.abs(psi[out_idx]) * r1 / np.sqrt(r))
        # One GFPE step (Eq. (H.49)): forward transform, direct and
        # ground-reflected spectrum (the surface wave inside the latter),
        # inverse transform, then the refraction phase screen and discard of
        # the wrap-around.
        spec = dz * mid_fwd * np.fft.fft(psi)
        spec_neg = np.empty_like(spec)
        spec_neg[0] = spec[0]
        spec_neg[1:] = spec[1:][::-1]
        psi = np.fft.ifft((spec * propagator + spec_neg * reflected) * mid_inv) / dz
        psi = refraction * psi
        psi[m:] = 0.0

    return AtmosphericPEResult(
        frequency=f,
        ranges=np.asarray(ranges, dtype=np.float64),
        heights_m=np.asarray(out_heights, dtype=np.float64),
        # The field is most of the result; the record keeps it as it is.
        relative_level=handed_over(field),
        source_height_m=zs,
        normalized_impedance=z_imp,
    )


def _reflected_propagator(
    kz: NDArray[np.float64],
    sq: NDArray[np.complex128],
    beta: complex,
    *,
    ka: float,
    dr: float,
) -> NDArray[np.complex128]:
    r"""Factor of :math:`\Psi(r, -k_z)` in one GFPE step, surface wave included.

    The second and third terms of Salomons Eq. (H.49) are the wave reflected
    with :math:`R(k_z) = (k_z - \beta)/(k_z + \beta)`, :math:`\beta = k_0/Z`
    (Eq. (H.28)), and the surface wave
    :math:`2 i \beta \, \Psi(r, \beta) P(\beta) \mathrm{e}^{-i \beta z}`, with
    :math:`P(k_z) = \exp(i \Delta r [\sqrt{k_a^2 - k_z^2} - k_a])`. Writing
    :math:`R P = P - 2 \beta [P(k_z) - P(\beta)]/(k_z + \beta) -
    2 \beta P(\beta)/(k_z + \beta)`, the last part integrates over :math:`k_z`
    in closed form, by the residue theorem as in Eqs. (H.32)-(H.37):
    :math:`(1/2\pi) \int \mathrm{e}^{i k_z x}/(k_z + \beta) \, dk_z = i
    \mathrm{e}^{-i \beta x}` for :math:`x = z + z' > 0` when the pole
    :math:`k_z = -\beta` lies above the path (:math:`\operatorname{Im} \beta < 0`,
    a passive ground), which is minus the surface wave, and zero when it lies
    below, where Eq. (H.49) has no surface wave. Either way the two terms are

    .. math::

       \frac{1}{2\pi} \int \Psi(r, -k_z) \left[ P(k_z) - 2 \beta
       \frac{P(k_z) - P(\beta)}{k_z + \beta} \right] \mathrm{e}^{i k_z z} \, dk_z,

    whose factor has no pole. Sampled at the wavenumbers of Eq. (H.74), the
    pole is what the discrete sum cannot integrate: with :math:`|\beta|`
    below the spacing :math:`\Delta k`, the sample :math:`R(0) = -1` would
    stand for a cell where :math:`R` is close to +1.

    :param kz: Vertical wavenumbers of the transform (Eq. (H.74)), in rad/m.
    :param sq: :math:`\sqrt{k_a^2 - k_z^2}` on its decaying branch, in rad/m.
    :param beta: :math:`\beta = k_0/Z`, in rad/m.
    :param ka: Reference wavenumber :math:`k_a`, in rad/m.
    :param dr: Range step, in metres.
    :return: The factor in square brackets at each ``kz``.
    """
    sb = complex(np.sqrt(ka**2 - beta**2 + 0j))
    if sb.imag < 0.0:
        sb = -sb  # decaying branch, as for the spectral propagator
    p_beta = np.exp(1j * dr * (sb - ka))
    near = kz + beta
    with np.errstate(divide="ignore", invalid="ignore"):
        # [P(kz) - P(beta)]/(kz + beta) = P(beta) expm1(u)/u * i dr q, with
        # u = i dr q (kz + beta) and q = [sqrt(ka^2 - kz^2) - sb]/(kz + beta).
        # Near the pole the difference of the roots cancels, and q is taken as
        # (beta - kz)/(sqrt(ka^2 - kz^2) + sb); where the sum of the roots is
        # the smaller, away from the pole, as the quotient itself.
        total = sq + sb
        difference = sq - sb
        q = np.where(
            np.abs(total) >= np.abs(difference),
            (beta - kz) / total,
            difference / near,
        )
        # Both roots vanish together only at kz = +-ka on a ground of Z = +-1,
        # a branch point the integral passes without weight: that sample is
        # left out rather than made infinite.
        q = np.where(np.isfinite(q), q, 0.0)
        u = 1j * dr * q * near
        # The product form only earns its keep near the pole, where P(kz) and
        # P(beta) agree to many digits; there |u| <= 1, and expm1(u)/u is
        # accurate down to the smallest u (at u = 0 it is 1). Away from the
        # pole the difference is taken as it stands: on a ground of very low
        # impedance P(beta) underflows to zero while e^u overflows, and the
        # product of the two is the whole reflected term, not its u = 0 limit.
        close = np.abs(u) <= 1.0
        u_close = np.where(close, u, 1.0)
        phi = np.expm1(u_close) / u_close
        phi = np.where(np.isfinite(phi), phi, 1.0)
        near_far = np.where(close, 1.0, near)
        propagator = np.exp(1j * dr * (sq - ka))
        divided = np.where(
            close,
            p_beta * phi * 1j * dr * q,
            (propagator - p_beta) / near_far,
        )
    return np.asarray(propagator - 2.0 * beta * divided, dtype=np.complex128)


def _absorbing_strength(frequency: float) -> float:
    r"""Absorbing-layer strength ``At`` for the top boundary (Salomons Sec. G.9).

    Salomons tabulates :math:`A_t = 1, 0.5, 0.4, 0.2` at 1000, 500, 125, 30 Hz;
    values in between are interpolated (in log-frequency) and clamped to the
    tabulated ends.
    """
    freqs = np.array([30.0, 125.0, 500.0, 1000.0])
    strengths = np.array([0.2, 0.4, 0.5, 1.0])
    lf = np.log10(np.clip(frequency, freqs[0], freqs[-1]))
    return float(np.interp(lf, np.log10(freqs), strengths))
