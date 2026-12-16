#!/usr/bin/env python3
#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Fail on a conformance row that rounds what it judges or pads its limit.

A row in ``scripts/conformance/domains/`` compares what the library computes
with what a source prints, within a limit: half a unit of the last printed
digit, the tolerance the clause states, or a numerical tolerance derived and
said. Two shapes defeat that comparison while the row still reads Pass.

* **The computed side is rounded before it is compared.** ``round(got, 2) ==
  printed`` passes any value within half a unit, and so does a count of cells
  that agree once rounded, but the row reports a deviation of zero and a share
  of its tolerance of zero: the evidence is rounded away. Rounding a value to
  the print hides a value 0.49 units off and one 0.0001 off alike. The share a
  check spends is the point of the report, so the computed value reaches the
  builder as it came from the library.
* **A slack is added to the limit.** ``0.1 + 1e-9`` publishes a limit the
  source never printed and absorbs whatever lands just past it. A value that
  lies on its limit on paper and a few units in the last place past it in
  binary is a tie, and :func:`conformance.registry.numeric` already settles
  ties by one named slack relative to the limit; a row adds none of its own.

The scan reads every function and lambda of the domain modules through
``ast``. The computed side is the second argument of ``numeric`` and
``record`` (or ``computed=``), the ``deviation=`` of ``mask``, the first
argument of ``count``, the ``computed`` of ``printed_share`` and the verdict of
an ``Outcome`` built by hand. A rounding call (``round``, ``numpy.round``,
``rint``, ``around``, ``fix``, ``trunc``, ``floor``, ``ceil``, ``math.floor``,
``math.ceil``, ``.round()``, ``.quantize()``, ``float`` of a formatted string,
``int(x + 0.5)``, or a helper of the same module that returns one) reaches it
directly, through a name assigned from it, or through the arithmetic and the
containers between the two. A rounding that only builds an input for the
library, an index or a label does not reach it: a call to anything else stops
the trail. The limit is the third argument of ``numeric`` (or ``tol=``), the
second of ``within`` and ``within_cells`` (or ``limit=``), a parameter of a
module's own helper named for one, the keywords ``lower``, ``upper``,
``abs_tol``, ``atol``, ``rel_tol``, ``rtol`` and ``tolerance`` of any call,
and either side of a hand-written ``<=``, ``<``, ``>=`` or ``>``; a constant
of at most 1e-6 added to or taken from it is the slack.

Usage::

    python scripts/check_conformance_rounding.py

Exit status 0 when no row rounds its computed side or pads its limit, other
than the rows :data:`EXEMPT` names with the reason.
"""

from __future__ import annotations

import argparse
import ast
import pathlib
import re
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOMAINS = ROOT / "scripts" / "conformance" / "domains"

#: Rows whose rounding is what the source prescribes, keyed
#: ``'<module>.<function>'`` with the reason. A row that no longer rounds
#: fails, so the list cannot rot.
EXEMPT: dict[str, str] = {
    "noise_reducing_devices._chk_reflection_comb": (
        "np.round builds the base-ten band centres of the expected comb, "
        "1000 x 10^(n/10), which the deviation is taken from; the library's "
        "reflection index reaches the builder unrounded"
    ),
}

#: The builders and where each takes its computed side: a position, a keyword,
#: or both.
_COMPUTED_SLOTS: dict[str, tuple[int | None, str | None]] = {
    "numeric": (1, "computed"),
    "record": (1, "computed"),
    "mask": (None, "deviation"),
    "count": (0, "matching"),
    "printed_share": (1, "computed"),
    "Outcome": (3, "passed"),
}

#: Calls a value passes through unchanged in kind: arithmetic, containers and
#: reductions. A rounded value inside one of these is still the rounded value.
_CARRIERS = {
    "abs",
    "all",
    "any",
    "bool",
    "dict",
    "float",
    "int",
    "len",
    "list",
    "max",
    "min",
    "sorted",
    "sum",
    "tuple",
    "zip",
    "math.isclose",
    "np.abs",
    "np.all",
    "np.any",
    "np.array",
    "np.asarray",
    "np.count_nonzero",
    "np.max",
    "np.mean",
    "np.min",
    "np.sum",
    "np.equal",
    "np.isclose",
    "np.allclose",
    "np.array_equal",
    "np.flatnonzero",
}

_NUMPY = {"np", "numpy"}
_NUMPY_ROUNDING = {"round", "rint", "around", "round_", "fix", "trunc", "floor", "ceil"}
_MATH_ROUNDING = {"floor", "ceil", "trunc"}

#: Up to this a constant added to a limit is a slack, not a tolerance term.
_SLACK_CEILING = 1e-6


@dataclass(frozen=True)
class Finding:
    """One rounding or one slack, where it stands and what it is."""

    module: str
    function: str
    line: int
    what: str

    @property
    def key(self) -> str:
        """The exemption key of the row it stands in."""
        return f"{self.module}.{self.function}"


def _call_name(node: ast.Call) -> str:
    """Dotted name of a call's target, as far as it is a name."""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        base = func.value
        if isinstance(base, ast.Name):
            return f"{base.id}.{func.attr}"
        return f"?.{func.attr}"
    return "?"


