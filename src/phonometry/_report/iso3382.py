#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Room acoustic parameters fiche (reportlab renderer, ISO 3382-1/-2).

Renders a :class:`~phonometry.room.acoustics.RoomAcousticsResult` to a
one-page PDF laid out like a room-acoustics measurement report (a performance
space per ISO 3382-1:2009 or an ordinary room per ISO 3382-2:2008, both
evaluated by the integrated impulse-response method of ISO 3382-1:2009, 5.3.3):

* a title and the standard-basis line (measurement standard + the ISO 3382
  parts and the integrated impulse-response method);
* an optional metadata header block (room, volume, source/receiver positions,
  climate, laboratory ...), rendered only for the fields supplied on the
  :class:`ReportMetadata`;
* a full-width per-band parameter table (frequency rows against the
  reverberation times T20/T30/EDT, the non-linearity of the T20 and T30 fits
  when the result carries it, the energy parameters C50/C80/D50/Ts, and the
  decay range of each band when the result carries it, printed as at least
  the value where the record ends before the band is seen to meet its
  noise) above
  the result's own per-band decay-time plot (drawn by ``plot(ax=...)`` so the
  chart is native to the library). A decay time one of the result's validity
  flags rejects is printed with a footnote letter, and the footnotes under
  the table say why: the range of the band, a band too narrow to
  resolve the decay (ISO 3382-2:2008, 7.3), or a decay curve no straight
  line stands for (ISO 3382-1:2009, Clause 6). A footnote of its own names the
  empty-cell symbol of a decay time that could not be evaluated, another
  that of an energy parameter, another that of a reading the cuts of the time
  window deliver most of, and a last one says what a letter on the
  boxed result is;
* a boxed single-number result, the mid-frequency reverberation time T_mid
  (ISO 3382-1:2009, 9.1: the mean T30 of the 500 Hz and 1000 Hz octave
  bands, or of the six one-third-octave bands from 400 Hz to 1250 Hz, and
  labelled as such) with the mid-frequency EDT alongside. Each carries the
  footnote letters of the table values it rests on: a mean of values the
  table marks is not printed as if nothing had been said of them;
* an optional verdict row when a target reverberation time is supplied,
  compared with whichever descriptor the box carries (T_mid, or the single
  band's T30 that stands in for it, with its footnote letters; ISO 3382-1/-2
  are characterisation standards with no intrinsic pass/fail, so the row
  appears only when a requirement is given, and only when a reverberation
  time could be evaluated to compare against it);
* a measurement-basis strip that states how the band signals were obtained
  with the limit ISO 3382-2:2008, 7.3 sets for that technique, how the decay
  curves were evaluated (9.2 k) of that part asks the report to say whether
  by a "computed least-squares best fit" or a visual one) and where time
  zero is, in words that hold whether the start of the direct sound was
  found on the broadband response or given by the caller, which the result
  does not record; then a footer identity/disclaimer block.

