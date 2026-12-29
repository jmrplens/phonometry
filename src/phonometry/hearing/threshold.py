#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Age-related hearing threshold (ISO 7029:2017) and audiometric reference zero
(ISO 389-7:2005).

Implements the statistical distribution of the hearing threshold of an
otologically normal population as a function of age and sex (ISO 7029:2017),
and the reference threshold of hearing under free-field and diffuse-field
listening (ISO 389-7:2005, Table 1), over the audiometric frequencies from
125 Hz to 8000 Hz.

ISO 7029 gives the median threshold deviation from the value at age 18 as
:math:`dH_\mathrm{md} = a \, (\mathrm{age} - 18)^b` (clause 4.2, Table 1) and the
spread around the
median as two half-Gaussian standard deviations ``su`` (worse than median) and
``sl`` (better than median), each a fifth-degree polynomial in ``age - 18``
(clause 4.3, Tables 2-5). A population fractile is obtained by shifting the
median by the standard-normal quantile times the appropriate spread
(clause 4.4 / Annex A).

The ages run from 18 to 80 years, and above 70 years the values from 3000 Hz to
8000 Hz are informative only (clause 4.1). A call past either age warns with
:class:`HearingThresholdWarning`. Past 80 years the polynomials of the spreads
are extrapolated, and where one of them has fallen to zero it is NaN with every
fractile on its side of the median.

The noise-induced permanent threshold shift of ISO 1999 (which combines a noise
component with this age component) is not part of this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final, Literal, overload

import numpy as np

from .._internal.frozen import OwnsArrays, read_only

