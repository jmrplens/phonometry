#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Human exposure to whole-body and hand-transmitted vibration.

The measurement chain of the ISO human-vibration family is implemented from the
standards' own analog definitions, clean-room:

* **ISO 8041-1:2017**: the authoritative *master* definition of every
  frequency weighting.  A single cascade
  :math:`H(s) = H_\mathrm{h}(s) H_\mathrm{l}(s) H_\mathrm{t}(s) H_\mathrm{s}(s)`
  (Formula (5)) of second-order band-limiting Butterworth sections
  (Formulae (1)/(2)), an acceleration-velocity transition (Formula (3)) and an
  upward step (Formula (4)) realises all nine weightings from the one Table 3
  parameter set: ``Wb, Wc, Wd, We, Wf, Wh, Wj, Wk, Wm``.  The tabulated
  design-goal factors of Annex B (Tables B.1-B.9) are reproduced to their
  four-significant-figure precision.  The band-limiting pair
  :math:`H_\mathrm{h}(s) H_\mathrm{l}(s)` is published on its own as well
  (:func:`band_limiting_response`), because 5.1 lists the band-limited value
  among the quantities an instrument must display and Annex B tabulates it in
  three columns of its own.

* **ISO 2631-1:1997** (whole-body vibration): the weighted r.m.s.
  acceleration ``a_w`` (Eq. (1)/(9)), the vibration total value ``a_v`` with axis
  multiplying factors ``k`` (Eq. (10)), the running r.m.s. and maximum
  transient vibration value ``MTVV`` (Eqs. (2)-(4)), the vibration dose value
  ``VDV`` (Eq. (5)), the crest factor (6.2.1) and the energy-equivalent
  magnitude relations of Annex B (Eqs. (B.1)-(B.3)).

* **ISO 2631-2:2003** (whole-body vibration in buildings): the
  direction-independent weighting ``Wm`` (Annex A).

* **ISO 2631-4:2001** (ride comfort in fixed-guideway transport such as
  rail): the vertical weighting ``Wb`` (Annex A) with the ``Wk`` axis multiplying
  factors.  ``Wb`` is realised here from its exact ISO 8041-1 Table 3
  parameters (of which ISO 2631-4 Table A.1 is the two-decimal rounding).

* **ISO 5349-1:2001 / ISO 5349-2:2001** (hand-transmitted vibration): the
  vibration total value ``a_hv`` (5349-1 Eq. (1)), the daily exposure ``A(8)``
  for single and multiple operations (5349-1 Eqs. (2)/(3); 5349-2 Eqs. (1)-(3))
  and the vibration-white-finger dose relation of 5349-1 Annex C (Eq. (C.1)).

* **Directive 2002/44/EC**: the daily exposure action and limit values
  (Article 3) that ISO does not fix: hand-arm ``A(8)`` EAV ``2.5`` /
  ELV ``5`` m/s2; whole-body ``A(8)`` EAV ``0.5`` / ELV ``1.15`` m/s2 (or VDV
  EAV ``9.1`` / ELV ``21`` m/s^1.75).  The hand-arm ``A(8)`` is based on the
  ISO 5349-1 vector total ``a_hv`` (Annex, Part A, point 1); the whole-body
  ``A(8)`` is based on the *highest* of the frequency-weighted axis values
  :math:`1.4 a_{\mathrm{w}x}`, :math:`1.4 a_{\mathrm{w}y}`, :math:`a_{\mathrm{w}z}` (Annex, Part B,
  point 1; see :func:`wbv_exposure_basis`), not on the ISO 2631-1 Eq. (10)
  vector total.

