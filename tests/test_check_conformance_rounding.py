#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The gate against a conformance row that rounds what it judges or pads its limit.

``scripts/check_conformance_rounding.py`` reads every function of the domain
modules and refuses two shapes: a computed side that reaches its builder
rounded, which reports a deviation of zero for any value within half a unit,
and a slack added to a limit, which publishes a limit the source never printed.
The tests below hold each shape it refuses, each it lets through, and the two
ways its exemption table can rot.
"""

from __future__ import annotations

import pathlib
import sys

_SCRIPTS = str(pathlib.Path(__file__).resolve().parent.parent / "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import check_conformance_rounding as ccr


def _row(body: str, *, helpers: str = "") -> list[ccr.Finding]:
    """The findings of one domain module holding a single row with *body*."""
    source = f"{helpers}\n\ndef _chk_row():\n{body}\n"
    return ccr.scan_source(source, "example")


def test_the_domains_round_nothing_they_judge() -> None:
    """The tree as it stands: every finding is fixed or exempted with a reason."""
    assert ccr.problems(ccr.scan(), ccr.EXEMPT) == []


def test_a_rounded_computed_value_is_refused() -> None:
    """``round(got, 1)`` handed to ``numeric`` reports a deviation of zero."""
    findings = _row("    got = lib()\n    return numeric(1.2, round(got, 1), 0.05)")
    assert [finding.what for finding in findings] == [
        "the computed side of numeric() is rounded: round()"
    ]


def test_a_name_assigned_from_a_rounded_value_is_refused() -> None:
    """The rounding one assignment away from the builder is the same rounding."""
    findings = _row(
        "    got = np.round(lib(), 2)\n"
        "    worst = max(abs(got - 1.0))\n"
        "    return numeric(0.0, worst, 0.005)"
    )
    assert len(findings) == 1
    assert "worst, assigned from a rounded value" in findings[0].what


def test_a_count_of_cells_that_agree_once_rounded_is_refused() -> None:
    """A helper that returns a rounded value rounds whatever calls it."""
    findings = _row(
        "    matching = sum(1 for c, p in zip(lib(), TABLE) if _r(c) == p)\n"
        "    return count(matching, 9, subject='cells')",
        helpers="def _r(value):\n    return round(value, 2)",
    )
    assert [finding.what for finding in findings] == [
        "the computed side of count() is rounded: matching, assigned from a "
        "rounded value"
    ]


def test_a_count_through_isclose_of_a_rounded_value_is_refused() -> None:
    """``math.isclose(round(x, 1), p)`` and ``np.allclose`` carry the rounding."""
    findings = _row(
        "    got = lib()\n"
        "    return count(int(math.isclose(round(got, 1), 1.2)), 1, subject='cells')"
    )
    assert [finding.what for finding in findings] == [
        "the computed side of count() is rounded: round()"
    ]
    findings = _row(
        "    got = lib()\n"
        "    return count(int(np.allclose(np.round(got, 1), P)), 1, subject='tables')"
    )
    assert [finding.what for finding in findings] == [
        "the computed side of count() is rounded: np.round()"
    ]


def test_a_hand_built_verdict_on_a_rounded_value_is_refused() -> None:
    """``Outcome(passed=round(x) == 26)`` is a rounded comparison too."""
    findings = _row(
        "    x = lib()\n"
        "    return Outcome(expected='26', computed=f'{x:.2f}', delta='', "
        "passed=round(x) == 26)"
    )
    assert len(findings) == 1
    assert "Outcome()" in findings[0].what


def test_a_rounding_that_only_builds_an_input_passes() -> None:
    """A sample index rounded and handed to the library does not reach the verdict."""
    findings = _row(
        "    first = round(0.1 * FS)\n"
        "    response = np.zeros(first + 10)\n"
        "    result = lib(response)\n"
        "    return numeric(40.0, result.ts, 0.01)"
    )
    assert findings == []


def test_a_rounding_in_a_label_or_an_index_passes() -> None:
    """A label is display and an index picks a cell; neither is the value judged."""
    findings = _row(
        "    spectrum = lib()\n"
        "    value = spectrum[round(1000 / DF)]\n"
        "    return numeric(1.0, value, 0.05, computed_label=f'{round(value, 1)}')"
    )
    assert findings == []


def test_the_decade_of_a_printed_value_is_no_rounding() -> None:
    """``floor(log10(x))`` places a printed digit; it rounds no value."""
    findings = _row(
        "    got = lib()\n"
        "    limit = 10.0 ** (math.floor(math.log10(abs(P))) - 2) / 2.0\n"
        "    share = abs(got - P) / limit\n"
        "    return numeric(0.0, share, 1.0)"
    )
    assert findings == []


def test_a_slack_added_to_a_limit_is_refused() -> None:
    """``0.1 + 1e-9`` is a limit the source never printed."""
    findings = _row("    return numeric(28.9, lib(), 0.1 + 1e-9)")
    assert [finding.what for finding in findings] == [
        "the limit of numeric() carries a slack of 1e-09"
    ]


def test_a_slack_in_a_module_constant_handed_to_a_helper_is_refused() -> None:
    """The slack one name away, given to a helper's tolerance, is the same slack."""
    source = (
        "_HALF = 0.05 + 1e-9\n\n"
        "def _cells_within(got, printed, tol):\n"
        "    return sum(abs(got - printed) <= tol)\n\n"
        "def _chk_row():\n"
        "    return count(_cells_within(lib(), TABLE, _HALF), 9, subject='cells')\n"
    )
    findings = ccr.scan_source(source, "example")
    assert [finding.what for finding in findings] == [
        "the limit given to _cells_within() carries a slack of 1e-09"
    ]


