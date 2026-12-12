#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""In-situ sound absorption of road surfaces (ISO 13472-1 / ISO 13472-2).

Two complementary standardised in-situ methods are supported here. They target
opposite ends of the absorption scale and are **not** interchangeable:

* **BS ISO 13472-1:2002**: the *extended surface method*. A free-field impulse
  response is measured over the road, the direct (incident) and surface
  (reflected) components are separated in the time domain by the subtraction
  technique and an **Adrienne-type temporal window** (Clause 6.4), transformed
  to frequency, and ratioed. The normal-incidence sound absorption coefficient
  is (Clause 4.1):

  .. math::

     \alpha(f) = 1 - Q_W(f)
     = 1 - \frac{1}{K_\mathrm{r}^{2}}
     \left\lvert \frac{H_\mathrm{r}(f)}{H_\mathrm{i}(f)} \right\rvert^{2}

  with ``Hi``/``Hr`` the incident/reflected transfer functions and ``Kr`` the
  geometrical-spreading factor :math:`K_\mathrm{r} = (d_\mathrm{s} - d_\mathrm{m}) / (d_\mathrm{s} + d_\mathrm{m})` for the
  mandatory geometry :math:`d_\mathrm{s} = 1.25` m (source-to-plane) and
  :math:`d_\mathrm{m} = 0.25` m (mic-to-plane), giving :math:`K_\mathrm{r} = 2/3` (Clause 4.2 /
  Annex C). The complex pressure reflection factor
  :math:`Q_p = (1/K_\mathrm{r})(H_\mathrm{r}/H_\mathrm{i})\, \mathrm{e}^{+j 2 \pi f \Delta\tau}` with
  :math:`\Delta\tau = 2 d_\mathrm{m} / c` (Annex C) is available for theory comparison.
  A highly reflective reference surface removes the electro-acoustic chain
  error and the geometry factor by a ratio (Annex B), and non-normal incidence
  uses :math:`K_{\mathrm{r},\theta}` (Annex F).

* **BS ISO 13472-2:2010**: the *spot method*. This is an **in-situ
  application of the ISO 10534-2 two-microphone impedance tube** for reflective
  surfaces
  (measured ``alpha`` below ~0.15). Part 2 does not restate the
  transfer-function / reflection-factor / absorption mathematics; Clauses 4,
  5.7 and 6.6 defer it to ISO 10534-2. The core computation therefore lives in
  :func:`~phonometry.materials.absorbers.impedance_tube.two_microphone_impedance` and is **not**
  reimplemented here. This module contributes only the Part-2 tube
  geometry/validity helpers (upper usable frequency, microphone-spacing bounds,
  the 250-1600 Hz one-third-octave working range) and the Annex A internal-loss
  system correction
  :math:`\alpha \approx \alpha_{\text{measured}} - \alpha_{\text{system}}`.

Sign / normalisation convention (ISO 13472-1): the forward transform is
NumPy's ``rfft`` with kernel :math:`\mathrm{e}^{-j 2 \pi f t}` (unnormalised); every
quantity here is a ratio of two transforms from the same processing chain, so
the transform normalisation cancels (Clause 6.1). A pure time delay ``tau`` of
the reflected path scales its spectrum by :math:`\mathrm{e}^{-j 2 \pi f \tau}`; the
optional phase restoration multiplies by :math:`\mathrm{e}^{+j 2 \pi f \tau}` to
recover ``Qp`` (Annex C /
Annex G, resolving the Clause 4.1 NOTE shorthand to the frequency-dependent
form).