The band (spectrum) method and the exposure arithmetic carry the standards'
worked-example oracles; the time-domain metrics operate on a weighted
acceleration signal, which :func:`apply_weighting` produces from a raw record
by applying the exact analog response of ISO 8041-1 in the frequency domain.
"""

from __future__ import annotations

import math
from dataclasses import KW_ONLY, dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal, get_args, overload

import numpy as np
from numpy.typing import NDArray
from scipy import signal as sig

from ..._internal.display import RichDisplay
from ..._internal.fit_range import FitRange
from ..._internal.frozen import OwnsArrays
from ..._internal.resolve import SignalInput, resolve_fs, resolve_samples
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    check_engine,
    real_array,
    real_number,
    require_choice,
    require_equal_counts,
    require_equal_shapes,
    require_finite_array,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ..._internal.warnings import PhonometryWarning, warn_caller
from ...metrology import REFERENCE_VALUES

if TYPE_CHECKING:  # pragma: no cover - typing only
    import os
    from collections.abc import Callable, Mapping

    from matplotlib.axes import Axes

    from ..._i18n import Language
    from ..._internal.types import (
        NumericArrayLike,
        Real,
        RealScalar,
        RealValues,
        ReportEngine,
    )
    from ..._report.metadata import ReportMetadata

Kind = Literal["hav", "wbv"]
Metric = Literal["a8", "vdv"]
Method = Literal["linear", "exponential"]

Complex = NDArray[np.complex128]

__all__ = [
    "ACCELERATION_LEVEL_REFERENCE_M_S2",
    "HAV_EAV_A8_M_S2",
    "HAV_ELV_A8_M_S2",
    "REFERENCE_DURATION_S",
    "WBV_EAV_A8_M_S2",
    "WBV_EAV_VDV",
    "WBV_ELV_A8_M_S2",
    "WBV_ELV_VDV",
    "WEIGHTING_NAMES",
    "DailyVibrationExposure",
    "ExposureAssessment",
    "HumanVibrationWarning",
    "WeightedSpectrum",
    "WeightingResponse",
    "apply_band_limiting",
    "apply_weighting",
    "band_limiting_factors",
    "band_limiting_response",
    "combined_daily_exposure",
    "crest_factor",
    "daily_exposure",
    "daily_vibration_exposure",
    "energy_equivalent_acceleration",
    "exposure_assessment",
    "frequency_weighting",
    "hav_daily_exposure",
    "hav_vwf_lifetime_years",
    "motion_sickness_dose_value",
    "mtvv",
    "running_rms",
    "vibration_dose_value",
    "vibration_total_value",
    "wbv_exposure_basis",
    "weighted_acceleration",
    "weighting_factors",
]

# ---------------------------------------------------------------------------
# Reference constants.
# ---------------------------------------------------------------------------
#: Reference acceleration ``a0 = 10^-6 m/s2`` for vibration levels
#: (ISO 8041-1:2017, 3.1.2.2, after ISO 1683:2015 Table 3).
ACCELERATION_LEVEL_REFERENCE_M_S2 = REFERENCE_VALUES["solid"]["acceleration"].value

#: Reference duration ``T0 = 8 h = 28 800 s`` of the daily exposure ``A(8)``
#: (ISO 5349-1:2001, 3.2; ISO 2631-1:1997, B.1).
REFERENCE_DURATION_S = 28800.0

#: Daily hand-arm exposure action value ``A(8) = 2.5 m/s2`` (Directive
#: 2002/44/EC, Article 3(1)(a)).
HAV_EAV_A8_M_S2 = 2.5
#: Daily hand-arm exposure limit value ``A(8) = 5 m/s2`` (Directive
#: 2002/44/EC, Article 3(1)(b)).
HAV_ELV_A8_M_S2 = 5.0
#: Daily whole-body exposure action value ``A(8) = 0.5 m/s2`` (Directive
#: 2002/44/EC, Article 3(2)(a)).
WBV_EAV_A8_M_S2 = 0.5
#: Daily whole-body exposure limit value ``A(8) = 1.15 m/s2`` (Directive
#: 2002/44/EC, Article 3(2)(b)).
WBV_ELV_A8_M_S2 = 1.15
#: Whole-body VDV exposure action value ``9.1 m/s^1.75`` (Directive
#: 2002/44/EC, Article 3(2)(a), alternative dose metric).
WBV_EAV_VDV = 9.1
#: Whole-body VDV exposure limit value ``21 m/s^1.75`` (Directive
#: 2002/44/EC, Article 3(2)(b), alternative dose metric).
WBV_ELV_VDV = 21.0

#: Largest crest factor for which the basic (r.m.s.) evaluation method is
#: adequate (ISO 2631-1:1997, 6.2.2); :func:`crest_factor` warns above it.
_BASIC_METHOD_MAX_CREST_FACTOR = 9.0

#: The lifetime exposures, in years, that ISO 5349-1:2001, C.3 (printed p. 16)
#: gives values for. Figure C.1 (printed p. 17) draws its line solid over them
#: and dashed beyond, to some 15 years at 2 m/s2.
_VWF_LIFETIME = FitRange("a lifetime of", 1.0, 10.0, "years")
#: The daily exposure ``A(8)`` below which the note to C.2 (printed p. 15) says
#: the symptoms of the hand-arm vibration syndrome are rare, the low end of the
#: exposures it does not say that of.
_VWF_NOT_RARE = FitRange("a daily exposure of", 2.0, math.inf, "m/s2")

_Q_BUTTERWORTH = 1.0 / math.sqrt(2.0)


class HumanVibrationWarning(PhonometryWarning):
    """Advisory for out-of-range human-vibration measurement conditions."""


# ---------------------------------------------------------------------------
# Frequency weightings (ISO 8041-1:2017, Table 3 + Formulae (1)-(5)).
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class _WParams:
    """Master parameters of one ISO 8041-1 Table 3 weighting (Hz / gain)."""

    f1: float  # band-limiting high-pass corner
    q1: float
    f2: float  # band-limiting low-pass corner
    q2: float
    f3: float  # a-v transition zero (``inf`` -> absent)
    f4: float  # a-v transition pole (``inf`` -> absent)
    q4: float
    f5: float  # upward-step zero (``inf`` -> step absent)
    q5: float
    f6: float  # upward-step pole (``inf`` -> step absent)
    q6: float
    k: float  # overall gain K


_INF = math.inf

#: ISO 8041-1:2017, Table 3 - the master parameters of the nine frequency
#: weightings.  ``Q1 = Q2 = 1/sqrt(2)`` (band-limiting Butterworth) throughout;
#: ``inf`` corners collapse the corresponding stage to unity (Table 3 NOTEs).
#: ``Wh`` uses the exact ISO 8041-1 values (Table 3, NOTE 2), of which the
#: ISO 5349-1 Table A.1 figures are the five-significant-figure rounding.
_WEIGHTINGS: dict[str, _WParams] = {
    # Whole-body, vertical z (ISO 2631-4); K = 1.024.
    "Wb": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        16.0,
        16.0,
        0.55,
        2.5,
        0.9,
        4.0,
        0.95,
        1.024,
    ),
    # Whole-body, horizontal x seat-back (ISO 2631-1).
    "Wc": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        8.0,
        8.0,
        0.63,
        _INF,
        1.0,
        _INF,
        1.0,
        1.0,
    ),
    # Whole-body, horizontal x/y (ISO 2631-1).
    "Wd": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        2.0,
        2.0,
        0.63,
        _INF,
        1.0,
        _INF,
        1.0,
        1.0,
    ),
    # Whole-body, rotational (ISO 2631-1).
    "We": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        1.0,
        1.0,
        0.63,
        _INF,
        1.0,
        _INF,
        1.0,
        1.0,
    ),
    # Whole-body, motion sickness, vertical z (ISO 2631-1).
    "Wf": _WParams(
        0.08,
        _Q_BUTTERWORTH,
        0.63,
        _Q_BUTTERWORTH,
        _INF,
        0.25,
        0.86,
        0.0625,
        0.80,
        0.10,
        0.80,
        1.0,
    ),
    # Hand-arm, all directions (ISO 5349-1); exact ISO 8041-1 corners.
    "Wh": _WParams(
        10.0**0.8,
        _Q_BUTTERWORTH,
        10.0**3.1,
        _Q_BUTTERWORTH,
        100.0 / (2.0 * math.pi),
        100.0 / (2.0 * math.pi),
        0.64,
        _INF,
        1.0,
        _INF,
        1.0,
        1.0,
    ),
    # Whole-body, vertical head, recumbent x (ISO 2631-1).
    "Wj": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        _INF,
        _INF,
        1.0,
        3.75,
        0.91,
        5.32,
        0.91,
        1.0,
    ),
    # Whole-body, vertical z, the principal ISO 2631-1 weighting.
    "Wk": _WParams(
        0.4,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        12.5,
        12.5,
        0.63,
        2.37,
        0.91,
        3.35,
        0.91,
        1.0,
    ),
    # Whole-body in buildings, all directions (ISO 2631-2).
    "Wm": _WParams(
        10.0**-0.1,
        _Q_BUTTERWORTH,
        100.0,
        _Q_BUTTERWORTH,
        1.0 / (0.028 * 2.0 * math.pi),
        1.0 / (0.028 * 2.0 * math.pi),
        0.5,
        _INF,
        1.0,
        _INF,
        1.0,
        1.0,
    ),
}

#: A frequency weighting of ISO 8041-1:2017 Table 3, by name.
WeightingName = Literal["Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"]

#: The nine ISO 8041-1 frequency-weighting names, in Table 3 order.
WEIGHTING_NAMES: tuple[WeightingName, ...] = get_args(WeightingName)


def _params(name: str) -> _WParams:
    """Return the Table 3 parameters for ``name`` or raise ``ValueError``."""
    try:
        return _WEIGHTINGS[name]
    except KeyError:
        msg = f"Unknown weighting {name!r}; choose from {', '.join(WEIGHTING_NAMES)}."
        raise ValueError(msg) from None


def _band_limiting(p: _WParams, s: Complex) -> Complex:
    r"""The band-limiting product :math:`H_\mathrm{h}(s) H_\mathrm{l}(s)`.

    Formula (1) (second-order high-pass at ``f1``) times Formula (2)
    (second-order low-pass at ``f2``), both with the Butterworth ``Q`` of
    Table 3.  The single place these two formulae are written, so the
    band-limiting weighting a meter displays on its own and the band-limiting
    stage inside the overall weighting can never drift apart.
    """
    w1 = 2.0 * math.pi * p.f1
    w2 = 2.0 * math.pi * p.f2
    hh = 1.0 / (1.0 + w1 / (p.q1 * s) + (w1 / s) ** 2)
    hl = 1.0 / (1.0 + s / (p.q2 * w2) + (s / w2) ** 2)
    return np.asarray(hh * hl, dtype=np.complex128)


def _evaluate_at(
    name: str, freq: Real, stages: Callable[[_WParams, Complex], Complex]
) -> Complex:
    r"""Evaluate ``stages`` of weighting ``name`` at the frequencies ``freq``.

    An unknown weighting raises before anything is evaluated, and
    :math:`f \le 0` returns ``0``, because the band-limiting high-pass of
    Formula (1) is common to both cascades and blocks DC.
    """
    p = _params(name)
    out = np.zeros(freq.shape, dtype=np.complex128)
    positive = freq > 0.0
    if not np.any(positive):
        return out
    s = np.asarray(
        1j * 2.0 * math.pi * real_array(freq[positive], "freq", copy=True),
        dtype=np.complex128,
    )
    out[positive] = np.asarray(stages(p, s), dtype=np.complex128)
    return out


def _band_limiting_response(name: str, freq: Real) -> Complex:
    r"""Complex :math:`H_\mathrm{h}(j2\pi f) H_\mathrm{l}(j2\pi f)` of
    weighting ``name`` (ISO 8041-1, Formulae (1) and (2)).

    The band-limiting weighting is asked for by weighting name because that
    is how the standard cites it: 12.7, 12.10 and 12.13 all say "the
    band-limiting frequency weighting" of the weighting under test.  Only
    four corner pairs exist among the nine (Table 3), and asking for two
    weightings that share one returns the same response.
    """
    return _evaluate_at(name, freq, _band_limiting)


def _weighting_response(name: str, freq: Real) -> Complex:
    r"""Complex :math:`H(j 2\pi f)` of weighting ``name`` (ISO 8041-1,
    Formula (5)).

    The four cascaded stages of Formulae (1)-(4) are evaluated directly.  A
    corner at infinity collapses its stage to unity, exactly as the Table 3
    NOTEs prescribe.  :math:`f \le 0` returns ``0`` (the high-pass blocks
    DC).
    """
    return _evaluate_at(name, freq, _overall_weighting)


def _overall_weighting(p: _WParams, s: Complex) -> Complex:
    """Formula (5): band limiting times the a-v transition and upward step."""
    # Formulae (1) and (2), the band-limiting pair.
    band = _band_limiting(p, s)

    # Formula (3) acceleration-velocity transition, gain K.
    ones = np.ones_like(s)
    num_t = ones if math.isinf(p.f3) else 1.0 + s / (2.0 * math.pi * p.f3)
    if math.isinf(p.f4):
        den_t = ones
    else:
        w4 = 2.0 * math.pi * p.f4
        den_t = 1.0 + s / (p.q4 * w4) + (s / w4) ** 2
    ht = p.k * num_t / den_t

    # Formula (4) upward step.
    if math.isinf(p.f5) or math.isinf(p.f6):
        hs = ones
    else:
        w5 = 2.0 * math.pi * p.f5
        w6 = 2.0 * math.pi * p.f6
        hs = (
            (1.0 + s / (p.q5 * w5) + (s / w5) ** 2)
            / (1.0 + s / (p.q6 * w6) + (s / w6) ** 2)
            * (w5 / w6) ** 2
        )

    return np.asarray(band * ht * hs, dtype=np.complex128)


@dataclass(frozen=True)
class WeightingResponse(OwnsArrays):
    r"""A frequency-weighting magnitude response (ISO 8041-1, Formula (5)).

    :ivar name: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :ivar frequencies: Frequencies at which the response was evaluated, in Hz.
    :ivar response: Complex weighting :math:`H(j2\pi f)` per frequency.
    :ivar magnitude: Weighting factor :math:`\lvert H \rvert` per frequency.
    :ivar magnitude_db: :math:`20 \log_{10}\lvert H \rvert` per frequency, in
        decibels.
    :ivar band_limiting: Whether the response is the band-limiting weighting
        of ``name`` (Formulae (1) and (2) alone) rather than the overall
        weighting of Formula (5). The standard tabulates the two side by side
        in Annex B and grades both against Table 5, so the flag is what tells
        a reader, and ``.plot()``, which of the two curves this is.
    """

    name: WeightingName
    frequencies: Real
    response: Complex
    magnitude: Real
    magnitude_db: Real
    _: KW_ONLY
    band_limiting: bool = False

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the weighting factor (dB) versus frequency.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` and never calls ``plt.show``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.vibration import plot_vibration_weighting

        return plot_vibration_weighting(
            self, ax=ax, language=check_language(language), **kwargs
        )


def _response_result(
    name: WeightingName, frequencies: NumericArrayLike, *, band_limiting: bool
) -> WeightingResponse:
    """Evaluate one of the two responses of ``name`` and package it."""
    freq = np.atleast_1d(real_array(frequencies, "frequencies"))
    if freq.ndim != 1 or freq.size == 0:
        msg = "'frequencies' must be a non-empty 1-D array."
        raise ValueError(msg)
    resp = (
        _band_limiting_response(name, freq)
        if band_limiting
        else _weighting_response(name, freq)
    )
    mag = np.abs(resp)
    with np.errstate(divide="ignore"):
        mag_db = 20.0 * np.log10(mag)
    return WeightingResponse(
        name=name,
        frequencies=freq,
        response=resp,
        magnitude=mag,
        magnitude_db=mag_db,
        band_limiting=band_limiting,
    )


def frequency_weighting(
    name: WeightingName, frequencies: NumericArrayLike
) -> WeightingResponse:
    """Frequency-weighting response ``H(f)`` (ISO 8041-1:2017, Formula (5)).

    Evaluates the overall weighting (band limiting, acceleration-velocity
    transition and upward step) of weighting ``name`` at ``frequencies``.

    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :param frequencies: Frequencies at which to evaluate, in hertz (> 0).
    :return: A :class:`WeightingResponse` with ``.plot()``.
    :raises ValueError: if ``name`` is unknown or ``frequencies`` is empty.
    :raises TypeError: if ``name`` is not a text, or ``frequencies`` holds a text or a
        value that is not a real number.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return _response_result(name, frequencies, band_limiting=False)


