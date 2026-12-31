#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for the ISO 3382-1/-2 room acoustic parameters report (``.report()``).

The report is a rendering feature, so these tests assert only structural
facts: a valid single-page PDF is written for a room-acoustics result, the
per-band table and the mid-frequency descriptor carry the closed-form values
of a documented synthetic decay, unknown engines/languages are rejected, XML
specials in metadata do not break reportlab, the optional target-RT verdict
renders both ways and is withheld when no band could be evaluated, and the
Spanish fiche is translated with comma decimals. The fiche also says how its
numbers were obtained: the analysis technique with the limit ISO 3382-2:2008,
7.3 sets for it, the evaluation method 9.2 k) of that part asks a report to
state, where time zero is, the non-linearity of each fit, and, by a footnote
letter on the value, why a validity flag of the result rejects it; the boxed
descriptor and the verdict carry the letters of the values they rest on, and
each group of columns has a footnote for its empty cells. Pixel or layout
content is never inspected.

Oracle. The impulse response is a deterministic single-slope decay: one sine
carrier per octave band, each modulated by its own exponential energy envelope
exp(-A60*t/T) with A60 = 6*ln(10). For a pure exponential energy decay the
Schroeder curve is an exact straight line L(t) = -60*t/T dB (ISO 3382-1:2009,
5.3.3), so the closed-form reverberation time is T20 = T30 = EDT = T per band.
The chosen per-band T therefore appear verbatim in the reverberation-time
columns and fix the mid-frequency descriptor T_mid = (T30@500 + T30@1000)/2.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

pytest.importorskip("reportlab")
pytest.importorskip("svglib")
pytest.importorskip("pypdf")

import dataclasses
import functools
import itertools
import re

import numpy as np
from report_assertions import assert_one_page
from result_factories import (
    _room_with_one_invalid_band,
    _room_with_one_unresolved_band,
)

from phonometry import ReportMetadata, room
from phonometry._report._i18n import format_number
from phonometry._report.iso3382 import (
    _figure_heights,
    _plot_drawer,
    _table_notes,
    _validity_marks,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Callable
    from pathlib import Path

    from matplotlib.axes import Axes

    from phonometry._i18n import Language
    from phonometry.room.acoustics import DecayFiltering

_FS = 48000
#: 6*ln(10): energy-decay-rate constant so exp(-A60*t/T) falls 60 dB in T s.
_A60 = 6.0 * np.log(10.0)

#: Octave bands and their per-band reverberation times (a small-hall profile
#: falling with frequency); T_mid = (1.20 + 1.10)/2 = 1.15 s.
_BANDS = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0)
_T60 = (1.40, 1.30, 1.20, 1.10, 1.00, 0.85)
_T_MID = 0.5 * (_T60[2] + _T60[3])


def _synthetic_ir(seconds: float = 5.0) -> np.ndarray:
    """One sine carrier per octave band, each with its own exponential decay."""
    time = np.arange(round(seconds * _FS)) / _FS
    ir = np.zeros_like(time)
    for freq, decay in zip(_BANDS, _T60, strict=True):
        ir += np.sin(2.0 * np.pi * freq * time) * np.exp(-0.5 * _A60 * time / decay)
    return ir


def _result() -> room.RoomAcousticsResult:
    return room.room_parameters(_synthetic_ir(), _FS)


def _extract_text(path: str) -> str:
    """The concatenated, single-line text of every page."""
    from pypdf import PdfReader

    return "\n".join(page.extract_text() for page in PdfReader(path).pages).replace(
        "\n", " "
    )


def _fiche_text(
    res: room.RoomAcousticsResult,
    path: Path,
    language: Language = "en",
    metadata: ReportMetadata | None = None,
) -> str:
    """The text of the one-page fiche of ``res``, every run of blanks as one."""
    res.report(str(path), metadata=metadata, language=language)
    assert_one_page(str(path))
    return " ".join(_extract_text(str(path)).split())


def _full_metadata(**overrides: float) -> ReportMetadata:
    base = {
        "specimen": "Small auditorium, unoccupied, fully furnished",
        "client": "Acoustic Test Client Ltd.",
        "test_room": "Auditorium A",
        "room_volume": 2830.0,
        "area": 340.0,
        "n_source_positions": 2,
        "n_receiver_positions": 8,
        "instrumentation": "Omnidirectional source + 1/2 in. microphone",
        "measurement_standard": "ISO 3382-1",
        "temperature_c": 21.0,
        "relative_humidity_percent": 45.0,
        "static_pressure_kpa": 101.1,
        "test_date": "2026-07-20",
        "laboratory": "Phonometry Reference Laboratory",
        "operator": "Jose Manuel Requena Plens",
        "report_id": "PHN-2026-3382",
    }
    base.update(overrides)
    return ReportMetadata(**base)


# --------------------------------------------------------------------------
# Oracle: the synthetic decay reproduces its closed-form reverberation times.
# --------------------------------------------------------------------------
def test_synthetic_decay_matches_closed_form() -> None:
    """T20 = T30 = EDT = T per band (within +/-1 %, far below the 5 % JND)."""
    res = _result()
    assert res.frequencies is not None
    assert len(res.frequencies) == len(_BANDS)
    np.testing.assert_allclose(res.t20, _T60, rtol=0.01)
    np.testing.assert_allclose(res.t30, _T60, rtol=0.01)
    np.testing.assert_allclose(res.edt, _T60, rtol=0.01)
    assert bool(np.all(res.t30_valid))


# --------------------------------------------------------------------------
# Structural rendering
# --------------------------------------------------------------------------
def test_report_writes_pdf(tmp_path: Path) -> None:
    """A room-acoustics result renders a PDF fiche and returns its path."""
    pytest.importorskip("matplotlib")
    out = tmp_path / "room.pdf"
    returned = _result().report(str(out))
    assert returned == str(out)
    assert_one_page(str(out))


def test_report_with_full_metadata_one_page(tmp_path: Path) -> None:
    """A full ReportMetadata renders a one-page accredited room fiche."""
    pytest.importorskip("matplotlib")
    out = tmp_path / "room_meta.pdf"
    _result().report(str(out), metadata=_full_metadata())
    assert_one_page(str(out))


def test_report_bare_without_metadata(tmp_path: Path) -> None:
    """metadata=None renders a bare characterisation fiche (no header)."""
    pytest.importorskip("matplotlib")
    out = tmp_path / "bare.pdf"
    _result().report(str(out), metadata=None)
    assert_one_page(str(out))


def test_unknown_engine_rejected(tmp_path: Path) -> None:
    """An unknown rendering engine raises ``ValueError``."""
    res = _result()
    out = str(tmp_path / "x.pdf")
    with pytest.raises(ValueError, match=r"Unknown report engine"):
        res.report(out, engine="weasyprint")


def test_unknown_language_rejected(tmp_path: Path) -> None:
    """An unknown fiche language raises ``ValueError``."""
    res = _result()
    out = str(tmp_path / "bad.pdf")
    with pytest.raises(ValueError, match=r"Unknown language"):
        res.report(out, language="xx")


# --------------------------------------------------------------------------
# Displayed values (the oracle appears in the rendered text)
# --------------------------------------------------------------------------
def test_band_labels_and_reverberation_times_render(tmp_path: Path) -> None:
    """Nominal band labels and the closed-form T30/EDT appear in the PDF."""
    pytest.importorskip("matplotlib")
    out = tmp_path / "values.pdf"
    _result().report(str(out), metadata=_full_metadata())
    text = _extract_text(str(out))
    for label in ("125", "250", "500", "1000", "2000", "4000"):
        assert label in text
    # Reverberation-time columns carry the closed-form values (2 decimals).
    assert "1.40" in text  # 125 Hz T20/T30/EDT
    assert "1.20" in text  # 500 Hz
    assert "0.85" in text  # 4000 Hz
    # Column headers for the energy parameters are present.
    assert "EDT" in text
    assert "C80" in text


def test_mid_frequency_descriptor_and_verdict(tmp_path: Path) -> None:
    """The boxed T_mid = 1.15 s and a PASS/FAIL verdict both render."""
    pytest.importorskip("matplotlib")
    passing = tmp_path / "pass.pdf"
    failing = tmp_path / "fail.pdf"
    _result().report(str(passing), metadata=_full_metadata(requirement=1.30))
    _result().report(str(failing), metadata=_full_metadata(requirement=1.00))
    assert_one_page(str(passing))
    assert_one_page(str(failing))
    assert abs(_T_MID - 1.15) < 1e-9
    pass_text = _extract_text(str(passing))
    assert "1.15" in pass_text
    assert "PASS" in pass_text
    assert "FAIL" in _extract_text(str(failing))


def test_report_without_requirement_has_no_verdict(tmp_path: Path) -> None:
    """With no target RT the characterisation fiche omits the verdict row."""
    pytest.importorskip("matplotlib")
    out = tmp_path / "noverdict.pdf"
    _result().report(str(out), metadata=_full_metadata())
    text = _extract_text(str(out))
    assert "PASS" not in text
    assert "FAIL" not in text


def _synthetic_result(
    frequency: np.ndarray | None,
    t30: np.ndarray,
    edt: np.ndarray,
) -> room.RoomAcousticsResult:
    """A hand-built result: T30/EDT as given, other parameters mirrored."""
    t30 = np.asarray(t30, dtype=np.float64)
    edt = np.asarray(edt, dtype=np.float64)
    n = t30.size
    return room.RoomAcousticsResult(
        frequencies=frequency,
        edt=edt,
        t20=t30.copy(),
        t30=t30,
        c50=np.zeros(n),
        c80=np.zeros(n),
        d50=np.full(n, 0.5),
        ts=np.full(n, 0.1),
        dynamic_range=np.full(n, 60.0),
        curvature=np.zeros(n),
    )


