#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Radiation of a rigid circular piston set in an infinite baffle.

The baffled circular piston is the canonical acoustic radiator: a flat rigid
disc of radius ``a`` vibrating with a uniform normal velocity in an otherwise
rigid infinite plane. It is the model behind a loudspeaker cone in a large
cabinet, the open end of a duct, and the reference source for the radiation
efficiency of any finite vibrating surface, so its two results, the
**radiation impedance** the air presents to the piston and the **directivity**
of the far field, are the base of the electroacoustics domain (Beranek &
Mellow, *Acoustics: Sound Fields, Transducers and Vibration* 2nd ed., §4.4;
Bies, Hansen & Howard, *Engineering Noise Control* 5th ed.).

**Radiation impedance.** The reaction force of the air on the piston is
:math:`F = Z_\mathrm{r} u` with the mechanical radiation impedance

.. math::

   Z_\mathrm{r} = \rho c S \left( R_1(2ka) + j X_1(2ka) \right),
   \qquad S = \pi a^2

where :math:`k = \omega / c` is the wavenumber, :math:`\rho c` the
characteristic
impedance of air and ``S`` the piston area. The dimensionless **piston
resistance** and **reactance** functions are (Beranek & Mellow Eqs. (13.117),
(13.118), PDF page 635, printed p. 635)

.. math::

   R_1(x) = 1 - \frac{2 J_1(x)}{x},
   \qquad X_1(x) = \frac{2 H_1(x)}{x}

with ``J1`` the Bessel function of the first kind and ``H1`` the Struve
function, both of order one, evaluated at :math:`x = 2ka`.

* **Low frequency** (:math:`ka \ll 1`): :math:`R_1 \to (ka)^2 / 2` so the
  radiated power
  rises as :math:`f^2`, and :math:`X_1 \to (8 / 3\pi) ka`. The reactance is
  mass-like,
  :math:`X_\mathrm{r} = \rho c S X_1 = \omega M_\mathrm{r}` with the **radiation (accreted)
  mass** :math:`M_\mathrm{r} = 8 \rho a^3 / 3`
  (Beranek & Mellow Eq. (4.151), PDF page 205, printed p. 200): the piston
  drags an extra
  :math:`8 \rho a^3 / 3` of
  air, equivalent to a layer :math:`8a / 3\pi` thick over its face.
* **High frequency** (:math:`ka \gg 1`): :math:`R_1 \to 1` and
  :math:`X_1 \to 0`, so
  :math:`Z_\mathrm{r} \to \rho c S`: the piston radiates as if into an infinite tube
  and the
  air loads it purely resistively.

**Directivity.** The far-field pressure of the baffled piston varies with the
polar angle ``theta`` from the axis as (Beranek & Mellow Eq. (13.102), PDF
page 628, printed p. 628)

.. math::

   D(\theta) = \frac{2 J_1(ka \sin\theta)}{ka \sin\theta},
   \qquad D(0) = 1

The main lobe narrows as ``ka`` grows; its first null is at
:math:`ka \sin\theta = 3.8317` (the first zero of ``J1``), which exists only
once
:math:`ka > 3.8317`. The **directivity factor** ``Q`` (on-axis intensity over
the
intensity of a point source of equal power radiating into the full sphere) and
the **directivity index** :math:`DI = 10 \log_{10} Q` follow from integrating
:math:`|D|^2` over the radiating hemisphere (Beranek & Mellow Eq. (4.142), PDF
page 197, printed p. 192),

.. math::

   Q = \frac{2}{\int_0^{\pi/2} |D(\theta)|^2 \sin\theta \, d\theta}
     = \frac{(ka)^2}{R_1(2ka)}

The integral is the power the piston radiates, so it closes on the radiation
resistance: the right-hand side is Eq. (4.143), on the same page, with
:math:`D(0) = 1` and the specific radiation resistance
:math:`\rho c R_1(2ka)` of Eq. (13.117). The
library evaluates that closed form, with no quadrature. Below :math:`ka = 1`
the ratio :math:`R_1(2ka) / (ka)^2` is summed from its power series, which the
series of :math:`J_1` (Eq. (A2.71), PDF page 842, printed p. 844) gives term
by term,

