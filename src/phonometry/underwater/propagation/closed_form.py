#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Underwater sound propagation: propagation loss (closed-form).

Propagation loss ``PL``, :math:`N_\mathrm{PL}` (dB) is the difference between
the source level in a given direction and the mean-square sound pressure level
at the receiver, :math:`N_\mathrm{PL}(x) = L_\mathrm{S} - L_p(x)` (ISO 18405:2017,
3.4.1.4). Here it is the sum of geometrical spreading and volume absorption:

* :func:`spreading_loss`: geometrical spreading, :math:`20 \log_{10} R`
  (spherical), :math:`10 \log_{10} R` (cylindrical) or spherical-then-cylindrical
  (``"practical"``).
* :func:`seawater_absorption`: the volume absorption coefficient
  :math:`\alpha` in
  dB/km, from three coexisting formulations selectable through ``model``:
  Francois & Garrison (1982, the default and reference), Ainslie & McColm (1998,
  a legible simplification of it) and Thorp (1967, a frequency-only form).
* :func:`propagation_loss`: the total
  :math:`\mathrm{PL} = \text{spreading} + \alpha R` versus range,
  returned as a :class:`PropagationLossResult` with a ``.plot()``.

Not *transmission loss*, which ISO 18405:2017, 3.4.1.3 reserves for the
reduction in a specified level between two specified points and whose Note 6 to
entry deprecates as a synonym of this quantity.

Sources (clean-room, implemented from the published equations): Francois &
Garrison, JASA 72 (1982) via Medwin & Clay; Ainslie & McColm, JASA 103 (1998);
Thorp (1967) via Etter (2003). Absorption is validated by the mutual agreement of
Francois-Garrison and Ainslie-McColm (~10 % as the latter's paper states;
marginally exceeded at the extreme corners of the stated domain, e.g. 10.4 % at
T = −6 °C / 1 MHz and 12.3 % at z = 7 km, a property of the published
simplification, both transcriptions verified digit-for-digit).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, overload

import numpy as np

from ..._internal.boundary import settled
from ..._internal.fit_range import FitRange, outside
from ..._internal.frozen import OwnsArrays
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    real_array,
    require_above_absolute_zero,
    require_choice,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ..._internal.warnings import advisories_held, warn_caller
from ...fluids import FluidWarning

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import NumericArrayLike, RealScalar, RealValues

__all__ = [
    "PropagationLossResult",
    "propagation_loss",
    "seawater_absorption",
    "spreading_loss",
]

#: The three seawater absorption models (Francois-Garrison, Ainslie-McColm,
#: Thorp).
AbsorptionModel = Literal["francois-garrison", "ainslie-mccolm", "thorp"]

#: A geometric spreading law of :func:`spreading_loss`.
SpreadingLaw = Literal["spherical", "cylindrical", "practical"]
_SPREADING_LAWS: tuple[SpreadingLaw, ...] = ("spherical", "cylindrical", "practical")

_ABSORPTION_MODELS: tuple[AbsorptionModel, ...] = (
    "francois-garrison",
    "ainslie-mccolm",
    "thorp",
)
#: Metres per kilometre.
_M_PER_KM = 1000.0
#: Francois-Garrison pure-water (A3) coefficient boundary, in degrees Celsius:
#: the "20 C switch" between the two published A3 cubics (see the note in
#: _francois_garrison -- they do not meet exactly there).
_FG_A3_SWITCH_T_C = 20.0

#: How the ranges below name what they hold.
_TEMPERATURE = "a temperature of"
_SALINITY = "a salinity of"
_DEPTH = "a depth of"

