#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Responses made of separate arrivals, against closed forms.

A direct sound and reflections with digital silence between them, as two
impulses or a response computed from image sources, hold no background noise
and no decay: the noise estimate and the decay line of ISO 3382-1:2009, 5.3.3
have nothing to read there, and the band is integrated whole. The energy
ratios are then those of the record, in closed form:

- **Two impulses**, 1 at the direct sound and ``a`` after ``d`` seconds, in a
  band whose filter g has the autocorrelation r: the window up to 50 ms or
  80 ms holds the first impulse alone and, filtered alone with its ring-down
  (A.3.4), the energy r(0); the rest is the second impulse, a² r(0). So
  D50 = 1 / (1 + a²) and C50 = C80 = 10 lg(1 / a²) in every band. The band
  holds r(0) at the first impulse, a² r(0) at the second and 2 a r(d), the
  product of their two answers, midway between them, so the centre time is
  Ts = a d (a r(0) + r(d)) / ((1 + a²) r(0) + 2 a r(d)).
- **An image-source response** is a train of such impulses. The energy the
  band delivers from each sample on changes only at an arrival, and filtering
  the record from each arrival on, with its whole ring-down, gives the early
  and late energy of each limit by brute force. The centre time of Equation
  (A.13), free of the delay of the filter (A.3.4), is the half-sum of the
  centres of gravity of the record filtered forward and filtered in reverse:
  what one pass delays the other advances.

