#  Copyright (c) 2026. Jose Manuel Requena Plens

"""One-line canonical figures for the library's result objects.

Every public result dataclass exposes a thin ``plot(ax=None, **kwargs)``
method that delegates to a rendering function in this module, reproducing
the essence of its documentation figure in a single call::

    res = room_parameters(ir, fs)
    res.plot()

matplotlib is a *soft* dependency: importing :mod:`phonometry` and running
any computation works without it, and only calling ``.plot()`` (or the
functions here) requires it.  The import is therefore performed lazily and
raises a clear :class:`ImportError` with installation guidance when the
package is missing, mirroring :func:`phonometry.filters.design._showfilter`.

The functions are pure renderers: they never call ``plt.show``; when ``ax``
is ``None`` they create a fresh figure and axes, and they always *return*
the :class:`~matplotlib.axes.Axes` (or a tuple of axes, top panel first, for
a multi-panel figure drawn without ``ax``) so the plot can be composed into a
larger layout.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Final, Literal, cast, overload

import numpy as np

from .._internal.extras import PLOT_INSTALL_HINT
from .._internal.validation import real_number, require_scalar

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from types import ModuleType

    from matplotlib.axes import Axes
    from matplotlib.collections import Collection
    from matplotlib.container import BarContainer
    from matplotlib.legend import Legend
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Rectangle
    from matplotlib.path import Path
    from matplotlib.projections.polar import PolarAxes
    from matplotlib.transforms import Bbox
    from matplotlib.typing import ColorType, LegendLocType
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import ThreePanels, TwoPanels
    from ..emission._sound_power_anechoic import PrecisionSoundPowerResult
    from ..emission._sound_power_in_duct import InDuctSoundPowerResult
    from ..emission._sound_power_intensity import (
        PrecisionIntensityResult,
        SoundPowerIntensityResult,
    )
    from ..emission._sound_power_intensity_points import (
        DiscretePointIntensityResult,
    )
    from ..emission._sound_power_reverberation import (
        ReverberationSoundEnergyResult,
        ReverberationSoundPowerResult,
    )
    from ..emission.sound_power import SoundEnergyResult, SoundPowerResult
    from ..room.acoustics import RoomAcousticsResult

_INSTALL_HINT = PLOT_INSTALL_HINT

#: Nominal octave-band centres used by the STI computation (125 Hz - 8 kHz).
_STI_BAND_CENTERS = (125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)

#: Default legend placement shared by the band-spectrum figures.
_LEGEND_UPPER_RIGHT: Final = "upper right"
#: Legend placement for the range-axis figures, whose curves fall to the right.
_LEGEND_LOWER_LEFT: Final = "lower left"
#: Legend placement for the figures whose curves fall to the left instead.
_LEGEND_UPPER_LEFT: Final = "upper left"
#: Matplotlib ``textcoords`` mode for an annotation set a few points from its
#: anchor, shared by every renderer that places one.
_OFFSET_POINTS: Final = "offset points"

# ---------------------------------------------------------------------------
# Shared artist colors (matplotlib "tab10" hues plus neutral greys).
#
# The measured/primary series is drawn in _C_PRIMARY, reference curves and
# limit lines in _C_REFERENCE, unfavourable/secondary annotations in
# _C_SECONDARY, and de-emphasised context (invalid bands, threshold guides,
# curve families, companion series) in the single neutral _C_MUTED.
#
# Two renderers keep a fixed per-metric identity color instead: ECMA-418-2
# tonality is red and roughness is brown across the documentation, so those
# literals live in their renderers with a comment, not here.
# ---------------------------------------------------------------------------
_C_PRIMARY: Final = "#1f77b4"
_C_PRIMARY_LIGHT: Final = "#aec7e8"
_C_REFERENCE: Final = "#d62728"
_C_SECONDARY: Final = "#ff7f0e"
_C_SECONDARY_LIGHT: Final = "#ffbb78"
_C_TERTIARY: Final = "#2ca02c"
_C_QUATERNARY: Final = "#9467bd"
_C_MUTED: Final = "#9e9e9e"
_C_EDGE: Final = "#555555"

#: Standard-normal quantile of 0.9 (the 10 % / 90 % fractile offset).
_Z90: Final = 1.2816

#: One kilohertz in hertz: a band centre at or above it is labelled with the
#: short "k" suffix (1k, 2k) after being scaled down by the same value.
_HZ_PER_KHZ: Final = 1000.0

#: Half the 1 dB quantum of an integer ISO 717 rating: a gap of at least this
#: between the rating and the 500 Hz read value means the octave-band -5 dB
#: reduction (ISO 717-2 Clause 4.3.2) applied, not mere integer rounding.
_RATING_ROUNDING_HALF_DB: Final = 0.5

# ---------------------------------------------------------------------------
# Signed wave-field colormaps: the zero of a diverging field should blend
# into the page, so the default is picked from the axes background at draw
# time -- RdBu_r (white centre) on a light background and the registered
# phonometry_field_dark (black centre) on a dark one.
# ---------------------------------------------------------------------------

#: Diverging wave-field colormap of a light axes background (white centre).
_FIELD_CMAP_LIGHT: Final = "RdBu_r"
#: Diverging wave-field colormap of a dark axes background (black centre).
_FIELD_CMAP_DARK: Final = "phonometry_field_dark"

#: Where a page stops taking black ink and starts taking white, in WCAG 2.2
#: relative luminance. Derived rather than chosen: the contrast of white on a
#: page of luminance ``Y`` is ``1.05 / (Y + 0.05)`` and that of black on it is
#: ``(Y + 0.05) / 0.05``, and the two are equal at
#: ``sqrt(1.05 * 0.05) - 0.05``. Below it white reads better than black, which
#: is exactly what "a dark page" has to mean to the two things that ask: the
#: centre of the wave-field colormap, and the chip a label is written on.
_DARK_BACKGROUND_LUMINANCE_MAX: Final = float(np.sqrt(1.05 * 0.05) - 0.05)


def _register_field_dark_cmap() -> None:
    """Register ``phonometry_field_dark``, the dark-background wave-field map.

    Matplotlib's diverging ``berlin`` map anchors on a dark centre, but its
    centre is a dark maroon that reads as a wash over a dark page.  The
    registered map subtracts that centre bias instead of scaling it away::

        out(x) = clip(berlin(x) - w(x) * berlin(0.5), 0, 1)

    with the weight ``w(x)`` falling linearly from 1 at the centre to 0 at
    60 % amplitude.  Zero maps to true black (the field blends into a dark
    background exactly as the white centre of ``RdBu_r`` blends into a light
    one), while low-amplitude *differences* keep their size (a
    multiplicative fade toward black would crush them into invisibility).
    """
    import matplotlib as mpl
    from matplotlib.colors import LinearSegmentedColormap

    if _FIELD_CMAP_DARK in mpl.colormaps:
        return
    base = mpl.colormaps["berlin"]
    xs = np.linspace(0.0, 1.0, 256)
    cols = base(xs)[:, :3]
    c0 = np.asarray(base(0.5)[:3])
    w = np.clip(1.0 - np.abs(2.0 * xs - 1.0) / 0.6, 0.0, 1.0)
    out = np.clip(cols - w[:, None] * c0, 0.0, 1.0)
    mpl.colormaps.register(LinearSegmentedColormap.from_list(_FIELD_CMAP_DARK, out))


def page_is_dark(ax: Axes | None) -> bool:
    """Whether the page *ax* is drawn on is a dark one.

    Reads the axes patch color, so a ``dark_background`` style or any
    explicitly dark facecolor is honoured without the caller saying so. The
    one place that question is answered, for every artist whose colour has to
    flip with the page.

    Through :func:`relative_luminance`, which linearises the sRGB channels
    before weighting them, and against a threshold derived from that same
    scale (:data:`_DARK_BACKGROUND_LUMINANCE_MAX`). Applying the weights to
    the gamma-encoded channels instead (Rec. 709 luma, which is what stood
    here) and comparing against a flat 0.5 answers a slightly different
    question with a threshold picked for the look of it. The two agree on
    every page in the corpus and disagree on about a seventh of the sRGB
    cube; where they part, this one is right by construction. A mid grey is
    the case to hold on to: ``#808080`` has a relative luminance of 0.216, so
    black on it out-contrasts white 5.3 to 4.0, and it is a light page under
    both rules.
    """
    return relative_luminance(_page_color(ax, None)) < _DARK_BACKGROUND_LUMINANCE_MAX


def _field_cmap(ax: Axes) -> str:
    """Background-aware diverging colormap name for a signed wave field.

    Returns the map whose centre matches the page.  Registers
    :data:`_FIELD_CMAP_DARK` on first use, so the name is also available for
    an explicit ``cmap`` override.
    """
    _register_field_dark_cmap()
    return _FIELD_CMAP_DARK if page_is_dark(ax) else _FIELD_CMAP_LIGHT


# ---------------------------------------------------------------------------
# Background-aware shaded fills: the same idea as _field_cmap applied to the
# opaque area regions (acceptance corridors, period zones, tolerance bands).
# An alpha-composited fill cannot be legible on both pages at once -- 10 % of a
# mid hue is a pale tint over white but lands within a couple of levels of the
# near-black dark page -- so the wash is *derived* from the page instead, and
# returned opaque (svglib drops alpha when a fiche figure is rendered to PDF).
# ---------------------------------------------------------------------------

#: sRGB (IEC 61966-2-1) to CIE XYZ matrix, D65 white, 2 degree observer.
_SRGB_TO_XYZ: Final = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)

#: sRGB transfer-function threshold (IEC 61966-2-1): encoded channel values at
#: or below it decode through the linear segment (/ 12.92), not the power law.
_SRGB_LINEAR_THRESHOLD: Final = 0.04045

#: CIE D65 reference white in XYZ, the sRGB adopted white point.
_D65_WHITE: Final = np.array([0.95047, 1.00000, 1.08883])

#: CIE standard actual response constants (CIE 15:2004), 216/24389 and 24389/27.
_LAB_EPSILON: Final = 216.0 / 24389.0
_LAB_KAPPA: Final = 24389.0 / 27.0

#: Perceptual distance a derived fill keeps from the page it is drawn on.
#: A CIEDE2000 difference of 1 is the just-noticeable difference, 2-3 is
#: "visible when looked for", and a difference read at a glance without
#: hunting starts around 10; a documentation figure is skimmed rather than
#: inspected, so the wash is placed just above that with a margin over the
#: threshold ``scripts/check_figure_contrast.py`` gates on.
_FILL_DELTA_E: Final = 12.0

#: Mixing weights are searched on this fixed grid rather than by bisection, so
#: the returned colour is a quantised function of its inputs and the figure
#: bytes stay reproducible (a bisection would let a last-bit difference in the
#: colour-difference evaluation walk into a different final weight).
_FILL_WEIGHT_STEPS: Final = 512

#: Contrast ratio a de-emphasised *stroke* keeps against the page it is drawn
#: on.  3:1 is the WCAG 2.2 non-text minimum, written for exactly this: a
#: graphical object whose shape carries the meaning.  A fill is measured
#: perceptually instead (:data:`_FILL_DELTA_E`) because a wash covers enough
#: area for hue and chroma to register; a line is one or two pixels wide, so
#: only the luminance step against the page survives, and that is what the
#: WCAG ratio measures.
_LINE_CONTRAST_MIN: Final = 3.0


def _srgb_to_lab(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    """CIE L*a*b* (D65, 2 degree observer) of a 0-1 sRGB triple."""
    channels = np.asarray(rgb, dtype=np.float64)
    linear = np.where(
        channels <= _SRGB_LINEAR_THRESHOLD,
        channels / 12.92,
        ((channels + 0.055) / 1.055) ** 2.4,
    )
    ratio = (_SRGB_TO_XYZ @ linear) / _D65_WHITE
    f = np.where(
        ratio > _LAB_EPSILON,
        np.cbrt(ratio),
        (_LAB_KAPPA * ratio + 16.0) / 116.0,
    )
    return (
        float(116.0 * f[1] - 16.0),
        float(500.0 * (f[0] - f[1])),
        float(200.0 * (f[1] - f[2])),
    )


def delta_e_2000(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> float:
    """CIEDE2000 colour difference between two 0-1 sRGB triples.

    The CIE's current colour-difference formula (CIE 142-2001), implemented
    from the notes and reference data of Sharma, Wu and Dalal (2005), *The
    CIEDE2000 color-difference formula: implementation notes, supplementary
    test data, and mathematical observations*, Color Research & Application
    30(1), 21-30, with unit parametric factors ``kL = kC = kH = 1``.  A value
    of about 1 is the just-noticeable difference.

    :param first: First colour as an ``(r, g, b)`` triple in 0-1 sRGB.
    :param second: Second colour, same convention.
    :return: The colour difference ``dE00``, zero for identical colours.
    """
    l_1, a_1, b_1 = _srgb_to_lab(first)
    l_2, a_2, b_2 = _srgb_to_lab(second)

    c_mean = 0.5 * (np.hypot(a_1, b_1) + np.hypot(a_2, b_2))
    g = 0.5 * (1.0 - np.sqrt(c_mean**7 / (c_mean**7 + 25.0**7)))
    ap_1, ap_2 = (1.0 + g) * a_1, (1.0 + g) * a_2
    cp_1, cp_2 = np.hypot(ap_1, b_1), np.hypot(ap_2, b_2)
    hp_1 = float(np.degrees(np.arctan2(b_1, ap_1)) % 360.0) if (ap_1 or b_1) else 0.0
    hp_2 = float(np.degrees(np.arctan2(b_2, ap_2)) % 360.0) if (ap_2 or b_2) else 0.0

    # "C'1 C'2 = 0" in the standard's notation: one of the pair is neutral, so
    # its hue angle is undefined and every hue term drops out. Tested on the
    # two factors rather than on their product, which would also underflow to
    # zero for a pair of very small but non-zero chromas.
    neutral_pair = not cp_1 or not cp_2

    d_l = l_2 - l_1
    d_c = cp_2 - cp_1
    if neutral_pair:
        d_h = 0.0
    # Degrees of a half and of a whole turn.
    elif abs(hp_2 - hp_1) <= 180.0:  # noqa: PLR2004
        d_h = hp_2 - hp_1
    else:
        d_h = hp_2 - hp_1 - 360.0 * float(np.sign(hp_2 - hp_1))
    d_hh = 2.0 * np.sqrt(cp_1 * cp_2) * np.sin(np.radians(d_h) / 2.0)

    l_bar = 0.5 * (l_1 + l_2)
    c_bar = 0.5 * (cp_1 + cp_2)
    if neutral_pair:
        h_bar = hp_1 + hp_2
    # Degrees of a half and of a whole turn.
    elif abs(hp_1 - hp_2) <= 180.0:  # noqa: PLR2004
        h_bar = 0.5 * (hp_1 + hp_2)
    # Degrees of a half and of a whole turn.
    elif hp_1 + hp_2 < 360.0:  # noqa: PLR2004
        h_bar = 0.5 * (hp_1 + hp_2 + 360.0)
    else:
        h_bar = 0.5 * (hp_1 + hp_2 - 360.0)

    t = (
        1.0
        - 0.17 * np.cos(np.radians(h_bar - 30.0))
        + 0.24 * np.cos(np.radians(2.0 * h_bar))
        + 0.32 * np.cos(np.radians(3.0 * h_bar + 6.0))
        - 0.20 * np.cos(np.radians(4.0 * h_bar - 63.0))
    )
    s_l = 1.0 + 0.015 * (l_bar - 50.0) ** 2 / np.sqrt(20.0 + (l_bar - 50.0) ** 2)
    s_c = 1.0 + 0.045 * c_bar
    s_h = 1.0 + 0.015 * c_bar * t
    d_theta = 30.0 * np.exp(-(((h_bar - 275.0) / 25.0) ** 2))
    r_t = (
        -2.0
        * np.sqrt(c_bar**7 / (c_bar**7 + 25.0**7))
        * np.sin(np.radians(2.0 * d_theta))
    )

    return float(
        np.sqrt(
            (d_l / s_l) ** 2
            + (d_c / s_c) ** 2
            + (d_hh / s_h) ** 2
            + r_t * (d_c / s_c) * (d_hh / s_h)
        )
    )


def _page_color(ax: Axes | None, background: str | None) -> tuple[float, float, float]:
    """The page a fill will be drawn on, as a 0-1 sRGB triple.

    Explicit ``background`` wins; otherwise the axes patch colour is read (so
    a ``dark_background`` style, or any explicitly dark facecolor, is
    honoured), falling back to the ``axes.facecolor`` setting when there is no
    axes yet.
    """
    from matplotlib import rcParams
    from matplotlib.colors import to_rgb

    if background is not None:
        return to_rgb(background)
    if ax is not None:
        return to_rgb(ax.get_facecolor())
    return to_rgb(rcParams["axes.facecolor"])


def theme_fill(
    color: ColorType,
    ax: Axes | None = None,
    *,
    background: str | None = None,
    delta_e: float = _FILL_DELTA_E,
) -> tuple[float, float, float]:
    """Opaque wash of ``color`` that stays legible on the page it is drawn on.

    Shading an area with ``alpha`` composites the hue onto whatever is behind
    it, which is why the same call reads as a pale tint on the white page and
    disappears into the near-black one: 10 % of a mid hue over black is within
    a couple of levels of black.  This mixes the page colour *towards* the hue
    instead, by the smallest amount that puts the result :data:`_FILL_DELTA_E`
    away from the page in :func:`delta_e_2000`.  The direction takes care of
    itself: over a light page the wash is a pale tint of the hue, over a dark
    one it is a raised shade of it, exactly as :func:`_field_cmap` picks the
    diverging map whose centre matches the page.

    The result is opaque, so it survives the fiche PDF pipeline (svglib drops
    alpha) and does not darken the gridlines it covers; pass it as ``color``
    and leave ``alpha`` unset::

        ax.fill_between(f, lower, upper, color=theme_fill(_C_PRIMARY, ax))

    Pass a saturated hue: a colour already close to the page (a pale tint, or
    white over white) has nowhere to move, and the strongest available wash,
    the hue itself, is returned instead.

    :param color: Base hue, any matplotlib colour specification.
    :param ax: Axes whose patch colour is the page; ``None`` reads the current
        ``axes.facecolor`` setting.
    :param background: Explicit page colour, overriding ``ax``.
    :param delta_e: Target CIEDE2000 distance from the page.
    :return: The wash as an ``(r, g, b)`` triple in 0-1 sRGB.
    """
    from matplotlib.colors import to_rgb

    hue = to_rgb(color)
    page = _page_color(ax, background)
    weight = _fill_weight(hue, page, delta_e)
    red, green, blue = (p + weight * (h - p) for p, h in zip(page, hue, strict=True))
    return (red, green, blue)


def theme_fill_alpha(
    color: ColorType,
    ax: Axes | None = None,
    *,
    background: str | None = None,
    delta_e: float = _FILL_DELTA_E,
) -> float:
    """Opacity at which ``color`` reaches :func:`theme_fill`'s contrast.

    Compositing a hue at opacity ``a`` over the page and mixing the page
    towards that hue by weight ``a`` are the same colour, so this is the same
    computation as :func:`theme_fill` read as an opacity instead of a colour.
    Prefer :func:`theme_fill`: an opaque wash survives the fiche PDF pipeline
    and never dulls what it covers.  Use this only where fills genuinely have
    to blend (overlapping directivity lobes, nested uncertainty bands, a
    wash over a hand-drawn polar grid) and the alternative would be hiding
    one artist behind another.

    :param color: Base hue, any matplotlib colour specification.
    :param ax: Axes whose patch colour is the page.
    :param background: Explicit page colour, overriding ``ax``.
    :param delta_e: Target CIEDE2000 distance from the page.
    :return: The opacity to pass as ``alpha``, in 0-1.
    """
    from matplotlib.colors import to_rgb

    return _fill_weight(to_rgb(color), _page_color(ax, background), delta_e)


@lru_cache(maxsize=256)
def _fill_weight(
    hue: tuple[float, float, float],
    page: tuple[float, float, float],
    delta_e: float,
) -> float:
    """Smallest grid weight mixing ``page`` towards ``hue`` to reach ``delta_e``.

    Cached: a figure draws the same handful of hues on the same two pages over
    and over, and each miss walks the :data:`_FILL_WEIGHT_STEPS` grid.
    """
    for step in range(1, _FILL_WEIGHT_STEPS + 1):
        weight = step / _FILL_WEIGHT_STEPS
        red, green, blue = (
            p + weight * (h - p) for p, h in zip(page, hue, strict=True)
        )
        if delta_e_2000((red, green, blue), page) >= delta_e:
            return weight
    return 1.0


def relative_luminance(color: tuple[float, float, float]) -> float:
    """WCAG 2.2 relative luminance of a 0-1 sRGB triple."""
    linear = [
        c / 12.92 if c <= _SRGB_LINEAR_THRESHOLD else ((c + 0.055) / 1.055) ** 2.4
        for c in color
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(
    first: tuple[float, float, float], second: tuple[float, float, float]
) -> float:
    """WCAG 2.2 contrast ratio between two 0-1 sRGB triples, 1 to 21."""
    light, dark = sorted(
        (relative_luminance(first), relative_luminance(second)), reverse=True
    )
    return (light + 0.05) / (dark + 0.05)


def theme_line(
    color: ColorType,
    ax: Axes | None = None,
    *,
    quiet: float,
    background: str | None = None,
    ratio: float = _LINE_CONTRAST_MIN,
) -> tuple[float, float, float]:
    """De-emphasised *stroke* colour that still reads on the page it sits on.

    The line counterpart of :func:`theme_fill`, and the answer to the same
    mistake: ``alpha`` is not a dimming knob, it is a mix with whatever is
    behind.  A companion curve drawn at ``alpha=0.55`` of a hue composites
    *towards the page*, so one call reads as a soft tint of the hue on the
    white page and lands within a couple of levels of the near-black one:
    the ISO 3745 microphone hemisphere shipped invisible exactly that way.  A
    stroke has no area for hue to register either, so what is left on a dark
    page is nothing at all.

    ``quiet`` is the emphasis the author wanted, on the scale the ``alpha`` it
    replaces used: 0 is the page and 1 is the hue at full strength.  The
    colour returned is that mix made opaque: identical on the light page,
    where the mix was legible all along, and *raised* towards the hue on any
    page where it would not clear ``ratio``.  So the light theme keeps the
    tint it had, the dark theme gets a colour that can be seen, and the
    hierarchy the author drew (this line is quieter than that one) survives
    on both.

    Being opaque, it also stops the line dulling the gridlines it crosses and
    survives the fiche PDF pipeline, which drops alpha::

        ax.plot(f, companion, color=theme_line(_C_PRIMARY, ax, quiet=0.55))

    :param color: Base hue, any matplotlib colour specification.  Pass the
        page's own ink (``ax.xaxis.label.get_color()``) for a neutral line:
        mixing the page towards its ink darkens on white and lightens on
        black, which is the grey that was wanted on both.
    :param ax: Axes whose patch colour is the page; ``None`` reads the current
        ``axes.facecolor`` setting.
    :param quiet: Emphasis in 0-1, read as the ``alpha`` it replaces.
    :param background: Explicit page colour, overriding ``ax``.
    :param ratio: Minimum WCAG contrast against the page; the default is the
        2.2 non-text minimum of 3:1.
    :return: The stroke colour as an ``(r, g, b)`` triple in 0-1 sRGB.
    :raises TypeError: if ``quiet`` is not a single number.
    """
    require_scalar(quiet, "quiet")
    from matplotlib.colors import to_rgb

    if not 0.0 <= quiet <= 1.0:
        msg = "'quiet' must be in 0-1."
        raise ValueError(msg)
    hue = to_rgb(color)
    page = _page_color(ax, background)
    weight = max(quiet, _line_weight(hue, page, ratio))
    red, green, blue = (p + weight * (h - p) for p, h in zip(page, hue, strict=True))
    return (red, green, blue)


@lru_cache(maxsize=256)
def _line_weight(
    hue: tuple[float, float, float],
    page: tuple[float, float, float],
    ratio: float,
) -> float:
    """Smallest grid weight mixing ``page`` towards ``hue`` to reach ``ratio``.

    The same fixed grid as :func:`_fill_weight`, for the same reason: the
    weight has to be a quantised function of its inputs or the committed
    figure bytes drift.  A hue too close to the page to reach ``ratio`` at all
    (a pale tint asked to carry a line over white) returns the hue itself,
    which is the strongest the caller offered.
    """
    for step in range(1, _FILL_WEIGHT_STEPS + 1):
        weight = step / _FILL_WEIGHT_STEPS
        red, green, blue = (
            p + weight * (h - p) for p, h in zip(page, hue, strict=True)
        )
        if contrast_ratio((red, green, blue), page) >= ratio:
            return weight
    return 1.0


#: Axis label of every frequency abscissa these shared renderers draw.
_LABEL_FREQUENCY_HZ: Final = "Frequency [Hz]"

#: Spanish translations of the handful of fixed strings these *shared*
#: renderers set directly (axis labels, generic legend entries). Each
#: ``_plot/<domain>.py`` module carries its own richer ``_STRINGS``/``_t`` for
#: titles and quantity-specific text; ``_t`` here only covers what common.py
#: itself draws, so a domain module that passes an already-localised string
#: through (e.g. an ``xlabel`` built with its own ``_t``) gets it back
#: unchanged: the lookup misses and falls back to the given text. English is
#: always a no-op, so the byte-identical English guarantee holds.
_STRINGS: dict[str, str] = {
    _LABEL_FREQUENCY_HZ: "Frecuencia [Hz]",
    "Band": "Banda",
    "Measured": "Medido",
    "Shifted reference": "Referencia desplazada",
    "Unfavourable deviations": "Desviaciones desfavorables",
    "Time [s]": "Tiempo [s]",
    "Sample": "Muestra",
    "10-90 % fractile band": "Banda de fractiles 10-90 %",
}


def _t(text: str, language: Language = "en") -> str:
    """Localise a fixed string; English is returned verbatim (byte-identical)."""
    return _STRINGS.get(text, text) if language == "es" else text


def _import_pyplot() -> ModuleType:
    """Import :mod:`matplotlib.pyplot` lazily with an actionable error."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:  # pragma: no cover - exercised via monkeypatch
        raise ImportError(_INSTALL_HINT) from exc
    return plt


