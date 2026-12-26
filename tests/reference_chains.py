#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The chains of other room acoustics software, written again for the tests.

A published room parameter holds the chain that computed it: the filter, the
order in which the response is filtered and divided, what is done with its
background. Where the library reads another value than a sheet, the test that
compares them runs the chain of the sheet on the same samples; if that chain
gives the sheet, the difference between the chain and the library is all there
is to account for. Nothing of :mod:`phonometry` is in this module, so what it
reproduces is evidence of the sheet and not of the library.

The chains here:

- **IRIS**: :func:`forward_band`, a Butterworth filter of six poles run forward
  over the whole response, which is cut afterwards at the onset of the
  broadband response (:func:`onset`), with nothing done about the background.
  IRIS does not publish its filter; it is inferred from the values it gives
  (``tests/room/test_rir_stnicholas_oracle.py``).
- **The tables of OpenAIR** come from more than one chain. All of them filter
  forward and cut afterwards; the poles are six in most, and eight or four in
  the others. Some leave the background in the backward integral
  (:func:`decay_curve_db`), and some take the mean power of the last tenth of
  the band off first (:func:`decay_curve_less_background_db`). OpenAIR
  publishes none of it, and all of it is inferred from the values
  (``tests/room/test_rir_openair_tables.py``, which says which table is which).