def _short(name: str) -> str:
    """A call name with a numpy alias written as ``np``."""
    head, _, tail = name.partition(".")
    return f"np.{tail}" if head in _NUMPY and tail else name


def _is_rounding(node: ast.Call, helpers: set[str]) -> str | None:
    """The kind of rounding a call is, or ``None``."""
    func = node.func
    name = _call_name(node)
    if isinstance(func, ast.Name):
        if func.id == "round":
            return "round()"
        if func.id in helpers:
            return f"{func.id}() returns a rounded value"
        if func.id == "float" and node.args and _formats(node.args[0]):
            return "float() of a formatted string"
        if func.id == "int" and node.args and _adds_a_half(node.args[0]):
            return "int(x + 0.5)"
    if isinstance(func, ast.Attribute):
        head = name.split(".", 1)[0]
        if head in _NUMPY and func.attr in _NUMPY_ROUNDING:
            return f"{_short(name)}()"
        if head == "math" and func.attr in _MATH_ROUNDING:
            if node.args and _is_log10(node.args[0]):
                # The decade of a value, which places its last printed digit;
                # it rounds no value.
                return None
            return f"{name}()"
        if func.attr == "round" and head not in _NUMPY:
            return ".round()"
        if func.attr == "quantize":
            return ".quantize()"
    return None


def _is_log10(node: ast.expr) -> bool:
    """Whether an expression is a call to ``log10`` (of math or numpy)."""
    return isinstance(node, ast.Call) and _call_name(node).rsplit(".", 1)[-1] == "log10"


def _formats(node: ast.expr) -> bool:
    """Whether an expression formats a number to a fixed precision."""
    if isinstance(node, ast.JoinedStr):
        return any(
            isinstance(value, ast.FormattedValue) and value.format_spec is not None
            for value in node.values
        )
    if isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name) and func.id == "format":
            return True
        if isinstance(func, ast.Attribute) and func.attr == "format":
            return True
    return (
        isinstance(node, ast.BinOp)
        and isinstance(node.op, ast.Mod)
        and isinstance(node.left, ast.Constant)
        and isinstance(node.left.value, str)
    )


def _adds_a_half(node: ast.expr) -> bool:
    """Whether an expression is ``x + 0.5``."""
    return (
        isinstance(node, ast.BinOp)
        and isinstance(node.op, ast.Add)
        and isinstance(node.right, ast.Constant)
        # The literal half of int(x + 0.5).
        and node.right.value == 0.5  # noqa: PLR2004
    )