The window durations of the Adrienne window are **not** fixed by the standard:
Clause 6.4 mandates only a sharp leading edge, a 5 ms flat portion and a
cosine-squared or Blackman-Harris trailing edge, with the shape and lengths
**reported per measurement**. They are therefore configurable here and default
to a short leading edge, a 5 ms flat top and a Blackman-Harris trailing edge
(the Annex E example report); the historical fixed edge timings are **not**
hard-coded as if normative.
"""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass
from typing import TYPE_CHECKING, Any, Literal, overload

import numpy as np
from numpy.typing import NDArray

from ..._internal.frozen import OwnsArrays
from ..._internal.resolve import (
    SignalInput,
    apply_calibration,
    resolve_optional_pair_fs,
    resolve_pair_fs,
)
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    complex_array,
    real_array,
    real_number,
    require_1d_signal,
    require_choice,
    require_count,
    require_equal_shapes,
    require_present,
    require_scalar,
)
from ..._internal.warnings import PhonometryWarning, warn_caller

if TYPE_CHECKING:  # pragma: no cover - typing only
    from matplotlib.axes import Axes

    from ..._i18n import Language
    from ..._internal.types import (
        ComplexScalar,
        ComplexValues,
        NumericArrayLike,
        Real,
        RealScalar,
        RealValues,
    )

LeadingEdge = Literal["blackman-harris", "cosine-squared"]

Complex = NDArray[np.complex128]

#: Mandatory source-to-reference-plane distance ``ds`` (ISO 13472-1, 4.2), m.
DEFAULT_SOURCE_HEIGHT_M = 1.25
#: Mandatory microphone-to-reference-plane distance ``dm`` (ISO 13472-1, 4.2), m.
DEFAULT_MICROPHONE_HEIGHT_M = 0.25
#: Speed of sound of the Annex A worked example (ISO 13472-1), in m/s.
ISO13472_SPEED_OF_SOUND_M_S = 340.0

#: Flat-portion duration mandated by ISO 13472-1 Clause 6.4, in seconds (5 ms).
_ADRIENNE_FLAT = 5.0e-3
#: Default short leading-edge duration (implementation-defined, A1), in seconds.
_ADRIENNE_LEADING = 0.5e-3
#: Default Blackman-Harris trailing-edge duration (A1), in seconds.
_ADRIENNE_TRAILING = 5.0e-3
#: Four-term Blackman-Harris coefficients (ISO 13472-1 Clause 6.4 trailing edge).
_BLACKMAN_HARRIS = (0.35875, 0.48829, 0.14128, 0.01168)
_EDGE_SHAPES = ("blackman-harris", "cosine-squared")

#: One-third-octave working range of ISO 13472-1 (Scope), in hertz.
PART1_FREQUENCY_RANGE_HZ = (250.0, 4000.0)
#: Samples of the shortest response that spans that range: one period of its
#: lowest band at twice its highest, 4 ms at 8 kHz. The lowest usable frequency
#: goes as the inverse of the window (Clause 6.4). The default window of
#: :func:`adrienne_window` holds 84 samples at that rate.
_MIN_RESPONSE_SAMPLES = round(
    2.0 * PART1_FREQUENCY_RANGE_HZ[1] / PART1_FREQUENCY_RANGE_HZ[0]
)
#: One-third-octave working range of ISO 13472-2 (Scope), in hertz.
SPOT_FREQUENCY_RANGE_HZ = (250.0, 1600.0)
#: Narrow-band equivalent range of ISO 13472-2 (Clause 3.1 NOTE), in hertz.
SPOT_NARROW_BAND_RANGE_HZ = (220.0, 1800.0)

#: Nominal one-third-octave midband frequencies spanning both methods, in hertz.
_ONE_THIRD_OCTAVE_CENTERS = (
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
)

#: ISO 13472-2 Clause 5.4.1 upper-frequency factor ``f_u = 0.58 c0 / d``.
_SPOT_FU_FACTOR = 0.58
#: ISO 13472-2 Clause 5.4.2 maximum-spacing factor ``s_max < 0.45 c0 / f_max``.
_SPOT_SMAX_FACTOR = 0.45
#: ISO 13472-2 Clause 5.4.2 minimum-spacing factor ``s_min > 0.05 c0 / f_min``.
_SPOT_SMIN_FACTOR = 0.05

__all__ = [
    "DEFAULT_MICROPHONE_HEIGHT_M",
    "DEFAULT_SOURCE_HEIGHT_M",
    "ISO13472_SPEED_OF_SOUND_M_S",
    "PART1_FREQUENCY_RANGE_HZ",
    "SPOT_FREQUENCY_RANGE_HZ",
    "SPOT_NARROW_BAND_RANGE_HZ",
    "InSituAbsorptionResult",
    "RoadAbsorptionWarning",
    "absorption_reference_corrected",
    "adrienne_window",
    "check_spot_frequency_range",
    "geometric_spreading_factor",
    "geometric_spreading_factor_angle",
    "in_situ_absorption_coefficient",
    "in_situ_absorption_from_reflection",
    "in_situ_absorption_spectrum",
    "in_situ_reflection_factor",
    "max_sampled_area_radius",
    "msa_major_axis",
    "one_third_octave_absorption",
    "OneThirdOctaveAbsorption",
    "power_reflection_coefficient",
    "reflected_path_delay",
    "spot_internal_loss_correction",
    "spot_microphone_spacing_bounds",
    "spot_tube_upper_frequency",
]


class RoadAbsorptionWarning(PhonometryWarning):
    """Advisory for out-of-range in-situ road-absorption frequencies."""


# --------------------------------------------------------------------------- #
# Geometry (ISO 13472-1 Clause 4.1 / Annex C / Annex F)
# --------------------------------------------------------------------------- #
#: Rejection messages the entry points of this module share.
_FS_POSITIVE = "'fs' must be positive."
_SPEED_POSITIVE = "'speed_of_sound' must be positive."


def geometric_spreading_factor(
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
) -> float:
    r"""Geometrical-spreading factor ``Kr`` (ISO 13472-1:2002, Clause 4.1).

    :math:`K_\mathrm{r} = (d_\mathrm{s} - d_\mathrm{m}) / (d_\mathrm{s} + d_\mathrm{m})`. It corrects the reflected path
    for the extra spherical spreading over the image-source distance
    :math:`d_\mathrm{s} + d_\mathrm{m}` relative to the direct distance :math:`d_\mathrm{s} - d_\mathrm{m}`
    (Annex C). The mandatory geometry :math:`d_\mathrm{s} = 1.25` m,
    :math:`d_\mathrm{m} = 0.25` m gives :math:`K_\mathrm{r} = 2/3` (Clause 4.2).

    :param source_height_m: Source-to-reference-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-reference-plane distance ``dm``, in metres.
    :return: Geometrical-spreading factor ``Kr`` (dimensionless,
        :math:`0 < K_\mathrm{r} < 1`).
    :raises ValueError: If ``ds`` or ``dm`` is not positive or
        :math:`d_\mathrm{s} \le d_\mathrm{m}`.
    :raises TypeError: if ``microphone_height_m`` or ``source_height_m`` is not a single
        number.
    """
    _check_geometry(source_height_m, microphone_height_m)
    return float(
        (source_height_m - microphone_height_m)
        / (source_height_m + microphone_height_m)
    )


def geometric_spreading_factor_angle(
    incidence_angle_rad: float,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
) -> float:
    r"""Oblique geometrical-spreading factor (ISO 13472-1, Annex F).

    :math:`K_{\mathrm{r},\theta}^2 = 1 - \cos^2(\theta) (1 - K_\mathrm{r}^2)` with ``Kr`` the
    normal-incidence factor of :func:`geometric_spreading_factor`. At
    :math:`\theta = 0` the
    cosine is unity and ``Kr,theta`` collapses to ``Kr`` (Clause 4.1).

    :param incidence_angle_rad: Incidence angle ``theta``, in **radians**.
    :param source_height_m: Source-to-reference-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-reference-plane distance ``dm``, in metres.
    :return: Oblique factor ``Kr,theta`` (positive root, dimensionless).
    :raises TypeError: if ``incidence_angle_rad`` is not a single number.
    """
    require_scalar(incidence_angle_rad, "incidence_angle_rad")
    kr = geometric_spreading_factor(
        source_height_m=source_height_m, microphone_height_m=microphone_height_m
    )
    cos_sq = float(np.cos(incidence_angle_rad)) ** 2
    return float(np.sqrt(1.0 - cos_sq * (1.0 - kr**2)))


def reflected_path_delay(
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    *,
    speed_of_sound: float = ISO13472_SPEED_OF_SOUND_M_S,
) -> float:
    r"""Reflected-path arrival delay ``dtau`` (ISO 13472-1:2002, Annex C).

    :math:`\Delta\tau = 2 d_\mathrm{m} / c` is the time difference between the direct
    and the surface-reflected impulses for the normal-incidence geometry; it
    is the delay undone by the phase-restoration term of
    :func:`in_situ_reflection_factor`.

    :param microphone_height_m: Microphone-to-reference-plane distance ``dm``, in metres.
    :param speed_of_sound: Speed of sound ``c``, in metres per second.
    :return: Delay ``dtau``, in seconds.
    :raises ValueError: If ``dm`` or ``c`` is not positive.
    :raises TypeError: if ``microphone_height_m`` or ``speed_of_sound`` is not a single
        number.
    """
    require_scalar(microphone_height_m, "microphone_height_m")
    require_scalar(speed_of_sound, "speed_of_sound")
    if microphone_height_m <= 0.0:
        msg = "'microphone_height_m' must be positive."
        raise ValueError(msg)
    if speed_of_sound <= 0.0:
        raise ValueError(_SPEED_POSITIVE)
    return float(2.0 * microphone_height_m / speed_of_sound)


# --------------------------------------------------------------------------- #
# Adrienne temporal window (ISO 13472-1 Clause 6.4)
# --------------------------------------------------------------------------- #
def _blackman_harris_full(length: int) -> NDArray[np.float64]:
    """Symmetric four-term Blackman-Harris window of ``length`` samples."""
    a0, a1, a2, a3 = _BLACKMAN_HARRIS
    k = np.arange(length, dtype=np.float64)
    x = 2.0 * np.pi * k / (length - 1)
    return np.asarray(
        a0 - a1 * np.cos(x) + a2 * np.cos(2.0 * x) - a3 * np.cos(3.0 * x),
        dtype=np.float64,
    )


def _edge(n_samples: int, shape: str, *, rising: bool) -> NDArray[np.float64]:
    """Monotonic half-window taper of ``n_samples`` samples in ``[0, 1]``."""
    if n_samples <= 0:
        return np.empty(0, dtype=np.float64)
    if shape == "blackman-harris":
        full = _blackman_harris_full(2 * n_samples)
        half = np.asarray(
            full[:n_samples] if rising else full[n_samples:], dtype=np.float64
        )
        # The symmetric window peaks (== 1) between samples ``n_samples-1`` and
        # ``n_samples``, so the half taper stops just short of 1 at its inner
        # end. Rescale so the junction with the flat top is exactly 1, keeping
        # the taper length unchanged and the flat-to-edge transition continuous.
        inner = half[-1] if rising else half[0]
        return np.asarray(half / inner, dtype=np.float64)
    # Cosine-squared (Hann) half-taper: sin^2 rising, cos^2 falling.
    k = np.arange(1, n_samples + 1, dtype=np.float64)
    arg = 0.5 * np.pi * k / n_samples
    taper = np.sin(arg) ** 2 if rising else np.cos(arg) ** 2
    return np.asarray(taper, dtype=np.float64)


def adrienne_window(
    fs: float,
    *,
    flat_duration_s: float = _ADRIENNE_FLAT,
    leading_duration_s: float = _ADRIENNE_LEADING,
    trailing_duration_s: float = _ADRIENNE_TRAILING,
    leading_edge: LeadingEdge = "blackman-harris",
    trailing_edge: LeadingEdge = "blackman-harris",
) -> Real:
    """Adrienne-type temporal window (ISO 13472-1:2002, Clause 6.4).

    Clause 6.4 mandates a **sharp leading edge**, a **5 ms flat portion** and a
    **cosine-squared or Blackman-Harris trailing edge** so as to suppress
    frequency-domain oscillations (Figure 4); the shape and the durations are
    *reported per measurement* rather than fixed by the standard. All three
    durations are therefore configurable. The window is the concatenation of a
    rising leading half-taper, a unit-valued flat portion and a falling trailing
    half-taper::

        w = [ rising_edge (0 -> 1) | flat (== 1) | trailing_edge (1 -> 0) ]

    The defaults (short 0.5 ms leading edge, 5 ms flat top, 5 ms Blackman-Harris
    trailing edge) follow the Annex E example report; they are **not** a
    normative fixed set of timings. The lower usable frequency scales as
    ``~ 1 / T_window`` (Clause 6.4), so report the durations used.

    :param fs: Sampling frequency, in hertz (ISO 13472-1 Clause 6.2 requires
        ``fs > 40 kHz`` in practice).
    :param flat_duration_s: Flat-portion duration, in seconds (default 5 ms).
    :param leading_duration_s: Leading-edge (rise) duration, in seconds; 0
        gives a sharp step onset.
    :param trailing_duration_s: Trailing-edge (fall) duration, in seconds.
    :param leading_edge: Leading-edge shape, ``"blackman-harris"`` or
        ``"cosine-squared"``.
    :param trailing_edge: Trailing-edge shape, ``"blackman-harris"`` or
        ``"cosine-squared"``.
    :return: The time-domain window, one sample per ``1 / fs`` (length
        ``round((leading + flat + trailing) * fs)`` samples).
    :raises ValueError: If ``fs`` is not positive, a duration is
        negative, the flat duration is not positive, or an edge shape is
        unknown.
    :raises TypeError: if ``flat_duration_s``, ``fs``, ``leading_duration_s`` or
        ``trailing_duration_s`` is not a single number, or ``leading_edge`` or
        ``trailing_edge`` is not a text.
    """
    require_choice(leading_edge, "leading_edge", ("blackman-harris", "cosine-squared"))
    require_choice(
        trailing_edge, "trailing_edge", ("blackman-harris", "cosine-squared")
    )
    require_scalar(flat_duration_s, "flat_duration_s")
    require_scalar(fs, "fs")
    require_scalar(leading_duration_s, "leading_duration_s")
    require_scalar(trailing_duration_s, "trailing_duration_s")
    if fs <= 0.0:
        raise ValueError(_FS_POSITIVE)
    if flat_duration_s <= 0.0:
        msg = "'flat_duration_s' must be positive."
        raise ValueError(msg)
    if leading_duration_s < 0.0 or trailing_duration_s < 0.0:
        msg = "Edge durations must be non-negative."
        raise ValueError(msg)
    if leading_edge not in _EDGE_SHAPES or trailing_edge not in _EDGE_SHAPES:
        msg = f"Edge shapes must be one of {_EDGE_SHAPES}."
        raise ValueError(msg)
    n_lead = round(leading_duration_s * fs)
    n_flat = round(flat_duration_s * fs)
    n_trail = round(trailing_duration_s * fs)
    if n_flat <= 0:
        msg = "'flat_duration_s' is too short for 'fs'."
        raise ValueError(msg)
    rising = _edge(n_lead, leading_edge, rising=True)
    flat = np.ones(n_flat, dtype=np.float64)
    falling = _edge(n_trail, trailing_edge, rising=False)
    return np.asarray(np.concatenate([rising, flat, falling]), dtype=np.float64)


# --------------------------------------------------------------------------- #
# Reflection factor and absorption (ISO 13472-1 Clause 4.1 / Annex C)
# --------------------------------------------------------------------------- #
def _responses(record: SignalInput, name: str) -> Real:
    """The impulse responses of *record*, time along the last axis.

    A stack is read row by row, ``(responses, samples)``. One laid out by
    columns would be read as thousands of responses of two samples each, and
    answered with as many spectra of nothing, so it is refused: more responses
    than samples, each too short to span the range of the method. A survey of
    many spots, each a whole window long, is read however many they are.
    """
    ir = apply_calibration(record, np.atleast_1d(real_array(record, name)))
    if ir.size == 0:
        msg = "Impulse responses must be non-empty."
        raise ValueError(msg)
    n_samples = ir.shape[-1]
    n_responses = ir.size // n_samples
    if n_samples < min(n_responses, _MIN_RESPONSE_SAMPLES):
        msg = (
            f"'{name}' must run along time on its last axis, one response per "
            f"row; got shape {ir.shape}, which is {n_responses} responses of "
            f"{n_samples} samples. Transpose it."
        )
        raise ValueError(msg)
    return ir


def _transfer_functions(
    incident_ir: SignalInput,
    reflected_ir: SignalInput,
    n: int | np.integer[Any] | None,
) -> tuple[Complex, Complex, int]:
    """Real FFTs of the (windowed) incident and reflected impulse responses.

    Returns the two spectra together with the time-domain FFT length actually
    used, so callers needing ``rfftfreq`` do not have to reconstruct it from the
    bin count (which is ambiguous for odd lengths).
    """
    hi_t = _responses(incident_ir, "incident_ir")
    hr_t = _responses(reflected_ir, "reflected_ir")
    stacks = (hi_t.shape[:-1], hr_t.shape[:-1])
    try:
        np.broadcast_shapes(*stacks)
    except ValueError:
        msg = (
            "'incident_ir' and 'reflected_ir' must pair response by response; "
            f"got shapes {hi_t.shape} and {hr_t.shape}."
        )
        raise ValueError(msg) from None
    # The samples of one response, not of the whole stack.
    length = (
        max(hi_t.shape[-1], hr_t.shape[-1])
        if n is None
        else require_count(n, "n", at_least=None)
    )
    if length <= 0:
        msg = "'n' must be positive."
        raise ValueError(msg)
    hi = np.fft.rfft(hi_t, n=length)
    hr = np.fft.rfft(hr_t, n=length)
    return (
        np.asarray(hi, dtype=np.complex128),
        np.asarray(hr, dtype=np.complex128),
        length,
    )


def in_situ_reflection_factor(
    incident_ir: SignalInput,
    reflected_ir: SignalInput,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    incidence_angle_rad: float = 0.0,
    fs: float | None = None,
    delay: float | None = None,
    n: int | np.integer[Any] | None = None,
) -> Complex:
    r"""Complex pressure reflection factor ``r(f)`` (ISO 13472-1, Clause 4.1).

    :math:`r(f) = (1 / K_\mathrm{r}) H_\mathrm{r}(f) / H_\mathrm{i}(f)` from the windowed reflected and
    incident
    impulse responses, with ``Hr``/``Hi`` their real FFTs and ``Kr`` the
    geometrical-spreading factor (or ``Kr,theta`` when ``incidence_angle_rad`` is
    given, Annex F). When both ``fs`` and ``delay`` are supplied the
    reflected-path time offset is undone by
    :math:`\exp(+j 2 \pi f \, \text{delay})`, yielding
    the complex ``Qp`` of the Clause 4.1 NOTE (with ``delay`` set to
    :math:`\Delta\tau = 2 d_\mathrm{m} / c`,
    Annex C; the frequency-dependent form of Annex G).

    :param incident_ir: Windowed incident (direct-path) impulse response
        ``hi(t)``, real, one sample per ``1 / fs``. A stack of them,
        ``(responses, samples)``, gives one spectrum per row, against one
        reflected response or a stack of as many. Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: what is read
        off the pair is the ratio of their transfer functions, so a factor
        the two share divides out.
    :param reflected_ir: Windowed reflected-path impulse response ``hr(t)``,
        real, same sampling as ``incident_ir``. Same treatment as
        ``incident_ir``: its calibration is applied too, which is what makes
        the shared factor cancel rather than skew the ratio.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param incidence_angle_rad: Incidence angle ``theta``, in radians (0 = normal).
    :param fs: Sampling frequency, in hertz; required with ``delay`` for phase
        restoration, and otherwise unused. Either record may be a
        :class:`~phonometry.io.Signal` and supply it; an explicit value that
        disagrees with one raises, and two Signals recorded at different
        rates are refused rather than arbitrated.
    :param delay: Reflected-path delay ``dtau`` to undo, in seconds; ``None``
        returns the raw spectral ratio.
    :param n: FFT length; defaults to the samples of the longer response.
    :return: Complex reflection factor ``r(f)`` at the ``rfft`` frequency bins.
    :raises ValueError: On empty inputs, a stack laid out by columns (more
        responses than samples, and under 32 samples each), stacks that do not
        pair, invalid geometry, or ``delay`` given without ``fs``.
    :raises TypeError: if ``fs`` is not a single number, ``delay`` is not one
        real number, ``n`` is not a whole number, or ``incident_ir`` or
        ``reflected_ir`` holds a text or a value that is not a real number.
    """
    require_scalar(fs, "fs")
    kr = geometric_spreading_factor_angle(
        incidence_angle_rad,
        source_height_m=source_height_m,
        microphone_height_m=microphone_height_m,
    )
    fs = resolve_optional_pair_fs(
        incident_ir, reflected_ir, fs, names=("incident_ir", "reflected_ir")
    )
    hi, hr, length = _transfer_functions(incident_ir, reflected_ir, n)
    r = (hr / hi) / kr
    if delay is not None:
        if fs is None:
            msg = "'fs' is required to apply 'delay'."
            raise ValueError(msg)
        if fs <= 0.0:
            raise ValueError(_FS_POSITIVE)
        # ``length`` is the exact time-domain length used for the FFTs, so
        # ``rfftfreq`` is correct for both even and odd inputs.
        freqs = np.fft.rfftfreq(length, d=1.0 / fs)
        r = r * np.exp(2j * np.pi * freqs * real_number(delay, "delay"))
    return np.asarray(r, dtype=np.complex128)


@overload
def in_situ_absorption_from_reflection[S: ComplexScalar](reflection: S) -> float: ...


@overload
def in_situ_absorption_from_reflection[V: ComplexValues](
    reflection: V,
) -> NDArray[np.float64]: ...


@overload
def in_situ_absorption_from_reflection[A: NumericArrayLike](
    reflection: A,
) -> float | NDArray[np.float64]: ...


def in_situ_absorption_from_reflection(
    reflection: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Absorption coefficient from the reflection factor (ISO 13472-1, 4.1).

    :math:`\alpha = 1 - \lvert r \rvert^2`. With ``r`` already carrying the
    :math:`1 / K_\mathrm{r}` factor
    (see :func:`in_situ_reflection_factor`) this is the **reflection-factor route** to
    ``alpha`` and equals the direct energy route of
    :func:`in_situ_absorption_coefficient`.

    :param reflection: Complex reflection factor ``r``.
    :return: Absorption coefficient ``alpha`` (real). A ``float`` for a number, an array
        for a sequence or an array, a zero-dimensional one included.
    :raises TypeError: if ``reflection`` holds a text or a value that is not a number.
    """
    r = complex_array(reflection, "reflection")
    return as_float_or_array(1.0 - np.abs(r) ** 2, like=(reflection,))


