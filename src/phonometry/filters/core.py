#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Core processing logic and FilterBank class for phonometry."""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any, ClassVar, Literal, cast

import numpy as np
from scipy import signal

from .._internal.display import RichDisplay
from .._internal.frozen import OwnsArrays, owned_members, read_only
from .._internal.resolve import (
    like_input,
    refuse_foreign_rate,
    resolve_fs,
    resolve_samples,
)
from .._internal.signal import Signal
from .._internal.utils import (
    _ZI_NDIM_MULTICHANNEL,
    _downsamplingfactor,
    _resample_to_length,
)
from .._internal.validation import (
    is_scalar,
    real_array,
    real_number,
    require_choice,
    require_count,
    require_positive,
    require_present,
    require_real,
    require_scalar,
)
from .._internal.warnings import advisories_held, warn_caller
from ..metrology import REFERENCE_VALUES
from ._warnings import FilterBankWarning
from .design import _cheby2_headroom, _design_sos_filter
from .frequencies import _genfreqs

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.types import NumericArrayLike, Real, RealValues

Mode = Literal["rms", "peak"]

#: The two levels a band can report: the RMS and the peak.
_LEVEL_MODES: tuple[Mode, ...] = ("rms", "peak")

__all__ = [
    "BlockProcessing",
    "FilterDesign",
    "LevelCalibration",
    "OctaveFilterBank",
    "OctaveFilterResult",
    "OctaveSpectrogramResult",
    "ResponsePlot",
    "octave_filter",
]

#: Reference sound pressure in air, 20 µPa (ISO 1683:2015 Table 1).
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value


#: The ratio of a band's decimated Nyquist frequency to its upper band edge.
#: A band designed close to its own Nyquist frequency is bent by the bilinear
#: transform: just inside its upper band edge it attenuates less than the same
#: band designed far from it, and above that edge it falls more steeply. At
#: 1.25 the octave bank's adjacent outputs summed to +0.94 dB near a band's
#: upper edge, past the +0.8 dB of class 1 in IEC 61260-1:2014 5.16, and to
#: -1.16 dB near its lower edge. The bend shrinks as the square of this
#: ratio: at 16 it moves the summation of an octave band by at most 0.005 dB
#: and of a one-third-octave band by 0.002 dB, under a hundredth of a decibel.
_DECIMATION_HEADROOM = 16.0

#: The stopband attenuation, in decibels, that the Kaiser window of the
#: multirate anti-aliasing filter is sized for (``scipy.signal.kaiser_beta``).
#: A decimated band reads, besides the band it is designed for, every image
#: the decimation folds onto it: an input at ``k fs/M +/- f`` lands on ``f``.
#: The images of a band's pass band sit about twice the decimated Nyquist
#: frequency above it and more, deep in this filter's stopband, so this filter
#: alone attenuates them. The Kaiser window ``scipy.signal.resample_poly``
#: uses by default (beta 5) left them 68.9 dB down in the default octave bank
#: at 8, 16 and 32 kHz and 70.9 dB to 73.1 dB down at the other common rates:
#: under the 70 dB that Table 1 of IEC 61260-1:2014 asks of class 1 at and
#: beyond :math:`G^{\pm 4}` in the first case and under the 75 dB that
#: IEC 61260:1995 asks of class 0 in all of them. Sized for 120 dB, with the
#: same length, the images of the default octave and one-third-octave banks
#: fall at least 125.4 dB down from 8 kHz to 192 kHz, and the filter's
#: pass-band ripple inside any band drops from 8.4e-3 dB to under 1e-5 dB.
_MULTIRATE_STOPBAND_DB = 120.0

#: The half-length of the anti-aliasing filter in input samples per unit of
#: decimation factor, the length ``scipy.signal.resample_poly`` uses.
_MULTIRATE_HALF_LENGTH = 10


@lru_cache(maxsize=64)
def _multirate_lowpass(factor: int) -> NDArray[np.float64]:
    """The anti-aliasing (and anti-imaging) filter of a band decimated by *factor*.

    A linear-phase Kaiser-windowed sinc of ``2 * 10 * factor + 1`` taps with
    its cutoff at the decimated Nyquist frequency, ``fs / (2 * factor)``, the
    filter :func:`scipy.signal.resample_poly` designs for a down-sampling by
    *factor*, with the window sized for :data:`_MULTIRATE_STOPBAND_DB`. The
    bank decimates through it and interpolates its band signals back through
    it, and :func:`~phonometry.filters.verify_filter_class` grades the
    response a band has with it, so the three read the same filter.

    :param factor: The band's decimation factor, at least 2.
    :return: The filter taps, unit gain at DC, read-only.
    """
    taps = signal.firwin(
        2 * _MULTIRATE_HALF_LENGTH * factor + 1,
        1.0 / factor,
        window=("kaiser", signal.kaiser_beta(_MULTIRATE_STOPBAND_DB)),
    )
    return read_only(np.asarray(taps, dtype=np.float64))