def _reaching(node: ast.AST) -> Iterator[ast.AST]:
    """The nodes whose value reaches *node*'s value unchanged in kind.

    Arithmetic, comparisons, containers, comprehensions, subscripted values
    and the carrier calls pass a value on; any other call, a subscript's index,
    a keyword's value of a non-carrier and a formatted string stop it.
    """
    yield node
    children: list[ast.AST] = []
    if isinstance(node, ast.Call):
        if _short(_call_name(node)) in _CARRIERS:
            children = [*node.args, *(keyword.value for keyword in node.keywords)]
    elif isinstance(node, ast.Subscript):
        children = [node.value]
    elif isinstance(node, ast.JoinedStr | ast.Lambda):
        children = []
    elif isinstance(node, ast.comprehension):
        children = [node.iter, *node.ifs]
    elif isinstance(node, ast.ListComp | ast.SetComp | ast.GeneratorExp):
        children = [node.elt, *node.generators]
    elif isinstance(node, ast.DictComp):
        children = [node.key, node.value, *node.generators]
    else:
        children = list(ast.iter_child_nodes(node))
    for child in children:
        yield from _reaching(child)


def _rounding_in(node: ast.AST, helpers: set[str], tainted: set[str]) -> str | None:
    """The rounding that reaches *node*'s value, directly or by a name."""
    for inner in _reaching(node):
        if isinstance(inner, ast.Call):
            kind = _is_rounding(inner, helpers)
            if kind is not None:
                return kind
        if isinstance(inner, ast.Name) and inner.id in tainted:
            return f"{inner.id}, assigned from a rounded value"
    return None


def _scopes(
    tree: ast.Module,
) -> list[ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda]:
    """Every function and lambda of a module."""
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda)
    ]


def _own_nodes(scope: ast.AST) -> list[ast.AST]:
    """The nodes of a scope, without those of the scopes nested in it."""
    found: list[ast.AST] = []
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        found.append(node)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
            continue
        stack.extend(ast.iter_child_nodes(node))
    return found


def _rounding_helpers(scopes: Iterable[ast.AST]) -> set[str]:
    """Functions of the module whose return value is a rounded one."""
    helpers: set[str] = set()
    changed = True
    while changed:
        changed = False
        for scope in scopes:
            if not isinstance(scope, ast.FunctionDef) or scope.name in helpers:
                continue
            for node in _own_nodes(scope):
                if (
                    isinstance(node, ast.Return)
                    and node.value is not None
                    and _rounding_in(node.value, helpers, set()) is not None
                ):
                    helpers.add(scope.name)
                    changed = True
                    break
    return helpers


def _targets(node: ast.AST) -> list[str]:
    """Names an assignment binds."""
    if isinstance(node, ast.Assign):
        targets: list[ast.expr] = list(node.targets)
    elif isinstance(
        node,
        ast.AnnAssign | ast.AugAssign | ast.NamedExpr | ast.For | ast.comprehension,
    ):
        targets = [node.target]
    else:
        return []
    return [
        name.id
        for target in targets
        for name in ast.walk(target)
        if isinstance(name, ast.Name)
    ]


def _assigned_value(node: ast.AST) -> ast.AST | None:
    """The value an assignment binds its names to."""
    if isinstance(node, ast.Assign | ast.AnnAssign | ast.AugAssign | ast.NamedExpr):
        return node.value
    if isinstance(node, ast.For | ast.comprehension):
        return node.iter
    return None


def _tainted(nodes: list[ast.AST], helpers: set[str]) -> set[str]:
    """Names of a scope that hold a rounded value."""
    tainted: set[str] = set()
    for _ in range(4):
        before = len(tainted)
        for node in nodes:
            value = _assigned_value(node)
            if value is not None and _rounding_in(value, helpers, tainted):
                tainted.update(_targets(node))
        if len(tainted) == before:
            break
    return tainted


def _slot(call: ast.Call, builder: str) -> ast.expr | None:
    """The computed side a builder call is given."""
    position, keyword = _COMPUTED_SLOTS[builder]
    for given in call.keywords:
        if given.arg == keyword:
            return given.value
    if position is not None and len(call.args) > position:
        return call.args[position]
    return None


def _builder(call: ast.Call) -> str | None:
    """The builder a call is, by its last name."""
    name = _call_name(call).rsplit(".", 1)[-1]
    return name if name in _COMPUTED_SLOTS else None


