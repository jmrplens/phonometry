#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What the warning of a band read without its tail says.

ISO 3382-1:2009, 5.3.3 continues a decay cut at its noise by the constant C of
Equation (3), "an optional correction for integrated squared impulse responses
between t1 and infinity". A band of a record that holds one decay and that falls
less than 15 dB has C50, C80, D50 and Ts read without it
(:data:`phonometry.room._decay._TAIL_READ_BELOW_DB`), and what that leaves out
is not the same in every such band:

- where the decay line met the noise inside the record, the band is read up to
  there less the noise, and the tail would lower C80 and raise Ts;
- where it had not, every sample is read and nothing is taken off. The band can
  still decay at its last sample, and then lacks the same tail; or it can have
  met its noise before, and then holds that noise, which lowers C80 and raises
  Ts. Nothing in the band tells the two apart, but where its line met a level
  shown to be its own decay (:attr:`phonometry.room._decay.Integration.unmet`):
  the band is then read as still decaying.

Each class has its own warning, with what the other readings would move C80 and
Ts by. They are the two readings the clause allows, or the two the record
allows, and not bounds on the error of either.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence


class Shift(NamedTuple):
    """What another reading of a band would move its values by.

    :ivar c80: C80 of that reading less the C80 given, in dB; not finite where
        either is none.
    :ivar ts: The same of Ts, in seconds.
    """

    c80: float
    ts: float


class UntailedBand(NamedTuple):
    """A band whose C50, C80, D50 and Ts were read without its tail.

    :ivar label: The band, as the warning names it.
    :ivar decay: How far its early curve falls before its tail, in dB.
    :ivar met: Whether its decay line met the noise inside the record, so that
        the band is read up to there and less that noise.
    :ivar own: Whether that line met a level read as the band's own decay, and
        nothing was taken off for it.
    :ivar shortened: Whether the band is read to an end short of the record
        (:attr:`phonometry.room._decay.BandDecay.ends`).
    :ivar tail: What the tail of its decay line would move its values by.
    :ivar less_noise: What the power of its last tenth, taken off every sample,
        would (:attr:`phonometry.room._decay.BandDecay.less_noise`); ``None``
        where that was not asked.
    """

    label: str
    decay: float
    met: bool
    own: bool
    shortened: bool
    tail: Shift
    less_noise: Shift | None


def _moved(shift: Shift, most: str = "", *, would: bool = False) -> str:
    """'C80 1.2 dB lower and Ts 34 ms higher', a value with no figure left out.

    :param shift: What the values move by.
    :param most: A word before each figure, a space after it.
    :param would: Whether the first value is said to be what it "would read".
    """
    figures = []
    if math.isfinite(shift.c80):
        figures.append(("C80", f"{abs(shift.c80):.1f} dB", shift.c80))
    if math.isfinite(shift.ts):
        figures.append(("Ts", f"{1000.0 * abs(shift.ts):.0f} ms", shift.ts))
    return " and ".join(
        f"{name} {'would read ' if would and not row else ''}{most}{size} "
        f"{'lower' if value < 0.0 else 'higher'}"
        for row, (name, size, value) in enumerate(figures)
    )


def _largest(shifts: Iterable[Shift]) -> Shift:
    """The figure of largest size of each value; NaN where none has one."""
    rows = list(shifts)
    return Shift(
        *(
            max((v for v in values if math.isfinite(v)), key=abs, default=math.nan)
            for values in (
                [shift.c80 for shift in rows],
                [shift.ts for shift in rows],
            )
        )
    )


def _others(rest: Sequence[UntailedBand], *, noise: bool) -> str:
    """The sentence on the bands of one class that are not named, a space first.

    :param rest: Those bands.
    :param noise: Whether it gives their readings less the noise as well.
    """
    if not rest:
        return ""
    one = len(rest) == 1
    most = "" if one else "up to "
    text = (
        " 1 other band is read so" if one else f" {len(rest)} other bands are read so"
    )
    tail = _moved(_largest(band.tail for band in rest), most)
    if tail:
        text += f", {tail} with {'its tail' if one else 'their tails'}"
    less = _moved(
        _largest(band.less_noise for band in rest if band.less_noise is not None), most
    )
    if noise and less:
        text += f", {less} with that power taken off"
    return f"{text}."


def _met_text(band: UntailedBand) -> str:
    """What is said of a band read up to where its line met the noise."""
    text = (
        f"The {band.label} decays {band.decay:.0f} dB before its noise floor, too "
        "little to continue it by: under 15 dB of decay no tail is added, and C, D "
        "and Ts are read from the samples up to that point, less the noise."
    )
    moved = _moved(band.tail, would=True)
    if moved:
        text += (
            f" With the tail its decay line gives, {moved}; a tail fitted to so "
            "short a decay is too long more often than not, and the difference is "
            "no bound on the error of either reading."
        )
    return text


def _unmet_text(band: UntailedBand) -> str:
    """What is said of a band read to its end with nothing taken off."""
    end = (
        "the point the record is read to" if band.shortened else "the end of the record"
    )
    moved = _moved(band.tail, would=True)
    with_tail = f": with the tail its decay line gives, {moved}" if moved else ""
    met = (
        "and the level its decay line met before is read as its own decay"
        if band.own
        else "where its decay line has not yet met the noise"
    )
    lacking = "They lack" if band.own else "If the band still decays there, they lack"
    text = (
        f"The {band.label} decays {band.decay:.0f} dB before {end}, {met}: under "
        "15 dB of decay no tail is added, and no noise was taken off, so C, D and "
        f"Ts are those of every sample up to there. {lacking} the rest of the decay"
        f"{with_tail}."
    )
    if band.less_noise is None:
        return text
    moved = _moved(band.less_noise, would=True)
    less = (
        f": with the power of its last tenth taken off every sample, {moved}"
        if moved
        else ""
    )
    if band.own:
        return f"{text} Were that level a noise, they would hold it{less}."
    return (
        f"{text} If it met its noise before, they hold that noise{less}. Nothing "
        "here tells which of the two it is."
    )


def untailed_text(bands: Sequence[UntailedBand]) -> str:
    """The warning of the bands of one class read without their tails.

    :param bands: Those bands, the lowest first, all of them ``met`` or none.
        The first is named, with its figures; of the others it gives how many
        they are and the largest figures among them.
    """
    named, *rest = bands
    text = _met_text(named) if named.met else _unmet_text(named)
    noise = not named.met and named.less_noise is not None
    return (
        f"{text}{_others(rest, noise=noise)} ISO 3382-1:2009, 5.3.3 gives the tail "
        "as an optional correction, and A.2.1 asks the integrals of sound strength "
        "to reach 30 dB of decay; this library holds C, D and Ts to the same."
    )
