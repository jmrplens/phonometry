#  Copyright (c) 2026. Jose Manuel Requena Plens
"""ISO 1999:2013 noise-induced hearing-loss prediction fiches (reportlab renderer).

Renders the two occupational-hearing-loss result types of
:mod:`phonometry.hearing.noise_induced_hearing_loss` to one-page PDFs laid out
like a statistical hearing-damage prediction sheet. Both quantities are
population estimates over the six ISO 1999 audiometric frequencies (500 Hz to
6000 Hz), not clinical measurements, so the fiches read as predictions:

* :class:`~phonometry.hearing.noise_induced_hearing_loss.NIPTSResult` renders
  the noise-induced permanent threshold shift (NIPTS, clause 6.3): a
  per-audiometric-frequency table of the median ``N50`` (Formula 2/3) and the
  NIPTS at the chosen population fractile (Formula 4/5) beside the result's own
  spectrum plot, the boxed representative shift averaged over the 2/3/4 kHz
  hearing-handicap set, and the exposure conditions (``L_EX,8h``, exposure
  years, fractile); ``verbose=True`` adds the upper/lower spread columns
  (``du``/``dl``, Formulae 6/7);
* :class:`~phonometry.hearing.noise_induced_hearing_loss.HTLANResult` renders
  the hearing threshold level associated with age and noise (HTLAN, clause 6.1):
  a per-audiometric-frequency table of the age component ``H`` (HTLA, database
  A = ISO 7029), the noise component ``N`` (NIPTS) and the combined threshold
  ``H' = H + N - H*N/120`` (Formula 1) beside the plot, the boxed representative
  threshold averaged over the 2/3/4 kHz set, and the listener/exposure
  conditions; ``verbose=True`` adds the compression term ``H*N/120``.

A metadata ``requirement`` (a maximum acceptable representative value in dB)
adds a PASS/FAIL verdict; without it the fiche prints no verdict, since neither
quantity carries a normative limit of its own. The quantity-independent
skeleton lives in :mod:`._layout`; this module holds the ISO 1999 specifics.
reportlab, matplotlib and svglib are soft dependencies imported lazily
(reportlab and svglib ship in the ``phonometry[report]`` extra, matplotlib in
``phonometry[plot]``); each is guarded with an actionable :class:`ImportError`.
"""

from __future__ import annotations

import html
import math
from typing import TYPE_CHECKING, Any

import numpy as np

from .._internal.validation import real_array, real_number
from ._i18n import decimal_comma, format_number, t
from ._layout import (
    _ACCENT_HEX,
    _REPORTLAB_HINT,
    analysis_cell_styles,
    build_document,
    display_round,
    document_styles,
    fmt_num,
    footer_flow,
    opening_flow,
    render_figure_drawing,
    result_box,
    stacked_table,
    two_panel_body,
    verdict_flow,
)

if TYPE_CHECKING:
    import os
    from collections.abc import Sequence

    from numpy.typing import NDArray
    from reportlab.platypus import Table

    from .._i18n import Language
    from ..hearing.noise_induced_hearing_loss import HTLANResult, NIPTSResult
    from .metadata import ReportMetadata

#: The 2/3/4 kHz hearing-handicap audiometric set, in hertz. The mean threshold
#: shift over these three frequencies is the descriptor most occupational
#: schemes use as a single hearing-damage index.
_HANDICAP_SET: tuple[float, float, float] = (2000.0, 3000.0, 4000.0)

#: Tolerance in hertz within which a result frequency counts as one of the
#: :data:`_HANDICAP_SET` audiometric frequencies; absorbs float
#: representation noise around the exact values.
_FREQ_MATCH_TOL_HZ = 1e-6

#: Float-equality tolerance within which the requested population fractile
#: counts as exactly the median 0.5.
_MEDIAN_FRACTILE_EPS = 1e-9

#: The compression-term denominator of the HTLAN Formula (1).
_HTLAN_DENOM = 120.0

#: Footer scope statement of the ISO 1999 fiches: the results describe a
#: population under the stated exposure, not a tested specimen or any single
#: person. English key, translated via :func:`t` at render time.
_POPULATION_DISCLAIMER = (
    "The results are a statistical prediction for the stated population and "
    "exposure conditions; they do not describe any individual person."
)