def _slack(node: ast.expr) -> float | None:
    """The constant below the ceiling added to or taken from *node*, if any."""
    for inner in ast.walk(node):
        if isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.Add | ast.Sub):
            for side in (inner.left, inner.right):
                if (
                    isinstance(side, ast.Constant)
                    and isinstance(side.value, int | float)
                    and not isinstance(side.value, bool)
                    and 0.0 < abs(side.value) <= _SLACK_CEILING
                ):
                    return float(side.value)
    return None


def _constants(tree: ast.Module) -> dict[str, ast.expr]:
    """Module-level names bound once to an expression."""
    found: dict[str, ast.expr] = {}
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
            target = statement.targets[0]
            if isinstance(target, ast.Name):
                found[target.id] = statement.value
        elif (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.value is not None
        ):
            found[statement.target.id] = statement.value
    return found


def _limit_slack(
    node: ast.expr, local: dict[str, ast.expr], module: dict[str, ast.expr]
) -> float | None:
    """The slack a limit expression carries, or a name in it is bound to."""
    slack = _slack(node)
    for name in ast.walk(node):
        if slack is not None:
            break
        if isinstance(name, ast.Name):
            bound = local.get(name.id, module.get(name.id))
            if bound is not None:
                slack = _slack(bound)
    return slack


#: Parameter names of a module's own helpers that take a limit.
_LIMIT_PARAMETER = re.compile(r"tol|limit|bound|allow|half", re.IGNORECASE)


def _limit_parameters(scopes: Iterable[ast.AST]) -> dict[str, list[str]]:
    """The parameters of each function of a module, by function name."""
    return {
        scope.name: [
            argument.arg for argument in (*scope.args.posonlyargs, *scope.args.args)
        ]
        + [argument.arg for argument in scope.args.kwonlyargs]
        for scope in scopes
        if isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef)
    }


def _limits_given(call: ast.Call, parameters: dict[str, list[str]]) -> list[ast.expr]:
    """The arguments a call gives to parameters that take a limit."""
    if not isinstance(call.func, ast.Name):
        return []
    names = parameters.get(call.func.id, [])
    given = [
        argument
        for name, argument in zip(names, call.args, strict=False)
        if _LIMIT_PARAMETER.search(name)
    ]
    given.extend(
        keyword.value
        for keyword in call.keywords
        if keyword.arg is not None and _LIMIT_PARAMETER.search(keyword.arg)
    )
    return given


#: The tie helpers of the registry and their kin: the limit is the second
#: argument or ``limit=``.
_TIE_HELPERS = {"within", "within_cells", "_within"}

#: Keywords that take a limit in any call: the bounds of ``mask``, the
#: tolerances of ``math.isclose`` and ``numpy.isclose`` and a helper's own.
_LIMIT_KEYWORDS = {"lower", "upper", "abs_tol", "atol", "rel_tol", "rtol", "tolerance"}


def _limits_of_any_call(call: ast.Call) -> list[ast.expr]:
    """The limits a call gives by the registry's names, whoever defines it."""
    given = [
        keyword.value
        for keyword in call.keywords
        if keyword.arg in _LIMIT_KEYWORDS
        or (
            keyword.arg == "limit"
            and _call_name(call).rsplit(".", 1)[-1] in _TIE_HELPERS
        )
    ]
    if _call_name(call).rsplit(".", 1)[-1] in _TIE_HELPERS and len(call.args) > 1:
        given.append(call.args[1])
    return given


def _scope_name(scope: ast.AST, parents: dict[ast.AST, ast.AST]) -> str:
    """The name of the function a scope is, or encloses a lambda in."""
    node: ast.AST | None = scope
    while node is not None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            return node.name
        node = parents.get(node)
    return "<module>"


