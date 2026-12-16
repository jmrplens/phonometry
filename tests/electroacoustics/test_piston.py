#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Tests for the baffled circular piston (Beranek & Mellow 2e, §4.19 / §13.7).

Oracles are the exact closed forms (``R1 = 1 - 2 J1(x)/x``, ``X1 = 2 H1(x)/x``
with ``x = 2ka``), their low- and high-frequency limits (Eqs. (13.117),
(13.118), PDF page 635, printed p. 635; radiation mass Eq. (4.151), PDF page
205, printed p. 200), the first directivity null at the first zero of ``J1``
(3.8317), and the half-space baffle directivity index of 3.01 dB at
``ka -> 0``. Point values were cross-checked against scipy in the source
extraction. The directivity index, which the library takes in closed form from
Eq. (4.143), is held to the hemisphere integral of Eq. (4.142), both on PDF
page 197, printed p. 192, summed by an adaptive quadrature that shares no code
with it.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest
from scipy import integrate, special

from phonometry import electroacoustics

#: First zero of the Bessel function J1, where the first directivity null of
#: the baffled piston sits (``ka sin theta``, Beranek & Mellow).
J1_FIRST_ZERO = float(special.jn_zeros(1, 1)[0])


def test_resistance_reactance_closed_form() -> None:
    x = np.array([0.1, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 10.0])
    assert np.allclose(
        electroacoustics.piston_resistance(x), 1.0 - 2.0 * special.j1(x) / x
    )
    assert np.allclose(
        electroacoustics.piston_reactance(x), 2.0 * special.struve(1, x) / x
    )


def test_digitized_reference_points() -> None:
    # Points verified from Eqs. (13.117)/(13.118) in the source extraction.
    ref = {
        0.1: (0.001249, 0.042413),
        1.0: (0.119899, 0.396915),
        3.0: (0.773961, 0.680073),
        5.0: (1.131032, 0.323125),
        10.0: (0.991305, 0.178366),
    }
    for x, (r1, x1) in ref.items():
        assert electroacoustics.piston_resistance(x) == pytest.approx(r1, abs=1e-5)
        assert electroacoustics.piston_reactance(x) == pytest.approx(x1, abs=1e-5)


def test_low_frequency_limits() -> None:
    # R1 -> (ka)^2/2 = x^2/8 and X1 -> (8/3pi) ka = (4/3pi) x as x -> 0.
    x = 1e-3
    assert electroacoustics.piston_resistance(x) == pytest.approx(x**2 / 8.0, rel=1e-4)
    assert electroacoustics.piston_reactance(x) == pytest.approx(
        4.0 / (3.0 * math.pi) * x, rel=1e-4
    )


def test_high_frequency_limit_resistive() -> None:
    # R1 -> 1 and X1 -> 0 at large x: Z_r -> rho c S (purely resistive).
    assert electroacoustics.piston_resistance(80.0) == pytest.approx(1.0, abs=0.02)
    assert abs(electroacoustics.piston_reactance(80.0)) < 0.05


def test_zero_argument_regular() -> None:
    assert electroacoustics.piston_resistance(0.0) == 0.0
    assert electroacoustics.piston_reactance(0.0) == 0.0
    assert not np.any(
        np.isnan(electroacoustics.piston_resistance(np.array([0.0, 1.0])))
    )


def test_directivity_onaxis_and_first_null() -> None:
    assert electroacoustics.piston_directivity(5.0, 0.0) == pytest.approx(1.0)
    ka = 6.0
    theta_null = math.asin(J1_FIRST_ZERO / ka)
    assert abs(electroacoustics.piston_directivity(ka, theta_null)) < 1e-9
    # No null exists when ka < first zero of J1.
    theta = np.linspace(0.0, math.pi / 2, 200)
    assert np.min(np.abs(electroacoustics.piston_directivity(3.0, theta))) > 0.1


def test_radiation_mass_coefficient() -> None:
    a, rho = 0.12, 1.206
    res = electroacoustics.radiating_piston(a, [100.0], density=rho)
    assert res.radiation_mass == pytest.approx(8.0 * rho * a**3 / 3.0)


def test_radiation_reactance_tends_to_mass_times_omega() -> None:
    # At low ka the mechanical reactance rho c S X1 = omega M_r.
    a = 0.05
    res = electroacoustics.radiating_piston(
        a, [20.0], density=1.206, speed_of_sound=343.0
    )
    omega = 2.0 * math.pi * 20.0
    assert res.radiation_reactance[0] == pytest.approx(
        omega * res.radiation_mass, rel=2e-3
    )


