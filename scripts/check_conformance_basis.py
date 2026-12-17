#!/usr/bin/env python3
#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Fail on a conformance row that does not say where its limit comes from.

Every row of the report is judged against a limit, and the report says where
that limit comes from in a closed vocabulary (rule T30 of the style guide):

* ``printed-digit``: half a unit of the last digit the source prints;
* ``clause``: a tolerance a clause states, which the row names;
* ``closed-form``: a value computed from a closed form, exact to machine
  rounding or, where its computation has an error of method, at a numerical
  tolerance whose source the row states;
* ``propagated``: a limit propagated from the half units of N rounded printed
  terms, N declared;
* ``worst-of-cells``: the worst of N printed cells, each at half a unit, N
  counted from the cells the row reads;
* ``simulation``: a simulation or an estimate held to the error of its own
  method (a grid convergence index, a sampling error, an estimator's bias);
* ``mask``: an acceptance band a clause states;
* ``record``: a fact compared exactly;
* ``reference-implementation``: the value a reference implementation computes
  run as the source prints it (the program published with the source, or an
  independent implementation of its text), at the precision it gives its
  result to or a numerical tolerance.

A name the row's tolerance contradicts is worse than none, because the report
prints it as the reason the window is as wide as it is. So the guard holds the
name to what the row applies, wherever the two can be compared:

* a row declares a basis, and one of the vocabulary;
* a ``printed-digit`` limit is exactly half a unit of the last digit the
  source prints: of the spelling the row stores (``expected.printed``, kept
  with its trailing zeros, the print of the expected value or, where the row
  holds a printed constant of the library against its exact value, of the
  computed one), or else of the expected value's shortest spelling, an
  integer read to its unit;
* a ``worst-of-cells`` row counts at least two cells, and each is held to
  half a unit: its limit is exactly half a unit of the last digit its cells
  print, which the row stores as the spelling of such a cell, or it judges
  the worst cell's share of its own allowance against 1;
* a ``clause`` row names its clause, a ``reference-implementation`` row the
  implementation it runs, and a ``propagated`` row the number of its terms;
* a ``closed-form`` row that states no bound is exact to machine rounding:
  its limit is ``ROUNDING_MULTIPLE`` times ``MACHINE_EPSILON`` of
  ``S = max(|expected|, scale)``, an absolute limit, where the operand scale
  it states is at least ``|expected|`` and is stated wherever the expected
  value is 0, so a tolerance chosen by hand with no source fails;
* a ``closed-form`` row that states the bound of its error of method states
  its size and where it comes from, in English and in Spanish
  (``basis.bound``: ``value``, ``source``, ``source_es``), and is held to an
  absolute tolerance that is that size plus machine rounding, so the limit
  is the bound the row states and never one chosen beside it; the tolerance
  is no more than ``NUMERICAL_CEILING`` of the larger of 1 and the expected
  value, and not exactly half a unit of the last digit the expected value is
  written to, which would make it a printed figure;
* the expected value of a closed form is the form evaluated, not a decimal
  written out by hand whose rounding is all the deviation reports;
* only a closed form states a bound;
* a ``mask`` is judged as a mask and a mask declares ``mask``; a ``record`` or
  a ``count`` compares exactly and a ``record`` row does too.

A row whose basis names a limit and that reports a numerical deviation
publishes the tolerance it was judged against, so the report can print its
window. Rows that declare no tolerance (their outcome is words only) are
held to the vocabulary, to the shape of their comparison and, for the worst
of N cells, to a count of at least two: there is no limit to compare a name
with, but a mask that is not one, or a worst of one cell, is wrong without
one.

The guard reads the committed ``docs/conformance.json``, which the
conformance gate regenerates from the registry on every pull request, so it
needs no scientific stack and runs in a second.

Usage::

    python scripts/check_conformance_basis.py [--artifact PATH]

Exit status 0 when every row declares a basis its tolerance agrees with.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys
from decimal import Decimal
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

ROOT = pathlib.Path(__file__).resolve().parent.parent
ARTIFACT = ROOT / "docs" / "conformance.json"

#: The vocabulary, as ``conformance.registry.Basis`` spells it. Written out
#: again rather than imported, so the guard needs nothing beyond the standard
#: library; ``tests/test_check_conformance_basis.py`` fails if the two differ.
NAMES = (
    "printed-digit",
    "clause",
    "closed-form",
    "propagated",
    "worst-of-cells",
    "simulation",
    "mask",
    "record",
    "reference-implementation",
)

#: The largest numerical tolerance a closed form may be held to, as a fraction
#: of the larger of 1 and its expected value. ``conformance.registry`` states
#: it, and ``tests/test_check_conformance_basis.py`` fails if the two differ.
NUMERICAL_CEILING = 1e-4

#: The spacing of doubles at 1, and how many of it a closed form with no
#: error of method may deviate by, of its scale: machine rounding.
#: ``conformance.registry`` states both, and
#: ``tests/test_check_conformance_basis.py`` fails if they differ.
MACHINE_EPSILON = sys.float_info.epsilon
ROUNDING_MULTIPLE = 32

#: How closely a stored limit has to equal machine rounding of the scale the
#: row stores: both are written from one evaluation, and a float's shortest
#: spelling round-trips, so the slack only absorbs the product's last bit.
_MACHINE_SLACK = 1e-9

#: The bases a count of agreeing cells may declare: the limit each cell was
#: held to, or none for an exact tally.
_COUNT_BASES = frozenset(
    {"record", "printed-digit", "clause", "closed-form", "propagated"}
)

#: How close a quotient has to sit to an integer to be one, and a limit to
#: ``5 x 10^k`` to be a half unit: the values are decimals stored in binary.
_EPS = 1e-6

#: A deviation below this fraction of the larger of 1 and the expected value
#: is the noise of a float, not the rounding of a literal.
_FLOAT_NOISE = 1e-12

#: The band, in half units of the last digit of a closed form's expected
#: value, in which a deviation is that value's own rounding or a slip in
#: writing it out: from a hundredth of a half unit to ten units.
_HAND_LOW = 0.01
_HAND_HIGH = 20.0

#: The bases whose limit is a number: a row that declares one and reports a
#: numerical deviation publishes the tolerance it was judged against.
_LIMITED = frozenset(NAMES) - {"record", "mask"}


def _half_unit_exponent(limit: float) -> int | None:
    """``k`` where *limit* is ``5 x 10^k``, else ``None``."""
    if not math.isfinite(limit) or limit <= 0.0:
        return None
    exponent = math.log10(limit / 5.0)
    nearest = round(exponent)
    return nearest if abs(exponent - nearest) < _EPS else None


def _spelling(value: float) -> str:
    """The shortest spelling of *value*, an integer written without a point."""
    return repr(float(value)).removesuffix(".0")


def _half_unit(printed: str) -> float | None:
    """Half a unit of the last digit of a printed spelling, or ``None``."""
    try:
        exponent = Decimal(printed).as_tuple().exponent
    except ArithmeticError:
        return None
    if not isinstance(exponent, int):
        return None
    return float(Decimal(5) * Decimal(10) ** (exponent - 1))


def _same(limit: float, half: float | None) -> bool:
    """Whether a limit is the half unit, up to the binary spelling of both."""
    return half is not None and math.isclose(limit, half, rel_tol=_EPS)


def _last_half_unit(value: float) -> float:
    """Half a unit of the last digit of *value*'s shortest spelling."""
    half = _half_unit(_spelling(value))
    return math.nan if half is None else half


def _limit(check: Mapping[str, Any]) -> float | None:
    """The absolute limit of a scalar row, or ``None``."""
    tolerance = check.get("tolerance") or {}
    value = tolerance.get("value")
    if value is None:
        return None
    if tolerance.get("mode") == "relative":
        expected = (check.get("expected") or {}).get("value")
        return None if expected is None else float(value) * abs(float(expected))
    return float(value)


def _printed_digit(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """A printed-digit limit is half a unit of the last digit the source prints."""
    if check.get("kind") == "count":
        return []
    if check.get("share"):
        cells = check.get("cells") or 0
        return (
            [f"judges the worst of {cells} cells, which is worst-of-cells"]
            if cells > 1
            else []
        )
    if (check.get("tolerance") or {}).get("mode") != "absolute" or limit is None:
        return ["a printed digit is an absolute limit"]
    if _half_unit_exponent(limit) is None:
        return [f"limit {limit:g} is not half a unit of a decimal place"]
    expected = (check.get("expected") or {}).get("value")
    printed = (check.get("expected") or {}).get("printed")
    if printed is None:
        if expected is None:
            return ["names no printed value to hold its limit to"]
        printed = _spelling(expected)
    else:
        problem = _printed_side(check, printed)
        if problem:
            return [problem]
    if _same(limit, _half_unit(printed)):
        return []
    return [
        f"limit {limit:g} is not half a unit of the last digit of the printed "
        f"{printed!r}"
    ]


def _printed_side(check: Mapping[str, Any], printed: str) -> str | None:
    """The stored spelling is the print of one of the two sides it compares."""
    try:
        value = float(Decimal(printed))
    except ArithmeticError:
        return f"stores {printed!r}, which is no printed value"
    expected = (check.get("expected") or {}).get("value")
    computed = (check.get("computed") or {}).get("value")
    stored = 0.5 * 10.0 ** -int(check.get("precision", 0))
    if expected is not None and math.isclose(value, expected, rel_tol=_EPS):
        return None
    if computed is not None and abs(value - computed) <= stored:
        return None
    return f"stores the printed {printed!r}, which is neither side it compares"


def _counted(check: Mapping[str, Any]) -> bool:
    """Whether a row counts the two or more cells a worst is taken over."""
    cells = check.get("cells")
    return isinstance(cells, int) and not isinstance(cells, bool) and cells >= 2


def _worst_of_cells(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """The worst of N printed cells, each at half a unit; N is counted apart."""
    problems: list[str] = []
    if check.get("share"):
        if limit != 1.0:
            problems.append("judges a share against a limit other than 1")
        return problems
    if limit is None or _half_unit_exponent(limit) is None:
        problems.append(f"limit {limit!r} is not half a unit of a decimal place")
        return problems
    printed = (check.get("expected") or {}).get("printed")
    if printed is None:
        problems.append("names no printed cell to hold its limit to")
    elif not _same(limit, _half_unit(printed)):
        problems.append(
            f"limit {limit:g} is not half a unit of the last digit its cells "
            f"print, as {printed!r}"
        )
    return problems


def _machine_rounding(check: Mapping[str, Any]) -> float | None:
    """Machine rounding of a row's scale, or ``None`` where it has no value."""
    expected = (check.get("expected") or {}).get("value")
    if expected is None:
        return None
    scale = max(abs(float(expected)), float(check.get("scale") or 0.0))
    return ROUNDING_MULTIPLE * MACHINE_EPSILON * scale


def _exact_closed_form(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """A closed form that states no bound is judged at machine rounding."""
    expected = (check.get("expected") or {}).get("value")
    scale = check.get("scale")
    if expected is None or limit is None:
        return []
    if scale is not None and float(scale) < abs(float(expected)):
        return [f"states an operand scale {scale!r} below |expected| {expected!r}"]
    machine = _machine_rounding(check) or 0.0
    if machine <= 0.0:
        return [
            "expects 0 and states no operand scale: build it with "
            "exact(..., scale=) or state the bound of its error of method"
        ]
    mode = (check.get("tolerance") or {}).get("mode")
    if mode != "absolute" or not math.isclose(limit, machine, rel_tol=_MACHINE_SLACK):
        return [
            f"limit {limit:g} is a tolerance with no stated source: a closed "
            f"form with no error of method is exact to machine rounding, "
            f"{machine:.3g} here (build it with exact(...)), and one with an "
            "error of method is built with bounded(..., bound=...) and states "
            "where its bound comes from with register(..., bound=..., bound_es=...)"
        ]
    return _hand_rounded(check)


def _closed_form(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """Machine rounding, or a stated bound plus machine rounding, and sourced."""
    bound = (check.get("basis") or {}).get("bound")
    if not bound:
        return _exact_closed_form(check, limit)
    if limit is None:
        return []
    problems = _bound_stated(bound)
    if problems:
        return problems
    tolerance = check.get("tolerance") or {}
    machine = _machine_rounding(check) or 0.0
    size = float(bound["value"])
    if tolerance.get("mode") != "absolute" or not math.isclose(
        limit, size + machine, rel_tol=_MACHINE_SLACK
    ):
        return [
            f"limit {limit:g} is not the bound it states, {size:g}, plus machine "
            f"rounding, {machine:.3g}: build it with bounded(..., bound=...)"
        ]
    expected = (check.get("expected") or {}).get("value")
    ceiling = NUMERICAL_CEILING * max(1.0, abs(expected or 0.0))
    if limit > ceiling * (1.0 + _EPS):
        return [
            f"limit {limit:g} is more than the numerical tolerance a closed "
            f"form is held to, {ceiling:g}"
        ]
    if expected and math.isclose(limit, _last_half_unit(expected), rel_tol=_EPS):
        return [
            f"limit {limit:g} is half a unit of the last digit of {expected!r}, "
            "which is a printed figure"
        ]
    return _hand_rounded(check)


def _bound_stated(bound: object) -> list[str]:
    """A bound is a positive size and its source, in English and in Spanish."""
    if not isinstance(bound, dict):
        return ["states a bound that is not a size with its source"]
    value = bound.get("value")
    if (
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value <= 0.0
    ):
        return [
            f"states a bound of size {value!r}: an error of method has a "
            "positive size, which bounded(..., bound=...) carries"
        ]
    for key, language in (("source", "English"), ("source_es", "Spanish")):
        words = bound.get(key)
        if not isinstance(words, str) or not words.strip():
            return [f"states no source of its bound in {language} ({key})"]
    return []


def _hand_rounded(check: Mapping[str, Any]) -> list[str]:
    """A closed form's expected value is the form evaluated, not a decimal.

    A value written out by hand to a few digits stands for the form only to
    its last digit, so a library that computes the form exactly deviates
    from it by the literal's own rounding, and the row reports that rounding
    as its evidence. Such a deviation sits between a hundredth of a half unit
    of the literal's last digit, above the noise of a float, and ten units of
    it, where a slip in the hand calculation ends: an exact value (0, 20,
    12.25) leaves a deviation far below that band, and a full-precision one
    has no digit left for a deviation to be the rounding of.
    """
    expected = (check.get("expected") or {}).get("value")
    deviation = (check.get("deviation") or {}).get("value")
    if expected is None or not isinstance(deviation, (int, float)):
        return []
    half = _last_half_unit(expected)
    size = abs(float(deviation))
    if not math.isfinite(half) or size <= _FLOAT_NOISE * max(1.0, abs(expected)):
        return []
    if _HAND_LOW * half < size <= _HAND_HIGH * half:
        return [
            f"expected {_spelling(expected)} is the form written out to its last "
            f"digit, and the deviation {deviation:g} is that digit's rounding; "
            "write the expression"
        ]
    return []


def _shape(check: Mapping[str, Any], name: str) -> list[str]:
    """The basis and the shape of the comparison agree."""
    kind = check.get("kind")
    problems = []
    if (kind == "mask") != (name == "mask"):
        problems.append(f"a {kind} row cannot declare {name}")
    if kind == "record" and name != "record":
        problems.append(f"a record row compares exactly, not by {name}")
    if kind == "count" and name not in _COUNT_BASES:
        problems.append(f"a count cannot declare {name}")
    if name == "record" and kind == "scalar":
        value = (check.get("tolerance") or {}).get("value")
        if value:
            problems.append(f"a record compares exactly, not within {value:g}")
    return problems


def problems_of(check: Mapping[str, Any]) -> list[str]:
    """Every way one row's basis is missing or contradicts its tolerance.

    :param check: One check, as ``docs/conformance.json`` carries it.
    :return: One line per problem, empty when the row is sound.
    """
    basis = check.get("basis") or {}
    name = basis.get("name")
    if name is None:
        return ["declares no basis"]
    if name not in NAMES:
        return [f"declares {name!r}, which is not a basis"]
    if name == "clause" and not basis.get("clause"):
        return ["declares a clause tolerance and names no clause"]
    if name == "reference-implementation" and not basis.get("clause"):
        return ["declares a reference implementation and names none"]
    if name == "propagated" and not basis.get("terms"):
        return ["declares a propagated limit and no number of terms"]
    if basis.get("bound") is not None and name != "closed-form":
        return ["states a bound, which only a closed form does"]
    problems = _shape(check, name)
    if name == "worst-of-cells" and not _counted(check):
        problems.append(
            f"counts {check.get('cells')!r} cells, and the worst of one is not one"
        )
    if check.get("tolerance") is None:
        if (
            name in _LIMITED
            and check.get("kind") == "scalar"
            and isinstance((check.get("deviation") or {}).get("value"), (int, float))
        ):
            problems.append(
                "reports a numerical deviation and publishes no tolerance to "
                "judge it against; build it with numeric(...)"
            )
        return problems
    limit = _limit(check)
    if name == "printed-digit":
        problems += _printed_digit(check, limit)
    elif name == "worst-of-cells":
        problems += _worst_of_cells(check, limit)
    elif name == "closed-form":
        problems += _closed_form(check, limit)
    return problems


def findings(checks: Iterable[Mapping[str, Any]]) -> list[str]:
    """One line per problem over every row, naming the row.

    :param checks: The rows, as the artefact carries them.
    :return: The findings, in row order.
    """
    return [
        f"{check['id']}: {problem}"
        for check in checks
        for problem in problems_of(check)
    ]


def main(argv: list[str] | None = None) -> int:
    """Run the guard over the committed artefact."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--artifact", type=pathlib.Path, default=ARTIFACT)
    args = parser.parse_args(argv)
    document = json.loads(args.artifact.read_text(encoding="utf-8"))
    lines = findings(document["checks"])
    for line in lines:
        print(line, file=sys.stderr)
    if lines:
        print(
            f"\n{len(lines)} conformance row(s) declare no basis or one their "
            "tolerance contradicts. Declare it in register(..., basis=...) "
            "(docs/contributing/tests.md, rule T30).",
            file=sys.stderr,
        )
        return 1
    print(f"[conformance-basis] {len(document['checks'])} rows, every basis sound")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