def power_reflection_coefficient(
    incident_ir: SignalInput,
    reflected_ir: SignalInput,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    incidence_angle_rad: float = 0.0,
    n: int | np.integer[Any] | None = None,
) -> Real:
    r"""Sound-power reflection factor ``QW(f)`` (ISO 13472-1, 4.1 / Annex C).

    The **direct energy route**
    :math:`Q_W(f) = (1 / K_\mathrm{r}^2) \lvert H_\mathrm{r}(f) / H_\mathrm{i}(f) \rvert^2`
    (``Kr,theta`` for oblique incidence). It equals
    :math:`\lvert r \rvert^2` from
    :func:`in_situ_reflection_factor` but is formed from magnitudes only, so it is
    independent of any reflected-path time offset.

    :param incident_ir: Windowed incident impulse response ``hi(t)``, real. A
        stack of them, ``(responses, samples)``, gives one spectrum per row,
        against one reflected response or a stack of as many. Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: what is read off the pair is the ratio of
        their transfer functions, so a factor the two share divides out.
    :param reflected_ir: Windowed reflected impulse response ``hr(t)``,
        real. Same treatment as ``incident_ir``; two Signals recorded at
        different rates are refused rather than arbitrated.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param incidence_angle_rad: Incidence angle ``theta``, in radians.
    :param n: FFT length; defaults to the samples of the longer response.
    :return: Sound-power reflection factor ``QW(f)`` (real).
    :raises ValueError: On empty inputs, a stack laid out by columns (more
        responses than samples, and under 32 samples each), stacks that do not
        pair, or invalid geometry.
    :raises TypeError: if ``incident_ir`` or ``reflected_ir`` holds a text or a value
        that is not a real number, or ``n`` is not a whole number.
    """
    kr = geometric_spreading_factor_angle(
        incidence_angle_rad,
        source_height_m=source_height_m,
        microphone_height_m=microphone_height_m,
    )
    hi, hr, _length = _transfer_functions(incident_ir, reflected_ir, n)
    ratio = np.abs(hr) / np.abs(hi)
    return np.asarray((ratio / kr) ** 2, dtype=np.float64)