def _new_axes() -> Axes:
    """Create a single fresh figure + axes and return the axes."""
    plt = _import_pyplot()
    _fig, ax = plt.subplots()
    return cast("Axes", ax)


def _new_polar_axes() -> PolarAxes:
    """Create a single fresh polar figure + axes and return the axes."""
    plt = _import_pyplot()
    _fig, ax = plt.subplots(subplot_kw={"projection": "polar"})
    return cast("PolarAxes", ax)


def _polar_axes(ax: Axes | None, *, purpose: str = "") -> PolarAxes:
    """The polar axes to draw on: ``ax`` when it is polar, a new one for ``None``.

    :param ax: The caller's axes, or ``None`` to create a polar figure.
    :param purpose: What needs the polar axes, appended to the refusal
        (``" for the response view"``), for a plot that draws its other views
        on a cartesian one.
    :return: ``ax``, typed as the polar axes it is, or a new one.
    :raises ValueError: If ``ax`` is not a polar axes.
    """
    if ax is None:
        return _new_polar_axes()
    if getattr(ax, "name", None) != "polar":
        msg = (
            "'ax' must be a polar axes (subplot_kw={'projection': 'polar'})"
            f"{purpose}; pass ax=None to create one."
        )
        raise ValueError(msg)
    return cast("PolarAxes", ax)


