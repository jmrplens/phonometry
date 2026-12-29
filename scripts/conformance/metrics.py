#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the artefact's numbers mean, once they are numbers.

Stdlib only, and it reads the committed document rather than the registry, so
the pull-request comment can answer these questions without installing the
scientific stack or re-running a 45-second harness to learn what a file it can
already read says.

The one question here is the one the Markdown report could never answer: **how
much of its published tolerance does a check consume?** Nothing computed it
before because nothing recorded the limit - the tolerance lived inside the
comparison and was gone the moment the verdict was decided.

``Conformance.astro`` computes the same figure in TypeScript for the site. Two
implementations of one formula is the price of two runtimes; the formula is
short, it is stated in both places, and the fixtures in
``tests/test_conformance_artifact.py`` pin this one.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


def is_exact(check: Mapping[str, Any]) -> bool:
    """Whether a row is a closed form that came out exact to machine rounding.

    A closed form that states no bound for an error of method is judged at
    machine rounding of its operands' scale, and one that passes there has no
    deviation worth a digit: the digits it has are the CPU's, not the
    library's. Its window is the closed-form value alone and it spends no
    budget.

    :param check: One check, as the artefact carries it.
    :return: ``True`` for a passing closed form with no stated bound.
    """
    basis = check.get("basis") or {}
    return (
        basis.get("name") == "closed-form"
        and not basis.get("bound")
        and check.get("kind") == "scalar"
        and check.get("verdict") == "pass"
        and (check.get("tolerance") or {}).get("mode") == "absolute"
    )


def utilisation(check: Mapping[str, Any]) -> float | None:
    """The fraction of its published limit a check's deviation consumes.

    Never used to decide a verdict. The stored verdict was decided at full
    precision before any rounding, and a deviation one quantum under its limit
    rounds onto it, so re-deriving a judgement from this number would flip a
    verdict the harness got right.

    :param check: One check, as the artefact carries it.
    :return: The fraction, where ``1.0`` means the deviation sits exactly on the
        limit; ``None`` where the question has no answer, which is a check that
        declares no tolerance, a mask bounded on only one side, or a closed
        form exact to machine rounding (:func:`is_exact`), whose limit is no
        budget a change could spend.
    """
    stored = check["deviation"].get("value")
    tolerance = check.get("tolerance")
    if stored is None or tolerance is None or is_exact(check):
        return None
    deviation = float(stored)
    if tolerance["mode"] == "mask":
        return _mask_utilisation(deviation, check.get("binding") or {})
    spent = _limit(tolerance, check)
    if spent > 0:
        return abs(deviation) / spent
    # A limit of zero is an exact-match check: it is either spent or it is not.
    return 0.0 if deviation == 0 else 1.0


def limit(check: Mapping[str, Any]) -> float | None:
    """The absolute limit a check's deviation is judged against.

    The figure :func:`utilisation` divides by, which is also what the stored
    deviation has to resolve a hundredth of
    (:func:`~conformance.registry.deviation_places`).

    :param check: One check, as the artefact carries it.
    :return: The tolerance, the tolerance times the expected value where it is
        relative, or half the width of a mask's band; ``None`` where the check
        declares no tolerance or its mask is bounded on one side only.
    """
    tolerance = check.get("tolerance")
    if tolerance is None:
        return None
    if tolerance["mode"] == "mask":
        binding = check.get("binding") or {}
        lower, upper = binding.get("lower"), binding.get("upper")
        if lower is None or upper is None:
            return None
        return (float(upper) - float(lower)) / 2.0
    return _limit(tolerance, check)


def _limit(tolerance: Mapping[str, Any], check: Mapping[str, Any]) -> float:
    """The absolute limit, whichever way the tolerance was declared."""
    value = float(tolerance.get("value") or 0.0)
    if tolerance["mode"] == "relative":
        return value * abs(float((check.get("expected") or {}).get("value") or 0.0))
    return value