def _fmt_db(value: float, language: Language = "en") -> str:
    """A threshold shift or level rounded to one decimal place.

    The age component of an HTLAN is NaN where the spread of ISO 7029:2017,
    extrapolated past 80 years, has fallen to zero, and the combined threshold
    with it: those cells hold the empty-cell em dash of the sibling fiches.
    """
    number = real_number(value, "value")
    if not math.isfinite(number):
        return "—"
    return format_number(display_round(number), language, decimals=1)


def _fmt_freq(value: float, language: Language = "en") -> str:
    """An audiometric frequency in hertz, as an integer (500 ... 6000)."""
    return format_number(round(real_number(value, "value")), language, decimals=0)


def _esc(value: str | None) -> str | None:
    """HTML-escape an optional free-text metadata value."""
    return html.escape(value) if value else None


def _handicap_indices(frequencies: NDArray[np.float64]) -> list[int]:
    """Indices of the 2/3/4 kHz hearing-handicap frequencies present in the set."""
    return [
        i
        for i, f in enumerate(frequencies)
        if any(
            abs(real_number(f, "frequencies") - h) < _FREQ_MATCH_TOL_HZ
            for h in _HANDICAP_SET
        )
    ]


def _representative(
    frequencies: NDArray[np.float64], values: NDArray[np.float64]
) -> tuple[bool, float, float]:
    """Return the representative shift/level and whether it is the 2/3/4 kHz mean.

    When all three hearing-handicap frequencies are present the representative
    value is their arithmetic mean and the flag is ``True``; otherwise it falls
    back to the peak value across the available frequencies (flag ``False``),
    reported together with its frequency. A NaN among the values it rests on
    leaves the representative NaN: a mean of the other two frequencies is not
    the 2/3/4 kHz mean, and the peak may be the value that is missing.
    """
    vals = real_array(values, "values")
    idx = _handicap_indices(frequencies)
    if len(idx) == len(_HANDICAP_SET):
        return True, float(vals[idx].mean()), 0.0
    peak = int(np.argmax(vals))
    return False, float(vals[peak]), real_number(frequencies[peak], "frequencies")


def _iso_q_percent(fractile: float) -> float:
    """The ISO 1999 percentage ``Q`` for a library ``fractile``.

    ISO 1999:2013 states its distributions for a percentage ``Q`` of the
    population whose values are *worse* (larger) than ``N_Q``/``H_Q``
    (Formulae (4)/(5), 6.3.2): ``Q = 10 %`` is the most-susceptible tenth.
    The library's ``fractile`` is the complementary fraction with *smaller*
    values, so ``Q = 100 (1 - fractile)``.
    """
    return round(100.0 * (1.0 - real_number(fractile, "fractile")), 6)


def _fractile_phrase(fractile: float, language: Language = "en") -> str:
    """A short gloss of the population fractile, in ISO 1999's own ``Q``.

    ``Q`` is printed with the meaning ISO 1999:2013 gives it in 6.3.2
    (Formulae (4)/(5)): the percentage of the population predicted to have
    values worse (larger) than the stated ones, so a request for the library
    fractile 0.9 prints ``Q = 10 %``.
    """
    q = decimal_comma(f"{_iso_q_percent(fractile):g}", language)
    if abs(fractile - 0.5) < _MEDIAN_FRACTILE_EPS:
        return t("Population fractile Q = {q} % (median)", language).format(q=q)
    return t(
        "Population fractile Q = {q} % (fraction with worse hearing)", language
    ).format(q=q)


# --------------------------------------------------------------------------- #
# NIPTS fiche.
# --------------------------------------------------------------------------- #
def _nipts_metadata_pairs(
    metadata: ReportMetadata | None, language: Language = "en"
) -> list[tuple[str, str]]:
    """The (label, value) header-grid pairs of a NIPTS/HTLAN fiche."""
    if metadata is None:
        return []
    specs: list[tuple[str, str | None]] = [
        (t("Company", language), _esc(metadata.client)),
        (t("Worker(s) / group", language), _esc(metadata.specimen)),
        (t("Workplace", language), _esc(metadata.test_room)),
        (t("Date of assessment", language), _esc(metadata.test_date)),
    ]
    return [(label, value) for label, value in specs if value]