@overload
def _new_axes_column(n: Literal[2], **kwargs: Any) -> TwoPanels: ...


@overload
def _new_axes_column(n: Literal[3], **kwargs: Any) -> ThreePanels: ...


def _new_axes_column(n: Literal[2, 3], **kwargs: Any) -> tuple[Axes, ...]:
    """Create a stacked column of ``n`` axes and return them as a tuple, top first."""
    plt = _import_pyplot()
    _fig, axes = plt.subplots(n, 1, **kwargs)
    return tuple(cast("Axes", ax) for ax in np.atleast_1d(axes))


#: Matplotlib property aliases, long spelling to short. Since matplotlib 3.3 a
#: call that receives both spellings of one property is a ``TypeError`` ("Got
#: both 'color' and 'c', which are aliases of one another"), so a renderer that
#: injects its own default under one spelling breaks every caller who wrote the
#: other. Only the pairs the renderers actually default are listed.
_STYLE_ALIASES: dict[str, str] = {
    "color": "c",
    "linestyle": "ls",
    "linewidth": "lw",
    "markeredgecolor": "mec",
    "markeredgewidth": "mew",
    "markerfacecolor": "mfc",
    "markersize": "ms",
}
#: The same table read from the short spelling.
_STYLE_ALIASES_INVERSE: dict[str, str] = {
    short: long for long, short in _STYLE_ALIASES.items()
}