def test_a_hand_written_limit_with_a_slack_is_refused() -> None:
    """``worst <= tol + 1e-9`` pads the limit outside any builder."""
    findings = _row(
        "    worst = lib()\n    return Outcome('', '', '', worst <= 0.05 + 1e-9)"
    )
    assert [finding.what for finding in findings] == [
        "a hand-written limit carries a slack of 1e-09"
    ]


def test_a_slack_given_to_a_tie_helper_or_a_tolerance_keyword_is_refused() -> None:
    """The registry's ties, the bounds of ``mask`` and an isclose tolerance."""
    for body, callee in (
        ("    return Outcome('', '', '', within(lib(), 0.05 + 1e-9))", "within"),
        (
            "    return count(sum(within_cells(lib(), limit=0.05 + 1e-9)), 9)",
            "within_cells",
        ),
        ("    return mask(computed=lib(), deviation=d, upper=0.05 + 1e-9)", "mask"),
        (
            "    return count(int(math.isclose(lib(), P, abs_tol=0.05 + 1e-9)), 1)",
            "math.isclose",
        ),
        (
            "    return count(int(np.isclose(lib(), P, atol=0.05 + 1e-6).all()), 1)",
            "np.isclose",
        ),
    ):
        findings = _row(body)
        assert f"the limit given to {callee}() carries a slack" in " ".join(
            finding.what for finding in findings
        ), body


def test_a_slack_on_either_side_of_a_hand_written_comparison_is_refused() -> None:
    """``abs(d) - 1e-9 <= tol`` and ``0.05 + 1e-9 >= abs(d)`` pad the limit too."""
    for body in (
        "    return Outcome('', '', '', abs(lib()) - 1e-9 <= 0.05)",
        "    return Outcome('', '', '', 0.05 + 1e-9 >= abs(lib()))",
        "    return Outcome('', '', '', abs(lib()) > 0.05 + 1e-9)",
    ):
        assert [finding.what for finding in _row(body)] == [
            "a hand-written limit carries a slack of 1e-09"
        ], body


def test_a_tolerance_of_its_own_size_is_no_slack() -> None:
    """A derived limit with a small term of its own is not a slack below 1e-6."""
    assert _row("    return numeric(1.0, lib(), 0.02 + 0.01 * 0.44)") == []


def test_an_exemption_needs_a_finding_and_a_reason() -> None:
    """A stale exemption and an empty reason both fail, so the table cannot rot."""
    finding = ccr.Finding("example", "_chk_row", 3, "the computed side is rounded")
    assert ccr.problems([finding], {"example._chk_row": "the clause rounds"}) == []
    assert ccr.problems([], {"example._chk_row": "the clause rounds"}) == [
        "example._chk_row: exempted, but rounds nothing and pads no limit any "
        "more; remove it"
    ]
    assert ccr.problems([finding], {"example._chk_row": ""}) == [
        "example._chk_row: exempted without a reason"
    ]
