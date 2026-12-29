#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for underwater propagation loss (spreading + volume absorption).

Oracles: the printed Francois & Garrison (1982, Part II) Table IV absorption
values, the closed-form spreading laws (hand recomputation), the Thorp,
Francois-Garrison and Ainslie-McColm absorption formulae (independent inline
recomputation), and the mutual agreement of Francois-Garrison and Ainslie-McColm
(the latter's paper states within 10 % of the former).
"""

from __future__ import annotations

import contextlib
import dataclasses
from typing import TYPE_CHECKING, Any

import matplotlib as mpl

mpl.use("Agg")
import numpy as np
import pytest

from phonometry import fluids, underwater

if TYPE_CHECKING:
    from contextlib import AbstractContextManager


def _advised(category: type[Warning], match: str) -> AbstractContextManager[object]:
    """``pytest.warns``, or nothing where *match* is empty: a warning is then an error."""
    if match:
        return pytest.warns(category, match=match)
    return contextlib.nullcontext()


def test_spherical_spreading_6db_per_doubling() -> None:
    loss = underwater.spreading_loss([1.0, 10.0, 100.0, 200.0], law="spherical")
    np.testing.assert_allclose(loss, [0.0, 20.0, 40.0, 40.0 + 20.0 * np.log10(2.0)])


def test_cylindrical_spreading_3db_per_doubling() -> None:
    loss = underwater.spreading_loss([100.0, 200.0], law="cylindrical")
    assert loss[1] - loss[0] == pytest.approx(10.0 * np.log10(2.0))


def test_practical_spreading_matches_pieces() -> None:
    r0 = 1000.0
    loss = underwater.spreading_loss(
        [500.0, 1000.0, 4000.0], law="practical", transition_range=r0
    )
    assert loss[0] == pytest.approx(20.0 * np.log10(500.0))  # spherical below R0
    assert loss[1] == pytest.approx(20.0 * np.log10(1000.0))
    assert loss[2] == pytest.approx(20.0 * np.log10(r0) + 10.0 * np.log10(4.0))


def test_practical_requires_transition_range() -> None:
    with pytest.raises(
        ValueError, match=r"'transition_range' is required for the 'practical' law"
    ):
        underwater.spreading_loss([100.0], law="practical")


def test_absorption_refuses_a_state_that_is_not_finite() -> None:
    """The refusal lists the four arguments by name, temperature in Celsius."""
    with pytest.raises(ValueError, match=r"'temperature_c', 'salinity', 'depth'"):
        underwater.seawater_absorption(1000.0, temperature_c=float("inf"))


def test_thorp_absorption_recompute() -> None:
    f_khz = 10.0
    expected = 1.0936 * (
        0.1 * f_khz**2 / (1 + f_khz**2) + 40 * f_khz**2 / (4100 + f_khz**2)
    )
    got = underwater.seawater_absorption(10_000.0, model="thorp")
    assert got == pytest.approx(expected, rel=1e-9)
    assert got == pytest.approx(1.1498, abs=1e-3)


# Francois & Garrison, J. Acoust. Soc. Am. 72 (6), 1982, Part II, Table IV:
# total absorption alpha in dB/km at depth 0, pH 8 (factual reference values,
# transcribed from the printed page and cross-checked by recomputation).
# Points selected to span 0.4 kHz - 1 MHz, -1.8 to 30 degC and both tabulated
# salinities; each entry carries the unit of its last printed digit (ULP) and
# the module agrees within half of it, i.e. to the print's own rounding
# (measured max |dev| 0.45 ULP).
#
# The module implements the ORIGINAL paper's boric-acid factor A1 = (8.86/c)
# x 10^(0.78 pH - 5) (Eq. (10)/Fig. 7); the Medwin & Clay transcription
# prints 8.68 (digit transposition), which sits up to 4.6 ULP below the
# print in the boric-dominated 0.6-30 kHz cells (see docs/ERRATA.md). The
# boric-dominated rows below therefore pin the corrected constant directly.
_FG_TABLE_IV = [
    # (f kHz, T degC, S ppt, alpha dB/km, ULP)
    (0.4, 10.0, 30.0, 0.015, 0.001),
    (2.0, 10.0, 35.0, 0.123, 0.001),  # boric-dominated
    (10.0, 30.0, 35.0, 0.606, 0.001),  # boric-dominated
    (10.0, -1.8, 35.0, 1.36, 0.01),
    (14.0, 20.0, 35.0, 1.29, 0.01),
    (20.0, -1.8, 35.0, 4.40, 0.01),
    (20.0, 10.0, 35.0, 3.35, 0.01),
    (40.0, 4.0, 35.0, 11.5, 0.1),
    (50.0, 20.0, 35.0, 13.0, 0.1),
    (60.0, -1.8, 30.0, 13.6, 0.1),
    (80.0, 16.0, 35.0, 28.6, 0.1),
    (100.0, 0.0, 30.0, 21.0, 0.1),
    (100.0, 10.0, 35.0, 33.6, 0.1),
    (140.0, 25.0, 35.0, 58.4, 0.1),
    (200.0, 0.0, 35.0, 40.6, 0.1),
    (200.0, 30.0, 30.0, 79.3, 0.1),
    (300.0, 10.0, 35.0, 73.1, 0.1),
    (500.0, 10.0, 35.0, 125.0, 1.0),
    (700.0, 4.0, 35.0, 228.0, 1.0),
    (1000.0, 0.0, 30.0, 513.0, 1.0),
    (1000.0, 30.0, 35.0, 344.0, 1.0),
]


@pytest.mark.parametrize(("f_khz", "t", "s", "alpha_ref", "ulp"), _FG_TABLE_IV)
def test_francois_garrison_part2_table_iv_printed_values(
    f_khz: float,
    t: float,
    s: float,
    alpha_ref: float,
    ulp: float,
) -> None:
    got = underwater.seawater_absorption(
        f_khz * 1000.0,
        temperature_c=t,
        salinity=s,
        depth=0.0,
        ph=8.0,
        model="francois-garrison",
    )
    assert got == pytest.approx(alpha_ref, abs=0.5 * ulp)


def test_francois_garrison_recompute() -> None:
    # Independent inline recomputation at 10 kHz, 10 C, 35 ppt, 0 m, pH 8,
    # with the ORIGINAL paper's boric coefficient 8.86 (F&G 1982 Part II,
    # Eq. (10)/Fig. 7; the Medwin & Clay transcription prints 8.68, a digit
    # transposition -- see the note above _FG_TABLE_IV and docs/ERRATA.md).
    f = 10.0
    t, s, z, ph = 10.0, 35.0, 0.0, 8.0
    c = 1412 + 3.21 * t + 1.19 * s + 0.0167 * z
    a1 = (8.86 / c) * 10 ** (0.78 * ph - 5)
    f1 = 2.8 * (s / 35) ** 0.5 * 10 ** (4 - 1245 / (273 + t))
    a2 = 21.44 * (s / c) * (1 + 0.025 * t)
    f2 = 8.17 * 10 ** (8 - 1990 / (273 + t)) / (1 + 0.0018 * (s - 35))
    a3 = 4.937e-4 - 2.59e-5 * t + 9.11e-7 * t**2 - 1.50e-8 * t**3
    expected = (
        a1 * f1 * f**2 / (f**2 + f1**2) + a2 * f2 * f**2 / (f**2 + f2**2) + a3 * f**2
    )
    got = underwater.seawater_absorption(
        10_000.0, temperature_c=t, salinity=s, depth=z, ph=ph, model="francois-garrison"
    )
    assert got == pytest.approx(expected, rel=1e-9)


def test_francois_garrison_and_ainslie_mccolm_agree() -> None:
    # Ainslie-McColm 1998: within 10 % of Francois-Garrison, 100 Hz - 1 MHz.
    freqs = np.array([1e3, 1e4, 1e5, 5e5])
    fg = underwater.seawater_absorption(
        freqs,
        temperature_c=10.0,
        salinity=35.0,
        depth=0.0,
        ph=8.0,
        model="francois-garrison",
    )
    am = underwater.seawater_absorption(
        freqs,
        temperature_c=10.0,
        salinity=35.0,
        depth=0.0,
        ph=8.0,
        model="ainslie-mccolm",
    )
    assert np.all(np.abs(am - fg) <= 0.10 * fg)


def test_ainslie_mccolm_depth_in_km() -> None:
    # Depth enters A-M in km; 1000 m must reduce the MgSO4 term vs the surface.
    shallow = underwater.seawater_absorption(
        50_000.0, depth=0.0, model="ainslie-mccolm"
    )
    deep = underwater.seawater_absorption(
        50_000.0, depth=1000.0, model="ainslie-mccolm"
    )
    assert deep < shallow


def test_unknown_absorption_model_rejected() -> None:
    with pytest.raises(ValueError, match=r"'model' must be one of"):
        underwater.seawater_absorption(1000.0, model="fisher-simmons")


def test_propagation_loss_is_spreading_plus_absorption() -> None:
    res = underwater.propagation_loss(
        [100.0, 1000.0, 10000.0],
        10_000.0,
        law="spherical",
        temperature_c=10.0,
        salinity=35.0,
        depth=0.0,
        model="francois-garrison",
    )
    assert isinstance(res, underwater.PropagationLossResult)
    alpha = underwater.seawater_absorption(
        10_000.0,
        temperature_c=10.0,
        salinity=35.0,
        depth=0.0,
        model="francois-garrison",
    )
    expected = 20.0 * np.log10(res.range_m) + alpha * (res.range_m / 1000.0)
    np.testing.assert_allclose(res.pl, expected, rtol=1e-9)
    np.testing.assert_allclose(res.spreading + res.absorption, res.pl)
    assert res.absorption_db_per_km == pytest.approx(alpha)


def test_propagation_loss_rejects_nonpositive_range() -> None:
    with pytest.raises(ValueError, match=r"'range_m' must be strictly positive"):
        underwater.propagation_loss([0.0, 100.0], 1000.0)


_PER_RANGE = "one value per range"
_ONE_AXIS = "must have one axis"


def test_propagation_loss_curves_must_run_over_one_range_axis() -> None:
    """The three terms are refused unless they run over the same ranges.

    All three are drawn against ``range_m``, so a length disagreement does
    reach the figure -- as matplotlib's "x and y must have same first
    dimension" and two bare shapes, which name neither field and come from
    the drawing rather than from the result. An extra axis is the silent one:
    an ``(n, 2)`` column carries one value per range by every count, and
    matplotlib draws both of its columns under a legend row printed twice.
    """
    good = underwater.propagation_loss([100.0, 200.0, 400.0, 800.0], 1000.0)
    cases = (
        ("range_m", good.range_m[:-1], _PER_RANGE),
        ("pl", good.pl[:-1], _PER_RANGE),
        ("pl", np.append(good.pl, 0.0), _PER_RANGE),
        ("spreading", good.spreading[:1], _PER_RANGE),
        ("absorption", np.append(good.absorption, 0.0), _PER_RANGE),
        ("range_m", np.column_stack([good.range_m] * 2), _ONE_AXIS),
        ("pl", np.column_stack([good.pl] * 2), _ONE_AXIS),
        ("spreading", np.column_stack([good.spreading] * 2), _ONE_AXIS),
        ("absorption", np.column_stack([good.absorption] * 2), _ONE_AXIS),
    )
    for field, value, fragment in cases:
        changes: dict[str, Any] = {field: value}
        with pytest.raises(ValueError, match=rf"'{field}'.*{fragment}"):
            dataclasses.replace(good, **changes)


def test_propagation_loss_rejects_a_grid_of_ranges() -> None:
    # A 2-D range grid passes the finite/positive input check and would reach
    # the figure as nine lines under three legend labels, each joining ranges
    # that are not neighbours.
    grid = np.array([[100.0, 200.0, 400.0], [1000.0, 2000.0, 4000.0]])
    with pytest.raises(ValueError, match=rf"'range_m' {_ONE_AXIS}"):
        underwater.propagation_loss(grid, 1000.0)


def test_propagation_loss_plot_smoke() -> None:
    res = underwater.propagation_loss(np.linspace(10.0, 10000.0, 50), 12_000.0)
    assert res.plot() is not None


def test_ainslie_mccolm_table_i_oceans_within_ten_percent_of_fg() -> None:
    # Ainslie & McColm 1998 Table I reference oceans: the paper's Fig. 2 claim
    # (simplified formula within 10 % of Francois-Garrison) holds across
    # 100 Hz - 1 MHz for all four (measured headroom >= 1.65 %).
    oceans = [  # (pH, S, T, z_km)
        (7.7, 34.0, 4.0, 1.0),  # Pacific
        (8.2, 40.0, 22.0, 0.2),  # Red Sea
        (8.2, 30.0, -1.5, 0.0),  # Arctic
        (7.9, 8.0, 4.0, 0.0),  # Baltic
    ]
    f = np.logspace(2, 6, 200)
    for ph_v, s, t, z_km in oceans:
        # The Baltic is outside the salinities Francois & Garrison measured.
        with _advised(
            fluids.FluidWarning, "a salinity of 30 to 41" if s < 30.0 else ""
        ):
            fg = underwater.seawater_absorption(
                f,
                temperature_c=t,
                salinity=s,
                depth=z_km * 1000.0,
                ph=ph_v,
                model="francois-garrison",
            )
        am = underwater.seawater_absorption(
            f,
            temperature_c=t,
            salinity=s,
            depth=z_km * 1000.0,
            ph=ph_v,
            model="ainslie-mccolm",
        )
        assert float(np.max(np.abs(am - fg) / fg)) <= 0.10, (ph_v, s, t, z_km)


def test_ainslie_mccolm_book_spot_value_300hz() -> None:
    # Ainslie, Principles of Sonar Performance Modelling (Springer, 2010):
    # the passive worked example of Sec. 3.2.3.8 quotes the seawater
    # absorption at its 300 Hz tonal as 0.0086 dB/km (footnote, p. 78),
    # computed for the book's representative conditions T = 10 C, S = 35,
    # z = 0, pH = 8 (pp. 28-29). The book prints two significant figures
    # (exact Ainslie-McColm value 0.00858 dB/km), so 1e-4 dB/km covers the
    # rounding.
    alpha = underwater.seawater_absorption(
        300.0,
        temperature_c=10.0,
        salinity=35.0,
        depth=0.0,
        ph=8.0,
        model="ainslie-mccolm",
    )
    assert alpha == pytest.approx(0.0086, abs=1e-4)


# The conditions each model states for itself. Francois & Garrison (1982), Part II:
# to 1 MHz and 5000 m (printed p. 1889), measured from -2 degC to 30 degC and at
# salinities of 30 to 41 (printed p. 1888). Ainslie & McColm (1998), printed
# p. 1671: 100 Hz to 1 MHz, -6 degC to 35 degC, salinity 5 to 50, pH 7.7 to 8.3 and
# 7 km. Thorp: "below 50 kHz" (Etter 2003, printed p. 80, Eq. (3.8)).
_FG = "francois-garrison"
_AM = "ainslie-mccolm"


@pytest.mark.parametrize(
    ("model", "asked", "named"),
    [
        (
            _FG,
            {"frequency_hz": 1.1e6},
            r"frequency of .* 1000000 Hz \(asked for 1100000",
        ),
        (_FG, {"temperature_c": -2.1}, r"-2 to 30 degC \(asked for -2\.1 degC\)"),
        (_FG, {"temperature_c": 30.1}, r"-2 to 30 degC \(asked for 30\.1 degC\)"),
        (_FG, {"salinity": 29.0}, r"salinity of 30 to 41 \(asked for 29\)"),
        (_FG, {"salinity": 42.0}, r"salinity of 30 to 41 \(asked for 42\)"),
        (_FG, {"depth": 5001.0}, r"0 to 5000 m \(asked for 5001 m\)"),
        (_AM, {"frequency_hz": 1.1e6}, r"1000000 Hz \(asked for 1100000 Hz\)"),
        (_AM, {"temperature_c": 36.0}, r"-6 to 35 degC \(asked for 36 degC\)"),
        (_AM, {"salinity": 4.0}, r"salinity of 5 to 50 \(asked for 4\)"),
        (_AM, {"depth": 7001.0}, r"0 to 7000 m \(asked for 7001 m\)"),
        (_AM, {"ph": 7.6}, r"pH of 7\.7 to 8\.3 \(asked for 7\.6\)"),
        ("thorp", {"frequency_hz": 5e4}, r"below 50000 Hz \(asked for 50000 Hz\)"),
        ("thorp", {"frequency_hz": 2e5}, r"below 50000 Hz \(asked for 200000 Hz\)"),
    ],
)
def test_absorption_outside_what_its_model_covers_warns_once(
    model: str, asked: dict[str, float], named: str
) -> None:
    with pytest.warns(fluids.FluidWarning, match=named) as caught:
        value = underwater.seawater_absorption(
            **{"frequency_hz": 1e3, "model": model, **asked}
        )
    assert len(caught) == 1
    assert value > 0.0


@pytest.mark.parametrize(
    ("model", "low", "high"),
    [
        (
            _FG,
            {"temperature_c": -2.0, "salinity": 30.0, "depth": 0.0},
            {"temperature_c": 30.0, "salinity": 41.0, "depth": 5000.0},
        ),
        (
            _AM,
            {"temperature_c": -6.0, "salinity": 5.0, "depth": 0.0, "ph": 7.7},
            {"temperature_c": 35.0, "salinity": 50.0, "depth": 7000.0, "ph": 8.3},
        ),
    ],
)
def test_absorption_at_the_printed_ends_is_silent(
    model: str, low: dict[str, float], high: dict[str, float]
) -> None:
    # A warning is an error in this suite, so the calls are the check.
    for water in (low, high):
        assert np.all(
            underwater.seawater_absorption([10.0, 100.0, 1e6], model=model, **water) > 0
        )


# Francois & Garrison (1982), Part I, printed p. 906: "for the higher frequencies
# (f > 500 kHz), the limits of reliability for the equation are T = 0-30 degC,
# S = 0-40 permille, and D = 0-10 000 m".
@pytest.mark.parametrize(
    "water",
    [{"salinity": 0.0}, {"salinity": 8.0}, {"depth": 6000.0}, {"depth": 10_000.0}],
)
def test_francois_garrison_holds_in_fresher_and_deeper_water_above_500_khz(
    water: dict[str, float],
) -> None:
    # A warning is an error in this suite, so the call above 500 kHz is the check.
    assert np.all(underwater.seawater_absorption([5.01e5, 6e5, 1e6], **water) > 0.0)
    # One frequency at or under it, and the water is outside for that one.
    for f in (5e5, [1e5, 6e5]):
        with pytest.warns(fluids.FluidWarning, match="30 to 41|0 to 5000 m") as caught:
            underwater.seawater_absorption(f, **water)
        assert len(caught) == 1


@pytest.mark.parametrize(
    ("water", "named"),
    [
        ({"salinity": 42.0}, r"500 kHz a salinity of 0 to 40 \(asked for 42\)"),
        ({"depth": 10_001.0}, r"0 to 10000 m \(asked for 10001 m\)"),
        ({"temperature_c": 31.0}, r"-2 to 30 degC \(asked for 31 degC\), or"),
        # In one range by each of its two values and in neither by both: the
        # water of Part II is the only one below 0 degC or over a salinity of
        # 40, and that of Part I the only one fresher than 30 or below 5000 m.
        (
            {"temperature_c": -1.0, "depth": 6000.0},
            r"0 to 5000 m \(asked for 6000 m\), or above 500 kHz a temperature "
            r"of 0 to 30 degC \(asked for -1 degC\)",
        ),
        (
            {"temperature_c": -1.0, "salinity": 10.0},
            r"30 to 41 \(asked for 10\), or above 500 kHz a temperature of 0 to 30",
        ),
        (
            {"salinity": 40.5, "depth": 6000.0},
            r"0 to 5000 m \(asked for 6000 m\), or above 500 kHz a salinity of 0 to 40",
        ),
    ],
)
def test_francois_garrison_above_500_khz_has_limits_too(
    water: dict[str, float], named: str
) -> None:
    with pytest.warns(fluids.FluidWarning, match=named) as caught:
        underwater.seawater_absorption(6e5, **water)
    assert len(caught) == 1


@pytest.mark.parametrize("water", [{"temperature_c": -1.0}, {"salinity": 40.5}])
def test_francois_garrison_keeps_its_first_range_above_500_khz(
    water: dict[str, float],
) -> None:
    # Part II (printed p. 1889) takes its range to 1 MHz. A warning is an error
    # in this suite, so the call is the check.
    assert underwater.seawater_absorption(6e5, **water) > 0.0


def test_a_frequency_over_1_mhz_is_the_only_one_named_in_water_of_the_high_range() -> (
    None
):
    with pytest.warns(fluids.FluidWarning, match="1000000 Hz") as caught:
        underwater.seawater_absorption(1.5e6, salinity=10.0)
    (only,) = caught
    assert "salinity" not in str(only.message)


def test_thorp_below_its_limit_is_silent() -> None:
    assert underwater.seawater_absorption(49_999.0, model="thorp") > 0.0


def test_absorption_names_every_condition_left_in_one_warning() -> None:
    with pytest.warns(fluids.FluidWarning) as caught:
        underwater.seawater_absorption([1e3, 2e6], temperature_c=35.0, salinity=8.0)
    (only,) = caught
    for name in ("frequency", "temperature", "salinity"):
        assert name in str(only.message)
    assert "depth" not in str(only.message)


def test_propagation_loss_passes_the_absorption_warning_on_once() -> None:
    with pytest.warns(fluids.FluidWarning, match="below 50000 Hz") as caught:
        underwater.propagation_loss(np.linspace(10.0, 1000.0, 50), 2e5, model="thorp")
    assert len(caught) == 1


def test_a_refused_absorption_does_not_warn_first() -> None:
    with pytest.raises(ValueError, match="'frequency_hz'"):
        underwater.seawater_absorption(-1.0, temperature_c=60.0)