def _nipts_table(
    result: NIPTSResult, *, verbose: bool = False, language: Language = "en"
) -> Table:
    """The per-audiometric-frequency NIPTS table (median and fractile value)."""
    from reportlab.lib.units import mm

    from ._layout import fiche_paragraph

    header_style, label_style, value_style = analysis_cell_styles("iso1999n")

    headers = [
        t("Frequency [Hz]", language),
        "N<sub>50</sub> [dB]",
        t("NIPTS [dB]", language),
    ]
    widths = [24.0, 21.0, 21.0]
    if verbose:
        headers += ["d<sub>u</sub> [dB]", "d<sub>l</sub> [dB]"]
        widths = [22.0, 18.0, 18.0, 19.0, 19.0]

    data: list[list[Any]] = [[fiche_paragraph(h, header_style) for h in headers]]
    for i, freq in enumerate(result.frequencies):
        row = [
            fiche_paragraph(_fmt_freq(float(freq), language), label_style),
            fiche_paragraph(_fmt_db(float(result.median[i]), language), value_style),
            fiche_paragraph(_fmt_db(float(result.value[i]), language), value_style),
        ]
        if verbose:
            row += [
                fiche_paragraph(
                    _fmt_db(float(result.spread_upper[i]), language), value_style
                ),
                fiche_paragraph(
                    _fmt_db(float(result.spread_lower[i]), language), value_style
                ),
            ]
        data.append(row)

    return stacked_table(data, [w * mm for w in widths])


def _nipts_statement(
    result: NIPTSResult, language: Language = "en"
) -> tuple[str, list[str]]:
    """The boxed representative NIPTS statement and the exposure-condition terms."""
    is_handicap, value, freq = _representative(result.frequencies, result.value)
    if is_handicap:
        statement = t(
            "Predicted NIPTS averaged over 2/3/4 kHz = <b>{value} dB</b>",
            language,
        ).format(value=_fmt_db(value, language))
    else:
        statement = t(
            "Predicted peak NIPTS = <b>{value} dB</b> at {freq} Hz",
            language,
        ).format(value=_fmt_db(value, language), freq=_fmt_freq(freq, language))
    extended = [
        t("Noise exposure L<sub>EX,8h</sub> = {lex} dB", language).format(
            lex=decimal_comma(f"{result.l_ex:g}", language)
        ),
        t("Exposure duration = {years} years", language).format(
            years=decimal_comma(f"{result.exposure_duration_years:g}", language)
        ),
        _fractile_phrase(result.fractile, language),
    ]
    return statement, extended


def _nipts_verdict(
    result: NIPTSResult, requirement: float, language: Language = "en"
) -> tuple[str, bool]:
    """Verdict text and PASS flag: the representative NIPTS at or below a maximum.

    The requirement is read as the maximum acceptable representative NIPTS (a
    lower shift is better); the comparison uses the displayed one-decimal value,
    so the printed number can never contradict the verdict.
    """
    _, value, _ = _representative(result.frequencies, result.value)
    passed = display_round(value) <= requirement + 1e-9
    text = t(
        "representative NIPTS = {value} dB, maximum {req} dB",
        language,
    ).format(value=_fmt_db(value, language), req=fmt_num(requirement, language))
    return text, passed