#: Sentinel for the style helpers, so that a caller who passed ``color=None``
#: on purpose is told apart from one who passed no colour at all.
_MISSING: Final = object()


def style_default(kwargs: dict[str, Any], name: str, value: object) -> None:
    """Default a style keyword unless the caller gave it under either spelling.

    ``kwargs.setdefault("color", ...)`` is not enough for the properties that
    matplotlib aliases: a caller who passed ``c=`` gets both spellings and the
    artist refuses the call. This defaults ``name`` only when neither it nor
    its alias is present.

    :param kwargs: The keyword mapping about to be forwarded to an artist,
        modified in place.
    :param name: The property to default, in either spelling.
    :param value: The default to install if the caller expressed no opinion.
    """
    alias = _STYLE_ALIASES.get(name) or _STYLE_ALIASES_INVERSE.get(name)
    if name in kwargs or (alias is not None and alias in kwargs):
        return
    kwargs[name] = value


def style_get[StyleT](kwargs: dict[str, Any], name: str, default: StyleT) -> StyleT:
    """Read a style keyword whichever of its two spellings the caller used.

    A renderer that draws a second artist in the colour of the first reads the
    value back out of ``kwargs``. ``kwargs["color"]`` finds nothing when the
    caller wrote ``c=``, so the read raises ``KeyError`` on a call the primary
    artist accepted.

    :param kwargs: The keyword mapping, left unchanged.
    :param name: The property to read, in either spelling.
    :param default: What to return when neither spelling is present.
    :return: The caller's value, or *default*.
    """
    alias = _STYLE_ALIASES.get(name) or _STYLE_ALIASES_INVERSE.get(name)
    if name in kwargs:
        return cast("StyleT", kwargs[name])
    if alias is not None and alias in kwargs:
        return cast("StyleT", kwargs[alias])
    return default


def style_pop[StyleT](kwargs: dict[str, Any], name: str, default: StyleT) -> StyleT:
    """Take a style keyword out of *kwargs*, under either spelling.

    A renderer that spends a property on a second artist has to remove it, or
    the artist it forwards ``kwargs`` to receives it twice. ``kwargs.pop`` takes
    one spelling: with the other one the renderer silently draws its own default
    on the second artist and leaves the caller's value on the first, which is a
    figure in two colours and no error to say why.

    :param kwargs: The keyword mapping, with both spellings removed.
    :param name: The property to take, in either spelling.
    :param default: What to return when neither spelling is present.
    :return: The caller's value, or *default*.
    """
    alias = _STYLE_ALIASES.get(name) or _STYLE_ALIASES_INVERSE.get(name)
    taken: object = kwargs.pop(name, _MISSING)
    if alias is not None:
        from_alias: object = kwargs.pop(alias, _MISSING)
        if taken is _MISSING:
            taken = from_alias
    return default if taken is _MISSING else cast("StyleT", taken)


def refuse_fixed_keywords(
    kwargs: Mapping[str, Any], renderer: str, *names: str, reason: str
) -> None:
    """Refuse a keyword a renderer computes from the result it draws.

    A renderer's keywords reach the artist under the caller's
    (:func:`styled`), so a style the caller passes wins. A few are not style:
    the baseline of a bar measured from a floor, the error bars of a mean, the
    bins of a histogram, the extent of a field. One of those from the caller
    would draw the data where it was not measured, so it is refused, by name.

    :param kwargs: What the caller passed.
    :param renderer: The renderer's name, for the message.
    :param names: The keywords the renderer computes.
    :param reason: What the renderer computes them from, for the message.
    :raises TypeError: naming each of *names* the caller passed.
    """
    fixed = sorted(set(names) & set(kwargs))
    if fixed:
        msg = f"{renderer} {reason}; {', '.join(fixed)} cannot be overridden."
        raise TypeError(msg)


def styled(kwargs: dict[str, Any], **defaults: Any) -> dict[str, Any]:
    """The caller's keywords over a renderer's defaults, alias for alias.

    The literal ``{"color": _C_PRIMARY, "lw": 1.5, **kwargs}`` reads like a
    default and is not one: a caller who wrote ``c=`` ends up with both
    spellings in the same mapping, and the artist refuses the call. This is the
    same merge done through :func:`style_default`, so each default is installed
    only when the caller expressed no opinion under either name.

    :param kwargs: What the caller passed, which always wins.
    :param defaults: What the renderer would draw with otherwise.
    :return: A new mapping to forward to the artist.
    """
    merged = dict(kwargs)
    for name, value in defaults.items():
        style_default(merged, name, value)
    return merged


def _freq_axis(
    ax: Axes, freqs: NDArray[np.float64], *, language: Language = "en"
) -> None:
    """Configure a logarithmic frequency x-axis labelled with band centres."""
    import matplotlib.ticker as mticker

    ax.set_xscale("log")
    ax.set_xticks(list(freqs))
    ax.set_xticklabels(
        [_format_freq(f, language) for f in freqs], rotation=45, ha="right"
    )
    # Suppress the log-scale minor-tick labels (2x10^2, 3x10^2, ...) that would
    # otherwise collide with off-decade band centres such as 750 or 1500 Hz.
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xlabel(_t(_LABEL_FREQUENCY_HZ, language))


def _format_freq(f: float, language: Language = "en") -> str:
    """Short human label for a band centre frequency.

    The label is localised here rather than by :func:`~phonometry._i18n.localize_axes`:
    the band centres are installed with ``set_xticklabels``, which replaces the
    numeric formatter that pass reformats, so a Spanish figure would otherwise
    draw ``31.5`` and ``1.25k`` with an English decimal point.  English is a
    no-op, so the English figures stay byte-identical.
    """
    from .._i18n import decimal_comma

    text = f"{f / _HZ_PER_KHZ:g}k" if f >= _HZ_PER_KHZ else f"{f:g}"
    return decimal_comma(text, language)


#: Nominal octave-band centres (IEC 61672 / ISO 266) spanning the acoustic
#: range, used to label *continuous* logarithmic frequency axes.
_OCTAVE_NOMINAL: Final = (
    1.0,
    2.0,
    4.0,
    8.0,
    16.0,
    31.5,
    63.0,
    125.0,
    250.0,
    500.0,
    1000.0,
    2000.0,
    4000.0,
    8000.0,
    16000.0,
    31500.0,
    63000.0,
    125000.0,
)

#: Nominal one-third-octave centres for optional unlabelled minor ticks.
_THIRD_NOMINAL: Final = (
    1.0,
    1.25,
    1.6,
    2.0,
    2.5,
    3.15,
    4.0,
    5.0,
    6.3,
    8.0,
    10.0,
    12.5,
    16.0,
    20.0,
    25.0,
    31.5,
    40.0,
    50.0,
    63.0,
    80.0,
    100.0,
    125.0,
    160.0,
    200.0,
    250.0,
    315.0,
    400.0,
    500.0,
    630.0,
    800.0,
    1000.0,
    1250.0,
    1600.0,
    2000.0,
    2500.0,
    3150.0,
    4000.0,
    5000.0,
    6300.0,
    8000.0,
    10000.0,
    12500.0,
    16000.0,
    20000.0,
    25000.0,
    31500.0,
    40000.0,
    50000.0,
    63000.0,
    80000.0,
    100000.0,
    125000.0,
)


def format_frequency_axis(
    ax: Axes,
    fmin: float | None = None,
    fmax: float | None = None,
    *,
    minor: str | None = "thirds",
    language: Language = "en",
    axis: str = "x",
) -> None:
    """Label a *continuous* logarithmic frequency axis with band centres.

    Places major ticks at the nominal octave centres (16 Hz, 31.5 Hz, ...,
    16 kHz) that fall inside the axis range, labels them with the short
    :func:`_format_freq` form (``1k``, ``2k``, ...) and replaces the default
    power-of-ten log formatter (``10^2``, ``10^3``) that reads poorly in
    acoustics.  ``minor="thirds"`` adds unlabelled one-third-octave minor
    ticks; ``minor=None`` clears the minor ticks.  ``language="es"`` draws the
    off-decade centres with the Spanish decimal comma (``31,5``, “1,25k”),
    which the tick-label pass of :func:`~phonometry._i18n.localize_axes` cannot
    reach once the labels are fixed strings.

    The x-axis is switched to a log scale when it is not already one.  The
    tick set is clipped to the data range: pass ``fmin`` / ``fmax`` to fix it
    explicitly, otherwise the current axis limits (read after the data has
    been drawn) are used, so a plot that starts at 100 Hz is never dragged
    back to 16 Hz.  The function only touches ticks and never changes data.
    ``axis="y"`` labels the y-axis instead, for a display that puts time on
    the abscissa and frequency up the side, such as a spectrogram.
    """
    import matplotlib.ticker as mticker

    if axis not in {"x", "y"}:
        msg = f"axis must be 'x' or 'y'; got {axis!r}"
        raise ValueError(msg)
    target = ax.xaxis if axis == "x" else ax.yaxis
    if target.get_scale() != "log":
        if axis == "x":
            ax.set_xscale("log")
        else:
            ax.set_yscale("log")
    lo, hi = ax.get_xlim() if axis == "x" else ax.get_ylim()
    if fmin is not None:
        lo = fmin
    if fmax is not None:
        hi = fmax
    lo, hi = min(lo, hi), max(lo, hi)
    majors = [f for f in _OCTAVE_NOMINAL if lo <= f <= hi]
    # An octave label every octave is right for the audio band, and too many
    # for an axis that spans the ultrasonic: ten to a million is seventeen
    # labels on one panel, and at the high end -- where "31.5k" and "125k" are
    # the widest strings on the axis -- they run together into "16k31.5k63k".
    # Past four decades, label every third octave instead and let the rest
    # stand as unlabelled ticks; three octaves is close enough to a decade that
    # the axis still reads as one.
    stride = 3 if hi > lo * 10**4 else 1
    labelled = majors[::stride]
    target.set_major_locator(mticker.FixedLocator(majors))
    target.set_major_formatter(
        mticker.FixedFormatter(
            [_format_freq(f, language) if f in labelled else "" for f in majors]
        )
    )
    if minor == "thirds":
        minors = [f for f in _THIRD_NOMINAL if lo <= f <= hi and f not in majors]
        target.set_minor_locator(mticker.FixedLocator(minors))
    else:
        target.set_minor_locator(mticker.NullLocator())
    target.set_minor_formatter(mticker.NullFormatter())


