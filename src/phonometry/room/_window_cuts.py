#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""What the cuts of a time window deliver by themselves into a band.

ISO 3382-1:2009, A.3.4 asks for the window before the filter: "The best
approach for avoiding the filter delay problems is to time-window the broadband
impulse response before any filtering". Cut at a sample, the response is two
sides, and each ends or starts on a step where the whole had none. Filtered
apart, the two sides hold more in a band than they hold filtered together, and
half of that excess is what the cut delivers of itself into each,

.. math::

   L = \tfrac{1}{2} \left( E(A) + E(B) - E(A + B) \right)

with E the energy the band filter delivers of a side. In a band that holds as
much of the response as its neighbours that is nothing. In one that holds little
beside them, as above a source that plays no high frequencies or under the
lowest frequency of a sweep, the step in the rest of the response is most of
what the filter is given, and a value read from the window is that of its cuts.

The clause says nothing of such a band. That a value is withheld where the cuts
it rests on deliver more than :data:`MAX_CUT_SHARE` of what the band holds of
the response is this library's reading, and so is that level.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, NamedTuple, Self

import numpy as np

from .._internal.boundary import settled
from .._internal.frozen import OwnsArrays
from ._shared import NOISE_TAIL_FRACTION

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from numpy.typing import NDArray

#: The most of what a band holds of the response that the cuts of its windows
#: can deliver by themselves for a value read from them to be given; for an
#: early decay time, also the most of its span over which the cut at each sample
#: can deliver more than that of what the band holds from there on. At one half
#: the value is more of the cut than of the response. Measured on 2346 room
#: responses of 14 published sets, in octave and one-third-octave bands. Of 27
#: of them the source plays nothing from 500 Hz up: in each of those 135 octave
#: bands one cut alone delivers 0.99 or more. Of the published values of C50,
#: C80, D50 and Ts within one just noticeable difference of the value read here,
#: one, a D50 at a share of 0.52, lies over the level. A lower one, 0.1 or 0.2,
#: would withhold values those sets confirm: 12 of the 12 C50 and 9 of the 15
#: C80 published in one-third-octave bands with a share between 0.1 and 0.5.
MAX_CUT_SHARE = 0.5


@dataclass(frozen=True)
class WindowCuts(OwnsArrays):
    """What the cut at each sample of a response delivers by itself into a band.

    Raw, with no noise taken off and no tail added, so that it is the same
    whatever technique the band is filtered with for its decay times. The
    entries count samples from the start of the integrals to where the record
    is read to end. A window that closes reads the samples of its record past that
    end as well, and what its cuts deliver is asked of them (:meth:`beside`). Both
    arrays are read-only copies, whoever hands them over.

    :ivar start: Sample of the record the integrals start at.
    :ivar held: What the band filter delivers fed the response from each sample
        on.
    :ivar leak: What the cut at each sample delivers of itself. The first is
        that of the cut at the start, whose sides are what comes before it and
        the response; the sides of any other are the response up to it and from
        it on.
    """

    start: int
    held: NDArray[np.float64]
    leak: NDArray[np.float64]

    def beside(self, held: NDArray[np.float64]) -> Self:
        """The same cuts, beside what the band holds of another reading of the record.

        Of a band read as its record cut before a later sound, or up to where its
        background falls, while a window that closes later is cut from the samples
        of the record: the cuts are those of these samples, and the response is
        what the band is read to hold.

        :param held: What the band filter delivers of that reading from each sample
            on, from the same start.
        """
        return replace(self, held=held)

    @property
    def whole(self) -> float:
        """What the band holds from the start of the integrals on; NaN for nothing."""
        whole = float(self.held[0]) if self.held.size else 0.0
        return whole if whole > 0.0 else math.nan

    def share(self, sample: int) -> float:
        """What the cut at a sample delivers over what the band holds.

        Over what it holds of the whole response from the start of the integrals
        on. A cut that takes energy out of the band counts as none, and so does
        one that does not lie inside the record.

        :param sample: The sample of the record cut at.
        :return: The share; NaN where the band holds nothing.
        """
        at, whole = sample - self.start, self.whole
        if math.isnan(whole):
            return math.nan
        return (
            max(float(self.leak[at]) / whole, 0.0) if 0 <= at < self.leak.size else 0.0
        )

    @property
    def share_at_the_end(self) -> float:
        """What the end of the record can deliver over what the band holds.

        A record that stops while its response still sounds ends on a step as
        well, and what comes after it is not there to be read. The cuts just
        before it lie on nearly the same response, so the most that a cut in the
        last tenth (:data:`~phonometry.room._shared.NOISE_TAIL_FRACTION`) delivers
        stands for it. The most, and not the mean: what a cut delivers swings with
        the phase of the band at that sample.

        :return: The share, as :meth:`share`; NaN where the band holds nothing.
        """
        whole = self.whole
        if math.isnan(whole):
            return math.nan
        tenth = max(int(NOISE_TAIL_FRACTION * self.leak.size), 1)
        return max(float(np.max(self.leak[-tenth:])) / whole, 0.0)

    def share_of_span(self, first: int, last: int) -> float:
        """Over how much of a span its cuts deliver most of what the band holds.

        The share of the samples from ``first`` to ``last``, both counted, at
        which the cut delivers more than :data:`MAX_CUT_SHARE` of what the band
        holds from there on, the level of the early curve at that sample.

        :param first: First sample of the span.
        :param last: Last sample of the span.
        :return: The share; NaN where the band holds nothing, zero where no
            sample of the span lies inside the record.
        """
        span = slice(max(first - self.start, 0), max(last + 1 - self.start, 0))
        held = self.held[span]
        leak = self.leak[span][: held.size]
        if math.isnan(self.whole):
            return math.nan
        return float(np.mean(leak > MAX_CUT_SHARE * held)) if held.size else 0.0