# --------------------------------------------------------------------------
# Band-set variants
# --------------------------------------------------------------------------
def test_third_octave_report_renders(tmp_path: Path) -> None:
    """A one-third-octave analysis renders and labels T_mid honestly.

    ISO 3382-1:2009, 9.1 prints two routes to a single-number reverberation
    time and no third: the mean of the 500 Hz and 1 kHz octave bands, or
    "averages over the six one-third-octave bands from 400 Hz to 1 250 Hz".
    A one-third-octave analysis takes the second, and the boxed descriptor
    must say so instead of wearing the octave "500-1000 Hz" label.

    The synthetic response plays one carrier per octave, so the bands between
    them hold little but the cuts of the window, and the analysis withholds
    what rests on those.
    """
    pytest.importorskip("matplotlib")
    ir = _synthetic_ir()
    with pytest.warns(
        room.RoomAcousticsWarning,
        match=r"The 100 Hz band holds too little beside the rest of the response",
    ):
        res = room.room_parameters(ir, _FS, limits=(100.0, 5000.0), fraction=3)
    out = tmp_path / "thirds.pdf"
    res.report(str(out), metadata=_full_metadata())
    assert_one_page(str(out))
    text = _extract_text(str(out))
    assert "six one-third-octave bands" in text
    assert "400 Hz to 1250 Hz" in text
    assert "500-1000 Hz" not in text


def test_third_octave_verdict_uses_the_six_band_mean(tmp_path: Path) -> None:
    """The verdict judges the number the box prints, not a two-band mean.

    ISO 3382-1:2009, 9.1's one-third-octave route averages the six bands from
    400 Hz to 1 250 Hz. Averaging only the two one-third-octave bands that
    happen to be called 500 Hz and 1 kHz is neither printed route, and it put
    a second, different T_mid on the same sheet: this profile boxes 1.33 s
    while that two-band mean is 1.31 s, so a 1.32 s requirement was badged
    PASS under a box that exceeded it.
    """
    pytest.importorskip("matplotlib")
    freq = np.array([398.107, 501.187, 630.957, 794.328, 1000.0, 1258.925])
    t30 = np.array([1.42, 1.38, 1.40, 1.36, 1.24, 1.18])
    res = _synthetic_result(freq, t30=t30, edt=t30.copy())
    out = tmp_path / "thirds_verdict.pdf"
    res.report(str(out), metadata=_full_metadata(requirement=1.32))
    text = _extract_text(str(out))
    assert "= 1.33 s, required" in text
    assert "= 1.31 s, required" not in text
    assert "FAIL" in text


def test_band_range_without_mid_octaves_names_the_band(tmp_path: Path) -> None:
    """A range missing the mid bands boxes the first finite T30 band by name."""
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, limits=(2000.0, 4000.0))
    assert res.frequencies is not None
    assert len(res.frequencies) == 2
    out = tmp_path / "high_bands.pdf"
    res.report(str(out), metadata=_full_metadata())
    text = _extract_text(str(out))
    assert "(2000 Hz)" in text  # the boxed T30 names its band explicitly
    assert "Tmid" not in text
    assert "T_mid" not in text


def test_unevaluable_mid_band_falls_back_to_the_first_finite_band(
    tmp_path: Path,
) -> None:
    """A NaN T30 in one mid band leaves no mid-frequency descriptor at all.

    Both the 500 Hz and the 1000 Hz band are in range here, so the band set
    alone would allow a T_mid; what forbids it is that the 500 Hz T30 could not
    be evaluated. The box and the verdict then fall back to the first band with
    a finite T30 (250 Hz, 1.30 s), not to the surviving 1000 Hz band alone
    (1.10 s, which would have passed the 1.20 s target this fiche must fail),
    and the verdict says plain T30 with no mid-frequency claim.
    """
    pytest.importorskip("matplotlib")
    freq = np.array([250.0, 500.0, 1000.0])
    t30 = np.array([1.30, np.nan, 1.10])
    res = _synthetic_result(freq, t30=t30, edt=t30.copy())
    out = tmp_path / "nan_mid_band.pdf"
    res.report(str(out), metadata=_full_metadata(requirement=1.20))
    text = _extract_text(str(out))
    assert "T30 (250 Hz) = 1.30 s" in text  # the box names the fallback band
    assert "T30 = 1.30 s, required ≤ 1.20 s" in text  # the verdict does not
    assert "FAIL" in text
    assert "Tmid" not in text
    assert "T_mid" not in text


def test_edt_label_follows_edts_own_band_coverage(tmp_path: Path) -> None:
    """EDT_mid vs EDT is chosen from EDT's own bands, not T30's.

    Here T30 is finite in both mid octaves (T_mid = 1.15 s) but the 500 Hz
    EDT is not evaluable, so the extended term must be the plain EDT of its
    1000 Hz band, never a false "EDT_mid".
    """
    pytest.importorskip("matplotlib")
    freq = np.array([500.0, 1000.0])
    res = _synthetic_result(freq, t30=np.array([1.2, 1.1]), edt=np.array([np.nan, 1.0]))
    out = tmp_path / "edt_divergent.pdf"
    res.report(str(out), metadata=_full_metadata())
    text = _extract_text(str(out))
    assert "1.15" in text  # T_mid from the two finite T30 bands
    assert "EDTmid" not in text
    assert "EDT_mid" not in text
    assert "EDT (1000 Hz) = 1.00 s" in text


def test_verdict_uses_display_rounded_values(tmp_path: Path) -> None:
    """T_mid = 1.1502 s prints as 1.15 s and must PASS a 1.15 s target."""
    pytest.importorskip("matplotlib")
    freq = np.array([500.0, 1000.0])
    res = _synthetic_result(freq, t30=np.array([1.2004, 1.1]), edt=np.array([1.2, 1.1]))
    out = tmp_path / "boundary.pdf"
    res.report(str(out), metadata=_full_metadata(requirement=1.15))
    text = _extract_text(str(out))
    assert "1.15" in text
    assert "PASS" in text
    assert "FAIL" not in text


def test_no_evaluable_band_withholds_the_verdict(tmp_path: Path) -> None:
    """A room whose every T30 band is non-evaluable gets no PASS/FAIL badge.

    Undecaying noise is the documented "could not be evaluated" state: every
    T30 band comes back NaN with its validity flag clear. Nothing was measured
    against the requirement, so a FAIL badge would assert a failure the room
    never earned and a PASS the opposite; the fiche still renders, with the
    em-dashed value in the boxed statement saying what happened.
    """
    pytest.importorskip("matplotlib")
    noise = np.random.default_rng(20268).normal(size=_FS)
    # Noise that does not decay has no direct sound to find either, and holds
    # a steady sound that stops; the analysis says both, and what its level
    # would do to C80 were it background noise.
    with (
        pytest.warns(room.RoomAcousticsWarning, match="holds no decay"),
        pytest.warns(
            room.RoomAcousticsWarning, match="holds nothing before its direct sound"
        ),
        pytest.warns(
            room.RoomAcousticsWarning,
            match=r"start of the direct sound could not be told from the background",
        ),
    ):
        res = room.room_parameters(noise, _FS)
    assert not np.any(np.isfinite(res.t30))
    assert not np.any(res.t30_valid)
    out = tmp_path / "no_verdict.pdf"
    res.report(str(out), metadata=_full_metadata(requirement=1.30))
    assert_one_page(str(out))
    text = _extract_text(str(out))
    assert "PASS" not in text
    assert "FAIL" not in text
    assert "—" in text  # the boxed T30 says there was no number


def test_single_band_is_not_labeled_broadband(tmp_path: Path) -> None:
    """A narrow single-band selection is a single band, not broadband.

    Selecting a single octave band leaves one frequency entry (not ``None``),
    so the caption must read "Single-band parameters", never "Broadband".
    """
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, limits=(490.0, 510.0), fraction=1)
    assert res.frequencies is not None
    assert len(res.frequencies) == 1
    out = tmp_path / "single_band.pdf"
    res.report(str(out))
    assert_one_page(str(out))
    text = _extract_text(str(out))
    assert "Single-band parameters" in text
    assert "Broadband" not in text


def test_octave_report_many_bands_renders(tmp_path: Path) -> None:
    """A wide octave analysis (>6 bands) renders one page as an octave set.

    The one-third-octave triplet grouping is gated on the band structure, so a
    wide octave set (11 bands) is still labelled an octave-band set and grouped
    by octave, not by spurious one-third-octave triplets.

    The carriers of the synthetic response start at 125 Hz, so what the 16 Hz
    octave holds decays faster than its 11 Hz of bandwidth resolve; the
    analysis says so, and the fiche marks the value. They end at 4 kHz, so what
    the octaves over it hold is mostly the cuts of the window.
    """
    pytest.importorskip("matplotlib")
    ir = _synthetic_ir()
    with (
        pytest.warns(
            room.RoomAcousticsWarning,
            match=r"The 8k Hz band holds too little beside the rest of the response",
        ),
        pytest.warns(
            room.RoomAcousticsWarning,
            match=r"T20 in the 16 Hz band is 0\.20 s, so B T = 2\.2: not above the 4",
        ),
    ):
        res = room.room_parameters(ir, _FS, limits=(16.0, 16000.0), fraction=1)
    assert res.frequencies is not None
    assert len(res.frequencies) > 6
    out = tmp_path / "octave_wide.pdf"
    text = _fiche_text(res, out, metadata=_full_metadata())
    assert "Octave-band parameters" in text
    assert "16 0.20b" in text


def test_broadband_report_renders(tmp_path: Path) -> None:
    """A broadband (single-band) analysis renders a one-page fiche."""
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, limits=None)
    assert res.frequencies is None
    out = tmp_path / "broadband.pdf"
    res.report(str(out))
    assert_one_page(str(out))
    assert "Broadband" in _extract_text(str(out))