#: The conditions Francois & Garrison (1982) state for their equation. Part II,
#: PDF page 11 (printed p. 1889): 200 Hz to 1 MHz and depths to 5000 m. Part II,
#: PDF page 10 (printed p. 1888): below 200 Hz a scattering loss that may exceed
#: the boric acid term, that term measured at salinities of 34 to 41 from -2 degC
#: to 22 degC, and Table IV printed to 30 degC at salinities of 30 and 35. Part I,
#: PDF page 11 (printed p. 906): the magnesium sulfate measured from 30 to 35.
#: The range is the union of those waters. They state none for the pH. Above
#: 500 kHz the water of :data:`_FRANCOIS_GARRISON_HIGH_WATER` holds as well.
_FRANCOIS_GARRISON_RANGES = (
    FitRange("a frequency of", 200.0, 1e6, "Hz"),
    FitRange(_TEMPERATURE, -2.0, 30.0, "degC"),
    FitRange(_SALINITY, 30.0, 41.0, ""),
    FitRange(_DEPTH, 0.0, 5000.0, "m"),
)
#: Above this frequency the absorption is mostly that of pure water, which was
#: measured in the laboratory, and the equation holds in more waters.
_FRANCOIS_GARRISON_HIGH_HZ = 500e3
#: The water Francois & Garrison (1982) state there: 0 degC to 30 degC,
#: salinities of 0 to 40 and depths to 10 000 m (Part I, PDF page 11, printed
#: p. 906). The water above reaches 1 MHz too, so a water holds when it lies
#: whole in the one or in the other: -1 degC is in the first alone and 6000 m
#: in this one alone, and no range stated has the two together.
_FRANCOIS_GARRISON_HIGH_WATER = (
    FitRange(_TEMPERATURE, 0.0, 30.0, "degC"),
    FitRange(_SALINITY, 0.0, 40.0, ""),
    FitRange(_DEPTH, 0.0, 10_000.0, "m"),
)
#: The conditions over which Ainslie & McColm (1998), PDF page 1 (printed
#: p. 1671), hold to within 10 % of Francois & Garrison, each varied alone
#: about 10 degC, a salinity of 35, pH 8 and the surface.
_AINSLIE_MCCOLM_RANGES = (
    FitRange("a frequency of", 100.0, 1e6, "Hz"),
    FitRange(_TEMPERATURE, -6.0, 35.0, "degC"),
    FitRange(_SALINITY, 5.0, 50.0, ""),
    FitRange(_DEPTH, 0.0, 7000.0, "m"),
    FitRange("a pH of", 7.7, 8.3, ""),
)
#: Thorp's formula is "valid at frequencies below 50 kHz" (Etter 2003, printed
#: p. 80, beside Eq. (3.8)), so 50 kHz itself is already outside.
_THORP_LIMIT_HZ = 50_000.0


def _positive(value: float, name: str) -> float:
    require_scalar(value, name)
    scalar = float(value)
    if not np.isfinite(scalar) or scalar <= 0.0:
        msg = f"'{name}' must be a positive, finite number."
        raise ValueError(msg)
    return scalar


def _positive_array(values: NumericArrayLike, name: str) -> NDArray[np.float64]:
    arr = np.atleast_1d(real_array(values, name))
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        msg = f"'{name}' must be finite and non-empty."
        raise ValueError(msg)
    if np.any(arr <= 0.0):
        msg = f"'{name}' must be strictly positive."
        raise ValueError(msg)
    return arr


@overload
def spreading_loss[S: RealScalar](
    range_m: S,
    *,
    law: SpreadingLaw = ...,
    transition_range: float | None = ...,
) -> float: ...


@overload
def spreading_loss[V: RealValues](
    range_m: V,
    *,
    law: SpreadingLaw = ...,
    transition_range: float | None = ...,
) -> NDArray[np.float64]: ...


@overload
def spreading_loss[A: NumericArrayLike](
    range_m: A,
    *,
    law: SpreadingLaw = ...,
    transition_range: float | None = ...,
) -> float | NDArray[np.float64]: ...


