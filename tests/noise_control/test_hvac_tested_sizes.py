#  Copyright (c) 2026. Jose Manuel Requena Plens
"""The sizes the duct tables and regressions of hvac were drawn from.

Every span below is read from the page of the source that prints it and is
written here again in that source's own units, inches and feet included, so
that nothing is taken back from the library:

- Long, Architectural Acoustics (2nd ed.), Section 14.1: Eq. 14.12, PDF page
  536 (printed p. 535); Eq. 14.13, PDF page 537 (printed p. 536); Eq. 14.15,
  PDF page 538 (printed p. 537); Table 14.4, PDF pages 539 and 540 (printed
  pp. 538 and 539).
- ASHRAE HVAC Applications (2019), Chapter 49: Table 10, PDF page 899 (printed
  p. 49.15); Tables 20 and 21, PDF pages 907 and 908 (printed pp. 49.23 and
  49.24).
- Bies, Hansen and Howard (5th ed.), Table 8.14, PDF page 530 (printed p. 501).
- VDI 2081-1:2001: Figures 13 and 14 (p. 25), 17 and 18 (p. 29), Table 5
  (p. 37) and Figure 28 (p. 41).
"""

from __future__ import annotations

import warnings
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
import pytest

from phonometry.noise_control import hvac

if TYPE_CHECKING:
    from collections.abc import Callable

    from phonometry.noise_control.hvac import HVACSpectrumResult

_IN = 0.0254
_FT = 0.3048


