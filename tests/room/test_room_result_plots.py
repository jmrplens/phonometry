#  Copyright (c) 2026. Jose Manuel Requena Plens

"""What the room-acoustics ``.plot()`` renderers draw (ISO 3382-1/-2/-3).

Three results, one measurement chain: the Schroeder backward integration of an
impulse response, the decay times fitted on it band by band, and the spatial
decay of speech over an open-plan floor. The figures have to keep the chain
honest. A decay time whose evaluation range never spanned its stated dynamic
range is not a decay time, so those bars are drawn hatched and muted rather than
dropped, which is the only way a reader sees that the band was rejected, and
the legend names each series in its own color and the hatching by what it
means; the decay-curve figure overlays, on each curve, the lines of the decay
times that are read from it, which are the fits the numbers come from; and the
open-plan figure carries the ISO 3382-3 regression itself, so the line must read
``Lp,A,S,4m`` at 4 m and fall by ``D2,S`` over the doubling to 8 m, with ``rD``
and ``rP`` marked at their distances.

These are the content assertions. The generic plot contract lives in
``tests/test_result_plots.py``.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pytest
from result_factories import (
    FS,
    _exp_ir,
    _open_plan,
    _room,
    _room_with_one_invalid_band,
    _room_with_one_unresolved_band,
)

import phonometry as ph
from phonometry._plot import common as _plotting

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from matplotlib.patches import Patch, Rectangle

    from phonometry._i18n import Language
    from phonometry.room.acoustics import DecayCurveQuantity


# --------------------------------------------------------------------------
# Room acoustics
# --------------------------------------------------------------------------
def _bars(ax: Axes) -> list[Rectangle]:
    """The bars of an axes, without the patches that only feed its legend."""
    return [bar for container in ax.containers for bar in container]


def test_room_acoustics_two_panels_and_bar_heights() -> None:
    res = _room(limits=[250, 2000])
    axes = res.plot()
    assert isinstance(axes, tuple)
    assert len(axes) == 2
    ax_times = axes[0]
    n = res.t30.size
    # 3 grouped bars (EDT/T20/T30) per band.
    assert len(_bars(ax_times)) == 3 * n
    assert "time" in ax_times.get_ylabel().lower()
    plt.close("all")


def test_room_acoustics_invalid_bands_are_hatched() -> None:
    # Deterministic: only the 500 Hz band is flagged invalid on all three
    # decay-time series, so exactly those three bars must be hatched/greyed.
    res = _room_with_one_invalid_band()
    invalid_idx = 1
    n = res.t30.size
    axes = res.plot()
    patches = _bars(axes[0])
    assert len(patches) == 3 * n  # EDT/T20/T30 grouped bars
    hatched = [p for p in patches if p.get_hatch()]
    greyed = [
        p
        for p in patches
        if p.get_facecolor()[:3] == plt.matplotlib.colors.to_rgb(_plotting._C_MUTED)
    ]
    # Exactly one bar per series (EDT/T20/T30) is invalid -> 3 hatched/greyed.
    assert len(hatched) == 3
    assert len(greyed) == 3
    # And they are the bars sitting over the invalid (500 Hz) band position.
    for p in hatched:
        assert round(p.get_x() + p.get_width() / 2.0) == invalid_idx
    plt.close("all")


_SERIES_COLORS = {
    "EDT": _plotting._C_PRIMARY,
    "T20": _plotting._C_SECONDARY,
    "T30": _plotting._C_TERTIARY,
}


def _legend_swatches(ax: Axes) -> dict[str, Patch]:
    """The swatch of each entry of the legend of ``ax``, by its text."""
    legend = ax.get_legend()
    assert legend is not None
    texts = [text.get_text() for text in legend.get_texts()]
    return dict(zip(texts, legend.legend_handles, strict=True))


@pytest.mark.parametrize(
    ("language", "not_reliable"), [("en", "Not reliable"), ("es", "No fiable")]
)
def test_room_acoustics_legend_tells_the_series_apart_when_the_first_band_is_rejected(
    language: Language, not_reliable: str
) -> None:
    """Each series keeps its color in the legend, and the hatching has a name.

    The lowest band is the one ISO 3382-2:2008, 7.3 rejects first: a filter
    too narrow for the decay. Matplotlib draws the entry of a group of bars
    from its first bar, so with that band rejected all three entries came out
    grey and hatched, and nothing said what the hatching meant.
    """
    res = _room_with_one_unresolved_band()
    assert not res.edt_valid[0]
    assert not res.t20_valid[0]
    assert not res.t30_valid[0]
    ax = res.plot(language=language)[0]
    swatches = _legend_swatches(ax)
    assert list(swatches) == ["EDT", "T20", "T30", not_reliable]
    for name, color in _SERIES_COLORS.items():
        assert swatches[name].get_facecolor() == mcolors.to_rgba(color)
        assert not swatches[name].get_hatch()
    assert swatches[not_reliable].get_facecolor() == mcolors.to_rgba(_plotting._C_MUTED)
    assert swatches[not_reliable].get_hatch() == "//"
    # The entries belong to the axes, so a caller who moves the legend, or a
    # fiche that sets it above the axes, builds the same four again.
    ax.legend(loc="upper left")
    assert list(_legend_swatches(ax)) == ["EDT", "T20", "T30", not_reliable]
    plt.close("all")


def test_room_acoustics_legend_names_no_hatching_when_every_band_holds() -> None:
    """A figure with no rejected value has no entry for the hatching."""
    res = dataclasses.replace(
        _room_with_one_unresolved_band(),
        edt=np.ones(3),
        t20=np.ones(3),
        t30=np.ones(3),
        early_decay_span=np.full(3, 1.0 / 6.0),
    )
    assert np.all(res.edt_valid & res.t20_valid & res.t30_valid)
    ax = res.plot()[0]
    assert list(_legend_swatches(ax)) == ["EDT", "T20", "T30"]
    assert not [bar for bar in _bars(ax) if bar.get_hatch()]
    plt.close("all")


def test_room_acoustics_legend_entries_draw_nothing() -> None:
    """The patches that feed the legend have no extent: only the bars show."""
    res = _room_with_one_unresolved_band()
    ax = res.plot()[0]
    bars = _bars(ax)
    keys = [patch for patch in ax.patches if patch not in bars]
    assert len(keys) == 4
    for key in keys:
        assert isinstance(key, mpatches.Rectangle)
        assert (key.get_width(), key.get_height()) == (0.0, 0.0)
    plt.close("all")


def _swatch_look(patch: Patch) -> tuple[object, ...]:
    """What tells one swatch, or one bar, from another: face, edge, hatching."""
    return (
        patch.get_facecolor(),
        patch.get_edgecolor(),
        patch.get_linewidth(),
        patch.get_hatch(),
    )


@pytest.mark.parametrize(
    "style",
    [
        {"color": "red"},
        {"facecolor": "red"},
        {"fc": "red"},
        {"alpha": 0.3},
        {"edgecolor": "black", "linewidth": 2.0},
        {"hatch": ".."},
        {"color": ["red", "green", "blue"]},
    ],
    ids=["color", "facecolor", "fc", "alpha", "edge", "hatch", "color per band"],
)
def test_room_acoustics_legend_follows_the_style_the_caller_gives_the_bars(
    style: dict[str, object],
) -> None:
    """Each entry looks like a bar it stands for, whatever the caller styled.

    The entry of a series is the first of its bars a flag accepts, here the
    500 Hz one, and the entry of the hatching the first bar a flag rejects,
    the 100 Hz one. An entry built from the color keyword alone kept the
    default face under ``facecolor=`` and stayed opaque under ``alpha=``, and
    a color per band, which the bars take, was no color for a swatch and
    raised ``ValueError``.
    """
    res = _room_with_one_unresolved_band()
    ax = res.plot(**style)[0]
    bars = _bars(ax)
    swatches = _legend_swatches(ax)
    assert list(swatches) == ["EDT", "T20", "T30", "Not reliable"]
    n = res.t30.size
    for row, name in enumerate(("EDT", "T20", "T30")):
        accepted = bars[row * n + 1]
        assert _swatch_look(swatches[name]) == _swatch_look(accepted)
    assert _swatch_look(swatches["Not reliable"]) == _swatch_look(bars[0])
    assert bars[0].get_hatch() == "//"
    plt.close("all")


def test_room_acoustics_legend_keeps_the_color_of_a_series_with_no_accepted_bar() -> (
    None
):
    """A series every band of which is rejected is still entered in its color.

    With 40 dB of decay range in every band T20 stands and T30, which asks
    for 45 dB, is rejected throughout: every T30 bar is grey and hatched, and
    its entry is the green that names the series, without the hatching.
    """
    res = dataclasses.replace(
        _room_with_one_invalid_band(), decay_range=np.full(3, 40.0)
    )
    assert np.all(res.t20_valid)
    assert not np.any(res.t30_valid)
    swatches = _legend_swatches(res.plot()[0])
    assert list(swatches) == ["EDT", "T20", "T30", "Not reliable"]
    for name, color in _SERIES_COLORS.items():
        assert swatches[name].get_facecolor() == mcolors.to_rgba(color)
        assert not swatches[name].get_hatch()
    # With a color of the caller's the bars are that color, and so is the entry.
    swatches = _legend_swatches(res.plot(color="red", alpha=0.5)[0])
    assert swatches["T30"].get_facecolor() == mcolors.to_rgba("red", 0.5)
    assert not swatches["T30"].get_hatch()
    plt.close("all")


def test_room_acoustics_hatches_an_early_decay_over_twice_t20_on_a_bent_line() -> None:
    """The EDT bar of that band is hatched, and those of its T20 and T30 are not."""
    res = _room(limits=[250, 2000])
    bent = np.arange(res.edt.size) == 1
    res = dataclasses.replace(
        res,
        edt=np.where(bent, 3.0 * res.t20, res.edt),
        nonlinearity_edt=np.where(bent, 500.0, 1.0),
    )
    patches = _bars(res.plot()[0])
    hatched = [place for place, bar in enumerate(patches) if bar.get_hatch()]
    assert len(patches) == 3 * res.edt.size
    assert hatched == [1]  # the second band of EDT, the first series drawn
    plt.close("all")


def test_room_acoustics_single_axes_composition() -> None:
    res = _room(limits=[250, 2000])
    _fig, ax = plt.subplots()
    out = res.plot(ax=ax)
    assert out is ax
    plt.close("all")


# --------------------------------------------------------------------------
# Schroeder decay curve (read by name + plot)
# --------------------------------------------------------------------------
def test_decay_curve_is_a_record_read_by_name() -> None:
    """The curve is read by name; it does not unpack as the old pair."""
    ir = _exp_ir()
    dc = ph.room.decay_curve(ir, FS)
    assert isinstance(dc, ph.room.DecayCurve)
    assert dc.times.shape == dc.levels.shape
    assert dc.band is None
    with pytest.raises(TypeError, match="DecayCurve"):
        iter(dc)


def test_decay_curve_records_band() -> None:
    dc = ph.room.decay_curve(_exp_ir(), FS, band=500.0)
    assert dc.band == 500.0


def test_decay_curve_plot_has_curve_and_fit_overlays() -> None:
    dc = ph.room.decay_curve(_exp_ir(seconds=1.0, t60=0.6), FS)
    ax = dc.plot()
    np.testing.assert_allclose(ax.lines[0].get_ydata(), dc.levels)
    labels = [ln.get_label() for ln in ax.lines]
    assert any("fit" in str(lbl) for lbl in labels)
    assert "s]" in ax.get_xlabel()
    plt.close("all")


def test_decay_curve_plot_without_fits() -> None:
    dc = ph.room.decay_curve(_exp_ir(), FS)
    ax = dc.plot(fits=False)
    labels = [str(ln.get_label()) for ln in ax.lines]
    assert not any("fit" in lbl for lbl in labels)
    plt.close("all")


def _damped_mode(frequency: float, t60: float) -> np.ndarray:
    """A sine whose level falls 60 dB in ``t60`` seconds, after 50 ms of silence.

    Its Schroeder curve is a straight line of slope ``-60 / t60`` dB/s, so
    every decay time of it is ``t60`` in closed form.
    """
    lead = round(0.05 * FS)
    t = np.arange(round(2.5 * t60 * FS) + lead) / FS
    x = np.zeros(t.size + lead)
    x[lead:] = np.sin(2.0 * np.pi * frequency * t) * 10.0 ** (-3.0 * t / t60)
    return x


def _decay_over_a_floor(floor_db: float) -> np.ndarray:
    """Noise that decays 60 dB in 1 s over stationary noise ``floor_db`` down."""
    rng = np.random.default_rng(3)
    lead = round(0.05 * FS)
    t = np.arange(3 * FS) / FS
    x = np.concatenate(
        (np.zeros(lead), rng.standard_normal(t.size) * 10.0 ** (-3.0 * t))
    )
    return x + rng.standard_normal(x.size) * 10.0 ** (floor_db / 20.0)


def _drawn_decay_times(ax: Axes) -> dict[str, float]:
    """The decay time each overlay of a decay-curve figure stands for.

    A line that falls ``d`` dB over ``t`` seconds is the line of a decay time
    of ``60 t / d`` seconds.
    """
    drawn: dict[str, float] = {}
    for line in ax.lines[1:]:
        x, y = (np.asarray(values, dtype=np.float64) for values in line.get_data())
        drawn[str(line.get_label())] = -60.0 * (x[-1] - x[0]) / (y[-1] - y[0])
    return drawn


def test_decay_curve_time_axis_starts_where_the_curve_does() -> None:
    """The part of a band curve before the direct sound is in the figure.

    With the time-reversal technique the band rings before the direct sound,
    and the curve starts there, at a negative time. An axis that started at
    zero cut that part off and showed a curve that began under 0 dB.
    """
    dc = ph.room.decay_curve(_damped_mode(125.0, 0.8), FS, band=125.0)
    assert dc.times[0] < -0.05
    ax = dc.plot()
    assert ax.get_xlim() == pytest.approx((dc.times[0], dc.times[-1]))
    plt.close("all")


@pytest.mark.parametrize(
    ("quantity", "language", "overlays"),
    [
        ("reverberation", "en", ["T20 fit", "T30 fit"]),
        ("reverberation", "es", ["ajuste T20", "ajuste T30"]),
        ("early_decay", "en", ["EDT fit"]),
        ("early_decay", "es", ["ajuste EDT"]),
    ],
)
def test_decay_curve_overlays_the_decay_times_read_from_that_curve(
    quantity: DecayCurveQuantity, language: Language, overlays: list[str]
) -> None:
    """T20 and T30 on the reverberation curve, the EDT on the early curve.

    The early decay time is read from the curve of the response windowed
    before it is filtered (ISO 3382-1:2009, A.3.4, A.3.5), which is another
    curve than the one T20 and T30 are read from; a line for it on the
    reverberation curve is the fit of a number the library does not report.
    """
    dc = ph.room.decay_curve(
        _damped_mode(125.0, 0.8), FS, band=125.0, quantity=quantity
    )
    ax = dc.plot(language=language)
    assert [str(line.get_label()) for line in ax.lines[1:]] == overlays
    plt.close("all")


def test_decay_curve_overlays_are_the_fits_the_numbers_come_from() -> None:
    """Each line drawn is the line of the decay time ``room_parameters`` reports.

    A 125 Hz mode that decays in 16 / B seconds, B the 88.75 Hz of the octave
    filter: the product B T = 16, the limit ISO 3382-2:2008, 7.3 sets for the
    forward analysis (B T > 16) and four times the B T > 4 its NOTE asks of
    the time-reversed analysis used here. Its decay times are 16 / B in closed
    form; the library reports them within 0.14 % (run), and the overlays are
    those very fits.
    The line once drawn for the EDT on the reverberation curve stood for a
    decay time 239 % longer than the reported one on this signal.
    """
    bandwidth = ph.room.filter_bandwidth(125.0, 1)
    t60 = 16.0 / bandwidth
    x = _damped_mode(125.0, t60)
    res = ph.room.room_parameters(x, FS, limits=(124.0, 126.0))
    drawn = _drawn_decay_times(ph.room.decay_curve(x, FS, band=125.0).plot())
    drawn |= _drawn_decay_times(
        ph.room.decay_curve(x, FS, band=125.0, quantity="early_decay").plot()
    )
    assert drawn["T20 fit"] == pytest.approx(res.t20[0], rel=1e-12)
    assert drawn["T30 fit"] == pytest.approx(res.t30[0], rel=1e-12)
    assert drawn["EDT fit"] == pytest.approx(res.edt[0], rel=1e-12)
    for name in ("T20 fit", "T30 fit", "EDT fit"):
        assert drawn[name] == pytest.approx(t60, rel=2e-3)
    plt.close("all")


def test_decay_curve_draws_no_line_for_a_decay_time_that_is_nan() -> None:
    """A decay time that could not be evaluated has no line either.

    Noise 40 dB under the decay leaves the range of T30, down to -35 dB,
    within 10 dB of the tail the curve was compensated with, so T30 is NaN
    while T20 stands. A T30 line on that curve was the fit of a rejected range.
    """
    x = _decay_over_a_floor(-40.0)
    res = ph.room.room_parameters(x, FS, limits=(990.0, 1010.0))
    assert np.isnan(res.t30[0])
    assert np.isfinite(res.t20[0])
    ax = ph.room.decay_curve(x, FS, band=1000.0).plot()
    drawn = _drawn_decay_times(ax)
    assert list(drawn) == ["T20 fit"]
    assert drawn["T20 fit"] == pytest.approx(res.t20[0], rel=1e-12)
    plt.close("all")


def _short_decay_over_a_floor() -> np.ndarray:
    """Noise that decays 60 dB in 0.12 s over stationary noise 50 dB down."""
    rng = np.random.default_rng(3)
    lead = round(0.02 * FS)
    t = np.arange(2 * FS - lead) / FS
    x = np.concatenate(
        (np.zeros(lead), rng.standard_normal(t.size) * 10.0 ** (-3.0 * t / 0.12))
    )
    return x + rng.standard_normal(x.size) * 10.0 ** (-50.0 / 20.0)


@pytest.mark.parametrize("quantity", ["reverberation", "early_decay"])
def test_decay_curve_level_axis_stays_on_the_levels_that_stand_for_energy(
    quantity: DecayCurveQuantity,
) -> None:
    """Samples with no energy do not stretch the level axis to 3000 dB.

    In the 100 Hz one-third octave of this response the noise power taken
    from the samples exceeds what is left of the decay over part of the
    curve: the sum is not positive there and the level is the lowest a level
    can be, some 3000 dB down, while the curve ends at its tail, 44 dB down
    (run). The axis ends under the lowest level within 10 dB of that tail,
    and no overlay runs under it either.
    """
    dc = ph.room.decay_curve(
        _short_decay_over_a_floor(), FS, band=100.0, fraction=3, quantity=quantity
    )
    tail = dc.truncation_level
    assert -50.0 < tail < -40.0
    assert np.min(dc.levels) < -1000.0
    ax = dc.plot()
    bottom, top = ax.get_ylim()
    assert top == 3.0
    assert tail - 15.0 < bottom < tail
    for line in ax.lines[1:]:
        assert np.min(line.get_ydata()) >= tail - 10.0
    plt.close("all")


def test_decay_curve_level_axis_is_left_alone_on_a_curve_that_keeps_its_energy() -> (
    None
):
    """A curve with no sample under its tail keeps the limits matplotlib gives it."""
    dc = ph.room.decay_curve(_decay_over_a_floor(-40.0), FS, band=1000.0)
    assert np.min(dc.levels) >= dc.truncation_level - 10.0
    ax = dc.plot()
    plain = plt.figure().add_subplot()
    for line in ax.lines:
        plain.plot(*line.get_data())
    plain.set_ylim(top=3.0)
    assert ax.get_ylim() == pytest.approx(plain.get_ylim())
    plt.close("all")


def test_decay_curve_names_the_early_curve_in_title_and_legend() -> None:
    """The early curve is not labeled as the Schroeder curve of the band."""
    x = _damped_mode(125.0, 0.8)
    early = ph.room.decay_curve(x, FS, band=125.0, quantity="early_decay")
    ax = early.plot()
    assert ax.get_title() == "ISO 3382 decay curve for the EDT  (125 Hz band)"
    assert ax.lines[0].get_label() == "Decay curve for the EDT"
    ax = ph.room.decay_curve(x, FS, band=125.0).plot()
    assert ax.get_title() == "ISO 3382 Schroeder decay curve  (125 Hz band)"
    plt.close("all")


# --------------------------------------------------------------------------
# Open-plan spatial decay (ISO 3382-3)
# --------------------------------------------------------------------------
def test_open_plan_plot_line_and_markers() -> None:
    res = _open_plan()
    ax = res.plot()
    # the regression line passes through Lp,A,S,4m at 4 m.
    line = ax.lines[0]
    x, y = np.asarray(line.get_xdata()), np.asarray(line.get_ydata())
    at4 = float(np.interp(4.0, x, y))
    assert at4 == pytest.approx(res.lp_as_4m, abs=0.05)
    # slope over one doubling equals -D2,S.
    at8 = float(np.interp(8.0, x, y))
    assert at4 - at8 == pytest.approx(res.d2s, abs=0.05)
    # rD / rP are marked as vertical lines at their distances.
    vlines = [
        np.asarray(ln.get_xdata())[0]
        for ln in ax.lines
        if np.asarray(ln.get_xdata()).size == 2
        and np.asarray(ln.get_xdata())[0] == np.asarray(ln.get_xdata())[1]
    ]
    assert any(v == pytest.approx(res.rd) for v in vlines)
    assert any(v == pytest.approx(res.rp) for v in vlines)
    plt.close("all")


def test_open_plan_plot_without_regression_raises() -> None:
    bare = ph.room.OpenPlanResult(
        d2s=float("nan"),
        lp_as_4m=float("nan"),
        rd=float("nan"),
        rp=float("nan"),
        positions_m=np.array([2.0, 4.0]),
    )
    with pytest.raises(
        ValueError, match=r"plot\(\) needs the spatial-decay regression"
    ):
        bare.plot()