def _mask_utilisation(deviation: float, binding: Mapping[str, Any]) -> float | None:
    """How far across its acceptance band a mask deviation sits.

    Measured from the centre of the band outwards, so ``1.0`` is an edge and
    ``0`` is dead centre. A band open on one side has no centre and no width,
    so it has no answer.
    """
    stored_lower, stored_upper = binding.get("lower"), binding.get("upper")
    if stored_lower is None or stored_upper is None:
        return None
    lower, upper = float(stored_lower), float(stored_upper)
    half = (upper - lower) / 2.0
    if half <= 0:
        return None
    return abs(deviation - (upper + lower) / 2.0) / half


#: The most decimals a bound of an accepted range is printed to.
_MAX_RANGE_PLACES = 15

#: Significant digits a limit keeps when it sets the decimals of its range.
_LIMIT_FIGURES = 3


def _decimals(value: float, cap: int = _MAX_RANGE_PLACES) -> int:
    """Decimals of the shortest spelling of *value*, at most *cap*."""
    exponent = Decimal(repr(float(value))).normalize().as_tuple().exponent
    if not isinstance(exponent, int):
        return 0
    return max(0, min(-exponent, cap))


def _limit_decimals(limit_value: float) -> int:
    """Decimals that print a limit to its first three significant digits."""
    if limit_value <= 0.0 or not math.isfinite(limit_value):
        return 0
    return _decimals(float(f"{limit_value:.{_LIMIT_FIGURES}g}"))


def _bound_text(value: float | Decimal, places: int) -> str:
    """One bound, at *places* decimals, with a negative zero dropped."""
    text = f"{value:.{places}f}"
    return text[1:] if text.startswith("-") and not Decimal(text) else text


def _exact_decimal(value: float) -> Decimal:
    """*value* as the decimal its shortest spelling writes, so sums are exact."""
    return Decimal(repr(float(value)))


def _limit_decimal(tolerance: Mapping[str, Any], check: Mapping[str, Any]) -> Decimal:
    """The absolute limit, in decimal arithmetic, whichever way it was declared."""
    value = _exact_decimal(float(tolerance.get("value") or 0.0))
    if tolerance["mode"] == "relative":
        expected = (check.get("expected") or {}).get("value") or 0.0
        return value * abs(_exact_decimal(float(expected)))
    return value


#: The Accepted range of a row that judges the worst cell's share of its own
#: allowance: the window is in shares, not in the row's unit. Where a clause
#: gives the allowance, as Table A.1 of ISO 3382-1 gives a just noticeable
#: difference, it is not half a unit of a print.
SHARE_RANGE_TEXT = "<= 1 of each cell's half unit"
CLAUSE_SHARE_RANGE_TEXT = "<= 1 of each cell's limit"


def accepted_range(check: Mapping[str, Any]) -> dict[str, Any] | None:
    """The window a check's value has to fall in, or ``None`` where it has none.

    For a scalar it is the expected value plus and minus the absolute limit,
    the expected value its centre, and the point judged is the centre plus the
    stored deviation: the deviation is what the verdict was decided on, and
    it is stored finely enough to resolve a hundredth of the limit, where the
    computed value is stored at the check's precision and can fall outside a
    window narrower than its last digit. The sums are decimal, so a value that
    sits on a bound on paper sits on it here, not a float's last place outside.
    For a mask it is the band of the deviation at the binding point, its
    midpoint the centre, and an edge left open where the band has none. A row
    that judges the worst cell's share of its own allowance has the window 0
    to 1 in shares, with no centre. A record, a count, an exact match and a
    row that declares no tolerance compare named facts or words, and have no
    window.

    The bounds print at the decimals of the limit (three significant digits
    of it), never fewer than the expected value is written to up to the
    check's own precision, so 0.2 at a limit of 0.005 reads ``0.195 ...
    0.205`` and a closed form at 1e-9 reads to its ninth decimal.

    :param check: One check, as the artefact carries it.
    :return: ``lower``, ``upper`` and ``centre`` (each absent where the window
        has none), ``value`` (the point judged), ``places`` and ``text``.
    """
    tolerance = check.get("tolerance")
    if tolerance is None:
        return None
    unit = check.get("unit") or ""
    if tolerance["mode"] == "mask":
        return _mask_range(check, unit)
    if check.get("kind") != "scalar":
        return None
    if check.get("share"):
        return _share_range(check)
    expected = (check.get("expected") or {}).get("value")
    if expected is None:
        return None
    spent = _limit_decimal(tolerance, check)
    if spent <= 0:
        return None
    if is_exact(check):
        return _exact_range(check, float(expected), spent, unit)
    centre = _exact_decimal(float(expected))
    places = max(
        _limit_decimals(float(spent)),
        min(_decimals(float(expected)), int(check.get("precision", 4))),
    )
    places = min(places, _MAX_RANGE_PLACES)
    lower, upper = centre - spent, centre + spent
    deviation = (check.get("deviation") or {}).get("value")
    text = f"{_bound_text(lower, places)} ... {_bound_text(upper, places)}"
    return {
        "lower": float(lower),
        "upper": float(upper),
        "centre": float(centre),
        "value": (
            None
            if deviation is None
            else float(centre + _exact_decimal(float(deviation)))
        ),
        "places": places,
        "text": f"{text} {unit}".rstrip(),
    }