def band_limiting_response(
    name: WeightingName, frequencies: NumericArrayLike
) -> WeightingResponse:
    r"""Band-limiting weighting response (ISO 8041-1:2017, Formulae (1), (2)).

    The band-limiting weighting is the high-pass and low-pass pair of the
    cascade on its own, :math:`H_\mathrm{h}(s) H_\mathrm{l}(s)`, with the
    ``f1`` and ``f2`` corners of Table 3 and the Butterworth
    :math:`Q = 1/\sqrt{2}`. It is a displayed quantity in its own right: 5.1
    (folio 9) lists the "time-averaged band-limited vibration acceleration
    value over the measurement duration" among the three things an instrument
    must be able to display, 5.6.6 (folio 14) says the Table 5 limits "apply
    to the weightings, including the corresponding band-limiting weightings",
    and Annex B gives it three columns of its own in every one of Tables B.1
    to B.9. It is also the signal path the type tests are written on: 12.7,
    12.10.1, 12.11.2, 12.11.3 and 12.13 all set the meter to the
    band-limiting frequency weighting first.

    Only four corner pairs exist among the nine weightings, as Table 3 prints
    them: 0.4 Hz and 100 Hz for ``Wb``, ``Wc``, ``Wd``, ``We``, ``Wj`` and
    ``Wk``; ``10**(8/10)`` Hz and ``10**(31/10)`` Hz for ``Wh``;
    ``10**(-0.1)`` Hz and 100 Hz for ``Wm``; 0.08 Hz and 0.63 Hz for ``Wf``.
    The response is still asked for by weighting name, because that is how
    the standard cites it.

    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`) whose
        band-limiting pair is wanted. One of ``"Wb"``, ``"Wc"``, ``"Wd"``, ``"We"``,
        ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or ``"Wm"``.
    :param frequencies: Frequencies at which to evaluate, in hertz (> 0).
    :return: A :class:`WeightingResponse` with ``band_limiting`` true and
        ``.plot()``.
    :raises ValueError: if ``name`` is unknown or ``frequencies`` is empty.
    :raises TypeError: if ``name`` is not a text, or ``frequencies`` holds a text or a
        value that is not a real number.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return _response_result(name, frequencies, band_limiting=True)


@overload
def band_limiting_factors[S: RealScalar](
    name: WeightingName,
    frequencies: S,
) -> float: ...


@overload
def band_limiting_factors[V: RealValues](
    name: WeightingName,
    frequencies: V,
) -> NDArray[np.float64]: ...


@overload
def band_limiting_factors[A: NumericArrayLike](
    name: WeightingName,
    frequencies: A,
) -> float | NDArray[np.float64]: ...


def band_limiting_factors(
    name: WeightingName, frequencies: NumericArrayLike
) -> float | NDArray[np.float64]:
    """Band-limiting weighting factors (ISO 8041-1:2017, Annex B).

    Convenience wrapper over :func:`band_limiting_response` returning only the
    magnitude array, which is the "Band-limiting Factor" column of
    Tables B.1 to B.9.

    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :param frequencies: Band centre frequencies, in hertz.
    :return: Band-limiting factor per frequency. A ``float`` for a number, an array for
        a sequence or an array, a zero-dimensional one included.
    :raises TypeError: if ``name`` is not a text.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return as_float_or_array(
        band_limiting_response(name, frequencies).magnitude, like=(frequencies,)
    )


@overload
def weighting_factors[S: RealScalar](name: WeightingName, frequencies: S) -> float: ...


@overload
def weighting_factors[V: RealValues](
    name: WeightingName,
    frequencies: V,
) -> NDArray[np.float64]: ...


@overload
def weighting_factors[A: NumericArrayLike](
    name: WeightingName,
    frequencies: A,
) -> float | NDArray[np.float64]: ...