def spreading_loss(
    range_m: NumericArrayLike,
    *,
    law: SpreadingLaw = "spherical",
    transition_range: float | None = None,
) -> float | NDArray[np.float64]:
    r"""Geometrical spreading loss, in dB.

    ``"spherical"`` gives :math:`20 \log_{10}(R)` (free field), ``"cylindrical"``
    gives :math:`10 \log_{10}(R)` (perfect waveguide) and ``"practical"`` is
    spherical up to ``transition_range`` ``R0`` then cylindrical:
    :math:`20 \log_{10}(R_0) + 10 \log_{10}(R/R_0)` (mode stripping in a channel).

    :param range_m: Range ``R`` from the source, in metres (scalar or array,
        strictly positive).
    :param law: ``"spherical"`` (default), ``"cylindrical"`` or ``"practical"``.
    :param transition_range: Transition range ``R0`` in metres; required for
        ``"practical"``.
    :return: Spreading loss per range, in dB. A ``float`` for a number, an array for a
        sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``transition_range`` is not a single number, or ``law`` is not
        a text, or ``range_m`` holds a text or a value that is not a real number.
    """
    r = _positive_array(range_m, "range_m")
    key = require_choice(law, "law", _SPREADING_LAWS)
    if key == "spherical":
        return as_float_or_array(20.0 * np.log10(r), like=(range_m,))
    if key == "cylindrical":
        return as_float_or_array(10.0 * np.log10(r), like=(range_m,))
    # "practical"
    if transition_range is None:
        msg = "'transition_range' is required for the 'practical' law."
        raise ValueError(msg)
    r0 = _positive(transition_range, "transition_range")
    return as_float_or_array(
        np.where(
            r <= r0, 20.0 * np.log10(r), 20.0 * np.log10(r0) + 10.0 * np.log10(r / r0)
        ),
        like=(range_m,),
    )


def _thorp(f_khz: NDArray[np.float64]) -> NDArray[np.float64]:
    return 1.0936 * (
        0.1 * f_khz**2 / (1.0 + f_khz**2) + 40.0 * f_khz**2 / (4100.0 + f_khz**2)
    )


#: The Celsius-to-kelvin offset Francois & Garrison print inside their two
#: relaxation frequencies. It is 273, not 273.15, and it is normative: the pole
#: of this model therefore sits 0.15 degC above absolute zero.
_FG_KELVIN_OFFSET = 273.0


def _francois_garrison(
    f_khz: NDArray[np.float64], t: float, s: float, z_m: float, ph: float
) -> NDArray[np.float64]:
    # Sound speed c, printed as "q = 1412 + 3.21T + 1.19S + 0.0167z" in the
    # Medwin & Clay transcription (Eq. (3.4.30), printed p. 110) although the
    # same block divides by c; the original paper names it c. See ERRATA.
    c = 1412.0 + 3.21 * t + 1.19 * s + 0.0167 * z_m
    # Boric-acid factor A1 = (8.86/c)*10^(0.78 pH - 5) per the original paper
    # (Francois & Garrison 1982 Part II, Eq. (10)/Fig. 7), whose own Table IV
    # reproduces only with 8.86; the Medwin & Clay transcription (Eq. (3.4.30),
    # printed p. 110) prints 8.68 (digit transposition), biasing
    # boric-dominated bands by up to 1.7 %.
    a1 = (8.86 / c) * 10.0 ** (0.78 * ph - 5.0)
    f1 = 2.8 * (s / 35.0) ** 0.5 * 10.0 ** (4.0 - 1245.0 / (273.0 + t))
    a2 = 21.44 * (s / c) * (1.0 + 0.025 * t)
    p2 = 1.0 - 1.37e-4 * z_m + 6.2e-9 * z_m**2
    f2 = 8.17 * 10.0 ** (8.0 - 1990.0 / (273.0 + t)) / (1.0 + 0.0018 * (s - 35.0))
    # The two published A3 cubics do not meet exactly at the 20 C switch
    # (step of 1e-7*f^2 dB/km, i.e. 0.1 dB/km at 1 MHz, 0.03 % of alpha there);
    # inherent in the Francois-Garrison coefficients -- do not "fix" it.
    if t <= _FG_A3_SWITCH_T_C:
        a3 = 4.937e-4 - 2.59e-5 * t + 9.11e-7 * t**2 - 1.50e-8 * t**3
    else:
        a3 = 3.964e-4 - 1.146e-5 * t + 1.45e-7 * t**2 - 6.50e-10 * t**3
    p3 = 1.0 - 3.83e-5 * z_m + 4.9e-10 * z_m**2
    boric = a1 * f1 * f_khz**2 / (f_khz**2 + f1**2)
    mgso4 = a2 * p2 * f2 * f_khz**2 / (f_khz**2 + f2**2)
    water = a3 * p3 * f_khz**2
    return np.asarray(boric + mgso4 + water, dtype=np.float64)