def in_situ_absorption_coefficient(
    incident_ir: SignalInput,
    reflected_ir: SignalInput,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    incidence_angle_rad: float = 0.0,
    n: int | np.integer[Any] | None = None,
) -> Real:
    r"""Normal-incidence absorption coefficient ``alpha(f)`` (ISO 13472-1, 4.1).

    :math:`\alpha(f) = 1 - Q_W(f)
    = 1 - (1 / K_\mathrm{r}^2) \lvert H_\mathrm{r}(f) / H_\mathrm{i}(f) \rvert^2` (the direct
    energy route via :func:`power_reflection_coefficient`; for oblique incidence
    ``Kr`` is replaced by ``Kr,theta``, Annex F). Non-specularly reflected energy
    is treated as absorbed, so ``alpha`` may be slightly overestimated
    (Clause 4.1).

    :param incident_ir: Windowed incident impulse response ``hi(t)``, real. A
        stack of them, ``(responses, samples)``, gives one spectrum per row,
        against one reflected response or a stack of as many. Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: what is read off the pair is the ratio of
        their transfer functions, so a factor the two share divides out.
    :param reflected_ir: Windowed reflected impulse response ``hr(t)``,
        real. Same treatment as ``incident_ir``; two Signals recorded at
        different rates are refused rather than arbitrated.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param incidence_angle_rad: Incidence angle ``theta``, in radians (0 = normal).
    :param n: FFT length; defaults to the samples of the longer response.
    :return: Absorption coefficient ``alpha(f)`` at the ``rfft`` frequency bins.
    :raises ValueError: On empty inputs, a stack laid out by columns (more
        responses than samples, and under 32 samples each), stacks that do not
        pair, or invalid geometry.
    """
    qw = power_reflection_coefficient(
        incident_ir,
        reflected_ir,
        source_height_m=source_height_m,
        microphone_height_m=microphone_height_m,
        incidence_angle_rad=incidence_angle_rad,
        n=n,
    )
    return np.asarray(1.0 - qw, dtype=np.float64)


