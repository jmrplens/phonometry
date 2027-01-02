#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What two ears cut while their response decays say of the part they lack.

A record that ends over its background lacks the rest of its decay, and no reading
of its samples gives it back. How much of the energy that is can be told from the
rate the response falls at, and what it can do to an interaural correlation from the
coefficient of the part that is there.

The power of a band of a decay is that of a noise times an exponential. Multiplied
by the exponential that undoes it, it is the same on average all along the stretch,
and its centre of gravity lies in the middle: the rate for which it does is the most
likely one of a noise whose power scatters as a chi-squared variable
(:func:`_fall`). It needs no line, no smoothing and no background to stay clear of,
which a record cut 0.1 s after its direct sound does not have, and the two ears, which
hear one room, give one rate between them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING, Final, NamedTuple

import numpy as np
from scipy import optimize

from .._internal.boundary import settled

if TYPE_CHECKING:
    from collections.abc import Sequence

    from numpy.typing import NDArray

#: Seconds after the start of the direct sound the fall of the response is read from,
#: past the direct sound and the first reflections, which stand over the decay.
_FALL_FROM_S: Final = 0.040

#: Cells the power of an ear is summed in to read how it falls, or the samples it holds
#: where they are fewer.
_CELLS: Final = 128

#: The fewest samples a stretch is read from.
_FEWEST_SAMPLES: Final = 32

#: The falls looked for over a stretch, in nepers of power: 130 dB up to 260 dB down.
_FALLS: Final = (-30.0, 60.0)

#: Standard deviation of the rate a band falls at about that of the broadband
#: response, as a share of it: the reverberation times of the octaves of a room
#: differ by up to about twice.
_RATE_SPREAD: Final = 0.5

#: How fast the second half of a record falls, beside its first one, where the response
#: still decays: midway between a decay of one rate and a steady noise.
_GOES_ON: Final = 0.5

#: The slowest fall read as a decay, in nepers of power a second: half that of a
#: reverberation time of 10 s, as :data:`_GOES_ON` takes it.
_SLOWEST_FALL: Final = _GOES_ON * math.log(1e6) / 10.0


class LostTail(NamedTuple):
    """The part of the decay of a band that two ears lack after their last sample.

    The coefficient with the tail is that of the window and that of the tail, each
    with a weight of its own (:meth:`joined`). Where both ears lack one share of their
    energy the two weights make one. An ear the direct sound reaches last, or behind
    the head, lacks more of its own than the other, and they make less: the
    coefficient falls even with a tail that has that of the window.

    :ivar held: The weight of the window, the geometric mean of the share of its
        energy each ear holds in it.
    :ivar lost: That of the tail, the geometric mean of the share each ear lacks.
    :ivar held_dof: Degrees of freedom of what the window holds.
    :ivar tail_dof: Degrees of freedom of the part it lacks.
    """

    held: float
    lost: float
    held_dof: float
    tail_dof: float

    def joined(self, whole: float, tail: float) -> float:
        """The coefficient of a window with its tail.

        :param whole: The coefficient of the window.
        :param tail: That of the tail.
        """
        return self.held * whole + self.lost * tail

    def bound(self, whole: float, second_half: float) -> float:
        """The most the tail can move the coefficient of a window by.

        The coefficient of the tail is no more than two standard deviations away
        from that of the second half of the window, whose reverberation it
        continues, and lies between zero and one.

        :param whole: The coefficient of the window.
        :param second_half: That of its second half.
        """
        scatter = math.sqrt(2.0 / self.held_dof + 1.0 / self.tail_dof)
        away = abs(whole - second_half) + 2.0 * scatter
        ends = max(whole - away, 0.0), min(whole + away, 1.0)
        return max(abs(self.joined(whole, tail) - whole) for tail in ends)

    def expected(self, whole: float, second_half: float) -> float:
        """The root mean square of what the tail moves the coefficient of a window by.

        Of a window that holds nothing but the reverberation the tail continues:
        both scatter about one coefficient, and the drift inside the window is taken
        to go on.

        :param whole: The coefficient of the window.
        :param second_half: That of its second half.
        """
        drift = self.joined(whole, second_half) - whole
        scatter = 1.0 / self.held_dof + 1.0 / self.tail_dof
        return math.sqrt(drift * drift + self.lost * self.lost * scatter)


