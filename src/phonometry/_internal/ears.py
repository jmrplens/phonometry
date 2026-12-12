#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Reading a recording that one ear or two ears heard.

The binaural loudness models take a sound as the pressure at one ear or at
each of the two, and they have to agree on what a given array means: which
axis holds the ears, which ear comes first and what is refused. One reader
keeps that answer the same for all of them.
"""

from __future__ import annotations

from collections.abc import Sized
from typing import TYPE_CHECKING, Protocol

import numpy as np

from .frozen import given_type
from .resolve import apply_calibration
from .signal import Signal
from .validation import real_array

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from .types import NumericArrayLike

#: The ears of a listener: the channels a binaural recording has.
N_EARS = 2
#: The rank of an array of channels by samples.
_CHANNELS_BY_SAMPLES = 2


class _TwoEared(Protocol):
    """A result over time that may hold the results of the two ears."""

    @property
    def field(self) -> str: ...

    @property
    def times(self) -> NDArray[np.float64]: ...

    @property
    def left_ear(self) -> _TwoEared | None: ...

    @property
    def right_ear(self) -> _TwoEared | None: ...


def require_ears(result: _TwoEared) -> None:
    """Refuse a result whose two ears are not those of one recording.

    :raises ValueError: if only one ear is there, an ear holds ears of its
        own, or an ear has another time axis or another sound field.
    :raises TypeError: if an ear is not a result of the same kind.
    """
    left, right = result.left_ear, result.right_ear
    if left is None and right is None:
        return
    if left is None or right is None:
        msg = "'left_ear' and 'right_ear' must both be given, or neither of them."
        raise ValueError(msg)
    kind = type(result)
    for name, ear in (("left_ear", left), ("right_ear", right)):
        if not isinstance(ear, kind):
            msg = f"'{name}' must be {kind.__name__}, not {given_type(ear)}."
            raise TypeError(msg)
        if ear.left_ear is not None:
            msg = f"'{name}' must be the result of one ear, not of two."
            raise ValueError(msg)
        if ear.field != result.field or not np.array_equal(ear.times, result.times):
            msg = f"'{name}' must have the 'times' and the 'field' of the result."
            raise ValueError(msg)


def quadratic_mean(
    left: NDArray[np.float64], right: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Both ears together in ECMA-418-2:2025 (Formulae 112, 118 and 170)."""
    return np.asarray(np.hypot(left, right) * np.sqrt(0.5), dtype=np.float64)


def _is_a_series(ear: object) -> bool:
    """Whether *ear* is something with a length in samples.

    A text has a length that is no count of samples, and an array without axes
    has no length at all.
    """
    if isinstance(ear, np.ndarray):
        return ear.ndim > 0
    return isinstance(ear, Sized) and not isinstance(ear, (str, bytes))


def _refuse_what_is_no_pair(x: object, name: str) -> None:
    """Refuse a list of recordings by what is wrong with it.

    A list of signals would convert to an array of their samples and leave
    behind the calibration of each, and the loudness would be that of another
    sound. Two sequences that do not share a length are no array, and the
    conversion would say only that the argument is not numeric.
    """
    if not isinstance(x, (list, tuple)):
        return
    if any(isinstance(ear, Signal) for ear in x):
        msg = (
            f"'{name}' must be one recording, not a list of Signal objects: the "
            "calibration of each would be lost. Stack their samples in pascals "
            "into one array of shape (2, samples), the left ear first."
        )
        raise TypeError(msg)
    if len(x) != N_EARS:
        return
    left, right = x
    if _is_a_series(left) and _is_a_series(right) and len(left) != len(right):
        msg = (
            f"'{name}' must hold two channels of the same length; got "
            f"{len(left)} samples for the left ear and {len(right)} for the right."
        )
        raise ValueError(msg)


def read_ears(
    x: Signal | NumericArrayLike, name: str = "x", *, presentation: str = "binaural"
) -> tuple[NDArray[np.float64], NDArray[np.float64] | None]:
    """The calibrated pressure at the left ear and, if *x* holds one, at the right.

    A 1-D signal is one recording, and the second value is ``None``: which
    ears hear it is the caller's question. Two channels are the two ears, the
    left first. The layout of the library is ``(channels, samples)``; a bare
    array of shape ``(samples, 2)``, which is how audio files are usually
    read, is taken too. A bare array of two by two is read by rows. A
    :class:`~phonometry.io.Signal` says which of its axes holds the channels,
    so it is never read the other way round.

    :param x: The recording.
    :param name: The caller's name for the parameter, quoted in the messages.
    :param presentation: How the sound reaches the listener. A second channel
        is refused unless this is ``"binaural"``: ``"diotic"`` is one sound at
        both ears and ``"monaural"`` a sound at one, and dropping a channel or
        labelling two sounds as one would give an answer to another question.
    :return: The samples of the left ear and of the right one, or ``None``.
    :raises ValueError: if *x* is ``None``, has neither one channel nor two,
        has no samples, holds a value that is not finite, or brings two
        channels with another *presentation*.
    :raises TypeError: if *x* is a list of signals, or holds a text or a value
        that is not a real number.
    """
    if x is None:
        msg = f"'{name}' must be a signal, not None."
        raise ValueError(msg)
    _refuse_what_is_no_pair(x, name)
    samples = np.atleast_1d(real_array(x, name))
    shape = samples.shape
    if (
        samples.ndim == _CHANNELS_BY_SAMPLES
        and shape[0] != N_EARS
        and shape[1] == N_EARS
        and not isinstance(x, Signal)
    ):
        samples = samples.T
    if samples.ndim != 1 and (
        samples.ndim != _CHANNELS_BY_SAMPLES or samples.shape[0] != N_EARS
    ):
        msg = (
            f"'{name}' must be a 1-D time series, or a recording of two "
            "channels, the left ear first, of shape (2, samples); got shape "
            f"{shape}."
        )
        raise ValueError(msg)
    if samples.ndim != 1 and presentation != "binaural":
        msg = (
            f"'presentation' must be 'binaural' for a two-channel '{name}'; got "
            f"{presentation!r}. 'diotic' is one sound at both ears and "
            "'monaural' a sound at one ear: pass that channel alone."
        )
        raise ValueError(msg)
    if samples.size == 0:
        msg = f"'{name}' must not be empty."
        raise ValueError(msg)
    if not np.all(np.isfinite(samples)):
        msg = (
            f"'{name}' must contain only finite samples; a None inside the "
            "sequence arrives as a NaN and is refused the same way."
        )
        raise ValueError(msg)
    pressure = apply_calibration(x, samples, name=name)
    if pressure.ndim == 1:
        return pressure, None
    return pressure[0], pressure[1]
