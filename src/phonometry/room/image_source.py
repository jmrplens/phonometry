#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Synthetic room impulse response by the image-source method (rectangular room).

A rigid-walled (or absorbing) rectangular room, a *shoebox*, reflects a
point source in its six walls. Each reflection is equivalent to the free-field
sound of a mirror image of the source, so the room impulse response (RIR) is
the sum of the direct sound and one delayed, attenuated pulse per image
(Kuttruff, *Room Acoustics* 6th ed., 4.1-4.2, Equations (4.4)-(4.5); Vorlander,
*Auralization* 2nd ed., 11.4, the Allen-Berkley/Borish construction). This is
the deterministic complement of the statistical reverberation-time formulae of
:mod:`phonometry.room.reverberation_prediction`: where those give a single
decay rate, the image-source model gives the whole early reflection pattern and
the decay it implies.

**Image lattice.** For a room
:math:`[0, L_x] \times [0, L_y] \times [0, L_z]` with the source at
``(xs, ys, zs)``, mirroring a coordinate in a wall (Vorlander Equation (11.36),
:math:`S_n = S - 2 d n`) turns the source into a regular lattice of images.
Along one axis the images sit at :math:`2 n L \pm x` for every integer ``n``
and the two
mirror parities; the parity index ``p`` and the lattice index ``n`` give the
number of reflections off the two walls of that axis as :math:`|n - p|`
(wall at 0)
and :math:`|n|` (wall at ``L``), so the total reflection order of an image is
:math:`|2 n_x - p_x| + |2 n_y - p_y| + |2 n_z - p_z|` (Allen & Berkley,
*J. Acoust.
Soc. Am.* 65 (1979) 943). The audible images up to order ``i0`` number
:math:`(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)` in a shoebox (Kuttruff Equation
(9.23)); the
temporal density of reflections grows as
:math:`dN/dt = 4 \pi c^3 t^2 / V`
(Kuttruff Equation (4.6)).

**Per-image contribution.** Image ``i`` at distance ``r_i`` from the receiver
arrives at :math:`t_i = r_i / c` (Vorlander Equation (11.38)) with amplitude

.. math::

   A_i = \left[ \prod_{\text{walls}} R_{\text{wall}}^{n_{\text{wall}}}
   \right] \frac{\mathrm{e}^{-m r_i / 2}}{4 \pi r_i}

with :math:`n_{\text{wall}}` the reflections that image made off each wall:
the :math:`1 / (4 \pi r_i)` spherical spreading, the product of the wall
*pressure* reflection factors :math:`R = \sqrt{1 - \alpha}` (Vorlander
Equation
(11.39); :math:`|R|^2 = 1 - \alpha` in energy, Kuttruff 4.1) each raised to
the
number of reflections that image made off that wall, and the air pressure
attenuation :math:`\mathrm{e}^{-m r_i / 2}` over the path (Kuttruff 4.1; ``m`` the
*intensity* attenuation constant, so intensity falls as :math:`\mathrm{e}^{-m r}`).
The RIR
is the sum of unit impulses at :math:`t_i` weighted by :math:`A_i` (Kuttruff
Equation
(4.5), :math:`g(t) = \sum_i A_i \delta(t - t_i)`), assembled broadband from a
single
absorption set or one curve per octave band from per-band coefficients.

The Schroeder backward integral of the synthetic RIR (see
:func:`phonometry.room.decay_curve`) reproduces the Eyring reverberation time
:math:`T = -24 V \ln 10 / (c S \ln(1 - \bar{\alpha}))` (Kuttruff Equation
(5.23)) of the
same room to within a few percent, closing the loop between this deterministic
model and the statistical prediction. The construction is exact only for walls
whose reflection factor is real and angle-independent (Kuttruff 4.1: exact for
a specific wall impedance of +-1, a good approximation when the source stands a
few wavelengths from every wall); it captures specular reflections only, with
no diffraction or diffuse scattering.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, overload

import numpy as np

from .._internal.frozen import OwnsArrays
from .._internal.types import as_float_or_array
from .._internal.validation import (
    real_array,
    real_number,
    require_axis_count,
    require_axis_rank,
    require_count,
    require_equal_counts,
    require_positive,
    require_ranks,
    require_same_length,
    require_scalar,
)

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, RealScalar, RealValues

__all__ = [
    "ImageSourceResult",
    "audible_image_count",
    "image_source_rir",
    "reflection_density",
]

#: Default speed of sound ``c0`` (20 degC dry air), in m/s.
_SPEED_OF_SOUND_M_S = 343.0