def render_nipts_report(
    result: NIPTSResult,
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    verbose: bool = False,
    language: Language = "en",
) -> str:
    """Render a NIPTS prediction fiche to a PDF at ``path`` (ISO 1999:2013, 6.3).

    :param result: A
        :class:`~phonometry.hearing.noise_induced_hearing_loss.NIPTSResult`.
    :param path: Destination path of the PDF file.
    :param metadata: Optional :class:`ReportMetadata` supplying the header
        identity (``client`` is the company, ``specimen`` the worker(s)/group,
        ``test_room`` the workplace) and, via ``requirement``, a maximum
        acceptable representative NIPTS that adds a PASS/FAIL verdict.
    :param verbose: When True, the table adds the upper/lower spread columns.
    :param language: ``"en"`` (default) or ``"es"``.
    :return: The written ``path`` as a :class:`str`.
    :raises ImportError: If reportlab, matplotlib or svglib is not installed.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import Spacer

        from ._layout import fiche_paragraph
    except ImportError as exc:
        raise ImportError(_REPORTLAB_HINT) from exc
    accent = colors.HexColor(_ACCENT_HEX)

    styles, title_style, basis_style, caption_style = document_styles(accent)
    title = t("Noise-induced hearing loss prediction", language)
    basis = t(
        "Statistical prediction of the noise-induced permanent threshold shift "
        "of a noise-exposed population per ISO 1999:2013 (clause 6.3).",
        language,
    )

    header_pairs = _nipts_metadata_pairs(metadata, language)
    flow = opening_flow(
        title, basis, header_pairs, title_style=title_style, basis_style=basis_style
    )

    left_cell = [
        fiche_paragraph(t("Threshold shift by frequency", language), caption_style),
        _nipts_table(result=result, verbose=verbose, language=language),
    ]
    left_width = 96.0 if verbose else 66.0
    plot_drawing = render_figure_drawing(
        result.plot,
        (174.0 - left_width) * mm,
        y_top=None,
        figsize=(5.4, 4.6),
        language=language,
    )
    flow.append(
        two_panel_body(
            left_cell,
            plot_drawing,
            left_width_mm=left_width,
            plot_width_mm=174.0 - left_width,
        )
    )
    flow.append(Spacer(1, 8))

    statement, extended = _nipts_statement(result, language)
    flow.append(result_box(statement, styles, accent, extended))
    if metadata is not None and metadata.requirement is not None:
        text, passed = _nipts_verdict(result, metadata.requirement, language)
        flow.extend(
            verdict_flow(text=text, passed=passed, styles=styles, language=language)
        )

    is_handicap, _, _ = _representative(result.frequencies, result.value)
    flow.extend(
        _prediction_notes(
            language,
            l_ex=float(result.l_ex),
            years=float(result.exposure_duration_years),
            fractile=float(result.fractile),
            handicap_mean=is_handicap,
        )
    )
    flow.extend(footer_flow(metadata, language, disclaimer=_POPULATION_DISCLAIMER))

    return build_document(path, flow, title)


# --------------------------------------------------------------------------- #
# HTLAN fiche.
# --------------------------------------------------------------------------- #
def _htlan_table(
    result: HTLANResult, *, verbose: bool = False, language: Language = "en"
) -> Table:
    """The per-audiometric-frequency HTLAN table (age, noise and combined)."""
    from reportlab.lib.units import mm

    from ._layout import fiche_paragraph

    header_style, label_style, value_style = analysis_cell_styles("iso1999h")

    headers = [
        t("Frequency [Hz]", language),
        "H [dB]",
        "N [dB]",
        "H&#8242; [dB]",
    ]
    widths = [22.0, 17.0, 17.0, 18.0]
    if verbose:
        headers.insert(3, "H&#183;N/120 [dB]")
        widths = [20.0, 16.0, 16.0, 20.0, 20.0]

    data: list[list[Any]] = [[fiche_paragraph(h, header_style) for h in headers]]
    for i, freq in enumerate(result.frequencies):
        h = float(result.htla[i])
        n = float(result.nipts[i])
        row = [
            fiche_paragraph(_fmt_freq(float(freq), language), label_style),
            fiche_paragraph(_fmt_db(h, language), value_style),
            fiche_paragraph(_fmt_db(n, language), value_style),
        ]
        if verbose:
            row.append(
                fiche_paragraph(_fmt_db(h * n / _HTLAN_DENOM, language), value_style)
            )
        row.append(
            fiche_paragraph(_fmt_db(float(result.threshold[i]), language), value_style)
        )
        data.append(row)

    return stacked_table(data, [w * mm for w in widths])


def _htlan_statement(
    result: HTLANResult, language: Language = "en"
) -> tuple[str, list[str]]:
    """The boxed representative HTLAN statement and the listener/exposure terms."""
    is_handicap, value, freq = _representative(result.frequencies, result.threshold)
    if not math.isfinite(value):
        statement = t(
            "Predicted hearing threshold level (age and noise): "
            "<b>no representative value</b>",
            language,
        )
    elif is_handicap:
        statement = t(
            "Predicted hearing threshold level (age and noise) averaged over "
            "2/3/4 kHz = <b>{value} dB HL</b>",
            language,
        ).format(value=_fmt_db(value, language))
    else:
        statement = t(
            "Predicted peak hearing threshold level (age and noise) = "
            "<b>{value} dB HL</b> at {freq} Hz",
            language,
        ).format(value=_fmt_db(value, language), freq=_fmt_freq(freq, language))
    sex = t(result.sex, language)
    extended = [
        t("Listener: {sex}, age {age} years", language).format(
            sex=sex, age=decimal_comma(f"{result.age:g}", language)
        ),
        t(
            "Noise exposure L<sub>EX,8h</sub> = {lex} dB over {years} years", language
        ).format(
            lex=decimal_comma(f"{result.l_ex:g}", language),
            years=decimal_comma(f"{result.exposure_duration_years:g}", language),
        ),
        _fractile_phrase(result.fractile, language),
    ]
    return statement, extended


def _htlan_verdict(
    result: HTLANResult, requirement: float, language: Language = "en"
) -> tuple[str, bool] | None:
    """Verdict text and PASS flag: the representative HTLAN at or below a maximum.

    ``None`` when the representative threshold is NaN: there is no value to
    hold against the maximum, and a FAIL would state one.
    """
    _, value, _ = _representative(result.frequencies, result.threshold)
    if not math.isfinite(value):
        return None
    passed = display_round(value) <= requirement + 1e-9
    text = t(
        "representative HTLAN = {value} dB HL, maximum {req} dB HL",
        language,
    ).format(value=_fmt_db(value, language), req=fmt_num(requirement, language))
    return text, passed


def render_htlan_report(
    result: HTLANResult,
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    verbose: bool = False,
    language: Language = "en",
) -> str:
    """Render an HTLAN prediction fiche to a PDF at ``path`` (ISO 1999:2013, 6.1).

    :param result: A
        :class:`~phonometry.hearing.noise_induced_hearing_loss.HTLANResult`.
    :param path: Destination path of the PDF file.
    :param metadata: Optional :class:`ReportMetadata` supplying the header
        identity and, via ``requirement``, a maximum acceptable representative
        HTLAN that adds a PASS/FAIL verdict.
    :param verbose: When True, the table adds the compression term ``H*N/120``.
    :param language: ``"en"`` (default) or ``"es"``.
    :return: The written ``path`` as a :class:`str`.
    :raises ImportError: If reportlab, matplotlib or svglib is not installed.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import Spacer

        from ._layout import fiche_paragraph
    except ImportError as exc:
        raise ImportError(_REPORTLAB_HINT) from exc
    accent = colors.HexColor(_ACCENT_HEX)

    styles, title_style, basis_style, caption_style = document_styles(accent)
    title = t("Hearing threshold level prediction (age and noise)", language)
    basis = t(
        "Statistical prediction of the hearing threshold level associated with "
        "age and noise per ISO 1999:2013 (clause 6.1).",
        language,
    )

    header_pairs = _nipts_metadata_pairs(metadata, language)
    flow = opening_flow(
        title, basis, header_pairs, title_style=title_style, basis_style=basis_style
    )

    left_cell = [
        fiche_paragraph(t("Threshold level by frequency", language), caption_style),
        _htlan_table(result=result, verbose=verbose, language=language),
    ]
    left_width = 92.0 if verbose else 74.0
    plot_drawing = render_figure_drawing(
        result.plot,
        (174.0 - left_width) * mm,
        y_top=None,
        figsize=(5.4, 4.6),
        language=language,
    )
    flow.append(
        two_panel_body(
            left_cell,
            plot_drawing,
            left_width_mm=left_width,
            plot_width_mm=174.0 - left_width,
        )
    )
    flow.append(Spacer(1, 8))

    statement, extended = _htlan_statement(result, language)
    flow.append(result_box(statement, styles, accent, extended))
    if metadata is not None and metadata.requirement is not None:
        verdict = _htlan_verdict(result, metadata.requirement, language)
        if verdict is not None:
            text, passed = verdict
            flow.extend(
                verdict_flow(text=text, passed=passed, styles=styles, language=language)
            )

    is_handicap, value, _ = _representative(result.frequencies, result.threshold)
    flow.extend(
        _prediction_notes(
            language,
            l_ex=float(result.l_ex),
            years=float(result.exposure_duration_years),
            fractile=float(result.fractile),
            handicap_mean=is_handicap and math.isfinite(value),
            age_component=_age_component_notes(result),
        )
    )
    flow.extend(footer_flow(metadata, language, disclaimer=_POPULATION_DISCLAIMER))

    return build_document(path, flow, title)