def test_directivity_index_half_space_limit() -> None:
    # DI -> 10 log10(2) = 3.01 dB as ka -> 0 (radiation into the half-space).
    res = electroacoustics.radiating_piston(0.01, [1.0])
    assert res.directivity_index[0] == pytest.approx(3.0103, abs=1e-3)


def test_directivity_index_matches_the_hemisphere_integral() -> None:
    # Eq. (4.142) of Beranek & Mellow 2e: Q = 2 / int_0^(pi/2) D^2 sin(theta),
    # summed by QUADPACK on its own Bessel calls, against the closed form
    # Q = (ka)^2 / R1(2ka) of Eq. (4.143) the library evaluates. The range runs
    # from the ka of the conformance row (a = 0.01 m at 1 Hz) to ka = 100,
    # where the main lobe is 2.2 degrees wide.
    c, a = 343.0, 0.01
    ka = np.geomspace(1.8e-4, 100.0, 40)
    result = electroacoustics.radiating_piston(
        a, ka * c / (2.0 * math.pi * a), speed_of_sound=c
    )

    def integrand(theta: float, ka_value: float) -> float:
        u = ka_value * math.sin(theta)
        d = 2.0 * special.j1(u) / u if u > 0.0 else 1.0
        return d * d * math.sin(theta)

    for i, ka_value in enumerate(result.ka):
        integral, abserr = integrate.quad(
            integrand,
            0.0,
            0.5 * math.pi,
            args=(ka_value,),
            epsabs=0.0,
            epsrel=1e-13,
            limit=400,
        )
        expected = 10.0 * math.log10(2.0 / integral)
        # The quadrature's own error bound carried into dB, plus eight
        # roundings of the level itself: at most 4e-13 dB over this range,
        # where a 2001-point trapezoid is 2.2e-7 dB high at the smallest ka
        # and 1.1e-3 dB high at the largest.
        tolerance = 10.0 * math.log10(math.e) * abserr / integral + 8.0 * float(
            np.spacing(expected)
        )
        assert abs(result.directivity_index[i] - expected) <= tolerance, ka_value


def test_directivity_index_is_exactly_the_half_space_value_at_vanishing_ka() -> None:
    # Q = 2 at ka = 0: the series of R1(2ka) / (ka)^2 starts at 1/2, so a ka
    # whose square vanishes beside 1/2 gives 10 lg 2 with no quotient 0 / 0.
    result = electroacoustics.radiating_piston(1e-12, [1e-3, 1.0])
    assert np.all(np.isfinite(result.directivity_index))
    np.testing.assert_allclose(
        result.directivity_index, 10.0 * math.log10(2.0), rtol=0.0, atol=1e-15
    )


def test_resistance_keeps_its_digits_at_small_argument() -> None:
    # R1(x) = x^2/8 - x^4/192 + x^6/9216 - ..., the series of J1 in
    # Eq. (A2.71). At x <= 3.7e-4 the third term is below 2e-17 of the first,
    # so the two-term sum is R1 to the last bit; 1 - 2 J1(x)/x was 1.3e-8 off
    # at x = 3.66e-4 and came out negative at x = 1e-8.
    x = np.array([1e-8, 1e-6, 1e-4, 3.66e-4])
    expected = x**2 / 8.0 - x**4 / 192.0
    np.testing.assert_allclose(
        electroacoustics.piston_resistance(x), expected, rtol=4e-16, atol=0.0
    )


def test_directivity_index_high_ka() -> None:
    # DI -> 20 log10(ka) at high ka (Q = (ka)^2).
    a, f, c = 1.0, 5000.0, 343.0
    res = electroacoustics.radiating_piston(a, [f], speed_of_sound=c)
    ka = 2.0 * math.pi * f * a / c
    assert res.directivity_index[0] == pytest.approx(20.0 * math.log10(ka), abs=0.3)


def test_result_shapes_and_plot() -> None:
    res = electroacoustics.radiating_piston(
        0.1, [100.0, 1000.0], angles_rad=[0.0, 0.3, 0.6]
    )
    assert isinstance(res, electroacoustics.RadiatingPistonResult)
    assert res.directivity is not None
    assert res.directivity.shape == (2, 3)
    assert res.ka.shape == (2,)
    import matplotlib as mpl

    mpl.use("Agg")
    ax = res.plot()
    assert ax.get_ylabel()


