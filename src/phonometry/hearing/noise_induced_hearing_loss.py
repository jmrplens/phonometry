#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Estimation of noise-induced hearing loss (ISO 1999:2013).

Implements the noise-induced permanent threshold shift (NIPTS) of a
noise-exposed population and its combination with the age-related threshold
into the hearing threshold level associated with age and noise (HTLAN), over
the six audiometric frequencies 500 Hz to 6000 Hz.

The median NIPTS for exposure durations of 10 to 40 years is
:math:`N_{50} = [u + v \log_{10}(t/t_0)] \, (L_\mathrm{EX,8h} - L_0)^2` (clause 6.3.1,
Formula 2, with
the values ``u, v, L0`` of Table 1), extrapolated below 10 years by Formula 3.
The statistical distribution about the median is two half-Gaussians whose
spreads ``du`` (worse than the median) and ``dl`` (better) follow Formulae 6/7
with the coefficients of Table 3; a population fractile is
:math:`N_{50} + z \cdot \text{spread}` with ``z`` the standard-normal
quantile (clause 6.3.2,
Formulae 4/5, Table 2), clamped at zero. The HTLAN combines the age component
``H`` (HTLA, database A = ISO 7029) with the noise component ``N`` by
:math:`H' = H + N - H N / 120` (clause 6.1, Formula 1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, overload

import numpy as np

from .._internal.frozen import OwnsArrays, read_only

# Imported to run, not only to type: typing.get_type_hints resolves the
# sex field of HTLANResult in this module's namespace.
from .._internal.types import (
    Sex,  # noqa: TC001
    as_float_or_array,
)
from .._internal.validation import (
    check_engine,
    real_array,
    require_finite,
    require_finite_fields,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, advisories_held, warn_caller
from .threshold import _MAX_AGE, age_threshold

if TYPE_CHECKING:
    import os

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, RealScalar, RealValues, ReportEngine
    from .._report.metadata import ReportMetadata

__all__ = [
    "HTLANResult",
    "NIPTSResult",
    "NoiseInducedHearingLossWarning",
    "age_and_noise_threshold",
    "htlan",
    "nipts",
]


# ---------------------------------------------------------------------------
# Normative constants.
# ---------------------------------------------------------------------------

#: Audiometric frequencies of ISO 1999, in hertz (clause 6.3.1, Table 1).
_NIPTS_FREQUENCIES: NDArray[np.float64] = read_only(
    np.array([500.0, 1000.0, 2000.0, 3000.0, 4000.0, 6000.0], dtype=np.float64)
)

#: Table 1 columns ``u``, ``v`` and ``L0`` (dB) for the median NIPTS N50.
_UVL0: NDArray[np.float64] = np.array(
    [
        [-0.033, 0.110, 93.0],
        [-0.020, 0.070, 89.0],
        [-0.045, 0.066, 80.0],
        [0.012, 0.037, 77.0],
        [0.025, 0.025, 75.0],
        [0.019, 0.024, 77.0],
    ],
    dtype=np.float64,
)

#: Table 3 columns ``Xu``, ``Yu``, ``Xl``, ``Yl`` for the spreads du and dl.
_XY: NDArray[np.float64] = np.array(
    [
        [0.044, 0.016, 0.033, 0.002],
        [0.022, 0.016, 0.020, 0.000],
        [0.031, -0.002, 0.016, 0.000],
        [0.007, 0.016, 0.029, -0.010],
        [0.005, 0.009, 0.016, -0.002],
        [0.013, 0.008, 0.028, -0.007],
    ],
    dtype=np.float64,
)

_HTLAN_DENOM = 120.0  # the compression term denominator of Formula (1).

# Formula (2) covers 10 to 40 years directly; below 10 years Formula (3)
# extrapolates the median NIPTS from the 10-year value (clause 6.3.1).
_FORMULA_2_MIN_YEARS = 10.0

#: Exposure durations, in years, the standard validates: Formula (2) covers
#: 10 to 40 years and Formula (3) is "valid for exposure durations between
#: 1 year and 10 years"; below 1 year its results "represent an extrapolation"
#: (clause 6.3.1).
_VALIDATED_YEARS: tuple[float, float] = (1.0, 40.0)

#: Population fractiles the standard considers reliable. In ISO 1999's ``Q``
#: (the percentage with worse hearing) the "tails of the statistical
#: distributions for 0 % < Q < 5 % and for 95 % < Q < 100 % are unreliable and
#: should not be estimated" (clause 6.3.2); in the library's complementary
#: ``fractile`` that is the closed interval 0.05 to 0.95.
_VALIDATED_FRACTILES: tuple[float, float] = (0.05, 0.95)

#: Highest noise exposure level, in dB, covered by the standard's data: the
#: Annex D examples span L_EX,8h = 85 dB to 100 dB, and the Scope's NOTE 4
#: "restrict[s] the validity to the stated ranges of the variables,
#: percentages, sound exposure levels, and frequency ranges" (use beyond
#: 200 Pa / 140 dB is explicitly "recognized as extrapolation").
_VALIDATED_L_EX_MAX: float = 100.0


class NoiseInducedHearingLossWarning(PhonometryWarning):
    """An ISO 1999 prediction outside the domain the standard validates."""


def _warn_outside_domain(
    l_ex: float, exposure_duration_years: float, fractile: float
) -> None:
    """Warn (once per offending input) outside the validated ISO 1999 domain.

    The quadratic Formula (2) grows without bound in ``(L_EX,8h - L0)``, so
    beyond the standard's stated ranges it produces threshold shifts with no
    physical meaning (hundreds of dB at extreme levels) rather than failing
    loudly; these warnings mark such results as extrapolations while leaving
    the computation available (only non-positive durations and fractiles
    outside (0, 1) are rejected outright).
    """
    if not _VALIDATED_YEARS[0] <= exposure_duration_years <= _VALIDATED_YEARS[1]:
        warn_caller(
            f"exposure duration {exposure_duration_years:g} years is outside the 1-40 year "
            f"range ISO 1999:2013 validates (clause 6.3.1); the result is an "
            f"extrapolation.",
            NoiseInducedHearingLossWarning,
        )
    if not _VALIDATED_FRACTILES[0] <= fractile <= _VALIDATED_FRACTILES[1]:
        warn_caller(
            f"fractile {fractile:g} lies in the distribution tails "
            f"(Q < 5 % or Q > 95 %) that ISO 1999:2013 calls unreliable and "
            f"says should not be estimated (clause 6.3.2).",
            NoiseInducedHearingLossWarning,
        )
    if l_ex > _VALIDATED_L_EX_MAX:
        warn_caller(
            f"L_EX,8h = {l_ex:g} dB exceeds the 100 dB covered by "
            f"ISO 1999:2013 (Annex D; Scope NOTE 4 restricts validity to the "
            f"stated exposure levels), so the quadratic Formula (2) is used "
            f"outside its supporting data; the result is an extrapolation.",
            NoiseInducedHearingLossWarning,
        )


@dataclass(frozen=True)
class NIPTSResult(OwnsArrays):
    """Noise-induced permanent threshold shift (ISO 1999:2013, clause 6.3).

    All arrays are in dB and aligned with ``frequencies``.

    :ivar l_ex: Noise exposure level normalized to 8 h, ``L_EX,8h``, in dB.
    :ivar exposure_duration_years: Exposure duration, in years.
    :ivar fractile: Population fractile of ``value`` (0-1); the fraction of the
        population with a smaller shift, so ``0.9`` is the most-susceptible 10 %.
    :ivar frequencies: Audiometric frequencies, in hertz.
    :ivar median: Median NIPTS ``N50`` (Formula 2/3).
    :ivar value: NIPTS at ``fractile`` (Formula 4/5), clamped at zero.
    :ivar spread_upper: Upper half-Gaussian spread ``du`` (Formula 6).
    :ivar spread_lower: Lower half-Gaussian spread ``dl`` (Formula 7).
    """

    l_ex: float
    exposure_duration_years: float
    fractile: float
    frequencies: NDArray[np.float64]
    median: NDArray[np.float64]
    value: NDArray[np.float64]
    spread_upper: NDArray[np.float64]
    spread_lower: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a prediction whose spectra do not all cover the same frequencies.

        The fiche prints one row per audiometric frequency, reading the median
        and the fractile value at that row's position, and beneath the table it
        boxes a representative shift averaged over the 2/3/4 kHz positions of
        those same arrays; the plot draws the fractile band from the median and
        the two spreads against a single frequency axis. Everything pairs by
        position, so a spectrum one entry short stops the renderer far from
        here, having read its values against frequencies other than the ones
        they were computed for. One entry long stops every spectrum the plot
        draws, and passes unremarked in the one it does not: at the default
        median fractile the plot leaves ``value`` out, so a longer ``value``
        is dropped from the table without a word and the whole fiche is
        written, with the boxed 2/3/4 kHz mean beneath the table, and the
        PASS/FAIL verdict read off that mean, taken from positions belonging
        to whatever grid the array was computed on.

        The three scalars the prediction is stated for are pinned finite as
        well: a NaN ``l_ex`` (or ``exposure_duration_years``) sails past every domain warning
        (no comparison fires on NaN) and turns every spectrum into NaN, so
        the plot would draw a completely blank axes under an ordinary title
        ending "= nan dB". ``fractile`` leaves the spectra intact and so
        reaches the fiche unopposed: it is the population the whole sheet is
        stated for, printed as ISO 1999's own ``Q = 100 (1 - fractile)``, and
        a NaN prints there as "Population fractile Q = nan %" under the
        non-median gloss (no comparison places it at the median either),
        beside an extrapolation caveat earned the same empty way. An infinity
        prints "Q = -inf %". ``l_ex`` deliberately has no lower bound and
        ``exposure_duration_years`` no upper one, and the fractile's own (0, 1) interval is
        :func:`nipts`'s to enforce; only finiteness is construction's
        business.

        The prediction must also cover at least one audiometric frequency:
        five length-0 spectra agree with each other (``nipts(frequencies=[])``
        selects an empty subset without meeting an unknown one), and the fiche
        then dies hunting the representative rows in numpy's bare "argmax of
        an empty sequence", naming neither the field nor the result. And the
        spectra must be finite: clause 6.3 emits finite shifts for finite
        exposure conditions, so a NaN can only be smuggled into a hand-built
        result, where it would crash the fiche's rounding with a bare "cannot
        convert float NaN to integer".

        :raises ValueError: if any spectrum disagrees with ``frequencies``,
            is empty or non-finite, or if ``l_ex``, ``exposure_duration_years`` or ``fractile``
            is not finite.
        """
        require_finite_fields(self, "l_ex", "exposure_duration_years", "fractile")
        require_ranks(
            self,
            frequencies=1,
            median=1,
            value=1,
            spread_upper=1,
            spread_lower=1,
        )
        require_same_length(
            self,
            "frequencies",
            "median",
            "value",
            "spread_upper",
            "spread_lower",
            axis="audiometric frequency",
        )
        if np.asarray(self.frequencies).size == 0:
            msg = (
                "NIPTSResult: 'frequencies' must carry at least one "
                "audiometric frequency; the prediction is empty."
            )
            raise ValueError(msg)
        require_finite_fields(
            self, "frequencies", "median", "value", "spread_upper", "spread_lower"
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the NIPTS spectrum with the fractile band over frequency.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.hearing import plot_nipts

        return plot_nipts(self, ax=ax, language=check_language(language), **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render a NIPTS hearing-loss prediction fiche to a PDF.

        Writes a one-page statistical-prediction report of the noise-induced
        permanent threshold shift (ISO 1999:2013 clause 6.3): a
        prediction-basis line, an optional metadata header (company,
        worker(s)/group, workplace, date), a per-audiometric-frequency table of
        the median ``N50`` and the NIPTS at the chosen population fractile
        beside the result's own spectrum plot, the boxed representative shift
        averaged over the 2/3/4 kHz hearing-handicap set with the exposure
        conditions (``L_EX,8h``, exposure years, fractile), and a
        statistical-prediction note. The fiche is a population estimate, not a
        clinical diagnosis of any individual.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata` supplying
            the header identity (``client`` is the company, ``specimen`` the
            worker(s)/group, ``test_room`` the workplace) and, via
            ``requirement``, a maximum acceptable representative NIPTS in dB that
            adds a PASS/FAIL verdict (a lower shift is better).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When True, the table adds the upper/lower spread columns
            (``du``/``dl``).
        :param language: ``"en"`` (default) or ``"es"``.
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"`` or ``language``
            is unknown.
        :raises ImportError: If reportlab, matplotlib or svglib is not installed
            (the ``[report]`` and ``[plot]`` extras).
        """
        from .._i18n import check_language

        check_language(language)
        check_engine(engine)
        from .._report.iso1999 import render_nipts_report

        return render_nipts_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


@dataclass(frozen=True)
class HTLANResult(OwnsArrays):
    r"""Hearing threshold level associated with age and noise (clause 6.1).

    All arrays are in dB and aligned with ``frequencies``.

    :ivar age: Listener age, in years.
    :ivar sex: ``"male"`` or ``"female"``.
    :ivar l_ex: Noise exposure level normalized to 8 h, in dB.
    :ivar exposure_duration_years: Exposure duration, in years.
    :ivar fractile: Population fractile (0-1) applied to both components.
    :ivar frequencies: Audiometric frequencies, in hertz.
    :ivar htla: Age component ``H`` (HTLA, database A, evaluated from
        ISO 7029:2017, the edition ISO 1999:2013 references undated in 6.2.2);
        NaN where :func:`~phonometry.hearing.age_threshold` gives none at that
        age and fractile.
    :ivar nipts: Noise component ``N`` (NIPTS at ``fractile``).
    :ivar threshold: Combined HTLAN :math:`H' = H + N - H N / 120`; NaN where
        ``htla`` is.
    """

    age: float
    sex: Sex
    l_ex: float
    exposure_duration_years: float
    fractile: float
    frequencies: NDArray[np.float64]
    htla: NDArray[np.float64]
    nipts: NDArray[np.float64]
    threshold: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Reject a threshold whose three components cover different frequencies.

        Formula (1) combines the age component and the noise component one
        audiometric frequency at a time, and the fiche prints that combination
        the same way: ``H``, ``N`` and ``H'`` side by side on one row per
        frequency, with a representative threshold boxed beneath from the
        2/3/4 kHz positions of the combined array. No disagreement here
        reaches a finished sheet: a component shorter than ``frequencies``
        stops the table with an ``IndexError`` as it reads its rows, and every
        other mismatch stops the plot the fiche embeds beside that table,
        which draws all three components against ``frequencies`` and refuses a
        column of another length (``x and y must have same first dimension``).
        A longer component is dropped from the table without a word first, but
        the plot still refuses it. What this guard buys is the name and the
        place of the failure: the field that disagrees, as the result is
        built, instead of a shape mismatch raised from inside the renderer.

        The threshold must also cover at least one audiometric frequency:
        four length-0 components agree with each other
        (``htlan(..., frequencies=[])`` selects an empty subset), and the
        fiche then dies hunting the representative rows in numpy's bare
        "argmax of an empty sequence", naming neither the field nor the
        result. And the components must be finite, with one exception: past
        80 years the age component is NaN at a frequency where the spread of
        ISO 7029:2017, extrapolated, has fallen to zero, and the combined
        threshold is NaN there with it. Up to 80 years every spread is
        positive, so a NaN there, even one the two share, can only come from a
        hand-built result, and the fiche would explain it by an extrapolation
        that never took place. At any age Formula (1) combines two finite
        components into a finite threshold, so a NaN in one of the two and not
        in the other is hand-built as well.

        The four scalars are pinned finite for a different reason: nothing
        computes with them here, so nothing downstream trips over them. They
        are the listener and exposure conditions the prediction is stated
        for, and the fiche prints all four verbatim: "Listener: male, age
        nan years", an exposure line, and the population as ISO 1999's
        ``Q = 100 (1 - fractile)`` (and so does the plot title). Left unguarded
        they publish a finished, internally consistent-looking accredited
        sheet whose stated conditions are nonsense. As in
        :class:`NIPTSResult`, only finiteness is construction's business: the
        age floor of ISO 7029 and the fractile's (0, 1) interval belong to
        :func:`htlan`.

        :raises ValueError: if any component disagrees with ``frequencies``,
            is empty, or carries a non-finite value other than a NaN that
            ``htla`` and ``threshold`` share past 80 years, or if ``age``, ``l_ex``,
            ``exposure_duration_years`` or ``fractile`` is not finite.
        :raises TypeError: if ``htla`` or ``threshold`` holds a text or a value that
            is not a real number.
        """
        require_finite_fields(
            self, "age", "l_ex", "exposure_duration_years", "fractile"
        )
        require_ranks(self, frequencies=1, htla=1, nipts=1, threshold=1)
        require_same_length(
            self,
            "frequencies",
            "htla",
            "nipts",
            "threshold",
            axis="audiometric frequency",
        )
        if np.asarray(self.frequencies).size == 0:
            msg = (
                "HTLANResult: 'frequencies' must carry at least one "
                "audiometric frequency; the prediction is empty."
            )
            raise ValueError(msg)
        require_finite_fields(self, "frequencies", "nipts")
        htla = real_array(self.htla, "htla")
        threshold = real_array(self.threshold, "threshold")
        withheld = (self.age > _MAX_AGE) & np.isnan(htla) & np.isnan(threshold)
        for name, values in (("htla", htla), ("threshold", threshold)):
            if not np.all(np.isfinite(values) | withheld):
                msg = (
                    f"HTLANResult: '{name}' must contain only finite values, "
                    f"but for a NaN that 'htla' and 'threshold' share past "
                    f"{_MAX_AGE:g} years; got age {self.age:g}."
                )
                raise ValueError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the age, noise and combined threshold components over frequency.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.hearing import plot_htlan

        return plot_htlan(self, ax=ax, language=check_language(language), **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        r"""Render an HTLAN hearing-threshold prediction fiche to a PDF.

        Writes a one-page statistical-prediction report of the hearing
        threshold level associated with age and noise (ISO 1999:2013 clause
        6.1): a prediction-basis line, an optional metadata header, a
        per-audiometric-frequency table of the age component ``H``, the noise
        component ``N`` and the combined threshold
        :math:`H' = H + N - H N / 120`
        beside the result's own plot, the boxed representative threshold
        averaged over the 2/3/4 kHz hearing-handicap set with the
        listener/exposure conditions, and a statistical-prediction note. The
        fiche is a population estimate, not a clinical diagnosis of any
        individual.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata` supplying
            the header identity (``client`` is the company, ``specimen`` the
            worker(s)/group, ``test_room`` the workplace) and, via
            ``requirement``, a maximum acceptable representative HTLAN in dB that
            adds a PASS/FAIL verdict (a lower threshold is better).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When True, the table adds the compression term
            ``H*N/120``.
        :param language: ``"en"`` (default) or ``"es"``.
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"`` or ``language``
            is unknown.
        :raises ImportError: If reportlab, matplotlib or svglib is not installed
            (the ``[report]`` and ``[plot]`` extras).
        """
        from .._i18n import check_language

        check_language(language)
        check_engine(engine)
        from .._report.iso1999 import render_htlan_report

        return render_htlan_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


def _select(
    values: NDArray[np.float64], frequencies: NumericArrayLike | None
) -> NDArray[np.float64]:
    """Return ``values`` for a requested frequency subset, or all of them."""
    if frequencies is None:
        return values
    fr = np.atleast_1d(real_array(frequencies, "frequencies"))
    idx = []
    for f in fr:
        matches = np.isclose(_NIPTS_FREQUENCIES, f, rtol=1e-3)
        if not matches.any():
            msg = (
                f"frequency {f} Hz is not an ISO 1999 audiometric frequency "
                f"(500 Hz to 6000 Hz)."
            )
            raise ValueError(msg)
        idx.append(int(np.argmax(matches)))
    return values[idx]


def _nipts_components(
    l_ex: float, exposure_duration_years: float
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Median N50 and the spreads du, dl at every audiometric frequency."""
    u, v, l0 = _UVL0[:, 0], _UVL0[:, 1], _UVL0[:, 2]
    # L_EX,8h deemed equal to L0 where it is smaller, so the effect is zero.
    excess2 = np.maximum(l_ex - l0, 0.0) ** 2
    lg_t = math.log10(exposure_duration_years)  # lg(t / t0), t0 = 1 year

    n50_10 = (u + v * math.log10(_FORMULA_2_MIN_YEARS)) * excess2
    if exposure_duration_years >= _FORMULA_2_MIN_YEARS:
        n50 = (u + v * lg_t) * excess2
    else:
        # Formula (3): extrapolate below 10 years from the 10-year value.
        n50 = (math.log10(exposure_duration_years + 1.0) / math.log10(11.0)) * n50_10
    n50 = np.maximum(n50, 0.0)

    xu, yu, xl, yl = _XY[:, 0], _XY[:, 1], _XY[:, 2], _XY[:, 3]
    # The spreads are half-Gaussian standard deviations and must stay >= 0; the
    # linear term can only turn negative for a sub-1-year extrapolation, outside
    # the standard's range, where it would otherwise invert the percentiles.
    # Reading note (ISO 1999:2013): below 10 years the median N50 follows the
    # Formula (3) lg(t+1)/lg(11) extrapolation, but Formulae (6)/(7) for the
    # spreads carry no such provision, so du/dl keep the raw lg(t) here. That
    # is a faithful reading of the standard's text; Annex D tabulates no
    # sub-10-year fractile cells that could arbitrate it.
    du = np.maximum((xu + yu * lg_t) * excess2, 0.0)
    dl = np.maximum((xl + yl * lg_t) * excess2, 0.0)
    return n50, du, dl


def nipts(
    l_ex: float,
    exposure_duration_years: float,
    fractile: float = 0.5,
    frequencies: NumericArrayLike | None = None,
) -> NIPTSResult:
    """Noise-induced permanent threshold shift (ISO 1999:2013, clause 6.3).

    Returns, per audiometric frequency, the median NIPTS ``N50`` (Formula 2,
    extrapolated below 10 years by Formula 3), the upper/lower spreads
    ``du``/``dl`` (Formulae 6/7) and the NIPTS at the requested population
    ``fractile`` (Formulae 4/5): ``N50 + z * spread`` where ``z`` is the
    standard-normal quantile of ``fractile`` and the spread is the upper one for
    ``z >= 0`` (worse than the median) or the lower one otherwise, clamped at
    zero.

    :param l_ex: Noise exposure level normalized to a nominal 8 h working day,
        ``L_EX,8h``, in dB.
    :param exposure_duration_years: Exposure duration, in years (> 0; the standard establishes
        10-40 years and extrapolates 1-10 years by Formula 3, below 1 year the
        result is a further extrapolation).
    :param fractile: Population fractile in the open interval (0, 1); ``0.5``
        gives the median. The reliable range of the standard is 0.05-0.95.
    :param frequencies: Optional subset of the audiometric frequencies, in
        hertz; ``None`` uses all six (500 Hz to 6000 Hz).
    :return: A :class:`NIPTSResult` with the distribution and ``.plot()``.
    :raises ValueError: for a level or a duration that is not finite, a
        non-positive duration, a fractile outside (0, 1), or an unknown
        frequency.
    :raises TypeError: if ``exposure_duration_years``, ``fractile`` or ``l_ex`` is not a
        single number, or ``frequencies`` holds a text or a value that is not a real
        number.

    Outside the standard's validated domain (durations of 1 to 40 years,
    fractiles of 0.05 to 0.95, exposure levels up to 100 dB) the computation still
    runs but a :class:`NoiseInducedHearingLossWarning` marks the result as an
    extrapolation, and the ``.report()`` fiche prints the matching caveat.
    """
    # Finite before the domain advisory below, which a NaN would otherwise
    # trigger first and, under -W error, raise in place of this refusal.
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        require_finite(l_ex, "l_ex")
        require_finite(exposure_duration_years, "exposure_duration_years")
        if exposure_duration_years <= 0.0:
            msg = f"'exposure_duration_years' must be positive; got {exposure_duration_years}."
            raise ValueError(msg)
        require_scalar(fractile, "fractile")
        if not 0.0 < fractile < 1.0:
            msg = f"fractile must be in (0, 1); got {fractile}."
            raise ValueError(msg)
        _warn_outside_domain(
            float(l_ex), float(exposure_duration_years), float(fractile)
        )

        from scipy.special import ndtri  # standard-normal quantile

        n50, du, dl = _nipts_components(float(l_ex), float(exposure_duration_years))
        z = float(ndtri(fractile))
        value = np.maximum(n50 + z * (du if z >= 0.0 else dl), 0.0)

        return NIPTSResult(
            l_ex=float(l_ex),
            exposure_duration_years=float(exposure_duration_years),
            fractile=float(fractile),
            frequencies=_select(_NIPTS_FREQUENCIES, frequencies),
            median=_select(n50, frequencies),
            value=_select(value, frequencies),
            spread_upper=_select(du, frequencies),
            spread_lower=_select(dl, frequencies),
        )


@overload
def age_and_noise_threshold[S1: RealScalar, S2: RealScalar](
    htla: S1,
    nipts_value: S2,
) -> float: ...


@overload
def age_and_noise_threshold[V: RealValues, A2: NumericArrayLike](
    htla: V,
    nipts_value: A2,
) -> NDArray[np.float64]: ...


@overload
def age_and_noise_threshold[S1: RealScalar, V: RealValues](
    htla: S1,
    nipts_value: V,
) -> NDArray[np.float64]: ...


@overload
def age_and_noise_threshold[A1: NumericArrayLike, A2: NumericArrayLike](
    htla: A1,
    nipts_value: A2,
) -> float | NDArray[np.float64]: ...


def age_and_noise_threshold(
    htla: NumericArrayLike, nipts_value: NumericArrayLike
) -> float | NDArray[np.float64]:
    r"""Combine the age and noise components by Formula (1) (clause 6.1).

    :math:`H' = H + N - H N / 120`, the hearing threshold level associated
    with age
    and noise. The formula "is applicable only to corresponding percentage
    values of H', H and N", so both components must be taken at the same
    population percentage.

    Exposed separately from :func:`htlan` because clause 6.2 lets the user
    supply their own HTLA database: 6.2.3 recommends a database B collected on
    a control population of the country under consideration, and 6.2.4 makes
    the choice between databases A and B depend on the question being answered.
    Feeding such a database here combines it with the library's NIPTS.

    :param htla: Age-associated hearing threshold level ``H``, in dB.
    :param nipts_value: Noise-induced permanent threshold shift ``N``, in dB.
    :return: The combined threshold ``H'``, in dB. A ``float`` when ``htla`` and
        ``nipts_value`` are both numbers, an array when either is a sequence or an
        array, a zero-dimensional one included.
    :raises TypeError: if ``htla`` or ``nipts_value`` holds a text or a value that is
        not a real number.
    """
    h = real_array(htla, "htla")
    n = real_array(nipts_value, "nipts_value")
    return as_float_or_array(h + n - h * n / _HTLAN_DENOM, like=(htla, nipts_value))


def htlan(
    age: float,
    sex: Sex,
    l_ex: float,
    exposure_duration_years: float,
    fractile: float = 0.5,
    frequencies: NumericArrayLike | None = None,
) -> HTLANResult:
    r"""Hearing threshold level associated with age and noise (clause 6.1).

    Combines the age component ``H`` (HTLA from database A, evaluated from
    ISO 7029:2017, the edition ISO 1999:2013 references undated in 6.2.2, at
    the same population fractile) with the noise component ``N`` (the NIPTS at
    that fractile) by Formula (1): :math:`H' = H + N - H N / 120`. The
    formula applies
    to corresponding percentage values, so the same ``fractile`` drives both
    components.

    :param age: Listener age, in years (at least 18, the ISO 7029 lower limit).
        The age component is specified up to 80 years, and for information only
        from 3000 Hz up above 70 years (ISO 7029:2017, clause 4.1); ISO 1999:2013
        itself tabulates it from 30 to 70 years (Table A.3).
    :param sex: ``"male"`` or ``"female"``.
    :param l_ex: Noise exposure level normalized to 8 h, ``L_EX,8h``, in dB.
    :param exposure_duration_years: Exposure duration, in years.
    :param fractile: Population fractile in (0, 1) applied to both components.
    :param frequencies: Optional subset of the audiometric frequencies, in
        hertz; ``None`` uses all six (500 Hz to 6000 Hz).
    :return: An :class:`HTLANResult` with ``htla``, ``nipts``, ``threshold`` and
        ``.plot()``.
    :raises ValueError: for an age below 18 or not finite, an unknown sex, a
        non-positive duration, a fractile outside (0, 1), or an unknown frequency.
    :raises TypeError: if ``age`` or ``fractile`` is not a single number, or ``sex`` is
        not a text, or ``frequencies`` holds a text or a value that is not a real
        number.
    :warns HearingThresholdWarning: if ``age`` is past 80 years, or past 70 years
        with a frequency from 3000 Hz up among those asked for.
    :warns NoiseInducedHearingLossWarning: if the exposure conditions lie outside
        the ranges of :func:`nipts`.

    Each component inherits the checks of its own function, :func:`age_threshold`
    and :func:`nipts`, and the ``.report()`` fiche prints the matching caveats.
    Past 80 years the age component can be NaN at a frequency and fractile where
    :func:`age_threshold` gives none, and the combined threshold is NaN there
    with it.
    """
    # Each component advises on its own inputs; both wait for the other's
    # refusals, which would otherwise be met only after an advisory.
    with advisories_held():
        freqs = _select(_NIPTS_FREQUENCIES, frequencies)
        htla = age_threshold(age, sex, fractile, frequencies=freqs).threshold
        noise = nipts(l_ex, exposure_duration_years, fractile, frequencies=freqs).value
        threshold = age_and_noise_threshold(htla, noise)

        return HTLANResult(
            age=float(age),
            sex=sex,
            l_ex=float(l_ex),
            exposure_duration_years=float(exposure_duration_years),
            fractile=float(fractile),
            frequencies=freqs,
            htla=htla,
            nipts=noise,
            threshold=threshold,
        )
