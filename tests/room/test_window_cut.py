#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Readings of a windowed response in a band that holds little beside the rest.

ISO 3382-1:2009, A.3.4 windows the broadband response before the band filter.
Each cut of the window puts a step into every band, and in a band the source
plays nothing in, that step is what the filter delivers. The takes here are
those of a source that rolls off: one decay of T = 1.8 s over a noise 60 dB
under its peak, as it is and through a low-pass filter of the eighth order at
250 Hz or 1 kHz, which takes a band out and leaves the room as it was. What
each band should read is what the take reads before that filter.
"""

from __future__ import annotations

import warnings
from dataclasses import replace
from typing import TYPE_CHECKING

import numpy as np
import pytest
from scipy import signal

from phonometry import room
from phonometry.room import _decay, _window_cuts
from phonometry.room._shared import BandBank

if TYPE_CHECKING:
    from collections.abc import Callable

    from numpy.typing import NDArray

#: Sample rate of the takes, Hz, and their reverberation time, s.
FS = 48000
T = 1.8
#: Samples of silence before the direct sound and of the decay after it.
PRE, SIZE = FS // 10, 4 * FS
#: ``6.9078``: the decay rate of an amplitude that falls 60 dB in one second.
A60 = 3.0 * np.log(10.0)
#: The octaves of the takes, Hz.
OCTAVES = (63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)
WIDE = (63.0, 8000.0)
#: The readings a window is cut for, with the field of their share.
SHARES = {
    "edt": "edt_cut_share",
    "c50": "c50_cut_share",
    "d50": "c50_cut_share",
    "c80": "c80_cut_share",
    "ts": "ts_cut_share",
}
NAN = float("nan")


def through(x: NDArray[np.float64], low_pass: float | None) -> NDArray[np.float64]:
    """A record through the low-pass filter at ``low_pass`` Hz, or as it is."""
    if low_pass is None:
        return x
    sos = signal.butter(8, low_pass, "low", fs=FS, output="sos")
    return np.asarray(signal.sosfilt(sos, x), dtype=np.float64)


def decay(low_pass: float | None = None) -> NDArray[np.float64]:
    """One decay over a noise 60 dB under its peak, at 48 kHz."""
    rng = np.random.default_rng(1)
    t = np.arange(SIZE) / FS
    fall = rng.standard_normal(SIZE) * np.exp(-A60 * t / T)
    x = np.concatenate((np.zeros(PRE), fall / np.max(np.abs(fall))))
    return through(x + 1e-3 * rng.standard_normal(x.size), low_pass)


def two_channels(
    low_pass: float | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """An omnidirectional and a figure-of-eight response of one room.

    Two decays that share no sound, the second at half the amplitude with its
    first 5 ms 26 dB down, as a null at the source leaves them, each over a
    noise 60 dB under the peak of the first.
    """
    rng = np.random.default_rng(1)
    fall = np.exp(-A60 * np.arange(SIZE) / FS / T)
    omni = rng.standard_normal(SIZE) * fall
    lateral = 0.5 * rng.standard_normal(SIZE) * fall
    lateral[: round(0.005 * FS)] *= 0.05
    peak = np.max(np.abs(omni))
    first, second = (
        through(
            np.concatenate((np.zeros(PRE), x / peak))
            + 1e-3 * rng.standard_normal(PRE + SIZE),
            low_pass,
        )
        for x in (omni, lateral)
    )
    return first, second


def listened[R](call: Callable[[], R]) -> tuple[R, list[str]]:
    """What a call gives, and what it warns of the cuts of its windows."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        given = call()
    texts = [str(item.message) for item in caught]
    return given, [text for text in texts if "holds too little beside the" in text]


def heard(call: Callable[[], object]) -> list[str]:
    """What a call warns of the cuts of its windows."""
    return listened(call)[1]


def read(
    low_pass: float | None,
) -> tuple[room.RoomAcousticsResult, list[str]]:
    """The room parameters of a take in its eight octaves, with the warning."""
    x = decay(low_pass)
    return listened(lambda: room.room_parameters(x, FS, limits=WIDE))


