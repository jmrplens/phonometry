#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The shortest decay time a fractional-octave band filter leaves measurable.

A band filter rings after its input stops, and a decay shorter than that
ringing is the filter's, not the room's or the structure's. ISO 3382-2:2008,
7.3 states the limit as a product of the filter bandwidth ``B`` and the
reverberation time ``T``: ``B T > 16`` for the traditional forward analysis
and, in its NOTE, ``B T > 4`` when the impulse response is reversed in time
before it is filtered. 7.1 prints the bandwidth, ``B = 0.71 fc`` for an octave
filter and ``B = 0.23 fc`` for a one-third-octave one. ISO 10848-1:2017, 7.3.5
writes the same limit for a structural reverberation time in one-third-octave
bands, ``Ts > 70/f`` (which is ``B Ts > 16`` with ``B = 0.23 f``), and gives
the time-reversal technique a limit "approximately four times lower".

A function that takes a decay time as a number, with the band it belongs to,
cannot know which of the two analyses produced it. What it can know is that a
value at or under the lower of the two limits is one no analysis of either
standard resolves, and that is the condition judged here. The domains that
take such a value raise their own warning class with the message built here,
so this module warns on behalf of several topics and takes the class as an
argument.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Final

import numpy as np

from .boundary import settled
from .warnings import warn_caller

if TYPE_CHECKING:
    from collections.abc import Mapping

    from numpy.typing import NDArray

    from .warnings import PhonometryWarning

__all__ = [
    "BANDWIDTH_PER_CENTRE_FREQUENCY",
    "STRUCTURAL_FORWARD_PRODUCT",
    "TIME_REVERSAL_GAIN",
    "TIME_REVERSED_BANDWIDTH_TIME_PRODUCT",
    "reverberation_time_advisory",
    "spacing_fraction",
    "structural_reverberation_time_advisory",
    "warn_unresolved_decay",
]

#: Filter bandwidth over mid-band frequency, keyed by the bandwidth fraction:
#: ``B = 0.71 fc`` for an octave filter and ``B = 0.23 fc`` for a
#: one-third-octave one (ISO 3382-2:2008, 7.1).
BANDWIDTH_PER_CENTRE_FREQUENCY: Final[Mapping[int, float]] = MappingProxyType(
    {1: 0.71, 3: 0.23}
)

#: ``B T`` a reverberation time must exceed under the time-reversal technique
#: (ISO 3382-2:2008, 7.3, NOTE).
TIME_REVERSED_BANDWIDTH_TIME_PRODUCT: Final = 4.0

#: ``f Ts`` a structural reverberation time must exceed in a one-third-octave
#: band under forward analysis (ISO 10848-1:2017, 7.3.5, Formula (20)).
STRUCTURAL_FORWARD_PRODUCT: Final = 70.0

#: How many times lower the limit of Formula (20) is with the time-reversal
#: technique (ISO 10848-1:2017, 7.3.5: "approximately four times lower").
TIME_REVERSAL_GAIN: Final = 4.0

_BAND_NAME: Final[Mapping[int, str]] = MappingProxyType(
    {1: "octave", 3: "one-third-octave"}
)

# The bandwidth fraction of the bands ISO 10848-1:2017, 7.3.5 speaks of.
_THIRD_OCTAVE: Final = 3

# IEC 61260-1:2014, 5.2 and 5.4 build the bands on the octave ratio
# G = 10^(3/10), so a third of an octave is a tenth of a decade and the step
# between two mid-band frequencies, counted in thirds of an octave, is ten
# times the decimal logarithm of their ratio.
_THIRDS_PER_DECADE: Final = 10.0
_THIRDS_PER_OCTAVE: Final = 3

# How far a step may stand from a whole number of thirds of an octave and
# still be taken for it. The nominal mid-band frequencies are the exact ones
# rounded, which moves the step between any two of those of IEC 61260-1:2014,
# Table E.1 by less than 0.08 of a third; a one-twelfth-octave series misses
# a whole number by a quarter and a one-sixth-octave one by a half.
_STEP_SLACK_THIRDS: Final = 0.125


def spacing_fraction(frequencies: NDArray[np.float64]) -> int | None:
    """Octave (1) or one-third octave (3), read from the spacing of the bands.

    Every step between neighbouring bands has to be a whole number of thirds
    of an octave, so a series with bands missing is still read. The set is
    of octave bands when every step is a whole number of octaves and of
    one-third-octave bands otherwise. One-third-octave bands that happen to
    stand whole octaves apart are therefore taken for octave bands, whose
    wider filter resolves a shorter decay: the reading errs towards saying
    nothing.

    :param frequencies: Band mid-band frequencies, in Hz, in any order.
    :return: The bandwidth fraction, or ``None`` for one band alone and for
        frequencies that are not of a one-third-octave series.
    """
    centres = np.unique(frequencies)
    # A spacing needs two bands; the number is that count, not a quantity.
    if centres.size < 2 or not np.all(np.isfinite(centres)) or centres[0] <= 0.0:  # noqa: PLR2004
        return None
    thirds = _THIRDS_PER_DECADE * np.log10(centres[1:] / centres[:-1])
    whole = np.round(thirds)
    if np.any(whole < 1.0) or np.any(np.abs(thirds - whole) > _STEP_SLACK_THIRDS):
        return None
    return 3 if np.any(whole % _THIRDS_PER_OCTAVE) else 1


