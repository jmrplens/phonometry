#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What is said of the end of a band in a record that digital silence follows.

Digital silence after a record says that it was recorded whole, and a window laid
over a measured response is such a record. It holds a background before its direct
sound and ends over it, so it does not show "the final background level following
the decay" that ISO 3382-1:2009, 4.2.2.3 asks for, and a band of it holds what
its samples hold. Three things the record cannot tell are said
(:class:`phonometry.room._decay.BeforeSilence`):

- a band that rises to the level it ends at, where the record cut before it rises
  does not end in that background either: the band keeps the sound it ends in;
- a band whose decay line met the level it ends at, which can be a background;
- a band that met a background inside the record, far under what it ends at, and
  is read up to there: what it holds after that is left out, and can be a sound of
  the response the record was closed in.

Each is said once a call, of the lowest band it applies to and of every response
of the call where it does.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ._decay import BeforeSilence, PastItsBackground

_WHOLE = "The silence says the record was recorded whole"

_RECORD = (
    "in a record that ends over the background it holds before its direct sound and "
    "that digital silence follows"
)


class SilenceTexts(NamedTuple):
    """How the warnings end, by what a caller read of the band.

    :ivar rises: How a band that rises to the level it ends at was read.
    :ivar rises_stopped: The same of one whose decay line met that level.
    :ivar met: What was done with the level the decay line of a band met.
    :ivar moves: What the part left out after a background would move, as a clause
        between commas.
    """

    rises: str
    rises_stopped: str
    met: str
    moves: str


#: What the part of a band left out after a background would move, where its ratios
#: are asked (:attr:`phonometry.room._decay.PastItsBackground.moves`).
MOVES_THE_RATIOS = "C80 by more than 1 dB or Ts by more than 10 ms"


def of_its_samples(rises: str, met: str, moves: str = "") -> SilenceTexts:
    """The ends of the warnings of a band read from its samples.

    :param rises: What of the band holds the sound it ends in, with its verb.
    :param met: What of the band holds the level its decay line met, with its verb.
    :param moves: What the part of a band left out after a background would move;
        empty to leave it unsaid.
    """
    kept = (
        f"the band is read as recorded: {rises} the sound it ends in, which the "
        "record cannot tell from the response (ISO 3382-1:2009, 4.2.2.3)."
    )
    return SilenceTexts(
        rises=kept,
        rises_stopped=kept,
        met=(
            f"{_WHOLE}, so that level was read as part of the band and nothing was "
            f"taken off: if it is a background noise, {met} it, and the record cannot "
            "tell it from the decay of the band, cut by the end of the record "
            "(ISO 3382-1:2009, 4.2.2.3)."
        ),
        moves=f", which would move {moves}," if moves else "",
    )


#: The same for the backward integral of ISO 3382-1:2009, 5.3.3, which stops where
#: the decay line meets that level whatever follows the record.
OF_THE_BACKWARD_INTEGRAL = SilenceTexts(
    rises=(
        "the band is read to the end of the record: its decay curve rests on the "
        "sound it ends in, which the record cannot tell from the response "
        "(ISO 3382-1:2009, 4.2.2.3)."
    ),
    rises_stopped=(
        "the band is not cut there. Its decay curve stops where its decay line meets "
        "the level of that sound, and has it taken off as background noise "
        "(ISO 3382-1:2009, 5.3.3), which the record cannot tell from the response "
        "(4.2.2.3)."
    ),
    met=(
        "The decay curve stops there and has that level taken off as background noise "
        "(ISO 3382-1:2009, 5.3.3), and the record cannot tell whether it is one or the "
        "decay of the band, cut by the end of the record (4.2.2.3)."
    ),
    moves="",
)


@dataclass
class BandsBeforeSilence:
    """The bands of a call that digital silence follows and whose end is not told.

    Of each band, by the name of the response it is one of (the argument of the
    caller), empty for a measure of one response.

    :ivar labels: How a warning names each band noted.
    :ivar rises: Bands that rise to the level they end at and were not cut, with the
        seconds from the direct sound at which each starts to.
    :ivar rises_stopped: The ones of them whose decay line met that level, in any
        response.
    :ivar met: Bands that hold the level their decay line met.
    :ivar past: Bands read up to a background they met inside the record, with what
        each holds after it.
    """

    labels: dict[int, str] = field(default_factory=dict)
    rises: dict[int, dict[str, float]] = field(default_factory=dict)
    rises_stopped: set[int] = field(default_factory=set)
    met: dict[int, dict[str, None]] = field(default_factory=dict)
    past: dict[int, dict[str, PastItsBackground]] = field(default_factory=dict)

    def note(
        self, index: int, label: str, silence: BeforeSilence | None, name: str = ""
    ) -> None:
        """Note what is to be said of a band, if anything.

        :param index: The band.
        :param label: How a warning names it.
        :param silence: What its record does not tell of it.
        :param name: The response it is a band of, where the measure names it.
        """
        if silence is None:
            return
        self.labels[index] = label
        if silence.rises is not None:
            self.rises.setdefault(index, {})[name] = silence.rises
            if silence.level:
                self.rises_stopped.add(index)
        if silence.level == "end":
            self.met.setdefault(index, {})[name] = None
        if silence.past is not None:
            self.past.setdefault(index, {})[name] = silence.past

    def texts(self, ends: SilenceTexts) -> list[str]:
        """The warnings: each of the three, once, of the lowest band it applies to.

        :param ends: How each ends.
        """
        texts = []
        if self.rises:
            index = min(self.rises)
            seconds = self.rises[index]
            read = ends.rises_stopped if index in self.rises_stopped else ends.rises
            texts.append(
                f"The {self.labels[index]}{_of(seconds)} rises to the level it ends at from "
                f"a stretch it holds lower, {_after(seconds.values())}, {_RECORD}. "
                f"{_WHOLE}, and the record cut at that stretch does not end in that "
                f"background, so {read}"
            )
        if self.met:
            index = min(self.met)
            texts.append(
                f"The decay line of the {self.labels[index]}{_of(self.met[index])}"
                f"{_lowest_of(len(self.met))} met the level the band ends at, "
                f"{_RECORD}. {ends.met}"
            )
        if self.past:
            index = min(self.past)
            held = self.past[index]
            rise = min(past.rise for past in held.values())
            texts.append(
                f"The decay line of the {self.labels[index]}{_of(held)}"
                f"{_lowest_of(len(self.past))} met a background "
                f"{_after(past.time for past in held.values())}, {rise:.0f} dB under "
                f"the level the band ends at, {_RECORD}. The band is read up to there, "
                "as ISO 3382-1:2009, 5.3.3 reads one up to its t1, and what it holds "
                f"after that{ends.moves} is left out: the record cannot tell whether "
                "it belongs to the response (4.2.2.3)."
            )
        return texts


def _of(names: Iterable[str]) -> str:
    """The responses a band is of, as a warning names them; empty for none."""
    named = [f"'{name}'" for name in names if name]
    return f" of {' and '.join(named)}" if named else ""


def _lowest_of(bands: int) -> str:
    """That the band named is the lowest of several; empty for one."""
    return f", the lowest of {bands} such bands," if bands > 1 else ""


def _after(seconds: Iterable[float]) -> str:
    """How long after its direct sound a band of one or two responses does something.

    :param seconds: The time in each response, in the order they are named.
    """
    times = list(dict.fromkeys(f"{time:.3f} s" for time in seconds))
    if len(times) == 1:
        return f"{times[0]} after its direct sound"
    return f"{' and '.join(times)} after the direct sound of each"
