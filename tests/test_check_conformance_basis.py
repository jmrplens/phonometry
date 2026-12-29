#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The gate against a conformance row that does not say where its limit comes from.

``scripts/check_conformance_basis.py`` reads the committed artefact and refuses
a row with no basis, a basis outside the vocabulary, and a basis its tolerance
contradicts. The tests below hold the committed report to it, every shape it
refuses, the shapes it lets through, and its copy of the vocabulary to the
registry's.
"""

from __future__ import annotations

import json
import math
import pathlib
import sys
from typing import TYPE_CHECKING, Any

import pytest

_SCRIPTS = str(pathlib.Path(__file__).resolve().parent.parent / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import check_conformance_basis as ccb
from conformance import basis as words
from conformance import metrics, registry
from conformance.registry import Basis

if TYPE_CHECKING:
    from collections.abc import Mapping


def _scalar(
    expected: float,
    tolerance: float,
    basis: Mapping[str, Any] | None,
    **fields: Any,
) -> dict[str, Any]:
    """One scalar row of the artefact, judged at an absolute *tolerance*."""
    row: dict[str, Any] = {
        "id": "d/c/q",
        "kind": "scalar",
        "expected": {"value": expected},
        "computed": {"value": expected},
        "tolerance": {"mode": "absolute", "value": tolerance},
        "deviation": {"value": 0.0},
        "precision": 3,
        "verdict": "pass",
    }
    if basis is not None:
        row["basis"] = dict(basis)
    row.update(fields)
    return row


#: The source of the bound a closed form with an error of method states, as
#: the tests write it, in English and in Spanish.
_SOURCE = {
    "source": "the first term the limit neglects",
    "source_es": "el primer término que desprecia el límite",
}


def _bounded(expected: float, size: float, **fields: Any) -> dict[str, Any]:
    """One closed form with an error of method, as ``registry.bounded`` writes it."""
    limit = size + registry.machine_rounding(expected, fields.get("scale"))
    basis = {"name": "closed-form", "bound": {"value": size, **_SOURCE}}
    return _scalar(expected, limit, basis, **fields)


def _exact(
    expected: float, scale: float | None = None, **fields: Any
) -> dict[str, Any]:
    """One closed form at machine rounding, as ``registry.exact`` writes it."""
    limit = registry.machine_rounding(expected, scale)
    row = _scalar(expected, limit, {"name": "closed-form"}, **fields)
    if scale is not None:
        row["scale"] = scale
    return row


def test_the_committed_report_declares_a_sound_basis_on_every_row() -> None:
    """The tree as it stands: every row names a basis its tolerance agrees with."""
    document = json.loads(ccb.ARTIFACT.read_text(encoding="utf-8"))
    assert ccb.findings(document["checks"]) == []


def test_the_guard_spells_the_vocabulary_the_registry_does() -> None:
    """The guard and the wording module copy the names so they import nothing."""
    assert tuple(str(name) for name in Basis) == ccb.NAMES == words.NAMES


def test_the_guard_holds_a_closed_form_to_the_registry_s_ceiling() -> None:
    """The ceiling is written out again in the guard, so it is asked."""
    assert ccb.NUMERICAL_CEILING == registry.NUMERICAL_CEILING


def test_the_guard_holds_machine_rounding_to_the_registry_s() -> None:
    """Machine rounding is written out again in the guard, so it is asked."""
    assert ccb.MACHINE_EPSILON == registry.MACHINE_EPSILON
    assert ccb.ROUNDING_MULTIPLE == registry.ROUNDING_MULTIPLE


def test_a_row_with_no_basis_is_refused() -> None:
    """A row that says nothing about its limit is the first thing refused."""
    assert ccb.problems_of(_scalar(1.2, 0.05, None)) == ["declares no basis"]


def test_a_row_of_words_still_declares_a_basis() -> None:
    """A row with no tolerance has no limit to hold a name to, but needs one."""
    row = _scalar(1.2, 0.05, None)
    del row["tolerance"]
    assert ccb.problems_of(row) == ["declares no basis"]
    row["basis"] = {"name": "record"}
    assert ccb.problems_of(row) == []


def test_a_basis_outside_the_vocabulary_is_refused() -> None:
    assert ccb.problems_of(_scalar(1.2, 0.05, {"name": "guess"})) == [
        "declares 'guess', which is not a basis"
    ]


def test_a_printed_digit_at_half_a_unit_of_its_value_passes() -> None:
    """1.2 at 0.05, 20 at 0.5; a trailing zero the float drops is spelled out."""
    assert ccb.problems_of(_scalar(1.2, 0.05, {"name": "printed-digit"})) == []
    assert ccb.problems_of(_scalar(20.0, 0.5, {"name": "printed-digit"})) == []
    spelled = _scalar(1.2, 0.005, {"name": "printed-digit"})
    spelled["expected"]["printed"] = "1.20"
    assert ccb.problems_of(spelled) == []
    tens = _scalar(120.0, 5.0, {"name": "printed-digit"})
    tens["expected"]["printed"] = "1.2E+2"
    assert ccb.problems_of(tens) == []


def test_a_printed_digit_finer_than_its_limit_contradicts_it() -> None:
    """1.23 printed has a last digit of 0.01, so 0.05 is not half a unit of it."""
    problems = ccb.problems_of(_scalar(1.23, 0.05, {"name": "printed-digit"}))
    assert problems == [
        "limit 0.05 is not half a unit of the last digit of the printed '1.23'"
    ]


@pytest.mark.parametrize(
    ("expected", "limit", "printed"),
    [(20.0, 0.005, None), (2.3, 0.0005, None), (20.0, 0.005, "20")],
    ids=["whole-mm-s-at-0.005", "tenths-at-0.0005", "spelled-20-at-0.005"],
)
def test_a_printed_digit_coarser_than_its_limit_contradicts_it(
    expected: float, limit: float, printed: str | None
) -> None:
    """A limit finer than the last printed digit is no half unit of it either.

    DIN 4150-3 prints whole millimetres per second, and a row that held its
    20 mm/s to 0.005 named a printed digit the page does not have.
    """
    row = _scalar(expected, limit, {"name": "printed-digit"})
    if printed is not None:
        row["expected"]["printed"] = printed
    problems = ccb.problems_of(row)
    assert len(problems) == 1
    assert "is not half a unit of the last digit of the printed" in problems[0]


def test_a_printed_spelling_belongs_to_a_side_the_row_compares() -> None:
    """The spelling is the print of the expected value, or of the computed one."""
    row = _scalar(0.3010299956639812, 0.05, {"name": "printed-digit"})
    row["computed"]["value"] = 0.3
    row["expected"]["printed"] = "0.3"
    assert ccb.problems_of(row) == []
    row["expected"]["printed"] = "0.7"
    assert ccb.problems_of(row) == [
        "stores the printed '0.7', which is neither side it compares"
    ]


def test_a_printed_digit_that_is_no_half_unit_contradicts_it() -> None:
    problems = ccb.problems_of(_scalar(1.2, 0.03, {"name": "printed-digit"}))
    assert problems == ["limit 0.03 is not half a unit of a decimal place"]


def test_a_relative_printed_digit_contradicts_it() -> None:
    row = _scalar(1.2, 0.05, {"name": "printed-digit"})
    row["tolerance"]["mode"] = "relative"
    assert ccb.problems_of(row) == ["a printed digit is an absolute limit"]


def test_the_worst_of_one_cell_contradicts_its_name() -> None:
    """A worst of N needs N of at least two, counted in the builder."""
    row = _scalar(0.0, 0.05, {"name": "worst-of-cells"})
    row["expected"]["printed"] = "2.3"
    assert ccb.problems_of(row) == [
        "counts None cells, and the worst of one is not one"
    ]
    assert ccb.problems_of(row | {"cells": 384}) == []


def test_a_worst_of_cells_at_no_half_unit_contradicts_it() -> None:
    row = _scalar(0.0, 0.1, {"name": "worst-of-cells"}, cells=6)
    assert ccb.problems_of(row) == ["limit 0.1 is not half a unit of a decimal place"]


def test_a_worst_of_cells_is_held_to_the_half_unit_its_cells_print() -> None:
    """Cells printed to one decimal at 0.0005 are not each at half a unit.

    ISO 10816-3 prints its zone boundaries to tenths and whole micrometres, and
    a row that held them to 0.0005 reported the 75 % an exact computation of
    three such cells spends, of a limit no cell was printed to.
    """
    row = _scalar(0.0, 0.0005, {"name": "worst-of-cells"}, cells=3)
    assert ccb.problems_of(row) == ["names no printed cell to hold its limit to"]
    row["expected"]["printed"] = "7.1"
    assert ccb.problems_of(row) == [
        "limit 0.0005 is not half a unit of the last digit its cells print, as '7.1'"
    ]
    row["tolerance"]["value"] = 0.05
    assert ccb.problems_of(row) == []


def test_a_row_with_no_tolerance_still_keeps_to_its_shape() -> None:
    """A worst of uncounted cells, or a mask on a scalar, is wrong without a limit."""
    row = _scalar(0.0, 0.05, {"name": "worst-of-cells"}, deviation={"label": "-"})
    del row["tolerance"]
    assert ccb.problems_of(row) == [
        "counts None cells, and the worst of one is not one"
    ]
    masked = _scalar(0.0, 0.05, {"name": "mask"}, deviation={"label": "-"})
    del masked["tolerance"]
    assert ccb.problems_of(masked) == ["a scalar row cannot declare mask"]


@pytest.mark.parametrize(
    "name", ["printed-digit", "closed-form", "propagated", "simulation"]
)
def test_a_numerical_deviation_with_no_tolerance_is_refused(name: str) -> None:
    """A limit kept inside the check is one the report cannot print."""
    row = _scalar(3.88, 0.005, {"name": name, "terms": 2}, deviation={"value": 0.0061})
    del row["tolerance"]
    assert ccb.problems_of(row) == [
        "reports a numerical deviation and publishes no tolerance to judge it "
        "against; build it with numeric(...)"
    ]
    row["deviation"] = {"label": "words only"}
    assert ccb.problems_of(row) == []


def test_a_stated_bound_is_an_absolute_tolerance() -> None:
    """A bound is a size in the row's unit: a relative limit beside it is another."""
    row = _bounded(9.765625e-4, 1e-9)
    row["tolerance"] = {"mode": "relative", "value": 1e-6}
    problems = ccb.problems_of(row)
    assert len(problems) == 1
    assert "is not the bound it states" in problems[0]