- **ITA-Toolbox**: :func:`start_of_response`, :func:`band_with_no_phase`,
  :func:`background` and :func:`tail_energy`, which :func:`toolbox_band` puts
  together and :func:`toolbox_decay_times` reads. The toolbox
  (``ita_roomacoustics.m``, ``ita_start_IR.m`` and
  ``ita_roomacoustics_reverberation_time_lundeby.m``; copyright of the
  Institute of Technical Acoustics of RWTH Aachen University, under the terms
  of its ``license.txt``, https://git.rwth-aachen.de/ita/toolbox) is followed
  from the description of what it does; none of its code is here
  (``tests/room/test_rir_detmold_oracle.py``,
  ``tests/room/test_rir_bras_oracle.py``).

:class:`BandFilter` is the other half of the comparison: the same filter with
the response divided before it is filtered, as ISO 3382-1:2009, A.3.4 has it
for the measures with an early and a late part. Between a chain and that, only
the order changes.

What the library says it reads is written here a second time too, from its
description: twelve poles between edges of base ten, the window cut before the
filter for the early decay time (:func:`own_curve`, :func:`own_early_line`),
and one pass of the filter over the time-reversed response for the
reverberation times (:func:`own_reverberation`). The point at which the band
meets its background and what follows it are those of the toolbox, so a value
that agrees with the library agrees in what it is defined to be, and not by
sharing its code.
"""

from __future__ import annotations

import functools
import math
from typing import TYPE_CHECKING, NamedTuple

import numpy as np
from scipy import fft, signal

if TYPE_CHECKING:
    from numpy.typing import NDArray

#: Poles of the band filter that reproduces IRIS and the tables of OpenAIR.
FORWARD_POLES = 6

#: The start of a response for IRIS and for OpenAIR: the first sample within
#: 20 dB of the maximum of the squared response (ISO 3382-1:2009, A.3.4).
_ONSET_DEPTH = 10.0**-2.0

#: Poles of the band filter of the toolbox, and the samples it keeps of the
#: impulse response of that filter.
_TOOLBOX_POLES = 10
_TOOLBOX_FILTER_SAMPLES = 2**15
#: How many times the toolbox reads a background again at most.
_TOOLBOX_ROUNDS = 31

#: The band filter the library declares: its poles, and the samples kept of the
#: impulse response of that filter here.
OWN_POLES = 12
_OWN_FILTER_SAMPLES = 2**15
#: How long before the onset the library opens its windows, s.
_OWN_GUARD_S = 0.001
#: The zeros put ahead of a response that is filtered time-reversed, so that
#: its ring before the direct sound is kept: this many over the bandwidth, s.
_OWN_RING_TIMES_BANDWIDTH = 8.0


def onset(ir: NDArray[np.float64]) -> int:
    """The first sample of ``ir`` within 20 dB of its maximum, squared."""
    power = ir * ir
    return int(np.flatnonzero(power >= _ONSET_DEPTH * np.max(power))[0])


def third_octave(centre: float) -> tuple[float, float]:
    """The edges of a one-third octave of base ten."""
    return centre * 10.0**-0.05, centre * 10.0**0.05


def octave(centre: float) -> tuple[float, float]:
    """The edges of an octave of base two."""
    return centre * 2.0**-0.5, centre * 2.0**0.5


def forward_band(
    ir: NDArray[np.float64],
    fs: float,
    edges: tuple[float, float],
    poles: int = FORWARD_POLES,
) -> NDArray[np.float64]:
    """``ir`` through a Butterworth band filter of ``poles`` poles, run forward."""
    sections = signal.butter(poles // 2, edges, "bandpass", fs=fs, output="sos")
    return np.asarray(signal.sosfilt(sections, ir))


@functools.lru_cache(maxsize=128)
def filter_response(
    edges: tuple[float, float], poles: int, fs: float, samples: int
) -> NDArray[np.float64]:
    """The first ``samples`` of what :func:`forward_band` gives of an impulse."""
    impulse = np.zeros(samples)
    impulse[0] = 1.0
    response = forward_band(impulse, fs, edges, poles)
    response.flags.writeable = False
    return response


def decay_curve_db(band: NDArray[np.float64], tail: float = 0.0) -> NDArray[np.float64]:
    """The backward integrated ``band``, in dB under its start.

    ``tail`` is the energy that follows the last sample.
    """
    curve = np.cumsum((band * band)[::-1])[::-1] + tail
    with np.errstate(divide="ignore"):
        return np.asarray(10.0 * np.log10(curve / curve[0]))


def decay_curve_less_background_db(band: NDArray[np.float64]) -> NDArray[np.float64]:
    """The backward integrated ``band`` less its background, in dB under its start.

    The background is the mean of the last tenth of the squared band, taken
    off every squared sample before the sum.
    """
    power = band * band
    power = power - np.mean(power[-(power.size // 10) :])
    curve = np.cumsum(power[::-1])[::-1]
    return np.asarray(10.0 * np.log10(np.maximum(curve / curve[0], 1e-30)))


@functools.lru_cache(maxsize=128)
def _power_gain(
    edges: tuple[float, float], poles: int, fs: float, samples: int, size: int
) -> NDArray[np.float64]:
    """The squared modulus of a band filter over an FFT of ``size`` samples."""
    spectrum = fft.rfft(filter_response(edges, poles, fs, samples), size)
    return np.asarray(np.abs(spectrum) ** 2)


class BandFilter(NamedTuple):
    """A Butterworth band filter, and how long its impulse response is kept."""

    edges: tuple[float, float]
    poles: int
    fs: float
    samples: int

    def energy(self, part: NDArray[np.float64]) -> float:
        """The energy the filter gives of ``part``, all of its ringing counted.

        ``part`` is what a window has cut out of a response, so this is the
        order of ISO 3382-1:2009, A.3.4: the window first and the filter
        after it. The phase of the filter does not move it.
        """
        size = fft.next_fast_len(part.size + self.samples, real=True)
        power = np.abs(fft.rfft(part, size)) ** 2 * _power_gain(*self, size)
        inner = 2.0 * np.sum(power[1:]) - (power[-1] if size % 2 == 0 else 0.0)
        return float((power[0] + inner) / size)

    def curve_db(
        self, response: NDArray[np.float64], tail: float = 0.0
    ) -> NDArray[np.float64]:
        """The decay curve of ``response``, windowed before it is filtered.

        At each sample, the energy of what ``response`` holds from that sample
        on (:meth:`energy`) plus ``tail``, in dB under the first: no delay of
        the filter is left in it. Moving the cut back by one sample adds that
        sample times the part of ``response`` from it on, weighted by the
        autocorrelation of the filter.
        """
        size = fft.next_fast_len(response.size + 2 * self.samples, real=True)
        ahead = fft.irfft(_power_gain(*self, size), size)
        ahead[self.samples :] = 0.0
        ahead[1:] *= 2.0
        spectrum = fft.rfft(response, size) * np.conj(fft.rfft(ahead, size))
        steps = response * fft.irfft(spectrum, size)[: response.size]
        curve = np.cumsum(steps[::-1])[::-1] + tail
        return np.asarray(10.0 * np.log10(np.maximum(curve / curve[0], 1e-30)))


def line_time(
    curve_db: NDArray[np.float64], fs: float, start_db: float, stop_db: float
) -> float:
    """60 dB over the slope of the line of least squares through a decay curve.

    From the first sample at or under ``start_db``, the first of all for 0 dB,
    up to the first at or under ``stop_db``.
    """
    first = int(np.argmax(curve_db <= start_db))
    last = int(np.argmax(curve_db <= stop_db))
    slope = np.polyfit(np.arange(first, last) / fs, curve_db[first:last], 1)[0]
    return float(-60.0 / slope)


# ---------------------------------------------------------------------------
# The ITA-Toolbox
# ---------------------------------------------------------------------------


def start_of_response(ir: NDArray[np.float64]) -> int:
    """The sample the toolbox puts at t = 0.

    The last one before the maximum more than 20 dB under it, taken again
    before the first sample that reaches 14 dB under it earlier than that.
    """
    power = ir * ir
    before = power[: int(np.argmax(power)) + 1] / np.max(power)
    quiet = np.flatnonzero(before < 10.0**-2.0)
    start = int(quiet[-1]) if quiet.size else 0
    heard = np.flatnonzero(before[: start + 1] > 10.0**-1.4)
    if heard.size:
        quiet = quiet[quiet < heard[0]]
        start = int(quiet[-1]) if quiet.size else 0
    return start


def toolbox_filter(centre: float, fs: float) -> BandFilter:
    """The toolbox's one-third octave: ten poles between edges of base two."""
    edges = (centre * 2.0 ** (-1 / 6), centre * 2.0 ** (1 / 6))
    return BandFilter(edges, _TOOLBOX_POLES, fs, _TOOLBOX_FILTER_SAMPLES)


def band_with_no_phase(
    response: NDArray[np.float64], fs: float, centre: float
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """``response`` as the toolbox filters it, from t = 0 on and before it.

    The filter has the modulus of :func:`toolbox_filter` and no phase, so it
    rings before a sound as much as after it. What it puts before the first
    sample of ``response`` comes second, in order of time, and the toolbox
    drops it.
    """
    band_filter = toolbox_filter(centre, fs)
    size = fft.next_fast_len(response.size + band_filter.samples, real=True)
    gain = np.sqrt(_power_gain(*band_filter, size))
    band = fft.irfft(fft.rfft(response, size) * gain, size)
    return band[: response.size], band[response.size :]


class Background(NamedTuple):
    """Where a band meets its background, and the line it follows up to it."""

    #: The mean of the squared background.
    power: float
    #: The time at which the line meets it, s.
    crossing_s: float
    #: 60 dB over the slope of the line, s.
    decay_s: float


def _blocks_db(power: NDArray[np.float64], length: int) -> NDArray[np.float64]:
    """The level of the mean of each whole block of ``length`` samples."""
    count = power.size // length
    means = power[: count * length].reshape(count, length).mean(axis=1)
    with np.errstate(divide="ignore"):
        return np.asarray(10.0 * np.log10(means))


def _mean_db(levels_db: NDArray[np.float64]) -> float:
    return float(10.0 * np.log10(np.mean(10.0 ** (levels_db / 10.0))))


def background(band: NDArray[np.float64], fs: float, nominal: float) -> Background:
    """The background of a band and its crossing, by the method of Lundeby.

    In the toolbox's version of it. The squared band is taken from its own
    start (:func:`start_of_response`) in blocks of 10 ms and 800 periods over a
    thousand; a first background is the mean of the last tenth, and a first
    line runs from the loudest block to the last one more than 10 dB over it.
    The blocks are then made five to each 10 dB of that fall, and the
    background, the line and their crossing are read again until the crossing
    moves by 10 ms or less, or thirty-one times, where two crossings take
    turns: the background from the last tenth, or from 10 dB
    of the line past the crossing if that is earlier, and the line from 30 dB
    to 10 dB over the background.
    """
    start = start_of_response(band)
    power = band[start : band.size - start % 2] ** 2
    length = round((0.8 / nominal + 0.010) * fs)
    levels = _blocks_db(power, length)
    floor = _mean_db(levels[levels.size - 1 - round(levels.size / 10) :])
    first = int(np.argmax(levels))
    last = int(np.flatnonzero(levels > floor + 10.0)[-1])
    at = np.arange(levels.size) * length / fs
    slope, level = np.polyfit(at[first : last + 1], levels[first : last + 1], 1)
    crossing = (floor - level) / slope
    length = round((at[last] - at[first]) * fs * 2.0 / (levels[first] - levels[last]))
    levels = _blocks_db(power, length)
    at = np.arange(levels.size) * length / fs
    loudest = int(np.argmax(levels))
    for _ in range(_TOOLBOX_ROUNDS):
        late = round((crossing - 10.0 / slope) * fs / length)
        floor = _mean_db(levels[max(min(round(0.9 * levels.size), late), 1) - 1 :])
        first = loudest + int(np.argmax(levels[loudest:] < floor + 30.0))
        last = first + 1 + int(np.argmax(levels[first + 1 :] < floor + 10.0))
        slope, level = np.polyfit(at[first : last + 1], levels[first : last + 1], 1)
        previous, crossing = crossing, (floor - level) / slope
        if abs(previous - crossing) <= 0.010:
            break
    return Background(
        power=10.0 ** (floor / 10.0),
        crossing_s=float(crossing + start / fs),
        decay_s=float(-60.0 / slope),
    )


def tail_energy(found: Background, fs: float) -> float:
    """What the line of a band holds after it meets its background.

    The term C of ISO 3382-1:2009, Equation (3), in the units of a sum of
    squared samples: the line goes on from the level of the background.
    """
    return found.power * found.decay_s / (6.0 * math.log(10.0)) * fs


class ToolboxBand(NamedTuple):
    """One band of a response as the toolbox reads it."""

    #: The sample of the response it puts at t = 0.
    start: int
    #: The band from t = 0 on, and what its filter rings before it.
    band: NDArray[np.float64]
    rung: NDArray[np.float64]
    #: The sample at which the band meets its background, from t = 0.
    crossing: int
    #: The energy of the line of the band from there on.
    tail: float

    def curve_db(self) -> NDArray[np.float64]:
        """The decay curve, from 0 dB at t = 0 up to the crossing."""
        return decay_curve_db(self.band[: self.crossing + 1], self.tail)

    def dropped(self) -> float:
        """The share of the energy of the band that is dropped before t = 0."""
        before = float(np.sum(self.rung**2))
        return before / (before + float(np.sum(self.band**2)))


def toolbox_band(
    ir: NDArray[np.float64], fs: float, centre: float, nominal: float
) -> ToolboxBand:
    """The one-third octave of ``ir`` around ``centre`` through the toolbox.

    ``nominal`` is the centre as the band is named, which sets the blocks its
    background is read in (:func:`background`).
    """
    start = start_of_response(ir)
    shifted = np.concatenate([ir[start:], np.zeros(start)])
    band, rung = band_with_no_phase(shifted, fs, centre)
    # The toolbox keeps an even number of samples of the moved response.
    band = band[: ir.size - start - start % 2]
    found = background(band, fs, nominal)
    crossing = round(found.crossing_s * fs)
    return ToolboxBand(start, band, rung, crossing, tail_energy(found, fs))


def toolbox_decay_times(found: ToolboxBand, fs: float) -> dict[str, float]:
    """EDT, T20 and T30 of a band (:func:`toolbox_band`) as the toolbox reads them, s."""
    curve = found.curve_db()
    return {
        "edt": line_time(curve, fs, 0.0, -10.0),
        "t20": line_time(curve, fs, -5.0, -25.0),
        "t30": line_time(curve, fs, -5.0, -35.0),
    }


# ---------------------------------------------------------------------------
# What the library says it reads, written again
# ---------------------------------------------------------------------------


def own_window(ir: NDArray[np.float64], fs: float, stop: int) -> NDArray[np.float64]:
    """``ir`` from 1 ms before its onset up to the sample ``stop``."""
    return ir[onset(ir) - own_ahead(ir, fs) : stop]


def own_ahead(ir: NDArray[np.float64], fs: float) -> int:
    """How many samples :func:`own_window` holds before the onset."""
    return min(round(_OWN_GUARD_S * fs), onset(ir))


def own_filter(centre: float, fs: float) -> BandFilter:
    """The one-third octave the library declares around ``centre``."""
    return BandFilter(third_octave(centre), OWN_POLES, fs, _OWN_FILTER_SAMPLES)


def own_curve(
    ir: NDArray[np.float64], fs: float, centre: float, stop: int, tail: float
) -> NDArray[np.float64]:
    """The decay curve of ``ir`` up to ``stop``, windowed before it is filtered.

    ``centre`` is of base ten, and ``tail`` is the energy that follows the
    sample ``stop``. The first sample is 1 ms before the onset.
    """
    return own_filter(centre, fs).curve_db(own_window(ir, fs, stop), tail)


def own_early_line(curve_db: NDArray[np.float64], fs: float, ahead: int) -> float:
    """60 dB over the slope of the first 10 dB of a decay curve, s.

    The curve is taken from 0 dB at its first sample. The line of least squares
    runs from the sample ``ahead``, the onset, to the first one 10 dB down, that
    one included.
    """
    level = curve_db - curve_db[0]
    last = int(np.argmax(level <= -10.0))
    slope = np.polyfit(np.arange(ahead, last + 1) / fs, level[ahead : last + 1], 1)[0]
    return float(-60.0 / slope)


def own_reverberation(
    ir: NDArray[np.float64], fs: float, centre: float, stop: int, tail: float
) -> tuple[float, float]:
    """T20 and T30 of ``ir`` up to ``stop``, filtered time-reversed, in s.

    The filter runs once over the response backwards in time, with zeros ahead
    of its direct sound for what it rings there. That ring is part of the band:
    cut off, the first decibels of the curve go with it, and the times move by
    up to 11 of their just noticeable differences.
    """
    low, high = third_octave(centre)
    ring = np.zeros(int(_OWN_RING_TIMES_BANDWIDTH / (high - low) * fs))
    behind = np.concatenate([ring, ir[:stop]])[::-1]
    band = forward_band(behind, fs, (low, high), OWN_POLES)[::-1]
    curve = decay_curve_db(band, tail)
    return line_time(curve, fs, -5.0, -25.0), line_time(curve, fs, -5.0, -35.0)