.. math::

   \frac{R_1(2ka)}{(ka)^2}
     = \sum_{m=0}^{\infty} \frac{(-1)^m (ka)^{2m}}{(m+1)!\,(m+2)!}
     = \frac{1}{2} - \frac{(ka)^2}{12} + \frac{(ka)^4}{144} - \dots

because :math:`1 - 2 J_1(x)/x` subtracts two nearly equal numbers there and
loses digits as :math:`x^2` shrinks. ``Q`` tends to 2 (:math:`DI = 3.01` dB,
the half-space baffle gain) at low ``ka`` and to :math:`(ka)^2`
(:math:`DI \sim 20 \log_{10} ka`) at high ``ka``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, overload

import numpy as np
from scipy import special

from .._internal.frozen import OwnsArrays, read_only
from .._internal.types import as_float_or_array
from .._internal.validation import (
    real_array,
    require_finite_fields,
    require_positive,
    require_ranks,
    require_same_length,
)

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.projections.polar import PolarAxes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, RealScalar, RealValues

__all__ = [
    "PistonDirectivity",
    "RadiatingPistonResult",
    "piston_directivity",
    "piston_directivity_pattern",
    "piston_reactance",
    "piston_resistance",
    "radiating_piston",
]

#: Reference characteristic impedance factors of air at 20 degC, 101.325 kPa.
_RHO_AIR = 1.206
_C_AIR = 343.0

#: Upper end of the ``ka`` range over which :math:`R_1(2ka)` and the
#: directivity factor are summed from the power series of
#: :math:`R_1(2ka) / (ka)^2` rather than from :math:`1 - 2 J_1(x) / x`. The
#: subtraction loses about :math:`8 \varepsilon / x^2` of relative accuracy, so
#: it is already 1e-8 off at ``x = 2ka = 3.7e-4`` and has no correct digit
#: left below ``x = 3e-8``; at ``ka = 1`` both forms are within one rounding of
#: each other, and the alternating series has no cancellation to speak of there.
_SERIES_KA_LIMIT = 1.0

#: Coefficients :math:`(-1)^m / ((m+1)!\,(m+2)!)` of the power series of
#: :math:`R_1(2ka) / (ka)^2` in :math:`(ka)^2`, from the series of
#: :math:`J_1` (Beranek & Mellow Eq. (A2.71), PDF page 842, printed p. 844),
#: lowest order first. Twelve
#: terms: on the range the series serves, :math:`(ka)^2 \le 1`, the first term
#: left out is below :math:`1 / (13!\,14!) = 1.8 \times 10^{-21}`, far under
#: the rounding of the leading :math:`1/2`.
_RESISTANCE_SERIES = tuple(
    (-1.0) ** m / (math.factorial(m + 1) * math.factorial(m + 2)) for m in range(12)
)


def _resistance_over_ka_squared(ka: NDArray[np.float64]) -> NDArray[np.float64]:
    r""":math:`R_1(2ka) / (ka)^2` by its power series, for :math:`0 \le ka \le 1`.

    The ratio tends to 1/2 as ``ka`` tends to 0, where :math:`R_1` itself
    vanishes, so it is exact at ``ka = 0`` and never divides.
    """
    return np.asarray(
        np.polynomial.polynomial.polyval(ka * ka, _RESISTANCE_SERIES), dtype=np.float64
    )


@overload
def piston_resistance[S: RealScalar](x: S) -> float: ...


@overload
def piston_resistance[V: RealValues](x: V) -> NDArray[np.float64]: ...


@overload
def piston_resistance[A: NumericArrayLike](x: A) -> float | NDArray[np.float64]: ...