@pytest.mark.parametrize(
    ("expected", "deviation"),
    [(0.423275, 2e-7), (4.7712, 1.3e-5), (40.152786, 8e-6), (0.6118246547, 4.25e-11)],
    ids=["piston-resistance", "ten-lg-three", "hand-slip", "ten-decimals"],
)
def test_a_closed_form_written_out_by_hand_is_refused(
    expected: float, deviation: float
) -> None:
    """The deviation of a rounded literal is the literal's rounding, not evidence."""
    row = _bounded(expected, 1e-4, deviation={"value": deviation})
    problems = ccb.problems_of(row)
    assert len(problems) == 1
    assert "is the form written out to its last digit" in problems[0]


@pytest.mark.parametrize(
    ("expected", "deviation"),
    [(0.0, 4.6e-5), (20.0, -4.3e-4), (12.25, 3e-9), (4.771212547196624, 1.65e-6)],
    ids=["zero", "exact-twenty", "exact-quarter", "full-precision"],
)
def test_an_exact_or_full_precision_closed_form_passes(
    expected: float, deviation: float
) -> None:
    """An exact value leaves a numerical error far below its own last digit."""
    row = _bounded(expected, 1e-4, deviation={"value": deviation})
    assert ccb.problems_of(row) == []


@pytest.mark.parametrize(
    ("expected", "scale"),
    [(0.1, None), (-38.0618, None), (0.0, 128.0), (2.5e-3, 94.0)],
    ids=["value", "negative", "zero-of-levels", "difference-of-levels"],
)
def test_a_closed_form_at_machine_rounding_passes(
    expected: float, scale: float | None
) -> None:
    """32 eps of the larger of the value and its operands' scale, no source needed."""
    assert ccb.problems_of(_exact(expected, scale)) == []