# ---------------------------------------------------------------------------
# What a cut delivers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("low_pass", [None, 250.0])
@pytest.mark.parametrize("band", [1, 4])
def test_a_cut_delivers_what_its_two_sides_hold_over_the_whole(
    band: int, low_pass: float | None
) -> None:
    """The leak read from the increments, against each side filtered apart.

    Half of what the band filter delivers of the response up to the cut and of
    it from the cut on, less what it delivers of the two together: at the
    start of the integrals, 5 ms, 50 ms and 80 ms and 1 s after the direct
    sound, in the octaves at 125 Hz and 1 kHz.
    """
    x = decay(low_pass)[: PRE + FS]
    bank = BandBank(FS, WIDE, 1)
    kernel = _decay.band_kernel(bank, band)

    def energy(part: NDArray[np.float64]) -> float:
        return float(np.sum(_decay.early_increments(part, kernel)))

    start = PRE - FS // 1000
    increments = (
        _decay.early_increments(x, kernel),
        _decay.centre_increments(x, kernel, start),
    )
    cuts = _decay.band_cuts(x, kernel, start, increments)
    whole = energy(x[start:])
    before = 0.5 * (energy(x[:start]) + whole - energy(x))
    assert cuts.leak[0] / whole == pytest.approx(before / whole, abs=1e-6)
    for after in (0.005, 0.05, 0.08, 0.9):
        at = PRE + round(after * FS)
        apart = 0.5 * (energy(x[start:at]) + energy(x[at:]) - whole) / whole
        assert cuts.share(at) == pytest.approx(max(apart, 0.0), abs=1e-6, rel=1e-6)


def test_a_cut_outside_the_record_delivers_nothing() -> None:
    cuts = _window_cuts.WindowCuts(
        start=10, held=np.array([4.0, 1.0]), leak=np.array([1.0, -2.0])
    )
    assert [cuts.share(at) for at in (9, 10, 11, 12)] == [0.0, 0.25, 0.0, 0.0]
    assert cuts.share_of_span(12, 20) == pytest.approx(0.0)


def test_a_band_that_holds_nothing_has_no_share() -> None:
    cuts = _window_cuts.WindowCuts(start=0, held=np.zeros(3), leak=np.ones(3))
    assert np.isnan(cuts.share(0))
    assert np.isnan(cuts.share_of_span(0, 2))
    empty = _window_cuts.WindowCuts(start=0, held=np.zeros(0), leak=np.zeros(0))
    assert np.isnan(empty.share(0))


def test_the_cuts_of_one_window_are_counted_together() -> None:
    """Two cuts of 0.3 each deliver 0.6 of what the window reads.

    So it is in the 500 Hz octave of a source that plays nothing from there up,
    where the cut at the start delivers 0.4 and the one at 50 ms as much: with
    the larger alone it would give a C50 beside a C80 withheld.
    """
    start, end = _window_cuts.Cut(0.0, 0.3), _window_cuts.Cut(0.05, 0.3)
    assert not _window_cuts.is_of_its_cuts((start,))
    assert _window_cuts.is_of_its_cuts((start, end))
    assert _window_cuts.leading_cuts([(start, end)]) == [0.0, 0.05]


# ---------------------------------------------------------------------------
# room_parameters
# ---------------------------------------------------------------------------


def test_a_source_that_plays_every_band_reads_as_it_did() -> None:
    """No share over 0.012, nothing withheld and no word of it."""
    result, texts = read(None)
    assert texts == []
    for field in SHARES.values():
        np.testing.assert_allclose(getattr(result, field), 0.0, atol=0.012)
    np.testing.assert_allclose(
        result.edt, [2.28, 1.67, 2.15, 1.80, 1.76, 1.79, 1.78, 1.78], atol=0.006
    )
    np.testing.assert_allclose(
        result.c80, [2.29, 1.62, -0.72, -1.12, -0.46, -0.85, -0.57, -0.67], atol=0.006
    )