def _age_component_notes(result: HTLANResult) -> list[str]:
    """What the fiche says of the age component ``H``, as English keys.

    The edition it is evaluated from, and what clause 4.1 of ISO 7029:2017 says
    of the listener's age: informative only above 70 years from 3000 Hz up, and
    past 80 years not covered. As in :func:`_outside_validated_domain`, the ages
    live with the calculation, which warns at call time.
    """
    from ..hearing.threshold import (
        _INFORMATIVE_FROM_HZ,
        _MAX_AGE,
        _MAX_SPECIFIED_AGE,
    )

    notes = [
        "The age component H (database A) is evaluated from "
        "ISO 7029:2017, the edition ISO 1999:2013 references "
        "undated (6.2.2); its values differ from the illustrative "
        "Table A.3 selection, which derives from an earlier "
        "ISO 7029 edition."
    ]
    if result.age > _MAX_AGE:
        notes.append(
            "The stated age is past the 80 years ISO 7029:2017 covers "
            "(clause 4.1); the age component H is an extrapolation of its "
            "formulae."
        )
    elif result.age > _MAX_SPECIFIED_AGE and np.any(
        result.frequencies >= _INFORMATIVE_FROM_HZ
    ):
        notes.append(
            "Above 70 years ISO 7029:2017 gives its values from 3000 Hz to "
            "8000 Hz for information only (clause 4.1); the age component H "
            "carries a high uncertainty there."
        )
    if np.any(np.isnan(result.htla)):
        notes.append(
            "A dash stands where the extrapolated age distribution gives no "
            "value: its spread has fallen to zero at that age and frequency."
        )
    return notes