#: Wall order for a six-tuple of coefficients: the low and high wall of each
#: axis. ``x0``/``xL`` are the walls at ``x = 0`` / ``x = Lx`` and so on.
_WALL_ORDER = ("x0", "xL", "y0", "yL", "z0", "zL")


def _resolve_walls(
    absorption: NumericArrayLike, n_freq: int | None
) -> tuple[NDArray[np.float64], int]:
    r"""Validate the absorption spec into a ``(6, n_bands)`` reflection map.

    Accepts a scalar (uniform on every wall and band), a length-6 per-wall
    vector, a per-band vector (uniform across walls) or a ``(6, n_bands)``
    per-wall per-band array. Returns ``(R, n_bands)`` with the *pressure*
    reflection factor :math:`R = \sqrt{1 - \alpha}` (Vorlander Equation
    (11.39)), shaped ``(6, n_bands)``.

    ``n_freq`` (the length of the caller's ``frequencies``, or ``None``)
    disambiguates a length-6 1D array: with a matching ``frequencies`` it is
    read as a per-band curve (uniform on every wall), otherwise as the six
    per-wall coefficients. A single band cannot be both, so declaring the
    bands via ``frequencies`` resolves the collision.

    :raises ValueError: for a non-finite coefficient, a coefficient outside
        ``[0, 1]`` (a wall cannot reflect more energy than it receives, so
        unlike the Sabine models the edge-effect :math:`\alpha > 1` is rejected
        here), or a shape that is neither a scalar, length 6, a band vector
        nor ``(6, n_bands)``.
    """
    alpha = real_array(absorption, "absorption")
    if not np.all(np.isfinite(alpha)):
        msg = "absorption coefficients must be finite."
        raise ValueError(msg)
    if np.any(alpha < 0.0) or np.any(alpha > 1.0):
        msg = (
            "absorption coefficients must lie in [0, 1]: the image-source "
            "reflection factor R = sqrt(1 - alpha) has no real value for "
            "alpha > 1, so the edge-effect coefficients above 1 that Sabine "
            "tolerates must be capped at 1 here."
        )
        raise ValueError(msg)
    if alpha.ndim == 0:
        walls = np.full((6, 1), float(alpha), dtype=np.float64)
    elif (
        alpha.ndim == 1
        and alpha.shape[0] == len(_WALL_ORDER)
        and n_freq != len(_WALL_ORDER)
    ):
        # Length 6 with no matching frequencies -> the six per-wall values.
        walls = alpha[:, np.newaxis]
    elif alpha.ndim == 1:
        # A per-band curve, uniform across walls (this branch also handles a
        # length-6 curve when frequencies declares six bands).
        walls = np.broadcast_to(alpha, (6, alpha.shape[0])).copy()
    # The number is a count of array axes, not a quantity.
    elif alpha.ndim == 2 and alpha.shape[0] == len(_WALL_ORDER):  # noqa: PLR2004
        walls = alpha
    else:
        msg = (
            "'absorption' must be a scalar, a length-6 per-wall vector, a "
            "per-band vector, or a (6, n_bands) per-wall per-band array; got "
            f"shape {alpha.shape}."
        )
        raise ValueError(msg)
    return np.sqrt(1.0 - walls), walls.shape[1]


def _axis_images(
    coord: float, length: float, max_order: int
) -> tuple[NDArray[np.float64], NDArray[np.int_], NDArray[np.int_]]:
    r"""Image positions and per-wall reflection counts along one axis.

    Enumerates the lattice index ``n`` and parity ``p`` with axial order
    :math:`\lvert 2 n - p \rvert \le \text{max\_order}`. Returns
    ``(positions, counts_low, counts_high)`` where
    :math:`\text{counts\_low} = \lvert n - p \rvert` reflections off the wall
    at ``0`` and :math:`\text{counts\_high} = \lvert n \rvert` off the wall at
    ``length``.
    """
    positions: list[float] = []
    low: list[int] = []
    high: list[int] = []
    for n in range(-max_order, max_order + 1):
        for p in (0, 1):
            n_low = abs(n - p)
            n_high = abs(n)
            if n_low + n_high > max_order:
                continue
            positions.append(2.0 * n * length + (1.0 - 2.0 * p) * coord)
            low.append(n_low)
            high.append(n_high)
    return (
        np.asarray(positions, dtype=np.float64),
        np.asarray(low, dtype=np.int_),
        np.asarray(high, dtype=np.int_),
    )


