#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Predicted source-level spectrum of shipping traffic (semi-empirical models).

When no measured spectrum is available, the underwater radiated-noise source
level of a ship can be *estimated* from readily available traffic parameters
(vessel class, speed, length) with published semi-empirical models. This module
implements three, selectable through ``model``:

* ``"jomopans-echo"``: the JOMOPANS-ECHO reference spectrum (MacGillivray &
  de Jong 2021), per **vessel class** with class reference speeds; validated
  against 1862 source-level measurements (ECHO programme), σ ≈ 6 dB. Default.
* ``"randi"``: the RANDI 3.1 semi-empirical model, an "average ship" baseline
  spectrum scaled by speed and length.
* ``"wales-heitmeyer"``: the Wales & Heitmeyer (2002) ensemble merchant-ship
  spectrum (no speed/length dependence), fitted from 30 Hz to 1200 Hz.

All three return an equivalent-monopole source spectral-density level (dB re
1 µPa²/Hz at 1 m, source depth 6 m) and the decidecade-band source level
(dB re 1 µPa m). The predicted spectrum can be used as the ``shipping`` input of
:func:`phonometry.underwater.sources.ambient_noise.ocean_ambient_noise` or placed at range
with :func:`phonometry.underwater.propagation.propagation_loss`.

Source (clean-room, implemented from the equations, validated against the
authors' own Excel reference implementation, File S1): MacGillivray, A.;
de Jong, C. (2021), "A Reference Spectrum Model for Estimating Source Levels of
Marine Shipping Based on Automated Identification System Data", J. Mar. Sci.
Eng. 9(4), 369, https://doi.org/10.3390/jmse9040369 (CC-BY), which also
reproduces RANDI 3.1 [Breeding et al.] and Wales & Heitmeyer (2002). The range
of the latter is the one its own paper states: Wales, S. C.; Heitmeyer, R. M.
(2002), "An ensemble source spectra model for merchant ship-radiated noise",
J. Acoust. Soc. Am. 111(3), printed p. 1211.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Literal, get_args

import numpy as np

from ..._internal.fit_range import FitRange
from ..._internal.frozen import OwnsArrays
from ..._internal.validation import (
    require_choice,
    require_positive,
    require_positive_array,
    require_ranks,
    require_same_length,
)
from ..._internal.warnings import PhonometryWarning, warn_caller

if TYPE_CHECKING:
    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import NumericArrayLike

__all__ = [
    "VESSEL_CLASSES",
    "ShipTrafficNoiseWarning",
    "ShipTrafficSpectrum",
    "ship_source_spectrum",
]

#: Reference length ``l0`` = 300 ft, expressed in metres.
_L_REF_M = 300.0 / 3.28084

_MODELS: tuple[ShipModel, ...] = ("jomopans-echo", "randi", "wales-heitmeyer")

#: Upper frequency bound, in Hz, of the cargo low-frequency hump in the
#: JOMOPANS-ECHO reference spectrum: below it, cargo vessel classes switch to
#: the hump parameter set (K=208, J=2, D_lo, f1=600/V_C).
_CARGO_HUMP_MAX_HZ = 100.0

#: Crossover frequency, in Hz, between the two branches of the RANDI 3.1
#: average-ship baseline spectrum: the two-term log10 formula below it, the
#: 173.2 - 18*log10(f) line at and above it.
_RANDI_BASELINE_SPLIT_HZ = 500.0

#: Upper edge, in Hz, of the flat region of the RANDI 3.1 frequency-dependent
#: length-scaling factor d_f, which holds the constant value 8.1 up to this
#: frequency (the sloped branch 22.3 - 9.77*log10(f) also evaluates to 8.1
#: here, keeping the piecewise factor continuous).
_RANDI_DF_PLATEAU_MAX_HZ = 28.4

#: Frequency, in Hz, above which the RANDI 3.1 length-scaling factor d_f is
#: zero; the point where its sloped branch 22.3 - 9.77*log10(f) reaches 0, so
#: the factor again stays continuous.
_RANDI_DF_CUTOFF_HZ = 191.6

#: The band Wales & Heitmeyer (2002) fitted their formula over, 54 measured
#: ship spectra from 30 Hz to 1200 Hz (printed p. 1211).
_WALES_HEITMEYER_RANGE = FitRange("a frequency of", 30.0, 1200.0, "Hz")

#: JOMOPANS-ECHO per-class parameters: ``class -> (V_C [kt], cargo, D_lo, D_hi)``
#: (Table 1 and sheet *Parameters* of File S1). ``D_lo`` is the damping of the
#: cargo low-frequency hump; ``D_hi`` the damping of the main spectrum.
_VESSEL_CLASSES: dict[str, tuple[float, bool, float, float]] = {
    "bulker": (13.9, True, 0.8, 3.0),
    "containership": (18.0, True, 0.8, 3.0),
    "cruise": (17.1, False, 1.0, 4.0),
    "dredger": (9.5, False, 1.0, 3.0),
    "fishing": (6.4, False, 1.0, 3.0),
    "government/research": (8.0, False, 1.0, 3.0),
    "naval": (11.1, False, 1.0, 3.0),
    "other": (7.4, False, 1.0, 3.0),
    "passenger": (9.7, False, 1.0, 3.0),
    "recreational": (10.6, False, 1.0, 3.0),
    "tanker": (12.4, True, 1.0, 3.0),
    "tug": (3.7, False, 1.0, 3.0),
    "vehicle carrier": (15.8, True, 1.0, 3.0),
}

#: A JOMOPANS-ECHO vessel class, as Table 1 of the source names it.
VesselClass = Literal[
    "bulker",
    "containership",
    "cruise",
    "dredger",
    "fishing",
    "government/research",
    "naval",
    "other",
    "passenger",
    "recreational",
    "tanker",
    "tug",
    "vehicle carrier",
]

#: A source model of a ship's underwater sound: JOMOPANS-ECHO, RANDI or
#: Wales and Heitmeyer.
ShipModel = Literal["jomopans-echo", "randi", "wales-heitmeyer"]

#: Available JOMOPANS-ECHO vessel classes (for discovery and validation).
VESSEL_CLASSES: tuple[VesselClass, ...] = get_args(VesselClass)


class ShipTrafficNoiseWarning(PhonometryWarning):
    """A ship source spectrum asked for outside the band its model was fitted over.

    Emitted by :func:`ship_source_spectrum` for the ``"wales-heitmeyer"``
    model below 30 Hz or above 1200 Hz.
    """


def _default_bands(model: ShipModel) -> NDArray[np.float64]:
    """Decidecade band centres the model answers for, in Hz.

    10 Hz to 31.5 kHz (indices -20 to 15), and for Wales & Heitmeyer the 16 of
    them inside the band of their fit, 31.6 Hz to 1 kHz (indices -15 to 0).
    """
    first, last = (-15, 0) if model == "wales-heitmeyer" else (-20, 15)
    i = np.arange(first, last + 1, dtype=np.float64)
    return np.asarray(10.0 ** (i / 10.0) * 1000.0, dtype=np.float64)


def _clean_frequencies(
    frequencies: NumericArrayLike | None, model: ShipModel
) -> NDArray[np.float64]:
    if frequencies is None:
        return _default_bands(model)
    return require_positive_array(frequencies, "frequencies")


def _jomopans_echo(
    f: NDArray[np.float64], vessel_class: object, speed_kt: float, length_m: float
) -> NDArray[np.float64]:
    key = require_choice(vessel_class, "vessel_class", VESSEL_CLASSES)
    v_c, cargo, d_lo, d_hi = _VESSEL_CLASSES[key]
    v = require_positive(speed_kt, "speed_kt")
    length = require_positive(length_m, "length_m")
    hump = cargo & (f < _CARGO_HUMP_MAX_HZ)
    k = np.where(hump, 208.0, 191.0)
    j = np.where(hump, 2.0, 0.0)
    d = np.where(hump, d_lo, d_hi)
    f1 = np.where(hump, 600.0, 480.0) / v_c
    psd = (
        k
        - 10.0 * (j + 2.0) * np.log10(f1)
        + 5.0 * j * np.log10(f)
        - 10.0 * np.log10((1.0 - (f / f1) ** (0.5 * (j + 2.0))) ** 2 + d**2)
        + 60.0 * np.log10(v / v_c)
        + 20.0 * np.log10(length / _L_REF_M)
    )
    return np.asarray(psd, dtype=np.float64)


def _randi(
    f: NDArray[np.float64], speed_kt: float, length_m: float
) -> NDArray[np.float64]:
    v = require_positive(speed_kt, "speed_kt")
    length_ft = require_positive(length_m, "length_m") * 3.28084
    lf = -10.0 * np.log10(
        10.0 ** (-1.06 * np.log10(f) - 14.34) + 10.0 ** (3.32 * np.log10(f) - 21.425)
    )
    base = np.where(f < _RANDI_BASELINE_SPLIT_HZ, lf, 173.2 - 18.0 * np.log10(f))
    d_l = length_ft**1.15 / 3643.0
    d_f = np.where(
        f <= _RANDI_DF_PLATEAU_MAX_HZ,
        8.1,
        np.where(f <= _RANDI_DF_CUTOFF_HZ, 22.3 - 9.77 * np.log10(f), 0.0),
    )
    psd = (
        base
        + 60.0 * np.log10(v / 12.0)
        + 20.0 * np.log10(length_ft / 300.0)
        + d_f * d_l
        + 3.0
    )
    return np.asarray(psd, dtype=np.float64)


def _wales_heitmeyer(f: NDArray[np.float64]) -> NDArray[np.float64]:
    psd = (
        230.0
        - 10.0 * np.log10(f**3.594)
        + 10.0 * np.log10((1.0 + (f / 340.0) ** 2) ** 0.917)
    )
    return np.asarray(psd, dtype=np.float64)


@dataclass(frozen=True)
class ShipTrafficSpectrum(OwnsArrays):
    r"""Predicted ship source-level spectrum.

    :ivar frequencies: Frequencies, in Hz.
    :ivar source_psd: Source pressure spectral-density level, in dB re 1 µPa²/Hz
        at 1 m (equivalent monopole).
    :ivar band_level: Decidecade-band source level, in dB re 1 µPa m
        (``source_psd`` plus :math:`10 \log_{10}(0.231 f)`).
    :ivar model: The model used. One of ``"jomopans-echo"``, ``"randi"`` or
        ``"wales-heitmeyer"``.
    :ivar vessel_class: The vessel class (JOMOPANS-ECHO only; else ``None``). One of
        ``"bulker"``, ``"containership"``, ``"cruise"``, ``"dredger"``, ``"fishing"``,
        ``"government/research"``, ``"naval"``, ``"other"``, ``"passenger"``,
        ``"recreational"``, ``"tanker"``, ``"tug"`` or ``"vehicle carrier"``.
    :ivar speed_kt: Speed used, in knots (``None`` if the model ignores it).
    :ivar length_m: Length used, in metres (``None`` if the model ignores it).
    """

    frequencies: NDArray[np.float64]
    source_psd: NDArray[np.float64]
    band_level: NDArray[np.float64]
    model: ShipModel
    vessel_class: VesselClass | None
    speed_kt: float | None
    length_m: float | None

    def __post_init__(self) -> None:
        r"""Reject a predicted spectrum whose levels do not match its bands.

        The two level arrays are one prediction in two units, and what
        converts between them is the band's own centre frequency:
        :attr:`band_level` is :attr:`source_psd` plus
        :math:`10 \log_{10}(0.231 f)`, worth about 4 dB in the 10 Hz band and
        about 39 dB in the 31.5 kHz band of the default set. Nothing records
        which band a level was converted at except its position beside
        :attr:`frequencies`, so a level array of another length publishes a
        spectral-density level and a band level that refer to different
        bands, as one spectrum.

        That spectrum is meant to travel: the module offers ``source_psd``
        as the shipping input of
        :func:`~phonometry.underwater.sources.ambient_noise.ocean_ambient_noise`
        and as a source to be placed at range, and either use pairs it with
        a frequency axis taken from the same result.

        :raises ValueError: if a level array disagrees with the frequency axis.
        """
        require_ranks(self, frequencies=1, source_psd=1, band_level=1)
        require_same_length(
            self, "frequencies", "source_psd", "band_level", axis="frequency"
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the predicted source spectral-density level versus frequency.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.underwater import plot_ship_traffic_spectrum

        return plot_ship_traffic_spectrum(
            self, ax=ax, language=check_language(language), **kwargs
        )


def ship_source_spectrum(
    speed_kt: float = 12.0,
    *,
    length_m: float = 100.0,
    vessel_class: VesselClass = "containership",
    model: ShipModel = "jomopans-echo",
    frequencies: NumericArrayLike | None = None,
) -> ShipTrafficSpectrum:
    """Predicted underwater source-level spectrum of a ship.

    :param speed_kt: Vessel speed, in knots (used by ``"jomopans-echo"`` and
        ``"randi"``; ignored by ``"wales-heitmeyer"``).
    :param length_m: Vessel length, in metres (used by ``"jomopans-echo"`` and
        ``"randi"``; ignored by ``"wales-heitmeyer"``).
    :param vessel_class: JOMOPANS-ECHO vessel class (see :data:`VESSEL_CLASSES`);
        used only by ``"jomopans-echo"``. One of ``"bulker"``, ``"containership"``,
        ``"cruise"``, ``"dredger"``, ``"fishing"``, ``"government/research"``,
        ``"naval"``, ``"other"``, ``"passenger"``, ``"recreational"``, ``"tanker"``,
        ``"tug"`` or ``"vehicle carrier"``.
    :param model: ``"jomopans-echo"`` (default), ``"randi"`` or
        ``"wales-heitmeyer"``.
    :param frequencies: Frequencies, in Hz; defaults to the decidecade bands
        10 Hz-31.5 kHz of the JOMOPANS-ECHO validation range, and for
        ``"wales-heitmeyer"`` to the 16 of them from 31.6 Hz to 1 kHz, the
        ones inside the 30 Hz to 1200 Hz that model was fitted over.
    :return: A :class:`ShipTrafficSpectrum`.
    :raises ValueError: If ``model``/``vessel_class`` is unknown or an input is
        invalid.
    :raises TypeError: if ``length_m`` or ``speed_kt`` is not a single number, or
        ``frequencies`` holds a text or a value that is not a real number, or ``model``
        or ``vessel_class`` is not a text.
    :warns ShipTrafficNoiseWarning: if ``"wales-heitmeyer"`` is asked for a
        frequency outside 30 Hz to 1200 Hz. Its formula is a power law that
        keeps rising as the frequency falls: at 10 Hz it gives 194.1 dB
        re 1 µPa²/Hz, where ``"randi"`` gives 159.5 dB at 12 kn and 100 m.
    """
    require_choice(vessel_class, "vessel_class", VESSEL_CLASSES)
    key = require_choice(model, "model", _MODELS)
    f = _clean_frequencies(frequencies, key)
    used_class: VesselClass | None = None
    used_speed: float | None = None
    used_length: float | None = None
    if key == "jomopans-echo":
        psd = _jomopans_echo(f, vessel_class, speed_kt, length_m)
        used_class = vessel_class
        used_speed = float(speed_kt)
        used_length = float(length_m)
    elif key == "randi":
        psd = _randi(f, speed_kt, length_m)
        used_speed = float(speed_kt)
        used_length = float(length_m)
    else:  # "wales-heitmeyer"
        psd = _wales_heitmeyer(f)
    band = psd + 10.0 * np.log10(0.231 * f)
    result = ShipTrafficSpectrum(
        frequencies=f,
        source_psd=psd,
        band_level=np.asarray(band, dtype=np.float64),
        model=key,
        vessel_class=used_class,
        speed_kt=used_speed,
        length_m=used_length,
    )
    left = _WALES_HEITMEYER_RANGE.left_by(f) if key == "wales-heitmeyer" else ""
    if left:
        warn_caller(
            f"The 'wales-heitmeyer' ship spectrum was fitted over {left}: "
            "outside that band its level is an extrapolation, and below it "
            "the formula keeps rising as the frequency falls.",
            ShipTrafficNoiseWarning,
        )
    return result