def _exact_range(
    check: Mapping[str, Any], expected: float, spent: Decimal, unit: str
) -> dict[str, Any]:
    """The window of a closed form exact to machine rounding: its value alone.

    The bounds are kept as data, the expected value plus and minus machine
    rounding of its scale, but the text is the closed-form value at the
    check's precision with its trailing zeros dropped, since a window a few
    units in the last place wide has no other digits to print.
    """
    centre = _exact_decimal(expected)
    places = min(_decimals(expected), int(check.get("precision", 4)))
    text = _bound_text(centre, places)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    text = "0" if text in ("", "-0") else text
    deviation = (check.get("deviation") or {}).get("value")
    return {
        "lower": float(centre - spent),
        "upper": float(centre + spent),
        "centre": float(centre),
        "value": (
            None
            if deviation is None
            else float(centre + _exact_decimal(float(deviation)))
        ),
        "places": places,
        "text": f"{text} {unit}".rstrip(),
        "exact": True,
    }


def _share_range(check: Mapping[str, Any]) -> dict[str, Any]:
    """The window of a row that judges the worst cell's share: 0 to 1."""
    deviation = (check.get("deviation") or {}).get("value")
    clause = (check.get("basis") or {}).get("name") == "clause"
    return {
        "lower": 0.0,
        "upper": 1.0,
        "centre": None,
        "value": None if deviation is None else float(deviation),
        "places": int(check.get("precision", 3)),
        "text": CLAUSE_SHARE_RANGE_TEXT if clause else SHARE_RANGE_TEXT,
    }


def _mask_range(check: Mapping[str, Any], unit: str) -> dict[str, Any] | None:
    """The band of a mask at its binding point, one edge open where it is."""
    binding = check.get("binding") or {}
    lower, upper = binding.get("lower"), binding.get("upper")
    if lower is None and upper is None:
        return None
    edges = [float(edge) for edge in (lower, upper) if edge is not None]
    places = min(
        max(_decimals(edge, int(check.get("precision", 3)) + 3) for edge in edges),
        _MAX_RANGE_PLACES,
    )
    centre: float | None = None
    if lower is not None and upper is not None:
        text = f"{_bound_text(lower, places)} ... {_bound_text(upper, places)}"
        centre = float(
            (_exact_decimal(float(lower)) + _exact_decimal(float(upper))) / 2
        )
    elif lower is not None:
        text = f">= {_bound_text(lower, places)}"
    else:
        text = f"<= {_bound_text(edges[0], places)}"
    return {
        "lower": None if lower is None else float(lower),
        "upper": None if upper is None else float(upper),
        "centre": centre,
        "value": (check.get("deviation") or {}).get("value"),
        "places": places,
        "text": f"{text} {unit}".rstrip(),
    }


def expected_share(cells: int) -> float:
    """The share of its allowance the worst of *cells* printed cells spends.

    Where the library is exact, each cell's deviation is the rounding error
    of its print, spread evenly over half a unit either side, so the share
    one cell spends is uniform on 0 to 1 and the largest of N such shares has
    the mean N/(N+1): about 99.7 % of the allowance for 384 cells. A worst
    cell near the limit is what an exact computation looks like there.

    :param cells: How many cells the worst is taken over, at least one.
    :return: The expected share, below 1.
    """
    return cells / (cells + 1.0)