def scan_source(source: str, module: str) -> list[Finding]:
    """Every rounding of a computed side and every padded limit in *source*.

    :param source: The text of a domain module.
    :param module: Its name, for the findings.
    :return: The findings, in source order.
    """
    tree = ast.parse(source)
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    scopes = _scopes(tree)
    helpers = _rounding_helpers(scopes)
    module_constants = _constants(tree)
    parameters = _limit_parameters(scopes)
    findings: list[Finding] = []
    for scope in scopes:
        nodes = _own_nodes(scope)
        tainted = _tainted(nodes, helpers)
        local = {
            name: value
            for node in nodes
            if isinstance(node, ast.Assign) and (value := node.value) is not None
            for name in _targets(node)
        }
        name = _scope_name(scope, parents)
        for node in nodes:
            if isinstance(node, ast.Call) and (builder := _builder(node)) is not None:
                computed = _slot(node, builder)
                if computed is not None:
                    kind = _rounding_in(computed, helpers, tainted)
                    if kind is not None:
                        findings.append(
                            Finding(
                                module,
                                name,
                                node.lineno,
                                f"the computed side of {builder}() is rounded: {kind}",
                            )
                        )
                if builder == "numeric":
                    limit = next(
                        (given.value for given in node.keywords if given.arg == "tol"),
                        node.args[2] if len(node.args) > 2 else None,  # noqa: PLR2004
                    )
                    if limit is not None:
                        slack = _limit_slack(limit, local, module_constants)
                        if slack is not None:
                            findings.append(
                                Finding(
                                    module,
                                    name,
                                    node.lineno,
                                    f"the limit of numeric() carries a slack of {slack:g}",
                                )
                            )
            if isinstance(node, ast.Call):
                own = _limits_given(node, parameters)
                limits = own + [
                    limit
                    for limit in _limits_of_any_call(node)
                    if all(limit is not other for other in own)
                ]
                for limit in limits:
                    slack = _limit_slack(limit, local, module_constants)
                    if slack is not None:
                        findings.append(
                            Finding(
                                module,
                                name,
                                node.lineno,
                                f"the limit given to {_call_name(node)}() carries a "
                                f"slack of {slack:g}",
                            )
                        )
            if (
                isinstance(node, ast.Compare)
                and len(node.ops) == 1
                and isinstance(node.ops[0], ast.LtE | ast.Lt | ast.GtE | ast.Gt)
            ):
                slack = _limit_slack(node.left, local, module_constants)
                if slack is None:
                    slack = _limit_slack(node.comparators[0], local, module_constants)
                if slack is not None:
                    findings.append(
                        Finding(
                            module,
                            name,
                            node.lineno,
                            f"a hand-written limit carries a slack of {slack:g}",
                        )
                    )
    return sorted(set(findings), key=lambda finding: (finding.line, finding.what))


def scan(directory: pathlib.Path = DOMAINS) -> list[Finding]:
    """Scan every domain module under *directory*.

    :param directory: Where the domain modules live.
    :return: The findings of every module.
    """
    findings: list[Finding] = []
    for path in sorted(directory.glob("*.py")):
        findings.extend(scan_source(path.read_text(encoding="utf-8"), path.stem))
    return findings


def problems(findings: Iterable[Finding], exempt: dict[str, str]) -> list[str]:
    """The findings no exemption covers, and the exemptions nothing needs.

    :param findings: What the scan found.
    :param exempt: The exemptions, keyed by row with the reason.
    :return: One line per problem.
    """
    found = list(findings)
    keys = {finding.key for finding in found}
    lines = [
        f"{finding.module}.py:{finding.line}: {finding.function}: {finding.what}"
        for finding in found
        if finding.key not in exempt
    ]
    lines.extend(
        f"{key}: exempted, but rounds nothing and pads no limit any more; remove it"
        for key in sorted(set(exempt) - keys)
    )
    lines.extend(
        f"{key}: exempted without a reason"
        for key, reason in exempt.items()
        if not reason
    )
    return lines


def main(argv: list[str] | None = None) -> int:
    """Run the scan and report.

    :param argv: Command-line arguments (none are taken).
    :return: The exit status.
    """
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    lines = problems(scan(), EXEMPT)
    for line in lines:
        print(line, file=sys.stderr)
    if lines:
        print(
            f"{len(lines)} conformance row(s) round what they judge or pad their "
            "limit: compare the value the library computes, at the limit the "
            "source prints or states.",
            file=sys.stderr,
        )
        return 1
    print("No conformance row rounds its computed side or pads its limit.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