No number here comes from the decay analysis under test: the oracles filter
with the band filter itself and sum squares.
"""

from __future__ import annotations

import math
from contextlib import nullcontext

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room._decay import (
    GivenRecord,
    analyse_band,
    broadband_onset,
    digital_silence,
    ends_in_arrivals,
    mostly_silence,
    quantised_noise,
)
from phonometry.room._shared import BandBank

FS = 48000

#: Sample of the direct sound in every synthetic record.
FIRST = 2400

#: Octaves from 250 Hz to 4 kHz and one-third octaves from 400 Hz to 2.5 kHz.
OCTAVES = ((250.0, 4000.0), 1)
THIRDS = ((400.0, 2500.0), 3)
BANKS = [OCTAVES, THIRDS]
BANK_IDS = ["octaves", "one-third octaves"]
#: The eight octaves from 63 Hz to 8 kHz.
WIDE = (63.0, 8000.0)
FILTERINGS = ["time_reversed", "forward"]


def _band_impulse(bank: BandBank, index: int) -> np.ndarray:
    """The impulse response g of one band filter, rung out for 60/B."""
    trail = math.ceil(60.0 / float(bank.bandwidths[index]) * FS)
    return bank.filter(index, np.ones(1), lead=bank.pad(index), trail=trail)


def _pair(amplitude: float, spacing_s: float, *, padded: bool) -> np.ndarray:
    """1 at :data:`FIRST` and ``amplitude`` ``spacing_s`` later."""
    second = FIRST + round(spacing_s * FS)
    record = np.zeros(second + 1 + (round(0.5 * FS) if padded else 0))
    record[FIRST] = 1.0
    record[second] = amplitude
    return record


@pytest.mark.parametrize("decay_filtering", FILTERINGS)
@pytest.mark.parametrize(("limits", "fraction"), BANKS, ids=BANK_IDS)
@pytest.mark.parametrize("spacing_s", [0.1, 0.2, 0.45])
@pytest.mark.parametrize("amplitude", [1.0, 0.9, 0.5, 0.3, 0.1])
def test_two_impulses_split_their_energy_as_the_band_filtered_pair(
    amplitude: float,
    spacing_s: float,
    limits: tuple[float, float],
    fraction: int,
    decay_filtering: str,
) -> None:
    """C50, C80, D50 and Ts of a pair in every band, from r(0) and r(d).

    A decay line fitted through the ringing around the two impulses and
    continued past the record reads, with 0.5 after 200 ms, Ts 1.068 s and
    D50 0.108 in the 1 kHz octave, where the closed form gives 40 ms and
    0.8; under forward filtering the line meets the ringing of the direct
    sound and the reflection is cut away. Integrated whole, measured: Ts
    within 6e-11 s, D50 and C at the rounding of a double. Two impulses are
    no decay: no T20 or T30 is read, nor an EDT while the reflection lies
    within 20 dB of the whole energy, the 10 dB of the range and 10 dB
    under it (a line through the early curve read 0.0001 s for 0.3). With
    0.1 the curve falls 20 dB at the direct sound itself, and its EDT is
    that fall.
    """
    record = _pair(amplitude, spacing_s, padded=True)
    result = room.room_parameters(
        record, FS, limits=limits, fraction=fraction, decay_filtering=decay_filtering
    )
    bank = BandBank(FS, limits, fraction)
    lag = round(spacing_s * FS)
    square = amplitude * amplitude
    for index in range(bank.n_bands):
        g = _band_impulse(bank, index)
        r0 = float(np.dot(g, g))
        rd = float(np.dot(g[:-lag], g[lag:]))
        ts = amplitude * spacing_s * (amplitude * r0 + rd)
        ts /= (1.0 + square) * r0 + 2.0 * amplitude * rd
        assert result.ts[index] == pytest.approx(ts, abs=1e-8)
        assert result.d50[index] == pytest.approx(1.0 / (1.0 + square), abs=1e-9)
        for clarity in (result.c50[index], result.c80[index]):
            assert clarity == pytest.approx(-10.0 * math.log10(square), abs=1e-8)
    if amplitude >= 0.3:
        assert np.all(np.isnan(result.edt))
    assert np.all(np.isnan(result.t20))
    assert np.all(np.isnan(result.t30))


@pytest.mark.parametrize("decay_filtering", FILTERINGS)
@pytest.mark.parametrize("amplitude", [0.9, 0.5, 0.3])
def test_a_pair_cut_at_its_reflection_reads_as_the_padded_pair(
    amplitude: float, decay_filtering: str
) -> None:
    """Invariance: the zeros after the last arrival change nothing.

    The record that ends on its reflection and the record followed by 0.5 s
    of digital silence are one response. 4.1.0 read the zeros as noise and
    got the padded pair right, and the cut one wrong (Ts 1 ms where the
    closed form is 40 ms, the reflection cut away).
    """
    padded = room.room_parameters(
        _pair(amplitude, 0.2, padded=True),
        FS,
        limits=OCTAVES[0],
        decay_filtering=decay_filtering,
    )
    cut = room.room_parameters(
        _pair(amplitude, 0.2, padded=False),
        FS,
        limits=OCTAVES[0],
        decay_filtering=decay_filtering,
    )
    for name in ("c50", "c80", "d50", "ts"):
        np.testing.assert_allclose(
            getattr(cut, name), getattr(padded, name), rtol=1e-12, atol=1e-12
        )


@pytest.mark.parametrize("quantity", ["reverberation", "early_decay"])
@pytest.mark.parametrize("decay_filtering", FILTERINGS)
def test_the_curve_of_a_pair_holds_the_reflection_and_nothing_more(
    quantity: str, decay_filtering: str
) -> None:
    """Between the two impulses the curve stands at 10 lg(a² / (1 + a²)).

    Halfway between them the band holds the reflection alone, -6.99 dB of
    the whole for a = 0.5; past the record it holds nothing, so the curve
    ends there, once the filter has rung out on it. A line through the
    ringing continued past the end would hold the curve at -0.51 dB at
    0.194 s in the 1 kHz octave.
    """
    record = _pair(0.5, 0.2, padded=True)
    curve = room.decay_curve(
        record,
        FS,
        band=1000.0,
        quantity=quantity,
        decay_filtering=decay_filtering,
    )
    halfway = int(np.searchsorted(curve.times, 0.1))
    assert curve.levels[halfway] == pytest.approx(
        10.0 * math.log10(0.25 / 1.25), abs=0.01
    )
    assert curve.times[-1] < 0.2 + 30.0 / (0.71 * 1000.0) + 0.001


def test_a_pair_closer_than_the_limits_is_all_early() -> None:
    """Zeros after the last arrival put no energy after 50 ms: D50 = 1.

    The record ends 30 ms after its direct sound and digital silence follows
    to beyond 80 ms, so the late part is none, as 4.1.0 read it, and the
    clarity, the ratio of the early part to none, has no finite value.
    Without the silence the record stops before the limit and says nothing
    of what follows: D50 and C are NaN.
    """
    whole = room.room_parameters(_pair(0.5, 0.03, padded=True), FS, limits=OCTAVES[0])
    np.testing.assert_allclose(whole.d50, 1.0, atol=1e-12)
    assert np.all(np.isnan(whole.c50))
    assert np.all(np.isnan(whole.c80))
    for ts in whole.ts:
        assert ts == pytest.approx(0.25 * 0.03 / 1.25, abs=2e-4)
    cut = room.room_parameters(_pair(0.5, 0.03, padded=False), FS, limits=OCTAVES[0])
    assert np.all(np.isnan(cut.d50))
    assert np.all(np.isnan(cut.c80))


@pytest.mark.parametrize("decay_filtering", FILTERINGS)
@pytest.mark.parametrize("limits", [None, OCTAVES[0]], ids=["broadband", "octaves"])
def test_the_late_part_needs_a_recorded_sample_at_the_limit(
    limits: tuple[float, float] | None, decay_filtering: str
) -> None:
    """The 50 ms sample is the first of the late part; the record must hold it.

    With its direct sound at sample 2400 at 48 kHz, the window of D50 runs to
    sample 4799 and the late part starts at 4800. A pair whose reflection is
    sample 4799, the last of the record, says nothing of what follows: D50
    and C50 are NaN (the record size was taken as the reach, and D50 read 1).
    One zero more, at sample 4800, is digital silence at the limit: the late
    part is none and D50 is 1. A reflection at sample 4800 is late.
    """
    limit = FIRST + round(0.05 * FS)

    def read(second: int, size: int) -> room.RoomAcousticsResult:
        record = np.zeros(size)
        record[FIRST] = 1.0
        record[second] = 0.5
        return room.room_parameters(
            record, FS, limits=limits, decay_filtering=decay_filtering
        )

    cut = read(limit - 1, limit)
    assert np.all(np.isnan(cut.d50))
    assert np.all(np.isnan(cut.c50))
    silent = read(limit - 1, limit + 1)
    np.testing.assert_allclose(silent.d50, 1.0, atol=1e-12)
    assert np.all(np.isnan(silent.c50))
    late = read(limit, limit + 1)
    assert np.all(late.d50 < 1.0)
    assert np.all(np.isfinite(late.c50))
    if limits is None:
        np.testing.assert_allclose(late.d50, 0.8, rtol=1e-12)


# ---------------------------------------------------------------------------
# Responses computed from image sources
# ---------------------------------------------------------------------------

#: Rooms (dimensions, source, receiver, absorption, order) whose responses
#: end in separate arrivals. In the second, a decay line through its arrivals
#: continued past the record reads Ts 92.6 ms broadband where the record holds
#: 26.2 ms, and D50 0.604 where it holds 0.836.
Room = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
    float | list[float],
    int,
]

ROOMS: list[Room] = [
    ((5.0, 4.0, 3.0), (1.2, 1.1, 1.5), (3.7, 2.6, 1.2), 0.2, 2),
    (
        (10.0, 7.0, 3.5),
        (2.0, 3.5, 1.5),
        (7.5, 2.0, 1.2),
        [0.05, 0.05, 0.05, 0.05, 0.1, 0.9],
        5,
    ),
    ((25.0, 18.0, 10.0), (4.0, 9.0, 2.0), (18.0, 6.0, 1.2), 0.5, 1),
]
ROOM_IDS = [
    "5 x 4 x 3 m, order 2",
    "10 x 7 x 3.5 m, order 5",
    "25 x 18 x 10 m, order 1",
]


def _image_response(case: Room) -> np.ndarray:
    """The response of one room, followed by 0.25 s of digital silence."""
    dimensions, source, receiver, absorption, order = case
    result = room.image_source_rir(
        dimensions, source, receiver, absorption, fs=FS, max_order=order
    )
    return np.concatenate([np.asarray(result.ir, dtype=np.float64), np.zeros(FS // 4)])


def _energy_from(record: np.ndarray, start: int, g: np.ndarray | None) -> float:
    """Energy the band delivers when it is fed the record from ``start`` on."""
    part = record[start:]
    if g is None:
        return float(np.dot(part, part))
    filtered = np.convolve(part, g)
    return float(np.dot(filtered, filtered))


def _centre(record: np.ndarray, start: int, onset: int, g: np.ndarray | None) -> float:
    """Samples from ``onset`` to the centre of gravity of a band, with no delay.

    The record from ``start`` on, filtered forward and in reverse: the half-sum
    of the two centres.
    """
    held = np.zeros_like(record)
    held[start:] = record[start:]

    def centre(signal: np.ndarray, origin: int) -> float:
        power = signal * signal
        times = np.arange(power.size) - origin
        return float(np.dot(times, power) / np.sum(power))

    if g is None:
        return centre(held, onset)
    ahead = centre(np.convolve(held, g), onset)
    behind = centre(np.convolve(held, g[::-1]), onset + g.size - 1)
    return 0.5 * (ahead + behind)


def _closed_form(record: np.ndarray, g: np.ndarray | None) -> dict[str, float]:
    """C50, C80, D50 and Ts of a train of arrivals, by brute force.

    A clarity whose late part is none, a train that ends before its limit,
    is infinite.
    """
    power = record * record
    onset = int(np.flatnonzero(power >= 0.01 * power.max())[0])
    start = max(onset - FS // 1000, 0)
    arrivals = np.flatnonzero(record)
    energies = {int(p): _energy_from(record, int(p), g) for p in arrivals}

    def energy_at(sample: int) -> float:
        later = arrivals[arrivals >= sample]
        return energies[int(later[0])] if later.size else 0.0

    values = {}
    for limit, name in ((0.05, "50"), (0.08, "80")):
        stop = onset + round(limit * FS)
        window = np.zeros_like(record)
        window[start:stop] = record[start:stop]
        early = _energy_from(window, start, g)
        late = energy_at(stop)
        values["c" + name] = 10.0 * math.log10(early / late) if late else math.inf
        if name == "50":
            values["d50"] = early / (early + late)
    values["ts"] = _centre(record, start, onset, g) / FS
    return values


@pytest.mark.parametrize("decay_filtering", FILTERINGS)
@pytest.mark.parametrize("case", ROOMS, ids=ROOM_IDS)
def test_an_image_source_response_reads_its_own_energy_ratios(
    case: Room, decay_filtering: str
) -> None:
    """C50, C80, D50 and Ts of image-source responses, broadband and by band.

    Measured: Ts within 2e-10 s, D50 within 3e-8 and C within 1e-6 dB of the
    brute force in every octave from 250 Hz to 4 kHz and broadband. 4.1.0,
    which read the zeros after a record as noise, was exact broadband once
    the response was padded and off by up to 12 ms in Ts in those octaves.
    """
    record = _image_response(case)
    limits, fraction = OCTAVES
    banded = room.room_parameters(
        record, FS, limits=limits, fraction=fraction, decay_filtering=decay_filtering
    )
    bank = BandBank(FS, limits, fraction)
    results: list[tuple[room.RoomAcousticsResult, int, np.ndarray | None]] = [
        (room.room_parameters(record, FS, limits=None), 0, None)
    ]
    results += [
        (banded, index, _band_impulse(bank, index)) for index in range(bank.n_bands)
    ]
    for result, index, g in results:
        expected = _closed_form(record, g)
        for name, tolerance in (
            ("ts", 1e-8),
            ("d50", 1e-6),
            ("c50", 1e-4),
            ("c80", 1e-4),
        ):
            value = float(getattr(result, name)[index])
            if math.isinf(expected[name]):
                # No late part: the clarity has no finite value.
                assert math.isnan(value), (name, index)
            else:
                assert value == pytest.approx(expected[name], abs=tolerance), (
                    name,
                    index,
                )


def _through_the_filter(response: np.ndarray) -> np.ndarray:
    """A response through the high-pass filter of the image-source guide."""
    high_pass = signal.butter(2, 20.0, "high", fs=FS, output="sos")
    return np.asarray(signal.sosfilt(high_pass, response), dtype=np.float64)


def _distances(
    read: room.RoomAcousticsResult, response: np.ndarray, bank: BandBank
) -> np.ndarray:
    """How far C50 and C80 stand from the energies of the filtered response, in dB.

    One row for C50 and one for C80, a column for each band, NaN where the value
    is withheld. The energies are those of the two sides of each limit, each put
    through the band filter alone (A.3.4). Half a second of zeros lets the
    high-pass filter, which falls 60 dB in 78 ms, give its whole answer to the
    last arrival.
    """
    whole = _through_the_filter(np.concatenate([response, np.zeros(FS // 2)]))
    power = response * response
    onset = int(np.flatnonzero(power >= 0.01 * power.max())[0])
    start = max(onset - FS // 1000, 0)
    distances = np.empty((2, bank.n_bands))
    for index in range(bank.n_bands):
        g = _band_impulse(bank, index)
        for row, clarity, limit in ((0, read.c50, 0.05), (1, read.c80, 0.08)):
            stop = onset + round(limit * FS)
            early, late = (
                float(np.sum(signal.fftconvolve(side, g) ** 2))
                for side in (whole[start:stop], whole[stop:])
            )
            exact = 10.0 * math.log10(early / late)
            distances[row, index] = abs(float(clarity[index]) - exact)
    return distances


#: Dimensions, source, receiver and absorption of a room.
Geometry = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
    float,
]

#: The room of the image-source guide, a small room and a corridor.
GUIDE_ROOM: Geometry = ((7.0, 5.0, 3.0), (2.0, 1.6, 1.5), (5.2, 3.4, 1.7), 0.12)
SMALL_ROOM: Geometry = ((4.5, 3.5, 2.6), (1.2, 1.0, 1.5), (3.2, 2.4, 1.2), 0.3)
CORRIDOR: Geometry = ((50.0, 2.5, 3.0), (7.5, 1.0, 1.5), (30.0, 1.6, 1.2), 0.1)


@pytest.mark.parametrize(
    ("case", "order", "advisory"),
    [
        (GUIDE_ROOM, 30, "The 63 Hz band decays 2"),
        (SMALL_ROOM, 20, None),
        (CORRIDOR, 40, "The response sounds again"),
    ],
    ids=["the room of the guide", "0.27 s at the default order", "a corridor"],
)
def test_a_response_of_enough_orders_is_read_through_a_high_pass_filter(
    case: Geometry, order: int, advisory: str | None
) -> None:
    """The filter of the image-source guide gives a response its low bands.

    The arrivals all have one sign, so what the response holds under 44 Hz
    reaches the 63 Hz octave through the cuts of its windows. At order 20 or
    more, and at least twice the longest side of the room over the shortest,
    C50 and C80 read through a filter at 20 Hz are those of the energies in the
    eight octaves from 63 Hz to 8 kHz, however short the response is.
    """
    longest, shortest = max(case[0]), min(case[0])
    assert order >= max(20.0, 2.0 * longest / shortest)
    response = room.image_source_rir(*case, fs=FS, max_order=order).ir
    filtered = _through_the_filter(response)
    warned = (
        pytest.warns(room.RoomAcousticsWarning, match=advisory)
        if advisory
        else nullcontext()
    )
    with warned:
        read = room.room_parameters(filtered, FS, limits=WIDE)
    assert np.max(_distances(read, response, BandBank(FS, WIDE, 1))) < 0.1


def test_a_short_response_of_many_orders_needs_the_filter() -> None:
    """At the default order a small room of 0.27 s reads its low bands wrong.

    As it comes the 63 Hz octave gives no C50 and a C80 5 dB off, and the
    125 Hz octave a C50 2 dB off: the length of a response does not say that it
    can be read without the filter.
    """
    response = room.image_source_rir(*SMALL_ROOM, fs=FS).ir
    assert response.size < FS // 2
    limits = (63.0, 125.0)
    with pytest.warns(room.RoomAcousticsWarning, match="The 63 Hz band holds too"):
        raw = room.room_parameters(response, FS, limits=limits)
    (c50_63, c50_125), (c80_63, _) = _distances(raw, response, BandBank(FS, limits, 1))
    assert math.isnan(c50_63)
    assert c80_63 > 4.0
    assert c50_125 > 1.5


@pytest.mark.parametrize(
    ("case", "order"),
    [(GUIDE_ROOM, 5), (CORRIDOR, 8)],
    ids=["0.10 s at order 5", "a corridor, 1.23 s at order 8"],
)
def test_a_response_of_a_few_orders_is_read_as_it_is_from_500_hz(
    case: Geometry, order: int
) -> None:
    """With no filter C50 and C80 stand within 1 dB, 500 Hz to 8 kHz.

    Long or short: the arrivals are told by the silence between them.
    """
    response = room.image_source_rir(*case, fs=FS, max_order=order).ir
    limits = (500.0, 8000.0)
    raw = room.room_parameters(response, FS, limits=limits)
    assert np.max(_distances(raw, response, BandBank(FS, limits, 1))) < 1.0


def test_the_high_pass_filter_spoils_a_short_response_of_a_few_orders() -> None:
    """The filter fills the silences the arrivals are told by.

    At order 5 the last arrival of the room of the guide comes at 0.10 s, and
    the 500 Hz octave, far over the 20 Hz of the filter, reads a C80 of 14.9 dB
    where the energies on each side of 80 ms give 24.2 dB.
    """
    response = room.image_source_rir(*GUIDE_ROOM, fs=FS, max_order=5).ir
    limits = (500.0, 1000.0)
    filtered = _through_the_filter(response)
    with pytest.warns(room.RoomAcousticsWarning, match="The 500 Hz band decays 16 dB"):
        read = room.room_parameters(filtered, FS, limits=limits)
    assert np.max(_distances(read, response, BandBank(FS, limits, 1))) > 9.0


def test_the_high_pass_filter_spoils_a_long_response_of_a_few_orders() -> None:
    """A long response is no sign of enough orders for the filter.

    At order 8 the last arrival of the corridor comes at 1.23 s, among those
    that run along its length alone. The filtered response reads a C80 4.4 dB
    over its energies at 500 Hz, and 3.1 dB at 1 kHz.
    """
    response = room.image_source_rir(*CORRIDOR, fs=FS, max_order=8).ir
    assert response.size > FS
    limits = (500.0, 1000.0)
    filtered = _through_the_filter(response)
    with (
        pytest.warns(room.RoomAcousticsWarning, match="The response sounds again"),
        pytest.warns(room.RoomAcousticsWarning, match="Hz band ends in a later sound"),
    ):
        read = room.room_parameters(filtered, FS, limits=limits)
    assert np.min(_distances(read, response, BandBank(FS, limits, 1))[1]) > 3.0


def test_an_image_source_response_keeps_its_decay_times() -> None:
    """The decay times of a long train are those of its decay curve.

    Integrated whole, the curve of the 7 x 5 x 3 m room of the image-source
    guide at order 60 gives the T30 it gave with a tail continued past the
    record, 1.063 s, and at order 12, whose train ends 42 dB down, no T30:
    the range keeps 10 dB clear of the tail the decay line would add past
    the end, as for a record cut during its decay.
    """
    values = {}
    for order in (12, 60):
        result = room.image_source_rir(
            (7.0, 5.0, 3.0),
            (2.0, 1.6, 1.5),
            (5.2, 3.4, 1.7),
            0.12,
            fs=FS,
            max_order=order,
        )
        values[order] = room.room_parameters(result.ir, FS, limits=None)
    assert float(values[60].t30[0]) == pytest.approx(1.063, abs=0.002)
    assert bool(values[60].t30_valid[0])
    assert np.isnan(values[12].t30[0])
    assert float(values[12].t20[0]) == pytest.approx(0.286, abs=0.002)


# ---------------------------------------------------------------------------
# The record bounds what is read from it
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("decay_filtering", FILTERINGS)
@pytest.mark.parametrize(("limits", "fraction"), BANKS, ids=BANK_IDS)
@pytest.mark.parametrize("seed", range(6))
def test_the_centre_time_lies_inside_the_record(
    seed: int, limits: tuple[float, float], fraction: int, decay_filtering: str
) -> None:
    """Ts lies between the direct sound and the last arrival, D50 in [0, 1].

    The centre time is the first moment of the energy the record holds, so
    it cannot fall after its last arrival. Trains of 2 to 8 arrivals at
    random times and amplitudes. A decay line continued past the record
    reads the pair of 0.9 at 0.5 s 1.1 s long in the 1 kHz octave, past
    its end.
    """
    rng = np.random.default_rng(seed)
    count = int(rng.integers(2, 9))
    times = FIRST + np.sort(rng.choice(round(0.6 * FS), count - 1, replace=False) + 1)
    record = np.zeros(times[-1] + 1)
    record[FIRST] = 1.0
    record[times] = rng.uniform(0.05, 0.95, times.size) * rng.choice([-1.0, 1.0])
    result = room.room_parameters(
        record, FS, limits=limits, fraction=fraction, decay_filtering=decay_filtering
    )
    held = (times[-1] - FIRST) / FS
    assert np.all(result.ts >= 0.0)
    assert np.all(result.ts <= held)
    finite = result.d50[np.isfinite(result.d50)]
    assert np.all((finite >= 0.0) & (finite <= 1.0))


def test_a_forward_filter_rings_past_a_record_integrated_whole() -> None:
    """The fallback to the whole integral keeps the forward filter's ringing.

    Three bursts of 30 ms, at 1, at 0.5 after 200 ms and at 0.25 after
    500 ms, end the record inside the last one: its last tenth is no digital
    silence, but what follows the point where the 160 Hz third is said to
    meet its noise mostly is, and the band is integrated whole. Filtered
    forward, the band rings on after the last sample; filtered with that
    ringing, the integral holds the band's whole energy. Without it, it read
    0.19 dB low. Measured: 0.000001 dB.
    """
    burst = np.random.default_rng(5).standard_normal(1440)
    burst *= np.exp(-5.0 * np.arange(burst.size) / burst.size)
    record = np.zeros(FIRST + round(0.5 * FS) + burst.size)
    for delay, amplitude in [(0.0, 1.0), (0.2, 0.5), (0.5, 0.25)]:
        start = FIRST + round(delay * FS)
        record[start : start + burst.size] += amplitude * burst
    onset = broadband_onset(record, FS)
    bank = BandBank(FS, (125.0, 200.0), 3)
    third = 1
    assert not ends_in_arrivals(record, onset)
    integration = analyse_band(
        GivenRecord(record, FS, onset), bank, third, time_reversed=False, early=False
    ).integration
    assert integration.whole
    whole = np.convolve(record, _band_impulse(bank, third))
    oracle = np.sum(whole[onset.index + bank.pad(third) :] ** 2) / FS
    assert integration.energy[0] == pytest.approx(oracle, rel=1e-6)


def test_an_integration_limit_does_not_make_a_band_one_of_silence() -> None:
    """Whether the record is silent past the noise of a band is asked with no limit.

    A decay of T = 0.6 s cut 0.2 s in, 0.25 s of zeros and a burst of 30 ms that the
    record ends in. Past the point where the 4 kHz octave meets its noise the record
    is mostly the burst. A limit of -30 dB falls 0.28 s in, inside the zeros, past
    which it is mostly silence: asked from there, the octave was integrated whole,
    burst and all, and the limit left out.
    """
    rng, held = np.random.default_rng(5), round(0.2 * FS)
    decay, burst = rng.standard_normal(held), rng.standard_normal(1440)
    decay *= np.exp(-3.0 * math.log(10.0) * np.arange(held) / FS / 0.6)
    burst *= np.exp(-5.0 * np.arange(burst.size) / burst.size)
    record = np.zeros(FIRST + held + round(0.25 * FS) + burst.size)
    record[FIRST : FIRST + held] = decay
    record[-burst.size :] = 0.02 * burst
    onset = broadband_onset(record, FS)
    bank = BandBank(FS, (125.0, 4000.0), 1)
    free, limited = (
        analyse_band(
            GivenRecord(record, FS, onset),
            bank,
            5,
            early=False,
            integration_limit=limit,
        ).integration
        for limit in (None, -30.0)
    )
    assert not free.whole
    assert not limited.whole
    assert (free.stop - onset.index) / FS == pytest.approx(0.433, abs=0.001)
    assert (limited.stop - onset.index) / FS == pytest.approx(0.276, abs=0.001)


# ---------------------------------------------------------------------------
# A record stored on integers keeps its noise
# ---------------------------------------------------------------------------


def _int16_decay(noise_dbfs: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """A decay with T = 1 s, its peak at -30 dBFS, and the same stored as int16.

    The decay runs 2 s after 100 samples of silence, under a Gaussian noise
    of ``noise_dbfs`` rms re full scale; the int16 record is that one rounded
    to steps of 1/32768.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(2 * FS) / FS
    record = np.concatenate(
        [np.zeros(100), rng.standard_normal(t.size) * np.exp(-3.0 * math.log(10.0) * t)]
    )
    record *= 10.0 ** (-30.0 / 20.0) / np.max(np.abs(record))
    record += 10.0 ** (noise_dbfs / 20.0) * rng.standard_normal(record.size)
    return record, np.round(record * 32768.0) / 32768.0