def piston_resistance(x: NumericArrayLike) -> float | NDArray[np.float64]:
    r"""Piston resistance function :math:`R_1(x) = 1 - 2 J_1(x) / x`.

    The real part of the normalized radiation impedance of a baffled circular
    piston, as a function of :math:`x = 2ka` (Beranek & Mellow Eq. (13.117),
    PDF page 635, printed p. 635).
    It rises as :math:`x^2 / 8 = (ka)^2 / 2` at low ``x`` and tends to 1 at
    high ``x``. Up to :math:`x = 2` it is summed from its power series
    (Beranek & Mellow Eq. (A2.71), PDF page 842, printed p. 844), because the
    difference
    :math:`1 - 2 J_1(x) / x` loses its digits as ``x`` shrinks.

    :param x: Argument :math:`x = 2ka` (scalar or array), dimensionless.
    :return: ``R1(x)``; a ``float`` for a number; an array for a sequence or an array, a
        zero-dimensional one included.
    :raises TypeError: if ``x`` holds a text or a value that is not a real number.
    """
    arr = real_array(x, "x")
    if np.any(arr < 0.0) or not np.all(np.isfinite(arr)):
        msg = "'x' must be non-negative and finite."
        raise ValueError(msg)
    ka = 0.5 * arr
    small = ka <= _SERIES_KA_LIMIT
    # Each branch is evaluated on the whole array, so the other branch's
    # points are moved to a harmless argument first: the closed form never
    # sees x = 0 and the series never sees a ka it does not converge fast at.
    series_ka = np.where(small, ka, 0.0)
    closed_x = np.where(small, 1.0, arr)
    series = series_ka * series_ka * _resistance_over_ka_squared(series_ka)
    closed = 1.0 - 2.0 * special.j1(closed_x) / closed_x
    out = np.where(small, series, closed)
    return as_float_or_array(out, like=(x,))


@overload
def piston_reactance[S: RealScalar](x: S) -> float: ...


@overload
def piston_reactance[V: RealValues](x: V) -> NDArray[np.float64]: ...


@overload
def piston_reactance[A: NumericArrayLike](x: A) -> float | NDArray[np.float64]: ...


def piston_reactance(x: NumericArrayLike) -> float | NDArray[np.float64]:
    r"""Piston reactance function :math:`X_1(x) = 2 H_1(x) / x` (``H1`` Struve
    order 1).

    The imaginary part of the normalized radiation impedance of a baffled
    circular piston (Beranek & Mellow Eq. (13.118), PDF page 635, printed
    p. 635). It rises as
    :math:`(8 / 3\pi) ka` (mass-like) at low :math:`x = 2ka` and decays to 0
    at high ``x``.

    :param x: Argument :math:`x = 2ka` (scalar or array), dimensionless.
    :return: ``X1(x)``; a ``float`` for a number; an array for a sequence or an array, a
        zero-dimensional one included.
    :raises TypeError: if ``x`` holds a text or a value that is not a real number.
    """
    arr = real_array(x, "x")
    if np.any(arr < 0.0) or not np.all(np.isfinite(arr)):
        msg = "'x' must be non-negative and finite."
        raise ValueError(msg)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = 2.0 * special.struve(1, arr) / arr
    # H1(x)/x -> 0 as x -> 0 (H1 ~ 2 x^2 / 3 pi), so X1 -> 0; the 0/0 at x = 0
    # is the only non-finite point (the input is validated finite).
    out = np.where(np.isfinite(out), out, 0.0)
    return as_float_or_array(out, like=(x,))


@overload
def piston_directivity[S1: RealScalar, S2: RealScalar](ka: S1, theta: S2) -> float: ...


@overload
def piston_directivity[V: RealValues, A2: NumericArrayLike](
    ka: V, theta: A2
) -> NDArray[np.float64]: ...


@overload
def piston_directivity[S1: RealScalar, V: RealValues](
    ka: S1, theta: V
) -> NDArray[np.float64]: ...


