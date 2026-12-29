#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for :mod:`phonometry.hearing.threshold` (ISO 7029:2017 and ISO 389-7:2005).

The age-related model is validated against the standard's own boundary
behaviour (at age 18 the median deviation is zero and the spreads equal the
constant polynomial terms of Tables 2-5), its monotonic/sex trends and the
values of its Table D.1 at the two ages its clause 4.1 names, 70 and 80 years,
and the reference threshold against the ISO 389-7 Table 1 values. Past 80
years, where the standard prints nothing, the ages the spreads end at are read
off the printed coefficients in decimal arithmetic.
"""

from __future__ import annotations

import dataclasses
from decimal import Decimal
from itertools import pairwise
from statistics import NormalDist

import numpy as np
import pytest
from reference_data import ISO389_7_REF_FREE_1KHZ, ISO7029_MEDIAN_MALE_60_4KHZ

from phonometry.hearing import threshold as h


def test_frequency_and_table_shapes() -> None:
    assert h.AUDIOMETRIC_FREQUENCIES_HZ.size == 11
    assert h.AUDIOMETRIC_FREQUENCIES_HZ[0] == 125.0
    assert h.AUDIOMETRIC_FREQUENCIES_HZ[-1] == 8000.0
    for table in (h._SU_MALE, h._SL_MALE, h._SU_FEMALE, h._SL_FEMALE):
        assert table.shape == (11, 6)
    for table in (h._MEDIAN_MALE, h._MEDIAN_FEMALE):
        assert table.shape == (11, 2)


@pytest.mark.parametrize("sex", ["male", "female"])
def test_reference_age_is_zero_median(sex: str) -> None:
    # ISO 7029 clause 4.2: at age 18 the median deviation is zero everywhere,
    # and the spreads reduce to the constant terms c0 of Tables 2-5.
    result = h.age_threshold(18, sex, 0.5)
    np.testing.assert_allclose(result.median, 0.0, atol=1e-12)
    np.testing.assert_allclose(result.threshold, 0.0, atol=1e-12)
    np.testing.assert_allclose(result.spread_upper, h._SU[sex][:, 0])
    np.testing.assert_allclose(result.spread_lower, h._SL[sex][:, 0])


def test_median_matches_reference_values() -> None:
    # Reference median deviations computed from the Table 1 formula.
    male = h.age_threshold(60, "male", 0.5)
    assert male.median[4] == pytest.approx(7.8473, abs=1e-3)  # 1000 Hz
    assert male.median[8] == pytest.approx(
        ISO7029_MEDIAN_MALE_60_4KHZ, abs=1e-3
    )  # 4000 Hz
    female = h.age_threshold(60, "female", 0.5)
    assert female.median[8] == pytest.approx(15.3218, abs=1e-3)


def test_median_increases_with_age() -> None:
    m = [h.age_threshold(a, "male", 0.5).median[8] for a in (18, 30, 50, 70)]
    assert all(x < y for x, y in pairwise(m))
    assert m[0] == pytest.approx(0.0, abs=1e-12)


def test_fractiles_bracket_the_median() -> None:
    # A worse fractile (0.9) lies above the median; a better one (0.1) below.
    median = h.age_threshold(60, "male", 0.5).threshold
    worse = h.age_threshold(60, "male", 0.9).threshold
    better = h.age_threshold(60, "male", 0.1).threshold
    assert np.all(better < median)
    assert np.all(worse > median)


def test_male_median_exceeds_female_at_high_frequency() -> None:
    male = h.age_threshold(70, "male", 0.5).median[8]  # 4000 Hz
    female = h.age_threshold(70, "female", 0.5).median[8]
    assert male > female


def test_reference_threshold_matches_iso389_7() -> None:
    free = h.reference_threshold("free")
    diffuse = h.reference_threshold("diffuse")
    # ISO 389-7:2005 Table 1 (audiometric frequencies).
    assert free[4] == pytest.approx(ISO389_7_REF_FREE_1KHZ)  # 1000 Hz free-field
    assert free[10] == pytest.approx(12.6)  # 8000 Hz free-field
    assert diffuse[4] == pytest.approx(0.8)  # 1000 Hz diffuse-field
    # Free- and diffuse-field agree at low frequencies, diverge higher up.
    assert free[0] == diffuse[0]
    assert free[4] != diffuse[4]


def test_subset_by_frequency() -> None:
    result = h.age_threshold(60, "male", 0.5, frequencies=[1000, 4000])
    np.testing.assert_allclose(result.frequencies, [1000.0, 4000.0])
    assert result.median[0] == pytest.approx(7.8473, abs=1e-3)
    ref = h.reference_threshold("free", frequencies=[1000, 8000])
    np.testing.assert_allclose(ref, [2.4, 12.6])


def test_invalid_inputs_raise() -> None:
    with pytest.raises(ValueError, match=r"age must be at least \d+ years"):
        h.age_threshold(10, "male")
    with pytest.raises(ValueError, match="'sex' must be one of"):
        h.age_threshold(40, "other")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="'sex' must be one of .*, a text"):
        h.age_threshold(40, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match=r"fractile must be in"):
        h.age_threshold(40, "male", fractile=1.0)
    with pytest.raises(
        ValueError, match=r"frequency .* is not an ISO 7029 audiometric frequency"
    ):
        h.age_threshold(40, "male", frequencies=[777.0])
    with pytest.raises(ValueError, match="'field' must be one of"):
        h.reference_threshold("random")  # type: ignore[arg-type]


@pytest.mark.parametrize("case", ["short", "long", "own-database"])
def test_a_spectrum_off_the_frequency_axis_is_refused(case: str) -> None:
    """``threshold`` is the spectrum no reader catches at the median fractile.

    The plot draws it only away from 0.5, so at the default fractile a wrong
    length reaches ``age_and_noise_threshold`` unseen, where a lone value from
    an own HTLA database (clause 6.2) is broadcast over every noise band.
    """
    result = h.age_threshold(60, "male", 0.5)
    wrong = {
        "short": result.threshold[:-1],
        "long": np.append(result.threshold, result.threshold[-1]),
        "own-database": result.threshold[8:9],  # 4000 Hz alone
    }[case]
    with pytest.raises(
        ValueError,
        match=r"'threshold'.*must each carry one value per audiometric frequency",
    ):
        dataclasses.replace(result, threshold=wrong)


# --- the ages of clause 4.1 ----------------------------------------------------

#: The fractions Q of Table D.1, each the share of the population with worse
#: hearing, so the library's ``fractile`` is ``1 - Q``.
_D1_Q = (0.9, 0.75, 0.5, 0.25, 0.1)

#: ISO 7029:2017, Table D.1 (UNE-EN ISO 7029:2017, printed pp. 17-18): the
#: deviation of the threshold, in whole decibels, at 125 Hz to 8000 Hz. Those of
#: 80 years from 3000 Hz up stand in parentheses, "for information only".
_TABLE_D1 = {
    ("male", 70): (
        (2, 6, 10, 16, 23),
        (3, 6, 10, 16, 22),
        (3, 6, 10, 17, 23),
        (3, 7, 12, 19, 26),
        (4, 8, 13, 22, 29),
        (6, 11, 17, 26, 34),
        (8, 14, 21, 31, 39),
        (12, 19, 27, 38, 48),
        (16, 24, 33, 45, 55),
        (22, 32, 43, 55, 66),
        (26, 37, 50, 63, 74),
    ),
    ("female", 70): (
        (3, 6, 10, 16, 22),
        (2, 6, 10, 16, 22),
        (3, 7, 12, 18, 24),
        (4, 8, 13, 20, 26),
        (5, 9, 14, 22, 28),
        (6, 11, 17, 25, 32),
        (7, 13, 19, 28, 35),
        (10, 16, 23, 33, 41),
        (12, 19, 27, 37, 46),
        (15, 24, 33, 45, 56),
        (18, 28, 39, 52, 63),
    ),
    ("male", 80): (
        (10, 14, 19, 27, 35),
        (10, 13, 17, 24, 32),
        (8, 12, 16, 24, 32),
        (9, 13, 18, 27, 34),
        (11, 15, 21, 29, 37),
        (14, 20, 26, 35, 42),
        (18, 24, 32, 40, 47),
        (25, 33, 41, 47, 53),
        (32, 40, 50, 55, 59),
        (43, 53, 64, 66, 69),
        (44, 59, 75, 76, 77),
    ),
    ("female", 80): (
        (6, 10, 15, 26, 36),
        (5, 10, 16, 25, 34),
        (6, 12, 19, 27, 35),
        (9, 15, 21, 30, 37),
        (11, 17, 24, 32, 40),
        (14, 21, 28, 37, 45),
        (17, 24, 32, 41, 49),
        (22, 30, 38, 48, 57),
        (27, 35, 43, 53, 62),
        (35, 43, 52, 62, 72),
        (40, 49, 60, 70, 80),
    ),
}

#: The advisory of an age from 71 to 80 years, and that of one past 80.
_INFORMATIVE = r"past the 70 years up to which ISO 7029:2017 specifies .* 8000 Hz"
_EXTRAPOLATED = r"past the 80 years ISO 7029:2017 covers \(clause 4\.1\)"


def _rounding_of_the_print(coefficients: np.ndarray, u: float) -> float:
    """What the three significant digits of a printed spread row leave open, in dB."""
    half_units = 0.5 * 10.0 ** (np.floor(np.log10(np.abs(coefficients))) - 2.0)
    return float(half_units @ u ** np.arange(6.0))


@pytest.mark.parametrize(("sex", "age"), list(_TABLE_D1))
@pytest.mark.parametrize("column", range(5))
def test_table_d1_at_the_ages_of_clause_4_1(sex: str, age: int, column: int) -> None:
    """The printed table, up to the last age the standard covers.

    Table D.1 was computed before the coefficients were rounded to three
    digits, and at 80 years those digits leave the spread open by up to 3 dB,
    so each cell is held to its own rounding, that of the coefficients times
    the multiplier k and half a decibel for the median of Table 1.
    """
    q = _D1_Q[column]
    low = h.age_threshold(age, sex, 1.0 - q, frequencies=_LOW_HZ)
    if age > 70:
        with pytest.warns(h.HearingThresholdWarning, match=_INFORMATIVE):
            high = h.age_threshold(age, sex, 1.0 - q, frequencies=_HIGH_HZ)
    else:
        high = h.age_threshold(age, sex, 1.0 - q, frequencies=_HIGH_HZ)
    computed = np.concatenate([low.threshold, high.threshold])
    table = h._SL[sex] if q > 0.5 else h._SU[sex]
    k = abs(NormalDist().inv_cdf(q))
    for value, row, coefficients in zip(
        computed, _TABLE_D1[sex, age], table, strict=True
    ):
        allowed = 0.5 + 0.5 + k * _rounding_of_the_print(coefficients, age - 18.0)
        assert value == pytest.approx(row[column], abs=allowed)


_LOW_HZ = [125.0, 250.0, 500.0, 750.0, 1000.0, 1500.0, 2000.0]
_HIGH_HZ = [3000.0, 4000.0, 6000.0, 8000.0]

#: Rows of Tables 2 (men, upper) and 5 (women, lower) of ISO 7029:2017 as
#: printed, and the two ages, a tenth of a year apart, between which each
#: polynomial reaches zero.
_SPREADS_THAT_END = {
    "male upper 3000 Hz": (
        ("4.29", "0.530", "-6.28e-2", "3.09e-3", "-5.37e-5", "2.95e-7"),
        ("88.0", "88.1"),
    ),
    "male upper 4000 Hz": (
        ("4.68", "0.455", "-5.52e-2", "2.95e-3", "-5.30e-5", "2.92e-7"),
        ("85.5", "85.6"),
    ),
    "male upper 6000 Hz": (
        ("5.61", "0.363", "-4.72e-2", "2.92e-3", "-5.58e-5", "3.12e-7"),
        ("81.9", "82.0"),
    ),
    "male upper 8000 Hz": (
        ("6.62", "0.291", "-4.16e-2", "2.92e-3", "-5.85e-5", "3.33e-7"),
        ("80.5", "80.6"),
    ),
    "female lower 3000 Hz": (
        ("3.69", "0.392", "-2.96e-2", "8.44e-4", "-7.55e-6", "8.16e-9"),
        ("95.2", "95.3"),
    ),
    "female lower 4000 Hz": (
        ("3.84", "0.402", "-3.17e-2", "9.99e-4", "-1.08e-5", "2.99e-8"),
        ("98.1", "98.2"),
    ),
    "female lower 6000 Hz": (
        ("4.04", "0.403", "-3.15e-2", "1.06e-3", "-1.21e-5", "3.44e-8"),
        ("94.9", "95.0"),
    ),
    "female lower 8000 Hz": (
        ("4.15", "0.413", "-3.01e-2", "1.00e-3", "-9.97e-6", "8.74e-9"),
        ("90.0", "90.1"),
    ),
}


def _printed_spread(coefficients: tuple[str, ...], age: str) -> Decimal:
    """Formula (2) or (3) in exact decimal arithmetic, from the printed digits."""
    total = Decimal(0)
    for coefficient in reversed(coefficients):
        total = total * (Decimal(age) - 18) + Decimal(coefficient)
    return total


@pytest.mark.parametrize("case", list(_SPREADS_THAT_END))
def test_a_spread_is_nan_from_the_age_it_reaches_zero(case: str) -> None:
    coefficients, (last, first) = _SPREADS_THAT_END[case]
    sex, side, hz = case.removesuffix(" Hz").split()
    assert _printed_spread(coefficients, last) > 0
    assert _printed_spread(coefficients, first) < 0

    fractile, other = (0.9, 0.1) if side == "upper" else (0.1, 0.9)
    with pytest.warns(h.HearingThresholdWarning, match=_EXTRAPOLATED):
        before = h.age_threshold(float(last), sex, fractile, [float(hz)])
    with pytest.warns(
        h.HearingThresholdWarning,
        match=rf"At {hz} Hz the {side} spread has fallen to zero",
    ):
        after = h.age_threshold(float(first), sex, fractile, [float(hz)])
    spread = f"spread_{side}"
    assert getattr(before, spread)[0] == pytest.approx(
        float(_printed_spread(coefficients, last)), abs=1e-9
    )
    assert np.isfinite(before.threshold[0])
    assert np.isnan(getattr(after, spread)[0])
    assert np.isnan(after.threshold[0])
    # The median, and the fractiles that rest on the other spread, stand.
    assert np.isfinite(after.median[0])
    for standing in (0.5, other):
        with pytest.warns(h.HearingThresholdWarning, match=_EXTRAPOLATED):
            kept = h.age_threshold(float(first), sex, standing, [float(hz)])
        assert np.isfinite(kept.threshold[0])


@pytest.mark.parametrize("sex", ["male", "female"])
def test_no_fractile_is_given_out_of_order(sex: str) -> None:
    """At every age and frequency, worse hearing never reads better than the median."""
    fractiles = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)
    withheld = 0
    for age in np.arange(80.5, 125.0, 0.5):
        rows = []
        for fractile in fractiles:
            with pytest.warns(h.HearingThresholdWarning, match=_EXTRAPOLATED):
                result = h.age_threshold(age, sex, fractile)
            rows.append(result.threshold)
        grid = np.array(rows)
        withheld += int(np.isnan(grid).sum())
        assert np.all(np.isfinite(grid[3]))
        for band in grid.T:
            assert np.all(np.diff(band[np.isfinite(band)]) > 0.0)
    assert withheld > 0


def test_a_spread_that_comes_back_above_zero_is_no_spread() -> None:
    """The upper polynomial of men at 3000 Hz is positive again from 103.5 years."""
    coefficients, _ = _SPREADS_THAT_END["male upper 3000 Hz"]
    assert _printed_spread(coefficients, "105") > 0
    with pytest.warns(h.HearingThresholdWarning, match="At 3000 Hz the upper"):
        result = h.age_threshold(105, "male", 0.9, [3000.0])
    assert np.isnan(result.threshold[0])


@pytest.mark.parametrize("sex", ["male", "female"])
def test_no_advisory_within_the_ages_of_the_standard(sex: str) -> None:
    """The suite turns an advisory into an error, so these calls give none."""
    h.age_threshold(18, sex)
    h.age_threshold(70, sex, 0.9)
    h.age_threshold(80, sex, 0.9, frequencies=_LOW_HZ)


def test_the_age_advisories_name_the_age_the_range_and_the_bands() -> None:
    with pytest.warns(h.HearingThresholdWarning) as caught:
        h.age_threshold(75, "female", frequencies=[2000.0, 3000.0, 8000.0])
    assert len(caught) == 1
    text = str(caught[0].message)
    assert "age 75 years is past the 70 years" in text
    assert "(clause 4.1)" in text
    assert "at 3000 Hz, 8000 Hz is informative only" in text

    with pytest.warns(h.HearingThresholdWarning) as caught:
        h.age_threshold(100, "female", 0.1)
    assert len(caught) == 1
    text = str(caught[0].message)
    assert "age 100 years is past the 80 years" in text
    assert "At 8000 Hz the upper spread" in text
    assert "At 3000 Hz, 4000 Hz, 6000 Hz, 8000 Hz the lower spread" in text


@pytest.mark.parametrize("age", [float("nan"), float("inf")])
def test_an_age_that_is_not_finite_is_refused(age: float) -> None:
    with pytest.raises(ValueError, match="'age' must be finite"):
        h.age_threshold(age, "male")


def test_the_plot_leaves_the_band_open_where_a_spread_is_nan() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    with pytest.warns(h.HearingThresholdWarning, match=_EXTRAPOLATED):
        result = h.age_threshold(90, "male", 0.9)
    ax = result.plot()
    median, fractile = ax.get_lines()
    assert np.all(np.isfinite(np.asarray(median.get_ydata())))
    drawn = np.isfinite(np.asarray(fractile.get_ydata()))
    np.testing.assert_array_equal(drawn, h.AUDIOMETRIC_FREQUENCIES_HZ <= 2000.0)
    band = ax.collections[0].get_paths()[0].vertices
    assert band[:, 0].max() == 2000.0
    plt.close("all")


def test_result_fields_and_plot() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    result = h.age_threshold(55, "female", 0.75)
    assert result.age == 55.0
    assert result.sex == "female"
    assert result.threshold.shape == (11,)
    ax = result.plot()
    assert isinstance(ax, plt.Axes)
    plt.close("all")
