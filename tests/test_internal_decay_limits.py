#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The shortest decay time a band filter resolves, against the printed limits.

The oracles are the numbers of the two clauses and nothing computed by the
module: ISO 3382-2:2008, 7.1 prints ``B = 0.71 fc`` and ``B = 0.23 fc`` and
the NOTE to 7.3 prints ``B T > 4``; ISO 10848-1:2017, 7.3.5 prints
``Ts > 70/f`` and a limit "approximately four times lower" for the
time-reversal technique.
"""

from __future__ import annotations

import numpy as np
import pytest

from phonometry._internal import decay_limits
from phonometry._internal.warnings import PhonometryWarning


class _TopicWarning(PhonometryWarning):
    """A topic of this test's own, to see the class is the one handed in."""


_THIRDS = np.array([50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0])
_OCTAVES = np.array([63.0, 125.0, 250.0, 500.0])


def test_the_printed_constants() -> None:
    assert dict(decay_limits.BANDWIDTH_PER_CENTRE_FREQUENCY) == {1: 0.71, 3: 0.23}
    assert decay_limits.TIME_REVERSED_BANDWIDTH_TIME_PRODUCT == 4.0
    assert decay_limits.STRUCTURAL_FORWARD_PRODUCT == 70.0
    assert decay_limits.TIME_REVERSAL_GAIN == 4.0


def test_formula_20_is_the_forward_limit_of_iso_3382_in_a_third_octave() -> None:
    """70/f against 16/(0.23 f) = 69.6/f: the two clauses state one limit."""
    assert 16.0 / 0.23 == pytest.approx(70.0, rel=0.01)
    assert 4.0 / 0.23 == pytest.approx(70.0 / 4.0, rel=0.01)


@pytest.mark.parametrize(
    ("frequencies", "fraction"),
    [
        (_THIRDS, 3),
        (_OCTAVES, 1),
        (np.array([125.0, 100.0, 160.0]), 3),
        (np.array([100.0]), None),
        (np.array([100.0, 100.0]), None),
        # A band missing: the steps are still whole thirds of an octave.
        (np.array([100.0, 160.0, 200.0]), 3),
        (np.array([100.0, 125.0, 160.0, 250.0, 315.0, 400.0]), 3),
        (np.array([63.0, 125.0, 500.0, 1000.0]), 1),
        (np.array([125.0, 500.0]), 1),
        # The exact mid-band frequencies, 1000 * 10^(n/10) and 1000 * 2^(n/3).
        (1000.0 * 10.0 ** (np.arange(-13, 8) / 10.0), 3),
        (1000.0 * 2.0 ** (np.arange(-13, 8) / 3.0), 3),
        (1000.0 * 10.0 ** (0.3 * np.arange(-4, 3)), 1),
        # No series of thirds of an octave: a sixth, a twelfth and a half of
        # an octave, a constant step in hertz, and the harmonics of 50 Hz.
        (100.0 * 2.0 ** (np.arange(6) / 6.0), None),
        (100.0 * 2.0 ** (np.arange(6) / 12.0), None),
        (100.0 * 2.0 ** (np.arange(5) / 2.0), None),
        (np.array([100.0, 200.0, 300.0, 400.0, 500.0]), None),
        (np.array([50.0, 100.0, 150.0, 200.0]), None),
        (np.array([0.0, 100.0]), None),
    ],
)
def test_the_fraction_is_read_from_the_spacing(
    frequencies: np.ndarray, fraction: int | None
) -> None:
    assert decay_limits.spacing_fraction(frequencies) == fraction


@pytest.mark.parametrize("fraction", [1, 3])
def test_any_two_nominal_bands_are_read_as_their_series(fraction: int) -> None:
    """The nominal values of IEC 61260-1:2014, Table E.1, as they are printed."""
    nominal = {
        3: (25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630)
        + (800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000)
        + (10000, 12500, 16000, 20000),
        1: (31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000),
    }[fraction]
    for index, low in enumerate(nominal):
        for high in nominal[index + 1 :]:
            read = decay_limits.spacing_fraction(np.array([low, high], dtype=float))
            # Two one-third-octave bands whole octaves apart read as octaves.
            whole_octaves = round(10.0 * np.log10(high / low)) % 3 == 0
            assert read == (1 if whole_octaves else fraction), (low, high)


@pytest.mark.parametrize(
    ("fraction", "centre", "coefficient"),
    [(3, 100.0, 0.23), (3, 50.0, 0.23), (1, 63.0, 0.71), (1, 125.0, 0.71)],
)
def test_a_time_is_advised_on_up_to_b_t_of_4_and_not_above(
    fraction: int, centre: float, coefficient: float
) -> None:
    limit = 4.0 / (coefficient * centre)
    frequencies = np.array([centre])
    said = decay_limits.reverberation_time_advisory(
        np.array([limit * 0.999]), frequencies, fraction=fraction, name="t"
    )
    assert said is not None
    assert f"'t' in the {centre:g} Hz" in said
    assert f"B = {coefficient:g} f" in said
    assert "ISO 3382-2:2008, 7.1" in said
    # "B T > 4" is strict: the product at the limit is not above it.
    at_limit = decay_limits.reverberation_time_advisory(
        np.array([limit]), frequencies, fraction=fraction, name="t"
    )
    assert at_limit is not None
    above = decay_limits.reverberation_time_advisory(
        np.array([limit * 1.001]), frequencies, fraction=fraction, name="t"
    )
    assert above is None


def test_the_forward_limit_is_not_judged() -> None:
    """B T = 5 is under the 16 of forward analysis and above the 4 of the NOTE."""
    time = 5.0 / (0.23 * 100.0)
    assert (
        decay_limits.reverberation_time_advisory(
            np.array([time]), np.array([100.0]), fraction=3, name="t"
        )
        is None
    )