@overload
def absorption_reference_corrected[S1: ComplexScalar, S2: ComplexScalar](
    road_reflection: S1,
    reference_reflection: S2,
) -> float: ...


@overload
def absorption_reference_corrected[V: ComplexValues, A2: NumericArrayLike](
    road_reflection: V,
    reference_reflection: A2,
) -> NDArray[np.float64]: ...


@overload
def absorption_reference_corrected[S1: ComplexScalar, V: ComplexValues](
    road_reflection: S1,
    reference_reflection: V,
) -> NDArray[np.float64]: ...


@overload
def absorption_reference_corrected[A1: NumericArrayLike, A2: NumericArrayLike](
    road_reflection: A1,
    reference_reflection: A2,
) -> float | NDArray[np.float64]: ...


def absorption_reference_corrected(
    road_reflection: NumericArrayLike,
    reference_reflection: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Reference-corrected road absorption (ISO 13472-1:2002, Annex B).

    Dividing the road and reference measured pressure reflection factors removes
    both the electro-acoustic chain error ``e(f)`` and, because the geometry is
    identical, the ``Kr`` factor:

    .. math::

       Q_{p,\text{road}}(f)
       = \frac{Q_{p,\text{road,meas}}(f)}{Q_{p,\text{ref,meas}}(f)}

       \alpha_{\text{road}}(f) = 1 - \left\lvert
       \frac{Q_{p,\text{road,meas}}(f)}{Q_{p,\text{ref,meas}}(f)}
       \right\rvert^{2}

    The reference surface is assumed totally reflecting
    (:math:`\lvert Q_{p,\text{ref}} \rvert = 1`, checked in an impedance tube
    to have absorption < 0.05, Annex B).

    :param road_reflection: Measured road pressure reflection factor
        ``Qp,road,meas`` (complex; the ``1 / Kr`` scaling need not be removed as
        it cancels).
    :param reference_reflection: Measured reference pressure reflection factor
        ``Qp,ref,meas`` (complex, same geometry and chain).
    :return: Reference-corrected road absorption coefficient ``alpha_road(f)``. A
        ``float`` when ``road_reflection`` and ``reference_reflection`` are both
        numbers, an array when either is a sequence or an array, a zero-dimensional one
        included.
    :raises TypeError: if ``reference_reflection`` or ``road_reflection`` holds a text
        or a value that is not a number.
    """
    q_road = complex_array(road_reflection, "road_reflection")
    q_ref = complex_array(reference_reflection, "reference_reflection")
    return as_float_or_array(
        1.0 - np.abs(q_road / q_ref) ** 2, like=(road_reflection, reference_reflection)
    )


# --------------------------------------------------------------------------- #
# One-third-octave presentation (ISO 13472-1 Clause 4.1 / ISO 13472-2 6.6)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class OneThirdOctaveAbsorption(OwnsArrays):
    """Narrow-band absorption averaged into one-third-octave bands.

    What :func:`one_third_octave_absorption` returns: the band centres and
    the band absorption, named, where a ``(band_centres, band_absorption)``
    tuple used to be unpacked by position.

    :ivar frequencies: The one-third-octave band centres, in Hz.
    :ivar absorption: The linear average of the narrow-band absorption in each
        band; ``nan`` for a band with no narrow-band sample.
    """

    frequencies: NDArray[np.float64]
    absorption: NDArray[np.float64]

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the band absorption against the band centres.

        :param ax: Existing axes, or ``None`` to create a figure.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to the absorption curve.
        :return: The axes.
        """
        from ..._i18n import check_language
        from ..._plot.materials import plot_one_third_octave_absorption

        check_language(language)
        return plot_one_third_octave_absorption(
            self, ax=ax, language=language, **kwargs
        )


def one_third_octave_absorption(
    absorption: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
    f_min: float = PART1_FREQUENCY_RANGE_HZ[0],
    f_max: float = PART1_FREQUENCY_RANGE_HZ[1],
    clip_negative: bool = True,
) -> OneThirdOctaveAbsorption:
    r"""Aggregate narrow-band absorption into one-third-octave bands.

    Both parts require a **linear average** of the narrow-band absorption over
    each one-third-octave band (ISO 13472-1 Clause 4.1; ISO 13472-2 Clause 6.6),
    keeping negative narrow-band values during the averaging. The band edges are
    the IEC base-two limits :math:`f_\mathrm{c} \cdot 2^{\pm 1/6}`. Negative one-third-octave
    results are set to zero when ``clip_negative`` is true (ISO 13472-2
    Clause 6.6 step 5); Part 1 does not mandate clipping, so pass
    ``clip_negative=False`` to reproduce its raw output.

    :param frequencies: Narrow-band frequencies, in hertz.
    :param absorption: Narrow-band absorption values aligned with ``frequencies``.
    :param f_min: Lowest band centre to report, in hertz (default 250 Hz).
    :param f_max: Highest band centre to report, in hertz (4000 Hz for Part 1;
        pass 1600 Hz for the Part-2 range).
    :param clip_negative: Set negative band results to zero (default ``True``).
    :return: The band centres and the band absorption, as a
        :class:`OneThirdOctaveAbsorption`; a band with no narrow-band samples
        yields ``nan``.
    :raises ValueError: If ``frequencies`` and ``absorption`` differ in shape or
        are empty.
    :raises TypeError: if ``absorption`` or ``frequencies`` holds a text or a value that
        is not a real number, or ``f_max`` or ``f_min`` is not a single number.
    """
    require_scalar(f_max, "f_max")
    require_scalar(f_min, "f_min")
    freq = np.atleast_1d(real_array(frequencies, "frequencies"))
    alpha = np.atleast_1d(real_array(absorption, "absorption"))
    require_equal_shapes(
        "one_third_octave_absorption",
        {"frequencies": freq.shape, "absorption": alpha.shape},
        "frequency",
    )
    if freq.size == 0:
        msg = "'frequencies' and 'absorption' must be non-empty."
        raise ValueError(msg)
    centres = np.array(
        [c for c in _ONE_THIRD_OCTAVE_CENTERS if f_min <= c <= f_max],
        dtype=np.float64,
    )
    lower = centres * 2.0 ** (-1.0 / 6.0)
    upper = centres * 2.0 ** (1.0 / 6.0)
    out = np.full(centres.shape, np.nan, dtype=np.float64)
    for i in range(centres.size):
        mask = (freq >= lower[i]) & (freq < upper[i])
        if np.any(mask):
            out[i] = float(np.mean(alpha[mask]))
    if clip_negative:
        out = np.where(np.isnan(out), out, np.maximum(out, 0.0))
    return OneThirdOctaveAbsorption(
        frequencies=centres, absorption=np.asarray(out, dtype=np.float64)
    )


@dataclass(frozen=True)
class InSituAbsorptionResult(OwnsArrays):
    """An in-situ one-third-octave absorption spectrum (ISO 13472-1).

    :ivar frequencies: One-third-octave band centre frequencies, in hertz.
    :ivar absorption: Sound-absorption coefficient ``alpha`` per band (a band
        with no contributing narrow-band samples is ``nan``).
    :ivar source_height_m: Source height the spectrum was reduced with, in
        metres, retained (with ``microphone_height_m``) so :meth:`plot_geometry`
        can draw the set-up.
    :ivar microphone_height_m: Microphone height, in metres.
    """

    frequencies: Real
    absorption: Real
    _: KW_ONLY
    source_height_m: float
    microphone_height_m: float

    def __post_init__(self) -> None:
        """Refuse a spectrum built without the set-up it was reduced with.

        :raises TypeError: if a height is ``None``.
        """
        require_present(self, "source_height_m", "microphone_height_m")

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the in-situ absorption spectrum ``alpha(f)``.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes` and never calls ``plt.show``.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.materials import plot_in_situ_absorption

        check_language(language)
        return plot_in_situ_absorption(self, ax=ax, language=language, **kwargs)

    def plot_geometry(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Draw the measurement set-up to scale.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.geometry import plot_in_situ_result_geometry

        check_language(language)
        return plot_in_situ_result_geometry(self, ax=ax, language=language, **kwargs)


def in_situ_absorption_spectrum(
    incident_ir: SignalInput,
    reflected_ir: SignalInput,
    fs: float | None = None,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    incidence_angle_rad: float = 0.0,
    n: int | np.integer[Any] | None = None,
    f_min: float = PART1_FREQUENCY_RANGE_HZ[0],
    f_max: float = PART1_FREQUENCY_RANGE_HZ[1],
    clip_negative: bool = True,
) -> InSituAbsorptionResult:
    """In-situ one-third-octave absorption spectrum (ISO 13472-1, Clause 4.1).

    End-to-end convenience: the windowed incident and reflected impulse
    responses give the narrow-band absorption via
    :func:`in_situ_absorption_coefficient`, which is then reduced to
    one-third-octave bands with :func:`one_third_octave_absorption` and wrapped
    in a plottable :class:`InSituAbsorptionResult`.

    :param incident_ir: Windowed incident (direct-path) impulse response
        ``hi``. Accepts a :class:`phonometry.io.Signal`, whose
        calibration is applied to the samples and then cancels: what is read
        off the pair is the ratio of their transfer functions, so a factor
        the two share divides out.
    :param reflected_ir: Windowed reflected-path impulse response ``hr``.
        Same treatment as ``incident_ir``: its calibration is applied too,
        which is what makes the shared factor cancel rather than skew the
        ratio.
    :param fs: Sampling frequency, in hertz. Required when both records are
        bare arrays; either may be a :class:`~phonometry.io.Signal` and
        supply it, and two Signals recorded at different rates are refused
        rather than arbitrated.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param incidence_angle_rad: Incidence angle ``theta``, in radians (0 = normal).
    :param n: FFT length; defaults to the longer of the two impulse responses.
    :param f_min: Lowest band centre to report, in hertz (default 250 Hz).
    :param f_max: Highest band centre to report, in hertz (default 4000 Hz).
    :param clip_negative: Clip negative band results to zero (default ``True``).
    :return: An :class:`InSituAbsorptionResult` with ``.plot()``.
    :raises ValueError: On empty inputs, a record of more than one response,
        invalid geometry, or a non-positive ``fs``.
    :raises TypeError: if ``fs`` is not a single number, or ``incident_ir`` or
        ``reflected_ir`` holds a text or a value that is not a real number.
    """
    require_scalar(fs, "fs")
    fs = resolve_pair_fs(
        incident_ir, reflected_ir, fs, names=("incident_ir", "reflected_ir")
    )
    if fs <= 0.0:
        raise ValueError(_FS_POSITIVE)
    # One spectrum comes of one pair, and the refusal names the record the
    # caller passed, not the spectra it would have become.
    hi_t = apply_calibration(
        incident_ir,
        require_1d_signal(
            np.atleast_1d(real_array(incident_ir, "incident_ir")), "incident_ir"
        ),
    )
    hr_t = apply_calibration(
        reflected_ir,
        require_1d_signal(
            np.atleast_1d(real_array(reflected_ir, "reflected_ir")), "reflected_ir"
        ),
    )
    # Fix the FFT length explicitly so ``rfftfreq`` matches the transform used
    # inside ``in_situ_absorption_coefficient`` for both even and odd inputs.
    length = n if n is not None else max(hi_t.size, hr_t.size)
    alpha = in_situ_absorption_coefficient(
        hi_t,
        hr_t,
        source_height_m=source_height_m,
        microphone_height_m=microphone_height_m,
        incidence_angle_rad=incidence_angle_rad,
        n=length,
    )
    freq = np.fft.rfftfreq(length, d=1.0 / fs)
    bands = one_third_octave_absorption(
        frequencies=freq,
        absorption=alpha,
        f_min=f_min,
        f_max=f_max,
        clip_negative=clip_negative,
    )
    centres, band = bands.frequencies, bands.absorption
    return InSituAbsorptionResult(
        frequencies=centres,
        absorption=band,
        source_height_m=float(source_height_m),
        microphone_height_m=float(microphone_height_m),
    )


# --------------------------------------------------------------------------- #
# Maximum sampled area (ISO 13472-1 Annex A / Annex F)
# --------------------------------------------------------------------------- #
def max_sampled_area_radius(
    window_width: float,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    speed_of_sound: float = ISO13472_SPEED_OF_SOUND_M_S,
) -> float:
    r"""Radius of the maximum sampled area (ISO 13472-1:2002, Annex A).

    For normal incidence the maximum sampled area is a circle of radius (m):

    .. math::

       r = \frac{1}{d_\mathrm{s} + d_\mathrm{m} + c T_\mathrm{w}}
       \sqrt{(d_\mathrm{s} + d_\mathrm{m} + c T_\mathrm{w}/2)(d_\mathrm{s} + c T_\mathrm{w}/2)
       (2 d_\mathrm{m} + c T_\mathrm{w})(c T_\mathrm{w})}

    with ``Tw`` the width of the temporal window isolating the reflected wave.
    The Annex A worked example (:math:`d_\mathrm{s} = 1.25`, :math:`d_\mathrm{m} = 0.25`,
    :math:`c = 340` m/s, and the 5 ms flat window) gives
    :math:`r \approx 1.34` m.

    :param window_width: Temporal-window width ``Tw`` (reflected wave), seconds.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param speed_of_sound: Speed of sound ``c``, in metres per second.
    :return: Maximum-sampled-area radius ``r``, in metres.
    :raises ValueError: On non-positive geometry or window width.
    :raises TypeError: if ``microphone_height_m``, ``source_height_m``,
        ``speed_of_sound`` or ``window_width`` is not a single number.
    """
    require_scalar(speed_of_sound, "speed_of_sound")
    require_scalar(window_width, "window_width")
    _check_geometry(source_height_m, microphone_height_m)
    if window_width <= 0.0:
        msg = "'window_width' must be positive."
        raise ValueError(msg)
    if speed_of_sound <= 0.0:
        raise ValueError(_SPEED_POSITIVE)
    ds, dm, ctw = source_height_m, microphone_height_m, speed_of_sound * window_width
    numerator = np.sqrt(
        (ds + dm + ctw / 2.0) * (ds + ctw / 2.0) * (2.0 * dm + ctw) * ctw
    )
    return float(numerator / (ds + dm + ctw))


def msa_major_axis(
    window_width: float,
    projected_distance: float,
    *,
    source_height_m: float = DEFAULT_SOURCE_HEIGHT_M,
    microphone_height_m: float = DEFAULT_MICROPHONE_HEIGHT_M,
    speed_of_sound: float = ISO13472_SPEED_OF_SOUND_M_S,
) -> float:
    r"""Major axis of the oblique sampled-area ellipsoid (ISO 13472-1,
    Annex F).

    :math:`a = c\,T_\mathrm{w} + \sqrt{(d_\mathrm{s} + d_\mathrm{m})^2 + d_\mathrm{p}^2}` for the ellipsoid of
    revolution with the source and microphone at its foci; ``dp`` is the
    source-to-microphone distance projected on the reference plane.

    :param window_width: Temporal-window width ``Tw``, in seconds.
    :param projected_distance: Projected source-to-mic distance ``dp``, in metres.
    :param source_height_m: Source-to-plane distance ``ds``, in metres.
    :param microphone_height_m: Microphone-to-plane distance ``dm``, in metres.
    :param speed_of_sound: Speed of sound ``c``, in metres per second.
    :return: Major axis ``a``, in metres.
    :raises ValueError: On non-positive window width, speed, or negative ``dp``.
    :raises TypeError: if ``microphone_height_m``, ``projected_distance``,
        ``source_height_m``, ``speed_of_sound`` or ``window_width`` is not a single
        number.
    """
    require_scalar(microphone_height_m, "microphone_height_m")
    require_scalar(projected_distance, "projected_distance")
    require_scalar(source_height_m, "source_height_m")
    require_scalar(speed_of_sound, "speed_of_sound")
    require_scalar(window_width, "window_width")
    if window_width <= 0.0:
        msg = "'window_width' must be positive."
        raise ValueError(msg)
    if speed_of_sound <= 0.0:
        raise ValueError(_SPEED_POSITIVE)
    if projected_distance < 0.0:
        msg = "'projected_distance' must be non-negative."
        raise ValueError(msg)
    if source_height_m <= 0.0 or microphone_height_m <= 0.0:
        msg = "Heights must be positive."
        raise ValueError(msg)
    return float(
        speed_of_sound * window_width
        + np.hypot(source_height_m + microphone_height_m, projected_distance)
    )


# --------------------------------------------------------------------------- #
# ISO 13472-2 spot method: tube geometry / validity helpers.
# The core two-microphone DSP is NOT here: see
# phonometry.materials.absorbers.impedance_tube.two_microphone_impedance (ISO 10534-2, Clause 7).
# --------------------------------------------------------------------------- #
def spot_tube_upper_frequency(
    diameter_m: float, *, speed_of_sound: float = ISO13472_SPEED_OF_SOUND_M_S
) -> float:
    r"""Upper usable frequency of the spot tube (ISO 13472-2:2010, 5.4.1).

    :math:`f_\mathrm{u} = 0.58 c_0 / d` (circular tube), the highest frequency at which
    only plane waves propagate. A 100 mm tube at :math:`c_0 = 340` m/s gives
    :math:`f_\mathrm{u} \approx 1972` Hz, comfortably above the 1800 Hz narrow-band
    top.

    :param diameter_m: Tube diameter ``d``, in metres.
    :param speed_of_sound: Speed of sound ``c0``, in metres per second.
    :return: Upper usable frequency ``f_u``, in hertz.
    :raises ValueError: If ``d`` or ``c0`` is not positive.
    :raises TypeError: if ``diameter_m`` or ``speed_of_sound`` is not a single number.
    """
    require_scalar(diameter_m, "diameter_m")
    require_scalar(speed_of_sound, "speed_of_sound")
    if diameter_m <= 0.0:
        msg = "'diameter_m' must be positive."
        raise ValueError(msg)
    if speed_of_sound <= 0.0:
        raise ValueError(_SPEED_POSITIVE)
    return float(_SPOT_FU_FACTOR * speed_of_sound / diameter_m)


def spot_microphone_spacing_bounds(
    *,
    speed_of_sound: float = ISO13472_SPEED_OF_SOUND_M_S,
    f_min: float = SPOT_NARROW_BAND_RANGE_HZ[0],
    f_max: float = SPOT_NARROW_BAND_RANGE_HZ[1],
) -> tuple[float, float]:
    r"""Microphone-spacing bounds ``(s_min, s_max)`` (ISO 13472-2:2010, 5.4.2).

    :math:`s_{\mathrm{max}} < 0.45 c_0 / f_{\mathrm{max}}` avoids spacing
    approaching half a wavelength at
    the top frequency, and :math:`s_{\mathrm{min}} > 0.05 c_0 / f_{\mathrm{min}}`
    keeps the spacing above
    5 % of a wavelength at the bottom frequency. For the narrow band
    220-1800 Hz (:math:`c_0 \approx 340` m/s) these give
    :math:`s_{\mathrm{max}} \approx 85` mm and
    :math:`s_{\mathrm{min}} \approx 77` mm, bracketing the nominal
    :math:`s = (81 \pm 4)` mm.

    :param speed_of_sound: Speed of sound ``c0``, in metres per second.
    :param f_min: Lowest frequency of interest ``f_min``, in hertz.
    :param f_max: Highest frequency of interest ``f_max``, in hertz.
    :return: Tuple ``(s_min, s_max)`` of the lower and upper spacing limits, m.
    :raises ValueError: On non-positive speed or frequency, or ``f_min >= f_max``.
    :raises TypeError: if ``f_max``, ``f_min`` or ``speed_of_sound`` is not a single
        number.
    """
    require_scalar(f_max, "f_max")
    require_scalar(f_min, "f_min")
    require_scalar(speed_of_sound, "speed_of_sound")
    if speed_of_sound <= 0.0:
        raise ValueError(_SPEED_POSITIVE)
    if f_min <= 0.0 or f_max <= 0.0:
        msg = "Frequencies must be positive."
        raise ValueError(msg)
    if f_min >= f_max:
        msg = "'f_min' must be less than 'f_max'."
        raise ValueError(msg)
    s_max = _SPOT_SMAX_FACTOR * speed_of_sound / f_max
    s_min = _SPOT_SMIN_FACTOR * speed_of_sound / f_min
    if s_min >= s_max:
        warn_caller(
            f"No valid microphone spacing exists for {f_min:g}-{f_max:g} Hz: "
            f"s_min ({s_min:.4f} m) >= s_max ({s_max:.4f} m). Narrow the "
            "frequency range (the spot method's narrow band is 220-1800 Hz).",
            RoadAbsorptionWarning,
        )
    return s_min, s_max


def check_spot_frequency_range(frequency: NumericArrayLike) -> None:
    """Advise when a spot-method frequency is out of range (ISO 13472-2, Scope).

    The spot method is valid over the one-third-octave bands 250-1600 Hz
    (narrow-band 220-1800 Hz). Frequencies outside :data:`SPOT_FREQUENCY_RANGE_HZ`
    raise a :class:`RoadAbsorptionWarning`; results there are advisory.

    :param frequency: Frequency or frequencies to check, in hertz.
    :raises ValueError: If any frequency is negative.
    :raises TypeError: if ``frequency`` holds a text or a value that is not a real
        number.
    """
    freq = np.atleast_1d(real_array(frequency, "frequency"))
    if np.any(freq < 0.0):
        msg = "'frequency' must be non-negative."
        raise ValueError(msg)
    lo, hi = SPOT_FREQUENCY_RANGE_HZ
    if np.any(freq < lo) or np.any(freq > hi):
        warn_caller(
            f"Frequencies outside the ISO 13472-2 spot range "
            f"[{lo:.0f}, {hi:.0f}] Hz; results there are advisory.",
            RoadAbsorptionWarning,
        )


@overload
def spot_internal_loss_correction[S1: RealScalar, S2: RealScalar](
    measured_absorption: S1,
    system_absorption: S2,
    *,
    clip_negative: bool = ...,
) -> float: ...


@overload
def spot_internal_loss_correction[V: RealValues, A2: NumericArrayLike](
    measured_absorption: V,
    system_absorption: A2,
    *,
    clip_negative: bool = ...,
) -> NDArray[np.float64]: ...


@overload
def spot_internal_loss_correction[S1: RealScalar, V: RealValues](
    measured_absorption: S1,
    system_absorption: V,
    *,
    clip_negative: bool = ...,
) -> NDArray[np.float64]: ...


@overload
def spot_internal_loss_correction[A1: NumericArrayLike, A2: NumericArrayLike](
    measured_absorption: A1,
    system_absorption: A2,
    *,
    clip_negative: bool = ...,
) -> float | NDArray[np.float64]: ...


def spot_internal_loss_correction(
    measured_absorption: NumericArrayLike,
    system_absorption: NumericArrayLike,
    *,
    clip_negative: bool = True,
) -> float | NDArray[np.float64]:
    r"""Internal-loss (system) correction (ISO 13472-2:2010, Annex A).

    The tube reads all thermal/viscous losses between the microphones and the
    surface as absorption. For reflective surfaces this is removed by
    subtracting the reading on a totally reflecting reference plate:

    .. math::

       \alpha(f) \approx \alpha_{\text{measured}}(f)
       - \alpha_{\text{system}}(f)

    Valid because both terms are small (measured < 0.15, internal < 0.03). This
    is the **subtractive** Part-2 correction and must not be confused with the
    Part-1 ratio correction (:func:`absorption_reference_corrected`). Negative
    one-third-octave results are set to zero when ``clip_negative`` is true
    (Clause 6.6 step 5).

    :param measured_absorption: Measured road absorption ``alpha_m(f)``.
    :param system_absorption: Reference-plate (system) absorption
        ``alpha_system(f)``, same bands.
    :param clip_negative: Set negative corrected values to zero (default ``True``).
    :return: Corrected absorption coefficient ``alpha(f)``. A ``float`` when
        ``measured_absorption`` and ``system_absorption`` are both numbers, an array
        when either is a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the two inputs differ in shape.
    :raises TypeError: if ``measured_absorption`` or ``system_absorption`` holds a text
        or a value that is not a real number.
    """
    alpha_m = np.atleast_1d(real_array(measured_absorption, "measured_absorption"))
    alpha_s = np.atleast_1d(real_array(system_absorption, "system_absorption"))
    require_equal_shapes(
        "spot_internal_loss_correction",
        {
            "measured_absorption": alpha_m.shape,
            "system_absorption": alpha_s.shape,
        },
        "band",
    )
    corrected = alpha_m - alpha_s
    if clip_negative:
        corrected = np.maximum(corrected, 0.0)
    return as_float_or_array(corrected, like=(measured_absorption, system_absorption))


def _check_geometry(source_height_m: float, microphone_height_m: float) -> None:
    """Validate the source/microphone heights of the extended-surface geometry."""
    require_scalar(microphone_height_m, "microphone_height_m")
    require_scalar(source_height_m, "source_height_m")
    if source_height_m <= 0.0 or microphone_height_m <= 0.0:
        msg = "'source_height_m' and 'microphone_height_m' must be positive."
        raise ValueError(msg)
    if source_height_m <= microphone_height_m:
        msg = "'source_height_m' must exceed 'microphone_height_m'."
        raise ValueError(msg)