def _ainslie_mccolm(
    f_khz: NDArray[np.float64], t: float, s: float, z_km: float, ph: float
) -> NDArray[np.float64]:
    f1 = 0.78 * (s / 35.0) ** 0.5 * np.exp(t / 26.0)
    f2 = 42.0 * np.exp(t / 17.0)
    boric = 0.106 * f1 * f_khz**2 / (f_khz**2 + f1**2) * np.exp((ph - 8.0) / 0.56)
    mgso4 = (
        0.52
        * (1.0 + t / 43.0)
        * (s / 35.0)
        * f2
        * f_khz**2
        / (f_khz**2 + f2**2)
        * np.exp(-z_km / 6.0)
    )
    water = 0.00049 * f_khz**2 * np.exp(-(t / 27.0 + z_km / 17.0))
    return np.asarray(boric + mgso4 + water, dtype=np.float64)


def _advise_above_thorp(f_hz: NDArray[np.float64]) -> None:
    """Warn when Thorp's formula is asked at 50 kHz or above."""
    highest = float(np.max(f_hz))
    # Settled no further out than twice the limit, which is out already: a
    # frequency near the largest float overflows when it is rounded.
    if float(settled(min(highest, 2.0 * _THORP_LIMIT_HZ))) >= _THORP_LIMIT_HZ:
        warn_caller(
            f"The 'thorp' absorption of sea water is valid below "
            f"{_THORP_LIMIT_HZ:.7g} Hz (asked for {highest:.7g} Hz): it has no "
            "term for the viscosity of the water and reads low above. The "
            "models 'francois-garrison' and 'ainslie-mccolm' go up to 1 MHz.",
            FluidWarning,
        )


def _advise_outside(
    model: AbsorptionModel,
    f_hz: NDArray[np.float64],
    water: tuple[float, ...],
) -> None:
    """Warn once when the frequency or the water is outside the model's ranges.

    A frequency below the lowest one a model states is let through, and only
    the docstring speaks of it. What the equation may leave out there is a loss
    by scattering, which Francois & Garrison (Part II, printed p. 1888) quote
    from 0.0002 dB/km to 0.004 dB/km: 0.4 dB in 100 km at most, in the band
    where the noise of ships is highest and every propagation loss is asked.
    """
    francois_garrison = model == "francois-garrison"
    frequency, *stated = (
        _FRANCOIS_GARRISON_RANGES if francois_garrison else _AINSLIE_MCCOLM_RANGES
    )
    water_left = outside(*zip(stated, water, strict=True))
    if water_left and francois_garrison and np.all(f_hz > _FRANCOIS_GARRISON_HIGH_HZ):
        high_left = outside(*zip(_FRANCOIS_GARRISON_HIGH_WATER, water, strict=True))
        water_left = f"{water_left}, or above 500 kHz {high_left}" if high_left else ""
    above = frequency.left_by(np.maximum(f_hz, frequency.low))
    left = ", ".join(phrase for phrase in (above, water_left) if phrase)
    if left:
        warn_caller(
            f"The {model!r} absorption of sea water holds over {left}: outside "
            "those conditions it is an extrapolation.",
            FluidWarning,
        )