@dataclass(frozen=True)
class ImageSourceResult(OwnsArrays):
    r"""Synthetic room impulse response by the image-source method.

    ``ir`` is the sampled RIR: a 1D array for a broadband model, or a
    ``(n_bands, n_samples)`` array with one decay per octave band for per-band
    absorption. Each image contributes a unit impulse at the nearest sample to
    its exact arrival time; the exact, sub-sample reflection table is kept
    separately in ``times`` / ``distances`` / ``orders`` / ``amplitudes`` /
    ``image_positions`` so the geometry stays exact regardless of ``fs``.

    :ivar ir: Sampled impulse response (Kuttruff Equation (4.5)); shape
        ``(n_samples,)`` (broadband) or ``(n_bands, n_samples)`` (per band).
    :ivar fs: Sample rate, Hz.
    :ivar frequencies: Band centre frequencies, Hz, or ``None`` for a
        broadband model.
    :ivar times: Exact arrival time :math:`t_i = r_i / c` of every image, s
        (sorted ascending).
    :ivar distances: Image-to-receiver distance ``r_i``, m (aligned with
        ``times``).
    :ivar orders: Total reflection order of every image (aligned with
        ``times``).
    :ivar amplitudes: Exact per-image amplitude ``A_i``; shape ``(n_images,)``
        (broadband) or ``(n_bands, n_images)`` (per band).
    :ivar image_positions: Image-source coordinates ``(x, y, z)``, m, shape
        ``(n_images, 3)`` (aligned with ``times``).
    :ivar dimensions: Room lengths ``(Lx, Ly, Lz)``, m.
    :ivar source: Source position ``(x, y, z)``, m.
    :ivar receiver: Receiver position ``(x, y, z)``, m.
    :ivar max_order: Reflection-order cut-off used.
    :ivar speed_of_sound: Speed of sound ``c``, m/s.
    """

    ir: NDArray[np.float64]
    fs: int
    frequencies: NDArray[np.float64] | None
    times: NDArray[np.float64]
    distances: NDArray[np.float64]
    orders: NDArray[np.intp]
    amplitudes: NDArray[np.float64]
    image_positions: NDArray[np.float64]
    dimensions: tuple[float, float, float]
    source: tuple[float, float, float]
    receiver: tuple[float, float, float]
    max_order: int
    speed_of_sound: float

    def __post_init__(self) -> None:
        """Reject a table whose images, coordinates or bands do not line up.

        The reflectogram draws one stem per image, placed at that image's
        arrival time, levelled by its amplitude, coloured by its reflection
        order and measured against the ``1 / r`` envelope of its own distance:
        five arrays read side by side at the same index, with the plan-view
        lattice reading ``image_positions`` against the same ``orders``. A
        table of two lengths stops that drawing call with a bare numpy
        complaint (``boolean index did not match indexed array along axis 0;
        size of axis is 24 but size of corresponding boolean axis is 25``
        where the mask comes from another array, ``index 25 is out of bounds
        for axis 0 with size 25`` where the envelope is sorted by another
        array's order), naming neither the field that slipped nor the result
        it came from, one short and one long alike. :attr:`direct_time` says
        nothing at all: it locates the nearest image in ``distances`` and
        returns whatever ``times`` holds at that position, so a ``times`` one
        short at the front, the arrivals being sorted, hands back the first
        reflection at 10.7 ms as the direct sound that arrived at 7.3 ms.

        The room lengths, the two points and the second axis of
        ``image_positions`` are one coordinate count written four times, of
        which only ``dimensions`` is read in a way that ever complains: the
        reflectogram unpacks it three at a time for its title, so
        a room of two lengths stops it with ``not enough values to unpack
        (expected 3, got 2)`` and a room of four with ``too many values to
        unpack (expected 3)``, neither of which names a field or a result.
        The plan view reads x and y out of the lattice and takes the source
        and the receiver the same way, so a point that lost its height and a
        lattice that lost its height column both draw a perfectly ordinary
        figure and say nothing; only a reader that takes the height column,
        as the guide's plan of the images sharing the source's own height
        does, raises ``index 2 is out of bounds for axis 1 with size 2``, and
        a fourth column raises nothing anywhere. That silence is why the count
        is held here rather than left to the readers. The four are held to one
        another rather than to the number three, because three is a constant
        of the shoebox this module builds and what a hand-edited result gets
        wrong is one of the four, not all of them at once.

        ``ir`` and ``amplitudes`` are the sampled and the exact view of the
        same set of bands, and they grow their band axis together: both are
        one-dimensional for a broadband model and two-dimensional for a
        per-band one. That pairing is what is required here, rather than a
        fixed number of axes for either. The exact table is the one asked
        first, since the response is sampled from it, and its own shape then
        says which of its axes carries the images; holding it in turn to the
        response's number of axes is what bounds it, since a third axis on the
        exact table clears every count it meets (its bands still line up
        along axis 0 and its images along axis 1) and reaches the
        reflectogram as an amplitude per image that is really a pair, where
        masking it by reflection order is numpy's complaint above.

        A band count that disagrees, on the other hand, raises nothing at all.
        The reflectogram draws band 0 whatever the height of the table, and
        ``frequencies`` labels the bands without any reader in this library
        reading it back, so a label list of the wrong length surfaces only in
        the caller's own table: pairing the labels with the rows of ``ir``
        drops the band that has no label (three rows printed for a four-band
        response, the 2 kHz energy gone with nothing to say it was ever there),
        while a label too many leaves that same table looking complete and
        raises ``index 4 is out of bounds for axis 0 with size 4`` only if the
        rows are taken by label instead. A scalar passed for ``frequencies``
        reaches the result as a nought-dimensional array naming the single
        band it describes, counted here as the one band it is.

        :raises ValueError: if the image, coordinate or band axes disagree.
        :raises TypeError: if ``amplitudes``, ``frequencies`` or ``ir`` is a single
            number where an array goes.
        """
        owner = type(self).__name__
        require_ranks(self, times=1, distances=1, orders=1, image_positions=2)
        require_same_length(
            self, "times", "distances", "orders", "image_positions", axis="image"
        )
        require_same_length(
            self,
            "dimensions",
            "source",
            "receiver",
            ("image_positions", 1),
            axis="coordinate",
        )
        banded = np.ndim(self.amplitudes) > 1
        require_axis_rank(self.ir, owner, "ir", 2 if banded else 1)
        require_same_length(
            self, "times", ("amplitudes", 1) if banded else "amplitudes", axis="image"
        )
        require_axis_rank(self.amplitudes, owner, "amplitudes", np.ndim(self.ir))
        bands: dict[str, int] = {}
        if self.frequencies is not None:
            bands["frequencies"] = (
                1
                if np.ndim(self.frequencies) == 0
                else require_axis_count(self.frequencies, owner, "frequencies", rank=1)
            )
        if banded:
            bands["ir"] = require_axis_count(self.ir, owner, "ir", rank=None)
            bands["amplitudes"] = require_axis_count(
                self.amplitudes, owner, "amplitudes", rank=None
            )
        else:
            bands["ir"] = 1
        require_equal_counts(owner, bands)

    @property
    def direct_time(self) -> float:
        """Arrival time of the direct sound (order 0), s."""
        return float(self.times[int(np.argmin(self.distances))])

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        r"""Plot the reflectogram: reflection level in dB against arrival time.

        Stems the per-image amplitudes (in dB re the direct sound), coloured by
        reflection order, with the :math:`1 / r` free-field envelope overlaid.
        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.room import plot_image_source_reflectogram

        check_language(language)
        return plot_image_source_reflectogram(self, ax=ax, language=language, **kwargs)

    def plot_geometry(
        self,
        ax: Axes | None = None,
        *,
        max_order: int | np.integer[Any] | None = None,
        language: Language = "en",
        **kwargs: Any,
    ) -> Axes:
        """Draw the image-source lattice in plan view (x-y), to scale.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param ax: Existing axes, or ``None`` to create a figure.
        :param max_order: Highest reflection order drawn; ``None`` draws up
            to order 3 (or the result's own maximum if lower), and ``0``
            draws the direct sound only.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to the room-outline rectangle.
        :raises TypeError: if ``max_order`` is a flag, a text or an array where
            a count goes.
        :raises ValueError: for a negative ``max_order``.
        """
        from .._i18n import check_language
        from .._plot.geometry import plot_image_source_geometry

        check_language(language)
        return plot_image_source_geometry(
            self, ax=ax, max_order=max_order, language=language, **kwargs
        )


def _validate_point(
    point: NumericArrayLike, dimensions: tuple[float, float, float], name: str
) -> NDArray[np.float64]:
    """Validate a 3-vector strictly inside the room box."""
    p = real_array(point, name)
    if p.shape != (3,):
        msg = f"'{name}' must be a 3-vector (x, y, z)."
        raise ValueError(msg)
    if not np.all(np.isfinite(p)):
        msg = f"'{name}' coordinates must be finite."
        raise ValueError(msg)
    for value, length, axis in zip(p, dimensions, "xyz", strict=True):
        if not 0.0 < value < length:
            msg = (
                f"'{name}' coordinate {axis} = {value} lies outside the room "
                f"(0, {length}); source and receiver must be strictly inside."
            )
            raise ValueError(msg)
    return p


def _resolve_band_maps(
    reflection: NDArray[np.float64],
    n_alpha_bands: int,
    air_attenuation_per_m: NumericArrayLike,
    freq: NDArray[np.float64] | None,
) -> tuple[NDArray[np.float64], NDArray[np.float64], int, bool]:
    """Resolve the per-band reflection map, air map, band count and flag.

    Returns ``(reflection, m_bands, n_bands, banded)`` with ``reflection`` and
    ``m_bands`` broadcast to ``n_bands`` bands (``banded`` False for a single
    broadband curve).

    :raises ValueError: for a non-finite/negative or multi-dimensional air
        attenuation, or an ``absorption`` / ``air_attenuation_per_m`` band count
        that neither is 1 nor matches the resolved band count.
    """
    m = real_array(air_attenuation_per_m, "air_attenuation_per_m")
    if m.ndim > 1:
        msg = (
            "'air_attenuation_per_m' must be a scalar or a 1-D per-band vector; "
            f"got shape {m.shape}."
        )
        raise ValueError(msg)
    if not np.all(np.isfinite(m)) or np.any(m < 0.0):
        msg = "'air_attenuation_per_m' must be finite and non-negative."
        raise ValueError(msg)
    banded = freq is not None or n_alpha_bands > 1 or m.size > 1
    if freq is not None:
        n_bands = freq.size
    elif banded:
        n_bands = max(n_alpha_bands, m.size)
    else:
        n_bands = 1
    if reflection.shape[1] == 1 and n_bands > 1:
        reflection = np.broadcast_to(reflection, (6, n_bands)).copy()
    elif reflection.shape[1] not in (1, n_bands):
        msg = (
            f"'absorption' has {reflection.shape[1]} bands but the result has "
            f"{n_bands}; a per-band 'absorption' must match the band count of "
            "'frequencies' (or the air attenuation)."
        )
        raise ValueError(msg)
    if m.size not in (1, n_bands):
        msg = (
            f"'air_attenuation_per_m' has {m.size} bands but the result has "
            f"{n_bands}; they must match."
        )
        raise ValueError(msg)
    return reflection, np.broadcast_to(m, (n_bands,)), n_bands, banded


def _image_lattice(
    src: NDArray[np.float64],
    rcv: NDArray[np.float64],
    dims: tuple[float, float, float],
    max_order: int,
    speed_of_sound: float,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.intp],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Enumerate the shoebox image lattice up to ``max_order`` reflections.

    Returns, sorted by arrival time, ``(times, distances, orders, positions,
    counts)`` where ``counts`` is the ``(6, n_images)`` per-wall reflection
    count of each image.
    """
    lx, ly, lz = dims
    xs, x_lo, x_hi = _axis_images(src[0], lx, max_order)
    ys, y_lo, y_hi = _axis_images(src[1], ly, max_order)
    zs, z_lo, z_hi = _axis_images(src[2], lz, max_order)
    order_x = x_lo + x_hi
    order_y = y_lo + y_hi
    order_z = z_lo + z_hi
    # Outer combination with the total-order cut-off, kept vectorised.
    total_order = (
        order_x[:, None, None] + order_y[None, :, None] + order_z[None, None, :]
    )
    ix, iy, iz = np.nonzero(np.asarray(total_order <= max_order))

    px, py, pz = xs[ix], ys[iy], zs[iz]
    positions = np.stack([px, py, pz], axis=1)
    distances = np.sqrt((px - rcv[0]) ** 2 + (py - rcv[1]) ** 2 + (pz - rcv[2]) ** 2)
    orders = (order_x[ix] + order_y[iy] + order_z[iz]).astype(np.int_)
    counts = np.stack(
        [x_lo[ix], x_hi[ix], y_lo[iy], y_hi[iy], z_lo[iz], z_hi[iz]], axis=0
    ).astype(np.float64)

    times = distances / speed_of_sound
    order_idx = np.argsort(times, kind="stable")
    return (
        times[order_idx],
        distances[order_idx],
        orders[order_idx],
        positions[order_idx],
        counts[:, order_idx],
    )


def _image_amplitudes(
    reflection: NDArray[np.float64],
    counts: NDArray[np.float64],
    m_bands: NDArray[np.float64],
    distances: NDArray[np.float64],
) -> NDArray[np.float64]:
    r"""Per-band per-image amplitude
    :math:`\prod R^{\text{count}} \exp(-m r / 2)/(4 \pi r)`.

    The reflection product is formed in log space so a fully absorbing wall
    (:math:`R = 0`) is handled by an explicit annihilation mask rather than a
    ``0 ** 0`` indeterminate form: only images that actually reflect off that
    wall are zeroed.
    """
    with np.errstate(divide="ignore"):
        log_r = np.log(np.where(reflection > 0.0, reflection, 1.0))
    reflection_gain = np.exp(log_r.T @ counts)  # (n_bands, n_images)
    zero_wall = (reflection <= 0.0)[:, :, None]  # (6, n_bands, 1)
    used = counts[:, None, :] > 0  # (6, 1, n_images)
    annihilated = np.any(zero_wall & used, axis=0)  # (n_bands, n_images)
    reflection_gain = np.where(annihilated, 0.0, reflection_gain)
    spreading = 1.0 / (4.0 * np.pi * distances)
    air = np.exp(-0.5 * m_bands[:, None] * distances[None, :])
    amplitudes: NDArray[np.float64] = reflection_gain * air * spreading[None, :]
    return amplitudes


def _sample_ir(
    times: NDArray[np.float64],
    amp: NDArray[np.float64],
    fs: int | np.integer[Any],
    duration_s: float | None,
    n_bands: int,
) -> NDArray[np.float64]:
    """Accumulate the per-band impulses at the nearest sample to each delay."""
    if duration_s is None:
        duration = real_number(times[-1], "times") + 1.0 / fs
    else:
        duration = require_positive(duration_s, "duration_s")
    n_samples = int(np.ceil(duration * fs))
    if n_samples < 1:
        msg = "'duration_s' must cover at least one sample."
        raise ValueError(msg)
    sample_idx = np.rint(times * fs).astype(np.int64)
    inside = sample_idx < n_samples
    ir = np.zeros((n_bands, n_samples), dtype=np.float64)
    for b in range(n_bands):
        np.add.at(ir[b], sample_idx[inside], amp[b, inside])
    return ir


def image_source_rir(
    dimensions: tuple[float, float, float],
    source: NumericArrayLike,
    receiver: NumericArrayLike,
    absorption: NumericArrayLike,
    *,
    fs: int | np.integer[Any],
    max_order: int | np.integer[Any] = 20,
    speed_of_sound: float = _SPEED_OF_SOUND_M_S,
    air_attenuation_per_m: NumericArrayLike = 0.0,
    duration_s: float | None = None,
    frequencies: NumericArrayLike | None = None,
) -> ImageSourceResult:
    r"""Synthetic room impulse response of a shoebox by the image-source method.

    Builds every image of the source up to reflection order ``max_order``
    (Vorlander Equation (11.36); Allen & Berkley 1979), then assembles the RIR
    as the sum of the direct sound and one attenuated, delayed unit impulse per
    image (Kuttruff Equations (4.4)-(4.5)). Each image at distance ``r``
    arrives at :math:`r / c` (Vorlander Equation (11.38)) with amplitude
    :math:`\left[ \prod R_{\text{wall}}^{n_{\text{wall}}} \right]
    \mathrm{e}^{-m r / 2} / (4 \pi r)`: the :math:`1 / (4 \pi r)`
    spherical spreading, the product of the wall pressure reflection factors
    :math:`R = \sqrt{1 - \alpha}` (Vorlander Equation (11.39)) over the
    reflections
    the image made, and the air pressure attenuation :math:`\mathrm{e}^{-m r / 2}`.

    With scalar or per-wall ``absorption`` (and no ``frequencies``) the result
    is a broadband RIR; a per-band ``absorption`` (or a given ``frequencies``)
    produces one RIR per band. The Schroeder decay of the synthetic RIR
    reproduces the Eyring reverberation time of the room (Kuttruff Equation
    (5.23)); feed ``ir`` straight to :func:`phonometry.room.decay_curve` or
    :func:`phonometry.room.room_parameters`. A per-band result holds one
    response per band, each a train of impulses weighted with that band's
    absorption and not a band-limited signal: analyse each with
    ``limits=None``, since a band filter would only pass the share of its
    impulses that falls in the band.

    Every impulse is positive, so the RIR holds most of its energy under the
    lowest octaves, where a loudspeaker plays nothing, and a broadband RIR
    analysed in low bands reads the EDT, C50, C80 and D50 of that part, or none.
    With ``max_order`` at its default of 20 or more, and at least twice the
    longest side of the room over the shortest, take that part out before the
    analysis with a high-pass filter at 20 Hz. With fewer orders read C50 and C80
    from the RIR as it is, from the 500 Hz octave up: the filter fills the
    silences between the arrivals, which are then no longer told from a decay
    into noise, and C50 and C80 can come out more than 10 dB off in octaves as
    high as 8 kHz. The EDT needs orders that cover its decay, filtered or not:
    raise ``max_order`` until it stops moving.

    :param dimensions: Room lengths ``(Lx, Ly, Lz)``, m.
    :param source: Source position ``(x, y, z)``, m, strictly inside the room.
    :param receiver: Receiver position ``(x, y, z)``, m, strictly inside.
    :param absorption: Wall absorption coefficient(s) in ``[0, 1]``: a scalar
        (uniform), a length-6 per-wall vector (in the order ``x0``, ``xL``,
        ``y0``, ``yL``, ``z0``, ``zL``), a per-band vector, or a ``(6, n_bands)`` per-wall
        per-band array. A length-6 vector is read as the six per-wall values
        *unless* ``frequencies`` declares six bands, in which case it is a
        per-band curve (uniform across walls); use the ``(6, n_bands)`` form
        for six per-wall values that also vary with frequency.
    :param fs: Sample rate, Hz.
    :param max_order: Reflection-order cut-off (total wall reflections). The
        shoebox has :math:`(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)` audible images
        up to order ``i0`` (Kuttruff Equation (9.23)). Default 20.
    :param speed_of_sound: Speed of sound ``c``, m/s (default
        343 m/s, dry air at 20 °C).
    :param air_attenuation_per_m: Air *intensity* attenuation coefficient ``m``,
        in reciprocal metres (the power attenuation coefficient of ISO 354
        8.1.2.1, :math:`m = \alpha / (10 \lg \mathrm{e})`), scalar or
        per-band; the pressure amplitude of each
        path is scaled by :math:`\mathrm{e}^{-m r / 2}` (Kuttruff 4.1). Default 0 (air
        absorption neglected). Obtain a physical ``m`` from
        :func:`~phonometry.environment.propagation.air_absorption.air_power_attenuation_per_m`.
    :param duration_s: RIR length, s; default the latest image arrival rounded up
        to the next sample.
    :param frequencies: Optional band centre frequencies, Hz, labelling a
        per-band result. When given, its length must match the band count of
        ``absorption`` (or broadcast against it).
    :return: An :class:`ImageSourceResult`.
    :raises ValueError: for a ``dimensions`` that is not three positive
        lengths, a non-positive sample rate, a non-integer or negative
        ``max_order``, a source/receiver outside the room, an absorption
        outside ``[0, 1]`` or of an unsupported shape, a negative
        ``air_attenuation_per_m``, or a ``frequencies`` length that does not match
        the band count.
    :raises TypeError: if ``duration_s`` or ``speed_of_sound`` is not a single number,
        or ``fs`` or ``max_order`` is a flag, a text or an array where a count goes, or
        ``absorption``, ``air_attenuation_per_m``, ``dimensions``, ``frequencies``,
        ``receiver`` or ``source`` holds a text or a value that is not a real number.
    """
    d = real_array(dimensions, "dimensions")
    if d.shape != (3,):
        msg = "'dimensions' must be a 3-vector (Lx, Ly, Lz)."
        raise ValueError(msg)
    lx = require_positive(d[0], "Lx")
    ly = require_positive(d[1], "Ly")
    lz = require_positive(d[2], "Lz")
    dims = (lx, ly, lz)
    require_scalar(fs, "fs")
    if fs <= 0:
        msg = "Sample rate 'fs' must be positive."
        raise ValueError(msg)
    speed_of_sound = require_positive(speed_of_sound, "speed_of_sound")
    max_order = require_count(max_order, "max_order", at_least=0)
    src = _validate_point(source, dims, "source")
    rcv = _validate_point(receiver, dims, "receiver")
    if float(np.linalg.norm(src - rcv)) <= 0.0:
        msg = (
            "source and receiver coincide; the direct path has zero length "
            "and infinite amplitude. Separate them so the direct distance is "
            "positive."
        )
        raise ValueError(msg)

    freq: NDArray[np.float64] | None = None
    n_freq: int | None = None
    if frequencies is not None:
        freq = real_array(frequencies, "frequencies")
        if freq.ndim > 1 or freq.size == 0:
            msg = (
                "'frequencies' must be a scalar or a non-empty 1-D band "
                f"vector; got shape {freq.shape}."
            )
            raise ValueError(msg)
        if not np.all(np.isfinite(freq)) or np.any(freq <= 0.0):
            msg = "'frequencies' must be finite and strictly positive."
            raise ValueError(msg)
        n_freq = freq.size
    reflection, n_alpha_bands = _resolve_walls(absorption, n_freq)
    reflection, m_bands, n_bands, banded = _resolve_band_maps(
        reflection, n_alpha_bands, air_attenuation_per_m, freq
    )

    times, distances, orders, positions, counts = _image_lattice(
        src, rcv, dims, max_order, speed_of_sound
    )
    amp = _image_amplitudes(reflection, counts, m_bands, distances)
    ir = _sample_ir(times, amp, fs, duration_s, n_bands)

    if banded:
        ir_out: NDArray[np.float64] = ir
        amp_out: NDArray[np.float64] = amp
    else:
        ir_out = ir[0]
        amp_out = amp[0]

    return ImageSourceResult(
        ir=ir_out,
        fs=require_count(fs, "fs", at_least=None),
        frequencies=freq,
        times=times,
        distances=distances,
        orders=orders,
        amplitudes=amp_out,
        image_positions=positions,
        dimensions=dims,
        source=(float(src[0]), float(src[1]), float(src[2])),
        receiver=(float(rcv[0]), float(rcv[1]), float(rcv[2])),
        max_order=int(max_order),
        speed_of_sound=float(speed_of_sound),
    )


def audible_image_count(max_order: int | np.integer[Any]) -> int:
    r"""Number of audible shoebox images up to reflection order ``max_order``.

    Kuttruff *Room Acoustics* 6th ed., Equation (9.23):
    :math:`(2/3)(2 i_0^3 + 3 i_0^2 + 4 i_0)`. Every image of a rectangular
    room is
    audible (no visibility test needed), so this is exactly the number of
    impulses :func:`image_source_rir` sums at that order.

    :param max_order: Reflection-order cut-off ``i0`` (non-negative integer).
    :return: The audible image count.
    :raises TypeError: if ``max_order`` is a flag, a text or an array where a count
        goes.
    """
    i0 = require_count(max_order, "max_order", at_least=0)
    return (2 * (2 * i0**3 + 3 * i0**2 + 4 * i0)) // 3


@overload
def reflection_density[S: RealScalar](
    time: S, volume: float, *, speed_of_sound: float = _SPEED_OF_SOUND_M_S
) -> float: ...


@overload
def reflection_density[V: RealValues](
    time: V, volume: float, *, speed_of_sound: float = _SPEED_OF_SOUND_M_S
) -> NDArray[np.float64]: ...


@overload
def reflection_density[A: NumericArrayLike](
    time: A, volume: float, *, speed_of_sound: float = _SPEED_OF_SOUND_M_S
) -> float | NDArray[np.float64]: ...


def reflection_density(
    time: NumericArrayLike,
    volume: float,
    *,
    speed_of_sound: float = _SPEED_OF_SOUND_M_S,
) -> float | NDArray[np.float64]:
    r"""Temporal density of reflections :math:`dN/dt = 4 \pi c^3 t^2 / V`.

    Kuttruff *Room Acoustics* 6th ed., Equation (4.6): the number of image
    sources per unit time whose spheres of radius :math:`c t` sweep the
    receiver.
    Independent of room shape. Useful to judge the reflection-order cut-off of
    :func:`image_source_rir` (the model is complete only while its images keep
    up with this density).

    :param time: Time after the direct sound, s (scalar or array).
    :param volume: Room volume ``V``, m3.
    :param speed_of_sound: Speed of sound ``c``, m/s.
    :return: ``dN/dt`` in reflections per second; a ``float`` for a number; an array for
        a sequence or an array, a zero-dimensional one included.
    :raises TypeError: if ``speed_of_sound`` or ``volume`` is not a single number, or
        ``time`` holds a text or a value that is not a real number.
    """
    volume = require_positive(volume, "volume")
    speed_of_sound = require_positive(speed_of_sound, "speed_of_sound")
    t = real_array(time, "time")
    # Physical density is zero before the direct sound; clamp negative times
    # so the t**2 squaring does not report a spurious positive density.
    out = 4.0 * np.pi * speed_of_sound**3 * np.maximum(t, 0.0) ** 2 / volume
    return as_float_or_array(out, like=(time,))