@overload
def piston_directivity[A1: NumericArrayLike, A2: NumericArrayLike](
    ka: A1, theta: A2
) -> float | NDArray[np.float64]: ...


def piston_directivity(
    ka: NumericArrayLike, theta: NumericArrayLike
) -> float | NDArray[np.float64]:
    r"""Far-field directivity :math:`D = 2 J_1(ka \sin\theta) / (ka \sin\theta)`.

    The pressure amplitude of a baffled circular piston relative to its
    on-axis value (Beranek & Mellow Eq. (13.102), PDF page 628, printed
    p. 628), normalized so
    :math:`D(0) = 1`.

    :param ka: Wavenumber-radius product ``ka`` (scalar or array).
    :param theta: Polar angle from the axis, rad (scalar or array). Broadcast
        against ``ka``.
    :return: ``D``; a ``float`` when ``ka`` and ``theta`` are both numbers; an array of
        their broadcast shape when one is a sequence or an array, a zero-dimensional one
        included.
    :raises TypeError: if ``ka`` or ``theta`` holds a text or a value that is not a real
        number.
    """
    ka_arr = real_array(ka, "ka")
    theta_arr = real_array(theta, "theta")
    if np.any(ka_arr < 0.0) or not np.all(np.isfinite(ka_arr)):
        msg = "'ka' must be non-negative and finite."
        raise ValueError(msg)
    if not np.all(np.isfinite(theta_arr)):
        msg = "'theta' must be finite."
        raise ValueError(msg)
    try:
        np.broadcast_shapes(ka_arr.shape, theta_arr.shape)
    except ValueError:
        msg = (
            "'ka' and 'theta' must broadcast together; got shapes "
            f"{ka_arr.shape} and {theta_arr.shape}."
        )
        raise ValueError(msg) from None
    u = ka_arr * np.sin(theta_arr)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = 2.0 * special.j1(u) / u
    # 2 J1(u)/u -> 1 as u -> 0 (on-axis, or ka = 0): the 0/0 there is the only
    # non-finite point and is set to that limit.
    out = np.where(np.isfinite(out), out, 1.0)
    return as_float_or_array(out, like=(ka, theta))


#: Default polar-angle grid of the directivity pattern: 361 points spanning the
#: front hemisphere ``-90 deg`` to ``+90 deg`` (the baffle blocks the rear),
#: 0.5 deg apart, so the beam pattern is smooth even for a narrow high-``ka``
#: main lobe.
_DEFAULT_DIRECTIVITY_ANGLES = read_only(np.radians(np.linspace(-90.0, 90.0, 361)))