def _band_axis(
    ax: Axes,
    labels_or_freqs: NDArray[np.floating[Any]] | Sequence[str] | Sequence[float],
    *,
    xlabel: str | None = _LABEL_FREQUENCY_HZ,
    language: Language = "en",
) -> NDArray[np.float64]:
    """Categorical band x-axis: evenly spaced positions labelled with centres.

    Band bars/curves are drawn on evenly spaced positions (a *linear* axis)
    so they stay legible; the tick labels carry the band centres (numeric
    input is shortened via :func:`_format_freq`) or the given strings.
    Returns the positions.  ``xlabel=None`` leaves the axis label untouched
    (e.g. a shared-x upper panel).
    """
    labels = [
        item
        if isinstance(item, str)
        else _format_freq(real_number(item, "labels_or_freqs"), language)
        for item in labels_or_freqs
    ]
    positions = np.arange(len(labels), dtype=np.float64)
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    if xlabel is not None:
        ax.set_xlabel(_t(xlabel, language))
    return positions


def _fractile_band(
    ax: Axes,
    freqs: NDArray[np.float64],
    median: NDArray[np.float64],
    spread_lower: NDArray[np.float64],
    spread_upper: NDArray[np.float64],
    *,
    color: str,
    floor: float | None = None,
    language: Language = "en",
) -> None:
    """Shade the 10-90 % fractile band around a median spectrum.

    The band spans ``median - z90*spread_lower`` to ``median +
    z90*spread_upper`` with the standard-normal :data:`_Z90` quantile;
    ``floor`` clamps the lower edge (e.g. NIPTS cannot be negative). The legend
    entry is drawn here, so it goes through this module's own :func:`_t` for
    parity with the localised labels its callers set.
    """
    lower = median - _Z90 * spread_lower
    if floor is not None:
        lower = np.maximum(lower, floor)
    ax.fill_between(
        freqs,
        lower,
        median + _Z90 * spread_upper,
        zorder=0,
        color=theme_fill(color, ax),
        label=_t("10-90 % fractile band", language),
    )


def _hatch_invalid(bars: BarContainer, mask: NDArray[np.bool_]) -> None:
    """Hatch (and outline) the bars flagged invalid/unusable by ``mask``."""
    for bar, bad in zip(bars, np.asarray(mask, dtype=bool), strict=True):
        if bad:
            bar.set_hatch("//")
            bar.set_edgecolor(_C_EDGE)


# ---------------------------------------------------------------------------
# Zwicker loudness (ISO 532-1)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ECMA-418-2 Sottek loudness
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# ISO 532-2 Moore-Glasberg loudness
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Electroacoustics: distortion & frequency response (IEC 60268-3 / Bendat)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Underwater acoustics (ISO 17208 ship radiated noise, ISO 18406 pile driving)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Speech transmission index (IEC 60268-16)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Weighted single-number ratings (ISO 717-1 / ISO 717-2)
# ---------------------------------------------------------------------------


def _plot_rating(
    frequencies: NDArray[np.float64],
    measured: NDArray[np.float64],
    reference: NDArray[np.float64],
    *,
    impact: bool,
    title: str,
    ylabel: str,
    measured_label: str = "Measured",
    ylim: tuple[float, float] | None = None,
    ax: Axes | None,
    language: Language = "en",
    **kwargs: Any,
) -> Axes:
    """Shared renderer for the shifted-reference rating figures.

    Draws the measured curve against the shifted reference and shades the
    unfavourable deviations: where the reference exceeds the measurement
    for airborne insulation and absorption (higher is better) and where the
    measurement exceeds the reference for impact sound (lower is better).
    Extra keyword arguments style the measured curve (its primary artist).
    """
    ax = ax if ax is not None else _new_axes()
    style_default(kwargs, "color", _C_PRIMARY)
    kwargs.setdefault("label", _t(measured_label, language))
    ax.plot(frequencies, measured, "o-", **kwargs)
    ax.plot(
        frequencies,
        reference,
        "s--",
        color=_C_REFERENCE,
        label=_t("Shifted reference", language),
    )
    unfavourable = _unfavourable_mask(
        measured=measured, reference=reference, impact=impact
    )
    ax.fill_between(
        frequencies,
        measured,
        reference,
        where=unfavourable.tolist(),
        color=_C_SECONDARY,
        alpha=0.4,
        label=_t("Unfavourable deviations", language),
        interpolate=True,
    )
    _freq_axis(ax, frequencies, language=language)
    ax.set_ylabel(ylabel)
    if ylim is not None:
        ax.set_ylim(*ylim)
    ax.set_title(title)
    ax.grid(visible=True, which="both", alpha=0.3)
    ax.legend(loc="best", fontsize="small")
    return ax


def _unfavourable_mask(
    measured: NDArray[np.float64], reference: NDArray[np.float64], *, impact: bool
) -> NDArray[np.bool_]:
    """Bands whose deviation is unfavourable.

    Airborne (ISO 717-1, higher is better): the reference exceeds the
    measurement.  Impact (ISO 717-2, lower is better): the measurement
    exceeds the reference (the opposite sign).
    """
    if impact:
        return np.asarray(measured > reference)
    return np.asarray(measured < reference)


def _annotate_impact_500(
    ax: Axes,
    frequencies: NDArray[np.float64],
    reference: NDArray[np.float64],
    rating: int,
    *,
    language: Language = "en",
) -> None:
    """Mark the 500 Hz read value on the reference curve and, when the
    octave-band -5 dB reduction applies (ISO 717-2 Clause 4.3.2), annotate
    the rating as ``read - 5 dB`` so the figure stays normatively truthful.
    """
    from .._i18n import format_number

    if frequencies.size == 0:
        return
    idx = int(np.argmin(np.abs(frequencies - 500.0)))
    read_value = real_number(reference[idx], "reference")
    read_str = format_number(read_value, language, decimals=0)
    read_label = (
        f"lectura 500 Hz = {read_str} dB"
        if language == "es"
        else f"500 Hz read = {read_str} dB"
    )
    ax.plot(
        [frequencies[idx]],
        [read_value],
        marker="D",
        ls="",
        color=_C_REFERENCE,
        ms=9,
        mfc="none",
        mew=1.6,
        zorder=5,
        label=read_label,
    )
    offset = rating - read_value
    if abs(offset) >= _RATING_ROUNDING_HALF_DB:  # octave-band -5 dB rule (Clause 4.3.2)
        rating_str = format_number(rating, language, decimals=0)
        # The sign between the read value and "5 dB" is a subtraction operator,
        # so it is set with the typographic minus, not the ASCII hyphen.
        annotation = (
            f"índice = {rating_str} dB = {read_str} − 5 dB (regla de octava)"
            if language == "es"
            else f"rating = {rating_str} dB = {read_str} − 5 dB (octave rule)"
        )
        ax.annotate(
            annotation,
            xy=(frequencies[idx], read_value),
            xytext=(0.0, -32.0),
            textcoords=_OFFSET_POINTS,
            ha="center",
            fontsize="small",
            arrowprops={"arrowstyle": "->", "color": _C_EDGE},
        )
    ax.legend(loc="best", fontsize="small")


def _facade_x_axis(
    ax: Axes, freqs: NDArray[np.float64] | None, n: int, *, language: Language = "en"
) -> NDArray[np.float64]:
    """Frequency x-axis when centres are known, else a labelled band index."""
    if freqs is None:
        x = np.arange(n, dtype=np.float64)
        ax.set_xticks(x)
        band_word = _t("Band", language)
        ax.set_xticklabels(
            [f"{band_word} {i + 1}" for i in range(n)], rotation=45, ha="right"
        )
        ax.set_xlabel(_t("Band", language))
        return x
    x = np.asarray(freqs, dtype=np.float64)
    _freq_axis(ax, x, language=language)
    return x


# ---------------------------------------------------------------------------
# Room acoustics (ISO 3382)
# ---------------------------------------------------------------------------


#: The keywords with which a caller colors the faces of a set of bars
#: (``ax.bar`` has no ``c``). With any of them the bars are the caller's color
#: whatever the flags of their values say.
_BAR_COLOR_KEYWORDS: Final = ("color", "facecolor", "fc")


def _legend_key(
    ax: Axes, label: str, *, like: Patch | None = None, **kwargs: Any
) -> Rectangle:
    """Give ``ax`` a legend entry that no drawn artist decides.

    A rectangle with a label and no extent: it draws nothing, the axes leave
    it out of their data limits, and the legend lists it as it lists any
    labelled artist, so the entry is there however often the legend is built
    again, by the renderer, by a fiche that moves it or by the caller.

    :param ax: The axes whose legend gets the entry.
    :param label: The text of the entry.
    :param like: A drawn patch the swatch is to look like: its face, edge,
        line width, hatching and opacity are copied, so the entry follows
        whatever style the caller gave the artists it stands for.
    :param kwargs: The look of its swatch, as ``Rectangle`` takes it, over
        that of ``like``.
    :return: The rectangle, already on the axes.
    """
    from matplotlib.patches import Rectangle

    key = Rectangle((0.0, 0.0), 0.0, 0.0)
    if like is not None:
        key.update_from(like)
    key.set(label=label, **kwargs)
    ax.add_patch(key)
    return key