def test_a_directivity_index_column_of_another_length_is_refused() -> None:
    """The per-frequency quantities are one table, and the data sheet reads it
    by position.

    ``loudspeaker_characteristics`` locates the polar frequency it was asked
    for in ``frequencies`` alone, then indexes ``directivity_index`` and
    ``directivity`` with that position; neither length is checked anywhere
    downstream. A directivity index column one short slides every entry up by
    one, and the IEC 60268-5 sheet prints the index of the next frequency under
    the stated one: 15.19 dB at 800 Hz for the piston below, whose index there
    is 4.56 dB.
    """
    result = electroacoustics.radiating_piston(
        0.1,
        [200.0, 800.0, 3200.0, 6400.0],
        angles_rad=np.radians(np.linspace(-90.0, 90.0, 37)),
    )
    one_frequency_short = result.directivity_index[1:]
    with pytest.raises(ValueError, match=r"'directivity_index' \(3\).*per frequency"):
        dataclasses.replace(result, directivity_index=one_frequency_short)


def test_a_non_finite_directivity_pattern_is_refused() -> None:
    """One NaN poisons the peak the geometry drawing scales the lobe by, its
    ``> 0`` gate turns False, and the requested lobe disappears from an
    otherwise complete baffled-piston figure.

    ``piston_directivity`` patches the on-axis 0/0 to its limit, so no
    producer emits a non-finite pattern.
    """
    result = electroacoustics.radiating_piston(
        0.1, [200.0, 800.0], angles_rad=np.radians(np.linspace(-90.0, 90.0, 37))
    )
    assert result.directivity is not None
    poisoned = result.directivity.copy()
    poisoned[0, 10] = np.nan
    with pytest.raises(
        ValueError, match="'directivity' must contain only finite values"
    ):
        dataclasses.replace(result, directivity=poisoned)


def test_a_non_finite_angle_grid_is_refused() -> None:
    result = electroacoustics.radiating_piston(
        0.1, [200.0, 800.0], angles_rad=np.radians(np.linspace(-90.0, 90.0, 37))
    )
    assert result.angles_rad is not None
    poisoned = result.angles_rad.copy()
    poisoned[3] = np.inf
    with pytest.raises(
        ValueError, match="'angles_rad' must contain only finite values"
    ):
        dataclasses.replace(result, angles_rad=poisoned)


def test_a_non_numeric_angle_grid_is_refused_by_name() -> None:
    """An angle grid of strings passes every rank and length check, and
    reaches ``np.isfinite`` as a ``TypeError`` from inside numpy that names
    neither the field nor the result it belongs to.
    """
    result = electroacoustics.radiating_piston(
        0.1, [200.0, 800.0], angles_rad=np.radians(np.linspace(-90.0, 90.0, 37))
    )
    assert result.angles_rad is not None
    lettered = np.array(["bad"] * result.angles_rad.size, dtype=object)
    with pytest.raises(
        TypeError, match="RadiatingPistonResult: 'angles_rad' must be numeric"
    ):
        dataclasses.replace(result, angles_rad=lettered)


def test_directivity_pattern_result_and_properties() -> None:
    # Default grid is 361 points over the front hemisphere -90 deg .. +90 deg.
    res = electroacoustics.piston_directivity_pattern([3.0, 8.0])
    assert res.angles_rad.size == 361
    assert isinstance(res, electroacoustics.PistonDirectivity)
    assert res.ka.shape == (2,)
    assert res.directivity.shape == (2, res.angles_rad.size)
    assert res.directivity_db.shape == res.directivity.shape
    # D = 1 (0 dB) on axis (theta = 0) for every ka.
    i0 = int(np.argmin(np.abs(res.angles_rad)))
    assert np.allclose(res.directivity[:, i0], 1.0)
    assert np.allclose(res.directivity_db[:, i0], 0.0)
    # dB echoes the linear directivity: 20 log10 |D|.
    assert np.allclose(
        res.directivity_db, 20.0 * np.log10(np.abs(res.directivity)), atol=1e-9
    )


def test_directivity_pattern_first_null() -> None:
    # First null at ka sin(theta) = 3.8317 (the first zero of J1); it exists
    # only once ka > 3.8317. Sample the exact null angle for ka = 6.
    ka = 6.0
    theta_null = math.asin(J1_FIRST_ZERO / ka)
    res = electroacoustics.piston_directivity_pattern(
        [ka], angles_rad=[0.0, theta_null]
    )
    assert abs(res.directivity[0, 1]) < 1e-9
    assert res.directivity_db[0, 1] < -120.0
    # No null for a scalar ka below the first zero of J1.
    below = electroacoustics.piston_directivity_pattern(3.0)
    assert np.min(np.abs(below.directivity)) > 0.1