@pytest.mark.parametrize("limit", [1e-12, 1e-9, 1e-15])
def test_a_hand_picked_tolerance_with_no_source_is_refused(limit: float) -> None:
    """1e-12 on 0.1 is a number chosen for the row, not one a derivation gives.

    Machine rounding of 0.1 is 7.1e-16: a tighter limit is no arithmetic's,
    and a looser one with no stated bound has no source the report can print.
    """
    problems = ccb.problems_of(_scalar(0.1, limit, {"name": "closed-form"}))
    assert len(problems) == 1
    assert f"limit {limit:g} is a tolerance with no stated source" in problems[0]
    assert ccb.problems_of(_bounded(0.1, max(limit, 1e-12))) == []


def test_a_closed_form_at_machine_rounding_states_its_operands_scale() -> None:
    """An expected 0 has no rounding of its own, and a scale is at least |expected|."""
    zero = _scalar(0.0, 1e-12, {"name": "closed-form"})
    assert ccb.problems_of(zero) == [
        "expects 0 and states no operand scale: build it with "
        "exact(..., scale=) or state the bound of its error of method"
    ]
    below = _exact(40.0, 50.0) | {"scale": 4.0}
    assert ccb.problems_of(below) == [
        "states an operand scale 4.0 below |expected| 40.0"
    ]
    relative = _exact(40.0)
    relative["tolerance"]["mode"] = "relative"
    assert "is a tolerance with no stated source" in ccb.problems_of(relative)[0]


