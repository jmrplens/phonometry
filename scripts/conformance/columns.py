#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The columns of one row, as the report and the pull-request comment print them.

Stdlib only, like :mod:`.metrics` and :mod:`.basis`, and it reads the
committed document: the pull-request comment prints a row's Accepted range
without the scientific stack, and with the same fallback the report gives a
row that has no window. ``site/src/components/Conformance.astro`` prints the
same columns in TypeScript.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .metrics import is_exact, limit
from .registry import ToleranceMode, _fmt, deviation_places, expected_places

if TYPE_CHECKING:
    from collections.abc import Mapping


def expected_text(check: Mapping[str, Any]) -> str:
    """The expected side of one row, with the limit it is judged against.

    A check that gave its normative side a label prints the label: the label is
    there precisely because the value alone does not say what the standard
    requires ("class 1", "m >= 0.5 (C.4.2 pass criterion)"). Everything else
    prints the value and the limit it is judged against. An absolute limit
    prints at the decimals its deviation does: at the check's own precision a
    1e-9 limit read +/-0 beside a deviation of 6e-11 and a share of 6 %, and a
    0.0005 limit read +/-0.001. The value prints as finely as its limit, so
    0.707107 does not stand beside a limit of 1e-9 its last digit is coarser
    than.

    :param check: One check, as the artefact carries it.
    :return: The text.
    """
    side, tolerance = check["expected"], check.get("tolerance")
    if "label" in side:
        return str(side["label"])
    unit = check.get("unit", "")
    value = _fmt(side["value"], unit, expected_places(check["precision"], limit(check)))
    if tolerance is None or "value" not in tolerance:
        return value
    if tolerance["mode"] == str(ToleranceMode.RELATIVE):
        return f"{value} (+/-{tolerance['value'] * 100:g}%)"
    places = deviation_places(check["precision"], limit(check))
    return f"{value} (+/-{_fmt(tolerance['value'], unit, places)})"


def range_text(check: Mapping[str, Any]) -> str:
    """The Accepted range column of one row.

    The window the computed value has to fall in, printed at the decimals of
    its limit (``0.195 ... 0.205``), or the single bound of a mask open on
    one side (``>= 75 dB``). A check that words its normative side keeps the
    words after the window, since they say what the window is of. A row with
    no window, a record, a count or one that declares no tolerance, prints its
    expected side as :func:`expected_text` does.

    :param check: One check, as the artefact carries it.
    :return: The text.
    """
    window = check.get("range")
    if window is None:
        return expected_text(check)
    label = check["expected"].get("label")
    return f"{window['text']} ({label})" if label else str(window["text"])


def computed_text(check: Mapping[str, Any]) -> str:
    """The Computed column of one row.

    A row with a window prints the point its window judges, at the decimals
    the window is printed to, so a value read to the ninth decimal of a
    closed form is not printed to the fourth beside bounds that differ only
    in the ninth, which read as a value outside its window. Every other row
    prints the computed value at the check's precision, or its label. A
    closed form exact to machine rounding prints the closed-form value, as its
    window does.

    :param check: One check, as the artefact carries it.
    :return: The text.
    """
    side = check["computed"]
    if "label" in side:
        return str(side["label"])
    unit = check.get("unit", "")
    window = check.get("range") or {}
    if is_exact(check) and window.get("text"):
        # Exact to machine rounding: the digits past the closed-form value are
        # the CPU's, so the column prints the value the window prints.
        return str(window["text"])
    if (
        check.get("kind") == "scalar"
        and not check.get("share")
        and window.get("value") is not None
    ):
        places = max(int(window["places"]), int(check["precision"]))
        return _fmt(window["value"], unit, places)
    return _fmt(side["value"], unit, check["precision"])