@dataclass(frozen=True)
class OctaveFilterResult(OwnsArrays):
    """What a filter bank gives back for one signal.

    Every other computation in this library hands back a named result, and
    this one used to hand back a tuple whose length depended on a keyword: two
    items normally, three when ``sigbands`` was set. A caller had to remember
    which call it had written to know how to unpack it, and a reader of
    ``_, _, bands = bank.filter(...)`` had to count commas to find out what the
    first two were. They have names now.

    :ivar levels: Band levels, in decibels, shaped ``(bands,)`` for a
        single-channel input and ``(channels, bands)`` for a multichannel one.
        ``None`` when the call asked for no level.
    :ivar frequencies: One band centre per level: exact midband frequencies,
        or IEC 61260-1 nominal labels when the call asked for ``nominal``.
    :ivar bands: The input split into one waveform per band, in the same
        order, or ``None`` when the call did not ask for ``sigbands``. They
        come back in the type they went in as: a :class:`~phonometry.io.Signal`
        input gives Signals and a bare array gives arrays. What that Signal
        says about its units is a separate question, and it answers it itself:
        a calibrated input yields bands in pascals carrying
        ``calibration_factor=1.0``, meaning the conversion is already done,
        and an uncalibrated one yields bands in digital units carrying
        ``None``, because the object never invents a calibration. A bank
        filtering in dBFS, or one carrying a factor of its own, filtered
        digital units, so its bands are handed back as plain arrays rather
        than labelled pascals.

    The band centres and the waveforms are tuples, as every other frozen
    result holds a sequence: a list inside a frozen record is one a caller
    could still append to. A record built by hand with lists holds them as
    tuples.
    """

    levels: NDArray[np.float64] | None
    frequencies: tuple[float, ...] | tuple[str, ...]
    bands: tuple[Signal, ...] | tuple[NDArray[np.float64], ...] | None = None

    def __post_init__(self) -> None:
        """Hold the band centres and the waveforms as tuples, every array its own."""
        object.__setattr__(self, "frequencies", tuple(self.frequencies))
        if self.bands is not None:
            object.__setattr__(self, "bands", owned_members(self.bands, "bands", self))

    def require_levels(self) -> NDArray[np.float64]:
        """The band levels, or a clear error when the call asked for none.

        ``levels`` is ``None`` for a call made with ``calculate_level=False``,
        and code that needs the levels would otherwise meet that ``None`` some
        lines later, as an operation on it. This says what happened.

        :return: The band levels.
        :raises ValueError: when the call asked for no level.
        """
        if self.levels is None:
            msg = (
                "this result carries no level: it was made by a call with "
                "calculate_level=False"
            )
            raise ValueError(msg)
        return self.levels

    def require_bands(self) -> tuple[Signal, ...] | tuple[NDArray[np.float64], ...]:
        """The per-band waveforms, or a clear error when none were kept.

        Splitting a record into bands costs a copy per band, so it only
        happens when ``sigbands`` asks for it. This is how code that needs
        them says so.

        :return: One waveform per band, in band order.
        :raises ValueError: when the call did not ask for ``sigbands``.
        """
        if self.bands is None:
            msg = (
                "this result kept no band waveforms: call with sigbands=True "
                "to have them"
            )
            raise ValueError(msg)
        return self.bands

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the band levels against their band centres.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        :raises ValueError: when the call that made this result asked for no
            level, because there is then nothing to draw.
        """
        from .._i18n import check_language
        from .._plot.filters import plot_octave_levels

        check_language(language)
        return plot_octave_levels(self, ax=ax, language=language, **kwargs)


#: The ranks a spectrogram's ``levels`` can have: ``(bands, frames)`` for one
#: channel, ``(channels, bands, frames)`` for several.
_SPECTROGRAM_RANKS = (2, 3)


def _spectrogram_axis(
    value: object, name: str, levels: NDArray[np.float64]
) -> NDArray[np.float64]:
    """One axis of a spectrogram as a float array as long as its axis of ``levels``.

    :param value: The axis as the record was given it.
    :param name: Its field name, for the message: ``times`` runs along the
        frames of ``levels``, every other axis along its bands.
    :param levels: The level grid, ``(bands, frames)`` or ``(channels, bands,
        frames)``.
    :return: The axis as a one-dimensional ``float64`` array.
    :raises ValueError: if the axis is not one-dimensional or not as long as
        its axis of ``levels``.
    """
    count = levels.shape[-1 if name == "times" else -2]
    axis = real_array(cast("NumericArrayLike", value), name)
    if axis.ndim != 1:
        msg = (
            f"OctaveSpectrogramResult: '{name}' must be one-dimensional; "
            f"got shape {axis.shape}."
        )
        raise ValueError(msg)
    if axis.size != count:
        what = "frames" if name == "times" else "bands"
        msg = (
            f"OctaveSpectrogramResult: 'levels' holds {count} {what} and "
            f"'{name}' {axis.size}."
        )
        raise ValueError(msg)
    return axis


#: How far apart, relatively, the shared edge of two neighbouring bands and
#: the log widths of two bands of one bank may be. A bank's edges agree to
#: 1.5e-14 at worst over fractions 1 to 24; this only refuses edges that are
#: not one bank's.
_EDGE_RTOL = 1e-9


def _require_bank_edges(
    frequencies: NDArray[np.float64],
    lower: NDArray[np.float64],
    upper: NDArray[np.float64],
) -> None:
    """Refuse band edges that are not the bands of one filter bank.

    The plot draws one row per band, all equally tall on a logarithmic axis,
    from the first lower edge to the last upper edge. That is what the bands of
    a bank are: positive, each enclosing its centre, each starting where the
    one below it ends, all equally wide in log frequency.

    :param frequencies: The band centres, in hertz.
    :param lower: The lower edge of each band, in hertz.
    :param upper: The upper edge of each band, in hertz.
    :raises ValueError: for an edge that is not positive and finite, a band
        whose edges do not enclose its centre, or bands that are not
        contiguous and equally wide on a logarithmic axis.
    """
    if not (np.all(np.isfinite(lower)) and np.all(np.isfinite(upper))) or np.any(
        lower <= 0.0
    ):
        msg = (
            "OctaveSpectrogramResult: 'lower_edges' and 'upper_edges' must be "
            "positive and finite."
        )
        raise ValueError(msg)
    if not np.all((lower < frequencies) & (frequencies < upper)):
        msg = (
            "OctaveSpectrogramResult: each band's edges must enclose its centre, "
            "'lower_edges' < 'frequencies' < 'upper_edges'."
        )
        raise ValueError(msg)
    widths = np.log(upper / lower)
    if frequencies.size > 1 and not (
        np.allclose(lower[1:], upper[:-1], rtol=_EDGE_RTOL, atol=0.0)
        and np.allclose(widths, widths[0], rtol=_EDGE_RTOL, atol=0.0)
    ):
        msg = (
            "OctaveSpectrogramResult: the bands must be contiguous and equally "
            "wide on a logarithmic axis, as the bands of one filter bank are."
        )
        raise ValueError(msg)


@dataclass(frozen=True)
class OctaveSpectrogramResult(OwnsArrays):
    """Band levels over time: what :meth:`OctaveFilterBank.spectrogram` returns.

    A record with named fields rather than a ``(levels, frequencies, times)``
    tuple, so it cannot be unpacked by position: read ``.levels``,
    ``.frequencies`` and ``.times``, or draw it with :meth:`plot`.

    :ivar levels: The level of each band in each analysis window, in
        decibels: shaped ``(bands, frames)`` for a single-channel input and
        ``(channels, bands, frames)`` for a multichannel one.
    :ivar frequencies: The exact mid-band frequency of each band, in hertz,
        as a read-only array.
    :ivar times: The centre of each analysis window, in seconds.
    :ivar lower_edges: The lower edge of each band, in hertz, as the bank
        designed it.
    :ivar upper_edges: The upper edge of each band, in hertz.
    """

    levels: NDArray[np.float64]
    frequencies: NDArray[np.float64]
    times: NDArray[np.float64]
    lower_edges: NDArray[np.float64]
    upper_edges: NDArray[np.float64]

    def __post_init__(self) -> None:
        """Hold the axes as float arrays and pin the level grid to all of them.

        The plot places the raster by the ends of :attr:`times` and by the
        edges of the first and the last band, so a grid with one band or one
        frame too many would be stretched across the axes without complaint.
        It is refused here.

        :raises TypeError: if ``lower_edges`` or ``upper_edges`` is ``None``, or
            ``levels`` holds a text or a value that is not a real number.
        :raises ValueError: if ``levels`` is neither two- nor
            three-dimensional, an axis is not one-dimensional, the band or
            frame axis of ``levels`` disagrees with ``frequencies``, an edge
            array or ``times``, or the edges are not the bands of one filter
            bank (see :func:`_require_bank_edges`).
        """
        require_present(self, "lower_edges", "upper_edges")
        levels = real_array(self.levels, "levels")
        if levels.ndim not in _SPECTROGRAM_RANKS:
            msg = (
                "OctaveSpectrogramResult: 'levels' must be (bands, frames) or "
                f"(channels, bands, frames); got shape {levels.shape}."
            )
            raise ValueError(msg)
        axes = {
            name: _spectrogram_axis(getattr(self, name), name, levels)
            for name in ("frequencies", "times", "lower_edges", "upper_edges")
        }
        _require_bank_edges(
            axes["frequencies"], axes["lower_edges"], axes["upper_edges"]
        )
        object.__setattr__(self, "levels", read_only(levels))
        for name, axis in axes.items():
            object.__setattr__(self, name, read_only(axis))

    def plot(
        self,
        ax: Axes | None = None,
        *,
        channel: int | np.integer[Any] | None = None,
        language: Language = "en",
        **kwargs: Any,
    ) -> Axes:
        """Draw the levels as one raster over time and band centre, with a colour bar.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param ax: Existing axes, or ``None`` to create a figure.
        :param channel: Which channel of a multichannel result to draw,
            counted from 0. A multichannel result needs it; a single-channel
            one takes ``None`` or ``0``.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to ``imshow``.
        :raises TypeError: for a ``channel`` that is not a number, or is a
            bool.
        :raises ValueError: for a multichannel result drawn without
            ``channel``, a ``channel`` that is not a whole number, or one the
            result does not hold.
        """
        from .._i18n import check_language
        from .._plot.filters import plot_octave_spectrogram

        check_language(language)
        return plot_octave_spectrogram(
            self, ax=ax, channel=channel, language=language, **kwargs
        )


@dataclass(frozen=True, kw_only=True)
class FilterDesign(RichDisplay):
    """How the band-pass filters of a bank are designed.

    The defaults are the design used everywhere in the library: Butterworth
    sections, evaluated band by band on a decimated sample rate.

    :ivar filter_type: Type of filter ('butter', 'cheby1', 'cheby2', 'ellip',
        'bessel'). Only ``butter`` meets the class 1 mask of IEC 61260-1:2014
        Table 1 with the default parameters (``cheby2`` also does once
        ``attenuation`` >= 70 dB, see below); ``cheby1``/``ellip``/``bessel``
        fail on passband ripple or roll-off regardless of parameters (default
        'butter'). On the whole of that edition, as
        :func:`~phonometry.filters.verify_filter_class` grades it, see
        ``resample``.
    :ivar ripple: Passband ripple in dB, for cheby1 and ellip (default 0.1).
    :ivar attenuation: Stopband attenuation in dB (default 72.0). For the
        ``cheby2`` filter scipy pins the equiripple deep-stopband floor at
        exactly this value, so it must be >= 70 dB for the bank to meet the
        IEC 61260-1:2014 class 1 deep-stopband limit (Omega >= G^4). The
        72 dB default clears class 1 with the same +0.400 dB passband margin
        as ``butter``.
    :ivar resample: If True, resampling is performed: each band is filtered on
        a decimated sample rate whose Nyquist frequency is at least sixteen
        times its upper band edge (default True). The order 6 ``butter``
        octave and one-third-octave banks are class 1 on every requirement
        either way, decimated or at the full rate (``False``); the decimation
        moves the summation of adjacent outputs by at most 0.005 dB. A
        decimated band runs its input through a linear-phase anti-aliasing
        filter sized for a 120 dB stopband, which keeps every alias image
        the decimation folds onto the band more than 125 dB below it, and
        :func:`~phonometry.filters.verify_filter_class` grades those images.
    """

    filter_type: Literal["butter", "cheby1", "cheby2", "ellip", "bessel"] = "butter"
    ripple: float = 0.1
    attenuation: float = 72.0
    resample: bool = True

    def __post_init__(self) -> None:
        """Refuse a choice its ``Literal`` does not list, when the record is built.

        :raises TypeError: if ``filter_type`` is not a text.
        """
        require_choice(
            self.filter_type,
            "filter_type",
            ("butter", "cheby1", "cheby2", "ellip", "bessel"),
        )


@dataclass(frozen=True, kw_only=True)
class LevelCalibration(RichDisplay):
    """How the energy in a band becomes a level reading.

    :ivar factor: Calibration factor for SPL calculation: multiplies the
        digital amplitude to obtain pascals (default 1.0).
    :ivar dbfs: If True, calculate SPL in dBFS, where 0 dB is a full-scale
        RMS of 1.0, instead of dB SPL re 20 uPa; ``factor`` is then not
        applied (default False).
    """

    factor: float = 1.0
    dbfs: bool = False


@dataclass(frozen=True)
class BlockProcessing(RichDisplay):
    """How the bank carries its filter state from one block to the next.

    :ivar stateful: If True, carry filter state between calls. Useful for
        block processing (default False).
    :ivar steady_ic: If True, calculate steady state initial conditions for
        filter (default False).
    """

    _: KW_ONLY
    stateful: bool = False
    steady_ic: bool = False


@dataclass(frozen=True)
class ResponsePlot(RichDisplay):
    """The filter-response plot drawn while the bank is being designed.

    :ivar show: If True, show the filter response plot (default False).
    :ivar file: Path to save the filter response plot (default None).
    """

    _: KW_ONLY
    show: bool = False
    file: str | None = None


#: The defaults of the bank and of :func:`octave_filter`: the design that is
#: class 1 on every requirement of IEC 61260-1:2014 it is graded on (the
#: Table 1 mask, the effective bandwidth of 5.12 and the summation of 5.16),
#: no calibration, no carried state and no response plot.
#: One shared instance each: the bundles are frozen, so a call cannot
#: mutate them.
_DEFAULT_DESIGN = FilterDesign()
_DEFAULT_CALIBRATION = LevelCalibration()
_DEFAULT_BLOCK_PROCESSING = BlockProcessing()
_DEFAULT_RESPONSE_PLOT = ResponsePlot()


def _validate_bank_design(
    fs: float,
    fraction: float | np.integer[Any],
    limits: RealValues | None,
    design: FilterDesign,
    block_processing: BlockProcessing,
) -> list[float]:
    """Check the bank design arguments and resolve the frequency limits.

    Raises :class:`ValueError` for any unusable combination and returns the
    limits actually used, filling in the default ``[12, 20000]`` Hz span when
    none was given.
    """
    require_scalar(fraction, "fraction")
    require_scalar(fs, "fs")
    if fs <= 0:
        msg = "Sample rate 'fs' must be positive."
        raise ValueError(msg)
    if fraction <= 0:
        msg = "Bandwidth 'fraction' must be positive."
        raise ValueError(msg)
    if limits is None:
        limits = [12, 20000]
    # Two frequencies, each one number: a one-element array would pass the
    # comparisons below on every numpy and reach float() in the band
    # generator, which numpy 2.0 to 2.3 answer with its element.
    msg = "Limits must be a list of two frequencies [f_min, f_max]."
    if not all(is_scalar(f) for f in limits):
        raise TypeError(msg)
    # The length of a fixed-size argument, not a quantity.
    if len(limits) != 2:  # noqa: PLR2004
        raise ValueError(msg)
    if limits[0] <= 0 or limits[1] <= 0:
        msg = "Limit frequencies must be positive."
        raise ValueError(msg)
    if limits[0] >= limits[1]:
        msg = "The lower limit must be less than the upper limit."
        raise ValueError(msg)
    if design.resample and block_processing.stateful:
        # a stateful resampling algorithm would be required...
        msg = "Resampling and stateful behaviour (block processing) are not supported."
        raise ValueError(msg)
    return [real_number(f, "limits") for f in limits]


def _require_level_mode(mode: object) -> Mode:
    """Check ``mode`` at the entry point the caller typed, as written.

    ``_calculate_level`` inspects the mode band by band, after the filtering
    work is done and only when levels are computed at all, so a typo used to
    surface late or, with ``calculate_level=False``, not at all.

    :param mode: The requested level mode.
    :return: The validated mode.
    :raises TypeError: for a non-string mode.
    :raises ValueError: for a string that is neither ``'rms'`` nor ``'peak'``.
    """
    return require_choice(mode, "mode", _LEVEL_MODES)


def _require_bank_input(x_proc: NDArray[np.float64]) -> None:
    """Reject shapes the bank has no reading for, naming ``x``.

    The shared ``require_1d_signal`` cannot be used here: this bank documents
    2-D ``[channels, samples]`` input as legal. Anything beyond that used to
    travel on and die in numpy broadcasting (or come back silently truncated
    with ``sigbands=True``), and an empty signal reached scipy's ``sosfilt``
    reshape after numpy had already warned about detrending an empty slice.

    :param x_proc: The input, already resolved to an array (at least 1-D:
        ``resolve_samples`` promotes a bare scalar).
    :raises ValueError: for an array of more than two axes, or an input with
        no samples.
    """
    # The number is a count of array axes, not a quantity.
    if x_proc.ndim > 2:  # noqa: PLR2004
        msg = (
            "'x' must be a 1-D signal or a 2-D [channels, samples] array; "
            f"got shape {x_proc.shape}."
        )
        raise ValueError(msg)
    if x_proc.shape[-1] == 0:
        msg = "'x' must contain at least one sample."
        raise ValueError(msg)


def _resolve_limits(limits: RealValues | None) -> list[float] | None:
    """Check ``limits`` is a pair of numbers before it is hashed or compared.

    The bank constructor owns the value checks (count, positivity, ordering,
    and the default when ``None``); this rejects only the shapes those checks
    would die on anonymously, in the cache key's ``float()`` coercion or in
    ``len()``: a non-sequence, or a non-numeric entry.

    :param limits: The requested frequency limits, or ``None`` for the default.
    :return: The limits as a list of floats, or ``None``.
    :raises TypeError: for a non-sequence, or an entry that is a text or not a
        number.
    :raises ValueError: for an entry too large for a float.
    """
    if limits is None:
        return None
    msg = f"'limits' must be a pair of frequencies [f_min, f_max]; got {limits!r}."
    try:
        return [require_real(f, msg) for f in limits]
    except TypeError:
        raise TypeError(msg) from None


class OctaveFilterBank:
    """A class-based representation of an Octave Filter Bank.
    Allows for pre-calculating and reusing filter coefficients.
    """

    #: Whether the constructor names the bands of the caller's limits that the
    #: rate leaves out. A bank :func:`octave_filter` keeps in its design cache
    #: leaves that to the call, which names them every time.
    _names_left_out: ClassVar[bool] = True

    def __init__(
        self,
        fs: float,
        fraction: float | np.integer[Any] = 1,
        order: int | np.integer[Any] = 6,
        limits: RealValues | None = None,
        *,
        design: FilterDesign = _DEFAULT_DESIGN,
        calibration: LevelCalibration = _DEFAULT_CALIBRATION,
        block_processing: BlockProcessing = _DEFAULT_BLOCK_PROCESSING,
        response_plot: ResponsePlot = _DEFAULT_RESPONSE_PLOT,
    ) -> None:
        """Initialize the Octave Filter Bank.

        :param fs: Sample rate in Hz.
        :param fraction: Bandwidth fraction (e.g., 1 for octave, 3 for 1/3 octave).
        :param order: Filter order.
        :param limits: Frequency limits [f_min, f_max], a sequence or an
            array of the two.
        :param design: How the band filters are designed: family, ripple,
            stopband attenuation and multirate decimation
            (:class:`FilterDesign`). Only ``butter`` meets the class 1 mask
            of IEC 61260-1:2014 Table 1 with the default parameters
            (``cheby2`` also does once ``attenuation`` >= 70 dB);
            ``cheby1``/``ellip``/``bessel`` fail on passband ripple or
            roll-off regardless of parameters. The octave and
            one-third-octave banks are class 1 on every requirement,
            decimated or filtered at the full rate
            (``FilterDesign(resample=False)``).
        :param calibration: How band energy becomes a level: calibration
            factor and dBFS switch (:class:`LevelCalibration`).
        :param block_processing: Whether the bank carries its filter state
            between calls, and how that state starts (:class:`BlockProcessing`).
        :param response_plot: Whether to show or save the filter response plot
            drawn while designing the bank (:class:`ResponsePlot`).
        :raises ValueError: for a sample rate or a bandwidth that is not
            positive, an ``order`` that is not a whole number from 1,
            frequency limits or a design the bank cannot be built with, or a
            sample rate that holds no band of the span, the default one or
            ``limits``: the upper edge of the lowest band above fs/2.
        :raises TypeError: if ``fraction`` or ``fs`` is not a single number, or
            ``order`` is a flag, a text or an array where a count goes.
            An element of ``limits`` is refused the same way when it is not one real number.
        :warns FilterBankWarning: when ``limits`` asks for a band whose upper
            edge lies above fs/2, naming the bands left out. The default span,
            12 Hz to 20 kHz, is trimmed to the bands ``fs`` holds without a
            warning: at 44.1 kHz the 20 kHz third octave, whose upper edge is
            22.4 kHz, is left out.
        """
        # Every advisory waits for the result: a refusal reached after one is
        # still what the caller meets under -W error.
        with advisories_held():
            order = require_count(order, "order")
            # Asked before the default fills it in: only limits the caller gave are
            # worth a warning when the rate cannot hold their top bands.
            limits_given = limits is not None
            limits = _validate_bank_design(
                fs, fraction, limits, design, block_processing
            )
            # A NumPy integer is read as the int it holds, so the bank keeps the
            # plain number an int argument leaves there.
            if isinstance(fraction, np.integer):
                fraction = int(fraction)

            self.fs = fs
            self.fraction = fraction
            self.order = order
            self.limits = limits
            self.filter_type = design.filter_type
            self.ripple: float = design.ripple
            self.attenuation: float = design.attenuation
            self.calibration_factor: float = calibration.factor
            self.dbfs: bool = calibration.dbfs
            # Whether the caller left the whole calibration bundle alone, which is
            # what decides if a calibrated Signal may supply its own factor. Asked
            # of the bundle rather than of its float field: comparing the frozen
            # dataclass to the default says "untouched" in one question, and it
            # folds in the dBFS switch, since a dBFS bank is referenced to digital
            # full scale and must not be handed pascals either.
            self._default_calibration = calibration == _DEFAULT_CALIBRATION
            self.stateful: bool = block_processing.stateful

            # The band set the bank is designed on, held as one immutable record
            # and read through the properties below.
            self._bands = _genfreqs(
                limits, fraction, fs, warn=limits_given and self._names_left_out
            )

            # Calculate factors and design SOS
            if design.resample:
                headroom = _DECIMATION_HEADROOM
                if design.filter_type == "cheby2":
                    # The cheby2 stopband extends above the band's upper edge;
                    # 5% safety margin so it clears the decimated Nyquist.
                    headroom = max(
                        headroom,
                        1.05 * _cheby2_headroom(fraction, order, design.attenuation),
                    )
                # The decimation factor of each band, a whole number from 1.
                self.factor: NDArray[np.int_] = _downsamplingfactor(
                    self.upper_edges.tolist(), fs, headroom
                )
            else:
                self.factor = np.ones(self.n_bands, dtype=int)

            self.sos: list[NDArray[np.float64]] = _design_sos_filter(
                freq=self.frequencies.tolist(),
                freq_d=self.lower_edges.tolist(),
                freq_u=self.upper_edges.tolist(),
                fs=fs,
                order=order,
                factor=self.factor,
                filter_type=design.filter_type,
                ripple=design.ripple,
                attenuation=design.attenuation,
                show=response_plot.show,
                plot_file=response_plot.file,
            )

            # Calculate initial conditions for filter state
            if self.stateful:
                self._init_filter_state(steady_ic=block_processing.steady_ic)

    def _init_filter_state(self, *, steady_ic: bool) -> None:
        """Initialize filter state (zi) for stateful block-wise processing.

        Uses lazy initialization: zi arrays are allocated on first use in
        _filter_and_resample() so the channel count matches the actual input.
        """
        self.zi: list[NDArray[np.float64]] = [np.array([]) for _ in range(self.n_bands)]
        self._steady_ic = steady_ic

    @property
    def frequencies(self) -> NDArray[np.float64]:
        """The exact mid-band frequency of each band, in hertz (read-only)."""
        return self._bands.frequencies

    @property
    def lower_edges(self) -> NDArray[np.float64]:
        """The lower band-edge frequency of each band, in hertz (read-only)."""
        return self._bands.lower_edges

    @property
    def upper_edges(self) -> NDArray[np.float64]:
        """The upper band-edge frequency of each band, in hertz (read-only)."""
        return self._bands.upper_edges

    @property
    def labels(self) -> tuple[str, ...]:
        """The IEC 61260-1 nominal mid-band frequency of each band, as text."""
        return self._bands.labels

    @property
    def n_bands(self) -> int:
        """How many bands the bank holds."""
        return int(self._bands.frequencies.size)

    def __repr__(self) -> str:
        """Design summary: fs, fraction, order, limits, filter family and band count."""
        return (
            f"OctaveFilterBank(fs={self.fs}, fraction={self.fraction}, order={self.order}, "
            f"limits={self.limits}, filter_type='{self.filter_type}', "
            f"n_bands={self.n_bands})"
        )

    def filter(
        self,
        x: Signal | NumericArrayLike,
        *,
        sigbands: bool = False,
        mode: Mode = "rms",
        detrend: bool = True,
        calculate_level: bool = True,
        nominal: bool = False,
        zero_phase: bool = False,
    ) -> OctaveFilterResult:
        """Apply the pre-designed filter bank to a signal.

        :param x: Input signal (1D array or 2D array [channels, samples]), or
            a :class:`phonometry.io.Signal`. A Signal recorded at another rate
            than the one this bank was designed for is refused rather than
            filtered; a calibrated one is filtered in pascals unless the bank
            carries a calibration factor of its own, or reads in dBFS.
        :param sigbands: If True, also return the signal in the time domain divided into bands.
        :param mode: 'rms' for energy-based level, 'peak' for peak-holding level.
            Note: 'peak' includes the filter's onset transient; a tone that
            starts abruptly can overshoot by ~1 dB. For steady signals,
            discard the first ~5/f_low seconds or use longer signals.
        :param detrend: If True, remove DC offset from signal before filtering (Default: True).
        :param calculate_level: If True, calculate SPL.
        :param nominal: If True, return IEC 61260-1 nominal frequency labels (List[str]) instead of exact floats.
        :param zero_phase: If True, filter each band forward and then backward
            (``sosfiltfilt``). The two passes cancel the group delay and square
            the magnitude response, so the attenuation in decibels doubles at
            every frequency: the pair is 6.02 dB down at the band edges, where
            one pass is 3.01 dB down. As a pair it is therefore not a class 1
            filter of IEC 61260-1:2014: Table 1 allows at most 5.3 dB at a band
            edge, and the outputs of two adjacent bands sum to 3.0 dB under the
            input at their common edge, where 5.16 allows 1.8 dB. The level of
            a white noise reads lower than with one pass, by
            ``10 lg(1 - 1/(2 order))``, 0.38 dB at the default order 6 (a pink
            noise reads 0.36 dB lower in an octave band); a tone at the band
            centre reads the same. Nor is it the time-reversal
            technique of ISO 3382-2:2008, 7.3 NOTE and ISO 10848-1:2017, 7.3.5,
            which is one pass over the record reversed in time ("inversion of
            the impulse response with respect to time before filtering",
            7.3.5 NOTE 1). Use it to keep events aligned in time across bands,
            and filter forward where the band level has to be that of a
            standard filter. Offline analysis only; incompatible with stateful
            mode.
        :return: An :class:`OctaveFilterResult` carrying the band ``levels``,
            their ``frequencies`` and, when ``sigbands`` asked for them, the
            per-band ``bands``.
        :raises TypeError: if ``mode`` is not a text.
        """
        if zero_phase and self.stateful:
            msg = "zero_phase is not compatible with stateful processing."
            raise ValueError(msg)
        mode = _require_level_mode(mode)

        x_proc, is_multichannel = self._prepare_signal(x=x, detrend=detrend)
        num_channels = x_proc.shape[0]

        # Process signal across all bands and channels
        spl, xb = self._process_bands(
            x_proc=x_proc,
            num_channels=num_channels,
            sigbands=sigbands,
            mode=mode,
            calculate_level=calculate_level,
            zero_phase=zero_phase,
        )

        # Format output based on input dimensionality
        if not is_multichannel:
            if spl is not None:
                spl = spl[0]
            if sigbands and xb is not None:
                xb = [band[0] for band in xb]

        freq_out: tuple[float, ...] | tuple[str, ...] = (
            self.labels if nominal else tuple(self.frequencies.tolist())
        )

        if sigbands and xb is not None:
            # The band waveforms are pressure records and come back as
            # Signals, but only when this bank read the object's calibration
            # in the first place. A dBFS bank, or one carrying a calibration
            # of its own, filtered digital units: handing those back as a
            # Signal would label them pascals. See _default_calibration.
            if isinstance(x, Signal) and self._default_calibration:
                bands = tuple(like_input(x, band, fs=self.fs) for band in xb)
                return OctaveFilterResult(spl, freq_out, bands)
            return OctaveFilterResult(spl, freq_out, tuple(xb))
        return OctaveFilterResult(spl, freq_out)

    def _prepare_signal(
        self, x: Signal | NumericArrayLike, *, detrend: bool
    ) -> tuple[NDArray[np.float64], bool]:
        """Coerce the input to a 2D ``[channels, samples]`` array for filtering.

        Optionally removes the DC offset (warning when that is done on a
        stateful bank, where it can introduce discontinuities between blocks)
        and reports whether the caller supplied multichannel input, so the
        caller can squeeze the results back to 1D.

        A :class:`~phonometry.io.Signal` recorded at another rate is refused
        here rather than filtered by a bank designed for a different one.
        Its calibration is honoured only when the bank carries none of its
        own: the bank's ``LevelCalibration`` is the explicit knob, and
        applying both would square the factor. A dBFS bank ignores it
        outright: dBFS is referenced to digital full scale, so converting
        the samples to pascals first would offset every band by
        ``20*log10(factor)`` while still calling the result dBFS.
        """
        refuse_foreign_rate(x, self.fs, "filter bank")
        x_proc = resolve_samples(x, calibrate=self._default_calibration)
        _require_bank_input(x_proc)

        if detrend:
            if self.stateful:
                warn_caller(
                    "Detrending is not recommended during block processing "
                    "as it can introduce discontinuities between blocks.",
                    FilterBankWarning,
                )
            # Axis -1 handles both 1D and 2D arrays correctly
            x_proc = signal.detrend(x_proc, axis=-1, type="constant")

        is_multichannel = x_proc.ndim > 1
        if not is_multichannel:
            x_proc = x_proc[np.newaxis, :]  # Standardize to 2D
        return x_proc, is_multichannel

    def spectrogram(
        self,
        x: Signal | NumericArrayLike,
        window_time: float = 0.125,
        overlap: float = 0.5,
        mode: Mode = "rms",
        *,
        detrend: bool = True,
        zero_phase: bool = False,
    ) -> OctaveSpectrogramResult:
        """Short-time fractional-octave analysis: level per band over time.

        :param x: Input signal (1D array or 2D array [channels, samples]), or
            a :class:`phonometry.io.Signal`. It follows the same rate and
            calibration rules as :meth:`filter`: a Signal at another rate is
            refused, and a
            calibrated one is analysed in pascals unless this bank carries a
            calibration factor of its own or reads in dBFS. The two methods
            must not report different levels for the same recording.
        :param window_time: Analysis window length in seconds.
        :param overlap: Window overlap fraction in [0, 1).
        :param mode: 'rms' or 'peak' (per window).
        :param detrend: If True, remove DC offset before filtering.
        :param zero_phase: If True, filter bands forward-backward so their
            group delays don't skew the frames (offline analysis only). The
            pair of passes is 6.02 dB down at the band edges and reads a
            white noise 0.38 dB lower at the default order 6; see
            :meth:`filter`.
        :return: An :class:`OctaveSpectrogramResult`. Its ``levels`` are
            shaped ``(bands, frames)`` for 1D input and
            ``(channels, bands, frames)`` for 2D input, ``frequencies`` holds
            the exact mid-band frequencies and ``times`` each window's centre
            in seconds.
        :raises TypeError: if ``overlap`` or ``window_time`` is not a single number, or
            ``mode`` is not a text.
        """
        require_scalar(overlap, "overlap")
        if self.stateful:
            msg = "spectrogram() is not supported on stateful banks."
            raise ValueError(msg)
        if not 0 <= overlap < 1:
            msg = "overlap must be in [0, 1)."
            raise ValueError(msg)
        mode = _require_level_mode(mode)
        window_time = require_positive(window_time, "window_time")

        refuse_foreign_rate(x, self.fs, "filter bank")
        x_proc = resolve_samples(x, calibrate=self._default_calibration)
        _require_bank_input(x_proc)
        is_multichannel = x_proc.ndim > 1
        n_samples = x_proc.shape[-1]
        win = round(window_time * self.fs)
        hop = max(1, round(win * (1 - overlap)))
        if win <= 0 or win > n_samples:
            msg = "window_time must be positive and shorter than the signal."
            raise ValueError(msg)

        # Filter once per band at full rate so windows stay time-aligned
        # across bands regardless of per-band decimation.
        if detrend:
            x_proc = signal.detrend(x_proc, axis=-1, type="constant")
        x_2d = x_proc if is_multichannel else x_proc[np.newaxis, :]
        _, bands_opt = self._process_bands(
            x_2d,
            x_2d.shape[0],
            sigbands=True,
            mode=mode,
            calculate_level=False,
            zero_phase=zero_phase,
        )
        # sigbands=True always fills the band list
        bands = cast("list[NDArray[np.float64]]", bands_opt)

        starts = np.arange(0, n_samples - win + 1, hop)
        times = (starts + win / 2) / self.fs

        levels = np.zeros((x_2d.shape[0], self.n_bands, len(starts)))
        # Frames are processed in chunks: the strided view itself is free,
        # but reducing it materializes temporaries of chunk*win samples, so
        # chunking keeps memory bounded for long signals / high overlap.
        frame_chunk = 256
        for b, yb in enumerate(bands):
            windows = np.lib.stride_tricks.sliding_window_view(yb, win, axis=-1)[
                :, ::hop, :
            ]
            for j0 in range(0, windows.shape[1], frame_chunk):
                seg = windows[:, j0 : j0 + frame_chunk, :]
                levels[:, b, j0 : j0 + frame_chunk] = self._calculate_level(seg, mode)

        return OctaveSpectrogramResult(
            levels=levels if is_multichannel else levels[0],
            frequencies=self.frequencies,
            times=times,
            lower_edges=self.lower_edges,
            upper_edges=self.upper_edges,
        )

    def _process_bands(
        self,
        x_proc: NDArray[np.float64],
        num_channels: int,
        *,
        sigbands: bool,
        mode: Mode = "rms",
        calculate_level: bool = True,
        zero_phase: bool = False,
    ) -> tuple[NDArray[np.float64] | None, list[NDArray[np.float64]] | None]:
        """Process signal through each frequency band.

        :param x_proc: Standardized 2D input signal [channels, samples].
        :param num_channels: Number of channels.
        :param sigbands: If True, return filtered bands.
        :param mode: 'rms' or 'peak'.
        :param calculate_level: If True, calculate SPL.
        :param zero_phase: If True, filter forward and then backward, which
            squares the magnitude response (see :meth:`filter`).
        :return: A tuple containing (SPL_array, Optional_List_of_filtered_signals).
        """
        spl = np.zeros([num_channels, self.n_bands]) if calculate_level else None
        xb: list[NDArray[np.float64]] | None = (
            [np.array([]) for _ in range(self.n_bands)] if sigbands else None
        )

        for idx in range(self.n_bands):
            # Vectorized processing for all channels
            filtered_signal = self._filter_and_resample(
                x=x_proc, idx=idx, zero_phase=zero_phase
            )

            if calculate_level and spl is not None:
                # Sound Level Calculation (returns array of shape [num_channels])
                spl[:, idx] = self._calculate_level(filtered_signal, mode)

            if sigbands and xb is not None:
                # Restore original length
                # filtered_signal is [channels, downsampled_samples]
                factor = int(self.factor[idx])
                y_resampled = _resample_to_length(
                    filtered_signal,
                    factor,
                    x_proc.shape[1],
                    taps=_multirate_lowpass(factor) if factor > 1 else None,
                )
                xb[idx] = y_resampled

        return spl, xb

    def _filter_and_resample(
        self, x: NDArray[np.float64], idx: int, *, zero_phase: bool = False
    ) -> NDArray[np.float64]:
        """Resample and filter for a specific band (vectorized)."""
        if not zero_phase and not self.stateful:
            return _decimate_and_filter(x, self.sos[idx], int(self.factor[idx]))
        sd = _decimate(x, int(self.factor[idx]))

        if zero_phase:
            # sosfiltfilt requires padlen < n - 1; heavily decimated bands can
            # be shorter than the default padding, so clamp it.
            n_sections = self.sos[idx].shape[0]
            padlen = min(3 * (2 * n_sections + 1), max(sd.shape[-1] - 2, 0))
            y = signal.sosfiltfilt(self.sos[idx], sd, axis=-1, padlen=padlen)
        else:
            # Stateful forward filtering: the stateless forward path left
            # through _decimate_and_filter above.
            n_channels = sd.shape[0]
            # Lazy init: allocate zi with correct channel count on first use
            if (
                self.zi[idx].ndim < _ZI_NDIM_MULTICHANNEL
                or self.zi[idx].shape[1] != n_channels
            ):
                n_sections = self.sos[idx].shape[0]
                if not self._steady_ic:
                    self.zi[idx] = np.zeros((n_sections, n_channels, 2))
                else:
                    zi_base = signal.sosfilt_zi(self.sos[idx])
                    self.zi[idx] = np.tile(
                        zi_base[:, np.newaxis, :], (1, n_channels, 1)
                    )
            y, self.zi[idx] = signal.sosfilt(
                self.sos[idx], sd, axis=-1, zi=self.zi[idx]
            )

        # sosfilt supports axis=-1 by default
        return cast("Real", y)

    def _calculate_level(
        self, y: NDArray[np.float64], mode: Mode
    ) -> NDArray[np.float64]:
        """Calculate the level (RMS or Peak) in dB."""
        if mode == "rms":
            # Use norm for better performance and reduced memory overhead
            # RMS = ||y|| / sqrt(N)
            val_linear = np.linalg.norm(y, axis=-1) / np.sqrt(y.shape[-1])
        elif mode == "peak":
            val_linear = np.max(np.abs(y), axis=-1)
        else:
            msg = "Invalid mode. Use 'rms' or 'peak'."
            raise ValueError(msg)

        eps = np.finfo(float).eps

        # Ensure val_linear is at least eps to avoid log(0)
        val_linear = np.maximum(val_linear, eps)

        if self.dbfs:
            # dBFS: 0 dB is RMS = 1.0 or Peak = 1.0
            return np.asarray(20 * np.log10(val_linear), dtype=np.float64)

        # Physical SPL: apply sensitivity and use 20uPa reference
        pressure_pa = val_linear * self.calibration_factor
        return np.asarray(
            20 * np.log10(np.maximum(pressure_pa, eps) / _P0), dtype=np.float64
        )


def _decimate_and_filter(
    x: NDArray[np.float64], sos: NDArray[np.float64], factor: int
) -> NDArray[np.float64]:
    """One band of a stateless bank: decimate by ``factor``, then filter.

    The forward, stateless path of :meth:`OctaveFilterBank.filter`, kept at
    module level so that the time-invariance test of
    :func:`phonometry.filters.verify_time_invariance` runs its sweep through
    the very same two calls the bank makes, the polyphase anti-aliasing
    filter of :func:`_multirate_lowpass` included, without touching the
    carried state of a stateful bank.

    :param x: The input, samples on the last axis.
    :param sos: The band's second-order sections, designed at ``fs / factor``.
    :param factor: The band's decimation factor (1 filters at full rate).
    :return: The band output at the decimated rate.
    """
    return cast("Real", signal.sosfilt(sos, _decimate(x, factor), axis=-1))


def _decimate(x: NDArray[np.float64], factor: int) -> NDArray[np.float64]:
    """Decimate *x* by *factor* through :func:`_multirate_lowpass`.

    :param x: The input, samples on the last axis.
    :param factor: The decimation factor; 1 returns *x* untouched.
    :return: The decimated signal.
    """
    if factor == 1:
        return x
    return cast(
        "Real",
        signal.resample_poly(x, 1, factor, axis=-1, window=_multirate_lowpass(factor)),
    )


class _CachedBank(OctaveFilterBank):
    """A bank :func:`octave_filter` designs once and reuses.

    Designed once, it would warn once: the call that asks for limits the rate
    cannot hold names the bands left out itself, at every call.
    """

    _names_left_out = False


@lru_cache(maxsize=32)
def _cached_filter_bank(
    fs: float,
    fraction: float | np.integer[Any],
    order: int,
    limits: tuple[float, ...] | None,
    design: FilterDesign,
    calibration: LevelCalibration,
) -> OctaveFilterBank:
    """Design (or reuse) a stateless filter bank for octave_filter()."""
    return _CachedBank(
        fs=fs,
        fraction=fraction,
        order=order,
        limits=list(limits) if limits is not None else None,
        design=design,
        calibration=calibration,
    )


def octave_filter(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    fraction: float | np.integer[Any] = 1,
    order: int | np.integer[Any] = 6,
    limits: RealValues | None = None,
    *,
    sigbands: bool = False,
    detrend: bool = True,
    mode: Mode = "rms",
    nominal: bool = False,
    design: FilterDesign = _DEFAULT_DESIGN,
    calibration: LevelCalibration = _DEFAULT_CALIBRATION,
    response_plot: ResponsePlot = _DEFAULT_RESPONSE_PLOT,
) -> OctaveFilterResult:
    """Filter a signal with octave or fractional octave filter bank.

    This method uses a filter bank with Second-Order Sections (SOS) coefficients.
    To obtain the correct coefficients, automatic subsampling is applied to the
    signal in each filtered band.

    Multichannel support: If x is 2D (channels, samples), each channel is filtered.

    :param x: Input signal (1D array or 2D array [channels, samples]), or a
        :class:`phonometry.io.Signal` read from a measurement file.
    :param fs: Sample rate in Hz. Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param fraction: Bandwidth 'b'. Examples: 1/3-octave b=3, 1-octave b=1, 2/3-octave b=1.5. Default: 1.
    :param order: Order of the filter. Default: 6.
    :param limits: Minimum and maximum limit frequencies [f_min, f_max], a
        sequence or an array of the two. Default [12, 20000], trimmed to the
        bands ``fs`` holds: at 44.1 kHz the third octaves stop at 16 kHz.
    :param sigbands: If True, also return the signal in the time domain divided into bands.
    :param detrend: If True, remove DC offset before filtering. Default: True.
    :param mode: 'rms' or 'peak'. Default: 'rms'.
    :param nominal: If True, return IEC 61260-1 nominal frequency labels (List[str]) instead of exact floats.
    :param design: How the band filters are designed: family, ripple, stopband
        attenuation and multirate decimation (:class:`FilterDesign`). The
        default 'butter' family is the only one that meets the class 1 mask of
        IEC 61260-1 Table 1 with the default parameters; for ``cheby2`` scipy
        pins the deep-stopband floor at exactly ``attenuation``, so it must be
        >= 70 dB to clear the class 1 limit (matches
        :class:`OctaveFilterBank`, which also says how the decimated banks
        grade on the summation of outputs).
    :param calibration: How band energy becomes a level: calibration factor
        and dBFS switch (:class:`LevelCalibration`). This is the explicit
        knob: when its ``factor`` is left at 1.0, a calibrated
        :class:`~phonometry.io.Signal` supplies its own and the band levels
        come out in dB SPL; when it carries a factor, the object's is not
        applied on top (that would square it). ``dbfs=True`` ignores both
        the object and the factor, being referenced to digital full scale.
    :param response_plot: Whether to show or save the filter response plot
        (:class:`ResponsePlot`). Plotting bypasses the design cache.
    :return: An :class:`OctaveFilterResult` carrying the band ``levels``,
        their ``frequencies`` and, when ``sigbands`` asked for them, the
        per-band ``bands``. With *nominal=True* the frequencies are
        IEC 61260-1 labels instead of floats.
    :raises TypeError: if ``fraction`` or ``fs`` is not a single number,
        ``order`` is a flag, a text or an array where a count goes,
        ``limits`` is not a pair of numbers, or ``mode`` is not a text.
    :raises ValueError: for a bare array with no ``fs``, a sample rate or a
        bandwidth that is not positive, an ``order`` that is not a whole
        number from 1, frequency limits or a design the bank cannot be built
        with, or a sample rate that holds no band of the span, the default one
        or ``limits``: the upper edge of the lowest band above fs/2.
    :warns FilterBankWarning: when ``limits`` asks for a band whose upper
        edge lies above fs/2, naming the bands left out, at every call; the
        default span is trimmed without one.
    """
    # Every advisory waits for the result: a refusal reached after one is
    # still what the caller meets under -W error.
    with advisories_held():
        require_choice(mode, "mode", ("rms", "peak"))
        fs = resolve_fs(x, fs)
        # Both branches see the same already-checked pair: without this, a
        # malformed limits argument died in the cache key's float() coercion on
        # one branch and in the constructor's len() on the other, with two
        # different stdlib messages and neither naming 'limits'.
        limits = _resolve_limits(limits)
        # Checked before the cache is asked: True is equal to 1 as a key, so a
        # bank designed for order=1 would answer order=True without the
        # constructor's refusal ever running.
        order = require_count(order, "order")
        if response_plot.show or response_plot.file:
            # Plotting has side effects: bypass the cache.
            filter_bank = OctaveFilterBank(
                fs=fs,
                fraction=fraction,
                order=order,
                limits=limits,
                design=design,
                calibration=calibration,
                response_plot=response_plot,
            )
        else:
            # The bank is immutable in non-stateful mode: reuse the design.
            # Pass limits through (tuple for hashability); the bank constructor
            # still owns the value checks and the default when None. The option
            # bundles are frozen dataclasses, so they are hashable and compare
            # by value: equal options hit the same cache entry.
            limits_key = tuple(limits) if limits is not None else None
            filter_bank = _cached_filter_bank(
                fs, fraction, order, limits_key, design, calibration
            )
            if limits is not None:
                # The cached design said nothing: name what these limits lose here,
                # at every call, and at the caller's line.
                _genfreqs(limits, filter_bank.fraction, filter_bank.fs, warn=True)

        return filter_bank.filter(
            x, sigbands=sigbands, mode=mode, detrend=detrend, nominal=nominal
        )