# Imported to run, not only to type: typing.get_type_hints resolves the
# sex field of AgeThresholdResult in this module's namespace.
from .._internal.types import (
    Sex,  # noqa: TC001
    as_float_or_array,
)
from .._internal.validation import (
    real_array,
    require_choice,
    require_finite,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, warn_caller

if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import (
        FreeOrDiffuseField,
        NumericArrayLike,
        RealScalar,
        RealValues,
    )

__all__ = [
    "AUDIOMETRIC_FREQUENCIES_HZ",
    "EARPHONES",
    "EARPHONE_COUPLERS",
    "FIELDS",
    "RETSPL_FREQUENCIES_HZ",
    "SEXES",
    "AgeThresholdResult",
    "HearingThresholdWarning",
    "age_threshold",
    "earphone_reference_level",
    "hearing_level_to_coupler_spl",
    "reference_threshold",
]


# ---------------------------------------------------------------------------
# Normative constants.
# ---------------------------------------------------------------------------

#: Audiometric frequencies, in hertz (ISO 7029 Table 1 / ISO 389-7 Table 1).
AUDIOMETRIC_FREQUENCIES_HZ: NDArray[np.float64] = read_only(
    np.array(
        [
            125.0,
            250.0,
            500.0,
            750.0,
            1000.0,
            1500.0,
            2000.0,
            3000.0,
            4000.0,
            6000.0,
            8000.0,
        ],
        dtype=np.float64,
    )
)

#: Median coefficients ``(a, b)`` of ``dHmd = a*(age-18)**b`` (ISO 7029 Table 1).
_MEDIAN_MALE: NDArray[np.float64] = np.array(
    [
        [2.50e-6, 3.841],
        [1.39e-4, 2.832],
        [4.59e-4, 2.537],
        [5.70e-4, 2.512],
        [7.02e-4, 2.494],
        [1.09e-3, 2.446],
        [1.56e-3, 2.404],
        [2.54e-3, 2.350],
        [3.40e-3, 2.325],
        [4.53e-3, 2.315],
        [5.06e-3, 2.328],
    ],
    dtype=np.float64,
)
_MEDIAN_FEMALE: NDArray[np.float64] = np.array(
    [
        [6.16e-4, 2.451],
        [3.98e-4, 2.568],
        [2.61e-4, 2.708],
        [2.25e-4, 2.775],
        [2.21e-4, 2.805],
        [2.53e-4, 2.813],
        [3.12e-4, 2.792],
        [4.88e-4, 2.728],
        [7.37e-4, 2.660],
        [1.47e-3, 2.539],
        [2.53e-3, 2.439],
    ],
    dtype=np.float64,
)

#: Upper-spread ``su`` polynomial coefficients c0..c5 (ISO 7029 Table 2, male).
_SU_MALE: NDArray[np.float64] = np.array(
    [
        [4.63, 0.645, -8.85e-2, 3.69e-3, -5.98e-5, 3.39e-7],
        [5.27, 0.710, -9.13e-2, 3.64e-3, -5.74e-5, 3.22e-7],
        [4.98, 0.751, -9.20e-2, 3.68e-3, -5.84e-5, 3.28e-7],
        [4.65, 0.733, -8.81e-2, 3.59e-3, -5.76e-5, 3.24e-7],
        [4.42, 0.714, -8.54e-2, 3.57e-3, -5.82e-5, 3.29e-7],
        [4.14, 0.679, -8.04e-2, 3.52e-3, -5.89e-5, 3.35e-7],
        [4.10, 0.632, -7.53e-2, 3.46e-3, -5.94e-5, 3.40e-7],
        [4.29, 0.530, -6.28e-2, 3.09e-3, -5.37e-5, 2.95e-7],
        [4.68, 0.455, -5.52e-2, 2.95e-3, -5.30e-5, 2.92e-7],
        [5.61, 0.363, -4.72e-2, 2.92e-3, -5.58e-5, 3.12e-7],
        [6.62, 0.291, -4.16e-2, 2.92e-3, -5.85e-5, 3.33e-7],
    ],
    dtype=np.float64,
)
#: Lower-spread ``sl`` polynomial coefficients c0..c5 (ISO 7029 Table 3, male).
_SL_MALE: NDArray[np.float64] = np.array(
    [
        [3.34, 0.131, -2.02e-2, 1.12e-3, -2.28e-5, 1.57e-7],
        [3.32, 0.230, -2.54e-2, 1.20e-3, -2.27e-5, 1.46e-7],
        [3.43, 0.362, -4.11e-2, 1.87e-3, -3.44e-5, 2.21e-7],
        [3.60, 0.384, -4.43e-2, 1.98e-3, -3.55e-5, 2.22e-7],
        [3.77, 0.363, -4.19e-2, 1.82e-3, -3.14e-5, 1.89e-7],
        [3.93, 0.365, -4.22e-2, 1.79e-3, -2.96e-5, 1.70e-7],
        [4.01, 0.387, -4.47e-2, 1.87e-3, -3.02e-5, 1.69e-7],
        [4.11, 0.405, -4.56e-2, 1.86e-3, -2.83e-5, 1.46e-7],
        [4.09, 0.439, -4.78e-2, 1.92e-3, -2.84e-5, 1.40e-7],
        [4.01, 0.497, -4.97e-2, 1.93e-3, -2.67e-5, 1.18e-7],
        [3.90, 0.559, -5.62e-2, 2.40e-3, -3.92e-5, 2.29e-7],
    ],
    dtype=np.float64,
)
#: Upper-spread ``su`` polynomial coefficients c0..c5 (ISO 7029 Table 4, female).
_SU_FEMALE: NDArray[np.float64] = np.array(
    [
        [5.05, 0.400, -4.60e-2, 1.73e-3, -2.75e-5, 1.71e-7],
        [5.01, 0.481, -4.88e-2, 1.80e-3, -2.81e-5, 1.67e-7],
        [4.68, 0.510, -5.16e-2, 1.95e-3, -3.07e-5, 1.77e-7],
        [4.45, 0.511, -5.25e-2, 2.03e-3, -3.18e-5, 1.81e-7],
        [4.34, 0.492, -5.15e-2, 2.03e-3, -3.18e-5, 1.78e-7],
        [4.23, 0.479, -5.12e-2, 2.07e-3, -3.26e-5, 1.80e-7],
        [4.26, 0.456, -4.91e-2, 2.01e-3, -3.16e-5, 1.70e-7],
        [4.36, 0.476, -5.15e-2, 2.19e-3, -3.51e-5, 1.91e-7],
        [4.61, 0.477, -5.07e-2, 2.19e-3, -3.51e-5, 1.88e-7],
        [5.22, 0.483, -4.83e-2, 2.13e-3, -3.39e-5, 1.74e-7],
        [5.84, 0.516, -4.89e-2, 2.18e-3, -3.49e-5, 1.77e-7],
    ],
    dtype=np.float64,
)
#: Lower-spread ``sl`` polynomial coefficients c0..c5 (ISO 7029 Table 5, female).
_SL_FEMALE: NDArray[np.float64] = np.array(
    [
        [3.64, 0.047, 2.28e-3, -6.68e-5, -8.72e-7, 2.30e-8],
        [3.11, 0.226, -7.71e-3, 9.83e-5, -7.11e-7, 9.02e-9],
        [2.98, 0.338, -1.74e-2, 3.53e-4, -2.78e-6, 1.01e-8],
        [3.03, 0.378, -2.24e-2, 5.20e-4, -4.60e-6, 1.50e-8],
        [3.15, 0.382, -2.39e-2, 5.62e-4, -4.60e-6, 9.87e-9],
        [3.32, 0.387, -2.64e-2, 6.71e-4, -5.76e-6, 1.07e-8],
        [3.47, 0.392, -2.84e-2, 7.79e-4, -7.35e-6, 1.71e-8],
        [3.69, 0.392, -2.96e-2, 8.44e-4, -7.55e-6, 8.16e-9],
        [3.84, 0.402, -3.17e-2, 9.99e-4, -1.08e-5, 2.99e-8],
        [4.04, 0.403, -3.15e-2, 1.06e-3, -1.21e-5, 3.44e-8],
        [4.15, 0.413, -3.01e-2, 1.00e-3, -9.97e-6, 8.74e-9],
    ],
    dtype=np.float64,
)

_MEDIAN = {"male": _MEDIAN_MALE, "female": _MEDIAN_FEMALE}
_SU = {"male": _SU_MALE, "female": _SU_FEMALE}
_SL = {"male": _SL_MALE, "female": _SL_FEMALE}
SEXES: tuple[Sex, ...] = ("male", "female")

#: Reference threshold of hearing, in dB, free-field then diffuse-field, at
#: :data:`AUDIOMETRIC_FREQUENCIES_HZ` (ISO 389-7:2005 Table 1).
_REFERENCE_FREE: NDArray[np.float64] = np.array(
    [22.1, 11.4, 4.4, 2.4, 2.4, 2.4, -1.3, -5.8, -5.4, 4.3, 12.6],
    dtype=np.float64,
)
_REFERENCE_DIFFUSE: NDArray[np.float64] = np.array(
    [22.1, 11.4, 3.8, 1.2, 0.8, 1.0, -1.5, -4.0, -3.8, 1.4, 6.8],
    dtype=np.float64,
)
#: The listening conditions of ISO 389-7 Table 1, as every public ``field``
#: writes a sound field.
_REFERENCE = {"free": _REFERENCE_FREE, "diffuse": _REFERENCE_DIFFUSE}
FIELDS: tuple[FreeOrDiffuseField, ...] = ("free", "diffuse")

_REFERENCE_AGE = 18.0  # lower age limit of the ISO 7029 formulae.

#: The age, in years, the range of the standard ends at (ISO 7029:2017,
#: clause 4.1).
_MAX_AGE = 80.0

#: The age, in years, above which the values from
#: :data:`_INFORMATIVE_FROM_HZ` up are "for information only" (clause 4.1),
#: because the threshold of many subjects was off the scale of the audiometer
#: (its NOTE).
_MAX_SPECIFIED_AGE = 70.0
_INFORMATIVE_FROM_HZ = 3000.0


class HearingThresholdWarning(PhonometryWarning):
    """An age-related threshold past the ages ISO 7029 specifies it for."""


@dataclass(frozen=True)
class AgeThresholdResult(OwnsArrays):
    """Age-related hearing threshold distribution (ISO 7029:2017).

    All arrays are in dB and aligned with :data:`AUDIOMETRIC_FREQUENCIES_HZ`.

    :ivar age: Listener age, in years.
    :ivar sex: ``"male"`` or ``"female"``.
    :ivar fractile: Population fractile of ``threshold`` (0-1).
    :ivar frequencies: Audiometric frequencies, in hertz.
    :ivar median: Median threshold deviation from age 18 (clause 4.2).
    :ivar spread_upper: Upper half-Gaussian standard deviation ``su``; NaN where
        its polynomial, extrapolated past 80 years, has fallen to zero.
    :ivar spread_lower: Lower half-Gaussian standard deviation ``sl``; NaN on the
        same terms.
    :ivar threshold: Threshold deviation at ``fractile`` (clause 4.4); NaN where
        the spread on its side of the median is.
    """

    age: float
    sex: Sex
    fractile: float
    frequencies: NDArray[np.float64]
    median: NDArray[np.float64]
    spread_upper: NDArray[np.float64]
    spread_lower: NDArray[np.float64]
    threshold: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a distribution whose spectra do not all cover the same frequencies.

        The plot draws the fractile band by adding the two spreads to the
        median against a single frequency axis, and the age component reaches
        the ISO 1999 combined threshold the same way, added to the noise
        component one audiometric frequency at a time. Both pair by position,
        so a spectrum of another length shifts the band onto frequencies it
        was not computed for.

        ``threshold`` is the silent one, and the reason the check lives here
        rather than in the readers: the plot draws that spectrum only away
        from the median fractile, so at the default ``0.5`` one of the wrong
        length is never looked at, and
        :func:`~phonometry.hearing.age_and_noise_threshold` then stretches a
        lone age value over every band of the noise component and returns a
        full combined spectrum built from it. A mismatched ``median``,
        ``spread_upper`` or ``spread_lower`` does raise, but from the band
        arithmetic itself, as ``operands could not be broadcast together with
        shapes (5,) (6,)``, which names neither the spectrum nor the axis.

        :raises ValueError: if any spectrum disagrees with ``frequencies``.
        """
        require_ranks(
            self,
            frequencies=1,
            median=1,
            spread_upper=1,
            spread_lower=1,
            threshold=1,
        )
        require_same_length(
            self,
            "frequencies",
            "median",
            "spread_upper",
            "spread_lower",
            "threshold",
            axis="audiometric frequency",
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the median threshold with the fractile band over frequency.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.hearing import plot_age_threshold

        return plot_age_threshold(
            self, ax=ax, language=check_language(language), **kwargs
        )


def _select(
    values: NDArray[np.float64], frequencies: NumericArrayLike | None
) -> NDArray[np.float64]:
    """Return ``values`` for a requested frequency subset, or all of them."""
    if frequencies is None:
        return values.copy()
    fr = np.atleast_1d(real_array(frequencies, "frequencies"))
    idx = []
    for f in fr:
        matches = np.isclose(AUDIOMETRIC_FREQUENCIES_HZ, f, rtol=1e-3)
        if not matches.any():
            msg = (
                f"frequency {f} Hz is not an ISO 7029 audiometric frequency "
                f"(125 Hz to 8000 Hz)."
            )
            raise ValueError(msg)
        idx.append(int(np.argmax(matches)))
    return values[idx]


def _spread(coeffs: NDArray[np.float64], age: float) -> NDArray[np.float64]:
    """Evaluate the degree-5 spread polynomials (ascending powers) at ``age``.

    A standard deviation is positive, and each polynomial is over the ages the
    standard covers. Past them some fall through zero, and the fractile a
    negative spread gives lies on the wrong side of the median. From the age a
    polynomial reaches zero on, the spread is NaN; a polynomial that comes back
    above zero later on does not describe a spread again.
    """
    u = age - _REFERENCE_AGE
    powers = u ** np.arange(coeffs.shape[1], dtype=np.float64)
    spread = coeffs @ powers
    if age > _MAX_AGE:
        spread[[_has_reached_zero(row, u) for row in coeffs]] = np.nan
    return spread


def _has_reached_zero(coeffs: NDArray[np.float64], u: float) -> bool:
    """Whether a polynomial (ascending powers) has a zero between 0 and ``u``."""
    roots = np.polynomial.polynomial.polyroots(coeffs)
    real = roots[np.isreal(roots)].real
    return bool(np.any((real > 0.0) & (real <= u)))


def _listed_hz(frequencies: NDArray[np.float64]) -> str:
    """The frequencies of an advisory, ``"4000 Hz, 6000 Hz, 8000 Hz"``."""
    return ", ".join(f"{f:g} Hz" for f in frequencies)


def _warn_past_covered_ages(result: AgeThresholdResult) -> None:
    """Warn, once, of an age past those ISO 7029 specifies its values for.

    :param result: The distribution, over the frequencies asked for.
    """
    freqs = result.frequencies
    informative = freqs[freqs >= _INFORMATIVE_FROM_HZ]
    if result.age > _MAX_AGE and freqs.size:
        withheld = "".join(
            f" At {_listed_hz(freqs[np.isnan(spread)])} the {side} spread has "
            f"fallen to zero on the way, so it and every fractile {where} the "
            f"median are NaN."
            for side, where, spread in (
                ("upper", "above", result.spread_upper),
                ("lower", "below", result.spread_lower),
            )
            if np.any(np.isnan(spread))
        )
        warn_caller(
            f"age {result.age:g} years is past the 80 years ISO 7029:2017 covers "
            f"(clause 4.1); the age-related threshold is an extrapolation of its "
            f"formulae.{withheld}",
            HearingThresholdWarning,
        )
    elif result.age > _MAX_SPECIFIED_AGE and informative.size:
        warn_caller(
            f"age {result.age:g} years is past the 70 years up to which "
            f"ISO 7029:2017 specifies its values from 3000 Hz to 8000 Hz "
            f"(clause 4.1); the age-related threshold at {_listed_hz(informative)} "
            f"is informative only, with a high uncertainty, because the threshold "
            f"of many subjects was off the scale of the audiometer.",
            HearingThresholdWarning,
        )


def age_threshold(
    age: float,
    sex: Sex = "male",
    fractile: float = 0.5,
    frequencies: NumericArrayLike | None = None,
) -> AgeThresholdResult:
    """Age-related hearing threshold distribution (ISO 7029:2017).

    Returns, per audiometric frequency, the median threshold deviation from the
    value at age 18 (clause 4.2), the upper/lower half-Gaussian spreads
    (clause 4.3) and the threshold at the requested population ``fractile``
    (clause 4.4): ``median + z * spread`` where ``z`` is the standard-normal
    quantile of ``fractile`` and the spread is the upper one above the median
    (worse hearing) or the lower one below it.

    The standard gives its values from 18 to 80 years, and marks those from
    3000 Hz to 8000 Hz above 70 years as informative only (clause 4.1). Past
    80 years the formulae are extrapolated. The median goes on rising, but the
    polynomials of the spreads can fall through zero: at 8000 Hz the upper one of
    men does at 80.6 years, and the lower one of women at 90.0 years. A negative
    spread would put the worst-hearing tenth on the better side of the median, so
    from the age a spread reaches zero on, it is NaN, and so is every fractile on
    its side of the median. The NaN is the library's reading: the standard gives
    nothing there.

    :param age: Listener age, in years (must be at least 18).
    :param sex: ``"male"`` or ``"female"``.
    :param fractile: Population fractile in the open interval (0, 1); ``0.5``
        gives the median. The standard calls the tails of its distributions
        reliable only from 0.05 to 0.95 (clause 4.4); a fractile beyond is
        computed all the same.
    :param frequencies: Optional subset of the audiometric frequencies, in
        hertz; ``None`` uses all eleven (125 Hz to 8000 Hz).
    :return: An :class:`AgeThresholdResult` with the distribution and ``.plot()``.
    :raises ValueError: for an age below 18 or not finite, an unknown sex, a
        fractile outside (0, 1), or an unknown frequency.
    :raises TypeError: if ``age`` or ``fractile`` is not a single number, or ``sex`` is
        not a text, or ``frequencies`` holds a text or a value that is not a real
        number.
    :warns HearingThresholdWarning: if ``age`` is past 80 years, or past 70 years
        with a frequency from 3000 Hz up among those asked for. The message names
        the frequencies where a spread is NaN.
    """
    require_finite(age, "age")
    if age < _REFERENCE_AGE:
        msg = (
            f"age must be at least {_REFERENCE_AGE:.0f} years (the ISO 7029 "
            f"lower limit); got {age}."
        )
        raise ValueError(msg)
    require_choice(sex, "sex", SEXES)
    require_scalar(fractile, "fractile")
    if not 0.0 < fractile < 1.0:
        msg = f"fractile must be in (0, 1); got {fractile}."
        raise ValueError(msg)

    from scipy.special import ndtri  # standard-normal quantile

    u = float(age) - _REFERENCE_AGE
    med_coeffs = _MEDIAN[sex]
    median = med_coeffs[:, 0] * u ** med_coeffs[:, 1]
    su = _spread(_SU[sex], float(age))
    sl = _spread(_SL[sex], float(age))

    z = float(ndtri(fractile))
    # The median rests on neither spread, so it stands where one is NaN.
    if z > 0.0:
        threshold = median + z * su
    elif z < 0.0:
        threshold = median + z * sl
    else:
        threshold = median

    result = AgeThresholdResult(
        age=float(age),
        sex=sex,
        fractile=float(fractile),
        frequencies=_select(AUDIOMETRIC_FREQUENCIES_HZ, frequencies),
        median=_select(median, frequencies),
        spread_upper=_select(su, frequencies),
        spread_lower=_select(sl, frequencies),
        threshold=_select(threshold, frequencies),
    )
    _warn_past_covered_ages(result)
    return result


@overload
def reference_threshold(
    field: FreeOrDiffuseField = ..., frequencies: None = None
) -> NDArray[np.float64]: ...


@overload
def reference_threshold[S: RealScalar](
    field: FreeOrDiffuseField, frequencies: S
) -> float: ...


@overload
def reference_threshold[S: RealScalar](
    field: FreeOrDiffuseField = ..., *, frequencies: S
) -> float: ...


@overload
def reference_threshold[V: RealValues](
    field: FreeOrDiffuseField, frequencies: V
) -> NDArray[np.float64]: ...


@overload
def reference_threshold[V: RealValues](
    field: FreeOrDiffuseField = ..., *, frequencies: V
) -> NDArray[np.float64]: ...


@overload
def reference_threshold[A: NumericArrayLike](
    field: FreeOrDiffuseField = ..., frequencies: A | None = None
) -> float | NDArray[np.float64]: ...


def reference_threshold(
    field: FreeOrDiffuseField = "free", frequencies: NumericArrayLike | None = None
) -> float | NDArray[np.float64]:
    """Reference threshold of hearing (ISO 389-7:2005, Table 1).

    The sound pressure level, in dB, that corresponds to the audiometric zero
    (0 dB HL) under the given listening condition, at the audiometric
    frequencies.

    :param field: ``"free"`` (a free field, frontal incidence) or
        ``"diffuse"`` (a diffuse field).
    :param frequencies: Optional subset of the audiometric frequencies, in
        hertz; ``None`` uses all eleven (125 Hz to 8000 Hz).
    :return: The reference threshold, in dB, aligned with the frequencies. A
        ``float`` for a number, an array for a sequence or an array, a
        zero-dimensional one included, and every band without frequencies.
    :raises ValueError: for an unknown field or frequency.
    :raises TypeError: if ``field`` is not a text, or ``frequencies`` holds a text or a
        value that is not a real number.
    """
    chosen = require_choice(field, "field", FIELDS)
    table = _select(_REFERENCE[chosen], frequencies)
    return (
        table if frequencies is None else as_float_or_array(table, like=(frequencies,))
    )


# ---------------------------------------------------------------------------
# ISO 389-1:1998, the audiometric zero of a supra-aural earphone.
# ---------------------------------------------------------------------------

#: ISO 389-1:1998, Tables 1 and 2. The twenty-three frequencies the earphone
#: reference levels are printed at, in hertz. They are the audiometric
#: frequencies plus the intermediate ones an audiometer may offer.
RETSPL_FREQUENCIES_HZ: NDArray[np.float64] = read_only(
    np.array(
        [
            125.0,
            160.0,
            200.0,
            250.0,
            315.0,
            400.0,
            500.0,
            630.0,
            750.0,
            800.0,
            1000.0,
            1250.0,
            1500.0,
            1600.0,
            2000.0,
            2500.0,
            3000.0,
            3150.0,
            4000.0,
            5000.0,
            6000.0,
            6300.0,
            8000.0,
        ],
        dtype=np.float64,
    )
)

#: ISO 389-1:1998, Table 1: the Beyer DT 48 with a flat cushion, on an
#: acoustic coupler to IEC 60303. Values rounded to the nearest half decibel,
#: as the table's note says.
_RETSPL_DT48: NDArray[np.float64] = np.array(
    [
        47.5,
        40.5,
        34.0,
        28.5,
        23.0,
        18.5,
        14.5,
        11.5,
        9.5,
        9.0,
        8.0,
        7.5,
        7.5,
        7.5,
        8.0,
        7.0,
        6.0,
        6.0,
        5.5,
        7.0,
        8.0,
        9.0,
        14.5,
    ],
    dtype=np.float64,
)

#: ISO 389-1:1998, Table 1: the Telephonics TDH 39 with the MX 41/AR (or
#: model 51) cushion, on the same coupler.
_RETSPL_TDH39: NDArray[np.float64] = np.array(
    [
        45.0,
        37.5,
        31.5,
        25.5,
        20.0,
        15.0,
        11.5,
        8.5,
        7.5,
        7.0,
        7.0,
        6.5,
        6.5,
        7.0,
        9.0,
        9.5,
        10.0,
        10.0,
        9.5,
        13.0,
        15.5,
        15.0,
        13.0,
    ],
    dtype=np.float64,
)

#: ISO 389-1:1998, Table 2: any other supra-aural earphone meeting the four
#: requirements of 4.3, on an artificial ear to IEC 60318. The two models of
#: 4.2 are excluded from it by the clause itself.
_RETSPL_OTHER: NDArray[np.float64] = np.array(
    [
        45.0,
        38.5,
        32.5,
        27.0,
        22.0,
        17.0,
        13.5,
        10.5,
        9.0,
        8.5,
        7.5,
        7.5,
        7.5,
        8.0,
        9.0,
        10.5,
        11.5,
        11.5,
        12.0,
        11.0,
        16.0,
        21.0,
        15.5,
    ],
    dtype=np.float64,
)

#: An earphone ISO 389-1 prints a reference level for.
ReferenceEarphone = Literal["DT 48", "TDH 39", "other supra-aural"]

#: The three earphone names, written once. They are keys of two tables and
#: the default of two entry points, and a name that drifts between them would
#: be a lookup that fails rather than a typo anyone sees.
_DT48: Final = "DT 48"
_TDH39: Final = "TDH 39"
_OTHER: Final = "other supra-aural"

_RETSPL: Mapping[ReferenceEarphone, NDArray[np.float64]] = {
    _DT48: _RETSPL_DT48,
    _TDH39: _RETSPL_TDH39,
    _OTHER: _RETSPL_OTHER,
}

#: The earphones ISO 389-1 prints a reference level for.
EARPHONES: tuple[ReferenceEarphone, ...] = tuple(_RETSPL)

#: What each of them is calibrated on: the two named models on the acoustic
#: coupler of Clause 4.2, everything else on the artificial ear of 4.3.
EARPHONE_COUPLERS: Mapping[ReferenceEarphone, str] = MappingProxyType(
    {
        _DT48: "IEC 60303 acoustic coupler",
        _TDH39: "IEC 60303 acoustic coupler",
        _OTHER: "IEC 60318 artificial ear",
    }
)


def _select_retspl(
    values: NDArray[np.float64], frequencies: NumericArrayLike | None
) -> NDArray[np.float64]:
    """``values`` at a requested subset of the ISO 389-1 frequencies."""
    if frequencies is None:
        return values.copy()
    fr = np.atleast_1d(real_array(frequencies, "frequencies"))
    idx = []
    for f in fr:
        matches = np.isclose(RETSPL_FREQUENCIES_HZ, f, rtol=1e-3)
        if not matches.any():
            msg = (
                f"frequency {f} Hz is not an ISO 389-1 test frequency "
                f"(125 Hz to 8000 Hz)."
            )
            raise ValueError(msg)
        idx.append(int(np.argmax(matches)))
    return values[idx]


@overload
def earphone_reference_level(
    earphone: ReferenceEarphone = ..., frequencies: None = None
) -> NDArray[np.float64]: ...


@overload
def earphone_reference_level[S: RealScalar](
    earphone: ReferenceEarphone, frequencies: S
) -> float: ...


@overload
def earphone_reference_level[S: RealScalar](
    earphone: ReferenceEarphone = ..., *, frequencies: S
) -> float: ...


@overload
def earphone_reference_level[V: RealValues](
    earphone: ReferenceEarphone, frequencies: V
) -> NDArray[np.float64]: ...


@overload
def earphone_reference_level[V: RealValues](
    earphone: ReferenceEarphone = ..., *, frequencies: V
) -> NDArray[np.float64]: ...


@overload
def earphone_reference_level[A: NumericArrayLike](
    earphone: ReferenceEarphone = ..., frequencies: A | None = None
) -> float | NDArray[np.float64]: ...


def earphone_reference_level(
    earphone: ReferenceEarphone = _TDH39,
    frequencies: NumericArrayLike | None = None,
) -> float | NDArray[np.float64]:
    """Reference equivalent threshold sound pressure level (ISO 389-1:1998).

    The sound pressure level, in dB re 20 uPa, that an audiometer has to
    produce **in the coupler** for a hearing level of 0 dB HL. It is what
    audiometric zero means for a supra-aural earphone, and it depends on the
    earphone model and on the coupler it is calibrated on, which is why the
    standard prints two tables rather than one.

    :param earphone: ``"DT 48"`` or ``"TDH 39"`` (Table 1, on the IEC 60303
        coupler), or ``"other supra-aural"`` (Table 2, on the IEC 60318
        artificial ear, for an earphone meeting the requirements of 4.3).
    :param frequencies: Optional subset of :data:`RETSPL_FREQUENCIES_HZ`, in
        hertz; ``None`` uses all twenty-three.
    :return: The reference level, in dB, aligned with the frequencies. A
        ``float`` for a number, an array for a sequence or an array, a
        zero-dimensional one included, and every frequency without frequencies.
    :raises ValueError: For an unknown earphone or frequency.
    :raises TypeError: if ``earphone`` is not a text, or ``frequencies`` holds a text or
        a value that is not a real number.
    """
    require_choice(earphone, "earphone", EARPHONES)
    table = _select_retspl(_RETSPL[earphone], frequencies)
    return (
        table if frequencies is None else as_float_or_array(table, like=(frequencies,))
    )


@overload
def hearing_level_to_coupler_spl[S1: RealScalar, S2: RealScalar](
    hearing_level: S1,
    earphone: ReferenceEarphone = ...,
    *,
    frequencies: S2,
) -> float: ...


@overload
def hearing_level_to_coupler_spl[V: RealValues, A2: NumericArrayLike](
    hearing_level: V,
    earphone: ReferenceEarphone = ...,
    *,
    frequencies: A2 | None = None,
) -> NDArray[np.float64]: ...


@overload
def hearing_level_to_coupler_spl[S1: RealScalar, V: RealValues](
    hearing_level: S1,
    earphone: ReferenceEarphone = ...,
    *,
    frequencies: V,
) -> NDArray[np.float64]: ...


@overload
def hearing_level_to_coupler_spl[A1: NumericArrayLike, A2: NumericArrayLike](
    hearing_level: A1,
    earphone: ReferenceEarphone = ...,
    *,
    frequencies: A2 | None = None,
) -> float | NDArray[np.float64]: ...


def hearing_level_to_coupler_spl(
    hearing_level: NumericArrayLike,
    earphone: ReferenceEarphone = _TDH39,
    *,
    frequencies: NumericArrayLike | None = None,
) -> float | NDArray[np.float64]:
    """An audiogram in dB HL as the level the coupler has to see, in dB SPL.

    Hearing level is defined against the audiometric zero, so the two differ
    by the reference level of the earphone and nothing else: an audiogram of
    0 dB HL is the reference level itself, and every decibel of hearing loss
    is a decibel more in the coupler.

    :param hearing_level: The audiogram, in dB HL, one value per frequency.
    :param earphone: As in :func:`earphone_reference_level`. One of ``"DT 48"``,
        ``"TDH 39"`` or ``"other supra-aural"``.
    :param frequencies: The frequencies the audiogram was taken at; ``None``
        uses all twenty-three of :data:`RETSPL_FREQUENCIES_HZ`.
    :return: The equivalent sound pressure level in the coupler, in dB. A
        ``float`` when ``hearing_level`` and ``frequencies`` are both numbers, an
        array when either is a sequence or an array, a zero-dimensional one
        included.
    :raises ValueError: If the audiogram does not match the frequencies, or
        for an unknown earphone or frequency.
    :raises TypeError: if ``earphone`` is not a text, or ``hearing_level`` or
        ``frequencies`` holds a text or a value that is not a real number.
    """
    require_choice(earphone, "earphone", EARPHONES)
    reference = _select_retspl(_RETSPL[earphone], frequencies)
    levels = np.atleast_1d(real_array(hearing_level, "hearing_level"))
    if levels.shape != reference.shape:
        msg = (
            f"hearing_level carries {levels.size} value(s) but the request "
            f"covers {reference.size} frequency/frequencies."
        )
        raise ValueError(msg)
    return as_float_or_array(levels + reference, like=(hearing_level, frequencies))