def _cells(power: NDArray[np.float64]) -> NDArray[np.float64]:
    """The power of a stretch summed in cells of about one length, none negative.

    The increments of a band are signed, and a cell much shorter than its period can
    add up to less than nothing, which no power does. Taken as empty, such cells leave
    the rate of the band within its scatter, and what the tail of a low band is found to
    hold comes out high: by half in the 125 Hz octave over 0.1 s, by a sixth over 0.26 s
    and by nothing from 1 kHz up. That leans towards naming a band that lacks a part of
    its decay. With the signed cells in the tail the warning names a tenth fewer of the
    bands that lie close to the whole response, and misses more of those that do not.
    """
    count = min(_CELLS, power.size)
    edges = np.arange(count) * power.size // count
    return np.maximum(np.add.reduceat(power, edges), 0.0)


def _fall(ears: NDArray[np.float64]) -> float:
    """How far the power of a decay falls over a stretch, in nepers.

    :param ears: The power of each ear, one row each, in cells of the stretch.
    :return: The rate of the decay times the length of the stretch, one for the ears.
    """
    at = (np.arange(ears.shape[1]) + 0.5) / ears.shape[1]
    sounding = ears[ears.any(axis=1)]

    def off_the_middle(fall: float) -> float:
        undone = sounding * np.exp(fall * at - max(fall, 0.0))
        return float(settled(np.sum((undone @ at) / np.sum(undone, axis=1) - 0.5)))

    least, most = _FALLS
    if off_the_middle(least) >= 0.0:
        return least
    if off_the_middle(most) <= 0.0:
        return most
    return float(optimize.brentq(off_the_middle, least, most, xtol=1e-3))


def _seen_scatter(ears: NDArray[np.float64], fall: float) -> float:
    """Standard deviation of the fall of a decay, from how its cells scatter about it.

    For the broadband response, whose bandwidth is that of what it holds. The variance
    of cells of equal power, relative to the square of their mean, is two over their
    degrees of freedom, and that of the fall twelve times that over how many they are.

    :param ears: The power of each ear in cells of the stretch.
    :param fall: How far it falls over the stretch (:func:`_fall`).
    """
    count = ears.shape[1]
    undone = ears * np.exp(fall * (np.arange(count) + 0.5) / count)
    held = undone[undone.any(axis=1)]
    if held.size == 0:
        return math.inf
    relative = held / np.mean(held, axis=1, keepdims=True)
    return math.sqrt(12.0 * float(np.var(relative)) / held.size)


def _scatter(seconds: float, bandwidth: float, ears: int) -> float:
    """Standard deviation of the rate a band is found to fall at, in 1/s.

    That of the most likely rate of a noise of 2 B T degrees of freedom in each ear:
    the root of 24 over all of them, over the length of the stretch.

    :param seconds: That length.
    :param bandwidth: Bandwidth of the band in Hz.
    :param ears: How many ears it is found from.
    """
    return math.sqrt(12.0 / (bandwidth * seconds * ears)) / seconds


def _between(rate: float, scatter: float, broadband: float) -> float:
    """The rate a band falls at, from what it shows and that of the broadband response.

    Their mean, each weighted by the inverse of its variance (:data:`_RATE_SPREAD`).

    :param rate: The rate the band shows, in 1/s.
    :param scatter: Its standard deviation.
    :param broadband: The rate of the broadband response; one that does not fall says
        nothing of the band.
    """
    if broadband <= 0.0:
        return rate
    spread = (_RATE_SPREAD * broadband) ** 2
    return broadband + (rate - broadband) * spread / (spread + scatter * scatter)


class _Rate(NamedTuple):
    """How fast a response falls, in nepers of power a second.

    :ivar found: The most likely rate; negative for a response that rises.
    :ivar scatter: Its standard deviation.
    """

    found: float
    scatter: float

    @property
    def least(self) -> float:
        """The slowest fall two standard deviations leave room for."""
        return self.found - 2.0 * self.scatter

    @property
    def most(self) -> float:
        """The fastest one."""
        return self.found + 2.0 * self.scatter


class _Rates(NamedTuple):
    """How a response falls over a stretch.

    :ivar whole: Over all of it.
    :ivar early: Over its first half.
    :ivar late: Over its second half.
    """

    whole: _Rate
    early: _Rate
    late: _Rate

    @property
    def slows(self) -> bool:
        """Whether it is shown to fall more slowly over the second half."""
        apart = self.early.found - self.late.found
        unsure = math.hypot(self.early.scatter, self.late.scatter)
        return bool(settled(apart) > 2.0 * unsure)