@pytest.mark.parametrize("seed", range(3))
@pytest.mark.parametrize("noise_dbfs", [-94.0, -96.0, -98.0, -100.0, -103.0])
def test_an_int16_record_keeps_a_noise_under_half_a_step(
    noise_dbfs: float, seed: int
) -> None:
    """Rounded to int16, a noise under half a step is still noise.

    A step of int16 lies at -90.3 dBFS, so a noise from -94 to -103 dBFS rms
    leaves 55 % to 97 % of the last tenth of the record at exact zero, and
    nearly every other sample there one step away. That scatter is the
    background noise of the record, not separate arrivals: it is estimated,
    subtracted and truncated at (ISO 3382-1:2009, 5.3.3) as in the record
    before rounding. Read as separate arrivals, the bands were integrated
    whole, the dynamic range was infinite and T30 was NaN, or up to 24 %
    long. Measured: T30 within 0.7 % of the record before rounding, with the
    same validity flags.
    """
    exact, stored = _int16_decay(noise_dbfs, seed)
    tail = stored[-stored.size // 10 :]
    assert np.mean(tail == 0.0) > 0.5
    before = room.room_parameters(exact, FS, limits=OCTAVES[0])
    after = room.room_parameters(stored, FS, limits=OCTAVES[0])
    assert np.all(np.isfinite(after.dynamic_range))
    np.testing.assert_array_equal(after.t30_valid, before.t30_valid)
    np.testing.assert_allclose(after.t30, before.t30, rtol=0.015)


@pytest.mark.parametrize("zero", [0.0, -0.0], ids=["positive", "negative"])
def test_a_signed_zero_is_no_step_of_the_grid(zero: float) -> None:
    """Both signed zeros are silence, not the smallest step of the grid.

    Rounding a small negative value to a grid in floating point gives -0.0,
    as rounding a noise to the int16 grid that way does to about half the
    samples it sends to zero (an int16 itself holds no negative zero). Were
    either zero read as a step, the grid would have a step of nothing and the
    noise on it would read as separate arrivals.
    """
    step = 1.0 / 32768.0
    record = np.full(400, zero)
    record[0] = 1000.0 * step
    record[100::3] = step * np.resize([1.0, -1.0, 2.0, -1.0], record[100::3].size)
    stretch = record[100:]
    assert mostly_silence(stretch)
    assert quantised_noise(record, stretch)
    assert not digital_silence(record, stretch)