@dataclass(frozen=True)
class PistonDirectivity(OwnsArrays):
    r"""Far-field directivity pattern of a baffled circular piston.

    Bundles the far-field directivity
    :math:`D(\theta) = 2 J_1(ka \sin\theta) / (ka \sin\theta)` (Beranek &
    Mellow Eq. (13.102), PDF page 628, printed p. 628) of one or more baffled
    circular pistons over a shared
    polar-angle grid, so the classic beam pattern can be drawn with
    :meth:`plot`. The maths is :func:`piston_directivity`; this is a thin,
    plottable bundle around it.

    :ivar angles_rad: Polar angles ``theta`` from the axis, rad.
    :ivar ka: Wavenumber-radius products ``ka``, one per pattern (a 1-D array).
    :ivar directivity: Linear directivity :math:`D(\theta)`, normalized so
        :math:`D(0) = 1`, as a ``(len(ka), len(angles))`` array; row ``i`` is
        the pattern for ``ka[i]``.
    :ivar directivity_db: Directivity in dB,
        :math:`20 \log_{10} \lvert D\rvert`, same shape as
        :attr:`directivity` (the side-lobe nulls floor at a large negative
        value rather than ``-inf``).
    """

    angles_rad: NDArray[np.float64]
    ka: NDArray[np.float64]
    directivity: NDArray[np.float64]
    directivity_db: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a bundle whose pattern matrix does not match its two grids.

        The matrix is indexed by position on both sides: :meth:`plot` loops
        over :attr:`ka` and reads row ``i`` as the pattern of ``ka[i]``,
        drawing its columns over :attr:`angles_rad`. Neither pairing is recorded
        anywhere else, and only one of the ways they can disagree is quiet.
        A matrix one row short runs that loop off the end of it, and the row
        that is not there comes back as an ``IndexError`` out of NumPy; a
        column count that differs in either direction is refused by matplotlib
        with ``x and y must have same first dimension``. Both come from inside
        the drawing code and name no field. A matrix one row too many is the
        silent one: the loop stops at the last ``ka``, so the extra pattern is
        never drawn: no curve, no legend entry and no complaint.

        :raises ValueError: if the pattern matrix disagrees with either grid.
        """
        require_ranks(self, angles_rad=1, ka=1, directivity=2, directivity_db=2)
        require_same_length(self, "ka", "directivity", "directivity_db", axis="pattern")
        require_same_length(
            self,
            "angles_rad",
            ("directivity", 1),
            ("directivity_db", 1),
            axis="polar angle",
        )

    def plot(
        self, ax: PolarAxes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> PolarAxes:
        """Plot the far-field directivity (beam) pattern on a polar axes.

        Draws the directivity in dB against the polar angle: one curve per
        ``ka`` value as a single family (still one concept, the directivity
        pattern). A polar axes is created when ``ax`` is ``None``. Requires
        matplotlib (the ``[plot]`` extra).

        :param ax: Existing (polar) axes, or ``None`` to create a figure.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to the ``Axes.plot`` call when the result
            holds a single ``ka``; ignored for a multi-``ka`` family so one
            user color or label cannot collapse the per-curve styling.
        :return: The polar axes.
        :raises ValueError: If *ax* is not a polar axes.
        """
        from .._i18n import check_language
        from .._plot.electroacoustics import plot_piston_directivity

        check_language(language)
        return plot_piston_directivity(self, ax=ax, language=language, **kwargs)


def piston_directivity_pattern(
    ka: NumericArrayLike,
    *,
    angles_rad: NumericArrayLike | None = None,
) -> PistonDirectivity:
    r"""Far-field directivity pattern of one or more baffled circular pistons.

    Samples the directivity
    :math:`D(\theta) = 2 J_1(ka \sin\theta) / (ka \sin\theta)`
    (Beranek & Mellow Eq. (13.102), PDF page 628, printed p. 628) at every
    ``ka`` over a polar-angle grid and
    bundles it into a :class:`PistonDirectivity` that exposes ``.plot()``. The
    main lobe narrows as ``ka`` grows; its first null appears once ``ka`` passes
    the first zero of ``J1`` (:math:`ka \sin\theta = 3.8317`).

    :param ka: Wavenumber-radius product(s) ``ka`` (scalar or 1-D array), each
        non-negative.
    :param angles_rad: Polar angles ``theta`` from the axis, rad (1-D). ``None``
        (default) uses 361 points spanning the front hemisphere ``-90 deg`` to
        ``+90 deg``, 0.5 deg apart.
    :return: A :class:`PistonDirectivity`.
    :raises TypeError: if ``angles_rad`` or ``ka`` holds a text or a value that is not a
        real number.
    """
    ka_arr = np.atleast_1d(real_array(ka, "ka"))
    if ka_arr.ndim != 1 or ka_arr.size == 0:
        msg = "'ka' must be a non-empty scalar or 1-D array."
        raise ValueError(msg)
    if np.any(ka_arr < 0.0) or not np.all(np.isfinite(ka_arr)):
        msg = "'ka' must be non-negative and finite."
        raise ValueError(msg)

    if angles_rad is None:
        angle_arr = _DEFAULT_DIRECTIVITY_ANGLES
    else:
        angle_arr = np.atleast_1d(real_array(angles_rad, "angles_rad"))
        if angle_arr.ndim != 1 or angle_arr.size == 0:
            msg = "'angles_rad' must be a non-empty 1-D array."
            raise ValueError(msg)
        if not np.all(np.isfinite(angle_arr)):
            msg = "'angles_rad' must be finite."
            raise ValueError(msg)

    directivity = np.asarray(
        piston_directivity(ka_arr[:, None], angle_arr[None, :]),
        dtype=np.float64,
    ).reshape(ka_arr.size, angle_arr.size)
    tiny = np.finfo(np.float64).tiny
    directivity_db = 20.0 * np.log10(np.maximum(np.abs(directivity), tiny))
    return PistonDirectivity(
        angles_rad=angle_arr,
        ka=ka_arr,
        directivity=directivity,
        directivity_db=directivity_db,
    )


def _directivity_index(ka: NDArray[np.float64]) -> NDArray[np.float64]:
    r"""Directivity index :math:`DI = 10 \log_{10} Q` per ``ka``, in closed form.

    :math:`Q = (ka)^2 / R_1(2ka)` (Beranek & Mellow Eq. (4.143), PDF page 197,
    printed p. 192, with the specific radiation resistance of Eq. (13.117),
    PDF page 635, printed p. 635), which equals the hemisphere integral
    :math:`2 / \int_0^{\pi/2} \lvert D \rvert^2 \sin\theta \, d\theta` of
    Eq. (4.142) on the same page as Eq. (4.143). Up to :math:`ka = 1` the ratio
    :math:`R_1(2ka) / (ka)^2` comes from its power series, so ``Q`` is 2 at
    ``ka = 0`` exactly (:math:`DI = 10 \log_{10} 2 = 3.01` dB, the half-space
    baffle gain) and keeps every digit just above it. Beyond it
    :math:`DI = 20 \log_{10} ka - 10 \log_{10} R_1(2ka)`, which tends to
    :math:`20 \log_{10} ka` as :math:`R_1 \to 1`.
    """
    small = ka <= _SERIES_KA_LIMIT
    series_ka = np.where(small, ka, 0.0)
    closed_ka = np.where(small, 1.0, ka)
    series = -10.0 * np.log10(_resistance_over_ka_squared(series_ka))
    closed = 20.0 * np.log10(closed_ka) - 10.0 * np.log10(
        np.asarray(piston_resistance(2.0 * closed_ka), dtype=np.float64)
    )
    return np.asarray(np.where(small, series, closed), dtype=np.float64)


@dataclass(frozen=True)
class RadiatingPistonResult(OwnsArrays):
    r"""Radiation impedance and directivity of a baffled circular piston.

    :ivar frequencies: Frequencies ``f``, Hz.
    :ivar ka: Wavenumber-radius product ``ka`` at each frequency.
    :ivar resistance: Normalized piston resistance :math:`R_1(2ka)` (real
        part of :math:`Z_\mathrm{r} / (\rho c S)`).
    :ivar reactance: Normalized piston reactance :math:`X_1(2ka)`
        (imaginary part of :math:`Z_\mathrm{r} / (\rho c S)`).
    :ivar radiation_resistance: Mechanical radiation resistance
        :math:`\rho c S R_1`, N s/m.
    :ivar radiation_reactance: Mechanical radiation reactance
        :math:`\rho c S X_1`, N s/m.
    :ivar radiation_mass: Low-frequency accreted air mass
        :math:`M_\mathrm{r} = 8 \rho a^3/3`, kg (a single value; the mass limit of
        ``radiation_reactance / omega``).
    :ivar directivity_index: Directivity index
        :math:`DI = 10 \log_{10} Q`, dB, with :math:`Q = (ka)^2 / R_1(2ka)`.
    :ivar angles_rad: Polar angles of ``directivity``, rad, or ``None`` if not
        requested.
    :ivar directivity: Far-field directivity :math:`D(\theta)` as a
        ``(n_freq, n_angle)`` array, or ``None`` if ``angles_rad`` was not given.
    :ivar radius: Piston radius ``a``, m.
    :ivar speed_of_sound: Speed of sound ``c``, m/s.
    :ivar density: Air density :math:`\rho`, kg/m3.
    """

    frequencies: NDArray[np.float64]
    ka: NDArray[np.float64]
    resistance: NDArray[np.float64]
    reactance: NDArray[np.float64]
    radiation_resistance: NDArray[np.float64]
    radiation_reactance: NDArray[np.float64]
    radiation_mass: float
    directivity_index: NDArray[np.float64]
    angles_rad: NDArray[np.float64] | None
    directivity: NDArray[np.float64] | None
    radius: float
    speed_of_sound: float
    density: float

    def __post_init__(self) -> None:
        """Reject a piston result whose quantities disagree along an axis.

        The impedance quantities are one curve each over the same frequency
        axis, and :meth:`plot` draws two of them against a third; the
        directivity pattern crosses that axis with the angle grid, carrying
        the frequencies down its rows and the angles across its columns, and
        :meth:`plot_geometry` picks one row by ``frequency_index`` to overlay
        the far-field lobe. That row is a positional lookup into an array that
        states nowhere how long it ought to be, so a pattern short of the
        frequency count draws the lobe of one frequency under the ``ka`` of
        another, silently and to scale. The angle axis is the loud half: a
        column count that disagrees with :attr:`angles_rad` is already refused
        further down, by ``'angles_rad' and 'directivity' must match.`` from the
        drawing helper. The check keeps it here so that one is raised at
        construction, against the result that carries it, instead of on the
        way to a figure.

        :raises ValueError: if a per-frequency quantity, or the pattern's
            angle axis, disagrees with the rest.
        """
        require_ranks(
            self,
            frequencies=1,
            ka=1,
            resistance=1,
            reactance=1,
            radiation_resistance=1,
            radiation_reactance=1,
            directivity_index=1,
            angles_rad=1,
            directivity=2,
        )
        require_same_length(
            self,
            "frequencies",
            "ka",
            "resistance",
            "reactance",
            "radiation_resistance",
            "radiation_reactance",
            "directivity_index",
            "directivity",
            axis="frequency",
        )
        require_same_length(self, "angles_rad", ("directivity", 1), axis="polar angle")
        # Finiteness is a construction invariant, not a rendering question:
        # :func:`piston_directivity` validates its inputs and patches the
        # on-axis 0/0 to its limit, so no producer emits a non-finite
        # pattern; one smuggled NaN would silently drop the whole lobe from
        # :meth:`plot_geometry` (the lobe's peak turns NaN and its `> 0`
        # gate turns False). The shared guard is what runs it, so that a
        # field holding something that is not a number at all is refused by
        # name too, instead of reaching ``np.isfinite`` as an anonymous
        # ``TypeError`` raised from inside numpy.
        require_finite_fields(self, "angles_rad", "directivity")

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the normalized piston resistance and reactance against ``ka``.

        Reproduces the classic Beranek & Mellow figure: ``R1`` rising to 1 and
        ``X1`` peaking then decaying, over the ``ka`` range of the result.
        Requires matplotlib (the ``[plot]`` extra).

        :param language: Label language, ``"en"`` (default) or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.electroacoustics import plot_piston_impedance

        check_language(language)
        return plot_piston_impedance(self, ax=ax, language=language, **kwargs)

    def plot_geometry(
        self,
        ax: Axes | None = None,
        *,
        frequency_index: int | np.integer[Any] = -1,
        language: Language = "en",
        **kwargs: Any,
    ) -> Axes:
        """Draw the baffled piston to scale, with its directivity lobe.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param ax: Existing axes, or ``None`` to create a figure.
        :param frequency_index: Index of the frequency whose far-field lobe
            is overlaid (default: the highest); ignored when the result
            carries no directivity.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to the piston rectangle.
        :raises TypeError: if ``frequency_index`` is not a single number.
        :raises ValueError: if ``frequency_index`` does not index one of the
            computed frequencies, when the result carries a directivity.
        """
        from .._i18n import check_language
        from .._plot.geometry import plot_piston_result_geometry

        check_language(language)
        return plot_piston_result_geometry(
            self,
            ax=ax,
            frequency_index=frequency_index,
            language=language,
            **kwargs,
        )


def radiating_piston(
    radius: float,
    frequencies: NumericArrayLike,
    *,
    speed_of_sound: float = _C_AIR,
    density: float = _RHO_AIR,
    angles_rad: NumericArrayLike | None = None,
) -> RadiatingPistonResult:
    r"""Radiation impedance and directivity of a rigid baffled circular
    piston.

    Evaluates the piston resistance :math:`R_1(2ka)` and reactance
    :math:`X_1(2ka)`, the mechanical radiation impedance
    :math:`\rho c S (R_1 + j X_1)`, the low-frequency radiation mass
    :math:`8 \rho a^3 / 3` and the directivity index over the given
    frequencies (Beranek & Mellow §4.4). Pass ``angles_rad`` to also sample
    the far-field directivity pattern :math:`D(\theta)`.

    :param radius: Piston radius ``a``, m.
    :param frequencies: Frequencies ``f``, Hz (scalar or 1-D array), all > 0.
    :param speed_of_sound: Speed of sound ``c``, m/s (default 343).
    :param density: Air density :math:`\rho`, kg/m3 (default 1.206).
    :param angles_rad: Optional polar angles ``theta`` from the axis, rad, at which
        to sample the directivity pattern.
    :return: A :class:`RadiatingPistonResult`.
    :raises TypeError: if ``density``, ``radius`` or ``speed_of_sound`` is not a single
        number, or ``angles_rad`` or ``frequencies`` holds a text or a value that is not
        a real number.
    """
    a = require_positive(radius, "radius")
    c = require_positive(speed_of_sound, "speed_of_sound")
    rho = require_positive(density, "density")
    f = np.atleast_1d(real_array(frequencies, "frequencies"))
    if f.ndim != 1 or f.size == 0:
        msg = "'frequencies' must be a non-empty 1-D array."
        raise ValueError(msg)
    if np.any(f <= 0.0) or not np.all(np.isfinite(f)):
        msg = "'frequencies' must be positive and finite."
        raise ValueError(msg)

    omega = 2.0 * np.pi * f
    k = omega / c
    ka = k * a
    area = np.pi * a**2
    r1 = np.asarray(piston_resistance(2.0 * ka), dtype=np.float64)
    x1 = np.asarray(piston_reactance(2.0 * ka), dtype=np.float64)
    rho_c_s = rho * c * area
    radiation_mass = 8.0 * rho * a**3 / 3.0
    di = _directivity_index(ka)

    directivity: NDArray[np.float64] | None = None
    angle_arr: NDArray[np.float64] | None = None
    if angles_rad is not None:
        angle_arr = np.atleast_1d(real_array(angles_rad, "angles_rad"))
        if angle_arr.ndim != 1 or angle_arr.size == 0:
            msg = "'angles_rad' must be a non-empty 1-D array."
            raise ValueError(msg)
        if not np.all(np.isfinite(angle_arr)):
            msg = "'angles_rad' must be finite."
            raise ValueError(msg)
        directivity = np.asarray(
            piston_directivity(ka[:, None], angle_arr[None, :]),
            dtype=np.float64,
        )

    return RadiatingPistonResult(
        frequencies=f,
        ka=ka,
        resistance=r1,
        reactance=x1,
        radiation_resistance=rho_c_s * r1,
        radiation_reactance=rho_c_s * x1,
        radiation_mass=radiation_mass,
        directivity_index=di,
        angles_rad=angle_arr,
        directivity=directivity,
        radius=a,
        speed_of_sound=c,
        density=rho,
    )