def test_broadband_makes_no_mid_frequency_claim(tmp_path: Path) -> None:
    """A broadband result must NOT box a false "500-1000 Hz" T_mid.

    With no frequency bands there is no 500/1000 Hz averaging, so the boxed
    descriptor is the plain broadband T30 and the verdict is broadband-aware;
    neither the result box nor the verdict may claim "500-1000 Hz".
    """
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, limits=None)
    assert res.frequencies is None
    out = tmp_path / "broadband_claim.pdf"
    res.report(str(out), metadata=_full_metadata(requirement=1.30))
    text = _extract_text(str(out))
    assert "500-1000" not in text
    assert "T_mid" not in text
    assert "Tmid" not in text
    # A verdict is still emitted against the broadband reverberation time.
    assert ("PASS" in text) or ("FAIL" in text)


# --------------------------------------------------------------------------
# Robustness and localisation
# --------------------------------------------------------------------------
def test_report_escapes_xml_specials_in_metadata(tmp_path: Path) -> None:
    """Metadata with XML specials (& < >) renders without crashing reportlab."""
    pytest.importorskip("matplotlib")
    md = ReportMetadata(
        client="Ac & Co <Ltd>",
        specimen="hall <A> & foyer",
        test_room="Room & Stage",
        laboratory="Lab & Sons",
        operator="A <B>",
        report_id="R&D-3382",
        measurement_standard="ISO 3382-1 & Annex",
    )
    out = tmp_path / "xml.pdf"
    _result().report(str(out), metadata=md)
    assert_one_page(str(out))


def test_spanish_report_renders_translated_fiche(tmp_path: Path) -> None:
    """language="es" renders a one-page Spanish fiche with comma decimals."""
    pytest.importorskip("matplotlib")
    import re

    out = tmp_path / "room_es.pdf"
    _result().report(str(out), metadata=_full_metadata(requirement=1.30), language="es")
    assert_one_page(str(out))
    text = _extract_text(str(out))
    assert "Parámetros acústicos de salas" in text
    assert "CUMPLE" in text
    assert re.search(r"\d,\d", text) is not None  # comma decimal separator


# --------------------------------------------------------------------------
# How the numbers were obtained: technique, evaluation method, time zero
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("decay_filtering", "language", "technique", "the_other"),
    [
        (
            "time_reversed",
            "en",
            "Band signals by the time-reversal technique (ISO 3382-1:2009, "
            "4.2.2.3), reliable for B T > 4 (ISO 3382-2:2008, 7.3 NOTE).",
            "forward analysis",
        ),
        (
            "forward",
            "en",
            "Band signals by traditional forward analysis, reliable for "
            "B T > 16 (ISO 3382-2:2008, 7.3).",
            "time-reversal",
        ),
        (
            "time_reversed",
            "es",
            "Señales de banda por la técnica de inversión temporal "
            "(ISO 3382-1:2009, 4.2.2.3), fiable para B T > 4 "
            "(ISO 3382-2:2008, 7.3, NOTA).",
            "análisis directo",
        ),
        (
            "forward",
            "es",
            "Señales de banda por el análisis directo tradicional, fiable "
            "para B T > 16 (ISO 3382-2:2008, 7.3).",
            "inversión temporal",
        ),
    ],
)
def test_fiche_states_the_analysis_technique_and_its_limit(
    tmp_path: Path,
    decay_filtering: DecayFiltering,
    language: Language,
    technique: str,
    the_other: str,
) -> None:
    """The fiche names the technique the bands were filtered with, and its limit.

    ISO 3382-2:2008, 7.3 asks B T > 16 of "traditional forward analysis" and
    its NOTE B T > 4 of the time-reversal technique, so a reader needs the
    technique to know which of the two the low bands were held to.
    """
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, decay_filtering=decay_filtering)
    text = _fiche_text(res, tmp_path / "technique.pdf", language)
    assert technique in text
    assert the_other not in text


@pytest.mark.parametrize(
    ("language", "method", "time_zero"),
    [
        (
            "en",
            "each by a computed least-squares best fit extrapolated to 60 dB "
            "(ISO 3382-2:2008, Clause 6; ISO 3382-1:2009, A.2.2).",
            "t = 0 is the start of the direct sound, the same instant for "
            "every band; EDT, C50/C80 and D50 are windowed before filtering "
            "(ISO 3382-1:2009, A.3.4, A.3.5), and TS holds no filter delay.",
        ),
        (
            "es",
            "cada uno por ajuste calculado por mínimos cuadrados y extrapolado "
            "a 60 dB (ISO 3382-2:2008, apartado 6; ISO 3382-1:2009, A.2.2).",
            "t = 0 es el inicio del sonido directo, el mismo instante para "
            "todas las bandas; EDT, C50/C80 y D50 se enventanan antes de "
            "filtrar (ISO 3382-1:2009, A.3.4, A.3.5), y TS no lleva retardo "
            "del filtro.",
        ),
    ],
)
def test_fiche_states_the_evaluation_method_and_time_zero(
    tmp_path: Path, language: Language, method: str, time_zero: str
) -> None:
    """The fiche says how the decay curves were evaluated and where t = 0 is.

    ISO 3382-2:2008, 9.2 k) asks the report for the "method used for
    evaluation of the decay curves, either computed least-squares best fit
    or a visual best fit".
    """
    pytest.importorskip("matplotlib")
    text = _fiche_text(_result(), tmp_path / "method.pdf", language)
    assert method in text
    assert time_zero in text