@overload
def seawater_absorption[S: RealScalar](
    frequency_hz: S,
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: AbsorptionModel = ...,
) -> float: ...


@overload
def seawater_absorption[V: RealValues](
    frequency_hz: V,
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: AbsorptionModel = ...,
) -> NDArray[np.float64]: ...


@overload
def seawater_absorption[A: NumericArrayLike](
    frequency_hz: A,
    *,
    temperature_c: float = ...,
    salinity: float = ...,
    depth: float = ...,
    ph: float = ...,
    model: AbsorptionModel = ...,
) -> float | NDArray[np.float64]: ...


def seawater_absorption(
    frequency_hz: NumericArrayLike,
    *,
    temperature_c: float = 10.0,
    salinity: float = 35.0,
    depth: float = 0.0,
    ph: float = 8.0,
    model: AbsorptionModel = "francois-garrison",
) -> float | NDArray[np.float64]:
    r"""Volume absorption coefficient :math:`\alpha`, in dB/km.

    :param frequency_hz: Acoustic frequency, in Hz (scalar or array).
    :param temperature_c: Temperature ``T``, in degrees Celsius.
    :param salinity: Salinity ``S``, in parts per thousand.
    :param depth: Depth, in metres (``>= 0``).
    :param ph: Acidity (used by Francois-Garrison and Ainslie-McColm; default 8).
    :param model: ``"francois-garrison"`` (default), ``"ainslie-mccolm"`` or
        ``"thorp"`` (the Thorp 1967 frequency-only form of Etter, valid below
        50 kHz; ignores ``temperature_c``/``salinity``/``depth``/``ph``).
    :return: Absorption coefficient per frequency, in dB/km. A ``float`` for a number,
        an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If ``model`` is unknown or an input is invalid.
    :raises TypeError: if ``depth``, ``salinity`` or ``temperature_c`` is not a single
        number, or ``model`` is not a text, or ``frequency_hz`` holds a text or a value
        that is not a real number, or ``ph`` is not a single number.
    :warns FluidWarning: if the water lies outside the conditions the chosen
        model states for itself, or the frequency above them (50 kHz for
        ``"thorp"``, 1 MHz for the other two), once per call however many do.

    .. note::
        Each model states where it holds, and outside it the coefficient is an
        extrapolation. Francois & Garrison: 200 Hz to 1 MHz, -2 °C to 30 °C,
        salinities of 30 to 41, depths to 5000 m (Part II, printed pp. 1888
        and 1889). Where every frequency is above 500 kHz the water may lie
        instead in the range Part I (printed p. 906) states there, which is
        fresher and deeper: 0 °C to 30 °C, salinities of 0 to 40, depths to
        10 000 m. It has to lie whole in one of the two. Below 200 Hz a loss
        by scattering of up to 0.004 dB/km, which no model here holds, may
        exceed the boric acid term; that is too little to be warned about.
        Ainslie & McColm: within 10 % of the former from 100 Hz to 1 MHz, -6 °C
        to 35 °C, pH 7.7 to 8.3, salinities of 5 to 50, depths to 7 km, each
        varied alone (printed p. 1671). Thorp: below 50 kHz (Etter 2003, printed
        p. 80). Thorp's formula has no term for the viscosity of the water,
        whose absorption grows with the square of the frequency where the rest
        of the formula levels off: at 200 kHz it gives 39.8 dB/km and at 500 kHz
        43.2 dB/km, where Francois & Garrison give 54.5 and 124.7 dB/km in the
        default water.
    """
    require_scalar(ph, "ph")
    f_hz = _positive_array(frequency_hz, "frequency_hz")
    f_khz = f_hz / 1000.0
    require_scalar(temperature_c, "temperature_c")
    t = float(temperature_c)
    require_scalar(salinity, "salinity")
    s = float(salinity)
    require_scalar(depth, "depth")
    z = float(depth)
    if not (np.isfinite(t) and np.isfinite(s) and np.isfinite(z) and np.isfinite(ph)):
        msg = "'temperature_c', 'salinity', 'depth' and 'ph' must be finite."
        raise ValueError(msg)
    if s < 0.0 or z < 0.0:
        msg = "'salinity' and 'depth' must be non-negative."
        raise ValueError(msg)
    require_above_absolute_zero(t, "temperature_c")
    key = require_choice(model, "model", _ABSORPTION_MODELS)
    if key == "thorp":
        alpha = _thorp(f_khz)
        _advise_above_thorp(f_hz)
        return as_float_or_array(alpha, like=(frequency_hz,))
    if key == "francois-garrison":
        # This model has a pole of its own, 0.15 degC above absolute zero: its
        # relaxation frequencies are written 1245/(273 + t) and 1990/(273 + t)
        # with the 273 the paper prints, so the whole band (-273.15, -273.0]
        # clears the check above and then overflows or divides by zero, neither
        # of which names the argument that caused it. The printed 273 is
        # normative and stays; the guard goes in front of it.
        if _FG_KELVIN_OFFSET + t <= 0.0:
            msg = (
                "'temperature_c' must exceed -273 degC for the francois-garrison "
                "model, whose relaxation frequencies are printed as "
                "1245/(273 + t) and 1990/(273 + t)."
            )
            raise ValueError(msg)
        alpha = _francois_garrison(f_khz, t, s, z, float(ph))
        _advise_outside(key, f_hz, (t, s, z))
        return as_float_or_array(alpha, like=(frequency_hz,))
    # "ainslie-mccolm"
    alpha = _ainslie_mccolm(f_khz, t, s, z / _M_PER_KM, float(ph))
    _advise_outside(key, f_hz, (t, s, z, float(ph)))
    return as_float_or_array(alpha, like=(frequency_hz,))


