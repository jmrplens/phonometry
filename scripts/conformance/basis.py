#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Where a row's limit comes from, in the words the report prints.

Stdlib only, and it reads the committed document, like :mod:`.metrics`: the
pull-request comment words a row's basis without the scientific stack. The
site words the same vocabulary in English and Spanish in
``site/src/components/Conformance.astro``; the names are the values of
:class:`~conformance.registry.Basis`, and the guard
``scripts/check_conformance_basis.py`` holds each row's name to its tolerance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .metrics import expected_share, is_exact, utilisation

if TYPE_CHECKING:
    from collections.abc import Mapping

#: Every basis a row may declare, in the order the style guide lists them.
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


def basis_text(check: Mapping[str, Any]) -> str:
    """The Basis column of one row.

    :param check: One check, as the artefact carries it.
    :return: The basis in words, with the clause, the number of terms, the
        number of cells or the implementation it names; a dash where the row
        declares none.
    """
    basis = check.get("basis") or {}
    name = basis.get("name")
    cells = check.get("cells")
    if name == "printed-digit":
        return "printed digit"
    if name == "clause":
        clause = basis.get("clause")
        return f"clause tolerance ({clause})" if clause else "clause tolerance"
    if name == "closed-form":
        return _closed_form_text(check)
    if name == "propagated":
        terms = int(basis.get("terms") or 0)
        noun = "term" if terms == 1 else "terms"
        return f"propagated from {terms} rounded {noun}"
    if name == "worst-of-cells":
        return f"worst of {cells} cells" if cells else "worst of the cells"
    if name == "simulation":
        return "simulation or estimate, the error of its method"
    if name == "mask":
        clause = basis.get("clause")
        return f"mask ({clause})" if clause else "mask"
    if name == "record":
        return "record, exact"
    if name == "reference-implementation":
        implementation = basis.get("clause")
        return (
            f"reference implementation ({implementation})"
            if implementation
            else "reference implementation"
        )
    return "-"


def tolerance_words(check: Mapping[str, Any]) -> str:
    """A row's tolerance in words: ``1e-06 dB``, or ``1e-06 of the value``.

    :param check: One check, as the artefact carries it.
    :return: The tolerance, with its unit or the words of a relative one; an
        empty string where the row declares none.
    """
    tolerance = check.get("tolerance") or {}
    value = tolerance.get("value")
    if value is None:
        return ""
    if tolerance.get("mode") == "relative":
        return f"{float(value):g} of the value"
    unit = check.get("unit") or ""
    return f"{float(value):g} {unit}".rstrip()


def _closed_form_text(check: Mapping[str, Any]) -> str:
    """The Basis column of a closed form: exact, or the bound it states.

    A closed form with no error of method is judged at machine rounding of
    its operands' scale; one with an error of method states its tolerance
    and where that bound comes from.
    """
    bound = (check.get("basis") or {}).get("bound")
    if not bound:
        return "closed form, exact to machine rounding"
    words = tolerance_words(check)
    return (
        f"closed form, numerical tolerance of {words} from {bound}"
        if words
        else f"closed form, numerical tolerance from {bound}"
    )


def used_text(check: Mapping[str, Any]) -> str:
    """The Used column of one row.

    The share of its limit the row spends, and for the worst of N printed
    cells the share the worst of N exact cells is expected to spend beside it,
    so a worst cell near its limit reads as what it is.

    :param check: One check, as the artefact carries it.
    :return: The share as a percentage, a dash where the row has no limit
        to spend, or nothing for a closed form exact to machine rounding,
        whose limit is no budget.
    """
    if is_exact(check):
        return ""
    fraction = utilisation(check)
    if fraction is None:
        return "-"
    text = f"{fraction * 100:.0f} %"
    cells = check.get("cells")
    if (check.get("basis") or {}).get("name") == "worst-of-cells" and cells:
        share = expected_share(int(cells)) * 100
        text += f" (expected about {share:.1f} % for {cells} cells)"
    return text