@dataclass(frozen=True)
class CutDecay:
    """The decay of a binaural response up to the last sample of its record.

    :ivar power: The squared samples of each ear.
    :ivar onset: The sample the direct sound starts at.
    :ivar fs: Sample rate in Hz.
    """

    power: tuple[NDArray[np.float64], NDArray[np.float64]]
    onset: int
    fs: float

    def _stretch(
        self, power: Sequence[NDArray[np.float64]], last: int, first: int = 0
    ) -> tuple[NDArray[np.float64], float] | None:
        """The power of both ears past the first reflections, and its seconds.

        Up to the last sample both hold: an ear whose last samples are zeros, or whose
        recording stops holding it before, has fewer than the other.

        :param power: The power of each ear, one value a sample of the record.
        :param last: One past the last sample read.
        :param first: The first one, where it comes after those reflections.
        """
        first = max(first, self.onset + round(_FALL_FROM_S * self.fs))
        last = min(last, *(ear.size for ear in power))
        stretches = [ear[first:last] for ear in power]
        if stretches[0].size < _FEWEST_SAMPLES:
            return None
        cells = np.stack([_cells(stretch) for stretch in stretches])
        return cells, (last - first) / self.fs

    @cached_property
    def _broadband(self) -> _Rates | None:
        """How the broadband response falls."""
        return self._rates(self.power, self.power[0].size, math.inf)

    def _rates(
        self,
        power: Sequence[NDArray[np.float64]],
        last: int,
        bandwidth: float,
        first: int = 0,
    ) -> _Rates | None:
        """How the power of both ears falls; ``None`` for too short a stretch.

        A rate scatters as the degrees of freedom of the band say (:func:`_scatter`),
        or as its cells do, where they scatter more (:func:`_seen_scatter`): what is
        left of the reflections, and a broadband response, whose bandwidth is that of
        what it holds.

        :param power: The increments of the band in each ear.
        :param last: One past the last sample read.
        :param bandwidth: Bandwidth of the band in Hz; infinite for the broadband
            response.
        :param first: The first sample read, as :meth:`_stretch` takes it.
        """
        read = self._stretch(power, last, first)
        if read is None:
            return None
        cells, seconds = read
        half = cells.shape[1] // 2

        def rate(part: NDArray[np.float64], lasts: float) -> _Rate:
            fall = _fall(part)
            scatter = max(
                _scatter(lasts, bandwidth, len(power)),
                _seen_scatter(part, fall) / lasts,
            )
            return _Rate(fall / lasts, scatter)

        return _Rates(
            rate(cells, seconds),
            rate(cells[:, :half], 0.5 * seconds),
            rate(cells[:, half:], 0.5 * seconds),
        )

    @property
    def keeps_a_level(self) -> bool:
        """Whether the broadband response is shown not to decay after its first 40 ms.

        Over all of it, it falls more slowly than any decay does
        (:data:`_SLOWEST_FALL`), or over its second half it neither falls nor rises so
        fast. Early reflections that outlast those 40 ms, and a late one, tilt a short
        record either way: what rises is no steady background.
        """
        rates = self._broadband
        if rates is None:
            return False
        late = rates.late
        return bool(
            settled(rates.whole.most) < _SLOWEST_FALL
            or settled(max(late.most, -late.least)) < _SLOWEST_FALL
        )

    @property
    def is_shown_to_fall(self) -> bool:
        """Whether the broadband response is shown to fall over its second half."""
        rates = self._broadband
        return rates is not None and bool(settled(rates.late.least) > _SLOWEST_FALL)

    @property
    def slows(self) -> bool:
        """Whether the broadband response is shown to fall more slowly at the end.

        Over its second half than over its first, as one that meets a background does.
        """
        rates = self._broadband
        return rates is not None and rates.slows

    def goes_on(
        self, power: Sequence[NDArray[np.float64]], last: int, bandwidth: float
    ) -> bool:
        """Whether nothing shows that a band has stopped decaying where it ends.

        Asked of a band whose decay line met a level after the early reflections. A
        response that has met a steady noise keeps its level from there on: neither
        the broadband response nor the band is shown to fall, over the second half of
        the record, less than half as fast as the broadband response does over the
        first (:data:`_GOES_ON`), or more slowly than any decay
        (:data:`_SLOWEST_FALL`). Two standard deviations are allowed for.

        :param power: The increments of the band in each ear.
        :param last: One past the last sample read.
        :param bandwidth: Bandwidth of the band in Hz; infinite for the broadband
            response.
        """
        broad, band = self._broadband, self._rates(power, last, bandwidth)
        if broad is None or band is None:
            return True
        before = _Rate(_GOES_ON * broad.early.found, _GOES_ON * broad.early.scatter)
        least = max(before, _Rate(_SLOWEST_FALL, 0.0))
        return all(
            settled(each.late.found - least.found)
            >= -2.0 * math.hypot(each.late.scatter, least.scatter)
            for each in (broad, band)
        )

    def has_settled(
        self,
        power: Sequence[NDArray[np.float64]],
        stretch: tuple[int, int],
        bandwidth: float,
        *,
        early: bool,
    ) -> bool:
        """Whether a band looks to keep the level it met while the response falls on.

        The response can go on falling by another band, which decays more slowly, and
        says nothing then of the noise this one has met. The band says it itself: from
        that level to the last sample it is shown, by two standard deviations, to fall
        less than half as fast as the response does (:data:`_GOES_ON`), or more slowly
        than any decay (:data:`_SLOWEST_FALL`), and the most likely rate of the second
        half of the record is under that too. Late reflections can hold the level of a
        band up in a short record and let it fall at the end.

        That alone is also said of the slowest band of a response that falls by its
        fast ones, which decays at a rate of its own. So no decay is to be seen in it
        either: from the level on it falls more slowly than any, within one standard
        deviation. Two would take more than twice as many slow decays for a noise, and
        find less than a tenth more of the noises.

        The response falls, for this, as it does over its first half
        (:meth:`goes_on`). Where the band met its level among the early reflections
        those make that half steeper than the decay, and the rate over the whole record
        is taken.

        :param power: The increments of the band in each ear.
        :param stretch: The sample the later ear met its level at, and one past the
            last read.
        :param bandwidth: Bandwidth of the band in Hz; infinite for the broadband
            response.
        :param early: Whether an ear met it among the early reflections.
        """
        met, last = stretch
        broad, record = self._broadband, self._rates(power, last, bandwidth)
        after = self._rates(power, last, bandwidth, met)
        if broad is None or record is None or after is None:
            return False
        falls = broad.whole if early else broad.early
        least = max(_GOES_ON * falls.found, _SLOWEST_FALL)
        level = after.whole
        return bool(
            settled(level.most) < least
            and settled(record.late.found) < least
            and settled(level.found - level.scatter) < _SLOWEST_FALL
        )

    def lost(
        self,
        power: Sequence[NDArray[np.float64]],
        window: tuple[int, int],
        bandwidth: float,
    ) -> LostTail | None:
        """What a window that runs to the last sample of the record lacks.

        By the rate the response falls at over the whole stretch, or over its second
        half where it is shown to fall more slowly there: reflections that come in
        after the first 40 ms make the start of it steeper than the decay that is
        missing (:attr:`_Rates.slows`).

        :param power: The increments of the band in each ear.
        :param window: First sample of the window and one past its last.
        :param bandwidth: Bandwidth of the band in Hz.
        :return: ``None`` where the record holds too little to tell: less than
            :data:`_FEWEST_SAMPLES` of the stretch the fall is read from, or a
            broadband response not shown to fall over it.
        """
        first, last = window
        read, broad = self._stretch(power, last), self._broadband
        if read is None or broad is None or settled(broad.whole.least) <= 0.0:
            return None
        cells, seconds = read
        fallen, lasts, whole = cells, seconds, broad.whole
        if broad.slows:
            fallen, lasts, whole = (
                cells[:, cells.shape[1] // 2 :],
                0.5 * seconds,
                broad.late,
            )
        fall = seconds * _between(
            _fall(fallen) / lasts,
            _scatter(lasts, bandwidth, len(power)),
            whole.found,
        )
        dof = 2.0 * bandwidth * (last - first) / self.fs
        if settled(fall) <= 0.0:
            return LostTail(0.0, 1.0, dof, math.inf)
        at = (np.arange(cells.shape[1]) + 0.5) / cells.shape[1]
        tails = np.sum(cells * np.exp(fall * (at - 1.0)), axis=1) / fall
        held = np.array([max(float(np.sum(ear[first:last])), 0.0) for ear in power])
        share = held / (held + tails)
        return LostTail(
            held=math.sqrt(float(np.prod(share))),
            lost=math.sqrt(float(np.prod(1.0 - share))),
            held_dof=dof,
            tail_dof=4.0 * bandwidth * seconds / fall,
        )