def test_fiche_draws_a_rejected_bar_with_a_face(tmp_path: Path) -> None:
    """A band a flag rejects is a grey bar on the fiche, not an empty box.

    ``.plot()`` hatches the bars of a rejected band, and a pattern fill does
    not reach the page of the fiche: those bars, and the legend entry copied
    from them, arrived as boxes with no face. The figure of the fiche is
    drawn without the hatching, so the grey face tells them.
    """
    pytest.importorskip("matplotlib")
    from matplotlib.colors import to_rgba

    from phonometry._report import iso3382

    times = np.array([1.0, 1.0, 0.004, 1.0])
    res = _flagged_result(
        times=times,
        dynamic_range=np.full(4, 60.0),
        bandwidth=np.array(
            [room.filter_bandwidth(f) for f in 125.0 * 2.0 ** np.arange(4)]
        ),
        early_decay_span=times / 6.0,
    )
    assert not res.t20_valid[2]
    drawn: list[Axes] = []
    render = iso3382.render_figure_drawing

    def keep(plot_fn: Callable[..., object], *args: object, **kwargs: object) -> object:
        def traced(ax: Axes, language: Language) -> None:
            plot_fn(ax, language)
            drawn.append(ax)

        return render(traced, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(iso3382, "render_figure_drawing", keep)
        res.report(str(tmp_path / "rejected.pdf"))
    (ax,) = drawn
    assert not any(bar.get_hatch() for bar in ax.patches)
    (key,) = (bar for bar in ax.patches if bar.get_label() == "Not reliable")
    face = to_rgba(key.get_facecolor())
    assert face[3] == pytest.approx(1.0)
    assert face != to_rgba("white")


def test_broadband_fiche_claims_no_band_filter(tmp_path: Path) -> None:
    """A broadband analysis has no band signals and no B T to hold them to."""
    pytest.importorskip("matplotlib")
    res = room.room_parameters(_synthetic_ir(), _FS, limits=None)
    text = _fiche_text(res, tmp_path / "broadband_basis.pdf")
    assert "Band signals" not in text
    assert "B T" not in text
    assert (
        "t = 0 is the start of the direct sound (ISO 3382-1:2009, A.3.4); the "
        "response is analysed without band filters."
    ) in text
    assert "computed least-squares best fit" in text


def test_result_without_bandwidths_claims_no_technique(tmp_path: Path) -> None:
    """A result built without its bandwidths is not said to be held to B T.

    Its flags judge the dynamic range alone, and the record does not say how
    its bands were filtered, so the fiche states neither a technique nor the
    non-linearity it does not carry: the table keeps its eight columns.
    """
    pytest.importorskip("matplotlib")
    res = _room_with_one_invalid_band()
    assert res.bandwidth is None
    assert res.nonlinearity_t20 is None
    text = _fiche_text(res, tmp_path / "plain.pdf")
    assert "Band signals" not in text
    assert "B T" not in text
    assert "f [Hz] T20 [s] T30 [s] EDT [s] C50 [dB] C80 [dB] D50 TS [ms]" in text
    assert "R [dB]" not in text
    assert _DECAY_RANGE_BASIS["en"] not in text
    assert "ξ" not in text


# --------------------------------------------------------------------------
# Non-linearity of the fits (ISO 3382-2:2008, B.2)
# --------------------------------------------------------------------------
def test_fiche_prints_the_nonlinearity_of_each_fit(tmp_path: Path) -> None:
    """A column of the non-linearity follows T20 and T30, in permille.

    ISO 3382-2:2008, Equation (B.3): the non-linearity is 1000 (1 - r^2), r
    the correlation of the least-squares fit. The Schroeder curve of a pure
    exponential decay is a straight line, r^2 = 1, so the synthetic decay
    prints 0.0 beside each of its reverberation times.
    """
    pytest.importorskip("matplotlib")
    text = _fiche_text(_result(), tmp_path / "xi.pdf")
    assert (
        "f [Hz] T20 [s] ξ20 [‰] T30 [s] ξ30 [‰] EDT [s] C50 [dB] C80 [dB] D50 "
        "TS [ms] R [dB]"
    ) in text
    assert "125 1.40 0.0 1.40 0.0 1.40" in text
    assert "4000 0.85 0.0 0.85 0.0 0.85" in text
    assert (
        "ξ = 1000 (1 \u2212 r2) of each fit, in ‰; above 10 ‰ the decay curve "
        "is far from a straight line (ISO 3382-2:2008, B.2)."
    ) in text


def test_fiche_prints_the_nonlinearity_the_result_carries(tmp_path: Path) -> None:
    """The column holds the values of the record, to one decimal, localized."""
    pytest.importorskip("matplotlib")
    res = _room_with_one_unresolved_band()
    assert res.nonlinearity_t20 is not None
    assert res.nonlinearity_t30 is not None
    assert (res.nonlinearity_t20[0], res.nonlinearity_t30[0]) == (12.0, 8.0)
    text = _fiche_text(res, tmp_path / "xi_es.pdf", "es")
    assert "100 0,15b 12,0 0,15b 8,0 0,15b" in text
    assert "500 1,00 1,0 1,00 1,0 1,00" in text


# --------------------------------------------------------------------------
# Why a validity flag rejects a value: the footnotes of the table
# --------------------------------------------------------------------------
_RANGE_NOTE = {
    "en": (
        "a Dynamic range of the band under the 46 dB asked of T20, the 54 dB "
        "of T30 or the 35 dB of EDT."
    ),
    "es": (
        "a Rango dinámico de la banda por debajo de los 46 dB exigidos a T20, "
        "los 54 dB de T30 o los 35 dB de EDT."
    ),
}
#: The same letter where the band has a decay range, which is then what its
#: flags read.
_DECAY_RANGE_REASON = {
    "en": (
        "R (for EDT, that of its own curve) under 35 dB (EDT, T20) or 45 dB "
        "(T30), more at low B T (ISO 3382-1:2009, 5.3.2)."
    ),
    "es": (
        "R (en EDT, el de su curva) por debajo de 35 dB (EDT, T20) o "
        "45 dB (T30), más con B T bajo (ISO 3382-1:2009, 5.3.2)."
    ),
}
#: The same where some of the bands it marks have no decay range.
_EITHER_RANGE_REASON = {
    "en": _DECAY_RANGE_REASON["en"][:-1]
    + (", or, in a band with no R, a dynamic range under 35 dB, 46 dB or 54 dB."),
    "es": _DECAY_RANGE_REASON["es"][:-1]
    + (", o, en una banda sin R, un rango dinámico de menos de 35 dB, 46 dB o 54 dB."),
}
#: What the column of the decay range holds, in the strip under the fiche.
_DECAY_RANGE_BASIS = {
    "en": (
        "R is the level the decay curve of T20 and T30 starts at over the "
        "background noise; EDT is judged on that of its own curve."
    ),
    "es": (
        "R es el nivel al que empieza la curva de caída de T20 y T30 sobre el "
        "ruido de fondo; el EDT se juzga con el de su propia curva."
    ),
}
#: Why a cell of that column is empty.
_NO_RANGE_NOTE = {
    "en": (
        "— R not given: no compensated tail that is the noise of the band; T20, "
        "T30 and an EDT with no range of its own read its dynamic range."
    ),
    "es": (
        "— R no se da: sin cola compensada que sea el ruido de la banda; T20, T30 "
        "y un EDT sin rango propio leen el rango dinámico."
    ),
}
_AT_LEAST_NOTE = {
    "en": "≥ at least: the record ends before the band is seen to meet its noise.",
    "es": (
        "≥ como mínimo: el registro acaba antes de que se vea a la banda llegar a "
        "su ruido."
    ),
}
_RESOLUTION_NOTE = {
    "en": (
        "b Band too narrow to resolve the decay: B T is not above 4 "
        "(ISO 3382-2:2008, 7.3 NOTE) or, for EDT, B times six times the time "
        "of its first 10 dB is not above 16."
    ),
    "es": (
        "b Banda demasiado estrecha para resolver la caída: B T no supera 4 "
        "(ISO 3382-2:2008, 7.3, NOTA) o, para EDT, B por seis veces el tiempo "
        "de sus primeros 10 dB no supera 16."
    ),
}
_FORWARD_RESOLUTION_NOTE = (
    "b Band too narrow to resolve the decay: B T is not above 16 "
    "(ISO 3382-2:2008, 7.3), with six times the time of its first 10 dB as "
    "the T of EDT."
)
_NOT_EVALUATED_NOTE = {
    "en": (
        "— EDT, T20 or T30 not evaluated: the range reaches within 10 dB of "
        "the compensated tail, or the band does not decay that far."
    ),
    "es": (
        "— EDT, T20 o T30 no evaluado: el rango llega a menos de 10 dB de la "
        "cola compensada, o la banda no cae tanto."
    ),
}
#: The same footnote under a table that prints the non-linearity of the fits,
#: whose cell is empty wherever the decay time beside it is.
_NOT_EVALUATED_NOTE_WITH_FITS = {
    "en": (
        "— EDT, T20 or T30 (with the ξ of its fit) not evaluated: the range "
        "reaches within 10 dB of the compensated tail, or the band does not "
        "decay that far."
    ),
    "es": (
        "— EDT, T20 o T30 (con el ξ de su ajuste) no evaluado: el rango llega "
        "a menos de 10 dB de la cola compensada, o la banda no cae tanto."
    ),
}
_ENERGY_NOT_EVALUATED_NOTE = {
    "en": (
        "— C50, C80, D50 or TS not evaluated: the band holds no energy above "
        "its noise on one side of the time limit."
    ),
    "es": (
        "— C50, C80, D50 o TS no evaluado: la banda no tiene energía por "
        "encima de su ruido a un lado del límite temporal."
    ),
}
#: The empty cell of a reading the cuts of the time window deliver most of.
_CUT_NOTE = {
    "en": (
        "— EDT, C50, C80, D50 or TS not evaluated: the band holds too little "
        "beside the rest of the response, and the cuts of the time window deliver "
        "most of what would be read (ISO 3382-1:2009, A.3.4)."
    ),
    "es": (
        "— EDT, C50, C80, D50 o TS no evaluado: la banda tiene muy poco al lado "
        "del resto de la respuesta, y los cortes de la ventana temporal entregan "
        "la mayor parte de lo que se leería (ISO 3382-1:2009, A.3.4)."
    ),
}
_STRAIGHT_NOTE = {
    "en": (
        "c Decay curve too far from a straight line (ISO 3382-1:2009, Clause 6), "
        "by levels of this library: non-linearity (ISO 3382-2:2008, B.2) over "
        "300 ‰, for EDT only over twice the T20 of its band; EDT over three "
        "times T20; or T20 over 1.25 times T30, beyond their scatter."
    ),
    "es": (
        "c Curva de caída demasiado lejos de una recta (ISO 3382-1:2009, "
        "apartado 6), según niveles de esta biblioteca: no linealidad "
        "(ISO 3382-2:2008, B.2) de más de 300 ‰, en EDT solo si supera el doble "
        "del T20 de su banda; EDT de más del triple de T20; o T20 de más de "
        "1,25 veces T30, más allá de su dispersión."
    ),
}
_LETTERS_NOTE = {
    "en": "A letter on the result below is that of the band values it rests on.",
    "es": (
        "Una letra en el resultado de abajo es la de los valores de banda en "
        "que se apoya."
    ),
}


def test_valid_fiche_carries_no_footnote(tmp_path: Path) -> None:
    """A table with every value accepted has no footnote under it."""
    pytest.importorskip("matplotlib")
    res = _result()
    assert np.all(res.edt_valid & res.t20_valid & res.t30_valid)
    text = _fiche_text(res, tmp_path / "valid.pdf")
    assert "Dynamic range of the band" not in text
    assert "that of its own curve) under" not in text
    assert "Band too narrow" not in text
    assert "Not evaluated" not in text


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_marks_a_band_too_narrow_for_its_decay(
    tmp_path: Path, language: Language
) -> None:
    """A value the band cannot resolve carries the letter of that footnote.

    At 100 Hz the factory's band is 23 Hz wide and its decay times 0.15 s, a
    product of 3.45 under the 4 of ISO 3382-2:2008, 7.3 NOTE, with 60 dB of
    dynamic range: the band is the only reason, and the only footnote.
    """
    pytest.importorskip("matplotlib")
    res = _room_with_one_unresolved_band()
    text = _fiche_text(res, tmp_path / "narrow.pdf", language)
    row = "100 0.15b 12.0 0.15b 8.0 0.15b" if language == "en" else "100 0,15b 12,0"
    assert row in text
    assert _RESOLUTION_NOTE[language] in text
    assert _RANGE_NOTE[language] not in text
    assert _NOT_EVALUATED_NOTE[language] not in text


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_marks_a_band_short_of_dynamic_range(
    tmp_path: Path, language: Language
) -> None:
    """A value whose band has too short a dynamic range carries that letter."""
    pytest.importorskip("matplotlib")
    res = _room_with_one_invalid_band()
    text = _fiche_text(res, tmp_path / "range.pdf", language)
    rows = {
        "en": ("250 1.00 1.00 1.00", "500 1.00a 1.00a 1.00a"),
        "es": ("250 1,00 1,00 1,00", "500 1,00a 1,00a 1,00a"),
    }
    for row in rows[language]:
        assert row in text
    assert _RANGE_NOTE[language] in text
    assert _RESOLUTION_NOTE[language] not in text


def test_fiche_marks_both_reasons_on_the_same_value(tmp_path: Path) -> None:
    """A value rejected on both counts carries both letters.

    The unresolved 100 Hz band with 40 dB of dynamic range: short of the 46 dB
    of T20 and the 54 dB of T30, enough for the 35 dB of the EDT.
    """
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _room_with_one_unresolved_band(), dynamic_range=np.array([40.0, 60.0, 60.0])
    )
    text = _fiche_text(res, tmp_path / "both.pdf")
    assert "100 0.15a, b 12.0 0.15a, b 8.0 0.15b" in text
    assert _RANGE_NOTE["en"] in text
    assert _RESOLUTION_NOTE["en"] in text


