#  Copyright (c) 2026. Jose Manuel Requena Plens
"""What is said of the end of a band in a record that digital silence follows.

Digital silence after a record says that it was recorded whole, and a window laid
over a measured response is such a record. It holds a background before its direct
sound and ends over it, so it does not show "the final background level following
the decay" that ISO 3382-1:2009, 4.2.2.3 asks for, and a band of it holds what
its samples hold. Two things the record cannot tell are said:

- a band that rises to the level it ends at, where the record cut before it rises
  does not end in that background either: the band keeps the sound it ends in
  (:attr:`phonometry.room._decay.BandDecay.rises`);
- a band whose decay line met the level it ends at, which can be a background
  louder than the one before the direct sound
  (:attr:`phonometry.room._decay.BandDecay.met_level`).

Each is said once a call, of the lowest band it applies to.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

_WHOLE = "The silence says the record was recorded whole"


class SilenceTexts(NamedTuple):
    """How the two warnings end, by what a caller read of the band.

    :ivar rises: How a band that rises to the level it ends at was read.
    :ivar met: What was done with the level the decay line of a band met.
    """

    rises: str
    met: str


def of_its_samples(rises: str, met: str) -> SilenceTexts:
    """The ends of the warnings of a band read from its samples.

    :param rises: What of the band holds the sound it ends in, with its verb.
    :param met: What of the band holds the level its decay line met, with its verb.
    """
    return SilenceTexts(
        f"the band is read as recorded: {rises} the sound it ends in, which the "
        "record cannot tell from the response (ISO 3382-1:2009, 4.2.2.3).",
        f"{_WHOLE}, so that level was read as part of the band and nothing was "
        "taken off: if it is a background noise louder than the one before the "
        f"direct sound, {met} it, and the record cannot tell "
        "(ISO 3382-1:2009, 4.2.2.3).",
    )


#: The same for the backward integral of ISO 3382-1:2009, 5.3.3, which stops where
#: the decay line meets that level whatever follows the record.
OF_THE_BACKWARD_INTEGRAL = SilenceTexts(
    "the band is read to the end of the record: its decay curve rests on the sound "
    "it ends in, which the record cannot tell from the response "
    "(ISO 3382-1:2009, 4.2.2.3).",
    "The decay curve stops there and has that level taken off as background noise "
    "(ISO 3382-1:2009, 5.3.3), and the record cannot tell whether it is one or the "
    "decay of the band, cut by the end of the record (4.2.2.3).",
)


@dataclass
class BandsBeforeSilence:
    """The bands of a call that digital silence follows and whose end is not told.

    :ivar rises: Bands that rise to the level they end at and were not cut, each
        with the seconds from the direct sound at which it starts to, in the first
        response where it does.
    :ivar risen: The responses of each of those bands that do, by the name of the
        argument; empty for a measure of one response.
    :ivar met: Bands that hold the level their decay line met, with the responses
        where they do.
    """

    rises: dict[int, float] = field(default_factory=dict)
    risen: dict[int, list[str]] = field(default_factory=dict)
    met: dict[int, list[str]] = field(default_factory=dict)

    def note(
        self, index: int, rises: float | None, *, met_level: bool, name: str = ""
    ) -> None:
        """Note what is to be said of a band, if anything.

        :param index: The band; the lowest first.
        :param rises: :attr:`phonometry.room._decay.BandDecay.rises`.
        :param met_level: :attr:`phonometry.room._decay.BandDecay.met_level`.
        :param name: The response it is a band of, where the measure names it.
        """
        names = [name] if name else []
        if rises is not None:
            self.rises.setdefault(index, rises)
            self.risen.setdefault(index, []).extend(names)
        if met_level:
            self.met.setdefault(index, []).extend(names)

    def texts(self, label: Callable[[int], str], ends: SilenceTexts) -> list[str]:
        """The warnings: each of the two, once, of the lowest band it applies to.

        :param label: How a warning names a band.
        :param ends: How each ends.
        """
        record = (
            "in a record that ends over the background it holds before its direct "
            "sound and that digital silence follows"
        )
        texts = []
        if self.risen:
            index, names = next(iter(self.risen.items()))
            texts.append(
                f"The {label(index)}{_of(names)} rises to the level it ends at from a "
                f"stretch it holds lower, {self.rises[index]:.3f} s after its direct "
                f"sound, {record}. {_WHOLE}, and the record cut at that stretch does "
                f"not end in that background, so {ends.rises}"
            )
        if self.met:
            index, names = next(iter(self.met.items()))
            others = len(self.met)
            rest = "" if others == 1 else f", the lowest of {others} such bands,"
            texts.append(
                f"The decay line of the {label(index)}{_of(names)}{rest} met the level "
                f"the band ends at, {record}. {ends.met}"
            )
        return texts


def _of(names: Sequence[str]) -> str:
    """The responses a band is of, as a warning names them; empty for none."""
    if not names:
        return ""
    return " of " + " and ".join(f"'{name}'" for name in names)