def _outside_validated_domain(l_ex: float, years: float, fractile: float) -> bool:
    """Whether the exposure conditions leave the standard's validated domain.

    The bounds live with the calculation
    (:mod:`~phonometry.hearing.noise_induced_hearing_loss`, which also warns at
    call time); the fiche re-evaluates them so the caveat always accompanies an
    extrapolated print-out.
    """
    from ..hearing.noise_induced_hearing_loss import (
        _VALIDATED_FRACTILES,
        _VALIDATED_L_EX_MAX,
        _VALIDATED_YEARS,
    )

    return (
        l_ex > _VALIDATED_L_EX_MAX
        or not _VALIDATED_YEARS[0] <= years <= _VALIDATED_YEARS[1]
        or not _VALIDATED_FRACTILES[0] <= fractile <= _VALIDATED_FRACTILES[1]
    )


def _prediction_notes(
    language: Language = "en",
    *,
    l_ex: float,
    years: float,
    fractile: float,
    handicap_mean: bool,
    age_component: Sequence[str] = (),
) -> list[Any]:
    """The shared statistical-prediction notes of the ISO 1999 fiches.

    Always states the population-statistics character and ISO 1999's own
    reading of the percentage ``Q`` (6.3.2, Formulae (4)/(5): the fraction with
    worse hearing). ``handicap_mean`` adds the Scope NOTE 1 caveat that the
    2/3/4 kHz combination is the user's choice, ``age_component`` adds what
    :func:`_age_component_notes` says of the age-related threshold ``H``, and
    exposure conditions outside the standard's validated domain add an explicit
    extrapolation caveat.
    """
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    from ._layout import _MUTED_HEX, fiche_paragraph

    note_style = ParagraphStyle(
        "iso1999_notes",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor(_MUTED_HEX),
        spaceBefore=6,
    )
    notes: list[Any] = [
        fiche_paragraph(
            t(
                "These values are a statistical prediction for a noise-exposed "
                "population (ISO 1999:2013), not a clinical diagnosis or a "
                "measured audiogram of any individual.",
                language,
            ),
            note_style,
        ),
        fiche_paragraph(
            t(
                "Q is the percentage of the noise-exposed population predicted "
                "to show a larger (worse) value than the one stated, as "
                "ISO 1999:2013 defines it (6.3.2, Formulae (4) and (5)); "
                "Q = 10 % is the most-susceptible tenth.",
                language,
            ),
            note_style,
        ),
    ]
    notes.extend(
        fiche_paragraph(t(note, language), note_style) for note in age_component
    )
    if handicap_mean:
        notes.append(
            fiche_paragraph(
                t(
                    "ISO 1999:2013 does not specify frequencies or frequency "
                    "combinations for evaluating hearing disability (Scope, "
                    "NOTE 1); the 2/3/4 kHz average shown is a commonly used "
                    "descriptor whose choice is left to the user.",
                    language,
                ),
                note_style,
            )
        )
    if _outside_validated_domain(l_ex, years, fractile):
        notes.append(
            fiche_paragraph(
                t(
                    "The stated conditions lie outside the validated domain of "
                    "ISO 1999:2013 (exposure durations of 1 year to 40 years, "
                    "fractiles Q of 5 % to 95 %, exposure levels up to the "
                    "100 dB covered by Annex D); these values are an "
                    "extrapolation.",
                    language,
                ),
                note_style,
            )
        )
    return notes
