#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The range a decay time is flagged valid from (ISO 3382-1:2009, 5.3.2).

The clause asks the excitation to be "sufficient to ensure a decay curve
starting at least 35 dB above the background noise in the corresponding
frequency band", and "a level at least 45 dB above the background level" for
T30. ``decay_range`` is that level: how far the tail C of 5.3.3, Equation (3),
lies under the start of the decay curve. The flags ask the two levels of it,
and more where the product of bandwidth and decay time is low.

The levels are checked on results built by hand, where each sits exactly, and
the ranges and the errors on decaying noise whose decay time is known. The
measured responses the rule withholds a value of, or gives one back, are in
``test_rir_decay_range_*.py``.

A reverberation time is specified from a curve that follows approximately a
straight line (ISO 3382-1:2009, Clause 6), so the flags of T20 and T30 also ask
that of their line: 300 permille of non-linearity (ISO 3382-2:2008, Equation
(B.3)) at most, a level of this library. That of EDT asks it only of a value
over twice the T20 of its band: near the source a direct sound that falls bends
the first 10 dB of a curve that is a decay, and shortens it. Over three times the
T20 it is not valid, whatever its line and whatever the flag of that T20. The
measured responses that rule was set on are in ``test_rir_early_line.py``.

Two decay times of one band are also held to each other: a T20 over 1.25 times
its T30, by more than the scatter ISO 3382-1:2009, 7.1 gives a decay time, is no
reading of a sum of decays, and neither keeps its flag.
"""

from __future__ import annotations

import dataclasses
import math
import warnings
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest

from phonometry import filters, room
from phonometry.room import _decay
from phonometry.room.acoustics import _decay_range_needed, _noise_product

if TYPE_CHECKING:
    from numpy.typing import NDArray

FS = 16000

#: ISO 3382-1:2009, 5.3.2.
_LEVEL_T20_DB = 35.0
_LEVEL_T30_DB = 45.0

#: Bandwidth of the 100 Hz one-third octave (7.1: 0.23 f), in Hz, and a band
#: too wide for its product with a 1 s decay to ask for more range.
_NARROW = 23.0
_WIDE = 2000.0


def _result(**fields: object) -> room.RoomAcousticsResult:
    """A one-band result of decay times of 1 s, 90 dB over its noise peak."""
    values: dict[str, object] = {
        "frequencies": np.array([1000.0]),
        "edt": np.array([1.0]),
        "t20": np.array([1.0]),
        "t30": np.array([1.0]),
        "c50": np.array([0.0]),
        "c80": np.array([0.0]),
        "d50": np.array([0.5]),
        "ts": np.array([0.07]),
        "dynamic_range": np.array([90.0]),
        "curvature": np.array([0.0]),
        "bandwidth": np.array([_WIDE]),
        "early_decay_span": np.array([1.0 / 6.0]),
    }
    values.update(fields)
    return room.RoomAcousticsResult(**values)  # type: ignore[arg-type]


def _time(evaluation_range: tuple[float, float], **fields: object) -> bool:
    """The flag of a one-band :class:`DecayTimeResult` of a 1 s decay."""
    values: dict[str, object] = {
        "frequencies": np.array([100.0]),
        "times": np.array([1.0]),
        "evaluation_range": evaluation_range,
        "dynamic_range": np.array([90.0]),
        "truncation_level": np.array([-60.0]),
        "bandwidth": np.array([_NARROW]),
        "nonlinearity": np.array([0.0]),
    }
    values.update(fields)
    return bool(room.DecayTimeResult(**values).valid[0])  # type: ignore[arg-type]


def _decaying_noise(
    t60: float, seconds: float, seed: int, *, pre_s: float = 0.1
) -> NDArray[np.float64]:
    """Gaussian noise that decays 60 dB in ``t60``, after a silent lead."""
    rng = np.random.default_rng(seed)
    n = round(seconds * FS)
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS / t60)
    return np.concatenate([np.zeros(round(pre_s * FS)), decay])


def _quiet(x: NDArray[np.float64], **kwargs: Any) -> room.RoomAcousticsResult:
    """:func:`room_parameters` of a record whose short range it may speak of."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = room.room_parameters(x, FS, **kwargs)
    assert all(issubclass(w.category, room.RoomAcousticsWarning) for w in caught)
    return result


def _range(result: room.RoomAcousticsResult, name: str) -> NDArray[np.float64]:
    values = result.early_decay_range if name == "edt" else result.decay_range
    assert values is not None
    return values


# --------------------------------------------------------------------------
# The levels
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("name", "level"),
    [("edt", _LEVEL_T20_DB), ("t20", _LEVEL_T20_DB), ("t30", _LEVEL_T30_DB)],
)
def test_the_flags_turn_at_the_levels_of_5_3_2(name: str, level: float) -> None:
    """In a wide band each flag asks the level the clause prints, and no more."""
    field = "early_decay_range" if name == "edt" else "decay_range"
    for value, valid in ((level - 0.01, False), (level, True)):
        result = _result(**{field: np.array([value])})
        assert bool(getattr(result, f"{name}_valid")[0]) is valid


@pytest.mark.parametrize(
    ("name", "needed"), [("edt", 37.16), ("t20", 45.36), ("t30", 51.38)]
)
def test_a_band_of_low_product_is_asked_for_more(name: str, needed: float) -> None:
    """B T = 23: 10 lg(P / 23) over 20 dB, 35 dB and 45 dB."""
    field = "early_decay_range" if name == "edt" else "decay_range"
    for value, valid in ((needed - 0.01, False), (needed + 0.01, True)):
        result = _result(
            frequencies=np.array([100.0]),
            bandwidth=np.array([_NARROW]),
            **{field: np.array([value])},
        )
        assert bool(getattr(result, f"{name}_valid")[0]) is valid


@pytest.mark.parametrize(
    ("evaluation_range", "bandwidth", "needed"),
    [
        ((-5.0, -25.0), 23.0, 45.36),
        ((-5.0, -35.0), 23.0, 51.38),
        ((0.0, -10.0), 23.0, 37.16),
        ((-5.0, -15.0), 50.0, 38.79),
        ((-5.0, -20.0), 50.0, 39.81),
        ((0.0, -15.0), 23.0, 38.19),
        # No margin from a product of 250, 100 and 38 up.
        ((-5.0, -25.0), 250.0, 35.0),
        ((-5.0, -35.0), 100.0, 45.0),
        ((0.0, -10.0), 38.0, 35.0),
    ],
)
def test_decay_time_asks_the_same_of_any_range(
    evaluation_range: tuple[float, float], bandwidth: float, needed: float
) -> None:
    """10 dB under the lower level, 35 dB at least, and the margin of the product."""
    band = {"bandwidth": np.array([bandwidth])}
    assert not _time(evaluation_range, decay_range=np.array([needed - 0.01]), **band)
    assert _time(evaluation_range, decay_range=np.array([needed + 0.01]), **band)


