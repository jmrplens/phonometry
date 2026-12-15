#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Stationary loudness per ISO 532-2:2017 (Moore-Glasberg method).

Clean-room implementation of the spectral loudness model of ISO 532-2:2017,
which is neither the Zwicker method of ISO 532-1 nor the Sottek model of
ECMA-418-2.  The procedure of
Clause 7 (Figure 1) transforms a stationary sound spectrum into a loudness
value through five stages:

* the fixed outer-ear and middle-ear transfer functions that map the recorded
  spectrum to the spectrum at the cochlea (clauses 7.2, 7.3, Table 1);
* the level-dependent rounded-exponential (roex) auditory filter bank that
  turns that spectrum into an excitation pattern along the ERB-number scale
  (clause 7.4, Formulae 1-6), sampled at ERB-number ``i`` from 1.8 Cam to
  38.9 Cam in 0.1 Cam steps;
* the compressive transformation of excitation into specific loudness
  ``N'(i)`` in sone/Cam (clause 7.5, Formulae 7-9, Tables 2-4);
* the binaural inhibition model that combines the two ears (clause 8.1,
  Formulae 10-13); and
* the integration of specific loudness over the ERB-number scale to the total
  loudness ``N`` in sone, with the loudness level ``L_N`` in phon obtained by
  inverting the loudness/loudness-level relationship of Table 5 (clause 8.2).

The specific-loudness calibration constant ``C`` of Formula (7) is the value
tabulated by the standard (0.0617 sone/Cam); a 1 kHz tone at 40 dB SPL
presented binaurally in a free field yields 1.000 sone by definition of the
sone (clause 3.17), which this implementation reproduces without tuning.

The stationary method is spectrum-based.  :func:`loudness_moore_glasberg_from_spectrum`
takes the exact sinusoidal-component representation of clauses 5.2/5.4,
:func:`loudness_moore_glasberg_from_third_octave` takes the 29 one-third-octave
band levels of clause 5.5, and :func:`loudness_moore_glasberg` forms the
narrowband (FFT) line spectrum of a calibrated pressure signal and feeds it to
the exact sinusoidal-component method.