Unlike the two-panel band fiches (:mod:`.iso717`, :mod:`.iso11654`) this uses a
stacked layout: the per-band table carries eight to eleven columns (frequency
and up to ten parameters), which need the full content width, and the decay-time
plot is a landscape bar chart. The quantity-independent skeleton lives in
:mod:`._layout`; this module only holds the ISO 3382 specifics. reportlab,
matplotlib and svglib are soft dependencies imported lazily (reportlab and
svglib ship in the ``phonometry[report]`` extra, matplotlib in
``phonometry[plot]``); each is guarded with an actionable :class:`ImportError`.
"""

from __future__ import annotations

import html
import math
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Literal, NamedTuple

import numpy as np

from .._internal.boundary import settled
from .._internal.validation import real_array, real_number, require_count
from ._i18n import format_number, t
from ._layout import (
    _ACCENT_HEX,
    _LIGHT_HEX,
    _REPORTLAB_HINT,
    build_first_that_fits,
    display_round,
    document_styles,
    escaped_pairs,
    fmt_meta,
    footer_flow,
    measurement_basis_style,
    opening_flow,
    render_figure_drawing,
    result_box,
    verdict_flow,
)

if TYPE_CHECKING:
    import os
    from collections.abc import Callable, Iterable, Mapping

    from matplotlib.axes import Axes
    from numpy.typing import NDArray
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Table

    from .._i18n import Language
    from ..room.acoustics import RoomAcousticsResult
    from .metadata import ReportMetadata

#: Band centres whose T30 mean is the mid-frequency reverberation-time
#: descriptor T_mid quoted for rooms: the 500 Hz and 1000 Hz bands at the
#: analysed fraction (octaves, or the two one-third-octave bands, labelled
#: accordingly by the statement).
_TMID_BANDS = (500.0, 1000.0)

#: The other route ISO 3382-1:2009, 9.1 prints to a single-number
#: reverberation time: "averages over the six one-third-octave bands from
#: 400 Hz to 1 250 Hz". The clause prints these two routes and no third, so
#: a one-third-octave analysis takes this one rather than a mean of the two
#: one-third-octave bands that happen to be called 500 Hz and 1 kHz, which
#: is a sixth of the band the octave route averages.
_TMID_THIRD_OCTAVE_BANDS = (400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0)

#: Tolerance (Hz, relative) for matching a band centre to a nominal frequency.
_BAND_MATCH_REL = 0.06

#: Fewest band centres from which adjacent-centre ratios can classify the band
#: set as octave vs one-third octave (the same pair guard
#: ``_internal.bands._infer_band_fraction`` applies); below it the caption
#: falls back to "Single-band parameters".
_MIN_BANDS_TO_INFER_FRACTION = 2

#: Largest per-band row count still laid out with the roomier octave spacing
#: (an octave range has at most 6 rows, a one-third-octave range up to 18);
#: above it the table and plot switch to the compact layout so table plus
#: plot fit one A4 page.
_MAX_ROOMY_ROWS = 8

#: Height of the landscape decay-time figure, in inches of a 9.2 in wide
#: figure: of the roomy layout up to six rows, what it gives up for each row
#: past six (a row of the roomy table is 6 mm of the page), and of the
#: compact layout.
_ROOMY_FIGURE_HEIGHT = 3.0
_ROOMY_FIGURE_STEP = 0.3
_ROOMY_FULL_FIGURE_ROWS = 6
_COMPACT_FIGURE_HEIGHT = 1.75

#: The lower heights the compact figure takes where its footnotes leave no room
#: for the other, down to one whose bars can still be told. The roomy figure gives
#: up a row of the table at a time, and is never lower than the compact one.
_COMPACT_LOW_FIGURE_HEIGHTS = (1.6, 1.42)

#: Size of the band names of a figure lower than the usual one, in points of a
#: figure 9.2 in wide: written level, as they are there, those of 27 one-third
#: octaves do not touch, and they leave the panel twice the height tilted ones do.
_LEVEL_LABEL_SIZE = 8

#: The one-third-octave bandwidth fraction as returned by
#: ``_internal.bands._infer_band_fraction`` (3 bands per octave, vs 1 for
#: octaves).
_THIRD_OCTAVE_FRACTION = 3

#: Footnote letter of a decay time whose band has too short a range
#: for it, of one whose band is too narrow to resolve it (ISO 3382-2:2008,
#: 7.3), and of one whose decay curve is too far from a straight line
#: (ISO 3382-1:2009, Clause 6): the three reasons a validity flag of the result
#: rejects a value that could be evaluated. The third holds the times of a band
#: that no decay has together: an EDT over three times its T20, and a T20 and a
#: T30 where the first is over 1.25 times the second.
_RANGE_MARK = "a"
_RESOLUTION_MARK = "b"
_STRAIGHT_MARK = "c"

#: The empty-cell symbol of the table: a parameter that could not be evaluated.
_NOT_EVALUATED = "—"

#: The field of the result with what the cuts of the window deliver of each
#: reading that rests on them.
_CUT_SHARES: Mapping[str, str] = MappingProxyType(
    {
        "edt": "edt_cut_share",
        "c50": "c50_cut_share",
        "c80": "c80_cut_share",
        "d50": "c50_cut_share",
        "ts": "ts_cut_share",
    }
)


def _cell(
    value: float, decimals: int, language: Language, *, scale: float = 1.0
) -> str:
    """Format one table value, or an em dash when it is not finite.

    A non-finite parameter (evaluation range unreachable, or reaching below the
    trusted part of the decay curve) is shown as ``"—"``, the accredited
    empty-cell symbol, rather than a spurious number.
    """
    v = real_number(value, "value") * scale
    if not math.isfinite(v):
        return _NOT_EVALUATED
    return format_number(v, language, decimals=decimals)


def _validity_marks(result: RoomAcousticsResult) -> dict[str, list[str]]:
    """Per band, the footnote letters of EDT, T20 and T30: why a flag rejects it.

    A decay time that could be evaluated is rejected by its flag for one of
    three reasons, one or more: the range of the band is too short for it
    (``"a"``), the band is too narrow to resolve the decay (``"b"``;
    ISO 3382-2:2008, 7.3), or its decay curve is too far from a straight
    line (``"c"``; ISO 3382-1:2009, Clause 6), by the line itself or because
    another time of its band says so: EDT its T20, and T20 and T30 each other.
    The flag of the result answers for the three at once, and the result gives
    them apart as its flags read them, so no threshold is written here a second
    time.

    A value that is NaN carries no letter: its cell holds the empty-cell
    symbol, and a footnote of the table says what that means.

    :param result: The result the fiche prints.
    :return: The letters of each band, keyed ``"edt"``, ``"t20"`` and
        ``"t30"``; an empty text where the flag holds or the value is NaN.
    """
    n = np.asarray(result.t30, dtype=np.float64).size
    marks: dict[str, list[str]] = {}
    names: tuple[Literal["edt", "t20", "t30"], ...] = ("edt", "t20", "t30")
    for name in names:
        finite = np.isfinite(np.asarray(getattr(result, name), dtype=np.float64))
        ranged, resolved, straight = result._judged(name)
        if name != "edt":
            straight = straight & ~result._steepened()
        marks[name] = [
            ", ".join(
                letter
                for letter, holds in (
                    (_RANGE_MARK, ranged[i]),
                    (_RESOLUTION_MARK, resolved[i]),
                    (_STRAIGHT_MARK, straight[i]),
                )
                if finite[i] and not holds
            )
            for i in range(n)
        ]
    return marks


#: The sign, as reportlab markup, of a decay range that is a minimum.
_AT_LEAST = "&#8805;"


def _range_cells(result: RoomAcousticsResult) -> list[str]:
    """The decay range of each band, in whole decibels, as reportlab markup.

    Rounded down, so that a band short of the level asked is not printed at
    it, and with :data:`_AT_LEAST` before it where the record ends before the
    band meets its noise, which then lies at least that far under the start of
    its decay curve. The empty-cell symbol where the band has no range.
    """
    values = np.asarray(result.decay_range, dtype=np.float64)
    minimum = (
        np.zeros(values.shape, dtype=np.bool_)
        if result.decay_range_is_lower_bound is None
        else result.decay_range_is_lower_bound
    )
    return [
        (f"{_AT_LEAST} " if least else "") + f"{math.floor(settled(value)):d}"
        if math.isfinite(value)
        else _NOT_EVALUATED
        for value, least in zip(values.tolist(), minimum.tolist(), strict=True)
    ]


def _prints_range(result: RoomAcousticsResult) -> bool:
    """Whether the fiche has a column of the decay range: some band has one."""
    return result.decay_range is not None and bool(
        np.any(np.isfinite(result.decay_range))
    )


def _letters(cells: Iterable[str]) -> list[str]:
    """The footnote letters a set of table values carries, each once, in order."""
    return sorted(
        {letter.strip() for cell in cells for letter in cell.split(",")} - {""}
    )


def _raised(mark: str) -> str:
    """Footnote letters as reportlab markup, raised; nothing for no letter."""
    return f"<super>{mark}</super>" if mark else ""


def _marked(text: str, mark: str, style: ParagraphStyle) -> str | Paragraph:
    """A table value with its footnote letters raised after it, if it has any."""
    if not mark:
        return text
    from ._layout import fiche_paragraph

    return fiche_paragraph(text + _raised(mark), style)


def _fraction_label(frequency: NDArray[np.float64] | None, language: Language) -> str:
    """Return the caption describing the analysis band set.

    Only a ``frequency is None`` result is a broadband analysis; a result that
    carries a single band is a single octave or one-third-octave band (from a
    narrow ``limits`` selection), so it is labelled as a single band rather than
    broadband. Two or more bands are classified octave vs one-third-octave by
    their centre ratios.
    """
    if frequency is None:
        return t("Broadband analysis", language)
    if frequency.size < _MIN_BANDS_TO_INFER_FRACTION:
        return t("Single-band parameters", language)
    from .._internal.bands import _infer_band_fraction

    if _infer_band_fraction(frequency) == 1:
        return t("Octave-band parameters", language)
    return t("One-third-octave-band parameters", language)


def _band_label(exact_freq: float, fraction: int) -> str:
    """The nominal band label of an exact mid-band frequency (e.g. ``125``).

    ISO 3382-1/-2 report parameters by their nominal octave/one-third-octave
    mid-band frequencies (IEC 61260), not the exact base-ten centre, so the
    table is labelled with the nominal frequency (125, not 125.89...).
    """
    from .._internal.bands import _nominal_freq_for_band

    nominal = _nominal_freq_for_band(exact_freq, real_number(fraction, "fraction"))
    return f"{nominal:g}"


def _metadata_pairs(
    metadata: ReportMetadata, language: Language = "en"
) -> list[tuple[str, str]]:
    """Build the ordered (label, value) pairs of the room-acoustics header grid.

    Only fields that are set are returned, so empty rows never appear. A room
    is a single enclosure, so the single ``room_volume`` and the source/receiver
    position counts are used rather than the source/receiving transmission pair.
    """

    def num(value: float | None) -> str | None:
        # Round-trip formatting: the header grid reprints client-supplied
        # values and must not silently reduce them (a 2830 m^3 hall volume).
        return fmt_meta(value, language) if value is not None else None

    def count(value: int | None) -> str | None:
        return (
            str(require_count(value, "value", at_least=None))
            if value is not None
            else None
        )

    specs: list[tuple[str, str | None]] = [
        (t("Client", language), metadata.client),
        (t("Room", language), metadata.test_room),
        (t("Description", language), metadata.specimen),
        (t("Room volume V [m<super>3</super>]", language), num(metadata.room_volume)),
        (t("Floor area S [m<super>2</super>]", language), num(metadata.area)),
        (t("Source positions", language), count(metadata.n_source_positions)),
        (t("Microphone positions", language), count(metadata.n_receiver_positions)),
        (t("Instrumentation", language), metadata.instrumentation),
        (t("Temperature [&#176;C]", language), num(metadata.temperature_c)),
        (t("Relative humidity [%]", language), num(metadata.relative_humidity_percent)),
        (t("Ambient pressure [kPa]", language), num(metadata.static_pressure_kpa)),
        (t("Date of test", language), metadata.test_date),
    ]
    return escaped_pairs(specs)


def _parameter_table(
    result: RoomAcousticsResult,
    marks: dict[str, list[str]],
    language: Language = "en",
) -> Table:
    """Build the full-width per-band parameter table.

    Rows are the analysis bands (or a single ``Broadband`` row); the columns are
    the reverberation times T20/T30/EDT (s), the clarity indices C50/C80 (dB),
    the definition D50 and the centre time Ts (ms), per ISO 3382-1:2009 Annex A.
    A result that carries the non-linearity of its fits (ISO 3382-2:2008,
    Equation (B.3)) gets a column of it, in permille, after T20 and after T30,
    and one with a band that has a decay range a last column of it, in dB
    (:func:`_range_cells`).
    A non-finite value is rendered as an em dash, and a decay time its flag
    rejects carries the footnote letters of ``marks``. Called only after
    :func:`render_iso3382_report` has imported reportlab.

    :param result: The result the fiche prints.
    :param marks: The footnote letters of each decay time
        (:func:`_validity_marks`).
    :param language: Fiche language.
    """
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Table, TableStyle

    from ._layout import fiche_paragraph

    accent = colors.HexColor(_ACCENT_HEX)
    light = colors.HexColor(_LIGHT_HEX)
    thin = colors.HexColor("#c9d4e0")
    styles = getSampleStyleSheet()
    head_style = ParagraphStyle(
        "iso3382_thead",
        parent=styles["Normal"],
        fontSize=7.4,
        textColor=colors.white,
        alignment=1,
        leading=8.6,
    )

    freq = result.frequencies
    t20 = np.asarray(result.t20, dtype=np.float64)
    t30 = np.asarray(result.t30, dtype=np.float64)
    edt = np.asarray(result.edt, dtype=np.float64)
    c50 = np.asarray(result.c50, dtype=np.float64)
    c80 = np.asarray(result.c80, dtype=np.float64)
    d50 = np.asarray(result.d50, dtype=np.float64)
    ts = np.asarray(result.ts, dtype=np.float64)
    n = t30.size

    from .._internal.bands import _infer_band_fraction

    fraction = _infer_band_fraction(freq) if freq is not None else 1
    if freq is None:
        labels = [t("Broadband", language)] * n
    else:
        labels = [_band_label(f, fraction) for f in np.asarray(freq, dtype=np.float64)]

    # A one-third-octave range carries up to 18 rows; tighten the padding and
    # cell font so the stacked table plus the landscape plot still fit one A4
    # page (an octave range has at most 6 rows and uses the roomier spacing).
    compact = n > _MAX_ROOMY_ROWS
    pad = 0.5 if compact else 2.2
    body_font = 6.8 if compact else 8.0
    leading = 9.0 if compact else 12.0
    # A value with a footnote letter is a paragraph, which sets its own type:
    # the size, the leading and the centring the plain cells of the table get.
    marked_style = ParagraphStyle(
        "iso3382_marked",
        parent=styles["Normal"],
        fontSize=body_font,
        leading=leading,
        alignment=1,
    )

    xi_t20 = result.nonlinearity_t20
    xi_t30 = result.nonlinearity_t30
    columns: list[tuple[str, float, list[Any]]] = [
        (t("f [Hz]", language), 24.0, labels),
        (
            "T<sub>20</sub> [s]",
            20.0,
            [
                _marked(_cell(t20[i], 2, language), marks["t20"][i], marked_style)
                for i in range(n)
            ],
        ),
    ]
    if xi_t20 is not None:
        columns.append(
            (
                "&#958;<sub>20</sub> [&#8240;]",
                18.0,
                [_cell(v, 1, language) for v in np.asarray(xi_t20, dtype=np.float64)],
            )
        )
    columns.append(
        (
            "T<sub>30</sub> [s]",
            20.0,
            [
                _marked(_cell(t30[i], 2, language), marks["t30"][i], marked_style)
                for i in range(n)
            ],
        )
    )
    if xi_t30 is not None:
        columns.append(
            (
                "&#958;<sub>30</sub> [&#8240;]",
                18.0,
                [_cell(v, 1, language) for v in np.asarray(xi_t30, dtype=np.float64)],
            )
        )
    columns.extend(
        (
            (
                "EDT [s]",
                20.0,
                [
                    _marked(_cell(edt[i], 2, language), marks["edt"][i], marked_style)
                    for i in range(n)
                ],
            ),
            ("C<sub>50</sub> [dB]", 22.0, [_cell(v, 1, language) for v in c50]),
            ("C<sub>80</sub> [dB]", 22.0, [_cell(v, 1, language) for v in c80]),
            ("D<sub>50</sub>", 20.0, [_cell(v, 2, language) for v in d50]),
            (
                "T<sub>S</sub> [ms]",
                26.0,
                [_cell(v, 0, language, scale=1000.0) for v in ts],
            ),
        )
    )
    if _prints_range(result):
        columns.append(
            (
                "R [dB]",
                20.0,
                [
                    # The sign is no character of the plain cells' font.
                    fiche_paragraph(cell, marked_style)
                    if cell.startswith(_AT_LEAST)
                    else cell
                    for cell in _range_cells(result)
                ],
            )
        )
    rows: list[list[Any]] = [
        [fiche_paragraph(title, head_style) for title, _, _ in columns]
    ]
    rows.extend([cells[i] for _, _, cells in columns] for i in range(n))
    # The columns share the 174 mm of the content width in the proportions of
    # the eight-column table, whatever their number.
    scale = 174.0 / sum(width for _, width, _ in columns)
    col_widths = [width * scale * mm for _, width, _ in columns]
    style_cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), accent),
        ("FONTSIZE", (0, 1), (-1, -1), body_font),
        ("LEADING", (0, 1), (-1, -1), leading),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light]),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, accent),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ("BOX", (0, 0), (-1, -1), 0.5, accent),
    ]
    # A one-third-octave set groups by octave (a thin rule after every triplet),
    # exactly as accredited room-acoustics tables print it; an octave set or a
    # broadband single row has no one-third-octave triplets to group, so the
    # grouping rule is gated on the band structure actually being one-third
    # octave rather than merely on the row count.
    if freq is not None and fraction == _THIRD_OCTAVE_FRACTION:
        style_cmds.extend(
            ("LINEBELOW", (0, triplet_end), (-1, triplet_end), 0.4, thin)
            for triplet_end in range(3, n, 3)
        )
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle(style_cmds))
    return table


def _table_notes(
    result: RoomAcousticsResult,
    marks: dict[str, list[str]],
    language: Language = "en",
) -> list[str]:
    """The footnotes of the parameter table, each only when the table needs it.

    One per footnote letter the table carries, saying why the flag of the
    result rejects the values it marks, and up to four for the empty-cell
    symbol, which stands in the columns for four reasons: a decay time, with
    the non-linearity of its fit, has no value where no line could be fitted
    over its range; an energy parameter has none where one of the two energies
    it compares is not above the noise of the band; neither they nor an EDT
    have one where the cuts of the time window deliver most of what the band
    holds; and a band has no decay range where its curve carries no tail that
    is its noise. Each names the columns it speaks of, so that none is read as
    the reason of
    a dash in another group. A last one says what a letter on the boxed
    result is, when the result rests on values the table marks.

    :param result: The result the fiche prints.
    :param marks: The footnote letters of each decay time
        (:func:`_validity_marks`).
    :param language: Fiche language.
    :return: The footnotes, as reportlab markup.
    """
    letters = _letters(cell for series in marks.values() for cell in series)
    notes: list[str] = []
    if _RANGE_MARK in letters:
        notes.append(f"{_raised(_RANGE_MARK)} {_range_reason(result, marks, language)}")
    if _RESOLUTION_MARK in letters:
        notes.append(
            f"{_raised(_RESOLUTION_MARK)} "
            + t(
                "Band too narrow to resolve the decay: B T is not above 4 "
                "(ISO 3382-2:2008, 7.3 NOTE) or, for EDT, B times six times "
                "the time of its first 10 dB is not above 16."
                if result.decay_filtering == "time_reversed"
                else "Band too narrow to resolve the decay: B T is not above "
                "16 (ISO 3382-2:2008, 7.3), with six times the time of its "
                "first 10 dB as the T of EDT.",
                language,
            )
        )
    if _STRAIGHT_MARK in letters:
        notes.append(
            f"{_raised(_STRAIGHT_MARK)} "
            + t(
                "Decay curve too far from a straight line (ISO 3382-1:2009, "
                "Clause 6), by levels of this library: non-linearity "
                "(ISO 3382-2:2008, B.2) over 300 &#8240;, for EDT only over "
                "twice the T20 of its band; EDT over three times T20; or T20 "
                "over 1.25 times T30, beyond their scatter.",
                language,
            )
        )
    fits = [result.nonlinearity_t20, result.nonlinearity_t30]
    printed_fits = [values for values in fits if values is not None]
    if _any_unread(result, "edt") or _any_not_finite(
        result.t20, result.t30, *printed_fits
    ):
        notes.append(
            f"{_NOT_EVALUATED} "
            + t(
                "EDT, T20 or T30 (with the &#958; of its fit) not evaluated: "
                "the range reaches within 10 dB of the compensated tail, or "
                "the band does not decay that far."
                if printed_fits
                else "EDT, T20 or T30 not evaluated: the range reaches within "
                "10 dB of the compensated tail, or the band does not decay "
                "that far.",
                language,
            )
        )
    if any(np.any(_withheld_for_cuts(result, name)) for name in _CUT_SHARES):
        notes.append(
            f"{_NOT_EVALUATED} "
            + t(
                "EDT, C50, C80, D50 or TS not evaluated: the band holds too little "
                "beside the rest of the response, and the cuts of the time window "
                "deliver most of what would be read (ISO 3382-1:2009, A.3.4).",
                language,
            )
        )
    if _any_unread(result, "c50", "c80", "d50", "ts"):
        notes.append(
            f"{_NOT_EVALUATED} "
            + t(
                "C50, C80, D50 or TS not evaluated: the band holds no energy "
                "above its noise on one side of the time limit.",
                language,
            )
        )
    notes.extend(_range_notes(result, language))
    fraction = _band_fraction(result.frequencies)
    if any(
        _descriptor_mark(
            _reverberation_descriptor(
                result, np.asarray(getattr(result, name), dtype=np.float64), fraction
            ),
            marks[name],
        )
        for name in ("t30", "edt")
    ):
        notes.append(
            t(
                "A letter on the result below is that of the band values it rests on.",
                language,
            )
        )
    return notes


def _range_notes(result: RoomAcousticsResult, language: Language) -> list[str]:
    """The footnotes of the decay-range column: its empty cells and its sign."""
    if not _prints_range(result):
        return []
    cells = _range_cells(result)
    notes: list[str] = []
    if _NOT_EVALUATED in cells:
        notes.append(
            f"{_NOT_EVALUATED} "
            + t(
                "R not given: no compensated tail that is the noise of the band; "
                "T20, T30 and an EDT with no range of its own read its dynamic "
                "range.",
                language,
            )
        )
    if any(cell.startswith(_AT_LEAST) for cell in cells):
        notes.append(
            f"{_AT_LEAST} "
            + t(
                "at least: the record ends before the band is seen to meet its noise.",
                language,
            )
        )
    return notes


def _range_reason(
    result: RoomAcousticsResult,
    marks: dict[str, list[str]],
    language: Language = "en",
) -> str:
    """What the range letter says: which range fell short, of the two it can be.

    A band is judged on its decay range, or on its dynamic range where it has
    none, so the footnote says of each kind the table marks which levels it
    was held to. EDT is judged on the range of its own curve, which can lie on
    the other side of a level than the one of the column.
    """
    kinds: set[bool] = set()
    for name, ranges in (
        ("edt", result.early_decay_range),
        ("t20", result.decay_range),
        ("t30", result.decay_range),
    ):
        for index, cell in enumerate(marks[name]):
            if _RANGE_MARK in _letters([cell]):
                kinds.add(ranges is not None and bool(np.isfinite(ranges[index])))
    if kinds == {True, False}:
        return t(
            "R (for EDT, that of its own curve) under 35 dB (EDT, T20) or 45 dB "
            "(T30), more at low B T (ISO 3382-1:2009, 5.3.2), or, in a band "
            "with no R, a dynamic range under 35 dB, 46 dB or 54 dB.",
            language,
        )
    if True in kinds:
        return t(
            "R (for EDT, that of its own curve) under 35 dB (EDT, T20) or 45 dB "
            "(T30), more at low B T (ISO 3382-1:2009, 5.3.2).",
            language,
        )
    return t(
        "Dynamic range of the band under the 46 dB asked of T20, the 54 dB of "
        "T30 or the 35 dB of EDT.",
        language,
    )


def _withheld_for_cuts(result: RoomAcousticsResult, name: str) -> NDArray[np.bool_]:
    """Per band, whether a reading is empty for what the cuts of its window deliver.

    :param result: The result the fiche prints.
    :param name: The field of the reading: EDT, an energy parameter or the
        centre time.
    """
    from ..room._window_cuts import MAX_CUT_SHARE

    values = np.asarray(getattr(result, name), dtype=np.float64)
    share = getattr(result, _CUT_SHARES[name])
    if share is None:
        return np.zeros(values.shape, dtype=np.bool_)
    return np.asarray(
        ~np.isfinite(values) & (settled(share) > MAX_CUT_SHARE), dtype=np.bool_
    )


def _any_unread(result: RoomAcousticsResult, *names: str) -> bool:
    """Whether a reading is empty in some band for another reason than the cuts."""
    return any(
        bool(
            np.any(
                ~np.isfinite(np.asarray(getattr(result, name), dtype=np.float64))
                & ~_withheld_for_cuts(result, name)
            )
        )
        for name in names
    )


def _any_not_finite(*columns: NDArray[np.float64]) -> bool:
    """Whether any value of the given table columns is NaN or infinite."""
    return not all(np.all(np.isfinite(values)) for values in columns)


def _basis_strip(result: RoomAcousticsResult, language: Language = "en") -> str:
    """The measurement-basis strip under the result, in the fiche language.

    It says how the band signals were obtained, with the limit
    ISO 3382-2:2008, 7.3 sets on the product of bandwidth and reverberation
    time for that technique (for a result that records the width of its
    bands), and how the decay curves were evaluated: 9.2 k)
    of that part asks the report for the "method used for evaluation of the
    decay curves, either computed least-squares best fit or a visual best
    fit". Then where time zero is (ISO 3382-1:2009, A.3.4) and how the energy
    parameters are read. Time zero is said to be the start of the direct
    sound, one instant for every band: that holds whether the analysis found
    it on the broadband response or the caller gave it (``onset_time_s``),
    and the result does not record which, so the strip does not say.

    :param result: The result the fiche prints.
    :param language: Fiche language.
    :return: The strip, as reportlab markup.
    """
    banded = result.frequencies is not None
    sentences: list[str] = []
    # The technique is stated for a result that records its bands' widths: one
    # built without them is not judged on B T, and says nothing of how its
    # bands were filtered.
    if banded and result.bandwidth is not None:
        sentences.append(
            t(
                "Band signals by the time-reversal technique (ISO 3382-1:2009, "
                "4.2.2.3), reliable for B T > 4 (ISO 3382-2:2008, 7.3 NOTE)."
                if result.decay_filtering == "time_reversed"
                else "Band signals by traditional forward analysis, reliable "
                "for B T > 16 (ISO 3382-2:2008, 7.3).",
                language,
            )
        )
    sentences.append(
        t(
            "Decay curves by Schroeder backward integration with noise "
            "truncation and tail compensation (ISO 3382-1:2009, 5.3.3), less "
            "the noise power before the truncation point; T20 over -5 to "
            "-25 dB, T30 over -5 to -35 dB, EDT over 0 to "
            "-10 dB, each by a computed least-squares best fit extrapolated "
            "to 60 dB (ISO 3382-2:2008, Clause 6; ISO 3382-1:2009, A.2.2).",
            language,
        )
    )
    if result.nonlinearity_t20 is not None or result.nonlinearity_t30 is not None:
        sentences.append(
            t(
                "&#958; = 1000 (1 &#8722; r<super>2</super>) of each fit, in "
                "&#8240;; above 10 &#8240; the decay curve is far from a "
                "straight line (ISO 3382-2:2008, B.2).",
                language,
            )
        )
    if _prints_range(result):
        sentences.append(
            t(
                "R is the level the decay curve of T20 and T30 starts at over "
                "the background noise; EDT is judged on that of its own curve.",
                language,
            )
        )
    sentences.extend(
        (
            t(
                "t = 0 is the start of the direct sound, the same instant "
                "for every band; EDT, C50/C80 and D50 are windowed before "
                "filtering (ISO 3382-1:2009, A.3.4, A.3.5), and TS holds no "
                "filter delay."
                if banded
                else "t = 0 is the start of the direct sound (ISO 3382-1:2009, "
                "A.3.4); the response is analysed without band filters.",
                language,
            ),
            t(
                "C50/C80, D50 and TS follow ISO 3382-1:2009 Equations (A.10), "
                "(A.11) and (A.13). The just-noticeable differences "
                "(Table A.1) are 5 % for EDT/T, 1 dB for C80, 0.05 for D50 "
                "and 10 ms for TS.",
                language,
            ),
        )
    )
    return " ".join(sentences)


def _small_print_style(*, small: bool, space_before: float) -> ParagraphStyle:
    """The style of the footnotes of the table and of the measurement-basis strip.

    The muted small type every stacked fiche closes with, or the same a size
    down: for the footnotes of the table, and for the strip under a
    one-third-octave table, which leaves the page little room. Called only
    after the renderer has imported reportlab.

    :param small: Whether to set the text a size down.
    :param space_before: Space above the paragraph, in points.
    """
    from reportlab.lib.styles import ParagraphStyle

    base = measurement_basis_style()
    if not small:
        return ParagraphStyle(
            "iso3382_small_print", parent=base, spaceBefore=space_before
        )
    return ParagraphStyle(
        "iso3382_small_print_down",
        parent=base,
        fontSize=6.8,
        leading=8.4,
        spaceBefore=space_before,
    )


def _band_row(frequency: NDArray[np.float64], target: float) -> int | None:
    """The row of the table whose band is closest to ``target`` Hz.

    Used to find the 500 Hz and 1000 Hz bands of the mid-frequency
    descriptor; ``None`` when there is no band within tolerance.
    """
    freq = real_array(frequency, "frequency")
    idx = int(np.argmin(np.abs(freq - target)))
    if abs(freq[idx] - target) > _BAND_MATCH_REL * target:
        return None
    return idx


def _band_fraction(frequency: NDArray[np.float64] | None) -> int:
    """The band fraction of a result: octave (1) or one-third octave (3).

    Uses the shared :func:`.._infer_band_fraction` classifier so the boxed
    descriptor is labelled with exactly the band structure the table and plot
    use; a broadband result defaults to octave (the label is unused then).
    """
    if frequency is None:
        return 1
    from .._internal.bands import _infer_band_fraction

    return _infer_band_fraction(real_array(frequency, "frequency"))


class _Descriptor(NamedTuple):
    """The boxed single-number descriptor of a decay time.

    :ivar value: The descriptor, in seconds; NaN when no band has a value.
    :ivar is_mid: Whether it is the mid-frequency mean of ISO 3382-1:2009, 9.1.
    :ivar band: The exact centre of the single band that stands in for the
        mean, in Hz; NaN for the mean and for a broadband result.
    :ivar rows: The rows of the table whose values it is the mean of, or the
        one row it is read from.
    """

    value: float
    is_mid: bool
    band: float
    rows: tuple[int, ...]


def _reverberation_descriptor(
    result: RoomAcousticsResult, values: NDArray[np.float64], fraction: int
) -> _Descriptor:
    """The boxed reverberation descriptor, with the rows it rests on.

    ISO 3382-1:2009, 9.1 prints two routes to a single-number reverberation
    time and no third: the mean of the 500 Hz and 1 kHz **octave** bands, or
    "averages over the six one-third-octave bands from 400 Hz to 1 250 Hz".
    The descriptor takes whichever route the analysis bandwidth calls for,
    and ``is_mid`` is True when it could (``band`` is NaN).

    For a broadband result (``frequency is None``) or a band range that does
    not span the whole route, the descriptor is the first finite value with
    ``is_mid`` False and ``band`` its exact band centre (NaN for broadband),
    so the fiche never makes a false mid-frequency claim about a value that
    was not averaged over those bands and always names the band the fallback
    value came from.
    """
    freq = result.frequencies
    arr = real_array(values, "values")
    if freq is not None:
        wanted = (
            _TMID_THIRD_OCTAVE_BANDS
            if fraction == _THIRD_OCTAVE_FRACTION
            else _TMID_BANDS
        )
        rows = [_band_row(freq, band) for band in wanted]
        found = tuple(row for row in rows if row is not None)
        if len(found) == len(wanted) and all(math.isfinite(arr[row]) for row in found):
            mean = float(np.mean([arr[row] for row in found]))
            return _Descriptor(mean, is_mid=True, band=float("nan"), rows=found)
    finite = np.flatnonzero(np.isfinite(arr))
    if not finite.size:
        return _Descriptor(float("nan"), is_mid=False, band=float("nan"), rows=())
    idx = int(finite[0])
    band = (
        float(np.asarray(freq, dtype=np.float64)[idx])
        if freq is not None
        else float("nan")
    )
    return _Descriptor(float(arr[idx]), is_mid=False, band=band, rows=(idx,))


def _descriptor_mark(descriptor: _Descriptor, series: list[str]) -> str:
    """The footnote letters of the table values a descriptor rests on.

    A mean of values the table marks, or the one marked value that stands in
    for it, is no more reliable than they are, so it carries their letters.

    :param descriptor: The descriptor.
    :param series: The letters of that decay time, per row of the table
        (:func:`_validity_marks`).
    :return: The letters, each once, as the table writes them.
    """
    return ", ".join(_letters(series[row] for row in descriptor.rows))


def _statement(
    result: RoomAcousticsResult,
    marks: dict[str, list[str]],
    language: Language = "en",
) -> tuple[str, list[str]]:
    """The boxed reverberation-time descriptor and its extended EDT term.

    A band result spanning the mid-frequency bands boxes the mid-frequency
    T_mid, labelled "500-1000 Hz" for an octave analysis; a one-third-octave
    analysis boxes a plain T_mid and adds an extended note naming the six
    bands from 400 Hz to 1250 Hz it averages, since the long label does not
    fit the box. A broadband result boxes the plain T30; a band range without
    every mid band boxes the first finite T30 band, named explicitly. The
    EDT term picks its "EDT_mid" vs "EDT" form from EDT's own band coverage,
    which can differ from T30's when a mid band's EDT is not evaluable.

    Each of the two carries the footnote letters of the table values it
    rests on (:func:`_descriptor_mark`); the footnotes of the table then say
    what a letter on the result is (:func:`_table_notes`).

    :param result: The result the fiche prints.
    :param marks: The footnote letters of each decay time
        (:func:`_validity_marks`).
    :param language: Fiche language.
    :return: The boxed statement and the extended terms beside it.
    """
    fraction = _band_fraction(result.frequencies)
    t30 = _reverberation_descriptor(
        result, np.asarray(result.t30, dtype=np.float64), fraction
    )
    edt = _reverberation_descriptor(
        result, np.asarray(result.edt, dtype=np.float64), fraction
    )
    t_mark = _descriptor_mark(t30, marks["t30"])
    edt_mark = _descriptor_mark(edt, marks["edt"])
    if t30.is_mid and fraction == 1:
        statement = t(
            "T<sub>mid</sub> (500-1000 Hz) = <b>{value} s</b>", language
        ).format(value=_cell(t30.value, 2, language))
    elif t30.is_mid:
        # One-third-octave data: 9.1's other route, the six bands from
        # 400 Hz to 1 250 Hz, so the octave "500-1000 Hz" label would be
        # false; the extended note names the range (the long label does not
        # fit the boxed statement).
        statement = t("T<sub>mid</sub> = <b>{value} s</b>", language).format(
            value=_cell(t30.value, 2, language)
        )
    elif math.isfinite(t30.band):
        statement = t("T<sub>30</sub> ({band} Hz) = <b>{value} s</b>", language).format(
            band=_band_label(t30.band, fraction),
            value=_cell(t30.value, 2, language),
        )
    else:
        statement = t("T<sub>30</sub> = <b>{value} s</b>", language).format(
            value=_cell(t30.value, 2, language)
        )
    statement += _raised(t_mark)
    extended: list[str] = []
    if (t30.is_mid or edt.is_mid) and fraction == _THIRD_OCTAVE_FRACTION:
        extended.append(
            t(
                "Mid-frequency mean over the six one-third-octave bands "
                "from 400 Hz to 1250 Hz.",
                language,
            )
        )
    if math.isfinite(edt.value):
        value = format_number(edt.value, language, decimals=2)
        if edt.is_mid:
            term = t("EDT<sub>mid</sub> = {value} s", language).format(value=value)
        elif math.isfinite(edt.band):
            term = t("EDT ({band} Hz) = {value} s", language).format(
                band=_band_label(edt.band, fraction), value=value
            )
        else:
            term = t("EDT = {value} s", language).format(value=value)
        extended.append(term + _raised(edt_mark))
    return statement, extended


def _verdict(
    result: RoomAcousticsResult,
    requirement: float,
    marks: dict[str, list[str]],
    language: Language = "en",
) -> tuple[str, bool] | None:
    """Verdict text and PASS flag for a supplied target reverberation time.

    The requirement is read as the maximum acceptable reverberation time (the
    common form of a room-acoustics target, e.g. a classroom or open-plan upper
    limit): the room passes when its measured descriptor is at or below it.

    Which descriptor that is comes from :func:`_reverberation_descriptor`, the
    same choice the boxed statement makes, and it is the mid-frequency mean
    only when the measurement supports one. T_mid, the mean of the 500 Hz and
    1000 Hz band T30, is compared when the result carries frequency bands, both
    those centres are present, and their T30 are both finite; only then does
    the verdict name T_mid. Every other case compares a single band's T30 and
    the verdict says plain "T30", with no "500-1000 Hz" claim: a broadband
    result (``frequencies`` is ``None``) has only its one T30, and a banded
    result that does not reach both mid centres, or reaches them with a NaN
    T30 in either (the ISO 3382-1:2009, 5.3.3 evaluation range was unreachable
    in that band alone, which the per-band decay fit leaves NaN band by band),
    is compared against the first finite T30 in band order. The verdict line
    does not name that band; the boxed statement it sits under already does.

    The comparison uses both values rounded exactly as the fiche displays them
    (two decimals, halves away from zero), so the printed numbers can never
    contradict the verdict at the tolerance boundary.

    ``None`` when no band's T30 could be evaluated: that is a documented state
    of the result (the ISO 3382-1:2009, 5.3.3 criterion clears every
    ``t30_valid`` flag and leaves the decay times NaN), and the descriptor
    computed over it is NaN, which is not a measurement that failed the target
    but no measurement at all. Reading it as a failure printed a red FAIL
    badge asserting the room broke a requirement it was never measured
    against, beside the em dash the same guard had already put in place of the
    number; the row is withheld instead and the boxed em-dashed statement is
    what the sheet says about that room.

    A descriptor that rests on values the table marks is compared all the
    same, as the number the box prints, and the verdict line repeats it with
    the same footnote letters: the comparison is of a value a flag of the
    result rejects, and the line says which.

    :param result: The result the fiche prints.
    :param requirement: The maximum acceptable reverberation time, in seconds.
    :param marks: The footnote letters of each decay time
        (:func:`_validity_marks`).
    :param language: Fiche language.
    :return: The comparison and whether it passes, or ``None`` for no verdict.
    """
    descriptor = _reverberation_descriptor(
        result,
        np.asarray(result.t30, dtype=np.float64),
        _band_fraction(result.frequencies),
    )
    if not math.isfinite(descriptor.value):
        return None
    passed = display_round(descriptor.value, 2) <= display_round(requirement, 2)
    key = (
        "T<sub>mid</sub> = {value} s{mark}, required &#8804; {req} s"
        if descriptor.is_mid
        else "T<sub>30</sub> = {value} s{mark}, required &#8804; {req} s"
    )
    text = t(key, language).format(
        value=_cell(descriptor.value, 2, language),
        mark=_raised(_descriptor_mark(descriptor, marks["t30"])),
        req=format_number(requirement, language, decimals=2),
    )
    return text, passed


def _measurement_basis(metadata: ReportMetadata | None, language: Language) -> str:
    """The line under the title: the method, and the measurement it was.

    :param metadata: The fiche metadata, whose ``measurement_standard`` names
        the measurement when given.
    :param language: Fiche language.
    :return: The line, its standard escaped for the page.
    """
    measurement_standard = (
        metadata.measurement_standard if metadata is not None else None
    )
    if measurement_standard:
        return t(
            "{standard} measurement of room acoustic parameters by the "
            "integrated impulse-response method (ISO 3382-1:2009 / "
            "ISO 3382-2:2008).",
            language,
        ).format(standard=html.escape(measurement_standard))
    return t(
        "Room acoustic parameters by the integrated impulse-response "
        "method (ISO 3382-1:2009 / ISO 3382-2:2008).",
        language,
    )


def _figure_heights(n_bands: int, *, compact: bool) -> tuple[float, ...]:
    """The heights the decay-time figure can take, in inches, the tallest first.

    The first is the one it has where the text of the fiche leaves room for it:
    in an octave range it gives up the height of each row the table has past
    six. The rest are for a fiche whose footnotes take more lines than that.

    :param n_bands: The rows of the table.
    :param compact: Whether the table is in the compact layout.
    """
    if compact:
        return (_COMPACT_FIGURE_HEIGHT, *_COMPACT_LOW_FIGURE_HEIGHTS)
    tallest = _ROOMY_FIGURE_HEIGHT - _ROOMY_FIGURE_STEP * max(
        0, n_bands - _ROOMY_FULL_FIGURE_ROWS
    )
    steps = math.floor((tallest - _COMPACT_FIGURE_HEIGHT) / _ROOMY_FIGURE_STEP)
    return tuple(tallest - _ROOMY_FIGURE_STEP * step for step in range(steps + 1))


def _plot_drawer(
    result: RoomAcousticsResult, *, compact: bool, lowered: bool
) -> Callable[[Axes, Language], None]:
    """The function that draws the result's decay-time plot on the fiche.

    :param result: The result whose own ``plot`` draws the figure.
    :param compact: Whether the figure is the compact one of a
        one-third-octave range, whose axes take the symbol for a label.
    :param lowered: Whether the figure gave up height to the footnotes. Its
        axes take the symbol as well, and its band names are written level.
    :return: A drawer for :func:`render_figure_drawing`.
    """

    def draw_plot(ax: Axes, language: Language) -> None:
        result.plot(ax=ax, language=language)
        # A pattern fill does not reach the page: a hatched bar, and the
        # legend entry copied from it, arrived as an empty box. On the fiche
        # a rejected bar is told by its grey face and its outline alone.
        for patch in ax.patches:
            if patch.get_hatch():
                patch.set_hatch("")
        if compact or lowered:
            # The axes of such a figure are shorter than the worded label,
            # which ran past both ends of them; the symbol fits.
            ax.set_ylabel("T [s]")
        if lowered:
            # Tilted names took the height of the panel: at 1.42 in none was
            # left, and the figure showed no bar.
            for name in ax.get_xticklabels():
                name.set(rotation=0, ha="center", fontsize=_LEVEL_LABEL_SIZE)

    return draw_plot


def render_iso3382_report(
    result: RoomAcousticsResult,
    path: str | os.PathLike[str],
    *,
    metadata: ReportMetadata | None = None,
    verbose: bool = False,
    language: Language = "en",
) -> str:
    """Render a room-acoustics parameters fiche to a PDF at ``path``.

    :param result: A
        :class:`~phonometry.room.acoustics.RoomAcousticsResult` carrying
        the per-band reverberation times and energy parameters.
    :param path: Destination path of the PDF file.
    :param metadata: Optional :class:`ReportMetadata`; ``None`` produces a
        bare characterisation fiche (body + result + disclaimer, no header). A
        supplied ``requirement`` is read as the maximum acceptable
        reverberation time and compared with the descriptor the result box
        shows: the mid-frequency T where both the 500 Hz and 1000 Hz bands are
        present with a finite T30, and otherwise a single band's T30 (the
        broadband one, or the first finite band of a range that misses the mid
        bands or has a NaN T30 in one of them). The verdict row is withheld
        when no band's reverberation time could be evaluated, since there is
        then no measured value to compare.
    :param verbose: Accepted for signature parity with the other fiches; the
        room table already shows every computed parameter, so it has no effect.
    :param language: Fiche language: ``"en"`` (default) or ``"es"``.
    :return: The written ``path`` as a :class:`str`.
    :raises ImportError: If reportlab (or, for the figure, matplotlib) is not
        installed.
    """
    del verbose  # every parameter is always shown; kept for signature parity
    try:
        from reportlab.lib import colors
        from reportlab.lib.units import mm
        from reportlab.platypus import Spacer

        from ._layout import fiche_paragraph
    except ImportError as exc:
        raise ImportError(_REPORTLAB_HINT) from exc
    accent = colors.HexColor(_ACCENT_HEX)

    styles, title_style, basis_style, caption_style = document_styles(accent)
    title = t("Room acoustic parameters", language)
    basis = _measurement_basis(metadata, language)

    # A one-third-octave range makes the stacked table tall; shrink the
    # inter-element gaps and the landscape plot so the table + plot still fit
    # one A4 page (an octave range keeps the roomier spacing and a taller plot,
    # which gives up the height of each row the table has past six). A plot that
    # leaves no room for the footnotes is drawn again, lower.
    n_bands = np.asarray(result.t30, dtype=np.float64).size
    compact = n_bands > _MAX_ROOMY_ROWS
    gap = 3 if compact else 8
    marks = _validity_marks(result)
    notes = _table_notes(result, marks, language)

    header_pairs = (
        _metadata_pairs(metadata, language)
        if metadata is not None and not metadata.is_empty()
        else []
    )

    heights = _figure_heights(n_bands, compact=compact)

    def sheet(height: float) -> list[Any]:
        """The flow of the fiche, with a decay-time figure ``height`` inches tall."""
        flow = opening_flow(
            title,
            basis,
            header_pairs,
            title_style=title_style,
            basis_style=basis_style,
            gap=gap,
        )

        flow.extend(
            (
                # Full-width per-band parameter table, then the landscape decay-time plot
                # drawn by the result's own single-panel plot(ax=...).
                fiche_paragraph(
                    _fraction_label(result.frequencies, language), caption_style
                ),
                _parameter_table(result, marks, language),
            )
        )
        if notes:
            flow.append(
                fiche_paragraph(
                    " &nbsp; ".join(notes),
                    _small_print_style(small=True, space_before=2),
                )
            )
        flow.append(Spacer(1, gap))

        plot_drawing = render_figure_drawing(
            _plot_drawer(result, compact=compact, lowered=height < heights[0]),
            174 * mm,
            y_top=None,
            figsize=(9.2, height),
            language=language,
        )
        flow.append(plot_drawing)
        flow.append(Spacer(1, gap))

        statement, extended = _statement(result, marks, language)
        flow.append(result_box(statement, styles, accent, extended))
        if metadata is not None and metadata.requirement is not None:
            verdict = _verdict(result, metadata.requirement, marks, language)
            if verdict is not None:
                text, passed = verdict
                flow.extend(
                    verdict_flow(
                        text=text, passed=passed, styles=styles, language=language
                    )
                )

        flow.append(
            fiche_paragraph(
                _basis_strip(result, language),
                _small_print_style(small=compact, space_before=6),
            )
        )
        flow.extend(footer_flow(metadata, language))
        return flow

    return build_first_that_fits(path, (sheet(height) for height in heights), title)