def test_a_broadband_response_is_asked_for_no_margin() -> None:
    """With an infinite bandwidth, or none given, the level is the clause's."""
    for bandwidth in (np.array([np.inf]), None):
        needed = _decay_range_needed((-5.0, -25.0), bandwidth, np.array([0.05]))
        assert needed.tolist() == [_LEVEL_T20_DB]


def test_the_products_are_those_of_t20_and_t30_and_a_power_law_between() -> None:
    """250 and 100, and the span to the power that joins them.

    ISO 3382-2:2008, Equation (A.4), gives a decay time the variance
    ``G^2 (1 + H/n)/(N B T)``, with n = 10 for an integrated impulse response
    (A.3) and G and H from Table A.1. Its ratio between T20 and T30 is 2.64,
    against the 2.5 of the measured products, and between 10 dB and 30 dB it
    is 11.7, against 12.0.
    """
    assert _noise_product(30.0) == pytest.approx(100.0, rel=1e-12)
    assert _noise_product(20.0) == pytest.approx(250.0, rel=1e-12)
    assert _noise_product(15.0) == pytest.approx(479.0, rel=1e-3)
    assert _noise_product(10.0) == pytest.approx(1197.0, rel=1e-3)
    variance = {
        span: g**2 * (1.0 + h / 10.0)
        for span, (g, h) in {
            10: (1.75, 3.32),
            20: (0.88, 1.90),
            30: (0.55, 1.52),
        }.items()
    }
    assert variance[20] / variance[30] == pytest.approx(2.64, abs=0.01)
    assert variance[10] / variance[30] == pytest.approx(11.7, abs=0.1)


def test_a_band_with_no_decay_range_is_judged_on_its_dynamic_range() -> None:
    """NaN in the band, or no field at all: 35 dB, 46 dB and 54 dB of peak."""
    none = np.array([np.nan])
    for name, level in (("edt", 35.0), ("t20", 46.0), ("t30", 54.0)):
        for ranges in ({}, {"decay_range": none, "early_decay_range": none}):
            for value, valid in ((level - 0.1, False), (level, True)):
                result = _result(dynamic_range=np.array([value]), **ranges)
                assert bool(getattr(result, f"{name}_valid")[0]) is valid
    for evaluation_range, level in (((-5.0, -15.0), 36.0), ((0.0, -15.0), 40.0)):
        for value, valid in ((level - 0.1, False), (level, True)):
            peak = {"dynamic_range": np.array([value]), "decay_range": none}
            assert _time(evaluation_range, **peak) is valid


def test_each_band_is_judged_on_the_range_it_has() -> None:
    """A band with a decay range beside one without: neither reads the other's."""
    two = {
        name: np.repeat(getattr(_result(), name), 2)
        for name in ("edt", "t20", "t30", "c50", "c80", "d50", "ts", "curvature")
    }
    result = _result(
        **two,
        frequencies=np.array([1000.0, 2000.0]),
        bandwidth=np.full(2, _WIDE),
        early_decay_span=np.full(2, 1.0 / 6.0),
        dynamic_range=np.array([60.0, 60.0]),
        decay_range=np.array([40.0, np.nan]),
    )
    assert result.t20_valid.tolist() == [True, True]
    assert result.t30_valid.tolist() == [False, True]


# --------------------------------------------------------------------------
# What the range is
# --------------------------------------------------------------------------
def test_the_range_is_the_level_of_the_steady_state_over_the_noise() -> None:
    """An exponential of 1 s over noise: 10 lg(E k / N), whatever its peak.

    ``E`` is the energy of the decay, ``k = 6 ln 10 / T`` its rate and ``N``
    the noise power: a source that raised the band to a steady state of power
    ``E k`` would, when stopped, decay as this curve does, so the level is
    the one 5.3.2 asks for. A direct sound ten times as high as the start of
    the decay lifts ``dynamic_range`` by 20 dB and the range by what its
    energy adds, 0.03 dB.
    """
    t = np.arange(3 * FS) / FS
    decay = 10.0 ** (-3.0 * t)
    noise = np.random.default_rng(5).standard_normal(t.size + 800)
    sigma = 1e-2
    rate = 6.0 * math.log(10.0)
    expected = 10.0 * math.log10(1.0 / sigma**2)
    ranges, peaks = [], []
    for direct in (1.0, 10.0):
        x = np.concatenate([np.zeros(800), decay])
        x[800] *= direct
        result = _quiet(x + sigma * noise, limits=None)
        energy = float(np.sum(x**2)) / FS
        level = 10.0 * math.log10(energy * rate / sigma**2)
        assert _range(result, "t20")[0] == pytest.approx(level, abs=0.35)
        assert _range(result, "edt")[0] == pytest.approx(level, abs=0.35)
        ranges.append(float(_range(result, "t20")[0]))
        peaks.append(float(result.dynamic_range[0]))
    assert ranges[0] == pytest.approx(expected, abs=0.35)
    assert ranges[1] - ranges[0] == pytest.approx(
        10.0 * math.log10(1.0 + 99.0 * rate / FS), abs=0.1
    )
    assert peaks[1] - peaks[0] == pytest.approx(20.0, abs=0.5)


def test_the_range_is_that_of_the_tail_the_curve_was_compensated_with() -> None:
    """The level of C alone, on each of the two curves of the band."""
    x = _decaying_noise(1.0, 2.0, 3)
    x = x + 1e-2 * np.random.default_rng(4).standard_normal(x.size)
    result = _quiet(x)
    assert result.truncation_level is not None
    np.testing.assert_allclose(
        _range(result, "t20"), -result.truncation_level, atol=0.1
    )
    for evaluation_range, name in (((-5.0, -25.0), "t20"), ((0.0, -10.0), "edt")):
        single = room.decay_time(x, FS, evaluation_range=evaluation_range)
        assert single.decay_range is not None
        assert single.decay_range_is_lower_bound is not None
        np.testing.assert_array_equal(single.decay_range, _range(result, name))
        np.testing.assert_array_equal(single.valid, getattr(result, f"{name}_valid"))
        assert not np.any(single.decay_range_is_lower_bound)


def test_an_integration_that_adds_no_tail_has_no_decay_range() -> None:
    """Stopped at an integration limit, the curve carries no C to measure."""
    x = _decaying_noise(1.0, 3.0, 8)
    limited = room.decay_time(
        x, FS, evaluation_range=(-5.0, -20.0), integration_limit=-30.0
    )
    assert limited.decay_range is not None
    assert np.all(np.isnan(limited.decay_range))
    assert not np.any(limited.decay_range_is_lower_bound)