Each of the three takes the sound at one ear, or a different one at each ear.
The two spectra meet only in the binaural inhibition of clause 8.1, where the
sound at one ear makes the other a little less loud.  Annex A asks for caution
with monaural sounds and with sounds that differ at the two ears.
"""

from __future__ import annotations

import math
from dataclasses import KW_ONLY, dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Literal

import numpy as np

from ..._internal.ears import read_ears
from ..._internal.resolve import resolve_fs

if TYPE_CHECKING:
    from collections.abc import Mapping

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.signal import Signal
    from ..._internal.types import NumericArrayLike

from ..._internal.frozen import OwnsArrays, given_repr
from ..._internal.validation import (
    real_array,
    require_choice,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ...metrology import REFERENCE_VALUES
from ..erb_scale import (
    CAM_C,
    ERB_C1_HZ,
    ERB_C2_PER_HZ,
    cam_from_frequency,
    erb_bandwidth,
    frequency_from_cam,
)

#: How the sound reaches the listener: at both ears (``"binaural"``, each with
#: its own sound when the caller gives two), the same one at both
#: (``"diotic"``, which is what ``"binaural"`` means for a single sound) or at
#: one (``"monaural"``).
Presentation = Literal["binaural", "diotic", "monaural"]

__all__ = [
    "MooreGlasbergLoudness",
    "loudness_moore_glasberg",
    "loudness_moore_glasberg_from_spectrum",
    "loudness_moore_glasberg_from_third_octave",
]

#: Reference sound pressure in air, 20 µPa (ISO 1683:2015 Table 1).
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value

# ---------------------------------------------------------------------------
# Fixed transfer functions (clauses 7.2, 7.3, Table 1)
# ---------------------------------------------------------------------------
# Columns: frequency [Hz], free-field, diffuse-field and (scaled) middle-ear
# level differences in dB.  Interpolation is linear in dB versus linear
# frequency (clause 7.2.6); values are clamped outside [20, 20000] Hz.
_T1_FREQ = np.array(
    [
        20,
        25,
        31.5,
        40,
        50,
        63,
        80,
        100,
        125,
        160,
        200,
        250,
        315,
        400,
        500,
        630,
        750,
        800,
        1000,
        1250,
        1500,
        1600,
        2000,
        2500,
        3000,
        3150,
        4000,
        5000,
        6000,
        6300,
        8000,
        9000,
        10000,
        11200,
        12500,
        14000,
        15000,
        16000,
        20000,
    ],
    dtype=np.float64,
)
_T1_FREE = np.array(
    [
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.1,
        0.3,
        0.5,
        0.9,
        1.4,
        1.6,
        1.7,
        2.5,
        2.7,
        2.6,
        2.6,
        3.2,
        5.2,
        6.6,
        12.0,
        16.8,
        15.3,
        15.2,
        14.2,
        10.7,
        7.1,
        6.4,
        1.8,
        -0.9,
        -1.6,
        1.9,
        4.9,
        2.0,
        -2.0,
        2.5,
        2.5,
    ],
    dtype=np.float64,
)
_T1_DIFFUSE = np.array(
    [
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.1,
        0.3,
        0.4,
        0.5,
        1.0,
        1.6,
        1.7,
        2.2,
        2.7,
        2.9,
        3.8,
        5.3,
        6.8,
        7.2,
        10.2,
        14.9,
        14.5,
        14.4,
        12.7,
        10.8,
        8.9,
        8.7,
        8.5,
        6.2,
        5.0,
        4.5,
        4.0,
        3.3,
        2.6,
        2.0,
        2.0,
    ],
    dtype=np.float64,
)
_T1_MIDDLE = np.array(
    [
        -39.6,
        -32.0,
        -25.85,
        -21.4,
        -18.5,
        -15.9,
        -14.1,
        -12.4,
        -11.0,
        -9.6,
        -8.3,
        -7.4,
        -6.2,
        -4.8,
        -3.8,
        -3.3,
        -2.9,
        -2.6,
        -2.6,
        -4.5,
        -5.4,
        -6.1,
        -8.5,
        -10.4,
        -7.3,
        -7.0,
        -6.6,
        -7.0,
        -9.2,
        -10.2,
        -12.2,
        -10.8,
        -10.1,
        -12.7,
        -15.0,
        -18.2,
        -23.8,
        -32.3,
        -45.5,
    ],
    dtype=np.float64,
)

# ---------------------------------------------------------------------------
# ERB-number scale and roex auditory filter (clause 7.4)
# ---------------------------------------------------------------------------
# Formulae (1) and (6) of clause 7.4 are the Glasberg and Moore (1990) ERB_N
# scale; they are shared with the public utilities of
# :mod:`phonometry.psychoacoustics.erb_scale`, which own the constants.
_ERB_C1 = ERB_C1_HZ
_ERB_C2 = ERB_C2_PER_HZ
_CAM_C = CAM_C  # Formula (6): i = 21.366 * log10(C2 * fc + 1)
_ROEX_D = 0.35  # constant D of Formula (5)
_ROEX_G_MAX = 4.0  # Formula (4): drop upper-side components g > 4 (clause 7.4)
_LEVEL_CELL_CAM = 0.01  # cell the components are gathered in to form X (clause 7.4)
_LEVEL_ROWS = 128  # centres weighed at a time, so the weights never fill the memory
_I_MIN, _I_MAX, _I_STEP = 1.8, 38.9, 0.1  # ERB-number grid (clause 7.4)


def _erb_bandwidth(fc: NDArray[np.float64]) -> NDArray[np.float64]:
    """Equivalent rectangular bandwidth ERB_n in Hz (Formula 1)."""
    return np.asarray(erb_bandwidth(fc), dtype=np.float64)


def _fc_from_cam(i: NDArray[np.float64]) -> NDArray[np.float64]:
    """Centre frequency fc in Hz for ERB-number i (inverse of Formula 6)."""
    return np.asarray(frequency_from_cam(i), dtype=np.float64)


_I_GRID = np.round(
    np.arange(_I_MIN, _I_MAX + _I_STEP / 2.0, _I_STEP), 4
)  # 372 values, 1.8..38.9 Cam
_FC_GRID = _fc_from_cam(_I_GRID)
_ERB_GRID = _erb_bandwidth(_FC_GRID)
_PL51_1K = 4.0 * 1000.0 / _erb_bandwidth(np.array([1000.0]))[0]  # p_l(51 dB, 1 kHz)

# ---------------------------------------------------------------------------
# Reference threshold, cochlear gain, and specific-loudness parameters
# (clause 7.5, Tables 2-4)
# ---------------------------------------------------------------------------
# Table 2: centre frequency, excitation level at threshold [dB], 10 lg G [dB].
_T2_FREQ = np.array(
    [50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 750, 800, 1000],
    dtype=np.float64,
)
_T2_LE_THR = np.array(
    [
        27.46,
        23.45,
        18.47,
        15.13,
        11.97,
        9.34,
        7.43,
        5.75,
        4.73,
        3.92,
        3.15,
        3.15,
        3.15,
        3.15,
        3.15,
    ],
    dtype=np.float64,
)
_T2_10LGG = np.array(
    [
        -24.31,
        -20.30,
        -15.32,
        -11.98,
        -8.82,
        -6.19,
        -4.28,
        -2.60,
        -1.58,
        -0.77,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    ],
    dtype=np.float64,
)
# Table 3: parameter alpha as a function of 10 lg G [dB].
_T3_10LGG = np.array([-25.0, -20.0, -15.0, -10.0, -5.0, 0.0], dtype=np.float64)
_T3_ALPHA = np.array(
    [0.26692, 0.25016, 0.23679, 0.22228, 0.21055, 0.20000], dtype=np.float64
)
# Table 4: parameter A as a function of 10 lg G [dB] (0.5 dB grid, -25..0).
_T4_10LGG = np.round(np.arange(-25.0, 0.0 + 0.25, 0.5), 3)
_T4_A = np.array(
    [
        7.784,
        7.667,
        7.551,
        7.435,
        7.318,
        7.210,
        7.103,
        6.996,
        6.889,
        6.782,
        6.675,
        6.596,
        6.517,
        6.438,
        6.360,
        6.281,
        6.202,
        6.124,
        6.047,
        5.975,
        5.902,
        5.823,
        5.744,
        5.665,
        5.587,
        5.510,
        5.437,
        5.364,
        5.291,
        5.218,
        5.145,
        5.086,
        5.027,
        4.972,
        4.918,
        4.863,
        4.808,
        4.754,
        4.699,
        4.644,
        4.590,
        4.542,
        4.496,
        4.451,
        4.405,
        4.359,
        4.314,
        4.268,
        4.222,
        4.177,
        4.131,
    ],
    dtype=np.float64,
)

_C_SONE = 0.0617  # calibration constant C of Formula (7) [sone/Cam]
_E_HIGH_LEVEL = 1e10  # E/E0 bound of the high-level Formula (9) (clause 7.5)
_HF_MIN_FC_HZ = 500.0  # _HF parameters apply for fc >= this (clauses 7.5.2/7.5.4)
_ALPHA_HF = 0.2  # exponent alpha for fc >= 500 Hz (clause 7.5.4)
_A_HF = 4.13  # parameter A for fc >= 500 Hz = 2 * E_THRQ/E0 (clause 7.5.4)
_E_THRQ_HF = 2.065  # E_THRQ/E0 for fc >= 500 Hz (clause 7.5.2)

# ---------------------------------------------------------------------------
# Binaural inhibition (clause 8.1, Formulae 10-13)
# ---------------------------------------------------------------------------
_INH_B = 0.08  # spread parameter B of Formulae 10/11
_INH_THETA = 1.5978  # exponent theta of Formulae 12/13
# Formula (10)/(11): the smoothing weight is exp(-(B*Di)^2) with B = 0.08 and
# Di changed in steps of 0.1 over -18..+18 Cam (clause 8.1).  Taps are index
# offsets on the 0.1-Cam grid, so Di in Cam = tap * _I_STEP.
_INH_TAPS = np.arange(-180, 181)  # 0.1 Cam steps, +/-18 Cam (Formula 10)
_INH_KERNEL = np.exp(-((_INH_B * (_INH_TAPS * _I_STEP)) ** 2))
_EPS = 1e-13  # additive constant of clause 8.1 (avoids division by zero)

# ---------------------------------------------------------------------------
# Loudness-level relationship (clause 8.2, Table 5)
# ---------------------------------------------------------------------------
_T5_PHON = np.array(
    [
        0.0,
        2.2,
        4.0,
        5.0,
        7.5,
        10.0,
        15.0,
        20.0,
        25.0,
        30.0,
        35.0,
        40.0,
        45.0,
        50.0,
        55.0,
        60.0,
        65.0,
        70.0,
        75.0,
        80.0,
        85.0,
        90.0,
        95.0,
        100.0,
        105.0,
        110.0,
        115.0,
        120.0,
    ],
    dtype=np.float64,
)
_T5_SONE = np.array(
    [
        0.001,
        0.004,
        0.008,
        0.010,
        0.019,
        0.031,
        0.073,
        0.146,
        0.26,
        0.43,
        0.67,
        1.00,
        1.46,
        2.09,
        2.96,
        4.14,
        5.77,
        8.04,
        11.2,
        15.8,
        22.7,
        32.9,
        47.7,
        69.6,
        102.0,
        151.0,
        225.0,
        337.6,
    ],
    dtype=np.float64,
)
_LOG_T5_SONE = np.log10(_T5_SONE)

_FIELDS = ("free", "diffuse", "eardrum")
_PRESENTATIONS = ("binaural", "diotic", "monaural")

# Nominal one-third-octave centre frequencies, 25 Hz..16 kHz (clause 5.5).
_THIRD_OCTAVE_FREQ = np.array(
    [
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
    ],
    dtype=np.float64,
)
_N_THIRD_OCTAVE = _THIRD_OCTAVE_FREQ.size
# Exact mid-band frequencies 1000 * 2^(x/3) for x = -16 to 12, and the factor
# from one to its band edges.  Clause 5.5 names the bands by their nominal
# frequencies and does not say which exact ones it means.  The printed values of
# Annex B.2.4 do: 0.69 and 6.25 sone at 10 and 30 dB per band come out of
# base-two bands, where the base-ten bands of IEC 61260-1:2014 give 0.70 and 6.26.
_THIRD_OCTAVE_EXACT = 1000.0 * 2.0 ** (np.arange(-16, 13) / 3.0)
_THIRD_OCTAVE_EDGE = 2.0 ** (1.0 / 6.0)
_FINE_SPACING_MAX_CENTRE_HZ = 125.0  # 1 Hz spacing at/below, 10 Hz above (clause 5.5)


@dataclass(frozen=True)
class MooreGlasbergLoudness(OwnsArrays):
    """Result of an ISO 532-2:2017 Moore-Glasberg loudness calculation.

    ``loudness`` is the total loudness N in sone; ``loudness_level`` is the
    loudness level L_N in phon (obtained by inverting the loudness/loudness-
    level relationship of Table 5).  ``specific`` holds the specific loudness
    N'(i) in sone/Cam sampled at the ERB-number grid ``erb_number`` (Cam),
    i.e. i from 1.8 Cam to 38.9 Cam in 0.1 Cam steps (372 values), and
    ``frequencies`` the corresponding auditory-filter centre
    frequencies in Hz.  ``field`` and ``presentation`` echo the listening
    conditions.

    The pattern is that of one ear before binaural inhibition, and the total
    ``loudness`` is taken after it, over the two ears: the area under
    ``specific`` is the total only for a monaural presentation.
    ``specific_right`` is the pattern of the right ear when the two ears heard
    different sounds, and ``specific`` is then the left ear's; it is ``None``
    when one sound was given, which the right ear heard as the left one did
    (``"binaural"`` and ``"diotic"``) or not at all (``"monaural"``).
    :attr:`loudness_left` and :attr:`loudness_right` are the two parts of
    ``loudness``.

    ``eardrum_transfer_function`` is the transfer function the caller gave, as
    rows of frequency in Hz and the difference in dB between the level at the
    tympanic membrane and the level given, which clause 10 e) asks to report
    with the loudness; it is ``None`` when none was used.

    :ivar presentation: One of ``"binaural"``, ``"diotic"`` or ``"monaural"``.
    """

    loudness: float
    loudness_level: float
    specific: NDArray[np.float64]
    erb_number: NDArray[np.float64]
    frequencies: NDArray[np.float64]
    field: Literal["free", "diffuse", "eardrum"]
    presentation: Presentation
    _: KW_ONLY
    specific_right: NDArray[np.float64] | None = None
    eardrum_transfer_function: NDArray[np.float64] | None = None

    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {
            "loudness": "sone",
            "specific": "sone/Cam",
            "specific_right": "sone/Cam",
            "erb_number": "Cam",
        }
    )

    @property
    def loudness_left(self) -> float:
        """Loudness of the sound at the left ear, in sone (clause 8.1).

        It is taken after the inhibition by the sound at the right ear, so it
        and :attr:`loudness_right` add up to ``loudness``.  A monaural sound
        is at the left ear, whichever ear heard it: the model does not tell
        them apart.
        """
        return self._loudness_by_ear()[0]

    @property
    def loudness_right(self) -> float:
        """Loudness of the sound at the right ear, in sone (clause 8.1).

        See :attr:`loudness_left`; it is 0 for a monaural sound.
        """
        return self._loudness_by_ear()[1]

    def _loudness_by_ear(self) -> tuple[float, float]:
        """The loudness at the left and at the right ear, after inhibition."""
        if self.specific_right is not None:
            return _binaural_loudness(self.specific, self.specific_right)
        if self.presentation == "monaural":
            return self.loudness, 0.0
        return self.loudness / 2.0, self.loudness / 2.0

    def __post_init__(self) -> None:
        """Reject a pattern that does not run over one ERB-number grid.

        The three arrays are one axis read three ways: the sample i of the
        ERB-number scale, the centre frequency fc(i) of the auditory filter
        sitting there, and the specific loudness N'(i) that filter produced,
        so they mean something only index for index. The chart pairs the
        scale with the pattern and takes the ends of the scale for its x
        limits, so a disagreement between those two surfaces late and
        obscurely, as a matplotlib complaint about a first dimension.
        ``frequencies`` is not drawn at all: a mismatch there reaches
        the reader intact, naming the wrong filter for every value of the
        pattern, and the total loudness printed in the title was integrated
        over a grid the answer no longer describes.

        ``loudness_level`` is not a second measurement but the same one said
        in the other unit: clause 8.2 fixes the loudness level of a sound as
        the level of the 1 kHz free-field binaural tone of equal calculated
        loudness, and Table 5 tabulates that correspondence, which
        :func:`_loudness_level` reads. Both numbers go into the chart title
        together, so a pair that disagrees is printed side by side without a
        word: a result carrying 1.00 sone (the loudness of 40 phon by the
        definition of the sone) beside 100.0 phon titles itself
        ``ISO 532-2 loudness N = 1.00 sone (100.0 phon)``, in which each
        figure alone is a plausible reading and only the pairing is wrong.
        The pin restates the field through the same Table 5 mapping the
        producer used, flat extrapolation above 337.6 sone included, and
        allows a billionth of a phon so a caller who recomputed the mapping
        along another floating-point path is not refused over the last bit.

        ``loudness`` is pinned only as a finite, non-negative sone value,
        which is what makes the restatement above readable: the pattern it
        integrates is non-negative everywhere and no entry point admits a
        non-finite input, so no calculation here can produce anything else,
        and a NaN would otherwise map to a NaN level and compare equal to
        nothing at all. With one pattern it is not pinned against
        ``specific``, which is one ear's, taken before binaural inhibition.
        With the pattern of each ear the inhibition of Formulae (10) to (13)
        is determined, and :attr:`loudness_left` and :attr:`loudness_right`
        are read from it, so the total has to be their sum. Those formulae run
        in steps of 0.1 Cam, which is why a second pattern is taken only on
        the grid of clause 7.4, and two different sounds reach a listener only
        in a binaural presentation.

        :raises ValueError: if the arrays disagree, if ``loudness`` is
            not a finite non-negative sone value, if ``loudness_level``
            does not restate ``loudness`` through Table 5, or if
            ``specific_right`` comes with a presentation other than
            ``"binaural"``, with another ERB-number grid, with a negative
            value in either pattern or with a ``loudness`` that is not the sum
            over the two ears, or if ``eardrum_transfer_function`` is not rows
            of two in ascending order of frequency, with ``field="eardrum"``.
        :raises TypeError: if ``loudness`` is not a single number, or
            ``eardrum_transfer_function`` holds a value that is not a real
            number.
        """
        require_ranks(
            self,
            specific=1,
            erb_number=1,
            frequencies=1,
            specific_right=1,
            eardrum_transfer_function=2,
        )
        require_same_length(
            self,
            "erb_number",
            "specific",
            "frequencies",
            "specific_right",
            axis="auditory filter",
        )
        _as_transfer_function(self.eardrum_transfer_function, self.field)
        require_scalar(self.loudness, "loudness")
        if not math.isfinite(self.loudness) or self.loudness < 0.0:
            msg = (
                "MooreGlasbergLoudness: 'loudness' must be a finite, "
                f"non-negative total loudness in sone; got {self.loudness!r}."
            )
            raise ValueError(msg)
        stated = _loudness_level(self.loudness)
        if not math.isclose(self.loudness_level, stated, rel_tol=0.0, abs_tol=1e-9):
            msg = (
                "MooreGlasbergLoudness: 'loudness_level' must be 'loudness' "
                "read through the loudness/loudness-level relationship of "
                f"ISO 532-2:2017 Table 5; got {self.loudness_level!r} phon "
                f"where 'loudness' {self.loudness!r} sone states {stated!r}."
            )
            raise ValueError(msg)
        if self.specific_right is not None:
            self._check_two_ears()

    def _check_two_ears(self) -> None:
        """Hold a result with a pattern per ear to the conditions it states."""
        if self.presentation != "binaural":
            msg = (
                "MooreGlasbergLoudness: 'presentation' must be 'binaural' when "
                "'specific_right' gives the right ear a pattern of its own; got "
                f"{given_repr(self.presentation)}."
            )
            raise ValueError(msg)
        grid = self.erb_number
        if grid.shape != _I_GRID.shape or not np.allclose(
            grid, _I_GRID, rtol=0.0, atol=1e-9
        ):
            msg = (
                "MooreGlasbergLoudness: 'erb_number' must run from 1.8 Cam to "
                "38.9 Cam in steps of 0.1 Cam when 'specific_right' is given, the "
                "grid the binaural inhibition of ISO 532-2:2017 clause 8.1 is "
                f"stated on; got {grid.size} values."
            )
            raise ValueError(msg)
        for name in ("specific", "specific_right"):
            # One negative value is enough: the ratios of the inhibition are
            # clipped, so it would leave an ear a negative loudness under a
            # total that adds up.
            if np.any(real_array(getattr(self, name), name) < 0.0):
                msg = (
                    f"MooreGlasbergLoudness: '{name}' must not be negative "
                    "anywhere, as no specific loudness is."
                )
                raise ValueError(msg)
        total = sum(self._loudness_by_ear())
        if not math.isclose(self.loudness, total, rel_tol=1e-9, abs_tol=1e-9):
            msg = (
                "MooreGlasbergLoudness: 'loudness' must be the sum over the two "
                "ears of the specific loudness after binaural inhibition; got "
                f"{self.loudness!r} sone where 'specific' and 'specific_right' "
                f"give {total!r}."
            )
            raise ValueError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the specific loudness N'(i) over the ERB-number scale.

        A result with a pattern per ear draws the two, with a legend.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.  See :mod:`phonometry._plot.psychoacoustics`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.psychoacoustics import plot_moore_glasberg_loudness

        return plot_moore_glasberg_loudness(
            self, ax=ax, language=check_language(language), **kwargs
        )


# ---------------------------------------------------------------------------
# Signal chain
# ---------------------------------------------------------------------------


def _cochlea_levels(
    freqs: NDArray[np.float64],
    levels: NDArray[np.float64],
    field: str,
    transfer: NDArray[np.float64] | None = None,
) -> NDArray[np.float64]:
    """Component levels at the cochlea (clauses 7.2, 7.3).

    Adds the transfer to the tympanic membrane and the middle-ear transfer of
    Table 1. The first is the outer ear of a free or a diffuse field, the
    rows of ``transfer`` for an earphone or a simulator that has one of its own
    (clauses 7.2.3 and 7.2.5), or zero for a sound given at the membrane.
    Every one is read between its frequencies as clause 7.2.6 says, linearly in
    decibels over linear frequency, and held at its end values beyond them.
    """
    middle = np.interp(freqs, _T1_FREQ, _T1_MIDDLE)
    if field == "free":
        outer = np.interp(freqs, _T1_FREQ, _T1_FREE)
    elif field == "diffuse":
        outer = np.interp(freqs, _T1_FREQ, _T1_DIFFUSE)
    elif transfer is not None:
        outer = np.interp(freqs, transfer[:, 0], transfer[:, 1])
    else:  # "eardrum": signal already specified at the tympanic membrane
        outer = np.zeros_like(freqs)
    return np.asarray(levels + outer + middle, dtype=np.float64)


def _level_weights(
    centres: NDArray[np.float64], freqs: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Weight of every component in the level X of every centre (clause 7.4).

    One row per centre frequency: the rounded-exponential filter
    ``W(g, fc) = (1 + p g) exp(-p g)`` of Formula (2) with ``p = 4 fc/ERB_n``
    on both sides and ``g`` the normalised distance of Formula (3), over the
    ranges of Formula (4).  Below the centre ``g`` cannot pass 1 for a
    positive frequency, so only the upper range has to be cut.
    """
    fc = centres[:, None]
    p = 4.0 * fc / _erb_bandwidth(centres)[:, None]
    pg = p * np.abs(freqs - fc) / fc
    weights = (1.0 + pg) * np.exp(-pg)
    weights[freqs > (1.0 + _ROEX_G_MAX) * fc] = 0.0
    return np.asarray(weights, dtype=np.float64)