def test_forward_analysis_footnote_names_the_limit_of_forward_analysis(
    tmp_path: Path,
) -> None:
    """With forward analysis the footnote holds the band to B T > 16."""
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _room_with_one_unresolved_band(), decay_filtering="forward"
    )
    text = _fiche_text(res, tmp_path / "forward_note.pdf")
    assert _FORWARD_RESOLUTION_NOTE in text
    assert "7.3 NOTE" not in text


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_explains_a_value_that_was_not_evaluated(
    tmp_path: Path, language: Language
) -> None:
    """A decay time that is NaN is a dash with no letter, and the dash is named."""
    pytest.importorskip("matplotlib")
    res = _synthetic_result(
        np.array([250.0, 500.0, 1000.0]),
        t30=np.array([np.nan, 1.0, 1.0]),
        edt=np.ones(3),
    )
    text = _fiche_text(res, tmp_path / "nan.pdf", language)
    assert ("250 — — 1.00" if language == "en" else "250 — — 1,00") in text
    assert _NOT_EVALUATED_NOTE[language] in text
    assert _RANGE_NOTE[language] not in text


def _with_decay_ranges(
    result: room.RoomAcousticsResult,
    ranges: list[float],
    lower_bound: list[bool] | None = None,
) -> room.RoomAcousticsResult:
    """``result`` with one decay range per band, the same for EDT."""
    return dataclasses.replace(
        result,
        decay_range=np.array(ranges),
        early_decay_range=np.array(ranges),
        decay_range_is_lower_bound=(
            None if lower_bound is None else np.array(lower_bound)
        ),
    )


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_prints_the_decay_range_of_each_band(
    tmp_path: Path, language: Language
) -> None:
    """The last column holds the decay range, and the letter a names it.

    ISO 3382-1:2009, 5.3.2 asks 35 dB of it for T20 and EDT and 45 dB for
    T30. The 500 Hz band has 34.9 dB: printed 34, rounded down so that it does
    not read as the 35 dB it falls short of, with the three times marked. The
    1 kHz band has at least 47.3 dB, which a record that ends before its noise
    shows, and the 250 Hz band has no range to give: its cell is empty, and a
    footnote says why and what its flags read.
    """
    pytest.importorskip("matplotlib")
    res = _with_decay_ranges(
        _room_with_one_invalid_band(), [np.nan, 34.9, 47.3], [False, False, True]
    )
    text = _fiche_text(res, tmp_path / "ranges.pdf", language)
    assert "TS [ms] R [dB]" in text
    assert _DECAY_RANGE_BASIS[language] in text
    rows = {
        "en": (
            "250 1.00 1.00 1.00 0.0 0.0 0.00 0 —",
            "500 1.00a 1.00a 1.00a 0.0 0.0 0.00 0 34",
            "1000 1.00 1.00 1.00 0.0 0.0 0.00 0 ≥ 47",
        ),
        "es": (
            "250 1,00 1,00 1,00 0,0 0,0 0,00 0 —",
            "500 1,00a 1,00a 1,00a 0,0 0,0 0,00 0 34",
            "1000 1,00 1,00 1,00 0,0 0,0 0,00 0 ≥ 47",
        ),
    }
    for row in rows[language]:
        assert row in text
    assert f"a {_DECAY_RANGE_REASON[language]}" in text
    assert _NO_RANGE_NOTE[language] in text
    assert _AT_LEAST_NOTE[language] in text
    assert _RANGE_NOTE[language][2:] not in text


def test_fiche_of_measured_ranges_says_nothing_of_a_bound(tmp_path: Path) -> None:
    """A record that met its noise in every band carries no sign and no note.

    Every cell of the column holds a range, so no footnote speaks of an empty
    one.
    """
    pytest.importorskip("matplotlib")
    res = _with_decay_ranges(
        _room_with_one_invalid_band(), [50.0, 50.0, 50.0], [False, False, False]
    )
    text = _fiche_text(res, tmp_path / "met.pdf")
    assert "1000 1.00 1.00 1.00 0.0 0.0 0.00 0 50" in text
    assert "≥" not in text
    assert _NO_RANGE_NOTE["en"][2:] not in text
    assert "1.00a" not in text


def test_fiche_with_no_decay_range_in_any_band_has_no_column_of_it(
    tmp_path: Path,
) -> None:
    """A record whose every band is judged on its dynamic range prints no R.

    A record that sounds again, or a response integrated whole, has no decay
    range in any band. A column of empty cells, and the sentence that says
    what it would hold, would say nothing of it.
    """
    pytest.importorskip("matplotlib")
    res = _with_decay_ranges(_room_with_one_invalid_band(), [np.nan] * 3, [False] * 3)
    text = _fiche_text(res, tmp_path / "none.pdf")
    assert "R [dB]" not in text
    assert _DECAY_RANGE_BASIS["en"] not in text
    assert _NO_RANGE_NOTE["en"][2:] not in text
    assert _RANGE_NOTE["en"] in text


def test_an_empty_cell_of_the_range_has_a_footnote_of_its_own() -> None:
    """A dash under R is not read as the reason of a dash under T20.

    One band with no decay range and every decay time evaluated: the one
    footnote is that of R. With a T20 not evaluated as well, each dash has
    its own.
    """
    plain = _with_decay_ranges(
        _synthetic_result(np.array([500.0, 1000.0]), np.ones(2), np.ones(2)),
        [50.9, np.nan],
        [False, False],
    )
    marks = _validity_marks(plain)
    assert _table_notes(plain, marks, "en") == [_NO_RANGE_NOTE["en"]]
    unread = dataclasses.replace(plain, t20=np.array([np.nan, 1.0]))
    assert _table_notes(unread, _validity_marks(unread), "en") == [
        _NOT_EVALUATED_NOTE["en"],
        _NO_RANGE_NOTE["en"],
    ]


def test_range_letter_sits_at_the_levels_of_iso_3382_1_5_3_2() -> None:
    """The letter turns on under 35 dB for EDT and T20 and 45 dB for T30.

    In bands wide enough that their product with the decay time, 1000, takes
    no margin. Where one band is judged on its decay range and another, with
    none, on its dynamic range, the footnote says both.
    """
    res = _with_decay_ranges(
        _flagged_result(
            times=np.ones(4),
            dynamic_range=np.full(4, 60.0),
            bandwidth=np.full(4, 1000.0),
            early_decay_span=np.full(4, 1.0 / 6.0),
        ),
        [35.0, 34.999, 45.0, 44.999],
    )
    marks = _validity_marks(res)
    assert marks["edt"] == ["", "a", "", ""]
    assert marks["t20"] == ["", "a", "", ""]
    assert marks["t30"] == ["a", "a", "", "a"]
    note = _table_notes(res, marks, "en")[0]
    assert note == f"<super>a</super> {_DECAY_RANGE_REASON['en']}"

    mixed = dataclasses.replace(
        res,
        decay_range=np.array([np.nan, 34.0, 45.0, 45.0]),
        dynamic_range=np.array([45.0, 60.0, 60.0, 60.0]),
    )
    note = _table_notes(mixed, _validity_marks(mixed), "en")[0]
    assert note == f"<super>a</super> {_EITHER_RANGE_REASON['en']}"


@pytest.mark.parametrize(
    ("early", "peak", "reason"),
    [
        (34.0, 60.0, _DECAY_RANGE_REASON["en"]),
        (np.nan, 34.0, _RANGE_NOTE["en"][2:]),
    ],
)
def test_the_range_reason_of_edt_is_that_of_its_own_curve(
    early: float, peak: float, reason: str
) -> None:
    """EDT is marked by the range of the early curve, not by the one printed.

    R stands at 36 dB, over what EDT is asked, and T20 and T30 hold no value.
    With an early range of 34 dB the letter is of a decay range and the
    footnote says it is that of the curve of EDT; with none, of a dynamic
    range 34 dB high. With R in the band empty and the early range at 34 dB
    the reason is still the first.
    """
    none = np.array([np.nan])
    res = dataclasses.replace(
        _flagged_result(times=np.ones(1), dynamic_range=np.array([peak])),
        t20=none,
        t30=none,
        decay_range=np.array([36.0]),
        early_decay_range=np.array([early]),
    )
    marks = _validity_marks(res)
    assert marks == {"edt": ["a"], "t20": [""], "t30": [""]}
    assert _table_notes(res, marks, "en")[0] == f"<super>a</super> {reason}"
    if np.isfinite(early):
        bare = dataclasses.replace(res, decay_range=none)
        assert _validity_marks(bare)["edt"] == ["a"]
        assert _table_notes(bare, marks, "en")[0] == f"<super>a</super> {reason}"


def _flagged_result(
    *,
    times: np.ndarray,
    dynamic_range: np.ndarray,
    bandwidth: np.ndarray | None = None,
    early_decay_span: np.ndarray | None = None,
    decay_filtering: DecayFiltering = "time_reversed",
) -> room.RoomAcousticsResult:
    """A result whose three decay times are ``times`` in every band."""
    n = times.size
    return room.RoomAcousticsResult(
        frequencies=125.0 * 2.0 ** np.arange(n),
        edt=times.copy(),
        t20=times.copy(),
        t30=times.copy(),
        c50=np.zeros(n),
        c80=np.zeros(n),
        d50=np.full(n, 0.5),
        ts=np.full(n, 0.07),
        dynamic_range=dynamic_range,
        curvature=np.zeros(n),
        bandwidth=bandwidth,
        early_decay_span=early_decay_span,
        decay_filtering=decay_filtering,
    )