def weighting_factors(
    name: WeightingName, frequencies: NumericArrayLike
) -> float | NDArray[np.float64]:
    """Weighting factors ``|H(f)|`` of weighting ``name`` (ISO 8041-1).

    Convenience wrapper over :func:`frequency_weighting` returning only the
    magnitude array (the ``W_i`` of ISO 2631-1 Eq. (9) / ISO 5349-1 Eq. (A.1)).

    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :param frequencies: Band centre frequencies, in hertz.
    :return: Weighting factor per frequency. A ``float`` for a number, an array for a
        sequence or an array, a zero-dimensional one included.
    :raises TypeError: if ``name`` is not a text.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return as_float_or_array(
        frequency_weighting(name, frequencies).magnitude, like=(frequencies,)
    )


def apply_weighting(
    x: SignalInput, fs: float | None = None, *, name: WeightingName
) -> Real:
    """Apply frequency weighting ``name`` to a time signal (ISO 8041-1).

    The exact analog response :func:`frequency_weighting` is applied in the
    frequency domain (real FFT), so the weighted signal reproduces both the
    magnitude and phase of the standard's cascade without bilinear warping.
    The multiplication is circular, so the record wraps at its ends; apply it
    to a record long enough (or pre-tapered) that the boundary transient is
    negligible, as for any block frequency-domain filtering.

    :param x: Unweighted acceleration time history (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz (> 0). Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :return: The frequency-weighted acceleration signal, same length as input.
    :raises ValueError: if ``x`` is not 1-D, ``fs`` is not positive, or
        ``name`` is unknown.
    :raises TypeError: if ``fs`` is not a single number, or ``name`` is not a text.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return _apply_response(x, fs, name=name, band_limiting=False)


def apply_band_limiting(
    x: SignalInput, fs: float | None = None, *, name: WeightingName
) -> Real:
    """Apply the band-limiting weighting of ``name`` to a time signal.

    The band-limiting weighting of :func:`band_limiting_response` (ISO 8041-1
    Formulae (1) and (2)) applied the way :func:`apply_weighting` applies the
    overall weighting: the exact analog response, multiplied in the frequency
    domain. This is the signal path the type tests of 12.7, 12.10, 12.11 and
    12.13 put the meter on, and the one the "Band limiting" rows of Tables 7
    to 9 are measured through.

    The multiplication is circular, exactly as in :func:`apply_weighting`, so
    the record wraps at its ends. A test that has to reproduce the printed
    burst responses of 5.9 pads the record with zeros first, because the
    printed values come from a zero-state digital simulation (5.9, NOTE 1)
    and the switch-on transient is part of what they measure.

    :param x: Unweighted acceleration time history (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz (> 0). Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param name: Weighting name (one of :data:`WEIGHTING_NAMES`) whose
        band-limiting pair is applied. One of ``"Wb"``, ``"Wc"``, ``"Wd"``, ``"We"``,
        ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or ``"Wm"``.
    :return: The band-limited acceleration signal, same length as input.
    :raises ValueError: if ``x`` is not 1-D, ``fs`` is not positive, or
        ``name`` is unknown.
    :raises TypeError: if ``fs`` is not a single number, or ``name`` is not a text.
    """
    require_choice(name, "name", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm"))
    return _apply_response(x, fs, name=name, band_limiting=True)


def _apply_response(
    x: SignalInput, fs: float | None, *, name: str, band_limiting: bool
) -> Real:
    """Multiply a record by one of the two responses of ``name`` (real FFT)."""
    fs = resolve_fs(x, fs, name="x")
    x = _weighted_signal(x)
    fs = _positive_fs(fs)
    n = x.size
    freqs = np.fft.rfftfreq(n, d=1.0 / fs).astype(np.float64)
    resp = (
        _band_limiting_response(name, freqs)
        if band_limiting
        else _weighting_response(name, freqs)
    )
    weighted = np.fft.irfft(np.fft.rfft(x) * resp, n=n)
    return np.asarray(weighted, dtype=np.float64)


# ---------------------------------------------------------------------------
# Band (spectrum) method (ISO 2631-1 Eq. (9); ISO 5349-1 Eq. (A.1)).
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class WeightedSpectrum(OwnsArrays):
    """A weighted one-third-octave acceleration spectrum and its ``a_w``.

    :ivar frequencies: Band centre frequencies, in hertz.
    :ivar band_accelerations: Unweighted r.m.s. acceleration per band, in m/s2.
    :ivar weighting_name: Weighting applied (one of :data:`WEIGHTING_NAMES`). One of
        ``"Wb"``, ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"``
        or ``"Wm"``.
    :ivar weighting_factors: Weighting factor ``W_i`` per band.
    :ivar weighted: Weighted band contribution ``W_i*a_i``, in m/s2.
    :ivar overall: Overall weighted r.m.s. acceleration ``a_w``, in m/s2.
    """

    frequencies: Real
    band_accelerations: Real
    weighting_name: WeightingName
    weighting_factors: Real
    weighted: Real
    overall: float

    def __post_init__(self) -> None:
        """Reject a spectrum whose per-band columns disagree, or carry NaN.

        The plot pairs the four columns by position, a band's unweighted and
        weighted bars over the tick its centre frequency labels, and the title
        prints :attr:`overall` beside them: a column of another length dies in
        matplotlib naming two bare shapes and no field, and a non-finite value
        renders as a silently absent bar under an ``a_w`` printed as ``nan``.
        The entry point refuses non-finite input first, naming the parameter;
        this guard covers the results built around it.

        :raises ValueError: if the per-band columns disagree, or a value is
            not finite.
        """
        require_ranks(
            self, frequencies=1, band_accelerations=1, weighting_factors=1, weighted=1
        )
        require_same_length(
            self, "frequencies", "band_accelerations", "weighting_factors", "weighted"
        )
        for name in (
            "frequencies",
            "band_accelerations",
            "weighting_factors",
            "weighted",
            "overall",
        ):
            if not np.all(np.isfinite(np.asarray(getattr(self, name)))):
                msg = f"'{name}' must contain only finite values."
                raise ValueError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the unweighted and weighted band spectra with ``a_w``.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` and never calls ``plt.show``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.vibration import plot_weighted_spectrum

        return plot_weighted_spectrum(
            self, ax=ax, language=check_language(language), **kwargs
        )


def weighted_acceleration(
    band_accelerations: NumericArrayLike,
    weighting: WeightingName,
    *,
    frequencies: NumericArrayLike,
) -> WeightedSpectrum:
    r"""Weighted r.m.s. acceleration from a band spectrum (ISO 2631-1
    Eq. (9)).

    :math:`a_\mathrm{w} = \sqrt{\sum_i (W_i a_i)^2}` with the per-band weighting
    factors :math:`W_i` of ISO 8041-1 evaluated at the band centres
    (ISO 5349-1 Eq. (A.1) is the identical construction for the hand-arm
    weighting ``Wh``).

    .. note::
        The weightings are evaluated at exactly the frequencies you pass. The
        ISO tables (ISO 8041-1 Annex B, ISO 2631-1 Table 3, ISO 5349-1
        Table A.2) tabulate :math:`W_i` at the *true* one-third-octave
        centres :math:`10^{n/10}` Hz (6.31, 7.943, 15.85, ...), not at the
        nominal band labels (6.3, 8, 16, ...). Pass true centres when
        comparing against the tabulated factors; a nominal label (e.g.
        16.0 instead of 15.85) gives a slightly different :math:`W_i`.

    :param band_accelerations: r.m.s. acceleration :math:`a_i` per band,
        in m/s2.
    :param frequencies: Band centre frequencies, in hertz (true
        one-third-octave centres :math:`10^{n/10}` for table-conformant
        band values).
    :param weighting: Weighting name (one of :data:`WEIGHTING_NAMES`). One of ``"Wb"``,
        ``"Wc"``, ``"Wd"``, ``"We"``, ``"Wf"``, ``"Wh"``, ``"Wj"``, ``"Wk"`` or
        ``"Wm"``.
    :return: A :class:`WeightedSpectrum` with ``.plot()``.
    :raises ValueError: if the inputs differ in length, are empty or carry
        non-finite values.
    :raises TypeError: if ``band_accelerations`` or ``frequencies`` holds a text or a
        value that is not a real number, or ``weighting`` is not a text.
    """
    require_choice(
        weighting, "weighting", ("Wb", "Wc", "Wd", "We", "Wf", "Wh", "Wj", "Wk", "Wm")
    )
    # Finiteness is required of both vectors: a NaN band acceleration (or the
    # NaN factor a NaN centre frequency weights it with) flows through the
    # root-sum-of-squares into an a_w of NaN, and the plot then titles itself
    # "a_w = nan" over a silently missing pair of bars.
    accel = require_finite_array(band_accelerations, "band_accelerations")
    freq = require_finite_array(frequencies, "frequencies")
    require_equal_shapes(
        "weighted_acceleration",
        {"band_accelerations": accel.shape, "frequencies": freq.shape},
        "band",
    )
    factors = weighting_factors(weighting, freq)
    weighted = factors * accel
    overall = float(np.sqrt(np.sum(weighted**2)))
    return WeightedSpectrum(
        frequencies=freq,
        band_accelerations=accel,
        weighting_name=weighting,
        weighting_factors=factors,
        weighted=weighted,
        overall=overall,
    )


# ---------------------------------------------------------------------------
# Time-domain metrics (ISO 2631-1 clause 6; ISO 8041-1 clause 3.1.2).
# ---------------------------------------------------------------------------
def _weighted_signal(x: SignalInput) -> Real:
    """The 1-D acceleration record, never scaled to pascals.

    A :class:`~phonometry.io.Signal` may carry a digital-to-pascal factor,
    and this quantity is an acceleration in m/s2: applying it would be a
    unit conversion nobody asked for. This is the exemption the contract
    describes for a quantity that is not a pressure.
    """
    samples = np.asarray(
        resolve_samples(x, calibrate=False, name="x"), dtype=np.float64
    )
    if samples.ndim != 1 or samples.size == 0:
        msg = "'x' must be a non-empty 1-D array."
        raise ValueError(msg)
    return samples


def _positive_fs(fs: float) -> float:
    """Return ``fs`` as a positive, finite float or raise ``ValueError``."""
    require_scalar(fs, "fs")
    fs = float(fs)
    if not math.isfinite(fs) or fs <= 0.0:
        msg = "'fs' must be a positive, finite sampling frequency."
        raise ValueError(msg)
    return fs


def running_rms(
    x: SignalInput,
    fs: float | None = None,
    *,
    integration_time: float = 1.0,
    method: Method = "linear",
) -> Real:
    """Running r.m.s. of a weighted signal (ISO 2631-1 Eqs. (2)/(3)).

    :param x: Frequency-weighted acceleration signal (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param integration_time: Averaging time ``tau``, in seconds (default 1 s,
        the "slow" constant of ISO 2631-1 6.3.1).
    :param method: ``"linear"`` (Eq. (2), a sliding rectangular average) or
        ``"exponential"`` (Eq. (3), a single-pole average).
    :return: The running r.m.s. value ``a_w(t0)`` per sample, in m/s2.
    :raises ValueError: for a bad signal, non-positive ``fs``/``tau`` or an
        unknown ``method``.
    :raises TypeError: if ``fs`` or ``integration_time`` is not a single number, or
        ``method`` is not a text.
    """
    require_choice(method, "method", ("linear", "exponential"))
    fs = resolve_fs(x, fs, name="x")
    x = _weighted_signal(x)
    fs = _positive_fs(fs)
    require_scalar(integration_time, "integration_time")
    tau = float(integration_time)
    if not math.isfinite(tau) or tau <= 0.0:
        msg = "'integration_time' must be positive and finite."
        raise ValueError(msg)
    power = x**2
    if method == "linear":
        window = max(1, round(tau * fs))
        # Causal sliding mean over the trailing ``tau`` seconds, O(n) via a
        # prefix sum. The divisor is always the full window, so the samples
        # before ``t = tau`` behave as if the record were zero-padded at the
        # front: the running r.m.s. ramps up from zero over the first ``tau``
        # seconds, like an integrating meter switched on at ``t = 0``.
        csum = np.concatenate(([0.0], np.cumsum(power)))
        lo = np.maximum(0, np.arange(power.size) + 1 - window)
        mean_power = (csum[1:] - csum[lo]) / window
    elif method == "exponential":
        # Single-pole IIR average: y[i] = (1-alpha) y[i-1] + alpha x[i].
        alpha = 1.0 - math.exp(-1.0 / (tau * fs))
        mean_power = sig.lfilter([alpha], [1.0, -(1.0 - alpha)], power)
    else:
        msg = "'method' must be 'linear' or 'exponential'."
        raise ValueError(msg)
    running: NDArray[np.float64] = np.sqrt(mean_power)
    return running


def mtvv(
    x: SignalInput,
    fs: float | None = None,
    *,
    integration_time: float = 1.0,
    method: Method = "linear",
) -> float:
    """Maximum transient vibration value (ISO 2631-1 Eq. (4)).

    ``MTVV = max a_w(t0)``, the peak of the 1 s running r.m.s. value.

    The averaging is the one :func:`running_rms` is asked for, because the
    two give different answers and both are graded: ISO 8041-1 Table 8
    (folios 18 and 19) prints an "MTVV linear" and an "MTVV exponential"
    column side by side, 48 cells each with a 10 % tolerance, and Annex D
    D.3 (folio 79) spends its text on how far apart the two can sit. The
    default is the linear average of Eq. (2), which is what ISO 2631-1
    defines the MTVV on.

    :param x: Frequency-weighted acceleration signal (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param integration_time: Running-r.m.s. averaging time, in seconds (1 s).
    :param method: ``"linear"`` (Eq. (2), the default) or ``"exponential"``
        (Eq. (3)), forwarded to :func:`running_rms`.
    :return: The MTVV, in m/s2.
    :raises ValueError: for a bad signal, non-positive ``fs``/``tau`` or an
        unknown ``method``.
    :raises TypeError: if ``method`` is not a text.
    """
    require_choice(method, "method", ("linear", "exponential"))
    return float(
        np.max(running_rms(x, fs, integration_time=integration_time, method=method))
    )


def vibration_dose_value(x: SignalInput, fs: float | None = None) -> float:
    r"""Vibration dose value ``VDV`` (ISO 2631-1 Eq. (5)).

    :math:`\mathrm{VDV} = \left( \int a_\mathrm{w}(t)^4 \, dt \right)^{1/4}`, in
    m/s^1.75; more sensitive to peaks than the r.m.s. value.

    :param x: Frequency-weighted acceleration signal (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :return: The VDV, in m/s^1.75.
    :raises ValueError: for a bad signal or non-positive ``fs``.
    :raises TypeError: if ``fs`` is not a single number.
    """
    fs = resolve_fs(x, fs, name="x")
    x = _weighted_signal(x)
    fs = _positive_fs(fs)
    return float(np.sum(x**4 / fs) ** 0.25)


def motion_sickness_dose_value(x: SignalInput, fs: float | None = None) -> float:
    r"""Motion sickness dose value ``MSDV`` (ISO 2631-1 clause 9; 8041-1
    3.1.2.5).

    :math:`\mathrm{MSDV} = \left( \int a_\mathrm{w}(t)^2 \, dt \right)^{1/2}`, in
    m/s^1.5; the ``Wf``-weighted signal is the intended input.

    :param x: Frequency-weighted acceleration signal (1-D), in m/s2. Accepts a
        :class:`phonometry.io.Signal` for its rate; a calibration factor it
        carries is deliberately not applied, because this quantity is an
        acceleration in m/s2 and not a pressure.
    :param fs: Sampling frequency, in hertz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :return: The MSDV, in m/s^1.5.
    :raises ValueError: for a bad signal or non-positive ``fs``.
    :raises TypeError: if ``fs`` is not a single number.
    """
    fs = resolve_fs(x, fs, name="x")
    x = _weighted_signal(x)
    fs = _positive_fs(fs)
    return float(np.sum(x**2 / fs) ** 0.5)


def crest_factor(x: SignalInput) -> float:
    """Crest factor of a weighted signal (ISO 2631-1 clause 6.2.1).

    The modulus of the ratio of the peak weighted acceleration to its r.m.s.
    value.  ISO 2631-1 6.2.2 deems the basic (r.m.s.) method adequate for a
    crest factor up to 9.

    Emits a :class:`HumanVibrationWarning` when the crest factor exceeds 9,
    the threshold above which ISO 2631-1 6.2.2 deems the basic method
    inadequate.

    :param x: Frequency-weighted acceleration signal (1-D), in m/s2.
        Accepts a :class:`phonometry.io.Signal`, of which only the samples
        are read: a peak-to-r.m.s. ratio needs no sample rate, and a
        calibration factor the object carries is deliberately not applied,
        because this quantity is an acceleration in m/s2 and not a pressure.
    :return: The crest factor (dimensionless); ``0`` for an all-zero signal.
    """
    x = _weighted_signal(x)
    rms = float(np.sqrt(np.mean(x**2)))
    # rms is a root-mean-square, so it is >= 0; <= 0 means an all-zero signal.
    if rms <= 0.0:
        return 0.0
    cf = float(np.max(np.abs(x)) / rms)
    if cf > _BASIC_METHOD_MAX_CREST_FACTOR:
        warn_caller(
            f"Crest factor {cf:.1f} exceeds 9; the basic r.m.s. method may be "
            "inadequate (ISO 2631-1, 6.2.2) - consider the VDV or running "
            "r.m.s. dose measures.",
            HumanVibrationWarning,
        )
    return cf


# ---------------------------------------------------------------------------
# Vector sum and daily exposure (ISO 2631-1 Eq. (10); ISO 5349-1 Eqs. (1)-(3)).
# ---------------------------------------------------------------------------
def vibration_total_value(
    components: NumericArrayLike,
    *,
    k: NumericArrayLike | None = None,
) -> float:
    r"""Vibration total value ``a_v`` / ``a_hv`` (ISO 2631-1 Eq. (10)).

    :math:`a_\mathrm{v} = \sqrt{\sum_j k_j^2 a_{\mathrm{w}j}^2}` over the (up to three)
    axis-weighted r.m.s. accelerations.  With ``k = None`` the unweighted
    vector sum of ISO 5349-1 Eq. (1) (``a_hv``, all :math:`k = 1`) is
    returned.

    :param components: Axis-weighted r.m.s. accelerations :math:`a_{\mathrm{w}j}`,
        in m/s2.
    :param k: Optional per-axis multiplying factors :math:`k_j`
        (ISO 2631-1 7.2.3); ``None`` uses unity for every axis.
    :return: The vibration total value, in m/s2.
    :raises ValueError: if ``components`` is empty or ``k`` differs in length.
    :raises TypeError: if ``components`` or ``k`` holds a text or a value that is not a
        real number.
    """
    comp = np.atleast_1d(real_array(components, "components"))
    if comp.ndim != 1 or comp.size == 0:
        msg = "'components' must be a non-empty 1-D array."
        raise ValueError(msg)
    if k is None:
        factors = np.ones_like(comp)
    else:
        factors = np.atleast_1d(real_array(k, "k"))
        require_equal_shapes(
            "vibration_total_value",
            {"components": comp.shape, "k": factors.shape},
            "axis",
        )
    return float(np.sqrt(np.sum((factors * comp) ** 2)))


def wbv_exposure_basis(a_wx: float, a_wy: float, a_wz: float) -> float:
    r"""Whole-body exposure basis of Directive 2002/44/EC (Annex, Part B).

    :math:`\max(1.4 a_{\mathrm{w}x}, 1.4 a_{\mathrm{w}y}, a_{\mathrm{w}z})`: the Directive bases
    the whole-body daily exposure ``A(8)`` on the *highest* of the
    frequency-weighted axis values :math:`1.4 a_{\mathrm{w}x}`,
    :math:`1.4 a_{\mathrm{w}y}`, :math:`a_{\mathrm{w}z}` for a seated or standing worker
    (Annex, Part B, point 1, with the ISO 2631-1 clause 7.2.3
    multiplying factors), **not** on the ISO 2631-1 Eq. (10) vector total
    ``a_v``.  Feed the returned dominant-axis value to
    :func:`daily_vibration_exposure` (``kind="wbv"``) for a
    Directive-conforming whole-body assessment; the hand-arm basis is the
    vector total ``a_hv`` instead (Annex, Part A, point 1).

    :param a_wx: ``Wd``-weighted r.m.s. acceleration on the x axis, in m/s2.
    :param a_wy: ``Wd``-weighted r.m.s. acceleration on the y axis, in m/s2.
    :param a_wz: ``Wk``-weighted r.m.s. acceleration on the z axis, in m/s2.
    :return: The dominant-axis value
        :math:`\max(1.4 a_{\mathrm{w}x}, 1.4 a_{\mathrm{w}y}, a_{\mathrm{w}z})`, in m/s2.
    :raises ValueError: for a negative or non-finite axis value.
    :raises TypeError: if ``a_wx``, ``a_wy`` or ``a_wz`` is not a single number.
    """
    require_scalar(a_wx, "a_wx")
    require_scalar(a_wy, "a_wy")
    require_scalar(a_wz, "a_wz")
    values = (float(a_wx), float(a_wy), float(a_wz))
    if any(not math.isfinite(v) or v < 0.0 for v in values):
        msg = "The axis r.m.s. accelerations must be non-negative."
        raise ValueError(msg)
    return max(1.4 * values[0], 1.4 * values[1], values[2])


def daily_exposure(total_value: float, duration_s: float) -> float:
    r"""Daily exposure ``A(8)`` for one operation (ISO 5349-1 Eq. (2)).

    :math:`A(8) = a_\mathrm{hv} \sqrt{T / T_0}` with :math:`T_0 = 8` h.  The
    identical form gives the whole-body ``A(8)`` of Directive 2002/44/EC,
    whose magnitude is the Annex Part B dominant-axis value (see
    :func:`wbv_exposure_basis`) rather than a vector total.  Called with the
    value and duration of one operation of a working day, it returns that
    operation's partial vibration exposure :math:`A_i(8)` (ISO 5349-2
    Eq. (2)), the term :func:`combined_daily_exposure` sums.

    :param total_value: Vibration total value ``a_hv`` (or ``a_v``), in m/s2.
    :param duration_s: Daily exposure duration ``T``, in seconds.
    :return: The daily exposure ``A(8)``, in m/s2.
    :raises ValueError: for a non-finite or negative magnitude or duration.
    :raises TypeError: if ``duration_s`` or ``total_value`` is not a single number.
    """
    require_scalar(total_value, "total_value")
    a = float(total_value)
    require_scalar(duration_s, "duration_s")
    t = float(duration_s)
    # `< 0.0` alone would wave a NaN through (every NaN comparison is False)
    # into an A(8) of NaN that the Directive assessment then reads as "below
    # action", so finiteness is part of the refusal.
    if not math.isfinite(a) or a < 0.0 or not math.isfinite(t) or t < 0.0:
        msg = "'total_value' and 'duration_s' must be finite and non-negative."
        raise ValueError(msg)
    return a * math.sqrt(t / REFERENCE_DURATION_S)


def combined_daily_exposure(partials: NumericArrayLike) -> float:
    r"""Combine partial exposures into ``A(8)`` (ISO 5349-1/-2 Eq. (3)).

    :math:`A(8) = \sqrt{\sum_i A_i(8)^2}`.

    :param partials: Partial exposures :math:`A_i(8)`, in m/s2.
    :return: The combined daily exposure ``A(8)``, in m/s2.
    :raises ValueError: if ``partials`` is empty.
    :raises TypeError: if ``partials`` holds a text or a value that is not a real
        number.
    """
    parts = np.atleast_1d(real_array(partials, "partials"))
    if parts.ndim != 1 or parts.size == 0:
        msg = "'partials' must be a non-empty 1-D array."
        raise ValueError(msg)
    return float(np.sqrt(np.sum(parts**2)))


def hav_daily_exposure(
    total_values: NumericArrayLike,
    durations_s: NumericArrayLike,
) -> float:
    r"""Daily exposure ``A(8)`` for several operations (ISO 5349-1 Eq. (3)).

    :math:`A(8) = \sqrt{(1/T_0) \sum_i a_{\mathrm{hv}i}^2 T_i}`.

    :param total_values: Vibration total value :math:`a_{\mathrm{hv}i}` per
        operation, in m/s2.
    :param durations_s: Duration :math:`T_i` per operation, in seconds.
    :return: The daily exposure ``A(8)``, in m/s2.
    :raises ValueError: if the inputs differ in length, are empty or negative.
    :raises TypeError: if ``durations_s`` or ``total_values`` holds a text or a value
        that is not a real number.
    """
    ahv = np.atleast_1d(real_array(total_values, "total_values"))
    t = np.atleast_1d(real_array(durations_s, "durations_s"))
    if ahv.ndim != 1 or ahv.size == 0:
        msg = "'total_values' must be a non-empty 1-D array."
        raise ValueError(msg)
    require_equal_shapes(
        "hav_daily_exposure",
        {"total_values": ahv.shape, "durations_s": t.shape},
        "operation",
    )
    if np.any(ahv < 0.0) or np.any(t < 0.0):
        msg = "'total_values' and 'durations_s' must be non-negative."
        raise ValueError(msg)
    return float(np.sqrt(np.sum(ahv**2 * t) / REFERENCE_DURATION_S))


def energy_equivalent_acceleration(
    magnitudes: NumericArrayLike,
    durations_s: NumericArrayLike,
) -> float:
    r"""Energy-equivalent weighted acceleration (ISO 2631-1 Eq. (B.3)).

    :math:`a_\mathrm{w,e} = \sqrt{\sum a_{\mathrm{w}i}^2 T_i / \sum T_i}`.

    :param magnitudes: Weighted r.m.s. magnitudes :math:`a_{\mathrm{w}i}`, in m/s2.
    :param durations_s: Duration :math:`T_i` per period, in seconds.
    :return: The energy-equivalent magnitude :math:`a_\mathrm{w,e}`, in m/s2.
    :raises ValueError: if the inputs differ in length, are empty, or the total
        duration is zero.
    :raises TypeError: if ``durations_s`` or ``magnitudes`` holds a text or a value that
        is not a real number.
    """
    a = np.atleast_1d(real_array(magnitudes, "magnitudes"))
    t = np.atleast_1d(real_array(durations_s, "durations_s"))
    if a.ndim != 1 or a.size == 0:
        msg = "'magnitudes' must be a non-empty 1-D array."
        raise ValueError(msg)
    require_equal_shapes(
        "energy_equivalent_acceleration",
        {"magnitudes": a.shape, "durations_s": t.shape},
        "period",
    )
    if np.any(t < 0.0):
        msg = "'durations_s' must be non-negative."
        raise ValueError(msg)
    total = float(np.sum(t))
    if total <= 0.0:
        msg = "The total duration must be positive."
        raise ValueError(msg)
    return float(np.sqrt(np.sum(a**2 * t) / total))


def hav_vwf_lifetime_years(a8: float) -> float:
    r"""Years to 10 % vibration-white-finger prevalence (ISO 5349-1
    Eq. (C.1)).

    :math:`D_\mathrm{y} = 31.8 \, A(8)^{-1.06}`: the group-mean lifetime exposure
    that produces finger blanching in 10 % of an exposed group
    (informative Annex C).

    C.3 gives the relation to interpolate between its values, which run from
    1 year to 10 years (Table C.1 prints those at 1, 2, 4 and 8 years): daily
    exposures from about 26 m/s2 down to 3 m/s2. Outside those years the
    number is an extrapolation. Figure C.1 draws it as a dashed line past
    10 years, down to 2 m/s2, and the exposure action value of Directive
    2002/44/EC, 2.5 m/s2, lies on that part with its 12.0 years. The note
    to C.2 adds that symptoms are rare below 2 m/s2 and unreported below
    1 m/s2, so a lifetime read there predicts nothing the standard states.

    :param a8: Daily vibration exposure ``A(8)``, in m/s2 (> 0).
    :return: The lifetime exposure duration :math:`D_\mathrm{y}`, in years;
        infinite for an exposure so near zero that a float does not hold it.
    :raises ValueError: if ``a8`` is not positive.
    :raises TypeError: if ``a8`` is not a single number.
    :warns HumanVibrationWarning: if the lifetime falls outside 1 year to
        10 years, the range C.3 gives values for.
    """
    require_scalar(a8, "a8")
    a = float(a8)
    if not math.isfinite(a) or a <= 0.0:
        msg = "'a8' must be a positive daily exposure."
        raise ValueError(msg)
    try:
        years = float(31.8 * a**-1.06)
    except OverflowError:  # an exposure below about 1e-290 m/s2
        years = math.inf
    if not _VWF_LIFETIME.holds(years):
        rare = (
            ""
            if _VWF_NOT_RARE.holds(a)
            else " By the note to C.2 symptoms are rare below 2 m/s2 and unreported "
            "below 1 m/s2."
        )
        warn_caller(
            f"An 'a8' of {_VWF_NOT_RARE.written(a, 6)} gives a lifetime of "
            f"{_VWF_LIFETIME.written(years, 3)}, outside "
            f"the {_VWF_LIFETIME.low:g} to {_VWF_LIFETIME.high:g} years ISO 5349-1:2001, C.3 gives "
            "values for: Formula (C.1) interpolates those, so this one is an "
            f"extrapolation.{rare}",
            HumanVibrationWarning,
        )
    return years


# ---------------------------------------------------------------------------
# Exposure assessment against Directive 2002/44/EC action / limit values.
# ---------------------------------------------------------------------------
#: Refusal for a ``kind``/``metric`` pair the Directive does not define. The
#: vibration dose value is a whole-body quantity only: the Directive fixes
#: hand-transmitted vibration to ``A(8)`` (Annex, Part A) and offers the VDV
#: only as the whole-body alternative (Part B), so there are no hand-arm VDV
#: action and limit values to assess against. Shared by the entry point and
#: :meth:`ExposureAssessment.__post_init__` so both paths refuse identically.
_KIND_METRIC_MSG = (
    "kind must be 'hav' or 'wbv'; metric 'a8' (both) or 'vdv' (wbv only)."
)

#: Article 3 of Directive 2002/44/EC: the (EAV, ELV) pair of each quantity.
_DIRECTIVE_VALUES: Mapping[tuple[str, str], tuple[float, float]] = MappingProxyType(
    {
        ("hav", "a8"): (HAV_EAV_A8_M_S2, HAV_ELV_A8_M_S2),
        ("wbv", "a8"): (WBV_EAV_A8_M_S2, WBV_ELV_A8_M_S2),
        ("wbv", "vdv"): (WBV_EAV_VDV, WBV_ELV_VDV),
    }
)


@dataclass(frozen=True)
class ExposureAssessment(RichDisplay):
    """A daily exposure assessed against the Directive 2002/44/EC values.

    The two values of Article 3 are the Directive's, read from ``kind`` and
    ``metric`` as properties together with the verdicts they give, so an
    assessment cannot be built against other values.

    :ivar value: The assessed daily exposure ``A(8)`` (or VDV), in its unit.
    :ivar kind: ``"hav"`` or ``"wbv"``.
    :ivar metric: ``"a8"`` (m/s2) or ``"vdv"`` (m/s^1.75).
    """

    value: float
    kind: Kind
    metric: Metric

    def __post_init__(self) -> None:
        """Reject an assessment whose kind or metric tag is unknown or unpaired.

        The fiche routes through ``kind`` twice (the basis line names the
        applied ISO standard by it and the operations table heads its
        magnitude column with the per-kind symbol) and through ``metric``
        for the exposure unit. An unpinned tag used to render a complete
        page with an empty standard name and the whole-body symbol over
        hand-arm data.

        The two tags are also checked as a pair, exactly as
        :func:`exposure_assessment` checks them: each is valid alone, but
        ``kind="hav"`` with ``metric="vdv"`` names a quantity the Directive
        does not define. Assessed alone, that pair used to render a fiche
        headed by the hand-arm ISO standard whose every threshold, zone and
        verdict came from the whole-body VDV values: a hand-arm ``A(8)`` of
        3.5 m/s2, well into the action zone above the 2.5 m/s2 EAV, printed
        "below the exposure action value" and passed against 21 m/s^1.75.

        :raises ValueError: if ``kind`` is not ``"hav"``/``"wbv"``, ``metric``
            is not ``"a8"``/``"vdv"``, or the pair is ``"hav"``/``"vdv"``.
        :raises TypeError: if ``kind`` or ``metric`` is not a text, or ``value`` is not
            a single number.
        """
        require_choice(self.kind, "kind", ("hav", "wbv"))
        require_choice(self.metric, "metric", ("a8", "vdv"))
        if self.kind == "hav" and self.metric == "vdv":
            raise ValueError(_KIND_METRIC_MSG)
        # A NaN exposure fails both `>= EAV` comparisons and would be assessed
        # "below action"; refuse it instead of letting the verdict claim safety.
        require_scalar(self.value, "value")
        if not math.isfinite(self.value) or self.value < 0.0:
            msg = "'value' must be finite and non-negative."
            raise ValueError(msg)

    @property
    def action_value(self) -> float:
        """The exposure action value (EAV) of Article 3 for the kind and metric."""
        return _DIRECTIVE_VALUES[(self.kind, self.metric)][0]

    @property
    def limit_value(self) -> float:
        """The exposure limit value (ELV) of Article 3 for the kind and metric."""
        return _DIRECTIVE_VALUES[(self.kind, self.metric)][1]

    @property
    def exceeds_action(self) -> bool:
        """Whether ``value`` reaches or exceeds the EAV."""
        return self.value >= self.action_value

    @property
    def exceeds_limit(self) -> bool:
        """Whether ``value`` reaches or exceeds the ELV."""
        return self.value >= self.limit_value

    @property
    def zone(self) -> str:
        """``"below action"``, ``"action"`` (EAV<=value<ELV) or ``"limit"`` (value>=ELV)."""
        if self.exceeds_limit:
            return "limit"
        if self.exceeds_action:
            return "action"
        return "below action"


def exposure_assessment(
    value: float,
    *,
    kind: Kind,
    metric: Metric = "a8",
) -> ExposureAssessment:
    """Assess a daily exposure against Directive 2002/44/EC (Article 3).

    :param value: The daily exposure ``A(8)`` in m/s2 (``metric="a8"``) or the
        vibration dose value in m/s^1.75 (``metric="vdv"``, whole-body only).
    :param kind: ``"hav"`` (hand-arm) or ``"wbv"`` (whole-body).
    :param metric: ``"a8"`` (default) or ``"vdv"``.
    :return: An :class:`ExposureAssessment`.
    :raises ValueError: for an unknown ``kind``/``metric`` combination or a
        non-finite or negative ``value``.
    :raises TypeError: if ``kind`` or ``metric`` is not a text.
        ``value`` is refused the same way when it is not one real number.
    """
    require_choice(kind, "kind", ("hav", "wbv"))
    require_choice(metric, "metric", ("a8", "vdv"))
    if (kind, metric) not in _DIRECTIVE_VALUES:
        raise ValueError(_KIND_METRIC_MSG)
    return ExposureAssessment(
        value=real_number(value, "value"), kind=kind, metric=metric
    )


@dataclass(frozen=True)
class DailyVibrationExposure(OwnsArrays):
    """A daily exposure built from several operations, with its assessment.

    :ivar a8: The daily exposure ``A(8)``, in m/s2.
    :ivar labels: A label per operation.
    :ivar total_values: Vibration total value ``a_hvi`` per operation, in m/s2.
    :ivar durations_s: Duration ``T_i`` per operation, in seconds.
    :ivar partials: Partial exposure ``A_i(8)`` per operation, in m/s2.
    :ivar assessment: The :class:`ExposureAssessment` of ``a8``.
    """

    a8: float
    labels: tuple[str, ...]
    total_values: Real
    durations_s: Real
    partials: Real
    assessment: ExposureAssessment

    def __post_init__(self) -> None:
        """Reject an exposure whose per-operation columns disagree.

        The plot walks the partials and reads the label at the same index, so
        the label column alone decides which bar carries which operation's
        name: a label tuple one short dies inside the legend loop as a bare
        ``IndexError`` naming no field, and one long silently drops the
        surplus operations' names from the legend of a figure that looks
        complete. The fiche prints the same four columns a row at a time.

        Finiteness is pinned with the lengths: every number here is a
        magnitude the Directive verdict compares against the action and limit
        values, and a NaN fails those comparisons into "below action". The
        entry point refuses non-finite input first, naming the parameter; this
        guard covers the results built around it.

        :raises ValueError: if the per-operation columns disagree, or a value
            is not finite.
        """
        require_ranks(self, total_values=1, durations_s=1, partials=1)
        require_same_length(
            self,
            "labels",
            "total_values",
            "durations_s",
            "partials",
            axis="operation",
        )
        for name in ("a8", "total_values", "durations_s", "partials"):
            if not np.all(np.isfinite(np.asarray(getattr(self, name)))):
                msg = f"'{name}' must contain only finite values."
                raise ValueError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the partial exposures against the EAV / ELV thresholds.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` and never calls ``plt.show``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.vibration import plot_daily_exposure

        return plot_daily_exposure(
            self, ax=ax, language=check_language(language), **kwargs
        )

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render a daily vibration exposure assessment fiche to a PDF.

        Writes a one-page assessment sheet laid out like the hand-arm /
        whole-body vibration exposure calculators of the occupational-hygiene
        practice: the standard-basis line naming the applied ISO method
        (ISO 5349-1/-2:2001 for hand-transmitted vibration, ISO 2631-1:1997 for
        whole-body vibration) and the Directive 2002/44/EC it is assessed
        against, an optional metadata header (company, operator/worker,
        workplace, instrumentation, calibration), the per-operation exposure
        analysis (the vibration magnitude, which is the hand-arm vector total
        ``a_hv`` or the whole-body Directive Part B dominant-axis value
        ``a_w,max``; the daily exposure time ``T_i`` and
        the partial exposure ``A_i(8)`` of ISO 5349-1/-2 Eq. (2), closed by the
        daily total and the combined ``A(8)`` of Eq. (3)), the per-operation
        contribution chart, the boxed ``A(8)`` with its exposure zone, an
        assessment table against the exposure action value (EAV) and exposure
        limit value (ELV) of Directive 2002/44/EC (Article 3), a PASS/FAIL
        verdict against the limit value, and a footer identity/disclaimer block.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata` supplying
            the header identity (``client`` is the company, ``specimen`` the
            operator/worker, ``test_room`` the workplace) plus the
            ``instrumentation`` and ``calibration`` free-text fields and the
            footer identity.
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When True, the operations table adds each operation's
            share of the daily vibration energy :math:`A_i(8)^2 / A(8)^2`.
        :param language: Fiche language: ``"en"`` (default, English) or
            ``"es"`` (Spanish, with a comma decimal separator).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"`` or ``language``
            is unknown.
        :raises ImportError: If reportlab or matplotlib is not installed. The
            fiche always embeds the contribution chart, so both are required
            (the ``[report]`` and ``[plot]`` extras).
        """
        from ..._i18n import check_language

        check_language(language)
        check_engine(engine)
        from ..._report.human_vibration import render_human_vibration_report

        return render_human_vibration_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


def daily_vibration_exposure(
    total_values: NumericArrayLike,
    durations_s: NumericArrayLike,
    *,
    kind: Kind,
    labels: list[str] | tuple[str, ...] | None = None,
) -> DailyVibrationExposure:
    """Daily exposure from several operations, assessed (ISO 5349 + Directive).

    Combines the operations via the partial exposures of ISO 5349-1/-2
    Eqs. (2)/(3) and assesses the resulting ``A(8)`` against the Directive
    2002/44/EC action and limit values for ``kind``.

    The Directive fixes the per-operation magnitude each kind must be fed
    with (Annex, points 1): for ``kind="hav"`` the ISO 5349-1 Eq. (1) vector
    total ``a_hv`` (Part A); for ``kind="wbv"`` the *highest* frequency-
    weighted axis value ``max(1,4*a_wx, 1,4*a_wy, a_wz)`` that
    :func:`wbv_exposure_basis` returns (Part B), **not** the ISO 2631-1
    Eq. (10) vector total ``a_v``.

    :param total_values: Per-operation vibration magnitude, in m/s2: the
        hand-arm vibration total value ``a_hv,i`` (``kind="hav"``) or the
        Directive Part B dominant-axis value of :func:`wbv_exposure_basis`
        (``kind="wbv"``).
    :param durations_s: Duration ``T_i`` per operation, in seconds.
    :param kind: ``"hav"`` or ``"wbv"`` (selects the EAV/ELV).
    :param labels: Optional operation labels; defaults to ``op 1``, ``op 2``, ...
    :return: A :class:`DailyVibrationExposure` with ``.plot()``.
    :raises ValueError: if the inputs differ in length, carry non-finite
        values, or ``labels`` mismatches.
    :raises TypeError: if ``durations_s`` or ``total_values`` holds a text or a value
        that is not a real number, or ``kind`` is not a text.
    """
    # Finite up front, naming the parameter the caller typed: a NaN magnitude
    # slips every `< 0.0` guard downstream and surfaces as an A(8) of NaN
    # assessed "below action".
    ahv = require_finite_array(total_values, "total_values")
    t = require_finite_array(durations_s, "durations_s")
    require_equal_shapes(
        "daily_vibration_exposure",
        {"total_values": ahv.shape, "durations_s": t.shape},
        "operation",
    )
    if labels is None:
        labels = tuple(f"op {i + 1}" for i in range(ahv.size))
    else:
        labels = tuple(labels)
        require_equal_counts(
            "daily_vibration_exposure",
            {"total_values": ahv.size, "labels": len(labels)},
            "operation",
        )
    partials = np.array(
        [daily_exposure(float(a), float(dt)) for a, dt in zip(ahv, t, strict=True)],
        dtype=np.float64,
    )
    a8 = combined_daily_exposure(partials)
    return DailyVibrationExposure(
        a8=a8,
        labels=labels,
        total_values=ahv,
        durations_s=t,
        partials=partials,
        assessment=exposure_assessment(a8, kind=kind, metric="a8"),
    )
