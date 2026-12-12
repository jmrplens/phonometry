#  Copyright (c) 2026. Jose Manuel Requena Plens

"""What the loudness ``.plot()`` renderers draw (ISO 532-1 and ISO 532-2).

The two standards answer the same question on two different scales, and the
figure is where that shows: ISO 532-1 puts specific loudness on the Bark scale
from 0.1 to 24 Bark, ISO 532-2 puts it on the ERB-number (Cam) scale from 1.8 to
38.9 Cam, and a time-varying ISO 532-1 record adds a second panel with loudness
against time. These tests read the drawn artists back and check they echo the
fields of the result, axis units included; the generic plot contract (kwargs,
external axes, the soft matplotlib dependency) lives in
``tests/test_result_plots.py``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pytest
from result_factories import (
    FS,
    RNG,
    _ecma_fluctuation_strength_two_ears,
    _ecma_loudness,
    _ecma_loudness_two_ears,
    _ecma_roughness_two_ears,
    _moore_glasberg_time_two_ears,
    _moore_glasberg_two_ears,
    _zwicker_stationary,
)

import phonometry as ph

if TYPE_CHECKING:
    from collections.abc import Callable


# --------------------------------------------------------------------------
# Zwicker loudness
# --------------------------------------------------------------------------
def test_zwicker_stationary_returns_single_axes_with_specific_curve() -> None:
    res = _zwicker_stationary()
    ax = res.plot()
    assert not isinstance(ax, tuple)
    ydata = ax.lines[0].get_ydata()
    np.testing.assert_allclose(ydata, res.specific)
    xdata = ax.lines[0].get_xdata()
    assert xdata[0] == pytest.approx(0.1)
    assert xdata[-1] == pytest.approx(24.0)
    assert "Bark" in ax.get_xlabel()
    assert "sone/Bark" in ax.get_ylabel()
    plt.close("all")


def test_zwicker_time_varying_returns_two_panels() -> None:
    sig = RNG.standard_normal(FS) * 0.02  # 1 s of noise
    res = ph.psychoacoustics.loudness_zwicker(sig, FS, stationary=False)
    assert res.loudness_vs_time is not None
    axes = res.plot()
    assert isinstance(axes, tuple)
    assert len(axes) == 2
    np.testing.assert_allclose(axes[0].lines[0].get_ydata(), res.specific)
    np.testing.assert_allclose(axes[1].lines[0].get_ydata(), res.loudness_vs_time)
    plt.close("all")


# --------------------------------------------------------------------------
# Moore-Glasberg loudness (ISO 532-2)
# --------------------------------------------------------------------------
def test_moore_glasberg_returns_single_axes_with_specific_curve() -> None:
    res = ph.psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    ax = res.plot()
    assert not isinstance(ax, tuple)
    np.testing.assert_allclose(ax.lines[0].get_ydata(), res.specific)
    xdata = ax.lines[0].get_xdata()
    assert xdata[0] == pytest.approx(1.8)
    assert xdata[-1] == pytest.approx(38.9)
    assert "Cam" in ax.get_xlabel()
    assert "sone/Cam" in ax.get_ylabel()
    plt.close("all")


@pytest.mark.parametrize(
    ("language", "labels"),
    [("en", ["Left ear", "Right ear"]), ("es", ["Oído izquierdo", "Oído derecho"])],
)
def test_moore_glasberg_draws_a_pattern_per_ear(
    language: Literal["en", "es"], labels: list[str]
) -> None:
    res = _moore_glasberg_two_ears()
    ax = res.plot(language=language)
    assert res.specific_right is not None
    np.testing.assert_allclose(ax.lines[0].get_ydata(), res.specific)
    np.testing.assert_allclose(ax.lines[1].get_ydata(), res.specific_right)
    assert ax.lines[0].get_color() != ax.lines[1].get_color()
    tops = [fill.get_paths()[0].vertices[:, 1].max() for fill in ax.collections]
    assert tops == pytest.approx([res.specific.max(), res.specific_right.max()])
    legend = ax.get_legend()
    assert legend is not None
    assert [text.get_text() for text in legend.get_texts()] == labels
    plt.close("all")


def test_moore_glasberg_draws_one_sound_without_a_legend() -> None:
    res = ph.psychoacoustics.loudness_moore_glasberg_from_spectrum([(1000.0, 60.0)])
    ax = res.plot()
    assert len(ax.lines) == 1
    assert ax.get_legend() is None
    plt.close("all")


@pytest.mark.parametrize(
    ("language", "labels"),
    [
        (
            "en",
            [
                "Short-term loudness",
                "Long-term loudness",
                "Long-term loudness, left ear",
                "Long-term loudness, right ear",
            ],
        ),
        (
            "es",
            [
                "Sonoridad a corto plazo",
                "Sonoridad a largo plazo",
                "Sonoridad a largo plazo, oído izquierdo",
                "Sonoridad a largo plazo, oído derecho",
            ],
        ),
    ],
)
def test_moore_glasberg_time_draws_the_long_term_loudness_of_each_ear(
    language: Literal["en", "es"], labels: list[str]
) -> None:
    res = _moore_glasberg_time_two_ears()
    ax = res.plot(language=language)
    by_label = {line.get_label(): line.get_ydata() for line in ax.lines}
    assert [label for label in by_label if label in labels] == labels
    np.testing.assert_allclose(by_label[labels[2]], res.long_term_loudness_left)
    np.testing.assert_allclose(by_label[labels[3]], res.long_term_loudness_right)
    plt.close("all")


@pytest.mark.parametrize(
    ("build", "trace"),
    [
        (_ecma_loudness_two_ears, "specific_loudness"),
        (_ecma_roughness_two_ears, "roughness_vs_time"),
        (_ecma_fluctuation_strength_two_ears, "fluctuation_strength_vs_time"),
    ],
)
@pytest.mark.parametrize(
    ("language", "labels"),
    [
        ("en", ["Both ears", "Left ear", "Right ear"]),
        ("es", ["Los dos oídos", "Oído izquierdo", "Oído derecho"]),
    ],
)
def test_ecma_draws_each_ear_next_to_both(
    build: Callable[[], Any],
    trace: str,
    language: Literal["en", "es"],
    labels: list[str],
) -> None:
    res = build()
    ax = res.plot(language=language)[0]
    legend = ax.get_legend()
    assert legend is not None
    assert [text.get_text() for text in legend.get_texts()] == labels
    for line, heard in zip(ax.lines, (res, res.left_ear, res.right_ear), strict=True):
        np.testing.assert_allclose(line.get_ydata(), getattr(heard, trace))
    named = res.plot(language=language, label="the pair")[0].get_legend()
    assert [text.get_text() for text in named.get_texts()] == ["the pair", *labels[1:]]
    plt.close("all")


@pytest.mark.parametrize(
    ("build", "labels"),
    [
        (_ecma_loudness, ["$N(l)$"]),
        (_ecma_loudness_two_ears, ["Both ears", "Left ear", "Right ear"]),
    ],
)
def test_ecma_names_whose_loudness_each_trace_over_time_is(
    build: Callable[[], ph.psychoacoustics.EcmaLoudness], labels: list[str]
) -> None:
    res = build()
    _, ax_time = res.plot()
    traces = [line for line in ax_time.lines if np.size(line.get_xdata()) > 2]
    assert [line.get_label() for line in traces] == labels
    for line, heard in zip(traces, (res, res.left_ear, res.right_ear), strict=False):
        assert heard is not None
        np.testing.assert_allclose(line.get_ydata(), heard.loudness_vs_time)
    plt.close("all")