def test_a_decay_faded_out_before_its_noise_has_no_decay_range() -> None:
    """The level of the decay a record lacks after it stops is no noise.

    The decay times keep clear of it, so ``truncation_level`` names it, but
    the curve carries no tail C and the record says nothing of its noise.
    """
    x = _decaying_noise(0.5, 0.3, 3)
    x[-FS // 10 :] *= np.linspace(1.0, 0.0, FS // 10)
    result = _quiet(x, limits=(500.0, 1000.0))
    assert result.truncation_level is not None
    assert np.all(np.isfinite(result.truncation_level))
    assert np.all(np.isnan(_range(result, "t20")))
    assert not np.any(result.decay_range_is_lower_bound)


def test_a_decay_recorded_whole_has_no_decay_range() -> None:
    """Arrivals with silence between them say no noise lies under the decay.

    The response of an image-source model: 2 % of its samples hold an
    arrival and the rest nothing, so each band is integrated whole. The level
    its early curve is kept clear of, that of the last arrival it holds, some
    87 dB under its start, is no noise: the flags read the dynamic range,
    which has no bound.
    """
    rng = np.random.default_rng(1)
    decay = 10.0 ** (-3.0 * np.arange(FS) / FS / 0.8)
    arrivals = np.where(rng.random(FS) < 0.02, decay, 0.0)
    arrivals[0] = 1.0
    whole = np.concatenate([np.zeros(FS // 20), arrivals])
    result = _quiet(whole, limits=(500.0, 2000.0))
    for name in ("edt", "t20"):
        assert np.all(np.isnan(_range(result, name))), name
    assert np.all(np.isposinf(result.dynamic_range))
    assert not np.any(result.decay_range_is_lower_bound)
    assert np.all(result.edt_valid)
    assert np.all(result.t20_valid)


def test_a_record_that_sounds_again_has_no_decay_range() -> None:
    """The tail of a record that holds no single decay is not its noise.

    A decay of 0.3 s over a background 80 dB down, and 0.7 s later a burst
    20 dB under it: the decay times are kept clear of the burst and judged on
    the dynamic range.
    """
    x = _decaying_noise(0.3, 1.5, 21)
    burst = _decaying_noise(0.05, 0.3, 22, pre_s=0.8)
    x[: burst.size] += 0.1 * burst
    x += 1e-4 * np.random.default_rng(23).standard_normal(x.size)
    with pytest.warns(room.RoomAcousticsWarning, match="sounds again"):
        result = room.room_parameters(x, FS, limits=None)
    assert np.isnan(_range(result, "t20")[0])
    assert np.isnan(_range(result, "edt")[0])
    assert result.decay_range_is_lower_bound is not None
    assert not result.decay_range_is_lower_bound[0]
    assert bool(result.edt_valid[0])


def test_a_band_read_without_a_tail_for_its_ratios_keeps_its_range() -> None:
    """Under 15 dB of early range C, D and Ts take no tail; the range still says so.

    The tail under 15 dB is read by both rules on the same curve: a 1 s decay
    cut 0.3 s after its direct sound decays 8 dB in the 1 kHz octave, and
    ``early_decay_range`` is that of the curve the early decay time keeps,
    tail included, not of the ratios, which take none. The advisory names the
    tail and the field the highest noise the record allows, which stand within
    0.5 dB in so short a decay.
    """
    x = _decaying_noise(1.0, 0.3, 2)
    limits = (900.0, 1100.0)
    with pytest.warns(room.RoomAcousticsWarning, match="no tail is added") as caught:
        result = room.room_parameters(x, FS, limits=limits)
    early = float(_range(result, "edt")[0])
    assert 0.0 < early < _decay._TAIL_READ_BELOW_DB
    assert any(f"decays {early:.0f} dB before" in str(w.message) for w in caught)
    assert result.decay_range_is_lower_bound is not None
    assert bool(result.decay_range_is_lower_bound[0])
    assert not result.edt_valid[0]
    longer = _quiet(_decaying_noise(1.0, 0.36, 2), limits=limits)
    assert float(_range(longer, "edt")[0]) > _decay._TAIL_READ_BELOW_DB


# --------------------------------------------------------------------------
# A record that ends before its noise
# --------------------------------------------------------------------------
def test_a_decay_cut_with_no_noise_reads_a_range_of_at_least_what_it_holds() -> None:
    """A noise-free 1.5 s decay cut 1.2 s after its direct sound (48 dB down).

    The record never meets a background: what it shows of one is that it is no
    higher than the mean of its last tenth, 44 dB to 47 dB under the start of
    the curve, and ``decay_range_is_lower_bound`` says the range is that at
    least. Eight seeds in five octaves: 35 of the 40 T30 can be read, within
    0.4 % of those of the whole decay, and 25 are flagged valid, where a peak
    of 54 dB over the same tenth flagged 13. Every T20 is valid.
    """
    limits = (125.0, 2000.0)
    read = valid = by_peak = 0
    for seed in range(30, 38):
        whole = _decaying_noise(1.5, 3.75, seed)
        full = _quiet(whole, limits=limits)
        cut = _quiet(whole[: round((0.1 + 0.8 * 1.5) * FS)], limits=limits)
        assert cut.decay_range_is_lower_bound is not None
        assert np.all(cut.decay_range_is_lower_bound)
        assert np.all(cut.t20_valid)
        finite = np.isfinite(cut.t30)
        np.testing.assert_allclose(cut.t30[finite], full.t30[finite], rtol=4e-3)
        read += int(np.count_nonzero(finite))
        valid += int(np.count_nonzero(cut.t30_valid))
        old = dataclasses.replace(cut, decay_range=None)
        by_peak += int(np.count_nonzero(old.t30_valid))
    assert (read, valid, by_peak) == (35, 25, 13)


def test_an_early_decay_time_of_a_record_cut_short_of_35_db_is_not_flagged() -> None:
    """A noise-free 1 s decay cut 28.2 dB down reads its EDT, and no flag.

    The peak stands 36.5 dB over the last tenth of the record, which was
    enough. The decay curve starts at least 28.2 dB over whatever background
    the room had, and the record cannot show the 35 dB of 5.3.2. The value,
    0.2 % from that of the whole decay, is returned all the same.
    """
    whole = _decaying_noise(1.0, 2.5, 12)
    limits = (900.0, 1100.0)
    full = _quiet(whole, limits=limits)
    cut = _quiet(whole[: round(0.6 * FS)], limits=limits)
    assert cut.dynamic_range[0] > 35.0
    assert _range(cut, "edt")[0] == pytest.approx(28.2, abs=0.1)
    assert cut.decay_range_is_lower_bound is not None
    assert bool(cut.decay_range_is_lower_bound[0])
    assert cut.edt[0] == pytest.approx(full.edt[0], rel=0.01)
    assert not cut.edt_valid[0]


def test_a_record_that_ends_just_past_its_noise_shows_no_range_it_lacks() -> None:
    """The bound is not over the range the same signal shows recorded longer.

    A 1 s decay over a noise 30 dB down, in the 80 Hz one-third octave,
    recorded for 0.65 s and for 3 s. The band meets its noise 0.5 s after the
    direct sound, inside the samples the short record leaves out for the
    filter, so its line does not reach the noise and is carried on under it: a
    tail continued to the end of the record lies 60.5 dB under the start of the
    early curve, a range the long record says is 31.9 dB. The range the short
    one can answer for is that of all it holds over its last tenth.
    """
    rng = np.random.default_rng([6, 30, 10])
    n = 3 * FS
    decay = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / FS)
    x = np.concatenate([np.zeros(FS // 10), decay])
    x += 10.0 ** (-30.0 / 20.0) * rng.standard_normal(x.size)
    band = {"limits": (78.0, 81.0), "fraction": 3}
    short = _quiet(x[: round(0.75 * FS)], **band)
    longer = _quiet(x, **band)
    assert short.decay_range_is_lower_bound is not None
    assert longer.decay_range_is_lower_bound is not None
    assert bool(short.decay_range_is_lower_bound[0])
    assert not longer.decay_range_is_lower_bound[0]
    for name in ("edt", "t20"):
        held, true = (float(_range(r, name)[0]) for r in (short, longer))
        assert held <= true + 0.5, name
        assert held == pytest.approx(true, abs=3.0), name
    assert np.isfinite(short.edt[0])
    assert not short.edt_valid[0]
    single = room.decay_time(
        x[: round(0.75 * FS)], FS, evaluation_range=(-5.0, -25.0), **band
    )
    assert single.decay_range is not None
    np.testing.assert_array_equal(single.decay_range, _range(short, "t20"))


def test_the_bound_of_a_short_record_holds_in_one_third_octaves() -> None:
    """Eleven bands of a decay recorded 0.15 s past where it meets its noise.

    T = 1 s, noise 35 dB down, eight seeds. Where the short record does not
    show the band its noise and the long one does, the range of the short one
    is over that of the long one by no more than the mean of so short a last
    tenth scatters: 2.2 dB under it in the median and 2.8 dB over it at worst in
    these eight draws, on both curves. Twenty other draws of the same decay read
    4.6 dB over it at worst here and 9.1 dB with 0.30 s in place of 0.15 s
    (``test_the_bound_of_a_record_that_ends_past_its_noise_is_an_estimate``
    holds such a case). The tail of the line, continued to the end of the
    record, said up to 18.9 dB more on the early curve.
    """
    over: dict[str, list[float]] = {"edt": [], "t20": []}
    window = {"limits": (100.0, 1000.0), "fraction": 3, "onset_time_s": 0.1}
    for seed in range(8):
        x = _decaying_noise(1.0, 3.0, seed)
        noise = np.random.default_rng(500 + seed).standard_normal(x.size)
        x += 10.0 ** (-35.0 / 20.0) * noise
        longer = _quiet(x, **window)
        short = _quiet(x[: round((0.1 + 35.0 / 60.0 + 0.15) * FS)], **window)
        assert short.decay_range_is_lower_bound is not None
        assert longer.decay_range_is_lower_bound is not None
        bounded = short.decay_range_is_lower_bound & ~longer.decay_range_is_lower_bound
        for name, values in over.items():
            values.extend((_range(short, name) - _range(longer, name))[bounded])
    for values in over.values():
        assert len(values) >= 20
        assert float(np.median(values)) < 0.0
        assert max(values) < 3.5


@pytest.mark.parametrize("past_s", [0.15, 0.30])
def test_the_bound_of_a_record_that_ends_past_its_noise_is_an_estimate(
    past_s: float,
) -> None:
    """A declared limit: past the meeting the range given can stand over the true one.

    T = 0.5 s, noise 45 dB down, twenty draws, one-third octaves from 100 Hz to
    1 kHz, the record ended 0.15 s and 0.30 s past where the decay meets the
    noise, 18 dB and 36 dB of that decay. The mean of the last tenth is then an
    estimate of the noise from few values, and a band is still read as a bound
    only where it came out low. 0.15 s past, 67 bands are, 2.1 dB under the 3 s
    record in the median, four of them over it by more than 3 dB and one by
    8.6 dB; 0.30 s past, 12 are, 2.8 dB over it in the median, five by more than
    3 dB and one by 10.7 dB. The T20 flagged in those bands, 18 and 6, are within
    4.7 % of those of the decay without noise, with a non-linearity of 127
    permille at most. Whoever makes the bound safe changes this test and the
    texts that state it: the docstring of ``RoomAcousticsResult``, the room
    acoustics guide and the changelog.
    """
    window = {"limits": (100.0, 1000.0), "fraction": 3, "onset_time_s": 0.1}
    end = round((0.1 + 45.0 / 60.0 * 0.5 + past_s) * FS)
    over: list[float] = []
    errors: list[float] = []
    for draw in range(20):
        clean = _decaying_noise(0.5, 3.0, 31 * draw + 5)
        noise = np.random.default_rng(500 + draw).standard_normal(clean.size)
        x = clean + 10.0 ** (-45.0 / 20.0) * noise
        short, longer, quiet = (_quiet(y, **window) for y in (x[:end], x, clean))
        assert short.decay_range_is_lower_bound is not None
        assert longer.decay_range_is_lower_bound is not None
        bounded = (
            short.decay_range_is_lower_bound
            & ~longer.decay_range_is_lower_bound
            & np.isfinite(_range(short, "t20"))
        )
        over.extend((_range(short, "t20") - _range(longer, "t20"))[bounded])
        valid = bounded & short.t20_valid
        errors.extend(100.0 * np.abs(short.t20 / quiet.t20 - 1.0)[valid])
    assert len(errors) >= 4
    assert max(errors) < 6.0
    if past_s < 0.2:
        assert len(over) >= 40
        assert float(np.median(over)) < 0.0
        assert max(over) > 5.0
    else:
        assert 4 <= len(over) < 40
        assert float(np.median(over)) > 0.0
        assert max(over) > 8.0


@pytest.mark.parametrize(
    ("limits", "fraction", "resolved_at_least", "off", "worst"),
    [
        ((990.0, 1010.0), 1, 30, (0, 0), 4.0),
        ((240.0, 260.0), 1, 30, (0, 0), 5.0),
        ((99.0, 101.0), 3, 20, (3, 12), 20.0),
    ],
)
def test_an_early_decay_time_short_of_range_alone_is_right_in_a_wide_band(
    limits: tuple[float, float],
    fraction: int,
    resolved_at_least: int,
    off: tuple[int, int],
    worst: float,
) -> None:
    """Thirty draws 3 dB under the 35 dB of 5.3.2, against the same without noise.

    None is flagged. The 35 dB are the level of the standard for the curve the
    EDT is read from, and not where the EDT turns wrong: short of that range
    alone it is right in a wide band and one draw in four off in a narrow one.
    In the 1 kHz and 250 Hz octaves, whose product of bandwidth and EDT is 587 to
    825 and 150 to 237, every draw is within 5 %, 2.0 % and 3.7 % at worst, with
    29.0 dB to 33.8 dB of range. In the 100 Hz one-third octave, a product of 16
    to 44, seven of the 26 draws whose first 10 dB the band filter can follow are
    further off, 12.9 % at worst. It cannot follow the other four, in the record
    without noise either.
    """
    window = {"limits": limits, "fraction": fraction, "onset_time_s": 0.1}
    errors = []
    for draw in range(30):
        clean = _decaying_noise(1.0, 3.0, 77 * draw + 3)
        noise = np.random.default_rng(1000 + draw).standard_normal(clean.size)
        gain = 1e-3 * float(np.max(np.abs(clean)))
        for _ in range(2):
            held = float(_range(_quiet(clean + gain * noise, **window), "edt")[0])
            gain *= 10.0 ** ((held - 32.0 - 0.05) / 20.0)
        noisy = _quiet(clean + gain * noise, **window)
        assert not noisy.edt_valid[0]
        assert noisy.bandwidth is not None
        assert noisy.early_decay_span is not None
        if noisy.bandwidth[0] * 6.0 * noisy.early_decay_span[0] > 16.0:
            assert 28.0 < _range(noisy, "edt")[0] < 34.5
            quiet = _quiet(clean, **window)
            errors.append(100.0 * abs(float(noisy.edt[0] / quiet.edt[0]) - 1.0))
    assert len(errors) >= resolved_at_least
    assert off[0] <= sum(error > 5.0 for error in errors) <= off[1]
    assert max(errors) < worst


def test_a_band_read_to_a_stop_short_of_its_record_keeps_its_last_tenth() -> None:
    """What the band holds before its stop bounds its noise, whatever its line.

    A band read to where a recording stops holding it has its line drawn down
    to that stop with no noise to keep clear of. The most its background can
    be is still what it holds over the last tenth before the stop, as in the
    same band read as a record that ends there.
    """
    n = round(0.6 * FS)
    squared = 10.0 ** (-6.0 * np.arange(n) / FS)
    span = _decay.BandSpan(
        start=0, record_start=0, record_stop=n, guard=0, smooth=160, origin=0
    )
    mean = float(np.mean(squared[-(n // 10) :]))
    rate = 6.0 * math.log(10.0)
    for unmet in (False, True):
        integral = _decay.integrate(_decay.SquaredBand(squared, FS, span), unmet=unmet)
        assert not integral.seen
        assert integral.last_tenth == pytest.approx(mean, rel=1e-9)
        assert integral.noise == pytest.approx(0.0 if unmet else mean, abs=1e-9)
        # Over the noise read of it, whatever noise its line is drawn with.
        assert integral.dynamic_range == pytest.approx(-10.0 * math.log10(mean))
        assert integral.background_tail == pytest.approx(mean / rate, rel=1e-3)
        assert integral.background_tail > 1.3 * integral.tail_energy


def test_a_band_that_meets_its_noise_keeps_the_tail_of_that_noise() -> None:
    """Only a band that does not show its noise is held to its last tenth."""
    n = round(1.2 * FS)
    rate = 6.0 * math.log(10.0)
    squared = np.exp(-rate * np.arange(n) / FS) + 1e-4
    span = _decay.BandSpan(
        start=0, record_start=0, record_stop=n, guard=0, smooth=160, origin=0
    )
    integral = _decay.integrate(_decay.SquaredBand(squared, FS, span))
    assert integral.seen
    assert integral.background_tail == integral.tail_energy


# --------------------------------------------------------------------------
# What a flagged value carries
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("limits", "fraction", "name", "level", "spread"),
    [
        ((990.0, 1010.0), 1, "t20", 35.0, 2.5),
        ((990.0, 1010.0), 1, "t30", 45.0, 2.5),
        ((990.0, 1010.0), 1, "edt", 35.0, 2.5),
        ((99.0, 101.0), 3, "t20", 45.4, 5.0),
        ((99.0, 101.0), 3, "t30", 51.4, 5.0),
        ((99.0, 101.0), 3, "edt", 37.2, 5.0),
    ],
)
def test_noise_at_the_level_asked_moves_a_value_within_the_accuracy(
    limits: tuple[float, float],
    fraction: int,
    name: str,
    level: float,
    spread: float,
) -> None:
    """Thirty draws at the decay range the flag asks for, those it accepts.

    Decaying noise of T = 1 s with stationary noise added, scaled so that the
    range of each draw is the level asked, against the same draw without
    noise: what is left is what the truncation, the tail and the noise
    subtraction leave. The limits are those of ISO 3382-2:2008, 4.3.4 for the
    precision method, 2.5 % in octaves and 5 % in one-third octaves. Measured
    standard deviations, T20, T30 and EDT: 1.2 %, 0.8 % and 0.6 % in the
    1 kHz octave, 3.6 %, 2.3 % and 3.1 % in the 100 Hz one-third octave,
    where one T20 of the thirty is 15 % off.
    """
    errors = []
    for draw in range(30):
        clean = _decaying_noise(1.0, 3.0, 77 * draw + 3)
        noise = np.random.default_rng(1000 + draw).standard_normal(clean.size)

        window = {"limits": limits, "fraction": fraction, "onset_time_s": 0.1}
        gain = 1e-3 * float(np.max(np.abs(clean)))
        for _ in range(2):
            held = float(_range(_quiet(clean + gain * noise, **window), name)[0])
            gain *= 10.0 ** ((held - level - 0.05) / 20.0)
        noisy = _quiet(clean + gain * noise, **window)
        if getattr(noisy, f"{name}_valid")[0]:
            quiet = _quiet(clean, **window)
            ratio = float(getattr(noisy, name)[0] / getattr(quiet, name)[0])
            errors.append(100.0 * (ratio - 1.0))
    assert len(errors) >= 12
    assert abs(float(np.mean(errors))) < 1.5
    assert float(np.std(errors)) < spread


# --------------------------------------------------------------------------
# The straight line
# --------------------------------------------------------------------------
def _over_a_background_that_fades(fs: int = 48000) -> NDArray[np.float64]:
    """T = 0.5 s over a background that falls 12 dB before the record ends.

    The background stands 50 dB under the mean power of the first 50 ms for 3 s
    of the 4 s of the record, falls steadily for 0.6 s and stands 62 dB under it
    after that: one that fell at once would end the bands where it falls.
    """
    rng = np.random.default_rng(2)
    n = 4 * fs
    fall = rng.standard_normal(n) * 10.0 ** (-3.0 * np.arange(n) / fs / 0.5)
    fall /= math.sqrt(float(np.mean(fall[: fs // 20] ** 2)))
    level = 10.0 ** (np.interp(np.arange(n) / fs, [3.0, 3.6], [-50.0, -62.0]) / 20.0)
    return np.concatenate((np.zeros(fs // 10), fall + level * rng.standard_normal(n)))


def _two_slopes(fs: int = 48000) -> NDArray[np.float64]:
    """T = 0.8 s and, from 20 dB down, T = 8 s, over a background 80 dB down."""
    rng = np.random.default_rng(3)
    n = 16 * fs
    t = np.arange(n) / fs
    rate = 6.0 * math.log(10.0)
    power = np.exp(-rate * t / 0.8) + 0.01 * (0.8 / 8.0) * np.exp(-rate * t / 8.0)
    x = rng.standard_normal(n) * np.sqrt(power)
    x /= math.sqrt(float(np.mean(x[: fs // 20] ** 2)))
    return np.concatenate((np.zeros(fs // 10), x + 1e-4 * rng.standard_normal(n)))


@pytest.mark.parametrize("filtering", ["time_reversed", "forward"])
def test_a_background_read_as_a_second_decay_is_not_flagged_valid(
    filtering: room.DecayFiltering,
) -> None:
    """T30 of 3 s to 9 s in a room of 0.5 s, in the six octaves.

    The range of each band suffices and each resolves its value: what tells it
    is that no line stands for the curve. The value is kept, no warning is
    given for it, and T20, which ends over the background, keeps its flag.
    """
    x = _over_a_background_that_fades()
    result = room.room_parameters(x, 48000, decay_filtering=filtering)
    assert result.nonlinearity_t30 is not None
    assert np.all((result.t30 > 2.9) & (result.t30 < 9.0))
    assert np.all((result.nonlinearity_t30 > 430) & (result.nonlinearity_t30 < 575))
    assert not np.any(result.t30_valid)
    alone = dataclasses.replace(result, nonlinearity_t20=None, nonlinearity_t30=None)
    assert np.all(alone.t30_valid)
    np.testing.assert_array_equal(result.t20_valid, alone.t20_valid)
    np.testing.assert_array_equal(result.edt_valid, alone.edt_valid)

    found = room.decay_time(
        x, 48000, evaluation_range=(-5.0, -35.0), decay_filtering=filtering
    )
    np.testing.assert_array_equal(found.times, result.t30)
    assert not np.any(found.valid)


@pytest.mark.parametrize("filtering", ["time_reversed", "forward"])
def test_a_second_slope_ten_times_longer_keeps_the_flag(
    filtering: room.DecayFiltering,
) -> None:
    """T30 of 5.35 s to 6.05 s, its line far from the curve and flagged valid.

    The non-linearity of 100 to 190 permille says what the value is of; the flag
    is for a curve that is no decay the line could stand for.
    """
    result = room.room_parameters(_two_slopes(), 48000, decay_filtering=filtering)
    assert result.nonlinearity_t30 is not None
    assert np.all((result.nonlinearity_t30 > 95) & (result.nonlinearity_t30 < 195))
    assert np.all((result.t30 > 5.3) & (result.t30 < 6.1))
    assert np.all(result.t30_valid)


@pytest.mark.parametrize(
    ("nonlinearity", "valid"),
    [(None, True), (0.0, True), (300.0, True), (300.1, False), (math.nan, True)],
)
def test_the_line_of_t20_and_t30_leaves_300_permille_at_most(
    nonlinearity: float | None, *, valid: bool
) -> None:
    """At the level the time is valid, and so is one whose fit gives none."""
    given = None if nonlinearity is None else np.array([nonlinearity])
    held = {"decay_range": np.array([60.0]), "early_decay_range": np.array([60.0])}
    result = _result(nonlinearity_t20=given, nonlinearity_t30=np.array([0.0]), **held)
    assert [bool(result.t20_valid[0]), bool(result.t30_valid[0])] == [valid, True]
    result = _result(nonlinearity_t20=np.array([0.0]), nonlinearity_t30=given, **held)
    assert [bool(result.t20_valid[0]), bool(result.t30_valid[0])] == [True, valid]
    assert bool(result.edt_valid[0])


@pytest.mark.parametrize(
    ("evaluation_range", "asked"),
    [
        ((-5.0, -25.0), True),
        ((-5.0, -35.0), True),
        ((-5.0, -20.0), False),
        ((0.0, -10.0), False),
    ],
)
def test_only_the_ranges_of_t20_and_t30_are_asked_for_a_line(
    evaluation_range: tuple[float, float], *, asked: bool
) -> None:
    far = _time(
        evaluation_range,
        nonlinearity=np.array([500.0]),
        decay_range=np.array([70.0]),
        bandwidth=np.array([_WIDE]),
    )
    assert far is not asked


# --------------------------------------------------------------------------
# The straight line of an early decay time, beside T20
# --------------------------------------------------------------------------
def _reverberation(t60: float, fs: int = 48000) -> NDArray[np.float64]:
    """Gaussian noise that decays 60 dB in ``t60``, of unit energy."""
    n = round(1.5 * t60 * fs)
    fall = np.random.default_rng(3).standard_normal(n)
    fall *= 10.0 ** (-3.0 * np.arange(n) / fs / t60)
    return fall / math.sqrt(float(np.sum(fall**2)))


def _under_a_direct_sound(
    later: NDArray[np.float64], direct_db: float, fs: int = 48000
) -> NDArray[np.float64]:
    """``later``, 0.1 s of lead before it, under a direct sound of one sample.

    ``direct_db`` is the energy of the direct sound over that of the rest, and a
    background 120 dB under the rest runs through the record.
    """
    x = np.concatenate((np.zeros(fs // 10), later))
    x[fs // 10] = 10.0 ** (direct_db / 20.0)
    return x + 1e-6 * np.random.default_rng(4).standard_normal(x.size)


def _shelf_and_step(direct_db: float, fs: int = 48000) -> NDArray[np.float64]:
    """T = 2 s, 85 % of whose energy comes 0.3 s after the direct sound.

    The 15 % before it starts 3 ms after the direct sound. The curve drops from
    the direct sound to a shelf and stays there until the rest arrives.
    """
    fall = _reverberation(2.0, fs)
    later = np.zeros(fall.size)
    later[144:] = math.sqrt(0.15) * fall[:-144]
    step = round(0.3 * fs)
    later[step:] += math.sqrt(0.85) * fall[: fall.size - step]
    return _under_a_direct_sound(later, direct_db, fs)


def _near_the_source(direct_db: float, fs: int = 48000) -> NDArray[np.float64]:
    """T = 1 s, its reverberation 3 ms after a direct sound that much over it."""
    fall = _reverberation(1.0, fs)
    later = np.concatenate((np.zeros(144), fall[:-144]))
    return _under_a_direct_sound(later, direct_db, fs)


@pytest.mark.parametrize("filtering", ["time_reversed", "forward"])
def test_an_early_decay_over_a_shelf_and_a_step_is_not_flagged_valid(
    filtering: room.DecayFiltering,
) -> None:
    """EDT of 9.5 s and 12.5 s beside a T20 of 2.5 s and 2.7 s.

    The range suffices in the two octaves and each resolves its value, so the
    flag stood. The value is kept, T20 keeps its flag, and a result with no T20
    has nothing to compare it with. The octaves between are read as a sound that
    starts again, with no decay time.
    """
    result = _quiet_at_48_khz(_shelf_and_step(6.0), filtering)
    assert result.nonlinearity_edt is not None
    given = [0, 3]
    np.testing.assert_allclose(result.edt[given], [9.470, 12.531], rtol=1e-3)
    np.testing.assert_allclose(result.t20[given], [2.48, 2.69], rtol=5e-3)
    np.testing.assert_allclose(result.nonlinearity_edt[given], [359.2, 361.5], atol=0.5)
    assert result.edt_valid.tolist() == [False] * 4
    assert result.t20_valid[given].tolist() == [True, True]
    alone = dataclasses.replace(result, t20=np.full(4, math.nan))
    assert alone.edt_valid[given].tolist() == [True, True]
    np.testing.assert_array_equal(result.t30_valid, alone.t30_valid)


def test_a_result_of_one_range_does_not_compare_an_early_decay_with_t20() -> None:
    """``decay_time`` from 0 dB reads the value and the line, and flags both.

    Its result holds no T20, which is the one part of ``edt_valid`` that
    ``valid`` lacks.
    """
    x = _shelf_and_step(6.0)
    result = _quiet_at_48_khz(x)
    with pytest.warns(room.RoomAcousticsWarning, match="sounds again"):
        found = room.decay_time(
            x, 48000, limits=(500.0, 4000.0), evaluation_range=(0.0, -10.0)
        )
    np.testing.assert_array_equal(found.times, result.edt)
    np.testing.assert_array_equal(found.nonlinearity, result.nonlinearity_edt)
    alone = dataclasses.replace(result, t20=np.full(4, math.nan))
    np.testing.assert_array_equal(found.valid, alone.edt_valid)
    assert found.valid.tolist() == [True, False, False, True]


@pytest.mark.parametrize("filtering", ["time_reversed", "forward"])
def test_a_line_bent_near_the_source_keeps_the_flag_of_its_early_decay(
    filtering: room.DecayFiltering,
) -> None:
    """EDT of 0.7 s to 1.6 s in a room of 1 s, a direct sound 9 dB over the rest.

    Three of the four lines leave over 300 permille and none is over twice T20:
    a direct sound that falls is part of the early decay (ISO 3382-1:2009,
    A.2.2), whatever it does to the line.
    """
    result = _quiet_at_48_khz(_near_the_source(9.0), filtering)
    assert result.nonlinearity_edt is not None
    np.testing.assert_allclose(result.edt, [0.715, 1.565, 1.280, 1.118], rtol=1e-3)
    assert (result.nonlinearity_edt > 300.0).tolist() == [False, True, True, True]
    assert np.all(result.t20_valid)
    assert np.all(result.edt_valid)


def test_an_early_decay_far_over_t20_on_a_straight_line_loses_its_flag() -> None:
    """What the line alone does not tell: 26.8 s in a room of 2 s, on 251 permille.

    With the direct sound 9 dB over the rest the curve is nearly level over all
    of its first 10 dB in the 500 Hz octave, and a level line is a straight one.
    It is ten times its T20, and no decay starts ten times slower than it goes
    on. The 4 kHz octave, at 536 permille, fails either question.
    """
    result = _quiet_at_48_khz(_shelf_and_step(9.0))
    assert result.nonlinearity_edt is not None
    given = [0, 3]
    np.testing.assert_allclose(result.edt[given], [26.81, 17.72], rtol=1e-3)
    np.testing.assert_allclose(result.t20[given], [2.59, 2.87], rtol=5e-3)
    np.testing.assert_allclose(result.nonlinearity_edt[given], [251.5, 536.4], atol=0.5)
    assert result.t20_valid[given].tolist() == [True, True]
    assert result.edt_valid[given].tolist() == [False, False]


def _quiet_at_48_khz(
    x: NDArray[np.float64], filtering: room.DecayFiltering = "time_reversed"
) -> room.RoomAcousticsResult:
    """The octaves from 500 Hz to 4 kHz, less what is said of a second sound."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore", message=".*sounds again", category=room.RoomAcousticsWarning
        )
        return room.room_parameters(
            x, 48000, limits=(500.0, 4000.0), decay_filtering=filtering
        )


@pytest.mark.parametrize(
    ("edt", "nonlinearity", "valid"),
    [
        (2.0, 500.0, True),
        (2.001, 500.0, False),
        (2.001, 300.0, True),
        (2.001, 300.1, False),
        (2.001, math.nan, True),
        (2.001, None, True),
        (0.5, 999.0, True),
        (3.0, 300.0, True),
        (3.001, 300.0, False),
        (3.001, math.nan, False),
        (3.001, None, False),
    ],
)
def test_the_line_of_an_early_decay_is_asked_over_twice_t20(
    edt: float, nonlinearity: float | None, *, valid: bool
) -> None:
    """At either level the EDT is valid, and so is one whose fit gives no line.

    Over three times its T20 no line keeps it valid, and none is asked.
    """
    given = None if nonlinearity is None else np.array([nonlinearity])
    held = {"decay_range": np.array([60.0]), "early_decay_range": np.array([60.0])}
    result = _result(edt=np.array([edt]), nonlinearity_edt=given, **held)
    assert bool(result.edt_valid[0]) is valid
    assert bool(result.t20_valid[0] and result.t30_valid[0])


@pytest.mark.parametrize(
    "t20",
    [
        {"decay_range": np.array([30.0])},
        {"nonlinearity_t20": np.array([400.0])},
        {"bandwidth": np.array([3.9]), "early_decay_span": np.array([2.0])},
    ],
    ids=["short of range", "on a bent line of its own", "not resolved"],
)
def test_an_early_decay_over_three_times_any_t20_is_not_valid(
    t20: dict[str, NDArray[np.float64]],
) -> None:
    """The line is asked beside a valid T20 alone, and three times beside any.

    A click 0.6 s before a hall bends the line of T20 as it does that of EDT:
    asked only of a valid T20, the longer of two impossible early decay times was
    the one that kept its flag.
    """
    held: dict[str, object] = {
        "nonlinearity_edt": np.array([500.0]),
        "decay_range": np.array([60.0]),
        "early_decay_range": np.array([60.0]),
        **t20,
    }
    for edt, valid in ((3.0, True), (3.001, False)):
        beside = _result(edt=np.array([edt]), **held)
        assert not bool(beside.t20_valid[0])
        assert bool(beside.edt_valid[0]) is valid


def test_an_early_decay_with_no_t20_is_compared_with_nothing() -> None:
    """However long it is and however bent its line."""
    result = _result(
        edt=np.array([30.0]),
        t20=np.array([math.nan]),
        nonlinearity_edt=np.array([900.0]),
        early_decay_range=np.array([60.0]),
    )
    assert bool(result.edt_valid[0])


# --------------------------------------------------------------------------
# Two decay times of one band
# --------------------------------------------------------------------------
def _pair(t20: float, t30: float, bandwidth: float, **fields: object) -> list[bool]:
    """The flags of T20 and T30 of a one-band result, 60 dB over its noise."""
    values: dict[str, object] = {"decay_range": np.array([60.0]), **fields}
    result = _result(
        t20=np.array([t20]),
        t30=np.array([t30]),
        bandwidth=np.array([bandwidth]),
        **values,
    )
    return [bool(result.t20_valid[0]), bool(result.t30_valid[0])]


def test_a_sum_of_decays_reads_no_t30_shorter_than_its_t20() -> None:
    """Why the flag can be taken: such a curve bends upwards, whatever the sum.

    The integrated curve of decays that start together is a sum of falling
    exponentials, whose logarithm is convex, and the slope of a line of least
    squares is a mean of the slopes of the curve with positive weights that move
    to later times as the range grows. A room fed by another one is the one that
    steepens: its curve is a difference of two exponentials, or (1 + t/a) exp(-t/a)
    where the two have one decay time, the worst case, and T20 is 1.03 T30.
    """
    t = np.linspace(0.0, 30.0, 300001)

    def ratio(curve: NDArray[np.float64]) -> float:
        level = 10.0 * np.log10(curve / curve[0])
        slopes = []
        for lower in (-25.0, -35.0):
            held = (level <= -5.0) & (level >= lower)
            slopes.append(np.polyfit(t[held], level[held], 1)[0])
        return float(slopes[1] / slopes[0])

    rng = np.random.default_rng(12)
    for _ in range(40):
        rates, parts = rng.uniform(0.5, 20.0, 4), 10.0 ** rng.uniform(-4.0, 0.0, 4)
        assert ratio(np.exp(-np.outer(t, rates)) @ parts) <= 1.0 + 1e-6
    coupled = [
        ratio(slow * np.exp(-t / slow) - fast * np.exp(-t / fast))
        for slow, fast in ((1.0, 0.99), (1.0, 0.7), (1.0, 0.3))
    ]
    worst = ratio((1.0 + t) * np.exp(-t))
    assert worst == pytest.approx(1.031, abs=5e-4)
    assert max(coupled) < worst + 1e-6
    assert _pair(worst, 1.0, math.inf) == [True, True]


@pytest.mark.parametrize(
    ("t20", "bandwidth", "valid"),
    [
        (1.25, math.inf, True),
        (1.251, math.inf, False),
        # ISO 3382-1:2009, 7.1, n = 1: the deviation of the ratio is
        # sqrt(0.88^2 * 2.90 + 0.55^2 * 2.52) = 1.7344 over sqrt(B T20): four of
        # them are 0.300 at B T20 = 534.8, and 0.500 at 192.5.
        (1.299, 534.6 / 1.299, True),
        (1.301, 534.6 / 1.301, False),
        # On the limit itself, 4 * 1.7344 / sqrt(B T20) = 0.3: not over it.
        (1.3, 411.3586324786325, True),
        (1.5, 128.2, True),
        (1.5, 128.5, False),
    ],
)
def test_a_t20_over_its_t30_is_asked_the_ratio_and_the_scatter(
    t20: float, bandwidth: float, *, valid: bool
) -> None:
    """Both flags go, over 1.25 times and over four deviations of the ratio."""
    assert _pair(t20, 1.0, bandwidth) == [valid, valid]


@pytest.mark.parametrize(
    ("fields", "flags"),
    [
        ({"decay_range": np.array([40.0])}, [True, False]),
        ({"nonlinearity_t20": np.array([400.0])}, [False, True]),
        ({"nonlinearity_t30": np.array([400.0])}, [True, False]),
    ],
    ids=["T30 short of range", "T20 on a bent line", "T30 on a bent line"],
)
def test_either_flag_goes_whatever_the_other_is(
    fields: dict[str, object], flags: list[bool]
) -> None:
    """A T30 of 2.54 s beside a T20 of 4.4 s with no flag stood alone."""
    assert _pair(1.2, 1.0, _WIDE, **fields) == flags
    assert _pair(1.6, 1.0, _WIDE, **fields) == [False, False]


def test_the_pair_is_not_asked_of_a_band_of_unknown_width() -> None:
    """Its scatter is unknown, and a pair with one value missing is no pair."""
    unknown = _result(t20=np.array([2.0]), bandwidth=None)
    assert [bool(unknown.t20_valid[0]), bool(unknown.t30_valid[0])] == [True, True]
    assert _pair(2.0, math.nan, _WIDE) == [True, False]
    assert _pair(math.nan, 1.0, _WIDE) == [False, True]


def test_a_t20_taken_with_its_t30_still_judges_the_early_decay() -> None:
    """Losing that flag gives none back to an EDT on a bent line beside it."""
    held: dict[str, object] = {
        "edt": np.array([4.0]),
        "t20": np.array([1.6]),
        "nonlinearity_edt": np.array([500.0]),
        "early_decay_range": np.array([60.0]),
        "decay_range": np.array([60.0]),
    }
    for t30, valid in ((1.6, True), (1.0, False)):
        result = _result(**held, t30=np.array([t30]))
        assert bool(result.t20_valid[0]) is valid
        assert not bool(result.edt_valid[0])


def test_a_band_filtered_before_it_is_read_needs_its_limits() -> None:
    """Noise that decays in 0.4 s, filtered to the 100 Hz one-third octave.

    Its T20 comes out 1.44 times its T30, and four deviations of the ratio in so
    narrow a band are 1.9. Read as a broadband response it has no scatter to be
    held to and loses both flags. The advisory says so, and does not say that
    the scatter is passed; with the band as limits both flags stay.
    """
    band = (100.0, 101.0)
    whole = _decaying_noise(0.4, 0.8, 16)
    filtered = filters.OctaveFilterBank(FS, fraction=3, limits=band).filter(
        whole, sigbands=True
    )
    x = np.asarray(filtered.bands[0], dtype=np.float64)
    with pytest.warns(room.RoomAcousticsWarning, match="falls faster") as caught:
        alone = room.room_parameters(x, FS, limits=None)
    told = next(str(w.message) for w in caught if "falls faster" in str(w.message))
    assert "give that band as limits" in told
    assert "scatter of the two" not in told
    assert not alone.t20_valid[0]
    assert not alone.t30_valid[0]
    read = _quiet(x, limits=band, fraction=3)
    assert read.t20[0] > 1.25 * read.t30[0]
    assert read.t20_valid[0]
    assert read.t30_valid[0]


def test_the_scatter_of_a_short_decay_takes_no_flag() -> None:
    """Noise that decays in 0.3 s, in the one-third octaves up to 500 Hz.

    A decay of one slope, 20 draws of it: T20 comes out over 1.25 times T30 in
    some of its narrow bands, both of them valid, and by less than the scatter.
    """
    apart = 0
    for seed in range(20):
        x = _decaying_noise(0.3, 0.6, 700 + seed)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            read = room.room_parameters(x, FS, limits=(100.0, 500.0), fraction=3)
        assert not any("falls faster further down" in str(w.message) for w in caught)
        both = read.t20_valid & read.t30_valid
        apart += int(np.sum(read.t20[both] > 1.25 * read.t30[both]))
    assert apart > 0