def test_a_band_the_source_does_not_play_reads_nothing_of_the_window() -> None:
    """Low-passed at 250 Hz, five octaves up and the one that rolls off.

    From 1 kHz up the cut at the start delivers 0.9 of what the band holds and
    more, and the one at 50 ms thousands of times that: nothing is read. In the
    500 Hz octave the cut at 50 ms delivers 3.4 times what the band holds and
    the one at 80 ms 0.32, so C80 is kept, at -0.29 dB for the -1.12 of the
    take not filtered, and so is EDT, whose curve is mostly the cut over 0.46
    of its span: 1.93 s for 1.80. T20 is read from the band filtered whole.
    """
    result, texts = read(250.0)
    whole, _ = read(None)
    np.testing.assert_allclose(
        result.edt, [2.28, 1.67, 2.02, 1.93, NAN, NAN, NAN, NAN], atol=0.006
    )
    np.testing.assert_allclose(
        result.c80, [2.22, 1.67, 1.21, -0.29, NAN, NAN, NAN, NAN], atol=0.006
    )
    np.testing.assert_allclose(
        result.c50, [-0.16, -2.00, -2.59, *[NAN] * 5], atol=0.006
    )
    np.testing.assert_allclose(result.ts, [0.107, 0.106, 0.126, *[NAN] * 5], atol=0.001)
    assert np.isnan(result.d50).tolist() == [False] * 3 + [True] * 5
    assert result.edt_valid.tolist() == [True] * 4 + [False] * 4
    assert np.isnan(result.early_decay_span).tolist() == [False] * 4 + [True] * 4
    assert np.isnan(result.early_decay_range).tolist() == [False] * 4 + [True] * 4
    np.testing.assert_allclose(
        result.t20[:5], [1.76, 1.80, 1.87, 1.55, 1.81], atol=0.006
    )
    assert result.t20_valid[:5].tolist() == [True] * 5
    # The readings of the bands the filter leaves are those of the take.
    np.testing.assert_allclose(result.edt[:2], whole.edt[:2], atol=0.005)

    np.testing.assert_allclose(
        [result.c50_cut_share[3], result.c80_cut_share[3], result.edt_cut_share[3]],
        [3.40, 0.32, 0.46],
        atol=0.006,
    )
    (text,) = texts
    assert text.startswith("The 500 Hz band holds too little beside the rest")
    assert "to read C50, D50 and Ts: what the cut of the window 50 ms after" in text
    assert "values of 4 more bands are NaN for that reason" in text
    assert text.endswith("T20 and T30 are read from the band filtered whole.")


def test_a_reading_that_came_right_by_chance_is_withheld_with_the_rest() -> None:
    """Low-passed at 1 kHz, the 2 kHz octave loses its C80 and Ts alone.

    The cut at 80 ms delivers 0.94 of what the octave holds. C80 would read
    -0.58 dB there, 0.27 dB from the -0.85 of the take not filtered: near by
    chance, and withheld. C50 and D50 rest on the cut at 50 ms, which delivers
    0.1, and are kept.
    """
    result, texts = read(1000.0)
    two_khz = OCTAVES.index(2000.0)
    assert np.isnan([result.c80[two_khz], result.ts[two_khz]]).all()
    assert result.c80_cut_share[two_khz] == pytest.approx(0.94, abs=0.006)
    assert result.c50[two_khz] == pytest.approx(-2.68, abs=0.006)
    assert result.d50[two_khz] == pytest.approx(0.35, abs=0.006)
    assert result.edt[two_khz] == pytest.approx(1.70, abs=0.006)
    assert result.edt_valid[two_khz]
    for values in (result.c50, result.d50, result.c80, result.ts):
        assert np.isnan(values[two_khz + 1 :]).all()
    (text,) = texts
    assert "The 2k Hz band" in text
    assert "to read C80 and Ts: what the cut of the window 80 ms after" in text


@pytest.mark.parametrize("low_pass", [250.0, 1000.0])
def test_a_reading_is_withheld_exactly_where_its_share_says(low_pass: float) -> None:
    """Over 0.5 no reading, and under it none taken for the cuts."""
    result, _ = read(low_pass)
    withheld = 0
    for reading, field in SHARES.items():
        over = getattr(result, field) > _window_cuts.MAX_CUT_SHARE
        absent = np.isnan(getattr(result, reading))
        assert absent[over].all(), reading
        if reading != "edt":
            assert not absent[~over].any(), reading
        withheld += int(np.sum(over))
    assert withheld > 0