def test_directivity_pattern_plot() -> None:
    import matplotlib as mpl

    mpl.use("Agg")
    res = electroacoustics.piston_directivity_pattern([2.0, 5.0, 10.0])
    ax = res.plot()
    # A polar axes carrying one curve per ka value.
    assert ax.name == "polar"
    assert len(ax.lines) == 3
    assert "piston directivity" in ax.get_title()
    with pytest.raises(ValueError, match="Unknown language"):
        res.plot(language="xx")


def test_directivity_pattern_plot_kwargs_single_ka_only() -> None:
    # User plot kwargs restyle a single-ka curve, but are ignored for a
    # multi-ka family: one color/label would collapse the per-curve styling.
    import matplotlib as mpl

    mpl.use("Agg")
    single = electroacoustics.piston_directivity_pattern(5.0)
    ax = single.plot(color="crimson", label="mine")
    assert ax.lines[0].get_color() == "crimson"
    assert ax.lines[0].get_label() == "mine"

    family = electroacoustics.piston_directivity_pattern([2.0, 5.0, 10.0])
    ax_family = family.plot(color="crimson")
    colors = {line.get_color() for line in ax_family.lines}
    assert "crimson" not in colors
    assert len(colors) == 3


def test_directivity_pattern_plot_rejects_a_cartesian_axes() -> None:
    # The drawer calls polar-only methods; a plain axes must be refused by
    # name, not left to die in matplotlib's AttributeError.
    import matplotlib as mpl

    mpl.use("Agg")
    import matplotlib.pyplot as plt

    res = electroacoustics.piston_directivity_pattern([1.0, 3.0])
    _fig, cartesian = plt.subplots()
    with pytest.raises(ValueError, match="'ax' must be a polar axes"):
        res.plot(ax=cartesian)
    plt.close("all")


def test_a_pattern_matrix_with_a_surplus_row_is_refused() -> None:
    """The matrix rows and the ``ka`` values are one enumeration, and only the
    surplus is quiet.

    :meth:`plot` loops over ``ka`` and draws row ``i`` as the pattern of
    ``ka[i]``. A missing row runs that loop off the end, as numpy's "index 2 is
    out of bounds for axis 0 with size 2", and a column count that disagrees
    with ``angles_rad`` is refused by matplotlib; both name no field, but both are
    heard. A surplus row is not: the loop stops at the last ``ka``, so the
    third pattern of a two-``ka`` bundle reaches neither the figure nor the
    legend.
    """
    result = electroacoustics.piston_directivity_pattern([1.0, 3.0, 8.0])
    two_of_the_three_ka = result.ka[:2]
    with pytest.raises(ValueError, match=r"'directivity' \(3\).*per pattern"):
        dataclasses.replace(result, ka=two_of_the_three_ka)


def test_directivity_pattern_validation() -> None:
    # Build the arguments up front so only the throwing call sits in each block.
    ka_one = [1.0]
    infinite_angles = [np.inf]
    empty_ka = np.empty(0)
    with pytest.raises(ValueError, match="'ka' must be non-negative"):
        electroacoustics.piston_directivity_pattern(-1.0)
    with pytest.raises(ValueError, match="'angles_rad' must be finite"):
        electroacoustics.piston_directivity_pattern(ka_one, angles_rad=infinite_angles)
    with pytest.raises(ValueError, match="'ka' must be a non-empty"):
        electroacoustics.piston_directivity_pattern(empty_ka)


def test_directivity_rejects_mismatched_shapes() -> None:
    # A shape mismatch used to surface as numpy's broadcast message, which
    # names neither argument.
    three_ka = np.array([1.0, 2.0, 3.0])
    two_angles = np.array([0.1, 0.2])
    with pytest.raises(ValueError, match="'ka' and 'theta' must broadcast together"):
        electroacoustics.piston_directivity(three_ka, two_angles)


def test_validation() -> None:
    with pytest.raises(ValueError, match="'radius' must be positive"):
        electroacoustics.radiating_piston(-1.0, [100.0])
    with pytest.raises(ValueError, match="'frequencies' must be positive"):
        electroacoustics.radiating_piston(0.1, [0.0])
    with pytest.raises(ValueError, match="'x' must be non-negative"):
        electroacoustics.piston_resistance(-1.0)
