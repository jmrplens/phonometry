#!/usr/bin/env python3
#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Fail on a conformance row that does not say where its limit comes from.

Every row of the report is judged against a limit, and the report says where
that limit comes from in a closed vocabulary (rule T30 of the style guide):

* ``printed-digit``: half a unit of the last digit the source prints;
* ``clause``: a tolerance a clause states, which the row names;
* ``closed-form``: a value computed from a closed form, at a numerical
  tolerance;
* ``propagated``: a limit propagated from the half units of N rounded printed
  terms, N declared;
* ``worst-of-cells``: the worst of N printed cells, each at half a unit, N
  counted from the cells the row reads;
* ``simulation``: a simulation held to its grid convergence index;
* ``mask``: an acceptance band a clause states;
* ``record``: a fact compared exactly.

A name the row's tolerance contradicts is worse than none, because the report
prints it as the reason the window is as wide as it is. So the guard holds the
name to what the row applies, wherever the two can be compared:

* a row declares a basis, and one of the vocabulary;
* a ``printed-digit`` limit is half a unit of a decimal place, ``5 x 10^k``,
  and the expected value (or, where the row holds a printed constant of the
  library against its exact value, the computed one) has no digit below that
  place, so the limit is half a unit of a digit the value can be printed to;
* a ``worst-of-cells`` row counts at least two cells, and each is held to
  half a unit: its limit is ``5 x 10^k``, or it judges the worst cell's share
  of its own allowance against 1;
* a ``clause`` row names its clause, and a ``propagated`` row the number of
  its terms;
* a ``closed-form`` limit is not exactly half a unit of the last digit the
  expected value is written to, which would make it a printed figure;
* a ``mask`` is judged as a mask and a mask declares ``mask``; a ``record`` or
  a ``count`` compares exactly and a ``record`` row does too.

Rows that declare no tolerance (their outcome is words only) are held to the
first rule alone: there is no limit to compare a name with.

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
)

#: The bases a count of agreeing cells may declare: the limit each cell was
#: held to, or none for an exact tally.
_COUNT_BASES = frozenset(
    {"record", "printed-digit", "clause", "closed-form", "propagated"}
)

#: How close a quotient has to sit to an integer to be one, and a limit to
#: ``5 x 10^k`` to be a half unit: the values are decimals stored in binary.
_EPS = 1e-6


def _half_unit_exponent(limit: float) -> int | None:
    """``k`` where *limit* is ``5 x 10^k``, else ``None``."""
    if not math.isfinite(limit) or limit <= 0.0:
        return None
    exponent = math.log10(limit / 5.0)
    nearest = round(exponent)
    return nearest if abs(exponent - nearest) < _EPS else None


def _on_place(value: float | None, place: int) -> bool:
    """Whether *value* has no digit below ``10^place``."""
    if value is None or not math.isfinite(value):
        return False
    quotient = value / 10.0**place
    return abs(quotient - round(quotient)) < _EPS * max(1.0, abs(quotient))


def _last_half_unit(value: float) -> float:
    """Half a unit of the last digit of *value*'s shortest spelling."""
    exponent = Decimal(repr(float(value))).normalize().as_tuple().exponent
    if not isinstance(exponent, int):
        return math.nan
    return 5.0 * 10.0 ** (exponent - 1)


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
    """A printed-digit limit is half a unit of a digit the value is printed to."""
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
    exponent = _half_unit_exponent(limit)
    if exponent is None:
        return [f"limit {limit:g} is not half a unit of a decimal place"]
    place = exponent + 1
    expected = (check.get("expected") or {}).get("value")
    computed = (check.get("computed") or {}).get("value")
    if expected == 0.0 or _on_place(expected, place) or _on_place(computed, place):
        return []
    return [
        f"limit {limit:g} is half a unit of the digit at 1e{place}, but the "
        f"expected value {expected!r} has digits below it"
    ]


def _worst_of_cells(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """The worst of N printed cells: N >= 2, each at half a unit."""
    cells = check.get("cells")
    problems = []
    if not isinstance(cells, int) or cells < 2:
        problems.append(f"counts {cells!r} cells, and the worst of one is not one")
    if check.get("share"):
        if limit != 1.0:
            problems.append("judges a share against a limit other than 1")
    elif limit is None or _half_unit_exponent(limit) is None:
        problems.append(f"limit {limit!r} is not half a unit of a decimal place")
    return problems


def _closed_form(check: Mapping[str, Any], limit: float | None) -> list[str]:
    """A numerical tolerance is not the half unit of the value's own print."""
    expected = (check.get("expected") or {}).get("value")
    if limit is None or not expected:
        return []
    if math.isclose(limit, _last_half_unit(expected), rel_tol=_EPS):
        return [
            f"limit {limit:g} is half a unit of the last digit of {expected!r}, "
            "which is a printed figure"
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
    if name == "propagated" and not basis.get("terms"):
        return ["declares a propagated limit and no number of terms"]
    if check.get("tolerance") is None:
        return []
    problems = _shape(check, name)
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