def test_the_lowest_failing_band_is_named_and_the_others_counted() -> None:
    times = np.array([0.5, 0.2, 0.2, 0.1, 0.5, 0.5, 0.5])
    said = decay_limits.reverberation_time_advisory(
        times, _THIRDS, fraction=3, name="t2"
    )
    assert said is not None
    # 63 Hz: B T = 0.23 * 63 * 0.2 = 2.9; 80 Hz: 3.7; 100 Hz: 2.3.
    assert "'t2' in the 63 Hz one-third-octave band is 0.2 s" in said
    assert "B T = 2.9" in said
    assert said.endswith("The same holds in 2 other bands.")


def test_one_other_band_is_counted_in_the_singular() -> None:
    said = decay_limits.reverberation_time_advisory(
        np.array([0.1, 0.1]), np.array([50.0, 63.0]), fraction=3, name="t"
    )
    assert said is not None
    assert said.endswith("The same holds in 1 other band.")


@pytest.mark.parametrize("fraction", [None, 12])
def test_a_fraction_without_a_printed_bandwidth_judges_nothing(
    fraction: int | None,
) -> None:
    assert (
        decay_limits.reverberation_time_advisory(
            np.array([1e-6]), np.array([100.0]), fraction=fraction, name="t"
        )
        is None
    )


def test_a_time_that_is_not_a_number_is_not_advised_on() -> None:
    assert (
        decay_limits.reverberation_time_advisory(
            np.array([np.nan, 0.5]), np.array([50.0, 63.0]), fraction=3, name="t"
        )
        is None
    )


@pytest.mark.parametrize("centre", [100.0, 500.0, 3150.0])
def test_a_structural_time_is_advised_on_up_to_70_over_4_f(centre: float) -> None:
    limit = 70.0 / (4.0 * centre)
    frequencies = np.array([centre])
    said = decay_limits.structural_reverberation_time_advisory(
        np.array([limit * 0.999]), frequencies, name="ts"
    )
    assert said is not None
    assert f"'ts' in the {centre:g} Hz one-third-octave band" in said
    assert f"70/(4 f) = {limit:.3g} s" in said
    assert "ISO 10848-1:2017, 7.3.5" in said
    at_limit = decay_limits.structural_reverberation_time_advisory(
        np.array([limit]), frequencies, name="ts"
    )
    assert at_limit is not None
    above = decay_limits.structural_reverberation_time_advisory(
        np.array([limit * 1.001]), frequencies, name="ts"
    )
    assert above is None


def test_formula_20_itself_is_not_judged_on_a_structural_time() -> None:
    """Ts = 30/f fails 70/f and clears 70/(4 f): reliable with time reversal."""
    assert (
        decay_limits.structural_reverberation_time_advisory(
            30.0 / _THIRDS, _THIRDS, name="ts"
        )
        is None
    )


def test_structural_times_an_octave_apart_are_not_judged() -> None:
    assert (
        decay_limits.structural_reverberation_time_advisory(
            np.full(_OCTAVES.size, 1e-4), _OCTAVES, name="ts"
        )
        is None
    )


def test_structural_times_are_judged_with_a_band_missing() -> None:
    """The same set a room time is judged on: one reading of the spacing."""
    gapped = np.array([100.0, 125.0, 160.0, 250.0, 315.0, 400.0])
    times = np.full(gapped.size, 0.5)
    times[0] = 0.99 * 70.0 / (4.0 * 100.0)
    said = decay_limits.structural_reverberation_time_advisory(times, gapped, name="ts")
    assert said is not None
    assert said.startswith("'ts' in the 100 Hz one-third-octave band is 0.173 s")
    assert decay_limits.reverberation_time_advisory(
        times, gapped, fraction=decay_limits.spacing_fraction(gapped), name="t"
    ) == (
        "'t' in the 100 Hz one-third-octave band is 0.173 s, so B T = 3.98 with "
        "B = 0.23 f (ISO 3382-2:2008, 7.1): not above the 4 that the NOTE to 7.3 "
        "asks of the time-reversal technique, the lowest limit the standard "
        "gives, so the decay of the band filter is in the value."
    )


@pytest.mark.parametrize(
    "frequencies",
    [
        # Octave bands with one missing, and one-sixth-octave steps.
        np.array([63.0, 125.0, 500.0, 1000.0]),
        100.0 * 2.0 ** (np.arange(6) / 6.0),
        np.array([100.0, 200.0, 300.0, 400.0, 500.0]),
    ],
)
def test_structural_times_of_no_third_octave_series_are_not_judged(
    frequencies: np.ndarray,
) -> None:
    """7.3.5 states its limit for one-third-octave bands and no other."""
    assert (
        decay_limits.structural_reverberation_time_advisory(
            np.full(frequencies.size, 1e-4), frequencies, name="ts"
        )
        is None
    )


def test_one_structural_time_is_broadcast_over_the_bands() -> None:
    said = decay_limits.structural_reverberation_time_advisory(
        np.array([0.1]), _THIRDS, name="ts"
    )
    assert said is not None
    # 0.1 s is not above 17.5/f up to 160 Hz (16 <= 17.5), and above it at 200 Hz.
    assert "'ts' in the 50 Hz" in said
    assert said.endswith("The same holds in 5 other bands.")


def test_the_advisories_are_one_warning_of_the_class_given() -> None:
    with pytest.warns(_TopicWarning, match=r"^first second$") as caught:
        decay_limits.warn_unresolved_decay(_TopicWarning, "first", None, "second")
    assert len(caught) == 1
    assert caught[0].filename == __file__


def test_no_advisory_is_no_warning() -> None:
    decay_limits.warn_unresolved_decay(_TopicWarning, None, None)
