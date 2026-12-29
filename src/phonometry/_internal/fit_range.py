#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What a caller asked of a formula outside the range it was fitted over (private).

An empirical formula answers for the conditions it was fitted to, and its
source prints them. The arithmetic runs outside them too, so the library
returns the number and says, in one warning, which quantity left the range,
where it stands and what the range is. This module writes that part of the
sentence; the formula's own module adds the rest and the warning's class.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from .boundary import settled
from .validation import real_array

if TYPE_CHECKING:
    from .types import NumericArrayLike


class FitRange(NamedTuple):
    """The range one input of a formula was fitted over, its two ends included."""

    #: The quantity as the sentence leads into its range, "a temperature of".
    quantity: str
    low: float
    high: float
    #: The unit, or an empty text for a quantity without one.
    unit: str

    def holds(self, value: float) -> bool:
        """Whether a value lies in the range, an end reached by arithmetic included.

        A value outside is settled and compared again, and brought next to the
        range before it is settled: how far out it lies does not change the
        answer, and a value close to the largest float overflows when it is
        rounded to nine decimals.

        :param value: The value asked for.
        :return: ``True`` from one end to the other, both included.
        """
        if self.low <= value <= self.high:
            return True
        near = min(max(value, self.low - 1.0), self.high + 1.0)
        return self.low <= float(settled(near)) <= self.high

    def written(self, value: float, n_digits: int = 7) -> str:
        """The value with its unit, on the side of each end where it lies.

        :param value: The value asked for.
        :param n_digits: The significant digits it is written with. A value
            outside the range that they would round to one inside, 40.000 001
            against a limit of 40, takes as many more as show it outside.
        :return: For example ``-1.8 degC``.
        """
        text = f"{value:.{n_digits}g}"
        while not self.holds(value) and self.holds(float(text)):
            n_digits += 1
            text = f"{value:.{n_digits}g}"
        return f"{text} {self.unit}".rstrip()

    def left_by(self, values: NumericArrayLike) -> str:
        """The range and what left it, or an empty text when nothing did.

        :param values: What the caller asked for, one number or many.
        :return: For example ``a temperature of 0 to 40 degC (asked for
            -1.8 degC)``. Of an array, the value furthest out at each end that
            was left.
        :raises TypeError: if ``values`` holds a text or a value that is not a
            real number.
        """
        found = real_array(values, "values")
        ends = (float(np.min(found)), float(np.max(found)))
        out = [value for value in ends if not self.holds(value)]
        if not out:
            return ""
        asked = " and ".join(self.written(value) for value in dict.fromkeys(out))
        return (
            f"{self.quantity} {self.low:.7g} to {self.written(self.high)} "
            f"(asked for {asked})"
        )


def outside(*asked: tuple[FitRange, NumericArrayLike]) -> str:
    """Every range left, joined as one phrase; empty when none was.

    :param asked: Each range with the values asked of it.
    :return: The phrases of :meth:`FitRange.left_by`, separated by commas.
    """
    phrases = (fit.left_by(values) for fit, values in asked)
    return ", ".join(phrase for phrase in phrases if phrase)