def test_range_letter_sits_at_the_levels_its_footnote_prints() -> None:
    """The footnote names 35, 46 and 54 dB, and the letter turns on under each.

    For a result with no decay range, which is judged on its dynamic range.
    The levels are the flags' own, so the footnote is checked against the
    flags where they turn: a band at each level, and one a thousandth of a
    decibel under it.
    """
    levels = (35.0, 46.0, 54.0)
    dynamic_range = np.array(
        [value for level in levels for value in (level, level - 0.001)]
    )
    res = _flagged_result(times=np.ones(6), dynamic_range=dynamic_range)
    marks = _validity_marks(res)
    assert marks["edt"] == ["", "a", "", "", "", ""]
    assert marks["t20"] == ["a", "a", "", "a", "", ""]
    assert marks["t30"] == ["a", "a", "a", "a", "", "a"]
    # The 500 Hz and 1 kHz bands the box averages are among the marked ones,
    # so a last footnote says what the letter on the result is.
    note, on_the_result = _table_notes(res, marks, "en")
    assert note == "<super>a</super> " + _RANGE_NOTE["en"][2:]
    assert on_the_result == _LETTERS_NOTE["en"]


@pytest.mark.parametrize(
    ("decay_filtering", "limit", "footnote"),
    [
        ("time_reversed", 4.0, _RESOLUTION_NOTE["en"]),
        ("forward", 16.0, _FORWARD_RESOLUTION_NOTE),
    ],
)
def test_resolution_letter_sits_at_the_limits_its_footnote_prints(
    decay_filtering: DecayFiltering, limit: float, footnote: str
) -> None:
    """The letter is on a value whose B T equals the limit, and off above it.

    ISO 3382-2:2008, 7.3 asks B T "> 16" of forward analysis and its NOTE
    "BT > 4" of the time-reversal technique, so a product equal to the limit
    is not above it. For the EDT the product is B times six times the time
    its first 10 dB take, held to 16 with either technique. A 16 Hz band
    keeps every product exact; the second band is a thousandth above.
    """
    bandwidth = np.full(2, 16.0)
    at_limit = limit / 16.0
    times = np.array([at_limit, 1.001 * at_limit])
    span_at_limit = 16.0 / 16.0 / 6.0
    spans = np.array([span_at_limit, 1.001 * span_at_limit])
    assert bandwidth[0] * times[0] == limit
    assert bandwidth[0] * 6.0 * spans[0] == 16.0
    res = _flagged_result(
        times=times,
        dynamic_range=np.full(2, 60.0),
        bandwidth=bandwidth,
        early_decay_span=spans,
        decay_filtering=decay_filtering,
    )
    marks = _validity_marks(res)
    assert marks == {"edt": ["b", ""], "t20": ["b", ""], "t30": ["b", ""]}
    # The first band, boxed for want of the mid-frequency ones, is the marked
    # one, so a last footnote says what the letter on the result is.
    note, on_the_result = _table_notes(res, marks, "en")
    assert note == "<super>b</super> " + footnote[2:]
    assert on_the_result == _LETTERS_NOTE["en"]
    assert f"B T is not above {limit:g} " in note


def test_letters_are_the_flags_of_the_result() -> None:
    """A value has a letter exactly when it is finite and its flag is false."""
    res = dataclasses.replace(
        _room_with_one_unresolved_band(),
        dynamic_range=np.array([60.0, 40.0, 60.0]),
        t30=np.array([0.15, 1.0, np.nan]),
    )
    marks = _validity_marks(res)
    for name in ("edt", "t20", "t30"):
        rejected = np.isfinite(getattr(res, name)) & ~getattr(res, f"{name}_valid")
        assert [bool(mark) for mark in marks[name]] == rejected.tolist()
    assert marks["t30"] == ["b", "a", ""]


@pytest.mark.parametrize("language", ["en", "es"])
def test_dash_of_an_energy_parameter_has_a_footnote_of_its_own(
    tmp_path: Path, language: Language
) -> None:
    """The dash of C80 is not explained by the range of a decay time.

    An energy parameter is NaN where the band holds no energy above its noise
    before the time limit or after it, which is another reason than the one
    that leaves a decay time NaN. With every decay time evaluated, the only
    footnote under the table is the one of the energy parameters.
    """
    pytest.importorskip("matplotlib")
    res = _synthetic_result(
        np.array([250.0, 500.0, 1000.0]), t30=np.ones(3), edt=np.ones(3)
    )
    res = dataclasses.replace(res, c80=np.array([np.nan, 0.0, 0.0]))
    text = _fiche_text(res, tmp_path / "energy.pdf", language)
    assert ("250 1.00 1.00 1.00 0.0 — " if language == "en" else "0,0 — ") in text
    assert _ENERGY_NOT_EVALUATED_NOTE[language] in text
    assert _NOT_EVALUATED_NOTE[language] not in text
    assert ("T30 not evaluated" if language == "en" else "T30 no evaluado") not in text


def test_each_dash_footnote_names_its_own_columns() -> None:
    """One footnote per group of columns that holds a dash, and no other.

    The footnote of the decay times names the non-linearity only under a
    table that prints it, whose cell is empty wherever no line was fitted.
    """
    plain = _synthetic_result(
        np.array([250.0, 500.0, 1000.0]),
        t30=np.array([np.nan, 1.0, 1.0]),
        edt=np.ones(3),
    )
    marks = _validity_marks(plain)
    assert _table_notes(plain, marks, "en") == [_NOT_EVALUATED_NOTE["en"]]
    both = dataclasses.replace(plain, ts=np.array([0.1, np.nan, 0.1]))
    assert _table_notes(both, marks, "en") == [
        _NOT_EVALUATED_NOTE["en"],
        _ENERGY_NOT_EVALUATED_NOTE["en"],
    ]
    with_fits = dataclasses.replace(
        plain,
        nonlinearity_t20=np.ones(3),
        nonlinearity_t30=np.array([np.nan, 1.0, 1.0]),
    )
    (note,) = _table_notes(with_fits, marks, "en")
    assert note == _NOT_EVALUATED_NOTE_WITH_FITS["en"].replace("ξ", "&#958;")
    for parameter in ("c50", "c80", "d50", "ts"):
        energy = dataclasses.replace(
            _synthetic_result(np.array([500.0, 1000.0]), np.ones(2), np.ones(2)),
            **{parameter: np.array([np.nan, 0.5])},
        )
        assert _table_notes(energy, _validity_marks(energy), "en") == [
            _ENERGY_NOT_EVALUATED_NOTE["en"]
        ]