def test_each_reading_has_a_share_of_its_own() -> None:
    """The 2 kHz octave low-passed at 1 kHz: EDT 0.09, C50 0.10 and C80 0.94."""
    result, _ = read(1000.0)
    band = OCTAVES.index(2000.0)
    np.testing.assert_allclose(
        [result.edt_cut_share[band], result.c50_cut_share[band]],
        [0.089, 0.105],
        atol=0.002,
    )
    assert result.ts_cut_share[band] == pytest.approx(result.c80_cut_share[band])


def test_the_cut_at_the_start_may_reach_the_early_decay_and_no_other_reading() -> None:
    """The other way round: an EDT share of 0.215 and none for C80.

    The take through a high-pass filter of the fourth order at 2.2 kHz, in the
    one-third octave at 800 Hz: the cut at the start of the integrals delivers
    a fifth of what its early decay rests on and the one at 80 ms nothing. A
    single share for the band would hide one of the two.
    """
    sos = signal.butter(4, 2200.0, "high", fs=FS, output="sos")
    x = signal.sosfilt(sos, decay())
    result = room.room_parameters(x, FS, limits=(750.0, 850.0), fraction=3)
    assert result.edt_cut_share is not None
    assert result.c80_cut_share is not None
    assert result.edt_cut_share == pytest.approx(np.array([0.215]), abs=2e-3)
    assert result.c80_cut_share == pytest.approx(np.array([0.0]), abs=5e-3)
    assert bool(result.edt_valid[0])


def test_a_broadband_reading_has_no_cut_to_speak_of() -> None:
    result = room.room_parameters(decay(), FS, limits=None)
    for field in SHARES.values():
        assert np.isnan(getattr(result, field)).all(), field
    assert np.isfinite(
        [result.edt[0], result.c50[0], result.c80[0], result.ts[0]]
    ).all()