def _series_legend_key(
    ax: Axes,
    bars: BarContainer,
    name: str,
    accepted: NDArray[np.intp],
    *,
    color: str,
    own_colors: bool,
) -> None:
    """The legend entry of one decay-time series, a copy of its first accepted bar.

    A series with no accepted bar is entered as its first bar, in the color of
    the series unless the caller gave the bars colors of their own; a series
    with no bar at all is entered in the color of the series.

    :param ax: The axes whose legend gets the entry.
    :param bars: The bars of the series, not hatched yet.
    :param name: The text of the entry.
    :param accepted: Indices of the bars a flag accepts.
    :param color: The color of the series.
    :param own_colors: Whether the caller gave the bars colors of their own.
    """
    if not len(bars.patches):
        _legend_key(ax, name, facecolor=color)
        return
    key = _legend_key(
        ax, name, like=bars.patches[int(accepted[0]) if accepted.size else 0]
    )
    if not accepted.size and not own_colors:
        key.set_facecolor(color)


def _draw_decay_times(
    ax: Axes, positions: NDArray[np.float64], result: RoomAcousticsResult, **kwargs: Any
) -> Rectangle | None:
    """Grouped EDT/T20/T30 bars, the bands a flag rejects hatched and greyed.

    A bar is hatched where ``edt_valid``, ``t20_valid`` or ``t30_valid`` of
    the result is false: the value could not be evaluated, the range of the
    band is too short for it, the band is too narrow to resolve the decay
    (ISO 3382-2:2008, 7.3), or the curve it is fitted to is far from a
    straight line (ISO 3382-1:2009, Clause 6), which EDT is asked only where it
    is over twice the T20 of its band, or the times of the band are not those of
    a decay: an EDT over three times its T20, or a T20 over 1.25 times its T30
    beyond the scatter of the two, levels of this library.

    The legend is not left to the bars. Matplotlib draws the entry of a group
    of bars from its first bar, so a result whose lowest band is rejected,
    which is the band 7.3 rejects first, had all three entries grey and
    hatched and none of them told a series from another. Each series gets an
    entry of its own instead (:func:`_legend_key`), which is a copy of the
    first of its bars a flag accepts: the color of the series, or whatever
    face, edge, hatching and opacity the caller gave the bars. A series with
    no accepted bar is entered as its first bar would look if it were.

    :return: The first bar that was hatched, for the legend entry of the
        hatching, or ``None`` when none was.
    """
    width = 0.27
    series = (
        ("EDT", result.edt, result.edt_valid, -width, _C_PRIMARY),
        ("T20", result.t20, result.t20_valid, 0.0, _C_SECONDARY),
        ("T30", result.t30, result.t30_valid, width, _C_TERTIARY),
    )
    own_colors = any(name in kwargs for name in _BAR_COLOR_KEYWORDS)
    rejected: Rectangle | None = None
    for label, values, valid, offset, color in series:
        vals = np.asarray(values, dtype=np.float64)
        valid_arr = np.asarray(valid, dtype=bool)
        colors = [color if v else _C_MUTED for v in valid_arr]
        # Merge per-series defaults with the user kwargs (user wins) freshly
        # each iteration so an overriding label/color is not frozen by the
        # first band group. The label goes to the entry of the series.
        bar_kwargs = styled(kwargs, color=colors, width=width)
        name = style_pop(bar_kwargs, "label", label)
        bars = ax.bar(
            positions + offset,
            np.nan_to_num(vals),
            **styled(bar_kwargs, label="_nolegend_"),
        )
        # The entry is made before the hatching, so that the one of a series
        # with no accepted bar copies a bar that is not hatched yet.
        accepted = np.flatnonzero(valid_arr)
        _series_legend_key(ax, bars, name, accepted, color=color, own_colors=own_colors)
        _hatch_invalid(bars, ~valid_arr)
        if rejected is None and accepted.size < len(bars.patches):
            rejected = bars.patches[int(np.flatnonzero(~valid_arr)[0])]
    return rejected


# ---------------------------------------------------------------------------
# Sound power (ISO 3744 / ISO 3741 / ISO 9614-2)
# ---------------------------------------------------------------------------


def _sound_power_designation(
    result: SoundPowerResult
    | SoundEnergyResult
    | PrecisionSoundPowerResult
    | ReverberationSoundPowerResult
    | ReverberationSoundEnergyResult
    | SoundPowerIntensityResult
    | PrecisionIntensityResult
    | DiscretePointIntensityResult
    | InDuctSoundPowerResult,
) -> str:
    """The standard designation matching a sound-power result's method.

    Distinguishes the reverberation-room (ISO 3741), in-duct (ISO 5136),
    intensity (ISO 9614) and precision anechoic (ISO 3745) determinations by
    their result types;
    every other result type falls back to the enveloping-surface pressure
    methods' ISO 3744/3746. The precision branch is the youngest: until the
    designation helper knew the type, an ISO 3745 grade-1 determination was
    captioned with the engineering and survey standards it exists to outrank.

    The intensity branches part company on the part of ISO 9614 they
    implement, because the caption is the only place the figure says which
    method produced the spectrum: measurement at discrete points is Part 1,
    and the two scanning results share the bare "ISO 9614" the caption has
    always carried for them, since one of them covers Part 2's two grades and
    the other is Part 3.

    ``PrecisionIntensityResult`` needs its own test and does not inherit from
    the Part 2 result, so without one it fell past every branch to the
    enveloping-surface fallback and an ISO 9614-3 determination was captioned
    with the pressure methods it is not.

    The two sound energy results are captioned with the standard of the
    sound power result they mirror: the reverberation-room single-event
    determination is clause 9.2 of the same ISO 3741, and the
    enveloping-surface one is clause 8.3 of ISO 3744 (clause 8.4 of ISO
    3746), which is the fallback.
    """
    from ..emission._sound_power_anechoic import PrecisionSoundPowerResult
    from ..emission._sound_power_in_duct import InDuctSoundPowerResult
    from ..emission._sound_power_intensity import (
        PrecisionIntensityResult,
        SoundPowerIntensityResult,
    )
    from ..emission._sound_power_intensity_points import DiscretePointIntensityResult
    from ..emission._sound_power_reverberation import (
        ReverberationSoundEnergyResult,
        ReverberationSoundPowerResult,
    )

    if isinstance(
        result, (ReverberationSoundPowerResult, ReverberationSoundEnergyResult)
    ):
        return "ISO 3741"
    if isinstance(result, InDuctSoundPowerResult):
        return "ISO 5136"
    if isinstance(result, DiscretePointIntensityResult):
        return "ISO 9614-1"
    if isinstance(result, (SoundPowerIntensityResult, PrecisionIntensityResult)):
        return "ISO 9614"
    if isinstance(result, PrecisionSoundPowerResult):
        return "ISO 3745"
    return "ISO 3744/3746"


# ---------------------------------------------------------------------------
# Sound intensity (ISO 9614 / IEC 61043)
# ---------------------------------------------------------------------------


def _bar_width(positions: NDArray[np.float64], k: float = 0.2) -> NDArray[np.float64]:
    """Per-bar widths for a *logarithmic* frequency axis.

    A constant linear width makes high-frequency bars almost invisible on
    a log axis (a 25 Hz-wide bar spans a third of an octave at 100 Hz but
    a thousandth of one at 10 kHz).  Scaling each width with its own centre
    frequency (``width_i = k * f_i``, the fractional-band style) keeps the
    *drawn* (log-space) width visually constant across the whole spectrum,
    so ``get_width() / f`` is the same constant ``k`` for every band.
    """
    return k * np.asarray(positions, dtype=np.float64)


# ---------------------------------------------------------------------------
# Schroeder decay curve (ISO 3382)
# ---------------------------------------------------------------------------


def _decay_floor(level: NDArray[np.float64], truncation_level: float) -> float:
    """The lowest level of a decay curve that stands for energy.

    A curve compensated for its tail ends at the level of that tail, and a
    sum of energies cannot fall under it. A curve the noise power was
    subtracted from can: where what was taken is more than what was left of
    the decay, the sum is zero or less, which is no energy and no level, and
    the curve holds the lowest number a level can be there, some 3000 dB
    down. Samples more than 10 dB under the tail, the margin every decay
    time keeps from it, are such samples and are left out. In decaying noise
    over a floor 40 dB to 60 dB down, analysed in one-third-octave bands, 5
    early curves of 117 held some at a reverberation time of 1 s and 51 of
    117 at 0.12 s (run), and an axis that followed them showed nothing else.

    :param level: Levels of the curve, in dB.
    :param truncation_level: Level of the tail the curve was compensated
        with, in dB; not finite for a curve without one, which is then taken
        whole.
    :return: The lowest level kept, in dB; NaN for a curve with no level.
    """
    from ..room._shared import TRUST_MARGIN_DB

    kept = level[np.isfinite(level)]
    if math.isfinite(truncation_level):
        over_the_tail = kept[kept >= truncation_level - TRUST_MARGIN_DB]
        if over_the_tail.size:
            kept = over_the_tail
    return float(np.min(kept)) if kept.size else math.nan