def test_the_limit_of_a_stated_bound_is_that_bound_plus_machine_rounding() -> None:
    """The size a row states is the size it is judged at, never a limit beside it.

    The Bies enclosure row stated a first neglected term of 1.7e-11 dB and was
    held to 1e-9 dB; a sentence with no size at all passed too, so the defect
    of a hand-picked tolerance came back under words.
    """
    stated = _bounded(-5.228787452803376, 1.7e-11)
    assert ccb.problems_of(stated) == []
    beside = stated | {"tolerance": {"mode": "absolute", "value": 1e-9}}
    problems = ccb.problems_of(beside)
    assert len(problems) == 1
    assert "is not the bound it states, 1.7e-11, plus machine rounding" in problems[0]
    words_only = _scalar(
        0.1, 1e-12, {"name": "closed-form", "bound": "it seemed right"}
    )
    assert ccb.problems_of(words_only) == [
        "states a bound that is not a size with its source"
    ]


@pytest.mark.parametrize("size", [0.0, -1e-9, math.inf, True, None])
def test_a_stated_bound_has_a_positive_size(size: object) -> None:
    row = _bounded(1.0, 1e-9)
    row["basis"]["bound"]["value"] = size
    problems = ccb.problems_of(row)
    assert len(problems) == 1
    assert "an error of method has a positive size" in problems[0]


@pytest.mark.parametrize(
    ("key", "language"), [("source", "English"), ("source_es", "Spanish")]
)
def test_a_stated_bound_names_its_source_in_both_languages(
    key: str, language: str
) -> None:
    """The site sets the source inside a Spanish sentence, so it needs its own."""
    for words_given in (None, " "):
        row = _bounded(1.0, 1e-9)
        row["basis"]["bound"][key] = words_given
        assert ccb.problems_of(row) == [
            f"states no source of its bound in {language} ({key})"
        ]


def test_only_a_closed_form_states_a_bound() -> None:
    printed = _bounded(1.2, 0.05)
    printed["basis"]["name"] = "printed-digit"
    assert ccb.problems_of(printed) == ["states a bound, which only a closed form does"]


def test_the_registry_builds_a_closed_form_at_machine_rounding() -> None:
    """``exact`` passes within 32 eps S and fails beyond it, and says which."""
    eps = registry.MACHINE_EPSILON
    within = registry.exact(0.1, 0.1 + 16 * eps * 0.1)
    assert within.passed
    assert within.delta == registry.EXACT_TEXT
    assert within.tolerance is not None
    assert within.tolerance.value == registry.machine_rounding(0.1)
    beyond = registry.exact(0.1, 0.1 + 64 * eps * 0.1)
    assert not beyond.passed
    assert beyond.delta != registry.EXACT_TEXT
    level = registry.exact(0.0, 1e-14, scale=registry.LEVEL_SCALE, unit="dB")
    assert level.passed
    assert level.scale == registry.LEVEL_SCALE
    with pytest.raises(ValueError, match="states the magnitude of the operands"):
        registry.exact(0.0, 0.0)
    with pytest.raises(ValueError, match=r"at least \|expected\|"):
        registry.exact(40.0, 40.0, scale=4.0)