def window_cuts(
    increments: NDArray[np.float64],
    centre: NDArray[np.float64],
    start: int,
    before: float,
) -> WindowCuts:
    """What each cut of a response delivers by itself into one band.

    Read from the increments of the band, with nothing filtered for each cut.
    The sum of the early increments from a sample on is what the band filter
    delivers fed the response from there on. The sum of the centre increments
    up to a sample is what the band holds of the whole response less what it
    holds from there on, plus what the cut there delivers, so the sum up to it
    of the difference of the two increments is that last part.

    :param increments: The increments of the early curve
        (:func:`phonometry.room._decay.early_increments`), up to where the
        record is read to end.
    :param centre: The increments of the centre time from ``start``
        (:func:`phonometry.room._decay.centre_increments`), up to the same
        sample.
    :param start: First sample of the integrals from t = 0.
    :param before: What the band filter delivers fed the samples before
        ``start`` alone, the other side of the cut at the start, in the unit of
        the increments.
    """
    held = np.asarray(np.cumsum(increments[start:][::-1])[::-1], dtype=np.float64)
    leak = np.zeros(held.size)
    if held.size:
        np.cumsum((centre - increments)[start:-1], out=leak[1:])
        leak[0] = 0.5 * (before + float(held[0]) - float(np.sum(increments)))
    return WindowCuts(start=start, held=held, leak=leak)


#: The time, in seconds from the direct sound, that stands for the cuts over the
#: span of an early decay time (:attr:`Cut.at`).
OVER_THE_EARLY_DECAY = math.inf


class Cut(NamedTuple):
    """A cut of a window, or the cuts over the span of an early decay time.

    :ivar at: Where it is, in seconds from the direct sound: zero for the cut
        at the start of the integrals, and :data:`OVER_THE_EARLY_DECAY` for those
        over the span.
    :ivar share: What it delivers of what the band holds.
    """

    at: float
    share: float


def delivered(cuts: Iterable[Cut]) -> float:
    """What the cuts that bound one window deliver together, over what a band holds."""
    return math.fsum(cut.share for cut in cuts)


def is_of_its_cuts(cuts: Iterable[Cut]) -> bool:
    """Whether a value read from a window is more of its cuts than of the response.

    :param cuts: The cuts that bound the window. With a share of NaN, as in a
        broadband response, it is not.
    """
    return bool(settled(delivered(cuts)) > MAX_CUT_SHARE)


def leading_cuts(windows: Iterable[Iterable[Cut]]) -> list[float]:
    """Where the cuts that take some values of a band lie, in order, each once.

    Of each window the cut that delivers the most and, where that one alone is
    not over :data:`MAX_CUT_SHARE`, the next.

    :param windows: The cuts of each window a value was withheld for.
    """
    found: set[float] = set()
    for cuts in windows:
        taken: list[Cut] = []
        for cut in sorted(cuts, key=lambda each: each.share, reverse=True):
            taken.append(cut)
            if is_of_its_cuts(taken):
                break
        found.update(cut.at for cut in taken)
    return sorted(found)


def listed(words: Sequence[str], last_word: str = "and") -> str:
    """Words as a sentence lists them, ``last_word`` before the last."""
    *first, last = words
    return f"{', '.join(first)} {last_word} {last}" if first else last


def _placed(cuts: Sequence[float]) -> str:
    """Where some cuts lie, as a warning says it."""
    times = [f"{1000.0 * at:g} ms" for at in cuts if at > 0.0]
    places = []
    if cuts[0] <= 0.0:
        places.append("at the start of the direct sound")
    if times:
        sound = "it" if places else "the direct sound"
        places.append(f"{listed(times)} after {sound}")
    return listed(places)


def delivery_text(cuts: Sequence[float]) -> str:
    """What a warning says some cuts deliver.

    The cuts over the span of an early decay time have a clause of their own:
    each is held against what the band holds from there on
    (:meth:`WindowCuts.share_of_span`), and any other against what it holds of
    the whole response.

    :param cuts: Where they lie, in order (:func:`leading_cuts`).
    """
    placed = [at for at in cuts if not math.isinf(at)]
    clauses = []
    if placed:
        several = len(placed) > 1
        clauses.append(
            f"what the cut{'s' if several else ''} of the window {_placed(placed)} "
            f"deliver{'' if several else 's'} by "
            f"{'themselves' if several else 'itself'} is more than half of what "
            "the band holds of the response"
        )
    if len(placed) < len(cuts):
        clauses.append(
            "over most of the span of the early decay the cut at each sample "
            "delivers more than half of what the band holds from there on"
        )
    return f"{', and '.join(clauses)} (ISO 3382-1:2009, A.3.4)"


def withheld_text(
    label: str, readings: Sequence[str], cuts: Sequence[float], n_more_bands: int
) -> str:
    """The warning of the lowest band with a value withheld.

    :param label: The band, as the warning names it.
    :param readings: The values that are NaN there.
    :param cuts: Where the cuts that take them lie (:func:`leading_cuts`).
    :param n_more_bands: How many bands more have a value withheld.
    """
    more = ""
    if n_more_bands:
        plural = "s" if n_more_bands > 1 else ""
        more = (
            f", and values of {n_more_bands} more band{plural} are NaN for that reason"
        )
    return (
        f"The {label} holds too little beside the rest of the response to read "
        f"{listed(readings)}: {delivery_text(cuts)}. "
        f"{'They are' if len(readings) > 1 else 'It is'} NaN there{more}."
    )