def _fit_segment(
    time: NDArray[np.float64],
    level: NDArray[np.float64],
    evaluation_range: tuple[float, float],
    truncation_level: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64]] | None:
    """The line a decay time is read from, as the two points that draw it.

    The fit is the one the numbers come from, made by the same functions of
    :mod:`phonometry.room._decay` on the same curve: for a range that starts
    below 0 dB, the least-squares line through the samples from the first at
    or below the upper level to the first at or below the lower one (T20,
    T30); for a range from 0 dB, the line from the start of the direct sound
    to the first sample at or below the lower level (the early decay time).
    Where the number is NaN there is no line to draw: the lower level lies
    within 10 dB of the tail the curve was compensated with, the curve never
    falls that far, or it does not decay.

    A fit of its own, over every sample between the two levels of whatever
    curve it was handed, drew a T30 line where the reported T30 was NaN, and
    drew the early decay time on the reverberation curve of a band, whose
    start the filter holds flat: 30 % long at B T = 64 and 239 % long at
    B T = 16 against the reported value, on a damped mode at the centre of
    the 125 Hz octave.

    :param time: Times of the curve from the start of the direct sound, in
        seconds.
    :param level: Levels of the curve, in dB, 0 dB at its first sample.
    :param evaluation_range: The two levels the fit starts and ends at, in dB,
        as ``(-5.0, -25.0)``.
    :param truncation_level: Level of the tail the curve was compensated
        with, in dB.
    :return: The times and the levels of the two ends of the line, from where
        it stands at 0 dB (or the curve starts) to where it reaches the lowest
        level of the curve (:func:`_decay_floor`), or the curve ends; ``None``
        when the decay time is NaN.
    """
    from ..room import _decay

    upper, lower = evaluation_range
    if upper < 0.0:
        fit = _decay.fit_range(time, level, evaluation_range, truncation_level)
    else:
        fit = _decay.fit_early_decay(time, level, truncation_level, lower=lower)
    if not math.isfinite(fit.decay_time):
        return None
    floor = _decay_floor(level, truncation_level)
    start = max(float(time[0]), -fit.intercept / fit.slope)
    stop = min(float(time[-1]), (floor - fit.intercept) / fit.slope)
    ends = np.array([start, max(stop, start)])
    return ends, fit.slope * ends + fit.intercept


# ---------------------------------------------------------------------------
# Impulse-response acquisition (ISO 18233)
# ---------------------------------------------------------------------------


def _time_axis(
    n: int, fs: float | None, *, language: Language = "en"
) -> tuple[NDArray[np.float64], str]:
    """Sample times in seconds when ``fs`` is known, else sample index."""
    if fs:
        return np.arange(n) / real_number(fs, "fs"), _t("Time [s]", language)
    return np.arange(n, dtype=np.float64), _t("Sample", language)


# ---------------------------------------------------------------------------
# Surface scattering & diffusion (ISO 17497)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Human vibration (ISO 8041-1 / ISO 2631 / ISO 5349 / Directive 2002/44/EC)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Room-noise criteria (ANSI/ASA S12.2-2019)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Age-related hearing threshold (ISO 7029)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Noise-induced hearing loss (ISO 1999)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Impulsive-sound prominence (NT ACOU 112)
# ---------------------------------------------------------------------------


def _plot_band_level_bars(
    ax: Axes | None,
    levels: NDArray[np.float64],
    frequencies: NDArray[np.float64] | None,
    total_level: float,
    *,
    ylabel: str,
    title: str,
    language: Language = "en",
    **kwargs: Any,
) -> Axes:
    """Per-band level bar chart with a band-summed total line (shared helper)."""
    from .._i18n import decimal_comma, format_number

    ax = ax if ax is not None else _new_axes()
    lw = np.asarray(levels, dtype=np.float64)
    n = lw.size
    if frequencies is not None:
        labels = [decimal_comma(f"{f:g}", language) for f in np.asarray(frequencies)]
        ax.set_xlabel(_t(_LABEL_FREQUENCY_HZ, language))
    else:
        labels = [str(i + 1) for i in range(n)]
        ax.set_xlabel(_t("Band", language))
    positions = np.arange(n)
    style_default(kwargs, "color", _C_PRIMARY)
    ax.bar(positions, lw, **styled(kwargs, width=0.7, edgecolor=_C_EDGE, linewidth=0.6))
    ax.set_xticks(positions)
    ax.set_xticklabels(labels)
    ax.axhline(
        total_level,
        color=_C_REFERENCE,
        ls="--",
        lw=1.2,
        label=f"total {format_number(total_level, language, decimals=1)} dB",
    )
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(loc="best", fontsize="small")
    ax.grid(visible=True, axis="y", alpha=0.3)
    return ax


# ---------------------------------------------------------------------------
# Measurement uncertainty budget (GUM)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Open-plan offices (ISO 3382-3)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Outdoor sound propagation (ISO 9613-2)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Impedance tube (ISO 10534-2)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Occupational noise exposure (ISO 9612)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Static airflow resistance (ISO 9053-1)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Building performance prediction (EN 12354-1 / EN 12354-2)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Field sound insulation spectra (ISO 16283-1 / ISO 16283-2)
# ---------------------------------------------------------------------------


def _plot_insulation_bands(
    curves: Sequence[tuple[str, NDArray[np.float64]]],
    *,
    ylabel: str,
    title: str,
    ax: Axes | None,
    language: Language = "en",
    **kwargs: Any,
) -> Axes:
    """Shared per-band insulation renderer (measurement bands are index-only).

    The ISO 16283 results do not carry their band centres, so the curves are
    drawn over band indices; user kwargs style the first (primary) curve
    only, mirroring :func:`plot_facade_insulation`.  The band word is drawn
    here, so it goes through this module's own :func:`_t`, the way
    :func:`_facade_x_axis` localises the same axis.
    """
    ax = ax if ax is not None else _new_axes()
    n = curves[0][1].size
    x = np.arange(n, dtype=np.float64)
    band_word = _t("Band", language)
    ax.set_xticks(x)
    ax.set_xticklabels(
        [f"{band_word} {i + 1}" for i in range(n)], rotation=45, ha="right"
    )
    ax.set_xlabel(band_word)
    for index, (label, y) in enumerate(curves):
        opts: dict[str, Any] = {"label": label}
        if index == 0:
            opts.update(kwargs)
        ax.plot(x, y, "o-", **opts)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(loc="best", fontsize="small")
    ax.grid(visible=True, alpha=0.3)
    return ax


# ---------------------------------------------------------------------------
# Building-acoustics measurement uncertainty (ISO 12999-1)
# ---------------------------------------------------------------------------


#: Y-axis label of each ISO 12999-2 absorption-uncertainty quantity, drawn by
#: ``_plot/materials.py``.  The subscripts of ``alpha_s`` (ISO 354), ``A_T``
#: (ISO 354) and ``alpha_p`` (ISO 11654) name what the quantity is *of*, so
#: they are descriptive and set upright; the unit stays outside the maths.
_ABSORPTION_QUANTITY_LABELS: Final = {
    "absorption_coefficient": r"Sound absorption coefficient $\alpha_\mathrm{s}$",
    "equivalent_area": r"Equivalent absorption area $A_\mathrm{T}$ [m²]",
    "practical_coefficient": r"Practical absorption coefficient $\alpha_\mathrm{p}$",
}


# ---------------------------------------------------------------------------
# One legend over two scales. ``loc="best"`` scores its candidate boxes against
# the artists of the axes that carries the legend, and an axes made by
# ``twinx()`` or ``twiny()`` is a separate axes with artists of its own, so the
# second scale is invisible to that search and the box lands on its curves as
# readily as on blank paper. The twin is also drawn after its host, which puts
# those curves on top of the legend rather than under it.
# ---------------------------------------------------------------------------

#: The fixed locations ``loc="best"`` chooses between, in the order it tries
#: them, each with the corner of the axes it pins the box to, as fractions of
#: the width and the height. The order is what settles a tie, and it settles
#: it the way ``"best"`` does. matplotlib also tries ``"right"``, which is the
#: same box as ``"center right"``, in the slot ``"center right"`` takes here.
_LEGEND_ANCHORS: Final[tuple[tuple[LegendLocType, tuple[float, float]], ...]] = (
    ("upper right", (1.0, 1.0)),
    ("upper left", (0.0, 1.0)),
    ("lower left", (0.0, 0.0)),
    ("lower right", (1.0, 0.0)),
    ("center right", (1.0, 0.5)),
    ("center left", (0.0, 0.5)),
    ("lower center", (0.5, 0.0)),
    ("upper center", (0.5, 1.0)),
    ("center", (0.5, 0.5)),
)

#: The spellings matplotlib draws as no marker, or as no line, at all.
_NO_MARKER: Final = frozenset({"", " ", "None", "none"})

#: Points to the inch: marker and font sizes are given in points.
_POINTS_PER_INCH: Final = 72.0


#: One mark a legend box can close over: the path it can cross (``None`` for
#: markers, which have no line between them), the vertices it can cover, and
#: how far a vertex reaches past its centre in display units.
type _Mark = tuple[Path | None, NDArray[np.float64], float]


def _line_marks(line: Line2D, pixels_per_point: float) -> list[_Mark]:
    """The stroke of *line*, when it draws one, and its markers, when it draws them.

    A marker-only line still carries a path through its points, and matplotlib
    draws none of it: ``linestyle=""`` is stored as ``"None"``, so that path is
    not a stroke the box has to avoid.
    """
    transform = line.get_transform()
    marks: list[_Mark] = []
    if str(line.get_linestyle()) not in _NO_MARKER:
        # The path of a stepped line already runs through its steps.
        stroke = transform.transform_path(line.get_path())
        marks.append((stroke, np.asarray(stroke.vertices), 0.0))
    if str(line.get_marker()) not in _NO_MARKER:
        size = line.get_markersize() + line.get_markeredgewidth()
        centres = transform.transform(np.asarray(line.get_xydata()))
        marks.append((None, centres, 0.5 * size * pixels_per_point))
    return marks