@dataclass(frozen=True)
class PropagationLossResult(OwnsArrays):
    r"""Propagation loss versus range (closed-form).

    :ivar range_m: Ranges from the source, in metres.
    :ivar pl: Total propagation loss per range, in dB.
    :ivar spreading: Geometrical-spreading contribution per range, in dB.
    :ivar absorption: Volume-absorption contribution per range, in dB.
    :ivar frequency: The acoustic frequency, in Hz.
    :ivar absorption_db_per_km: The absorption coefficient :math:`\alpha`,
        in dB/km.
    :ivar law: The spreading law used. One of ``"spherical"``, ``"cylindrical"`` or
        ``"practical"``.
    :ivar model: The absorption model used. One of ``"francois-garrison"``,
        ``"ainslie-mccolm"`` or ``"thorp"``.
    """

    range_m: NDArray[np.float64]
    pl: NDArray[np.float64]
    spreading: NDArray[np.float64]
    absorption: NDArray[np.float64]
    frequency: float
    absorption_db_per_km: float
    law: SpreadingLaw
    model: AbsorptionModel

    def __post_init__(self) -> None:
        """Reject a loss curve whose terms do not run over the same ranges.

        The three curves are one decomposition, and it is a decomposition only
        range by range: ``pl`` is ``spreading + absorption`` at each entry of
        ``range_m``. That is what a reader takes it apart for (to subtract
        the absorption and put back the one a different water would charge, or
        to read the spreading law's exponent off its own term), and every one
        of those operations is elementwise. A term of another length is not
        obviously wrong to look at, since all three are losses in dB of
        entirely plausible size; it is wrong because each of its values then
        answers for a range the row beside it did not come from. The figure
        does stop on a length disagreement, all three curves being drawn
        against ``range_m``, but with matplotlib's own ``x and y must have
        same first dimension, but have shapes (4,) and (3,)``: shapes only,
        naming neither field, and raised by the drawing rather than by the
        result that was wrong all along.

        The ranks are pinned as well, because a count cannot see an extra
        axis. A ``pl`` of shape ``(n, 2)`` (two waters stacked side by side,
        or ``(range, loss)`` pairs kept in one array) carries one value per
        range on its first axis exactly as a single curve does, passes the
        length check, and reaches matplotlib, which draws every column it is
        handed: the figure comes back with a second total-loss curve and the
        ``Total PL`` legend row printed twice. A whole result of that shape is
        what :func:`propagation_loss` would build from ranges handed to it as
        a grid, the input check testing for finite positive values and not for
        rank: from a two-by-three grid the figure would come back with nine
        lines under three distinct legend labels, each one running down a
        column and so joining ranges that are not neighbours, the first of
        them straight from 100 m to 1000 m, with the 200 m and 400 m between
        them handed to two other lines.

        :raises ValueError: if any curve disagrees with ``range_m``, or if one
            carries an axis beyond the range axis.
        """
        require_ranks(self, range_m=1, pl=1, spreading=1, absorption=1)
        require_same_length(
            self, "range_m", "pl", "spreading", "absorption", axis="range"
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the propagation loss versus range with its two contributions.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.underwater import plot_propagation_loss

        return plot_propagation_loss(
            self, ax=ax, language=check_language(language), **kwargs
        )


def propagation_loss(
    range_m: NumericArrayLike,
    frequency_hz: float,
    *,
    law: SpreadingLaw = "spherical",
    temperature_c: float = 10.0,
    salinity: float = 35.0,
    depth: float = 0.0,
    ph: float = 8.0,
    model: AbsorptionModel = "francois-garrison",
    transition_range: float | None = None,
) -> PropagationLossResult:
    r"""Total propagation loss
    :math:`\mathrm{PL} = \text{spreading} + \alpha R` versus range.

    :param range_m: Range(s) from the source, in metres (scalar or array).
    :param frequency_hz: Acoustic frequency, in Hz.
    :param law: Spreading law (see :func:`spreading_loss`). One of ``"spherical"``,
        ``"cylindrical"`` or ``"practical"``.
    :param temperature_c: Temperature ``T``, in degrees Celsius.
    :param salinity: Salinity ``S``, in parts per thousand.
    :param depth: Depth, in metres.
    :param ph: Acidity (default 8).
    :param model: Absorption model (see :func:`seawater_absorption`). One of
        ``"francois-garrison"``, ``"ainslie-mccolm"`` or ``"thorp"``.
    :param transition_range: Transition range for the ``"practical"`` law, in m.
    :return: A :class:`PropagationLossResult`.
    :raises ValueError: If the inputs are invalid.
    :raises TypeError: if ``frequency_hz`` is not a single number, or ``law`` or
        ``model`` is not a text, or ``range_m`` holds a text or a value that is not a
        real number, or ``ph`` is not a single number.
    :warns FluidWarning: if the frequency or the water lies outside the
        conditions of the absorption model (see :func:`seawater_absorption`).
    """
    require_scalar(ph, "ph")
    f = _positive(frequency_hz, "frequency_hz")
    r = _positive_array(range_m, "range_m")
    spreading = spreading_loss(r, law=law, transition_range=transition_range)
    # The absorption advises on the water before the result refuses a grid of ranges.
    with advisories_held():
        alpha = float(
            seawater_absorption(
                f,
                temperature_c=temperature_c,
                salinity=salinity,
                depth=depth,
                ph=ph,
                model=model,
            )
        )
        absorption = alpha * (r / _M_PER_KM)
        return PropagationLossResult(
            range_m=r,
            pl=spreading + absorption,
            spreading=spreading,
            absorption=absorption,
            frequency=f,
            absorption_db_per_km=alpha,
            law=law,
            model=model,
        )