def _source_levels(
    freqs: NDArray[np.float64], powers: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Level X of the input around each component (clause 7.4), dB re E0.

    X is the output power of the rounded-exponential filter of
    :func:`_level_weights` centred on the component; it sets the sharpness of
    the level-dependent lower skirt of every auditory filter the component
    drives (Formula 5).

    The standard centres the filter on every component in turn, which for the
    spectrum of a recording is a sum over every pair of tens of thousands of
    lines.  The components are therefore first gathered into cells of
    ``_LEVEL_CELL_CAM``, each with its total power at its power-weighted mean
    frequency, and X is read between those means.  Where the next cell holds
    nothing, X is formed at the outermost component of the cell too, so it is
    never read across an empty stretch of the spectrum.  A cell is a hundredth
    of the filter's bandwidth: the loudness moves by less than 1 part in a
    million for a noise, and by less than 2 parts in 100 000 for tones that
    share a cell.  Components further apart than that are summed exactly.
    """
    cells = np.floor(cam_from_frequency(freqs) / _LEVEL_CELL_CAM)
    occupied, cell = np.unique(cells, return_inverse=True)
    power = np.bincount(cell, powers)
    # A cell whose every power underflows to zero has no mean frequency.
    heard = power > 0.0
    centres = np.bincount(cell, powers * freqs)[heard] / power[heard]
    lowest = np.full(occupied.size, np.inf)
    np.minimum.at(lowest, cell, freqs)
    highest = np.zeros(occupied.size)
    np.maximum.at(highest, cell, freqs)
    apart = np.diff(occupied) > 1.0
    at = np.unique(
        np.concatenate(
            (
                lowest[np.append(True, apart) | ~heard],
                centres,
                highest[np.append(apart, True) | ~heard],
            )
        )
    )
    level = np.concatenate(
        [
            _level_weights(at[row : row + _LEVEL_ROWS], centres) @ power[heard]
            for row in range(0, at.size, _LEVEL_ROWS)
        ]
    )
    level_db = 10.0 * np.log10(np.maximum(level, 1e-300))
    return np.asarray(np.interp(freqs, at, level_db), dtype=np.float64)


def _excitation_pattern(
    freqs: NDArray[np.float64], levels_cochlea: NDArray[np.float64]
) -> NDArray[np.float64]:
    r"""Excitation ratio E/E0 at every ERB-number filter (clause 7.4).

    Each filter is a level-dependent rounded-exponential (roex) filter
    (Formulae 2-5): the upper skirt slope
    :math:`p_\mathrm{u} = 4 f_\mathrm{c} / \mathrm{ERB}_n` is level
    independent while the lower skirt slope ``p_l`` decreases (broadens) with
    the source level X_j of the component it filters, giving the
    level-dependent upward spread of excitation.
    """
    powers = np.power(10.0, levels_cochlea / 10.0)
    x_source = _source_levels(freqs, powers)  # per component, dB re E0
    excitation = np.zeros(_FC_GRID.size, dtype=np.float64)
    for k in range(_FC_GRID.size):
        fc = _FC_GRID[k]
        erb = _ERB_GRID[k]
        p51 = 4.0 * fc / erb  # p_u and p_l(51 dB, fc)
        g = np.abs(freqs - fc) / fc
        upper = freqs > fc
        # Lower skirt slope from the per-component source level (Formula 5).
        p_lower = p51 - _ROEX_D * (p51 / _PL51_1K) * (x_source - 51.0)
        np.clip(p_lower, 0.1, 1e4, out=p_lower)
        p = np.where(upper, p51, p_lower)
        weight = (1.0 + p * g) * np.exp(-p * g)
        # Integration ranges of Formula (4): drop upper-side components g > 4.
        weight = np.where(upper & (g > _ROEX_G_MAX), 0.0, weight)
        excitation[k] = float(np.dot(powers, weight))
    return excitation


def _specific_loudness(excitation: NDArray[np.float64]) -> NDArray[np.float64]:
    """Specific loudness N'(i) in sone/Cam from E/E0 (clause 7.5).

    Applies the compressive transformation of Formulae (7)-(9) with the
    frequency-dependent cochlear gain G, exponent alpha and parameter A of
    Tables 2-4; below the reference threshold the near-threshold expression of
    Formula (8) is used and above E/E0 = 1e10 the high-level Formula (9).
    """
    high = _FC_GRID >= _HF_MIN_FC_HZ
    g_lin = np.ones(_FC_GRID.size)
    alpha = np.full(_FC_GRID.size, _ALPHA_HF)
    a_par = np.full(_FC_GRID.size, _A_HF)
    e_thr = np.full(_FC_GRID.size, _E_THRQ_HF)
    if np.any(~high):
        fc_low = _FC_GRID[~high]
        le_thr = np.interp(fc_low, _T2_FREQ, _T2_LE_THR)
        lg_g = np.interp(fc_low, _T2_FREQ, _T2_10LGG)
        e_thr[~high] = np.power(10.0, le_thr / 10.0)
        g_lin[~high] = np.power(10.0, lg_g / 10.0)
        alpha[~high] = np.interp(lg_g, _T3_10LGG, _T3_ALPHA)
        a_par[~high] = np.interp(lg_g, _T4_10LGG, _T4_A)

    n_spec = np.zeros(_FC_GRID.size, dtype=np.float64)
    active = excitation > 0.0
    e = excitation[active]
    ge_a = g_lin[active] * e + a_par[active]
    core = np.power(ge_a, alpha[active]) - np.power(a_par[active], alpha[active])
    values = _C_SONE * core
    # Near threshold (Formula 8): E/E0 < E_THRQ/E0.
    below = e < e_thr[active]
    factor = np.power(2.0 * e / (e + e_thr[active]), 1.5)
    values = np.where(below, _C_SONE * factor * core, values)
    # High level (Formula 9): E/E0 > 1e10.
    very_high = e > _E_HIGH_LEVEL
    values = np.where(very_high, _C_SONE * np.power(e / 1.0707, 0.2), values)
    n_spec[active] = values
    return n_spec


def _smooth(pattern: NDArray[np.float64]) -> NDArray[np.float64]:
    """Broadly tuned smoothing of a specific-loudness pattern (Formulae 10/11).

    It decides the inhibition when the two ears hear different frequencies: a
    tone at 1 kHz in one ear and at 3 kHz in the other come out 14 % too loud
    without it.  The same sound at both ears gives a ratio of 1 and a silent
    ear no inhibition at all, whatever the smoothing, so no case of Annex B
    depends on it.
    """
    smoothed = np.zeros_like(pattern)
    n = pattern.size
    for offset, weight in zip(_INH_TAPS, _INH_KERNEL, strict=True):
        src_lo = max(0, offset)
        src_hi = min(n, n + offset)
        dst_lo = max(0, -offset)
        dst_hi = min(n, n - offset)
        smoothed[dst_lo:dst_hi] += weight * pattern[src_lo:src_hi]
    return smoothed


def _binaural_loudness(
    n_left: NDArray[np.float64], n_right: NDArray[np.float64]
) -> tuple[float, float]:
    """Total loudness in sone with binaural inhibition (clause 8.1).

    Returns (loudness_left, loudness_right); their sum is the binaural
    loudness.  For a silent ear the inhibition factor is unity, so a monaural
    presentation reduces to the single-ear loudness.
    """
    left_smooth = _smooth(n_left) + _EPS
    right_smooth = _smooth(n_right) + _EPS
    # sech(ratio) -> 0 for a silent contralateral ear; clip to avoid cosh
    # overflow (the resulting inhibition factor is then unity, as intended).
    ratio_l = np.clip(right_smooth / left_smooth, 0.0, 700.0)
    ratio_r = np.clip(left_smooth / right_smooth, 0.0, 700.0)
    inh_left = 2.0 / (1.0 + (1.0 / np.cosh(ratio_l)) ** _INH_THETA)
    inh_right = 2.0 / (1.0 + (1.0 / np.cosh(ratio_r)) ** _INH_THETA)
    loud_left = float(np.sum(n_left / inh_left) * _I_STEP)
    loud_right = float(np.sum(n_right / inh_right) * _I_STEP)
    return loud_left, loud_right


def _loudness_level(loudness: float) -> float:
    """Loudness level L_N in phon from loudness N in sone (clause 8.2, Table 5).

    Table 5 prints rows and no rule between them.  They are read on straight
    lines in phon over lg N, the reading of the program published with
    ISO 532-2, which computed the levels printed in Annex B: that annex is the
    standard's own worked example, and a reading that moves its printed levels
    off their last digit is not taken.  Clause 8.2 builds the table from the
    1 kHz tone, binaural in a free field, whose loudness level is its own
    level (clause 3.15); on straight lines through the printed rows such a
    tone reads its level within 0.194 phon from 5 dB to 120 dB, the worst at
    12.6 dB, and 0.56 phon above it at 0 dB.  ISO 532-3 has no example
    computed on straight lines, and ``loudness_moore_glasberg_time`` reads its
    Table 5 with a monotone cubic instead.

    NOTE: Table 5 ends at 120 phon and ``np.interp`` extrapolates flat, so
    the returned loudness level saturates silently at 120 phon while the
    sone value keeps growing (a 1 kHz tone at 130 dB returns N = 760 sone,
    L_N = 120 phon). The standard marks that range as unvalidated; callers
    needing a warning should check the sone value themselves. The
    ``loudness_moore_glasberg_time`` Table 5 mapping saturates identically.
    """
    if loudness <= 0.0:
        return 0.0
    return float(np.interp(math.log10(loudness), _LOG_T5_SONE, _T5_PHON))


def _ear_pattern(
    components: tuple[NDArray[np.float64], NDArray[np.float64]],
    field: Literal["free", "diffuse", "eardrum"],
    transfer: NDArray[np.float64] | None,
) -> NDArray[np.float64]:
    """Specific loudness N'(i) of the sound at one ear, before inhibition.

    ``components`` are the frequencies and the levels of its spectrum; an
    empty one is a silent ear.
    """
    freqs, levels = components
    if freqs.size == 0:
        return np.zeros(_FC_GRID.size, dtype=np.float64)
    levels_cochlea = _cochlea_levels(freqs, levels, field, transfer)
    return _specific_loudness(_excitation_pattern(freqs, levels_cochlea))


def _result_from_components(
    left: tuple[NDArray[np.float64], NDArray[np.float64]],
    right: tuple[NDArray[np.float64], NDArray[np.float64]] | None,
    field: Literal["free", "diffuse", "eardrum"],
    presentation: Presentation,
    transfer: NDArray[np.float64] | None,
) -> MooreGlasbergLoudness:
    """Run the full signal chain for the spectrum at each ear.

    ``right`` is ``None`` when one sound was given, and ``presentation`` then
    says whether the right ear hears it too.
    """
    n_left = _ear_pattern(left, field, transfer)
    n_right = None if right is None else _ear_pattern(right, field, transfer)
    if n_right is not None:
        other = n_right
    elif presentation == "monaural":
        other = np.zeros_like(n_left)
    else:  # binaural / diotic: the same sound at both ears
        other = n_left
    loudness = sum(_binaural_loudness(n_left, other))
    return MooreGlasbergLoudness(
        loudness=loudness,
        loudness_level=_loudness_level(loudness),
        specific=n_left,
        erb_number=_I_GRID,
        frequencies=_FC_GRID,
        field=field,
        presentation=presentation,
        specific_right=n_right,
        eardrum_transfer_function=transfer,
    )


# ---------------------------------------------------------------------------
# Input validation and public API
# ---------------------------------------------------------------------------


def _validate_conditions(field: object, presentation: object) -> None:
    require_choice(field, "field", _FIELDS)
    require_choice(presentation, "presentation", _PRESENTATIONS)


def _require_binaural(presentation: Presentation, right_name: str) -> None:
    """Refuse a sound for the right ear that the presentation has no place for."""
    if presentation != "binaural":
        msg = (
            f"'presentation' must be 'binaural' when '{right_name}' is given; got "
            f"{presentation!r}. 'diotic' is one sound at both ears and 'monaural' "
            "a sound at one ear: give that sound alone."
        )
        raise ValueError(msg)


def _as_transfer_function(
    transfer: NumericArrayLike | None, field: str
) -> NDArray[np.float64] | None:
    """The rows of a transfer function to the tympanic membrane, validated."""
    if transfer is None:
        return None
    name = "eardrum_transfer_function"
    if field != "eardrum":
        msg = (
            f"'field' must be 'eardrum' when '{name}' is given; got {field!r}, "
            "which already brings the transfer function of Table 1."
        )
        raise ValueError(msg)
    rows = real_array(transfer, name)
    # The number is a count of array axes, not a quantity.
    if rows.ndim != 2 or rows.shape[1] != 2 or rows.shape[0] == 0:  # noqa: PLR2004
        msg = (
            f"'{name}' must be a sequence of (frequency_Hz, difference_dB) pairs, "
            f"got array of shape {rows.shape}."
        )
        raise ValueError(msg)
    if not np.all(np.isfinite(rows)):
        msg = f"'{name}' must contain only finite values."
        raise ValueError(msg)
    if rows[0, 0] < 0.0 or np.any(np.diff(rows[:, 0]) <= 0.0):
        msg = (
            f"the frequencies of '{name}' must be non-negative and in strictly "
            "ascending order."
        )
        raise ValueError(msg)
    return rows


def _as_components(
    components: NumericArrayLike, name: str = "components"
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Split a sequence of (frequency, level) pairs into arrays and validate."""
    array = real_array(components, name)
    if array.size == 0:
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    # The number is a count of array axes, not a quantity.
    if array.ndim != 2 or array.shape[1] != 2:  # noqa: PLR2004
        msg = (
            f"'{name}' must be a sequence of (frequency_Hz, level_dB) pairs, "
            f"got array of shape {array.shape}."
        )
        raise ValueError(msg)
    freqs = array[:, 0]
    levels = array[:, 1]
    if not np.all(np.isfinite(array)):
        msg = f"'{name}' must contain only finite values."
        raise ValueError(msg)
    if np.any(freqs <= 0.0):
        msg = f"the frequencies of '{name}' must be positive."
        raise ValueError(msg)
    return freqs, levels


def loudness_moore_glasberg_from_spectrum(
    components: NumericArrayLike,
    *,
    components_right: NumericArrayLike | None = None,
    field: Literal["free", "diffuse", "eardrum"] = "free",
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Presentation = "binaural",
) -> MooreGlasbergLoudness:
    """Moore-Glasberg loudness from a sinusoidal-component spectrum.

    Implements the exact spectral input of ISO 532-2:2017 clauses 5.2/5.4:
    the sound is specified as a set of discrete sinusoidal components, each a
    ``(frequency_Hz, level_dB_SPL)`` pair (levels re 20 uPa in the stated
    sound field).  Bands of noise can be represented by the equivalent set of
    closely spaced components of clause 5.3.

    :param components: ``(frequency_Hz, level_dB)`` pairs, as a sequence of
        pairs or an ``(n, 2)`` array.  An empty spectrum yields zero loudness.
    :param components_right: The spectrum at the right ear, in the same form,
        when the two ears hear different sounds; ``components`` is then the
        left ear's.  The two need not share frequencies or length, and an
        empty one is a silent ear.  ``None`` (default) leaves it to
        ``presentation`` whether the right ear hears ``components`` too.
    :param field: Listening condition setting the outer-ear transfer:
        ``"free"`` (frontal free field, default), ``"diffuse"`` (diffuse
        field) or ``"eardrum"`` (levels already specified at the tympanic
        membrane, e.g. a flat earphone, or a microphone in the ear canal
        close to it).
    :param eardrum_transfer_function: The difference in dB between the level at
        the tympanic membrane and the level given, as
        ``(frequency_Hz, difference_dB)`` pairs in ascending order of
        frequency, with ``field="eardrum"``: the response of an earphone that
        is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a
        head and torso simulator from the field to its microphone (clause
        7.2.5).
        A recording made with a simulator holds that response already, and
        needs at most the correction from its microphone to the eardrum of an
        average adult.  It acts at both ears, interpolated linearly over
        frequency and held beyond the ends (clause 7.2.6).  ``None`` (default)
        is a difference of zero.
    :param presentation: ``"binaural"`` (default: both ears hear the sound,
        each its own with ``components_right``), ``"diotic"`` (the same sound
        at both ears) or ``"monaural"`` (one ear only).
    :return: A :class:`MooreGlasbergLoudness`.
    :raises ValueError: if a spectrum is not a list of pairs of finite numbers
        with positive frequencies, ``components_right`` comes with a
        ``presentation`` other than ``"binaural"``, or
        ``eardrum_transfer_function`` with a ``field`` other than ``"eardrum"``.
    :raises TypeError: if ``field`` or ``presentation`` is not a text, or
        ``components``, ``components_right`` or ``eardrum_transfer_function``
        holds a text or a value that is not a real number.

    A 1 kHz tone at 40 dB SPL in a free field presented binaurally yields
    1.000 sone / 40 phon by definition of the sone.
    """
    _validate_conditions(field, presentation)
    transfer = _as_transfer_function(eardrum_transfer_function, field)
    right = None
    if components_right is not None:
        _require_binaural(presentation, "components_right")
        right = _as_components(components_right, "components_right")
    return _result_from_components(
        _as_components(components), right, field, presentation, transfer
    )


def _third_octave_components(
    band_levels: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    r"""Sinusoidal-component representation of one-third-octave levels
    (clause 5.5).

    Each band is treated as flat between the edges
    :math:`f_\mathrm{m} \, 2^{\pm 1/6}` of its exact mid-band frequency
    :math:`f_\mathrm{m}`, so that the 29 bands neither overlap nor leave a
    gap.  It is replaced by equal components as close to
    10 Hz apart (1 Hz for nominal centre frequencies <= 125 Hz) as a whole
    number of them allows, the first half a spacing inside the lower edge as
    in the examples of clause 5.3.  The :math:`n` components of a band share
    its level, :math:`L_\mathrm{T} - 10 \log_{10} n` each, so the band keeps
    exactly the level the caller gave it.
    """
    freqs: list[NDArray[np.float64]] = []
    levels: list[NDArray[np.float64]] = []
    for nominal, exact, level in zip(
        _THIRD_OCTAVE_FREQ, _THIRD_OCTAVE_EXACT, band_levels, strict=True
    ):
        lower = exact / _THIRD_OCTAVE_EDGE
        width = exact * _THIRD_OCTAVE_EDGE - lower
        target = 1.0 if nominal <= _FINE_SPACING_MAX_CENTRE_HZ else 10.0
        count = round(width / target)
        freqs.append(lower + (np.arange(count) + 0.5) * (width / count))
        levels.append(np.full(count, level - 10.0 * math.log10(count)))
    return np.concatenate(freqs), np.concatenate(levels)


def _as_band_levels(
    band_levels: NumericArrayLike, name: str = "band_levels"
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """The components of 29 one-third-octave levels, validated by the caller's name."""
    levels = real_array(band_levels, name)
    if levels.ndim != 1 or levels.size != _N_THIRD_OCTAVE:
        msg = (
            f"'{name}' must contain exactly {_N_THIRD_OCTAVE} one-third-"
            f"octave band levels (25 Hz to 16 kHz), got shape {levels.shape}."
        )
        raise ValueError(msg)
    if not np.all(np.isfinite(levels)):
        msg = f"'{name}' must contain only finite values."
        raise ValueError(msg)
    return _third_octave_components(levels)


def loudness_moore_glasberg_from_third_octave(
    band_levels: NumericArrayLike,
    *,
    band_levels_right: NumericArrayLike | None = None,
    field: Literal["free", "diffuse", "eardrum"] = "free",
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Presentation = "binaural",
) -> MooreGlasbergLoudness:
    """Moore-Glasberg loudness from 29 one-third-octave band levels.

    Implements the practical spectral input of ISO 532-2:2017 clause 5.5: the
    sound is specified by the sound pressure levels in the 29 adjacent
    one-third-octave bands with nominal centre frequencies 25 Hz to 16 kHz
    (IEC 61260-1).  Each band is expanded into the equivalent set of
    sinusoidal components and the exact method is applied.

    :param band_levels: 29 band levels in dB SPL (re 20 uPa), 25 Hz..16 kHz.
    :param band_levels_right: The 29 band levels at the right ear, when the two
        ears hear different sounds; ``band_levels`` is then the left ear's.
        ``None`` (default) leaves it to ``presentation`` whether the right ear
        hears ``band_levels`` too.  A sound at one ear alone needs no second
        list: it is the ``"monaural"`` presentation.
    :param field: ``"free"`` (default), ``"diffuse"`` or ``"eardrum"``; levels
        measured in the ear canals close to the eardrum are ``"eardrum"``.
    :param eardrum_transfer_function: The difference in dB between the level at
        the tympanic membrane and the level given, as
        ``(frequency_Hz, difference_dB)`` pairs in ascending order of
        frequency, with ``field="eardrum"``: the response of an earphone that
        is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a
        head and torso simulator from the field to its microphone (clause
        7.2.5).
        A recording made with a simulator holds that response already, and
        needs at most the correction from its microphone to the eardrum of an
        average adult.  It acts at both ears, interpolated linearly over
        frequency and held beyond the ends (clause 7.2.6).  ``None`` (default)
        is a difference of zero.
    :param presentation: ``"binaural"`` (default: both ears hear the sound,
        each its own with ``band_levels_right``), ``"diotic"`` (the same sound
        at both ears) or ``"monaural"`` (one ear only).
    :return: A :class:`MooreGlasbergLoudness`.
    :raises ValueError: if a list does not hold 29 finite levels,
        ``band_levels_right`` comes with a ``presentation`` other than
        ``"binaural"``, or ``eardrum_transfer_function`` with a ``field`` other
        than ``"eardrum"``.
    :raises TypeError: if ``field`` or ``presentation`` is not a text, or
        ``band_levels``, ``band_levels_right`` or ``eardrum_transfer_function``
        holds a text or a value that is not a real number.
    """
    _validate_conditions(field, presentation)
    transfer = _as_transfer_function(eardrum_transfer_function, field)
    right = None
    if band_levels_right is not None:
        _require_binaural(presentation, "band_levels_right")
        right = _as_band_levels(band_levels_right, "band_levels_right")
    return _result_from_components(
        _as_band_levels(band_levels), right, field, presentation, transfer
    )


_SIGNAL_FLOOR_DB = 100.0  # discard bins > 100 dB below the spectral peak
_AUDIBLE_LO, _AUDIBLE_HI = 20.0, 20000.0  # component band retained (span of Table 1)


def _signal_components(
    pressure: NDArray[np.float64], fs: float
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    r"""Narrowband sinusoidal-component spectrum of a pressure signal.

    ISO 532-2:2017 is a spectrum-based method whose exact input (clauses
    5.2/5.4) is a set of discrete sinusoidal components ``(frequency, level)``.
    The natural representation of a recorded signal is therefore its narrowband
    (FFT) line spectrum: every FFT bin becomes one component at its own
    frequency with its calibrated sound pressure level re 20 uPa.  A pure tone
    then enters the excitation model (Formula 5, evaluated per component) as a
    single line at its frequency and level, as the standard's convention
    requires, rather than being smeared over a one-third-octave band.

    The single-sided power spectrum uses the power-preserving (Parseval)
    window normalisation :math:`\lvert X \rvert^2 / (N \sum w^2)` so that the
    summed bin powers equal the signal's mean square regardless of the
    window: a 1 kHz tone at 40 dB SPL yields 1.000 sone, the definitional
    anchor of the sone.
    Bins outside the audible range or more than ``_SIGNAL_FLOOR_DB`` below the
    spectral peak are dropped as inaudible.  A silent signal has no components.
    """
    n = pressure.size
    window = np.hanning(n)
    window_power = float(np.sum(window**2))
    if window_power <= 0.0 or not np.any(pressure):
        return np.empty(0, dtype=np.float64), np.empty(0, dtype=np.float64)
    spectrum = np.fft.rfft(pressure * window)
    freqs = np.fft.rfftfreq(n, d=1.0 / fs)
    # Single-sided mean-square contribution of each FFT bin (Parseval).
    power = np.abs(spectrum) ** 2 / (n * window_power)
    power[1:] *= 2.0
    levels = 10.0 * np.log10(np.maximum(power, 1e-300) / _P0**2)
    audible = (freqs >= _AUDIBLE_LO) & (freqs <= _AUDIBLE_HI)
    keep = audible & (levels > levels.max() - _SIGNAL_FLOOR_DB)
    return np.asarray(freqs[keep]), np.asarray(levels[keep])


def loudness_moore_glasberg(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    field: Literal["free", "diffuse", "eardrum"] = "free",
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Presentation = "binaural",
) -> MooreGlasbergLoudness:
    """Moore-Glasberg loudness of a calibrated stationary pressure signal.

    Convenience wrapper around
    :func:`loudness_moore_glasberg_from_spectrum`: the signal's narrowband
    (FFT) line spectrum is formed and each bin is passed to the exact
    sinusoidal-component method of ISO 532-2:2017 (clauses 5.2/5.4).  Because
    the model computes the excitation pattern per spectral component
    (Formula 5), a pure tone enters as a single line, so a calibrated 1 kHz
    tone at 40 dB SPL yields 1.000 sone / 40 phon (the definitional anchor),
    matching :func:`loudness_moore_glasberg_from_spectrum`.  The signal must be
    calibrated so that ``x`` is the instantaneous sound pressure in pascals.

    :param x: Calibrated pressure signal in pascals.  A 1-D signal is one
        sound, and ``presentation`` says which ears hear it; a recording of two
        channels, of shape ``(2, samples)``, is the sound at the left ear and
        the sound at the right ear (a bare array of shape ``(samples, 2)`` is
        taken too).  Accepts a
        :class:`phonometry.io.Signal`, which is where "calibrated" comes
        from without arithmetic: this model reads absolute levels, so an
        uncalibrated record is taken as if one digital unit were one
        pascal and the answer is wrong by however far that is from true.
    :param fs: Sampling rate in Hz (positive). Required for a bare array; a
        :class:`~phonometry.io.Signal` brings its own, and an explicit value
        that disagrees with it raises instead of silently winning.
    :param field: ``"free"`` (default), ``"diffuse"`` or ``"eardrum"``.  The
        first two add the outer ear to a recording made without the listener;
        for one made in the ear canals close to the eardrum, or with a head
        and torso simulator with ear canals, use ``"eardrum"``, or the outer
        ear is counted twice.
    :param eardrum_transfer_function: The difference in dB between the level at
        the tympanic membrane and the level given, as
        ``(frequency_Hz, difference_dB)`` pairs in ascending order of
        frequency, with ``field="eardrum"``: the response of an earphone that
        is not flat (clause 7.2.3), or, for levels of the undisturbed field, that of a
        head and torso simulator from the field to its microphone (clause
        7.2.5).
        A recording made with a simulator holds that response already, and
        needs at most the correction from its microphone to the eardrum of an
        average adult.  It acts at both ears, interpolated linearly over
        frequency and held beyond the ends (clause 7.2.6).  ``None`` (default)
        is a difference of zero.
    :param presentation: ``"binaural"`` (default: both ears hear the sound,
        each its own channel when there are two), ``"diotic"`` (the same sound
        at both ears) or ``"monaural"`` (one ear only).  The last two take one
        channel.
    :return: A :class:`MooreGlasbergLoudness`.
    :raises ValueError: if ``x`` has neither one channel nor two, is empty or
        holds a value that is not finite, if two channels come with a
        ``presentation`` other than ``"binaural"``, if
        ``eardrum_transfer_function`` comes with a ``field`` other than
        ``"eardrum"``, or if ``fs`` is not positive.
    :raises TypeError: if ``fs`` is not a single number, ``field`` or
        ``presentation`` is not a text, or ``x`` is a list of
        :class:`~phonometry.io.Signal` or ``x`` or
        ``eardrum_transfer_function`` holds a text or a value that is not a
        real number.
    """
    _validate_conditions(field, presentation)
    transfer = _as_transfer_function(eardrum_transfer_function, field)
    fs = resolve_fs(x, fs)
    left, right = read_ears(x, presentation=presentation)
    require_scalar(fs, "fs")
    if fs <= 0.0:
        msg = f"'fs' must be a positive sampling rate, got {fs!r}."
        raise ValueError(msg)
    rate = float(fs)
    return _result_from_components(
        _signal_components(left, rate),
        None if right is None else _signal_components(right, rate),
        field,
        presentation,
        transfer,
    )