def _collection_marks(collection: Collection, pixels_per_point: float) -> list[_Mark]:
    """The outlines of a line or polygon collection, or the markers of a scatter."""
    from matplotlib.collections import LineCollection, PathCollection, PolyCollection

    if isinstance(collection, LineCollection | PolyCollection):
        transform = collection.get_transform()
        outlines = [transform.transform_path(path) for path in collection.get_paths()]
        return [(outline, np.asarray(outline.vertices), 0.0) for outline in outlines]
    offsets = np.ma.filled(
        np.ma.asarray(collection.get_offsets(), dtype=np.float64), np.nan
    ).reshape(-1, 2)
    reach = 0.0
    if isinstance(collection, PathCollection) and collection.get_sizes().size:
        # A scatter size is the area of the marker in square points.
        side = float(np.sqrt(np.max(collection.get_sizes())))
        reach = 0.5 * side * pixels_per_point
    centres = collection.get_offset_transform().transform(offsets)
    return [(None, centres, reach)]


def _drawn_marks(ax: Axes, pixels_per_point: float) -> tuple[list[_Mark], list[Bbox]]:
    """What *ax* has drawn, in display coordinates, for a legend box to avoid.

    Every artist is read through its own transform, which is what puts the
    curves of a twin in the same frame as those of its host: a twin shares one
    axis with its host and scales the other one its own way.

    :param ax: The axes whose lines, patches, collections and texts are read.
    :param pixels_per_point: The figure's scale, for marker sizes.
    :return: The marks a box can close over and the extents it can overlap.
        Each mark is a path the box can cross (``None`` for markers, which
        have no line between them), the vertices it can cover, and how far a
        vertex reaches past its centre: half its marker, or nothing for the
        corner of a line. The extents are those of the bars and of the texts.
        A hidden artist and an empty text are left out, since neither is drawn.
    """
    from matplotlib.patches import Rectangle

    marks: list[_Mark] = []
    extents: list[Bbox] = []
    for line in ax.lines:
        if line.get_visible():
            marks.extend(_line_marks(line, pixels_per_point))
    for patch in ax.patches:
        if not patch.get_visible():
            continue
        if isinstance(patch, Rectangle):
            extents.append(patch.get_bbox().transformed(patch.get_data_transform()))
        else:
            outline = patch.get_transform().transform_path(patch.get_path())
            marks.append((outline, np.asarray(outline.vertices), 0.0))
    for collection in ax.collections:
        if collection.get_visible():
            marks.extend(_collection_marks(collection, pixels_per_point))
    extents.extend(
        text.get_window_extent()
        for text in ax.texts
        if text.get_visible() and text.get_text()
    )
    return marks, extents


def _legend_badness(box: Bbox, marks: list[_Mark], extents: list[Bbox]) -> int:
    """How much of what is drawn a legend at *box* would close over.

    matplotlib's own count for ``loc="best"``: one for every vertex inside the
    box, one for every path that crosses it and one for every bar or text it
    overlaps. Markers are counted on top of that, each as soon as its edge
    reaches under the box rather than once its centre does, because half a
    marker under a legend is a reading lost.
    """
    badness = box.count_overlaps(extents) if extents else 0
    for path, vertices, reach in marks:
        badness += box.padded(reach).count_contains(vertices)
        if path is not None and path.intersects_bbox(box, filled=False):
            badness += 1
    return int(badness)


def place_legend_clear(legend: Legend, *twins: Axes) -> LegendLocType:
    """Move *legend* to the fixed location where it covers least of every scale.

    The search ``loc="best"`` makes, over the same candidate boxes and in the
    same order, scored against what the legend's own axes and every one of
    *twins* have drawn, all read in display coordinates, the one frame the
    scales share. The legend goes to the first candidate that covers nothing,
    or else to the one that covers least, the earlier of two equals, so the
    choice is the same on every run. The count is the one
    :func:`_legend_badness` keeps, over the marks :func:`_drawn_marks` reads:
    on a panel of bare lines with no twin it is the box ``"best"`` picks.

    The place is chosen for the axes as they stand: their limits, their size
    in the figure and what they have drawn. Limits still waiting on a pending
    autoscale are brought up to date first, as the first draw would bring
    them, so the call can come before the figure is ever drawn; it belongs
    after the last change to the limits. What happens after it is not
    foreseen: data drawn later, or a layout engine that resizes the axes at
    the draw, and a caller who does either can call again. Nothing is added to
    or taken from any axes.

    :param legend: The legend, already made on its axes, whose size the
        candidate boxes take.
    :param twins: The axes made from the legend's axes by ``twinx()`` or
        ``twiny()``, whose data the legend must also avoid.
    :return: The location the legend now has.
    """
    from matplotlib.transforms import Bbox

    panels = (legend.axes, *twins)
    for panel in panels:
        # Autoscaling is lazy: the limits a transform reads are updated at the
        # first draw or the first time something asks for them.
        panel.get_ylim()
    pixels_per_point = legend.figure.dpi / _POINTS_PER_INCH
    marks: list[tuple[Path | None, NDArray[np.float64], float]] = []
    extents: list[Bbox] = []
    for panel in panels:
        panel_marks, panel_extents = _drawn_marks(panel, pixels_per_point)
        marks += panel_marks
        extents += panel_extents
    # Measured at a fixed place: at "best", finding the box's size would run
    # matplotlib's own search over the host first, for nothing.
    legend.set_loc(_LEGEND_ANCHORS[0][0])
    width, height = legend.get_window_extent().size
    box = Bbox.from_bounds(0.0, 0.0, width, height)
    # The gap matplotlib keeps between a fixed legend and the edge of the axes.
    inset = legend.borderaxespad * legend.prop.get_size_in_points() * pixels_per_point
    container = legend.get_bbox_to_anchor().padded(-inset)
    scored: list[tuple[int, LegendLocType]] = []
    for loc, corner in _LEGEND_ANCHORS:
        badness = _legend_badness(box.anchored(corner, container), marks, extents)
        scored.append((badness, loc))
        if badness == 0:
            break
    # `min` keeps the first of equals, which is the order `"best"` tries.
    chosen = min(scored, key=lambda entry: entry[0])[1]
    legend.set_loc(chosen)
    return chosen


def _plot_two_runs(
    ax: Axes | None,
    frequencies: NDArray[np.float64] | None,
    upper: NDArray[np.float64],
    lower: NDArray[np.float64],
    insulation: NDArray[np.float64],
    *,
    labels: tuple[str, str, str],
    ylabel: str,
    difference_label: str,
    frequency_label: str,
    band_label: str,
    title: str,
    language: Language,
    kwargs: dict[str, Any],
) -> Axes:
    """Two measured spectra, the area between them, and their difference.

    The shape ISO 11546, ISO 11957, ISO 11821 and ISO 10847 share: a run
    without the barrier, a run with it, and the difference that is the
    vertical gap between the two. The
    gap is washed in so that the difference is visible as an area, and the
    difference itself is drawn against its own axis, because it starts at zero
    while the levels do not.

    :param ax: Existing axes, or ``None`` to create a figure.
    :param frequencies: Band centres in hertz, or ``None`` for band indices.
    :param upper: The louder run: without the enclosure, or in the room.
    :param lower: The quieter run: with the enclosure, or inside the cabin.
    :param insulation: The difference between them, in decibels.
    :param labels: The legend entries for ``upper``, ``lower`` and
        ``insulation``, already localised.
    :param ylabel: The label of the level axis, already localised.
    :param difference_label: The label of the difference axis, already
        localised.
    :param frequency_label: The label of a logarithmic frequency axis,
        already localised.
    :param band_label: The label of a band-index axis, already localised.
    :param title: The title, already localised.
    :param language: Label language, for the axis localisation pass.
    :param kwargs: Forwarded to the insulation ``Axes.plot``.
    :return: The axes carrying the levels.
    """
    from .._i18n import localize_axes

    ax = ax if ax is not None else _new_axes()
    continuous = frequencies is not None
    x = (
        np.asarray(frequencies, dtype=np.float64)
        if continuous
        else np.arange(upper.size, dtype=np.float64)
    )
    ax.fill_between(x, lower, upper, color=theme_fill(_C_PRIMARY, ax), lw=0.0)
    ax.plot(
        x,
        upper,
        color=_C_REFERENCE,
        lw=1.4,
        ls="--",
        marker="s",
        ms=3,
        label=labels[0],
    )
    ax.plot(
        x,
        lower,
        color=_C_SECONDARY,
        lw=1.4,
        ls="-.",
        marker="v",
        ms=3,
        label=labels[1],
    )
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(visible=True, which="both", alpha=0.3)

    twin = ax.twinx()
    style_default(kwargs, "color", _C_TERTIARY)
    style_default(kwargs, "lw", 2.0)
    style_default(kwargs, "marker", "o")
    style_default(kwargs, "ms", 3.5)
    style_default(kwargs, "label", labels[2])
    twin.plot(x, insulation, **kwargs)
    twin.set_ylabel(difference_label, color=_C_TERTIARY)
    twin.tick_params(axis="y", labelcolor=_C_TERTIARY)
    twin.grid(visible=False)
    handles, names = ax.get_legend_handles_labels()
    extra_handles, extra_names = twin.get_legend_handles_labels()
    legend = ax.legend(
        handles + extra_handles,
        names + extra_names,
        fontsize="small",
        framealpha=1.0,
    )
    # The twin axis resets the shared x-axis, so the ticks are set last.
    if continuous:
        ax.set_xlabel(frequency_label)
        # The language has to be forwarded: the tick labels of a logarithmic
        # axis are written by this formatter, and `localize_axes` below skips
        # exactly those axes, so a Spanish figure would keep 31.5 for "31,5".
        format_frequency_axis(ax, language=language)
        format_frequency_axis(twin, language=language)
    else:
        ax.set_xlabel(band_label)
        ax.set_xticks(x)
    # After the frequency axis turns logarithmic, which moves every curve.
    place_legend_clear(legend, twin)
    localize_axes(ax, language)
    localize_axes(twin, language)
    return ax