def test_the_registry_refuses_a_bound_on_another_basis() -> None:
    match = "bound= and bound_es= state, in English and in Spanish"
    with pytest.raises(ValueError, match=match):
        registry.register(
            "d", "s", "q", basis=Basis.PRINTED_DIGIT, bound="a sum", bound_es="una suma"
        )
    with pytest.raises(ValueError, match=match):
        registry.register("d", "s", "q", basis=Basis.CLOSED_FORM, bound="  ")
    with pytest.raises(ValueError, match=match):
        registry.register("d", "s", "q", basis=Basis.CLOSED_FORM, bound="a sum")


def test_the_registry_builds_a_closed_form_at_its_stated_bound() -> None:
    """``bounded`` rounds the bound up to two digits and adds machine rounding."""
    outcome = registry.bounded(0.5, 0.5 + 2.5e-7, bound=1.234e-6, unit="dB")
    assert outcome.passed
    assert outcome.bound == 1.3e-6
    assert outcome.tolerance is not None
    assert outcome.tolerance.value == 1.3e-6 + registry.machine_rounding(0.5)
    assert not registry.bounded(0.5, 0.5 + 2e-6, bound=1.234e-6).passed
    for size in (0.0, -1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="is the size of an error, positive"):
            registry.bounded(0.5, 0.5, bound=size)
    with pytest.raises(ValueError, match=r"at least \|expected\|"):
        registry.bounded(40.0, 40.0, bound=1e-9, scale=4.0)


def test_the_fft_rounding_is_higham_s_bound() -> None:
    """L eta/(1 - L eta), eta = u + gamma_4 (sqrt(2) + u), L = log2 N rounded up."""
    u = registry.MACHINE_EPSILON / 2.0
    eta = u + 4.0 * u / (1.0 - 4.0 * u) * (math.sqrt(2.0) + u)
    assert registry.fft_rounding(1024) == pytest.approx(10 * eta / (1 - 10 * eta))
    assert registry.fft_rounding(48000) == pytest.approx(16 * eta / (1 - 16 * eta))
    assert registry.fft_rounding(1024, stages=2) == pytest.approx(
        12 * eta / (1 - 12 * eta)
    )


def test_a_worst_share_is_judged_against_one() -> None:
    """A share of each cell's own allowance is the worst of N at limit 1."""
    share = _scalar(0.0, 1.0, {"name": "worst-of-cells"}, cells=5, share=True)
    assert ccb.problems_of(share) == []
    assert ccb.problems_of(share | {"tolerance": {"mode": "absolute", "value": 2.0}})


def test_a_share_of_many_cells_is_not_one_printed_digit() -> None:
    row = _scalar(0.0, 1.0, {"name": "printed-digit"}, cells=5, share=True)
    assert ccb.problems_of(row) == [
        "judges the worst of 5 cells, which is worst-of-cells"
    ]


def test_a_clause_names_its_clause_and_a_propagation_its_terms() -> None:
    assert ccb.problems_of(_scalar(1.0, 0.1, {"name": "clause"})) == [
        "declares a clause tolerance and names no clause"
    ]
    assert ccb.problems_of(_scalar(1.0, 0.1, {"name": "propagated"})) == [
        "declares a propagated limit and no number of terms"
    ]
    named = {"name": "clause", "clause": "IEC 60268-16 C.3.3"}
    assert ccb.problems_of(_scalar(1.0, 0.1, named)) == []
    assert ccb.problems_of(_scalar(1.0, 0.1, {"name": "propagated", "terms": 2})) == []


def test_a_reference_implementation_names_the_implementation_it_runs() -> None:
    unnamed = {"name": "reference-implementation"}
    assert ccb.problems_of(_scalar(0.99579, 1e-5, unnamed)) == [
        "declares a reference implementation and names none"
    ]
    named = {"name": "reference-implementation", "clause": "the program of Annex A"}
    assert ccb.problems_of(_scalar(0.99579, 1e-5, named)) == []
    assert words.basis_text({"basis": named}) == (
        "reference implementation (the program of Annex A)"
    )


def test_a_closed_form_at_the_half_unit_of_its_own_print_is_a_printed_digit() -> None:
    """2500 at 0.05 is a printed figure at its half unit, whatever the row says."""
    problems = ccb.problems_of(_bounded(2500.5, 0.05))
    assert len(problems) == 1
    assert "which is a printed figure" in problems[0]
    assert ccb.problems_of(_bounded(2.5, 1e-9)) == []


