#  Copyright (c) 2026. Jose Manuel Requena Plens
"""How the range of a fit is compared and named, in ``_internal/fit_range.py``."""

from __future__ import annotations

import numpy as np
import pytest

from phonometry._internal.fit_range import FitRange, outside

_COLD = FitRange("a temperature of", -2.0, 30.0, "degC")
_SALT = FitRange("a salinity of", 5.0, 50.0, "")


@pytest.mark.parametrize("value", [-2.0, 0.0, 30.0, [-2.0, 30.0], np.array(30.0)])
def test_both_ends_are_inside(value: float | list[float]) -> None:
    assert _COLD.left_by(value) == ""


def test_an_end_reached_by_arithmetic_is_inside() -> None:
    # 0.1 + 0.2 is 0.30000000000000004 in binary, a rounding and not a reading.
    assert FitRange("x of", 0.0, 0.3, "m").left_by(0.1 + 0.2) == ""


def test_the_value_that_left_is_named_with_its_unit() -> None:
    assert _COLD.left_by(31.5) == (
        "a temperature of -2 to 30 degC (asked for 31.5 degC)"
    )
    assert _SALT.left_by(4.0) == "a salinity of 5 to 50 (asked for 4)"


@pytest.mark.parametrize(
    ("value", "written"),
    [(40.000001, "40.000001"), (-0.000000002, "-2e-09"), (40.00000001, "40.00000001")],
)
def test_a_value_close_to_the_limit_is_written_on_its_side_of_it(
    value: float, written: str
) -> None:
    warm = FitRange("a temperature of", 0.0, 40.0, "degC")
    assert warm.left_by(value) == (
        f"a temperature of 0 to 40 degC (asked for {written} degC)"
    )


@pytest.mark.parametrize("value", [1e300, -1e300])
def test_a_value_next_to_the_largest_float_is_named_as_it_was_asked(
    value: float,
) -> None:
    # Rounding it to nine decimals overflows to infinity with a RuntimeWarning,
    # and a warning is an error in this suite.
    assert _COLD.left_by(value).endswith(f"(asked for {value:g} degC)")


def test_a_range_without_an_upper_end_holds_every_value_over_its_lower_one() -> None:
    open_ended = FitRange("x of", 2.0, np.inf, "m")
    assert open_ended.holds(1e300)
    assert not open_ended.holds(1.999)


def test_an_array_names_the_furthest_value_at_each_end() -> None:
    assert _SALT.left_by([1.0, 2.0, 20.0, 60.0, 70.0]).endswith("(asked for 1 and 70)")
    assert _SALT.left_by([20.0, 60.0, 70.0]).endswith("(asked for 70)")


def test_the_ranges_left_are_joined_and_the_others_are_not_named() -> None:
    assert outside((_COLD, 10.0), (_SALT, 35.0)) == ""
    assert outside((_COLD, 40.0), (_SALT, 35.0)) == _COLD.left_by(40.0)
    assert outside((_COLD, 40.0), (_SALT, 1.0)) == (
        f"{_COLD.left_by(40.0)}, {_SALT.left_by(1.0)}"
    )