def _advisories(call: Callable[[], object]) -> list[str]:
    """The text of every HVACWarning one call gives."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        call()
    assert all(item.category is hvac.HVACWarning for item in caught)
    return [str(item.message) for item in caught]


def _rectangular(width: float, height: float, lining: float) -> HVACSpectrumResult:
    return hvac.lined_rectangular_duct_attenuation(None, width, height, 1.5, lining)


def _circular(diameter: float, lining: float) -> HVACSpectrumResult:
    return hvac.lined_circular_duct_attenuation(None, diameter, 3.0, lining)


def _flexible(diameter: float, length: float) -> HVACSpectrumResult:
    return hvac.flexible_duct_insertion_loss(None, diameter, length)


def _open_end(
    diameter: float,
    bands: tuple[float, ...] = (63.0, 125.0),
    termination: Literal["flush", "free"] = "flush",
) -> HVACSpectrumResult:
    return hvac.end_reflection_loss(
        bands, diameter, termination=termination, method="bies"
    )


def _slot(aspect_ratio: float) -> HVACSpectrumResult:
    return hvac.end_reflection_loss(
        [1000.0], 0.2, method="vdi2081", aspect_ratio=aspect_ratio
    )


def _splitters(
    airways: float | list[float], thickness: float, height: float = 0.6
) -> HVACSpectrumResult:
    return hvac.splitter_silencer_insertion_loss(
        height, 1.5, airways, thickness, frequencies=None
    )


def _fan(relative_flow: float) -> HVACSpectrumResult:
    return hvac.fan_sound_power(
        4.0,
        model="vdi2081",
        fan_total_pressure_pa=600.0,
        assembly="rr",
        fan_speed_rpm=1250.0,
        relative_flow=relative_flow,
    )


def _branch(velocity_ratio: float, rounding_ratio: float = 0.0) -> HVACSpectrumResult:
    return hvac.flow_noise_bend(
        [500.0],
        4.0,
        0.02,
        0.16,
        model="vdi2081",
        branch_diameter_m=0.16,
        approach_velocity=4.0 * velocity_ratio,
        rounding_ratio=rounding_ratio,
    )


def _straight(diameter: float) -> HVACSpectrumResult:
    return hvac.unlined_circular_duct_attenuation(
        None, 2.0, diameter_m=diameter, model="vdi2081"
    )


# ---------------------------------------------------------------------------
# Inside the span: the numbers ASHRAE prints, and no advisory
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("diameter_mm", "lining_mm", "printed"),
    [
        (150.0, 25.0, (4, 6, 9, 12, 22, 23, 20, 13)),
        (200.0, 25.0, (3, 5, 9, 15, 22, 22, 18, 12)),
        (250.0, 25.0, (2, 4, 8, 15, 22, 20, 16, 12)),
        (1370.0, 25.0, (0, 0, 1, 4, 1, 2, 3, 3)),
        (1520.0, 25.0, (0, 0, 0, 0, 1, 1, 1, 1)),
        (150.0, 50.0, (6, 8, 14, 22, 22, 23, 20, 13)),
        (200.0, 50.0, (5, 7, 13, 22, 22, 22, 18, 12)),
        (250.0, 50.0, (4, 7, 13, 22, 22, 20, 16, 11)),
        (1370.0, 50.0, (0, 1, 6, 11, 1, 2, 3, 2)),
        (1520.0, 50.0, (0, 0, 5, 8, 1, 1, 0, 0)),
    ],
)
def test_lined_circular_duct_reads_the_rows_ashrae_keeps_from_before(
    diameter_mm: float, lining_mm: float, printed: tuple[int, ...]
) -> None:
    """ASHRAE Chapter 49, Tables 20 and 21: insertion loss of 3 m, whole dB.

    Page 49.23 says where each row comes from. Those under 305 mm and over
    1220 mm were taken from previous editions of the handbook. All ten are
    read here, inside the span of Long Eq. 14.13 and with no advisory: a warning
    is an error of the test run. Those from 300 mm to
    1220 mm are later measurements (research project RP-1408, a liner of
    64 kg/m3) and are no check of the regression: over 3 m they print up to
    25 dB more, 46 dB against 21.5 dB at 1 kHz for 300 mm and 50 mm of lining.

    One band of the ten rows stands apart. At 500 Hz the 150 mm duct with 25 mm
    of lining is printed 12 dB, under the 15 dB of the 200 mm and the 250 mm
    ones, and the regression gives 14.9 dB.
    """
    values = _circular(diameter_mm / 1000.0, lining_mm / 1000.0).values
    tolerance = np.full(8, 1.1)
    if (diameter_mm, lining_mm) == (150.0, 25.0):
        tolerance[3] = 3.0
    assert np.all(np.abs(values - np.array(printed)) <= tolerance)


@pytest.mark.parametrize(
    "call",
    [
        pytest.param(lambda: _rectangular(8 * _IN, 8 * _IN, 1 * _IN), id="8 in square"),
        pytest.param(lambda: _rectangular(0.2, 0.2, 0.025), id="200 mm square"),
        # P/S = 14 ft over 12 ft2, the 1.1667 ft^-1 of the page.
        pytest.param(lambda: _rectangular(4 * _FT, 3 * _FT, 0.052), id="4 x 3 ft"),
        pytest.param(lambda: _circular(6 * _IN, 1 * _IN), id="6 in, 1 in"),
        pytest.param(lambda: _circular(0.15, 0.025), id="150 mm, 25 mm"),
        pytest.param(lambda: _circular(60 * _IN, 3 * _IN), id="60 in, 3 in"),
        pytest.param(lambda: _flexible(0.1, 0.9), id="100 mm, 0.9 m"),
        pytest.param(lambda: _flexible(4 * _IN, 3 * _FT), id="4 in, 3 ft"),
        pytest.param(lambda: _flexible(16 * _IN, 12 * _FT), id="16 in, 12 ft"),
        pytest.param(lambda: _flexible(0.406, 3.7), id="406 mm, 3.7 m"),
        pytest.param(lambda: _open_end(0.15), id="150 mm open end"),
        pytest.param(lambda: _open_end(1.83), id="1830 mm open end"),
        pytest.param(lambda: _open_end(0.15, (62.5, 2000.0)), id="exact octaves"),
        pytest.param(lambda: _splitters(0.15, 4 * _IN), id="4 in splitter"),
        pytest.param(lambda: _splitters(0.15, 0.05), id="50 mm splitter"),
        pytest.param(lambda: hvac.air_terminal_damper_correction(1.5), id="ratio 1.5"),
        pytest.param(lambda: hvac.air_terminal_damper_correction(6.0), id="ratio 6"),
        pytest.param(lambda: _fan(0.5), id="half the flow"),
        pytest.param(lambda: _fan(1.5), id="1.5 times the flow"),
        pytest.param(lambda: _branch(0.8), id="velocity ratio 0.8"),
        pytest.param(lambda: _branch(5.0, 0.20), id="velocity ratio 5, r/d 0.20"),
        pytest.param(lambda: _straight(0.10), id="100 mm straight"),
        pytest.param(lambda: _slot(1.0), id="square slot"),
        pytest.param(lambda: _slot(30.0), id="30 to 1 slot"),
    ],
)
def test_a_size_on_the_printed_limit_gives_no_advisory(
    call: Callable[[], object],
) -> None:
    assert _advisories(call) == []


# ---------------------------------------------------------------------------
# Outside the span: one advisory that names the input and the span
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("call", "named"),
    [
        pytest.param(
            lambda: _circular(2.0, 0.05),
            ["'diameter_m' = 2000 mm", "150 mm to 1524 mm"],
            id="circular, too wide",
        ),
        pytest.param(
            lambda: _circular(0.1, 0.05),
            ["'diameter_m' = 100 mm", "150 mm to 1524 mm"],
            id="circular, too narrow",
        ),
        pytest.param(
            lambda: _circular(0.6, 0.1),
            ["'lining_thickness_m' = 100 mm", "25 mm to 76.2 mm"],
            id="circular, thick lining",
        ),
        pytest.param(
            lambda: _circular(2.0, 0.01),
            ["'diameter_m' = 2000 mm", "'lining_thickness_m' = 10 mm"],
            id="circular, both",
        ),
        pytest.param(
            lambda: _rectangular(0.1, 0.1, 0.025),
            ["'width_m' and 'height_m'", "1.1667"],
            id="rectangular, too small",
        ),
        pytest.param(
            lambda: _rectangular(2.0, 2.0, 0.025),
            ["'width_m' and 'height_m'", "1.1667"],
            id="rectangular, too big",
        ),
        pytest.param(
            lambda: _rectangular(0.6, 0.6, 0.1),
            ["'lining_thickness_m' = 100 mm", "25 mm to 52 mm"],
            id="rectangular, thick lining",
        ),
        pytest.param(
            lambda: _rectangular(0.6, 0.6, 0.005),
            ["'lining_thickness_m' = 5 mm", "25 mm to 52 mm"],
            id="rectangular, thin lining",
        ),
        pytest.param(
            lambda: _splitters([0.05, 0.06, 0.07], 0.2),
            ["'airway_widths' and 'height_m'", "'splitter_thickness_m' = 200 mm"],
            id="splitters, three airways and the thickness",
        ),
        pytest.param(
            lambda: _splitters(0.15, 0.03),
            ["'splitter_thickness_m' = 30 mm", "50 mm to 104 mm"],
            id="splitters, thin",
        ),
        pytest.param(
            lambda: _flexible(0.08, 1.8),
            ["'diameter_m' = 80 mm", "100 mm to 406.4 mm", "a narrower duct"],
            id="flexible, narrow",
        ),
        pytest.param(
            lambda: _flexible(0.2, 0.3),
            ["'length' = 0.3 m", "0.9 m to 3.7 m"],
            id="flexible, short",
        ),
        pytest.param(
            lambda: _flexible(0.5, 10.0),
            ["'diameter_m' = 500 mm", "'length' = 10 m"],
            id="flexible, wide and long",
        ),
        pytest.param(
            lambda: _open_end(0.1),
            ["'diameter_m' = 100 mm", "150 mm to 1830 mm"],
            id="open end, narrow",
        ),
        pytest.param(
            lambda: _open_end(0.3, (31.5, 63.0)),
            ["'frequencies' go down to 31.5 Hz", "63 Hz"],
            id="open end, low band",
        ),
        # Table 8.14 ends in 1 dB, not 0, at 63 Hz for 1830 mm and at 2 kHz for
        # the free 150 mm: those edges are held with something left to credit.
        pytest.param(
            lambda: _open_end(3.0, (63.0,)),
            ["'diameter_m' = 3000 mm", "150 mm to 1830 mm"],
            id="open end, wide",
        ),
        pytest.param(
            lambda: _open_end(0.15, (4000.0,), "free"),
            ["'frequencies' go up to 4000 Hz", "2 kHz"],
            id="open end, high band",
        ),
        pytest.param(
            lambda: hvac.air_terminal_damper_correction(8.0),
            ["'pressure_ratio' = 8", "1.5 to 6"],
            id="damper, over",
        ),
        pytest.param(
            lambda: hvac.air_terminal_damper_correction(1.0),
            ["'pressure_ratio' = 1 ", "1.5 to 6"],
            id="damper, open",
        ),
        pytest.param(
            lambda: _fan(2.0),
            ["'relative_flow' = 2", "0.5 to 1.5", "16.1 dB"],
            id="fan over its duty",
        ),
        pytest.param(
            # Figure 13 at 0.3: 18.9 - 46.6 x 0.3 + 33.0 x 0.3^2 - 5.2 x 0.3^3.
            lambda: _fan(0.3),
            ["'relative_flow' = 0.3", "0.5 to 1.5", "7.7 dB"],
            id="fan under its duty",
        ),
        pytest.param(
            lambda: _branch(0.5),
            ["'approach_velocity' over 'flow_velocity' = 0.5", "0.8 to 5"],
            id="branch, slow approach",
        ),
        pytest.param(
            lambda: _branch(8.0, 0.5),
            ["'approach_velocity'", "0.8 to 5", "'rounding_ratio' = 0.5", "0.2"],
            id="branch, both",
        ),
        pytest.param(
            lambda: _straight(0.08),
            ["'diameter_m' = 80 mm", "100 mm to 1000 mm"],
            id="straight, narrow",
        ),
        pytest.param(
            lambda: _slot(100.0),
            ["'aspect_ratio' = 100", "1 to 30"],
            id="slot, long",
        ),
        pytest.param(
            lambda: _slot(0.5),
            ["'aspect_ratio' = 0.5", "1 to 30"],
            id="slot, upside down",
        ),
    ],
)
def test_a_size_outside_the_span_gives_one_advisory_that_names_it(
    call: Callable[[], object], named: list[str]
) -> None:
    messages = _advisories(call)
    assert len(messages) == 1
    for part in named:
        assert part in messages[0]


def test_unlined_rectangular_duct_names_its_sides_under_100_mm() -> None:
    """VDI 2081 Table 5 is keyed on the longer side, which is no parameter."""
    with pytest.warns(
        hvac.HVACWarning, match=r"larger of 'width_m' and 'height_m' = 80 mm"
    ):
        hvac.unlined_rectangular_duct_attenuation(
            [500.0], 0.05, 0.08, 1.0, model="vdi2081"
        )


# ---------------------------------------------------------------------------
# What the advisory is about: the extrapolated and the held values
# ---------------------------------------------------------------------------
def test_extrapolated_circular_duct_exceeds_every_wide_duct_of_ashrae() -> None:
    """The cubic of Long Eq. 14.13 turns upwards past its 60 in.

    At 1 kHz ASHRAE Table 21 prints 1 dB for 3 m of the two widest ducts, 1370
    and 1520 mm. The 1 kHz row of Long Table 14.3 (printed p. 536), evaluated
    here, gives 18 dB at 2 m and goes over the 40 dB limit of the page at 2.5 m.
    """

    def cubic(diameter: float) -> float:
        d = diameter / _IN
        rate = 1.933 + 6.135e-2 * d - 3.891e-3 * d**2 + 3.934e-5 * d**3
        return rate * 3.0 / _FT

    assert cubic(1.52) == pytest.approx(1.0, abs=0.2)
    assert cubic(2.5) > 40.0
    with pytest.warns(hvac.HVACWarning, match=r"tens of decibels too high"):
        two = hvac.lined_circular_duct_attenuation([1000.0], 2.0, 3.0, 0.05)
    with pytest.warns(hvac.HVACWarning, match=r"'diameter_m' = 2500 mm"):
        wider = hvac.lined_circular_duct_attenuation([1000.0], 2.5, 3.0, 0.05)
    assert two.values[0] == pytest.approx(cubic(2.0)) == pytest.approx(18.2, abs=0.1)
    assert wider.values[0] == pytest.approx(40.0)


def test_short_flexible_run_is_credited_with_the_shortest_row() -> None:
    """Long Table 14.4, 8 in (200 mm), 3 ft (0.9 m): 8 dB at 500 Hz."""
    with pytest.warns(hvac.HVACWarning, match=r"its edge is held"):
        stub = hvac.flexible_duct_insertion_loss([500.0], 8 * _IN, 0.3)
    assert stub.values[0] == pytest.approx(8.0, abs=0.05)


def test_narrow_open_end_holds_the_150_mm_row() -> None:
    """Bies Table 8.14, 150 mm at 63 Hz: 18 dB, under the closed form.

    Long Eq. 14.15 (printed p. 537) written out with a = 0.8 and c = 343 m/s gives
    ``10 lg[1 + (0.8 x 343 / (pi x 63 x 0.1))^1.88]`` = 21.5 dB at 100 mm.
    """
    with pytest.warns(hvac.HVACWarning, match=r"reads low"):
        held = _open_end(0.1).values[0]
    closed = 10.0 * np.log10(1.0 + (0.8 * 343.0 / (np.pi * 63.0 * 0.1)) ** 1.88)
    assert held == pytest.approx(18.0)
    assert closed - held == pytest.approx(3.5, abs=0.1)


def test_a_slot_ratio_upside_down_reads_under_a_square_opening() -> None:
    """The slot term of VDI 2081 Figure 28, ``m [0.04283 lg(f S^0.5) - 0.0303]``.

    Written out for 0.2 m at 1 kHz it is 0.066 dB at m = 1 and half that at
    m = 0.5, so the ratio of the shorter side over the longer loses decibels.
    """
    square = _slot(1.0).values[0]
    with pytest.warns(hvac.HVACWarning, match=r"smaller than that of a square"):
        inverted = _slot(0.5).values[0]
    root_area = 0.2 * np.sqrt(np.pi / 4.0)
    term = 0.04283 * np.log10(1000.0 * root_area) - 0.0303
    assert term == pytest.approx(0.066, abs=0.001)
    assert square - inverted == pytest.approx(0.5 * term, abs=1e-9)


def test_a_held_edge_of_no_loss_gives_no_advisory() -> None:
    """Table 8.14 ends in noughts, and holding a nought credits nothing."""
    assert _advisories(lambda: _open_end(0.3, (1000.0, 2000.0, 4000.0, 8000.0))) == []
    assert _advisories(lambda: _open_end(2.0, (1000.0, 2000.0))) == []


def test_a_refused_argument_is_refused_before_the_advisory() -> None:
    """A call that raises gives no opinion on the size it was handed."""
    kwargs: dict[str, Any] = {"frequencies": None}
    with pytest.raises(ValueError, match=r"'lining_thickness_m' must be positive"):
        hvac.lined_circular_duct_attenuation(None, 2.5, 3.0, 0.0)
    with pytest.raises(ValueError, match=r"'splitter_thickness_m' must be positive"):
        hvac.splitter_silencer_insertion_loss(0.6, 1.5, 0.05, 0.0, **kwargs)