@pytest.mark.parametrize(
    ("expected", "limit"),
    [(73.2, 0.5), (6.0, 1.0), (0.0, 0.001)],
    ids=["half-decibel-on-73.2", "decibel-on-6", "permille-on-zero"],
)
def test_a_closed_form_is_held_to_a_numerical_tolerance(
    expected: float, limit: float
) -> None:
    """A decibel on 6 dB is no numerical error, whatever the row calls it."""
    problems = ccb.problems_of(_bounded(expected, limit))
    assert len(problems) == 1
    assert "more than the numerical tolerance a closed form is held to" in problems[0]
    ceiling = ccb.NUMERICAL_CEILING * max(1.0, expected)
    assert ccb.problems_of(_bounded(expected, ceiling)) == []


def test_a_mask_and_a_record_keep_to_their_shapes() -> None:
    """A mask is judged as a mask, and a record compares exactly."""
    assert ccb.problems_of(_scalar(1.0, 0.1, {"name": "mask"})) == [
        "a scalar row cannot declare mask"
    ]
    assert ccb.problems_of(_scalar(1.0, 0.1, {"name": "record"})) == [
        "a record compares exactly, not within 0.1"
    ]
    assert ccb.problems_of(_scalar(1.0, 0.0, {"name": "record"})) == []
    masked = _scalar(0.0, 0.0, {"name": "clause", "clause": "Table 1"}, kind="mask")
    masked["tolerance"]["mode"] = "mask"
    assert ccb.problems_of(masked) == ["a mask row cannot declare clause"]


def test_the_guard_fails_on_an_artefact_with_a_bad_row(tmp_path: pathlib.Path) -> None:
    """The command exits 1 and names the row; on a sound artefact it exits 0."""
    path = tmp_path / "conformance.json"
    path.write_text(json.dumps({"checks": [_scalar(1.2, 0.05, None)]}), "utf-8")
    assert ccb.main(["--artifact", str(path)]) == 1
    good = _scalar(1.2, 0.05, {"name": "printed-digit"})
    path.write_text(json.dumps({"checks": [good]}), "utf-8")
    assert ccb.main(["--artifact", str(path)]) == 0


@pytest.mark.parametrize(
    ("row", "text"),
    [
        (_scalar(0.2, 0.005, {"name": "printed-digit"}), "0.195 ... 0.205 dB"),
        (_bounded(0.707106781187, 1e-9), None),
        (_scalar(12.3, 5.0, {"name": "clause", "clause": "X"}), "7.3 ... 17.3 dB"),
    ],
)
def test_the_accepted_range_prints_at_the_decimals_of_its_limit(
    row: dict[str, Any], text: str | None
) -> None:
    """The window prints at the decimals of its limit, never coarser than the value."""
    row["unit"] = "dB"
    window = metrics.accepted_range(row)
    assert window is not None
    if text is not None:
        assert window["text"] == text
    else:
        assert window["text"] == "0.707106780 ... 0.707106782 dB"
    assert window["centre"] == row["expected"]["value"]


def test_the_point_a_window_judges_is_its_centre_plus_the_deviation() -> None:
    """Not the computed value, which is stored at the check's precision.

    The Leq of a 1 Pa sine is judged to 1e-9 dB and its computed value stored
    to four decimals, which put a passing row outside its own window; the
    deviation is stored finely enough to resolve a hundredth of the limit.
    """
    row = _bounded(90.96910013008056, 1e-9, unit="dB")
    row["computed"]["value"] = 90.9691
    row["deviation"]["value"] = 0.0
    window = metrics.accepted_range(row)
    assert window is not None
    assert window["lower"] <= window["value"] <= window["upper"]
    assert window["value"] == row["expected"]["value"]