def test_the_cautions_of_a_reading_are_not_given_where_there_is_none() -> None:
    """A band with no C, D or Ts is not said to hold its noise in them.

    From 2 kHz up the take low-passed at 250 Hz shows no decay line, and before
    its readings were withheld a warning said that EDT, C, D and Ts hold the
    noise of the whole record there.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        room.room_parameters(decay(250.0), FS, limits=WIDE)
    assert len(caught) == 1


def test_the_shares_of_a_result_are_one_per_band() -> None:
    result, _ = read(None)
    with pytest.raises(ValueError, match="c50_cut_share"):
        replace(result, c50_cut_share=np.zeros(3))
    bare = replace(result, **dict.fromkeys(SHARES.values()))
    assert bare.edt_cut_share is None


# ---------------------------------------------------------------------------
# decay_time and decay_curve
# ---------------------------------------------------------------------------


def test_a_decay_time_from_0_db_is_withheld_as_the_early_decay_time_is() -> None:
    x = decay(250.0)
    with pytest.warns(
        room.RoomAcousticsWarning, match=r"1k Hz band .* to read the decay time: "
    ):
        found = room.decay_time(x, FS, evaluation_range=(0.0, -10.0), limits=WIDE)
    expected, _ = read(250.0)
    np.testing.assert_array_equal(found.times, expected.edt)
    np.testing.assert_array_equal(found.valid, expected.edt_valid)
    # A range from -5 dB is read from the band filtered whole.
    later = room.decay_time(x, FS, evaluation_range=(-5.0, -25.0), limits=WIDE)
    np.testing.assert_array_equal(later.times, expected.t20)


def test_an_early_decay_curve_of_the_cuts_is_given_with_a_warning() -> None:
    x = decay(250.0)
    with pytest.warns(
        room.RoomAcousticsWarning,
        match=r"curve of the 1k Hz band is more of the window",
    ):
        curve = room.decay_curve(x, FS, 1000.0, quantity="early_decay")
    assert np.isfinite(curve.levels[: FS // 100]).all()
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        room.decay_curve(x, FS, 250.0, quantity="early_decay")
        room.decay_curve(x, FS, 1000.0)


# ---------------------------------------------------------------------------
# The measures of Annexes A, B and C
# ---------------------------------------------------------------------------


def lateral_fraction(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.early_lateral_energy_fraction(omni, side, FS).energy_fraction


def cosine_fraction(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.early_lateral_energy_fraction(
        omni, side, FS, weighting="cosine"
    ).energy_fraction


def coherence(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.interaural_cross_correlation(omni, side, FS).coefficient


def early_coherence(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.interaural_cross_correlation(
        omni, side, FS, window=(0.0, 0.08)
    ).coefficient


def early_support(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.stage_support(omni, FS, limits=(125.0, 4000.0)).early


def late_support(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.stage_support(omni, FS, limits=(125.0, 4000.0)).late


def exposure_level(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.sound_pressure_exposure_level(omni, FS)


def strength(omni: NDArray[np.float64], _: NDArray[np.float64]) -> object:
    return room.sound_strength(omni, None, FS, reference_level=0.0).strength


def late_lateral(omni: NDArray[np.float64], side: NDArray[np.float64]) -> object:
    return room.late_lateral_sound_level(
        omni, side, None, FS, reference_level=0.0
    ).levels


#: Each measure in the octaves from 125 Hz to 4 kHz: what it reads of the take
#: as it is, and of the one low-passed at 250 Hz and at 1 kHz.
MEASURES = [
    pytest.param(
        lateral_fraction,
        [0.339, 0.293, 0.255, 0.224, 0.233, 0.236],
        [0.341, 0.178, NAN, NAN, NAN, NAN],
        [0.339, 0.296, 0.260, 0.244, NAN, NAN],
        0.002,
        id="J_LF",
    ),
    pytest.param(
        cosine_fraction,
        [0.423, 0.336, 0.335, 0.309, 0.305, 0.311],
        [0.426, 0.276, NAN, NAN, NAN, NAN],
        [0.423, 0.340, 0.340, 0.313, NAN, NAN],
        0.002,
        id="J_LFC",
    ),
    pytest.param(
        coherence,
        [0.155, 0.112, 0.083, 0.103, 0.062, 0.040],
        [0.155, 0.074, 0.125, NAN, NAN, NAN],
        [0.155, 0.112, 0.083, 0.120, 0.056, 0.044],
        0.002,
        id="IACC",
    ),
    pytest.param(
        early_coherence,
        [0.482, 0.195, 0.187, 0.214, 0.120, 0.090],
        [0.485, 0.177, NAN, NAN, NAN, NAN],
        [0.485, 0.196, 0.194, 0.235, NAN, NAN],
        0.002,
        id="IACC-early",
    ),
    pytest.param(
        early_support,
        [5.643, 11.722, 7.640, 14.562, 8.491, 9.590],
        [5.595, 11.676, NAN, NAN, NAN, NAN],
        [5.042, 11.268, 7.852, 15.212, 4.393, NAN],
        0.01,
        id="ST-early",
    ),
    pytest.param(
        late_support,
        [6.413, 11.625, 9.314, 14.163, 9.289, 9.944],
        [6.335, 10.071, NAN, NAN, NAN, NAN],
        [5.770, 11.155, 9.519, 15.223, 4.520, NAN],
        0.01,
        id="ST-late",
    ),
    pytest.param(
        exposure_level,
        [49.973, 52.228, 55.616, 59.142, 61.671, 64.898],
        [49.969, 48.879, 20.964, NAN, NAN, NAN],
        [49.973, 52.228, 55.613, 55.440, 28.102, -16.996],
        0.01,
        id="L_pE",
    ),
    pytest.param(
        strength,
        [49.973, 52.228, 55.616, 59.142, 61.671, 64.898],
        [49.969, 48.879, 20.964, NAN, NAN, NAN],
        [49.973, 52.228, 55.613, 55.440, 28.102, -16.996],
        0.01,
        id="G",
    ),
    pytest.param(
        late_lateral,
        [41.399, 44.465, 47.424, 49.802, 53.657, 56.309],
        [41.329, 40.074, NAN, NAN, NAN, NAN],
        [41.395, 44.472, 47.421, 45.392, 20.852, NAN],
        0.01,
        id="L_J",
    ),
]


@pytest.mark.parametrize(("measure", "whole", "at_250", "at_1000", "atol"), MEASURES)
def test_an_auditorium_measure_reads_nothing_of_its_cuts(
    measure: Callable[..., object],
    whole: list[float],
    at_250: list[float],
    at_1000: list[float],
    atol: float,
) -> None:
    """Not filtered, each reads as it did; filtered, NaN where its cuts lead.

    Low-passed at 250 Hz the lateral fraction would read 1.15 at 500 Hz and
    14.8 to 38.6 above, the correlation 0.51 to 0.92 from 1 kHz up, and the
    supports -1 dB to -10 dB. What stays under the level is given, and can be
    off: low-passed at 1 kHz the early support at 2 kHz reads 4.39 dB for the
    8.49 of the take not filtered, with 0.18 of the band from the cut at 20 ms
    alone, and low-passed at 250 Hz the correlation at 500 Hz 0.12 for 0.08.
    """
    for low_pass, expected in ((None, whole), (250.0, at_250), (1000.0, at_1000)):
        omni, side = two_channels(low_pass)
        found, texts = listened(lambda omni=omni, side=side: measure(omni, side))
        np.testing.assert_allclose(found, expected, atol=atol, err_msg=str(low_pass))
        assert len(texts) == int(np.isnan(expected).any())


def test_the_warning_of_a_measure_names_the_channel_and_the_cut() -> None:
    omni, side = two_channels(250.0)
    (text,) = heard(lambda: room.early_lateral_energy_fraction(omni, side, FS))
    assert text.startswith("The 500 Hz band of 'lateral_ir' holds too little")
    assert "values of 3 more bands are NaN for that reason" in text
    (text,) = heard(lambda: room.stage_support(omni, FS))
    assert "of 'ir' holds too little" in text
    assert "to read the early support and the late support" in text
    texts = heard(lambda: room.sound_strength(omni, omni, FS))
    assert ["of 'ir'" in texts[0], "of 'reference_ir'" in texts[1]] == [True, True]


def test_the_product_of_two_channels_asks_the_cuts_of_both() -> None:
    """J_LFC takes the sound from 5 ms on of the omnidirectional response too.

    Equation (A.15) multiplies the two channels from 5 ms to 80 ms. The
    omnidirectional one holds a click 0.2 ms before 5 ms and its opposite 0.2 ms
    after, which all but cancel in the one-third octaves of 200 Hz to 315 Hz and
    are parted by the cut: 0.74 to 0.76 of what each band holds. J_LF takes that
    channel from the start on, and is given.
    """
    omni, side = two_channels()
    omni[PRE + 230] += 30.0
    omni[PRE + 250] -= 30.0
    cosine, texts = listened(
        lambda: room.early_lateral_energy_fraction(
            omni,
            side,
            FS,
            weighting="cosine",
            limits=(200.0, 500.0),
            fraction=3,
            onset_time_s=PRE / FS,
        )
    )
    np.testing.assert_allclose(
        cosine.energy_fraction, [NAN, NAN, NAN, 0.086, 0.081], atol=0.002
    )
    (text,) = texts
    assert "The 200 Hz band of 'ir'" in text
    assert "5 ms after the direct sound" in text
    squared, texts = listened(
        lambda: room.early_lateral_energy_fraction(
            omni, side, FS, limits=(200.0, 500.0), fraction=3, onset_time_s=PRE / FS
        )
    )
    assert np.isfinite(squared.energy_fraction).all()
    assert texts == []


def test_the_values_of_a_broadband_measure_are_not_asked() -> None:
    omni, side = two_channels(250.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        found = room.early_lateral_energy_fraction(omni, side, FS, limits=None)
    assert np.isfinite(found.energy_fraction).all()