def _others(count: int) -> str:
    """The clause that counts the bands a message does not name."""
    if count == 0:
        return ""
    return f" The same holds in {count} other band{'s' if count > 1 else ''}."


def reverberation_time_advisory(
    times: NDArray[np.float64],
    frequencies: NDArray[np.float64],
    *,
    fraction: int | None,
    name: str,
) -> str | None:
    """What to say of a reverberation time its band filter cannot resolve.

    The lowest band whose ``B T`` is not above 4, the limit of the
    time-reversal technique (ISO 3382-2:2008, 7.3, NOTE), with the bandwidth
    of 7.1. Between that limit and the 16 of the forward analysis the value
    is reliable or not according to how it was analysed, which a number does
    not say, so nothing is said of it.

    :param times: Reverberation time per band, in s (one value for all bands
        is broadcast).
    :param frequencies: Mid-band frequency per band, in Hz.
    :param fraction: Bandwidth fraction of the filter, 1 or 3; ``None`` or any
        other fraction, for which 7.1 prints no bandwidth, judges nothing.
    :param name: The argument the times came in, for the message.
    :return: The message, or ``None`` when every band clears the limit.
    """
    if fraction is None or fraction not in BANDWIDTH_PER_CENTRE_FREQUENCY:
        return None
    coefficient = BANDWIDTH_PER_CENTRE_FREQUENCY[fraction]
    centres, values = np.broadcast_arrays(
        np.atleast_1d(frequencies), np.atleast_1d(times)
    )
    with np.errstate(invalid="ignore"):
        product = settled(coefficient * centres * values)
        failing = np.flatnonzero(
            np.isfinite(product) & (product <= TIME_REVERSED_BANDWIDTH_TIME_PRODUCT)
        )
    if not failing.size:
        return None
    index = int(failing[np.argmin(centres.ravel()[failing])])
    centre = float(centres.ravel()[index])
    return (
        f"'{name}' in the {centre:g} Hz {_BAND_NAME[fraction]} band is "
        f"{float(values.ravel()[index]):.3g} s, so B T = "
        f"{float(product.ravel()[index]):.3g} with B = {coefficient:g} f "
        f"(ISO 3382-2:2008, 7.1): not above the "
        f"{TIME_REVERSED_BANDWIDTH_TIME_PRODUCT:g} that the NOTE to 7.3 asks of "
        "the time-reversal technique, the lowest limit the standard gives, so "
        "the decay of the band filter is in the value." + _others(failing.size - 1)
    )


def structural_reverberation_time_advisory(
    times: NDArray[np.float64],
    frequencies: NDArray[np.float64],
    *,
    name: str,
) -> str | None:
    """What to say of a structural reverberation time its filter cannot resolve.

    The lowest one-third-octave band whose ``Ts`` is not above ``70/(4 f)``:
    Formula (20) of ISO 10848-1:2017, 7.3.5 divided by the four the clause
    gives the time-reversal technique. The clause states its limits for
    one-third-octave bands only, so frequencies that :func:`spacing_fraction`
    reads as octave bands, or as no fractional-octave series, are not judged;
    one band alone is taken for a one-third-octave band, the band of the
    measurement (7.4).

    :param times: Structural reverberation time per band, in s (one value for
        all bands is broadcast).
    :param frequencies: Mid-band frequency per band, in Hz.
    :param name: The argument the times came in, for the message.
    :return: The message, or ``None`` when every band clears the limit.
    """
    centres, values = np.broadcast_arrays(
        np.atleast_1d(frequencies), np.atleast_1d(times)
    )
    # A spacing needs two bands; the number is that count, not a quantity.
    if np.unique(centres).size >= 2 and spacing_fraction(centres) != _THIRD_OCTAVE:  # noqa: PLR2004
        return None
    limit = STRUCTURAL_FORWARD_PRODUCT / TIME_REVERSAL_GAIN
    with np.errstate(invalid="ignore"):
        product = settled(centres * values)
        failing = np.flatnonzero(np.isfinite(product) & (product <= limit))
    if not failing.size:
        return None
    index = int(failing[np.argmin(centres.ravel()[failing])])
    centre = float(centres.ravel()[index])
    return (
        f"'{name}' in the {centre:g} Hz one-third-octave band is "
        f"{float(values.ravel()[index]):.3g} s: not above the "
        f"{STRUCTURAL_FORWARD_PRODUCT:g}/({TIME_REVERSAL_GAIN:g} f) = "
        f"{limit / centre:.3g} s that ISO 10848-1:2017, 7.3.5 leaves the "
        "time-reversal technique, the lowest limit the clause gives, so the "
        "decay of the band filter is in the value." + _others(failing.size - 1)
    )


def warn_unresolved_decay(
    category: type[PhonometryWarning], *advisories: str | None
) -> None:
    """Warn once, to the caller, with the advisories that are not ``None``.

    :param category: The warning class of the domain that took the times.
    :param advisories: Messages of :func:`reverberation_time_advisory` and
        :func:`structural_reverberation_time_advisory`.
    """
    said = [advisory for advisory in advisories if advisory is not None]
    if said:
        warn_caller(" ".join(said), category)