@functools.cache
def _room_over_a_background_that_fades() -> room.RoomAcousticsResult:
    """T = 0.5 s whose T30 runs along a background 50 dB down that fades 12 dB."""
    rng = np.random.default_rng(2)
    n = 4 * _FS
    fall = rng.standard_normal(n) * np.exp(-0.5 * _A60 * np.arange(n) / _FS / 0.5)
    fall /= np.sqrt(np.mean(fall[: _FS // 20] ** 2))
    level = 10.0 ** (np.interp(np.arange(n) / _FS, [3.0, 3.6], [-50.0, -62.0]) / 20.0)
    x = np.concatenate((np.zeros(_FS // 10), fall + level * rng.standard_normal(n)))
    return room.room_parameters(x, _FS, limits=(125.0, 4000.0))


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_marks_a_curve_no_straight_line_stands_for(
    tmp_path: Path, language: Language
) -> None:
    """The six T30 of a background read as a second decay carry the letter "c".

    So do the mean of the box and the verdict taken on it: the range suffices
    and every band resolves its value, so without the letter a T30 of 3 s to
    9 s in a room of 0.5 s printed bare.
    """
    pytest.importorskip("matplotlib")
    res = _room_over_a_background_that_fades()
    marks = _validity_marks(res)
    assert marks["t30"] == ["c"] * 6
    assert marks["t20"] == marks["edt"] == [""] * 6
    text = _fiche_text(
        res,
        tmp_path / "straight.pdf",
        language,
        metadata=_full_metadata(requirement=20.0),
    )
    times = [format_number(value, language, decimals=2) for value in res.t30]
    assert all(f" {time}c " in text for time in times)
    assert len(re.findall(r"Tmid = [\d.,]+ sc", text)) == 1
    assert len(re.findall(r"Tmid \(500-1000 Hz\) = [\d.,]+ sc", text)) == 1
    assert _STRAIGHT_NOTE[language] in text
    assert _RANGE_NOTE[language] not in text


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_marks_an_early_decay_over_twice_t20_on_a_bent_line(
    tmp_path: Path, language: Language
) -> None:
    """An EDT of 6.47 s beside a T20 of 2.48 s carries the letter "c".

    The one of 2 kHz, on a line as bent, is under twice its T20 and prints bare,
    and so does every one of the same result without the line of its early fits,
    which the table prints no column of.
    """
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _synthetic_result(
            np.array([500.0, 2000.0, 4000.0]),
            t30=np.array([2.24, 2.3, 2.35]),
            edt=np.array([6.47, 4.6, 7.53]),
        ),
        t20=np.array([2.48, 2.5, 2.69]),
        nonlinearity_edt=np.array([359.0, 400.0, 361.0]),
    )
    marks = _validity_marks(res)
    assert marks == {"edt": ["c", "", "c"], "t20": [""] * 3, "t30": [""] * 3}
    text = _fiche_text(res, tmp_path / "early.pdf", language)
    first, bare, last = (
        format_number(value, language, decimals=2) for value in res.edt
    )
    assert f" {first}c " in text
    assert f" {bare} " in text
    assert f" {last}c " in text
    assert _STRAIGHT_NOTE[language] in text
    assert "ξ" not in text
    unasked = dataclasses.replace(res, nonlinearity_edt=None)
    assert _validity_marks(unasked)["edt"] == [""] * 3


@pytest.mark.parametrize("language", ["en", "es"])
def test_fiche_marks_the_times_no_decay_has_together(
    tmp_path: Path, language: Language
) -> None:
    """The letter "c" beside a T20 and a T30 that cannot be of one decay, and an EDT.

    At 500 Hz T20 is 1.6 times T30, where four deviations of the ratio are 0.24,
    and at 2 kHz EDT is 3.6 times T20. None of the lines leaves over 300 permille,
    so that the letter is all that says why the three are not valid.
    """
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _synthetic_result(
            np.array([500.0, 1000.0, 2000.0]),
            t30=np.array([1.51, 1.53, 1.55]),
            edt=np.array([1.61, 1.63, 5.65]),
        ),
        t20=np.array([2.42, 1.54, 1.57]),
        bandwidth=np.array([353.6, 707.1, 1414.2]),
    )
    assert not np.any([res.t20_valid[0], res.t30_valid[0], res.edt_valid[2]])
    marks = _validity_marks(res)
    assert marks == {"edt": ["", "", "c"], "t20": ["c", "", ""], "t30": ["c", "", ""]}
    text = _fiche_text(res, tmp_path / "together.pdf", language)
    for value in (res.t20[0], res.t30[0], res.edt[2]):
        assert f" {format_number(value, language, decimals=2)}c " in text
    assert _STRAIGHT_NOTE[language] in text


def test_a_reading_of_the_cuts_of_the_window_has_a_footnote_of_its_own() -> None:
    """The dash of a withheld reading is not explained by the noise of the band.

    One footnote for the EDT and the energy parameters the cuts take, the one
    of a decay time or of an energy parameter only beside a dash of another
    cause.
    """
    plain = _synthetic_result(
        np.array([250.0, 500.0, 1000.0]),
        t30=np.ones(3),
        edt=np.array([1.0, 1.0, np.nan]),
    )
    over = np.array([0.0, 0.0, 0.9])
    cut = dataclasses.replace(
        plain, ts=np.array([0.1, 0.1, np.nan]), edt_cut_share=over, ts_cut_share=over
    )
    assert _table_notes(cut, _validity_marks(cut), "en") == [_CUT_NOTE["en"]]
    assert _table_notes(cut, _validity_marks(cut), "es") == [_CUT_NOTE["es"]]
    more = dataclasses.replace(
        cut,
        ts=np.array([np.nan, 0.1, np.nan]),
        edt=np.array([np.nan, 1.0, np.nan]),
    )
    assert _table_notes(more, _validity_marks(more), "en") == [
        _NOT_EVALUATED_NOTE["en"],
        _CUT_NOTE["en"],
        _ENERGY_NOT_EVALUATED_NOTE["en"],
    ]


# --------------------------------------------------------------------------
# The boxed descriptor carries the letters of the values it rests on
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("language", "box", "edt", "verdict"),
    [
        (
            "en",
            "Tmid (500-1000 Hz) = 1.00 sa",
            "EDTmid = 1.00 sa",
            "Tmid = 1.00 sa, required ≤ 1.30 s → PASS",
        ),
        (
            "es",
            "Tmid (500-1000 Hz) = 1,00 sa",
            "EDTmid = 1,00 sa",
            "Tmid = 1,00 sa, exigido ≤ 1,30 s → CUMPLE",
        ),
    ],
)
def test_mid_frequency_mean_of_a_rejected_band_carries_its_letter(
    tmp_path: Path, language: Language, box: str, edt: str, verdict: str
) -> None:
    """A T_mid that averages a rejected 500 Hz T30 says so, and so does the verdict.

    The factory's 500 Hz band has 5 dB of dynamic range, so its three decay
    times carry the letter of that footnote in the table. The box averages
    that T30 with the one at 1 kHz: printed bare, the mean of a value the
    table calls unreliable stood in the result box, and under a PASS, as if
    nothing had been said about it.
    """
    pytest.importorskip("matplotlib")
    res = _room_with_one_invalid_band()
    assert not res.t30_valid[1]
    assert res.t30_valid[2]
    text = _fiche_text(
        res,
        tmp_path / "marked_mid.pdf",
        language,
        metadata=_full_metadata(requirement=1.30),
    )
    assert box in text
    assert edt in text
    assert verdict in text
    assert _LETTERS_NOTE[language] in text


def test_descriptor_of_accepted_bands_carries_no_letter(tmp_path: Path) -> None:
    """Letters elsewhere in the table do not reach a mean that leaves them out.

    The rejected band is the 100 Hz one; the box averages 500 Hz and 1 kHz,
    which the flags accept, so it is printed bare and says nothing of letters.
    """
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _room_with_one_unresolved_band(),
        frequencies=np.array([125.0, 500.0, 1000.0]),
        bandwidth=0.71 * np.array([125.0, 500.0, 1000.0]),
        edt=np.array([0.02, 1.0, 1.0]),
        t20=np.array([0.02, 1.0, 1.0]),
        t30=np.array([0.02, 1.0, 1.0]),
        early_decay_span=np.array([0.02, 1.0, 1.0]) / 6.0,
    )
    assert _validity_marks(res)["t30"] == ["b", "", ""]
    text = _fiche_text(
        res, tmp_path / "clean_mid.pdf", metadata=_full_metadata(requirement=1.30)
    )
    assert "Tmid (500-1000 Hz) = 1.00 s EDTmid = 1.00 s" in text
    assert "Tmid = 1.00 s, required ≤ 1.30 s → PASS" in text
    assert _LETTERS_NOTE["en"] not in text


def test_six_band_mean_carries_every_letter_of_its_bands_once(
    tmp_path: Path,
) -> None:
    """The one-third-octave T_mid gathers the letters of its six bands.

    Of the six bands from 400 Hz to 1250 Hz, the 500 Hz one is short of
    dynamic range for T30 alone (50 dB: under its 54 dB, over the 35 dB of
    the EDT) and the 800 Hz and 1 kHz ones are too narrow for their 4 ms.
    T_mid carries both letters, each once; EDT_mid only that of the band.
    The 315 Hz band, rejected too, is outside the mean and adds nothing.
    """
    pytest.importorskip("matplotlib")
    freq = np.array([315.0, 400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0])
    times = np.array([1.0, 1.0, 1.0, 1.0, 0.004, 0.004, 1.0])
    res = _flagged_result(
        times=times,
        dynamic_range=np.array([20.0, 60.0, 50.0, 60.0, 60.0, 60.0, 60.0]),
        bandwidth=0.23 * freq,
        early_decay_span=times / 6.0,
    )
    res = dataclasses.replace(res, frequencies=freq)
    marks = _validity_marks(res)
    assert marks["t30"] == ["a", "", "a", "", "b", "b", ""]
    assert marks["edt"] == ["a", "", "", "", "b", "b", ""]
    text = _fiche_text(
        res, tmp_path / "six.pdf", metadata=_full_metadata(requirement=1.30)
    )
    assert "Tmid = 0.67 sa, b " in text
    assert "EDTmid = 0.67 sb " in text
    assert "Tmid = 0.67 sa, b, required ≤ 1.30 s → PASS" in text
    assert _LETTERS_NOTE["en"] in text


def test_single_band_that_stands_in_for_the_mean_carries_its_letter(
    tmp_path: Path,
) -> None:
    """The first finite T30, boxed for want of a mean, keeps its own letter."""
    pytest.importorskip("matplotlib")
    res = dataclasses.replace(
        _room_with_one_invalid_band(),
        frequencies=np.array([2000.0, 4000.0, 8000.0]),
        dynamic_range=np.array([5.0, 60.0, 60.0]),
    )
    text = _fiche_text(
        res, tmp_path / "single.pdf", metadata=_full_metadata(requirement=0.5)
    )
    assert "T30 (2000 Hz) = 1.00 sa" in text
    assert "EDT (2000 Hz) = 1.00 sa" in text
    assert "T30 = 1.00 sa, required ≤ 0.50 s → FAIL" in text


# --------------------------------------------------------------------------
# Time zero, found or given
# --------------------------------------------------------------------------
def test_time_zero_sentence_holds_when_the_caller_gives_the_onset(
    tmp_path: Path,
) -> None:
    """The fiche does not say the onset was found when the caller gave it.

    The result does not record whether the start of the direct sound was
    found on the broadband response or passed as ``onset_time_s``, so the
    sentence states what is true of both: one instant for every band.
    """
    pytest.importorskip("matplotlib")
    silence = np.zeros(round(0.05 * _FS))
    ir = np.concatenate((silence, _synthetic_ir(3.0)))
    res = room.room_parameters(ir, _FS, onset_time_s=0.05)
    text = _fiche_text(res, tmp_path / "given_onset.pdf")
    assert "t = 0 is the start of the direct sound, the same instant for" in text
    assert "taken on the broadband response" not in text


# --------------------------------------------------------------------------
# One page, with every footnote the table can carry
# --------------------------------------------------------------------------
_THIRD_OCTAVES_100_5000 = (
    100.0,
    125.0,
    160.0,
    200.0,
    250.0,
    315.0,
    400.0,
    500.0,
    630.0,
    800.0,
    1000.0,
    1250.0,
    1600.0,
    2000.0,
    2500.0,
    3150.0,
    4000.0,
    5000.0,
)


def _result_with_every_footnote(
    frequencies: tuple[float, ...], fraction: int
) -> room.RoomAcousticsResult:
    """A result whose fiche carries every footnote and every letter it can.

    Both letters and a decay time not evaluated in the first three rows, an
    energy parameter not evaluated, and, in the mid-frequency bands the box
    averages, a 500 Hz band short of decay range for all three decay times
    and a 1 kHz band too narrow for its 4 ms: the boxed descriptor and its
    EDT term carry both letters, with the sentence that says what they are.
    The second band has no decay range and is short of dynamic range, and the
    last one ends before it meets its noise.
    """
    freq = np.asarray(frequencies)
    n = freq.size
    times = np.ones(n)
    times[0] = 0.05
    times[frequencies.index(1000.0)] = 0.004
    t30 = times.copy()
    t30[2] = np.nan
    dynamic_range = np.full(n, 60.0)
    dynamic_range[1] = 40.0
    decay_range = np.full(n, 55.0)
    decay_range[1] = np.nan
    decay_range[frequencies.index(500.0)] = 30.0
    lower_bound = np.zeros(n, dtype=np.bool_)
    lower_bound[-1] = True
    c80 = np.zeros(n)
    c80[0] = np.nan
    return room.RoomAcousticsResult(
        frequencies=freq,
        edt=times.copy(),
        t20=times.copy(),
        t30=t30,
        c50=np.zeros(n),
        c80=c80,
        d50=np.full(n, 0.5),
        ts=np.full(n, 0.07),
        dynamic_range=dynamic_range,
        curvature=np.zeros(n),
        truncation_level=np.full(n, -55.0),
        bandwidth=np.array([room.filter_bandwidth(f, fraction) for f in freq]),
        early_decay_span=times / 6.0,
        nonlinearity_t20=np.ones(n),
        nonlinearity_t30=np.ones(n),
        decay_range=decay_range,
        early_decay_range=decay_range.copy(),
        decay_range_is_lower_bound=lower_bound,
    )


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize(
    ("frequencies", "fraction"),
    [
        ((125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0), 1),
        ((63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0), 1),
        (_THIRD_OCTAVES_100_5000, 3),
    ],
    ids=["six octaves", "eight octaves", "eighteen thirds"],
)
def test_fullest_fiche_fits_one_page(
    tmp_path: Path, frequencies: tuple[float, ...], fraction: int, language: Language
) -> None:
    """The widest table of each layout fits the page with all it can carry.

    The six octave bands of the default analysis, the eight that are the most
    the roomy layout takes, and the eighteen one-third-octave bands from
    100 Hz to 5 kHz of the compact one, each with the full metadata header, a
    verdict row, every footnote, and both letters on the boxed descriptor, on
    its EDT term and on the verdict.
    """
    pytest.importorskip("matplotlib")
    res = _result_with_every_footnote(frequencies, fraction)
    text = _fiche_text(
        res,
        tmp_path / "fullest.pdf",
        language,
        metadata=_full_metadata(requirement=1.30),
    )
    assert f"a {_EITHER_RANGE_REASON[language]}" in text
    assert _NO_RANGE_NOTE[language] in text
    assert _AT_LEAST_NOTE[language] in text
    assert _RESOLUTION_NOTE[language] in text
    assert _NOT_EVALUATED_NOTE_WITH_FITS[language] in text
    assert _ENERGY_NOT_EVALUATED_NOTE[language] in text
    assert _LETTERS_NOTE[language] in text
    assert "sa, b" in text  # the letters after the unit of the boxed value
    assert ("PASS" if language == "en" else "CUMPLE") in text


def _with_an_early_decay_on_a_bent_line(
    result: room.RoomAcousticsResult,
) -> room.RoomAcousticsResult:
    """``result`` with an EDT of three times its T20 on a bent line in its last band."""
    last = np.arange(result.edt.size) == result.edt.size - 1
    marked = dataclasses.replace(
        result,
        edt=np.where(last, 3.0, result.edt),
        nonlinearity_edt=np.where(last, 500.0, 1.0),
    )
    assert _validity_marks(marked)["edt"][-1] == "c"
    return marked


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize(
    ("frequencies", "fraction"),
    [
        ((125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0), 1),
        ((63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0), 1),
        (_THIRD_OCTAVES_100_5000, 3),
    ],
    ids=["six octaves", "eight octaves", "eighteen thirds"],
)
def test_the_fullest_fiche_has_room_for_a_line_that_is_not_straight(
    tmp_path: Path, frequencies: tuple[float, ...], fraction: int, language: Language
) -> None:
    """The footnote of the letter "c", an eighth one, does not cost a page.

    The figure gives up the height it takes. Without that the report of such a
    result raised, saying that its table was longer than the sheet holds.
    """
    pytest.importorskip("matplotlib")
    text = _fiche_text(
        _with_an_early_decay_on_a_bent_line(
            _result_with_every_footnote(frequencies, fraction)
        ),
        tmp_path / "fullest_c.pdf",
        language,
        metadata=_full_metadata(requirement=1.30),
    )
    assert _STRAIGHT_NOTE[language] in text
    assert _LETTERS_NOTE[language] in text


@pytest.mark.parametrize(
    ("frequencies", "language", "fewer"),
    [
        (_THIRD_OCTAVES_100_5000, "es", 1),
        (_THIRD_OCTAVES_100_5000, "es", 2),
        ((80.0, *_THIRD_OCTAVES_100_5000), "en", 3),
        ((80.0, *_THIRD_OCTAVES_100_5000), "es", 3),
    ],
    ids=["seven in 18 rows", "six in 18 rows", "five in 19 rows", "five in 19, es"],
)
def test_a_fiche_with_fewer_footnotes_has_room_for_that_line_too(
    tmp_path: Path, frequencies: tuple[float, ...], language: Language, fewer: int
) -> None:
    """The figure is lower for the lines the footnotes take, not for their count.

    Seven footnotes can take as many lines as eight. A figure lowered past seven
    of them left these four fiches longer than the page, the first two with a
    footnote or two fewer than one that fitted it.
    """
    pytest.importorskip("matplotlib")
    size = len(frequencies)
    res = _with_an_early_decay_on_a_bent_line(
        _result_with_every_footnote(frequencies, 3)
    )
    changes = (
        {"c80": np.zeros(size)},
        {"decay_range_is_lower_bound": np.zeros(size, dtype=np.bool_)},
        {"t30": res.t20.copy()},
    )
    for change in changes[:fewer]:
        res = dataclasses.replace(res, **change)
    assert len(_table_notes(res, _validity_marks(res), language)) == 8 - fewer
    text = _fiche_text(
        res,
        tmp_path / "fewer_c.pdf",
        language,
        metadata=_full_metadata(requirement=1.30),
    )
    assert _STRAIGHT_NOTE[language] in text


@pytest.mark.parametrize("language", ["en", "es"])
@pytest.mark.parametrize("n_bands", [6, 8, 18, 27])
def test_the_figure_that_gives_up_height_still_shows_its_bars(
    n_bands: int, language: Language
) -> None:
    """Every height the figure can take leaves a panel, and names that do not touch.

    With its band names tilted, the figure of a one-third-octave range had a
    panel 0.01 in tall at its lowest: the fiche printed the names of the bands
    under a line, and no bar.
    """
    pytest.importorskip("matplotlib")
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    compact = n_bands > 8
    centres = 10.0 ** (np.arange(14, 41) / 10.0) if compact else 2.0 ** np.arange(6, 14)
    ones = np.ones(n_bands)
    result = _synthetic_result(centres[-n_bands:], t30=ones, edt=ones)
    tallest, *lower = _figure_heights(n_bands, compact=compact)
    assert lower
    for height in (tallest, *lower):
        fig = Figure(figsize=(9.2, height))
        FigureCanvasAgg(fig)
        ax = fig.subplots()
        lowered = height < tallest
        _plot_drawer(result, compact=compact, lowered=lowered)(ax, language)
        ax.legend(loc="lower left", bbox_to_anchor=(0.0, 1.005), ncol=3, fontsize=8)
        fig.tight_layout()
        assert ax.get_position().height * height > 0.25
        if lowered:
            names = [name.get_window_extent() for name in ax.get_xticklabels()]
            assert all(a.x1 < b.x0 for a, b in itertools.pairwise(names))


# --------------------------------------------------------------------------
# ReportMetadata room-specific field validation
# --------------------------------------------------------------------------
def test_room_volume_must_be_positive() -> None:
    """A non-positive room volume raises ``ValueError``."""
    with pytest.raises(
        ValueError,
        match=r"ReportMetadata\.room_volume must be a finite, positive number",
    ):
        ReportMetadata(room_volume=0.0)


@pytest.mark.parametrize("field", ["n_source_positions", "n_receiver_positions"])
@pytest.mark.parametrize(
    ("bad", "refusal"),
    [
        (0, ValueError),
        (-1, ValueError),
        (2.5, ValueError),
        (True, TypeError),
        ("2", TypeError),
    ],
)
def test_position_counts_must_be_positive_integers(
    field: str, bad: object, refusal: type[Exception]
) -> None:
    """A position count is a positive whole number: a bool or a text is the
    wrong type, a fraction or a count below one the wrong value.
    """
    with pytest.raises(
        refusal, match=rf"ReportMetadata\.{field} must be a positive integer"
    ):
        ReportMetadata(**{field: bad})


def test_a_whole_float_position_count_is_kept_as_its_integer() -> None:
    meta = ReportMetadata(n_source_positions=2.0, n_receiver_positions=np.int64(6))  # type: ignore[arg-type]
    assert meta.n_source_positions == 2
    assert type(meta.n_source_positions) is int
    assert type(meta.n_receiver_positions) is int


def test_position_counts_accept_positive_integers() -> None:
    """Positive integer position counts are accepted."""
    md = ReportMetadata(
        n_source_positions=2, n_receiver_positions=8, room_volume=2830.0
    )
    assert md.n_source_positions == 2
    assert md.n_receiver_positions == 8
    assert md.room_volume == 2830.0
