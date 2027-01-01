#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The constant offset a record ends on, read from its end alone.

A microphone or an interface can add a constant to every sample. Where a record
holds a background before its direct sound, the end is compared with it
(:func:`phonometry.room._decay.background_offset`). A record cut at its direct
sound holds none, as the free-field reference of the sound strength often is, and
says what it stands on only by its end: a constant is the same wherever the record
has gone quiet, which the mean of a decay, of the noise of wind or of a slow drift
is not. No standard gives a rule for it. ISO 3382-1:2009, 5.3.3 reads the
background from the end of the record, and so does this.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from .._internal.boundary import settled
from .._internal.validation import exactly_nonzero
from ._shared import MIN_SILENCE_SAMPLES, NOISE_TAIL_FRACTION

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from numpy.typing import NDArray

#: The least of a record its offset is read from, in seconds. The last tenth of a
#: short record is too short to ask: over 10 ms the noise of wind between 1 Hz and
#: 10 Hz is a constant, and by their end alone 68 of 200 records of 0.1 s with such
#: a noise passed for one on an offset. Over 0.1 s none of 1400 records of 0.1 s to
#: 4 s does.
_LEAST_STRETCH_S = 0.1

#: The parts that stretch is divided into, whose means are compared.
_PARTS = 10

#: The most those means can scatter, their standard deviation over their mean, for
#: them to be one constant. The mean of all of them then lies within a tenth of it,
#: and what is left in the record once it is taken off stands 20 dB under it.
_SCATTER = 0.1

#: How many times the power the end holds about its own means a part of the record
#: can hold for it to have gone as quiet, so that it must stand on the same constant.
_AS_QUIET = 2.0

#: Decibels an offset has to move what a band holds by for it to be told. Half the
#: just noticeable difference of the sound strength (ISO 3382-1:2009, Table A.1).
_TOLD_DB = 0.5


def _longest_silence(samples: NDArray[np.float64]) -> int:
    """How many exact zeros the longest run of them in a stretch has."""
    sounding = np.flatnonzero(exactly_nonzero(samples))
    edges = np.concatenate(([-1], sounding, [samples.size]))
    return int(np.max(np.diff(edges))) - 1


def constant_at_the_end(x: NDArray[np.float64], fs: float | None) -> float:
    """The constant a record stands on once it has gone quiet, or ``0.0``.

    The mean of its last tenth, or of its last 0.1 s where that is longer. Three
    things show that it is a constant of the record and not what the record holds
    there:

    - The means of the ten parts of that stretch, and with them those of every part
      before it that has gone as quiet, scatter by less than a tenth of it. A drift
      slower than the stretch is a constant over it and not over the rest.
    - The stretch lies in the second half of the record. In a shorter record there
      is no telling the end from the sound.
    - The record holds no digital silence. A response computed from image sources
      does, between its first arrivals, and stands on nothing: its arrivals are all
      of one sign, and where it is cut their mean can be as steady as an offset.

    What the scatter lets through depends on the noise. The mean of a part of ``n``
    samples of a white one scatters by its effective value over the root of ``n``, so
    parts of 10 ms at 48 kHz show an offset down to 7 dB under it. Under a pink noise,
    or a hum of 50 Hz that no part holds a cycle of, an offset can stay up to some
    15 dB over the noise.

    :param x: The record from its direct sound on, or a whole recording.
    :param fs: Sample rate in Hz; ``None`` where it is not known, and the last
        tenth is then read whatever it lasts.
    :return: The constant; exactly ``0.0`` where none is shown.
    :raises TypeError: if ``x`` is not an array of ``float64``.
    """
    least = 0 if fs is None else round(_LEAST_STRETCH_S * fs)
    length = max(round(NOISE_TAIL_FRACTION * x.size), least) // _PARTS
    stretch = length * _PARTS
    if length < 1 or 2 * stretch > x.size:
        return 0.0
    parts = x[x.size % length :].reshape(-1, length)
    means = np.mean(parts, axis=1)
    power = np.var(parts, axis=1)
    quiet = power <= _AS_QUIET * float(np.mean(power[-_PARTS:]))
    quiet[-_PARTS:] = True
    constant = float(np.mean(means[-_PARTS:]))
    if float(np.std(means[quiet], ddof=1)) >= _SCATTER * abs(constant):
        return 0.0
    if _longest_silence(x) >= MIN_SILENCE_SAMPLES:
        return 0.0
    return constant


class MovedBand(NamedTuple):
    """The lowest band an offset would move, and by how many decibels."""

    band: int
    shift: float


def moved_by_an_offset(
    bands: Sequence[int],
    without: Callable[[int], float],
    with_it: Callable[[int], float],
) -> MovedBand | None:
    """The lowest band whose energy an offset left in would move by over 0.5 dB.

    :param bands: The bands read, the lowest first.
    :param without: What gives the energy a band holds from the direct sound on, that
        of the exposure level of ISO 3382-1:2009, Equation (A.2), of the record with
        its offset taken off.
    :param with_it: The same of the record with the offset left in.
    :return: That band; ``None`` where there is none.
    """
    # All of the one and then all of the other: a record holds one transform.
    levels = [_level(without(band)) for band in bands]
    for band, level in zip(bands, levels, strict=True):
        shift = _level(with_it(band)) - level
        if settled(abs(shift)) > _TOLD_DB:
            return MovedBand(band, shift)
    return None


def _level(energy: float) -> float:
    """The level of an energy in dB, NaN for none, which no shift is told of."""
    return 10.0 * math.log10(energy) if energy > 0.0 else math.nan


def offset_text(
    name: str, samples: NDArray[np.float64], offset: float, label: str, shift: float
) -> str:
    """What is said of an offset taken off a record with nothing before its sound.

    :param name: The record, as the sentence starts.
    :param samples: Its samples, as they were given.
    :param offset: The offset.
    :param label: How the lowest band it would move is named.
    :param shift: By how many decibels, up or down (:class:`MovedBand`).
    """
    under_peak = 20.0 * math.log10(float(np.max(np.abs(samples))) / abs(offset))
    moved = "raise" if shift > 0.0 else "lower"
    return (
        f"{name} holds no background before its direct sound and ends on a constant "
        f"offset {under_peak:.0f} dB under its peak, which was taken off every sample: "
        f"left in, it would {moved} the energy of the {label} by {abs(shift):.1f} dB. "
        "The offset is read from the end of the record alone, the mean of its last "
        "tenth or of its last 0.1 s; keep 20 ms of the background before the direct "
        "sound and it is read against that background."
    )