def test_a_closed_form_exact_to_machine_rounding_shows_its_value_alone() -> None:
    """ISO 3382-1 Eq. (A.14): 0.1 shown once, exact, with no budget spent.

    The window is kept as data, machine rounding either side, and printed as
    the closed-form value, which is all a window of a few ulp has to print.
    """
    row = _exact(0.10000000000000002, unit="")
    row["computed"]["value"] = 0.1
    row["deviation"]["value"] = -1.3877787807814457e-17
    assert metrics.is_exact(row)
    window = metrics.accepted_range(row)
    assert window is not None
    assert window["exact"] is True
    assert window["text"] == "0.1"
    assert window["lower"] < window["centre"] < window["upper"]
    assert words.used_text(row) == ""
    assert metrics.utilisation(row) is None
    assert words.basis_text(row) == "closed form, machine rounding"


def test_a_closed_form_with_an_error_of_method_names_its_bound() -> None:
    """The bound and its source are printed, and the row spends a budget."""
    row = _bounded(0.5, 1e-6, unit="dB", deviation={"value": 2.5e-7})
    assert not metrics.is_exact(row)
    assert words.basis_text(row) == (
        "closed form, numerical tolerance of 1e-06 dB from the first term the "
        "limit neglects"
    )
    assert words.bound_words(row) == "1e-06 dB"
    assert words.used_text(row) == "25 %"
    failing = _exact(0.1) | {"verdict": "fail"}
    assert not metrics.is_exact(failing)


@pytest.mark.parametrize(
    ("centre", "limit", "deviation"),
    [(0.596, 0.0005, 0.0005), (-51.1, 0.05, 0.05)],
    ids=["din-45669-1-table-9", "iec-60534-8-3"],
)
def test_a_point_on_its_bound_is_on_it_in_decimal(
    centre: float, limit: float, deviation: float
) -> None:
    """0.596 + 0.0005 is the upper bound, not a float's last place past it."""
    row = _scalar(centre, limit, {"name": "printed-digit"})
    row["deviation"]["value"] = deviation
    window = metrics.accepted_range(row)
    assert window is not None
    assert window["value"] == window["upper"]


def test_a_share_of_the_allowance_has_the_window_zero_to_one() -> None:
    """In shares, with no centre and no unit: a share cannot be negative."""
    row = _scalar(0.0, 1.0, {"name": "worst-of-cells"}, cells=5, share=True)
    row["unit"] = "dB"
    row["deviation"]["value"] = 0.873
    window = metrics.accepted_range(row)
    assert window is not None
    assert (window["lower"], window["upper"], window["value"]) == (0.0, 1.0, 0.873)
    assert window["centre"] is None
    assert window["text"] == "<= 1 of each cell's half unit"


def test_a_share_of_a_limit_a_clause_gives_is_not_of_half_a_unit() -> None:
    """A just noticeable difference is a limit, not the rounding of a print."""
    row = _scalar(0.0, 1.0, {"name": "clause"}, cells=118, share=True)
    row["deviation"]["value"] = 0.964
    window = metrics.accepted_range(row)
    assert window is not None
    assert (window["lower"], window["upper"], window["value"]) == (0.0, 1.0, 0.964)
    assert window["text"] == "<= 1 of each cell's limit"


def test_a_one_sided_mask_shows_its_single_bound() -> None:
    row = {
        "kind": "mask",
        "unit": "dB",
        "tolerance": {"mode": "mask", "value": 0.0},
        "deviation": {"value": 80.0},
        "binding": {"lower": 75.0},
        "precision": 1,
    }
    window = metrics.accepted_range(row)
    assert window is not None
    assert window["text"] == ">= 75 dB"
    assert window["centre"] is None
    assert window["value"] == 80.0


def test_the_worst_of_n_cells_is_expected_near_its_limit() -> None:
    """N/(N+1): 99.7 % of the allowance for 384 cells, beside the share spent."""
    assert metrics.expected_share(384) == pytest.approx(0.9974, abs=1e-4)
    row = _scalar(0.0, 0.05, {"name": "worst-of-cells"}, cells=384)
    row["deviation"]["value"] = 0.05
    assert words.used_text(row) == "100 % (expected about 99.7 % for 384 cells)"
    assert words.basis_text(row) == "worst of 384 cells"


def test_every_registered_row_declares_a_basis() -> None:
    """The registry itself, before any row runs: the decorator carries it."""
    # Importing the report registers every row.
    import conformance_report  # noqa: PLC0415

    missing = [
        f"{check.domain} / {check.standard} / {check.quantity}"
        for check in conformance_report.CHECKS
        if check.basis is None
    ]
    assert missing == []
