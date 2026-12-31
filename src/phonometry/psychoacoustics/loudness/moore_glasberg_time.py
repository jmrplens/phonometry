#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Time-varying loudness per ISO 532-3:2023 (Moore-Glasberg-Schlittenlacher).

Clean-room implementation of the time-varying loudness model of ISO 532-3:2023,
the extension of the stationary Moore-Glasberg method of ISO 532-2:2017 to
sounds whose loudness changes over time.  The procedure of Clause 7 turns a
calibrated pressure waveform into two time histories:

* the **short-term loudness** ``S'(t)`` in sone (clause 7.8), the momentary
  loudness of a short segment such as a spoken word or a musical note; and
* the **long-term loudness** ``S''(t)`` in sone (clause 7.9), the loudness of a
  longer segment such as a whole sentence or musical phrase.

The signal chain is:

* an FIR filter with the response of the outer and middle ear together
  (clause 7.2, Table 1);
* a running short-term spectrum of its output, computed from six parallel
  Hann-windowed FFTs whose segment durations (2, 4, 8, 16, 32 and 64 ms) trade
  temporal against spectral resolution, each contributing only its own
  frequency range, updated every 1 ms (clause 7.3);
* the level-dependent rounded-exponential excitation pattern of ISO 532-2
  sampled on the ERB-number grid from 1.75 Cam to 39 Cam in 0.25 Cam steps
  (clause 7.4, Formulae 1-6);
* the compressive transformation of excitation into instantaneous specific
  loudness ``N'(i)`` in sone/Cam (clause 7.5, Formulae 7-9, Tables 2-4, with
  :math:`C = 0.063` sone/Cam);
* an attack/release temporal smoothing of the specific loudness at every centre
  frequency to the short-term specific loudness (clause 7.6, Formulae 10-13);
* the across-frequency smoothing and binaural inhibition of ISO 532-2
  (clause 7.7, Formulae 14-17), and integration over the ERB-number scale to
  the short-term loudness of each ear and their binaural sum (clause 7.8);
* a slower attack/release temporal smoothing of the short-term loudness to the
  long-term loudness (clause 7.9, Formulae 18-21).

The loudness of a sound lasting up to about 5 s is well predicted by the
maximum of the long-term loudness (clause 7.9); this ``n_max`` and the
corresponding loudness level in phon (Table 5) are the headline results the
standard asks to report (clause 9).  A steady 1 kHz tone at 40 dB SPL presented
binaurally in a free field yields a long-term loudness of 1.000 sone (40 phon)
by definition of the sone; the additive spectral calibration of clause 7.3
(nominally +3.32 dB per component) is set so this anchor holds exactly.

**Table 1 and Table 5 between their rows.**  ISO 532-3 gives no rule for
reading Table 1 between its rows.  Clauses 7.2.1 to 7.2.3 say each transfer
function is the same as for ISO 532-2:2017, 7.3, where clause 7.2.6 reads the
table linearly in decibels over linear frequency, and the library takes that
reading.  The program published with the standard, which Annex A calls its
reference implementation, reads the rows with a cubic spline over the
logarithm of frequency.  At the rows the two agree, steady tones from 50 Hz
to 10 kHz within 0.5 % in sone from 50 dB up and within about 1 % at 30 dB.
Between them a pure tone reads, library minus program, in the free field +0.78
phon at 7.1 kHz and 50 dB, -1.46 phon at 13.2 kHz and 30 dB and +1.09 phon at
15.5 kHz and 70 dB; at the eardrum +0.91 phon at 7.1 kHz and 50 dB; in the
diffuse field +0.61 phon at 6.9 kHz and 50 dB; and a band of noise from 6.3 kHz
to 8 kHz at 60 dB, in the free field, +0.45 phon.  Clause 8 states an
uncertainty of 2.8 phon.  Below 100 Hz, where the rows stand 5 to 20 Hz apart
and the corners of the straight lines between them are sharper than the 128 ms
of the filter follow, the filter is designed again until it passes through each
row.  A tone held at 20 Hz or 25 Hz then reads within 1 % of the program, but
the loudness of the program swells while such a tone fades, because its filter
falls steeply below 20 Hz: with rise and fall times of 100 ms, a tone of 1 s at
20 Hz and 100 dB peaks 5.2 % below it, 0.63 phon, and one at 25 Hz and 90 dB
0.31 % below it.  Table 5 is read between its rows by a monotone
cubic in phon over lg N, so that a 1 kHz tone reads its own level, as clause
7.10 defines the table: within 0.09 phon from 5 dB to 120 dB, where straight
lines between the rows missed it by up to 0.23 phon; a louder tone reads the
120 phon of the last row.  The program published with the standard converts
with a finer table of its own, so no level the standard prints was read on
straight lines through the rows.  ``loudness_moore_glasberg`` keeps straight
lines through Table 5 of ISO 532-2, whose Annex B, the worked example of that
standard, was computed on them.

**Conformance mode for the sampling rate.**  Clause 5 states that the input
is sampled at 32 kHz and allows higher rates only with the MATLAB code of the
standard, which converts them to 32 kHz; clause 7.3 uses 2048-point FFTs,
64 ms long.  This implementation extends clause 5: it processes at the
**native sampling rate** and keeps the 64 ms, so the spectral lines stand
every 15.625 Hz at any rate and the longest Hann window is never truncated
(see ``test_low_freq_band_not_truncated_across_sample_rates``).  A tone of
60 dB from 63 Hz to 14 kHz reads within 0.05 % at 44.1 kHz and 0.12 % at
48 kHz of the same tone at 32 kHz.  The spectral calibration
``_SPECTRAL_CAL_DB`` was fixed against the 32 kHz anchor; at other rates the
Annex C.1 anchor reproduces with a 0.02 % cross-rate spread (a 0.5 s tone
reads ``n_max`` = 0.9927 / 0.9926 / 0.9926 at 32 / 44.1 / 48 kHz; a settled
tone 1.0000 / 0.9998 / 0.9999), far inside the standard's 2.8 phon expanded
uncertainty.  These values are pinned by the test suite; resample to 32 kHz
first if letter-of-standard processing is required.
"""

from __future__ import annotations

import functools
import math
from dataclasses import KW_ONLY, dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Literal, NamedTuple, overload

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.signal import oaconvolve

from ..._internal.ears import read_ears
from ..._internal.resolve import resolve_fs

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.signal import Signal
    from ..._internal.types import NumericArrayLike

from ..._internal.frozen import (
    OwnsArrays,
    given_repr,
    read_only,
    reduce_with_plain_rows,
)
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    real_array,
    real_number,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ...metrology import REFERENCE_VALUES
from .moore_glasberg import (
    _ROEX_D,
    _T1_FREQ,
    _T3_10LGG,
    _T3_ALPHA,
    Presentation,
    _as_transfer_function,
    _cochlea_levels,
    _erb_bandwidth,
    _fc_from_cam,
    _level_weights,
    _validate_conditions,
)

__all__ = [
    "MooreGlasbergTimeVaryingLoudness",
    "loudness_moore_glasberg_time",
]

# One entry per FFT window: (segment length, Hann window, sum of window^2,
# in-band bin indices, output slice into the per-frame level array, FFT
# length).
_Plan = tuple[int, "NDArray[np.float64]", float, "NDArray[np.intp]", slice, int]

# ---------------------------------------------------------------------------
# ERB-number grid (clause 7.4): i from 1.75 to 39 Cam in 0.25 Cam steps
# ---------------------------------------------------------------------------
_I_MIN, _I_MAX, _I_STEP = 1.75, 39.0, 0.25
_I_GRID = np.round(np.arange(_I_MIN, _I_MAX + _I_STEP / 2.0, _I_STEP), 4)
_FC_GRID = _fc_from_cam(_I_GRID)
_ERB_GRID = _erb_bandwidth(_FC_GRID)
_P51 = 4.0 * _FC_GRID / _ERB_GRID  # p_u and p_l(51 dB, fc) per filter
_PL51_1K = 4.0 * 1000.0 / _erb_bandwidth(np.array([1000.0]))[0]  # p_l(51 dB, 1 kHz)
_ROEX_G_MAX = 4.0  # Formula (4): drop upper-side components g > 4 (clause 7.4)

# ---------------------------------------------------------------------------
# Reference threshold, cochlear gain and specific-loudness parameters
# (clause 7.5, Tables 2-4).  These constants DIFFER from ISO 532-2.
# ---------------------------------------------------------------------------
# Table 2: centre frequency, excitation level at threshold [dB], 10 lg G [dB].
_T2_FREQ = np.array(
    [50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 750, 800, 1000],
    dtype=np.float64,
)
_T2_LE_THR = np.array(
    [
        28.18,
        23.90,
        19.20,
        15.68,
        12.67,
        10.09,
        8.08,
        6.30,
        5.30,
        4.50,
        3.63,
        3.63,
        3.63,
        3.63,
        3.63,
    ],
    dtype=np.float64,
)
_T2_10LGG = np.array(
    [
        -24.55,
        -20.27,
        -15.57,
        -12.05,
        -9.04,
        -6.46,
        -4.45,
        -2.67,
        -1.67,
        -0.87,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
    ],
    dtype=np.float64,
)
# Table 4: parameter A as a function of 10 lg G [dB] (0.5 dB grid, -25..0).
_T4_10LGG = np.round(np.arange(-25.0, 0.0 + 0.25, 0.5), 3)
_T4_A = np.array(
    [
        8.7923,
        8.6584,
        8.5245,
        8.3906,
        8.2567,
        8.1324,
        8.0095,
        7.8866,
        7.7637,
        7.6408,
        7.5179,
        7.4268,
        7.3366,
        7.2468,
        7.1562,
        7.0661,
        6.9759,
        6.8857,
        6.7984,
        6.7153,
        6.6322,
        6.5420,
        6.4518,
        6.3616,
        6.2714,
        6.1834,
        6.1002,
        6.0169,
        5.9336,
        5.8504,
        5.7671,
        5.6998,
        5.6328,
        5.5705,
        5.5082,
        5.4459,
        5.3837,
        5.3214,
        5.2591,
        5.1969,
        5.1346,
        5.0806,
        5.0287,
        4.9768,
        4.9249,
        4.8730,
        4.8211,
        4.7692,
        4.7173,
        4.6654,
        4.6135,
    ],
    dtype=np.float64,
)

_C_SONE = 0.063  # calibration constant C of Formula (7) [sone/Cam]
_ALPHA_HF = 0.2  # exponent alpha for fc >= 500 Hz (clause 7.5.4)
_E_THRQ_HF = 2.307  # E_THRQ/E0 for fc >= 500 Hz (L_E = 3.63 dB, clause 7.5.2)
_A_HF = 2.0 * _E_THRQ_HF  # A = 2 * E_THRQ/E0 for fc >= 500 Hz (clause 7.5.4)
_E_HIGH_LEVEL = 1e10  # E/E0 bound of the high-level Formula (9) (clause 7.5)
_HF_MIN_FC_HZ = 500.0  # _HF parameters apply for fc >= this (clauses 7.5.2/7.5.4)

# Precomputed per-filter specific-loudness parameters (fixed by the grid).
_HIGH = _FC_GRID >= _HF_MIN_FC_HZ
_G_LIN = np.ones(_FC_GRID.size)
_ALPHA = np.full(_FC_GRID.size, _ALPHA_HF)
_A_PAR = np.full(_FC_GRID.size, _A_HF)
_E_THR = np.full(_FC_GRID.size, _E_THRQ_HF)
if np.any(~_HIGH):
    _fc_low = _FC_GRID[~_HIGH]
    _le_thr = np.interp(_fc_low, _T2_FREQ, _T2_LE_THR)
    _lg_g = np.interp(_fc_low, _T2_FREQ, _T2_10LGG)
    _E_THR[~_HIGH] = np.power(10.0, _le_thr / 10.0)
    _G_LIN[~_HIGH] = np.power(10.0, _lg_g / 10.0)
    _ALPHA[~_HIGH] = np.interp(_lg_g, _T3_10LGG, _T3_ALPHA)
    _A_PAR[~_HIGH] = np.interp(_lg_g, _T4_10LGG, _T4_A)
_A_POW_ALPHA = np.power(_A_PAR, _ALPHA)

# ---------------------------------------------------------------------------
# Temporal integration time constants (clauses 7.6 and 7.9)
# ---------------------------------------------------------------------------
_ALPHA_A = 0.045  # short-term attack constant (Formula 10/11), T_a ~ 21.7 ms
_ALPHA_R = 0.033  # short-term release constant (Formula 12/13), T_r ~ 29.8 ms
_ALPHA_AL = 0.01  # long-term attack constant (Formula 18/19), T_al ~ 99.5 ms
_ALPHA_RL = 0.00133  # long-term release constant (Formula 20/21), T_rl ~ 751 ms

# ---------------------------------------------------------------------------
# Across-frequency smoothing and binaural inhibition (clause 7.7, Formulae 14-17)
# The kernel is broadly tuned (B = 0.08) on the 0.25 Cam grid.  It decides the
# inhibition between ears that hear different frequencies; for diotic or
# monaural inputs the two smoothed patterns are proportional, so the inhibition
# factor is uniform and independent of it, as in every signal of the annexes.
# ---------------------------------------------------------------------------
_INH_B = 0.08
_INH_THETA = 1.5978
# Formula (14)/(15): Di runs in 0.25 Cam steps over +/-18 Cam; the Gaussian
# weight is exp(-(B*Di)^2) with Di the ERB-number offset in Cam and B = 0.08.
# The limits printed under the sums, max[-18, (i-1.75)] to min[18, (39-i)],
# belong to neither sign of Di in N'(i-Di) and leave no term at all from 20 Cam
# up; the sum runs, as the text below the formulae says, over every N' between
# 1.75 and 39 Cam that lies within 18 Cam of i.
_INH_TAPS = np.arange(-72, 73)  # 0.25 Cam steps, +/-18 Cam (Formula 14)
_INH_KERNEL = np.exp(-((_INH_B * (_INH_TAPS * _I_STEP)) ** 2))
_EPS = 1e-13  # additive constant of clause 7.7 (avoids division by zero)

# ---------------------------------------------------------------------------
# Outer and middle ear (clause 7.2.1): one FIR filter for both
# ---------------------------------------------------------------------------
# The standard filters with 4097 coefficients at 32 kHz; at another rate the
# filter keeps that duration.
_FIR_SPAN_S = 4096 / 32000
# Transform the filter is designed on, in lengths of the filter.  With Table 1
# its response no longer moves by more than 0.01 dB when this doubles.
_FIR_DESIGN_LENGTHS = 16
# Below this frequency the rows of Table 1 stand 5 to 20 Hz apart, and the
# corners of the straight lines between them are sharper than 128 ms follow;
# the filter is designed again until it passes through them.  From here up it follows the rows within 0.012 dB at once.
_HELD_BELOW_HZ = 100.0
_HELD_TOLERANCE_DB = 1e-6  # largest miss at a held row
_HELD_MAX_DESIGNS = 30  # 7 to 15 designs reach the tolerance with Table 1
# Complex values held at once to score a design at the rows, 16 MiB: Table 1
# alone has about 340 frequencies below 100 Hz, scored in one part; the many
# rows a measured transfer function may hold are scored in parts.
_HELD_PART_VALUES = 1 << 20

# ---------------------------------------------------------------------------
# Running short-term spectrum (clause 7.3): six FFTs / windows / ranges
# ---------------------------------------------------------------------------
_FFT_SPAN_S = 0.064  # 2048 points at 32 kHz: one line every 15.625 Hz
_FRAME_MS = 1.0  # T0 = 1 ms frame interval
# Segment durations [s] and the lines [first, last) each one contributes, for
# the ranges that meet at 20, 80, 500, 1250, 2540, 4050 and 15 000 Hz.  Those
# limits are not multiples of the line spacing, and the clause does not say
# which segment a line next to one belongs to.  A range begins here at the last
# line not above its lower limit, as in the program published with the
# standard: the line at 78 Hz comes from the 32 ms segment.  Taken from the
# 64 ms one, the 100 Hz tone of Annex C.1.4 reads 27.7 phon where the annex
# prints 28.2.
_WINDOWS: tuple[tuple[float, int, int], ...] = (
    (0.064, 1, 5),
    (0.032, 5, 32),
    (0.016, 32, 80),
    (0.008, 80, 162),
    (0.004, 162, 259),
    (0.002, 259, 961),
)
# Additive spectral calibration (clause 7.3): nominally +3.32 dB per component
# to offset the Hann-window loss; with the energy-preserving (Parseval) per-bin
# normalisation used here it is set so a steady 1 kHz tone at 40 dB SPL, binaural
# in a free field, yields 1.000 sone, which is how the standard derives the
# 3.32 dB.  In the terms of the clause, with its 4.26 dB of window loss, this
# value is 3.30 dB; in the normalisation of the program published with the
# standard, for the 16 ms window that carries the 1 kHz anchor, 3.31 dB.
_SPECTRAL_CAL_DB = -0.9566
# Reference sound pressure [Pa], 20 uPa (ISO 1683:2015 Table 1).
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value
# A line this far below the reference excitation is dropped for speed.  All the
# lines of a frame at this level would add up to -30 dB, where the excitation at
# threshold is 3.63 dB or more (Table 2).
_INAUDIBLE_DB = -60.0

# ---------------------------------------------------------------------------
# Loudness-level relationship (clause 7.10, Table 5) - DIFFERS from ISO 532-2.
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
        0.002,
        0.004,
        0.006,
        0.014,
        0.025,
        0.066,
        0.138,
        0.252,
        0.422,
        0.664,
        1.00,
        1.46,
        2.09,
        2.95,
        4.11,
        5.71,
        7.92,
        11.0,
        15.4,
        21.7,
        31.1,
        44.7,
        64.8,
        94.3,
        138.0,
        205.0,
        306.0,
    ],
    dtype=np.float64,
)


def _table_5_reading(
    sone: NDArray[np.float64], phon: NDArray[np.float64]
) -> PchipInterpolator:
    """The loudness level between the rows of Table 5, phon over lg N.

    Table 5 of ISO 532-3:2023 (clause 7.10) prints rows and no rule between
    them, and the standard defines what the rows sample: the loudness level of
    a sound is the level of the 1 kHz tone, binaural in a free field, that is
    as loud (clause 3.8), so a 1 kHz tone has to read its own level, as clause
    7.10 says.  The rows are read with a monotone piecewise-cubic Hermite
    interpolant (PCHIP) of the loudness level over the logarithm of the
    loudness.  It passes through every printed row, stays monotone, and gives
    a 1 kHz tone its own level within 0.09 phon from 5 dB to 120 dB, where a
    straight line between the rows misses it by up to 0.23 phon (at 11.9 dB);
    from 120 dB up the tone reads the 120 phon of the last row.  The
    program published with ISO 532-3 converts with a table of its own, every
    0.1 phon, so no level the standard prints was read on straight lines
    through the printed rows; of the two readings the cubic is the closer to
    that table, within 0.10 phon from 10 to 20 phon where straight lines leave
    0.24.  Below 5 phon the first rows are printed to one or two significant
    figures, as the note to clause 7.10 says, and the tone misses its level by
    more: about 0.6 phon at 2.2 dB.

    ISO 532-2:2017 keeps straight lines through its own Table 5
    (``loudness_moore_glasberg``): the levels its Annex B prints, the worked
    example of that standard, were computed on straight lines, and a cubic
    would move some of them off their last printed digit.
    """
    return PchipInterpolator(np.log10(sone), phon)


def _read_table_5(
    loudness: NDArray[np.float64], reading: PchipInterpolator
) -> NDArray[np.float64]:
    """Loudness level L_N in phon of each loudness N in sone, through Table 5.

    ``reading`` is Table 5 as :func:`_table_5_reading` reads it.  A loudness
    of zero or less is 0 phon.  Beyond the ends of the table the level is held
    at the first row and at the last: the table ends at 120 phon, so the level
    saturates silently there while the loudness keeps growing.  The standard
    marks that range as not validated; a caller who needs a warning checks the
    loudness.
    """
    out = np.zeros_like(loudness)
    positive = loudness > 0.0
    lg = np.clip(np.log10(loudness[positive]), reading.x[0], reading.x[-1])
    out[positive] = reading(lg)
    return out


_T5_READING = _table_5_reading(_T5_SONE, _T5_PHON)


@dataclass(frozen=True)
class MooreGlasbergTimeVaryingLoudness(OwnsArrays):
    """Result of an ISO 532-3:2023 time-varying loudness calculation.

    ``times`` is the frame time axis in seconds (1 ms spacing, clause 7.3).
    ``short_term_loudness`` and ``long_term_loudness`` are the binaural
    short-term ``S'(t)`` (clause 7.8) and long-term ``S''(t)`` (clause 7.9)
    loudness traces in sone; ``short_term_loudness_level`` and
    ``long_term_loudness_level`` are the corresponding loudness levels in phon
    (Table 5).  ``n_max`` is the maximum of the long-term loudness (sone), the
    predictor of the loudness of sounds up to about 5 s (clause 7.9), and
    ``loudness_level_max`` the phon value it maps to.  ``percentiles`` gives the
    long-term-loudness values (sone) exceeded for the stated fraction of the
    whole trace, silence included (e.g. ``percentiles[5]`` is the loudness
    exceeded 5 % of the time); the standard itself reports only the peak long-term loudness
    (clause 9), the percentiles are provided as a convenience.  ``field`` and
    ``presentation`` echo the listening conditions.

    ``short_term_loudness_left``, ``short_term_loudness_right``,
    ``long_term_loudness_left`` and ``long_term_loudness_right`` are the same
    two traces for each ear, in sone, when the recording had two channels.
    They are taken after binaural inhibition, so at every frame the two ears
    add up to the trace of the sound.  Their maxima need not add up to
    ``n_max``: the two ears may peak at different times.  The standard states
    a loudness level only for a sound heard with both ears, so there is none
    per ear.  With one channel they are ``None``: each ear has half of the
    loudness of a binaural or diotic sound, and one ear all of a monaural one.

    ``eardrum_transfer_function`` is the transfer function the caller gave, as
    rows of frequency in Hz and the difference in dB between the level at the
    tympanic membrane and the level given, or ``None``.

    :ivar presentation: One of ``"binaural"``, ``"diotic"`` or ``"monaural"``.
    """

    times: NDArray[np.float64]
    short_term_loudness: NDArray[np.float64]
    long_term_loudness: NDArray[np.float64]
    short_term_loudness_level: NDArray[np.float64]
    long_term_loudness_level: NDArray[np.float64]
    n_max: float
    loudness_level_max: float
    percentiles: Mapping[float, float]
    field: Literal["free", "diffuse", "eardrum"]
    presentation: Presentation
    _: KW_ONLY
    short_term_loudness_left: NDArray[np.float64] | None = None
    short_term_loudness_right: NDArray[np.float64] | None = None
    long_term_loudness_left: NDArray[np.float64] | None = None
    long_term_loudness_right: NDArray[np.float64] | None = None
    eardrum_transfer_function: NDArray[np.float64] | None = None

    _display_units: ClassVar[Mapping[str, str]] = MappingProxyType(
        {
            "short_term_loudness": "sone",
            "long_term_loudness": "sone",
            "n_max": "sone",
            "percentiles": "sone",
            "short_term_loudness_left": "sone",
            "short_term_loudness_right": "sone",
            "long_term_loudness_left": "sone",
            "long_term_loudness_right": "sone",
        }
    )

    def __post_init__(self) -> None:
        """Reject traces that do not share the frame axis they are drawn on.

        The frame axis is the only thing that says when any sample happened,
        and the chart pairs it with the short-term and the long-term traces to
        draw them, so a trace of another length stops the figure with a
        matplotlib complaint about a first dimension rather than anything
        naming the field, and it stops the figure only when someone draws it, while
        ``n_max`` and the percentiles quoted from that trace were taken over
        the whole of it either way.

        The two loudness levels are held to the same length for a plainer
        reason: neither is ever drawn. Each is its own trace mapped phon by
        phon through Table 5, so one of another length is read as though it
        still were, reporting at every index the level of a different instant,
        with nothing anywhere to catch it.

        The two headline scalars are then held to the trace they summarise.
        ``n_max`` is the maximum of the long-term loudness and nothing else
        (clause 7.9), and ``loudness_level_max`` is that one value carried
        through Table 5; clause 9 f) and h) ask for the pair and for the trace
        beneath it in the same report. The figure prints both in its title and
        rules a dashed line across the axes at ``n_max``, so a pair that
        contradicts its own column does not merely mislabel the chart: the
        line is drawn wherever the wrong number says, the y-axis is stretched
        to reach it, and the long-term trace the title claims to summarise is
        flattened against the bottom of a plot that reports a peak it never
        attained.

        Neither comparison can stand on its own, because both pass vacuously
        on a value that is not a loudness at all. ``n_max`` is therefore
        pinned first as a finite, non-negative sone value, exactly as the
        steady-state ``MooreGlasbergLoudness`` of ISO 532-2 pins the total it
        reports the same way: an all-infinite trace restates its own infinite
        maximum, and :func:`_loudness_level` reads flat off both ends of
        Table 5, so ``inf`` sone states 120.0 phon and every negative sone
        states 0.0 phon, each pair agreeing with itself while the title
        prints ``N = inf sone`` over a plot with no finite peak to draw. A
        NaN escapes the other way, comparing equal to nothing at all. The
        producer emits none of these: the trace is a maximum of non-negative
        loudnesses and no entry point admits a non-finite input.

        Both comparisons allow a billionth so a caller who recomputed the peak
        or re-read Table 5 along another floating-point path is not refused
        over the last bit.

        The traces of the two ears are halves of one statement, so they come
        together, and frame by frame they add up to the loudness of the sound
        (clauses 7.8 and 7.9).

        :raises ValueError: if a trace or a level curve disagrees with the
            frame axis, if ``n_max`` is not a finite non-negative sone value
            or is not the maximum of ``long_term_loudness``, if
            ``loudness_level_max`` is not ``n_max`` through Table 5, or if the
            traces of one ear come without the other's, with a
            ``presentation`` other than ``"binaural"``, hold a negative value
            or do not add up to the trace of the sound, or if
            ``eardrum_transfer_function`` is not rows of two in ascending order
            of frequency, with ``field="eardrum"``.
        :raises TypeError: if ``n_max`` is not a single number, or
            ``eardrum_transfer_function`` holds a value that is not a real
            number.
        """
        require_ranks(
            self,
            times=1,
            short_term_loudness=1,
            long_term_loudness=1,
            short_term_loudness_level=1,
            long_term_loudness_level=1,
            short_term_loudness_left=1,
            short_term_loudness_right=1,
            long_term_loudness_left=1,
            long_term_loudness_right=1,
            eardrum_transfer_function=2,
        )
        require_same_length(
            self,
            "times",
            "short_term_loudness",
            "long_term_loudness",
            "short_term_loudness_level",
            "long_term_loudness_level",
            "short_term_loudness_left",
            "short_term_loudness_right",
            "long_term_loudness_left",
            "long_term_loudness_right",
            axis="frame",
        )
        _as_transfer_function(self.eardrum_transfer_function, self.field)
        require_scalar(self.n_max, "n_max")
        if not math.isfinite(self.n_max) or self.n_max < 0.0:
            msg = (
                "MooreGlasbergTimeVaryingLoudness: 'n_max' must be a finite, "
                "non-negative peak long-term loudness in sone; got "
                f"{self.n_max!r}."
            )
            raise ValueError(msg)
        long_term = real_array(self.long_term_loudness, "long_term_loudness")
        peak = float(long_term.max()) if long_term.size else 0.0
        if not math.isclose(self.n_max, peak, rel_tol=0.0, abs_tol=1e-9):
            msg = (
                "MooreGlasbergTimeVaryingLoudness: 'n_max' must be the maximum "
                "of 'long_term_loudness', the peak long-term loudness "
                f"ISO 532-3 reports; got {self.n_max!r} where the trace peaks "
                f"at {peak!r}."
            )
            raise ValueError(msg)
        phon = float(_loudness_level(self.n_max))
        if not math.isclose(self.loudness_level_max, phon, rel_tol=0.0, abs_tol=1e-9):
            msg = (
                "MooreGlasbergTimeVaryingLoudness: 'loudness_level_max' must be "
                "'n_max' through the Table 5 sone-to-phon relationship; got "
                f"{self.loudness_level_max!r} where 'n_max' {self.n_max!r} maps "
                f"to {phon!r}."
            )
            raise ValueError(msg)
        self._check_ears()
        object.__setattr__(
            self, "percentiles", MappingProxyType(dict(self.percentiles))
        )

    def _check_ears(self) -> None:
        """Hold the traces of the two ears to the traces of the sound."""
        ears = (
            self.short_term_loudness_left,
            self.short_term_loudness_right,
            self.long_term_loudness_left,
            self.long_term_loudness_right,
        )
        missing = sum(trace is None for trace in ears)
        if missing == len(ears):
            return
        if missing:
            msg = (
                "MooreGlasbergTimeVaryingLoudness: the short-term and the "
                "long-term loudness of the left and of the right ear come "
                f"together; {missing} of the four traces are missing."
            )
            raise ValueError(msg)
        if self.presentation != "binaural":
            msg = (
                "MooreGlasbergTimeVaryingLoudness: 'presentation' must be "
                "'binaural' when the loudness of each ear is given; got "
                f"{given_repr(self.presentation)}."
            )
            raise ValueError(msg)
        for name in ("short_term_loudness", "long_term_loudness"):
            left = real_array(getattr(self, f"{name}_left"), f"{name}_left")
            right = real_array(getattr(self, f"{name}_right"), f"{name}_right")
            total = real_array(getattr(self, name), name)
            if np.any(left < 0.0) or np.any(right < 0.0):
                msg = (
                    f"MooreGlasbergTimeVaryingLoudness: '{name}_left' and "
                    f"'{name}_right' must not be negative in any frame."
                )
                raise ValueError(msg)
            if not np.allclose(left + right, total, rtol=1e-9, atol=1e-9):
                msg = (
                    f"MooreGlasbergTimeVaryingLoudness: '{name}_left' and "
                    f"'{name}_right' must add up to '{name}' in every frame."
                )
                raise ValueError(msg)

    def __reduce__(self) -> tuple[Any, tuple[type, dict[str, Any]]]:
        """Travel with a plain dictionary, which pickles; it is wrapped again on arrival."""
        return reduce_with_plain_rows(self)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the short-term and long-term loudness against time.

        A result with two ears adds the long-term loudness of each.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.  See :mod:`phonometry._plot.psychoacoustics`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.psychoacoustics import plot_moore_glasberg_time_loudness

        return plot_moore_glasberg_time_loudness(
            self, ax=ax, language=check_language(language), **kwargs
        )


# ---------------------------------------------------------------------------
# Per-frame signal chain
# ---------------------------------------------------------------------------


class _AuditoryFilters(NamedTuple):
    """What the filters of clause 7.4 keep from one frame to the next.

    The lines of the spectrum stand at the same frequencies in every frame, and
    only the skirt below a centre frequency depends on the level.  ``upper``
    holds the weights of the lines above each centre, one row per filter.  The
    pairs of a filter and a line not above its centre are listed one by one:
    the row and the column of each, its normalised distance ``g`` and the slope
    ``p_l(51, fc)`` of its filter.
    """

    upper: NDArray[np.float64]
    rows: NDArray[np.intp]
    columns: NDArray[np.intp]
    g: NDArray[np.float64]
    slope: NDArray[np.float64]


def _auditory_filters(freqs: NDArray[np.float64]) -> _AuditoryFilters:
    """The filters of every ERB number for lines at ``freqs`` (clause 7.4)."""
    g = np.abs(freqs - _FC_GRID[:, None]) / _FC_GRID[:, None]
    above = freqs > _FC_GRID[:, None]
    pg = _P51[:, None] * g
    upper = np.where(above & (g <= _ROEX_G_MAX), (1.0 + pg) * np.exp(-pg), 0.0)
    rows, columns = np.nonzero(~above)
    return _AuditoryFilters(upper, rows, columns, g[rows, columns], _P51[rows])


def _excitation(
    filters: _AuditoryFilters,
    power: NDArray[np.float64],
    x_source: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Excitation ratio E/E0 at every ERB-number filter (clause 7.4).

    ``power`` is the power of every line re E0, zero for one that is not heard,
    and ``x_source`` the level X of the input around each of them.  Each filter
    is the level-dependent rounded-exponential (roex) filter of ISO 532-2
    (Formulae 2-5): the upper skirt slope is level independent while the lower
    skirt broadens with the level X of the component it filters.
    """
    heard = power[filters.columns] > 0.0
    rows, columns = filters.rows[heard], filters.columns[heard]
    p_lower = filters.slope[heard] * (
        1.0 - _ROEX_D / _PL51_1K * (x_source[columns] - 51.0)
    )
    pg = np.clip(p_lower, 0.1, 1e4) * filters.g[heard]
    below = (1.0 + pg) * np.exp(-pg) * power[columns]
    total = np.bincount(rows, weights=below, minlength=_FC_GRID.size)
    return np.asarray(filters.upper @ power + total, dtype=np.float64)


def _specific_loudness(excitation: NDArray[np.float64]) -> NDArray[np.float64]:
    r"""Instantaneous specific loudness N'(i) in sone/Cam (clause 7.5).

    Applies the compressive transformation of Formulae (7)-(9) with the
    ISO 532-3 constants (:math:`C = 0.063`, Tables 2-4,
    :math:`E_\mathrm{THRQ}/E_0 = 2.307` for
    fc >= 500 Hz): the near-threshold Formula (8) below :math:`E_\mathrm{THRQ}/E_0`
    and the high-level Formula (9) above :math:`E/E_0 = 10^{10}`.
    """
    n_spec = np.zeros(_FC_GRID.size, dtype=np.float64)
    active = excitation > 0.0
    e = excitation[active]
    core = (
        np.power(_G_LIN[active] * e + _A_PAR[active], _ALPHA[active])
        - _A_POW_ALPHA[active]
    )
    values = _C_SONE * core
    below = e < _E_THR[active]
    factor = np.power(2.0 * e / (e + _E_THR[active]), 1.5)
    values = np.where(below, _C_SONE * factor * core, values)
    very_high = e > _E_HIGH_LEVEL
    values = np.where(very_high, _C_SONE * np.power(e / 1.0707, 0.2), values)
    n_spec[active] = values
    return n_spec


def _smooth(pattern: NDArray[np.float64]) -> NDArray[np.float64]:
    """Broadly tuned across-frequency smoothing (clause 7.7, Formulae 14/15)."""
    smoothed = np.zeros_like(pattern)
    n = pattern.size
    for offset, weight in zip(_INH_TAPS, _INH_KERNEL, strict=True):
        src_lo = max(0, offset)
        src_hi = min(n, n + offset)
        dst_lo = max(0, -offset)
        dst_hi = min(n, n - offset)
        smoothed[dst_lo:dst_hi] += weight * pattern[src_lo:src_hi]
    return smoothed


def _long_term_loudness(short_term: float, previous: float) -> float:
    """Long-term loudness of one ear in a frame (clause 7.9, Formulae 18-21).

    ``previous`` is that of the frame before: the attack coefficient applies
    when the short-term loudness is above it, the release one otherwise.
    """
    alpha = _ALPHA_AL if short_term > previous else _ALPHA_RL
    return alpha * short_term + (1.0 - alpha) * previous


def _short_term_loudness(
    stsl_l: NDArray[np.float64], stsl_r: NDArray[np.float64]
) -> tuple[float, float]:
    """Short-term loudness of each ear with binaural inhibition (clauses 7.7/7.8).

    ``stsl_*`` are the (temporally smoothed) short-term specific loudness
    patterns of the two ears.  Returns ``(S'_left, S'_right)``; their sum is the
    binaural short-term loudness.  A silent contralateral ear yields an
    inhibition factor of unity, so a monaural presentation reduces to the
    single-ear loudness.
    """
    left_sm = _smooth(stsl_l) + _EPS
    right_sm = _smooth(stsl_r) + _EPS
    ratio_l = np.clip(right_sm / left_sm, 0.0, 700.0)
    ratio_r = np.clip(left_sm / right_sm, 0.0, 700.0)
    inh_l = 2.0 / (1.0 + (1.0 / np.cosh(ratio_l)) ** _INH_THETA)
    inh_r = 2.0 / (1.0 + (1.0 / np.cosh(ratio_r)) ** _INH_THETA)
    s_left = float(np.sum(stsl_l / inh_l) * _I_STEP)
    s_right = float(np.sum(stsl_r / inh_r) * _I_STEP)
    return s_left, s_right


@overload
def _loudness_level(loudness: float) -> float: ...


@overload
def _loudness_level(loudness: NDArray[np.float64]) -> NDArray[np.float64]: ...


def _loudness_level(
    loudness: NDArray[np.float64] | float,
) -> NDArray[np.float64] | float:
    """Loudness level L_N in phon from loudness N in sone (clause 7.10, Table 5).

    Table 5 is read between its rows by the monotone cubic of
    :func:`_table_5_reading`, which gives a 1 kHz tone its own level within
    0.09 phon from 5 dB to 120 dB, as clause 7.10 defines the table, and is
    held at its first and last rows beyond them (:func:`_read_table_5`).
    """
    values = real_array(loudness, "loudness")
    return as_float_or_array(_read_table_5(values, _T5_READING), like=(loudness,))


# ---------------------------------------------------------------------------
# Outer and middle ear (clause 7.2)
# ---------------------------------------------------------------------------


def _ear_filter(
    fs: float, field: str, transfer: NDArray[np.float64] | None = None
) -> NDArray[np.float64]:
    """Impulse response of the outer and middle ear together (clause 7.2.1).

    A minimum-phase FIR filter with the magnitude of Table 1, or of the middle
    ear and the rows of ``transfer`` (clause 7.2.5 e), and the duration
    of the standard's 4097 coefficients at 32 kHz.  Clause 7.2 gives no phase;
    minimum phase is the one that delays the sound least, and the one the
    program published with the standard uses.  It is built from the cepstrum
    of the wanted magnitude, whose causal half is the logarithm of the
    minimum-phase spectrum.

    ISO 532-3 gives no rule for Table 1 between its rows.  Clauses 7.2.1 to
    7.2.3 say each transfer function is the same as for ISO 532-2:2017, 7.3,
    and there clause 7.2.6 reads the table linearly in decibels over linear
    frequency; the library takes that reading, the one its ISO 532-2 functions
    use on the same table.  The program published with ISO 532-3, which
    Annex A calls its reference implementation, reads the rows with a cubic
    spline over the logarithm of frequency instead.  At the rows the two
    agree, steady tones from 50 Hz to 10 kHz within 0.5 % in sone (0.1 phon)
    from 50 dB up, and within about 1 % at 30 dB; between them a pure tone,
    library minus program, reads in the free field +0.78 phon (+5.9 %) at
    7.1 kHz and 50 dB, -1.46 phon (-18.7 %) at 13.2 kHz and 30 dB and
    +1.09 phon (+13.3 %) at 15.5 kHz and 70 dB; at the eardrum, at 50 dB,
    +0.91 phon at 7.1 kHz and +0.70 phon at 2.24 kHz; in the diffuse field
    +0.61 phon at 6.9 kHz and 50 dB and +0.36 phon at 1.79 kHz and 40 dB; and
    a band of noise from 6.3 to 8 kHz at 60 dB, in the free field, +0.45 phon.
    Clause 8 states 2.8 phon.

    Below 100 Hz the rows of Table 1 stand 5 to 20 Hz apart, and the corners
    of the straight lines between them are sharper than 128 ms follow: the
    filter designed on those lines misses the rows by up to 0.35 dB (20 Hz)
    and 0.27 dB (25 Hz).  So there the target is moved, row by row, by what
    the filter misses, and designed again until every row below 100 Hz holds
    within 1e-6 dB, the rows of ``transfer`` with those of Table 1.  Between
    the rows of Table 1 the filter then leaves the straight line by up to
    0.38 dB (25 to 31.5 Hz), where the first design left it by up to 0.35 dB;
    nothing from 100 Hz up moves.  The program's filter stands within 0.06 dB
    of the table at those rows, and while a tone holds the short-term loudness
    is 0.9 % below the program at 20 Hz and 100 dB and 1.0 % above it at 25 Hz
    and 90 dB.  The peak long-term loudness adds what the end of the tone does:
    the program's filter falls steeply below 20 Hz, and its short-term loudness
    swells while the tone fades.  With tones of 1 s and rise and fall times of
    100 ms, the one of 25 Hz peaks 0.31 % below the program, where it peaked
    3.7 % below, and the one of 20 Hz goes from 0.95 % to 5.2 % below it: the
    first design read the row of 20 Hz 0.35 dB too high, which made up for the
    swell by accident.  With times of 0.5 s that tone is 0.7 % below.  Between
    the two rows the program's filter stands up to 0.46 dB above this one, at
    21 Hz.

    Rows of ``transfer`` that 128 ms cannot resolve, such as a ripple of a few
    decibels every 5 Hz or a dip a few hertz wide, cannot all hold.  The
    design kept is then, of the first and those after it, the one that
    departs least from the straight lines between the rows below 100 Hz, the
    rows included, and it can still miss them by decibels: 2.1 dB for a dip
    of 6 dB, 4 Hz wide, at 62 Hz.  The design that missed the rows least
    would leave the response between them further from those lines than the
    first design did, 4.7 dB at 56.5 Hz for that dip.

    Without ``transfer`` the filter of each rate and field is designed once and
    kept.
    """
    if transfer is None:
        return _table_1_filter(fs, field)
    return _held_filter(fs, field, transfer)


@functools.lru_cache(maxsize=16)
def _table_1_filter(fs: float, field: str) -> NDArray[np.float64]:
    """The filter of :func:`_ear_filter` for Table 1 alone, read-only."""
    return read_only(_held_filter(fs, field, None))


def _held_filter(
    fs: float, field: str, transfer: NDArray[np.float64] | None
) -> NDArray[np.float64]:
    """The filter of :func:`_ear_filter`, held at the rows below 100 Hz."""
    taps = 2 * round(_FIR_SPAN_S * fs / 2.0) + 1
    n_fft = 1 << (_FIR_DESIGN_LENGTHS * taps - 1).bit_length()
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / fs)
    level = _cochlea_levels(freqs, np.zeros_like(freqs), field, transfer)
    rows = _T1_FREQ if transfer is None else np.union1d(_T1_FREQ, transfer[:, 0])
    rows = rows[(rows >= _T1_FREQ[0]) & (rows < min(_HELD_BELOW_HZ, fs / 2.0))]
    wanted = _cochlea_levels(rows, np.zeros_like(rows), field, transfer)
    # The shift of each row, and none from 100 Hz up: between the rows the
    # target stays a straight line, through the shifted rows.
    knots = np.append(rows, _HELD_BELOW_HZ)
    shift = np.zeros(knots.size)
    # The rows, then the design grid over the same range, where the target is
    # the straight line between the rows: a design that cannot hold the rows
    # is scored on both.
    below = (freqs >= _T1_FREQ[0]) & (freqs < min(_HELD_BELOW_HZ, fs / 2.0))
    points = np.concatenate([rows, freqs[below]])
    target = np.concatenate([wanted, level[below]])
    response = _minimum_phase(level)[:taps]
    best, best_departure = response, math.inf
    for designs in range(1, _HELD_MAX_DESIGNS + 1):
        miss = _gain_db(response, points, fs) - target
        if float(np.max(np.abs(miss[: rows.size]), initial=0.0)) < _HELD_TOLERANCE_DB:
            return np.asarray(response, dtype=np.float64)
        departure = float(np.max(np.abs(miss)))
        if departure < best_departure:
            best, best_departure = response, departure
        if designs == _HELD_MAX_DESIGNS:
            break
        shift[:-1] -= miss[: rows.size]
        response = _minimum_phase(level + np.interp(freqs, knots, shift, right=0.0))
        response = response[:taps]
    return np.asarray(best, dtype=np.float64)


def _gain_db(
    response: NDArray[np.float64], points: NDArray[np.float64], fs: float
) -> NDArray[np.float64]:
    """Gain in dB of the filter ``response`` at each frequency of ``points`` in Hz.

    The sum over the coefficients ``n = q B + r`` is taken as a sum over ``q``
    of ``exp(-j 2 pi f q B / fs)`` times a sum over ``r < B``, with ``B`` about
    the square root of the length: the same products, from two short tables
    of exponentials per frequency in place of one as long as the filter.  The
    frequencies are taken in parts of :data:`_HELD_PART_VALUES` values, so a
    transfer function of many rows never holds them all at once.
    """
    taps = response.size
    block = math.isqrt(taps - 1) + 1
    count = -(-taps // block)
    blocks = np.zeros(block * count)
    blocks[:taps] = response
    by_block = blocks.reshape(count, block).T
    within = np.arange(block)
    across = block * np.arange(count)
    gain = np.empty(points.size)
    part = max(1, _HELD_PART_VALUES // (block + 2 * count))
    for start in range(0, points.size, part):
        rows = slice(start, start + part)
        phase = -2j * np.pi * points[rows, np.newaxis] / fs
        sums = (np.exp(phase * within) @ by_block) * np.exp(phase * across)
        gain[rows] = 20.0 * np.log10(np.abs(np.sum(sums, axis=1)))
    return gain


def _minimum_phase(level: NDArray[np.float64]) -> NDArray[np.float64]:
    """Minimum-phase impulse response of a magnitude in dB on an rfft grid."""
    n_fft = 2 * (level.size - 1)
    cepstrum = np.fft.irfft(level * math.log(10.0) / 20.0, n=n_fft)
    cepstrum[1 : n_fft // 2] *= 2.0
    cepstrum[n_fft // 2 + 1 :] = 0.0
    return np.asarray(np.fft.irfft(np.exp(np.fft.rfft(cepstrum)), n=n_fft))


def _at_the_cochlea(
    signal: NDArray[np.float64], ear_filter: NDArray[np.float64]
) -> NDArray[np.float64]:
    """Signal of one ear after the outer and middle ear (clause 7.2.1).

    The filter acts on the waveform, before the spectrum is taken.  Weighing
    the lines of the spectrum by the same response is not equivalent: the
    short windows of clause 7.3 spread a low tone over the lines above it,
    which the middle ear attenuates less than the tone itself.

    The result outlasts the signal by the length of the filter.  Cut at the end
    of the signal, it would show the windows of the last 32 ms a step the sound
    does not have.
    """
    return np.asarray(oaconvolve(signal, ear_filter), dtype=np.float64)


# ---------------------------------------------------------------------------
# Spectral analysis (clause 7.3)
# ---------------------------------------------------------------------------


def _spectral_plan(fs: float) -> tuple[NDArray[np.float64], list[_Plan]]:
    """Precompute the six-window analysis for a sampling rate.

    Returns the ascending component frequencies and a list of
    ``(length, window, sum_w2, bin_indices, out_slice, n_fft)`` per FFT
    window; the slices index a per-frame array of component levels.

    The standard's 2048 points at 32 kHz are 64 ms, the longest segment, so the
    lines stand 15.625 Hz apart.  The transform keeps that duration at every
    rate: the lines stay where the standard has them, and the Hann window of
    the longest segment is never cut short.
    """
    plans: list[_Plan] = []
    n_fft = max(2, round(_FFT_SPAN_S * fs))
    below_nyquist = (n_fft + 1) // 2
    cursor = 0
    for duration, first, last in _WINDOWS:
        length = max(2, round(duration * fs))
        window = np.hanning(length)
        sum_w2 = float(np.sum(window**2))
        idx = np.arange(first, min(last, below_nyquist))
        out_slice = slice(cursor, cursor + idx.size)
        cursor += idx.size
        plans.append((length, window, sum_w2, idx, out_slice, n_fft))
    lines = np.concatenate([idx for _, _, _, idx, _, _ in plans])
    return lines * (fs / n_fft), plans


def _frame_levels(
    signal: NDArray[np.float64], centre: int, plans: list[_Plan], n_components: int
) -> NDArray[np.float64]:
    """Component levels at the cochlea, in dB, for one 1-ms frame (clause 7.3).

    Each window's Hann-windowed segment is centred on ``centre`` (zero padded
    outside the signal), transformed, and the lines of its own range kept.  The
    power of a line uses an energy-preserving (Parseval) normalisation, so a
    sinusoid recovers its true mean-square regardless of spectral leakage; the
    fixed calibration of clause 7.3 is added afterwards.
    """
    levels = np.empty(n_components, dtype=np.float64)
    n = signal.size
    for length, window, sum_w2, idx, out_slice, n_fft in plans:
        start = centre - length // 2
        lo = max(0, start)
        hi = min(n, start + length)
        segment = np.zeros(length, dtype=np.float64)
        if hi > lo:
            segment[lo - start : hi - start] = signal[lo:hi]
        spectrum = np.fft.rfft(segment * window, n=n_fft)
        power = 2.0 * np.abs(spectrum[idx]) ** 2 / (n_fft * sum_w2)
        levels[out_slice] = 10.0 * np.log10(np.maximum(power, 1e-300) / _P0**2)
    return levels + _SPECTRAL_CAL_DB


def _frame_centres(n_samples: int, fs: float) -> NDArray[np.intp]:
    """Sample at the centre of every frame, T0 = 1 ms apart (clause 7.3).

    Frame ``k`` is centred on the sample nearest to ``k`` ms.  At a rate with
    a whole number of samples in a millisecond that is a constant step; at
    44.1 kHz and its fractions the step alternates, so that the frames stay
    on the millisecond grid the result states as ``times`` and the time
    constants of clauses 7.6 and 7.9 assume.
    """
    period = _FRAME_MS * 1e-3 * fs
    centres = np.round(np.arange(math.ceil(n_samples / period)) * period)
    return np.asarray(centres[centres < n_samples], dtype=np.intp)


def _run_ear(
    signal: NDArray[np.float64],
    n_samples: int,
    fs: float,
    plans: list[_Plan],
    component_freqs: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Instantaneous and short-term specific loudness traces for one ear.

    ``signal`` is the sound at the cochlea, as :func:`_at_the_cochlea` leaves it, and
    ``n_samples`` the length of the recording, which the frames cover.
    Returns ``(instantaneous, short_term)`` arrays of shape ``(n_frames, K)``
    with ``K`` ERB-number points; the short-term pattern is the attack/release
    running average of the instantaneous one (clause 7.6, Formulae 10-13).
    """
    centres = _frame_centres(n_samples, fs)
    n_frames = centres.size
    n_components = component_freqs.size
    # The components stand at the same frequencies in every frame, so their
    # weights in the level X of one another (clause 7.4) are formed once.
    level_weights = _level_weights(component_freqs, component_freqs)
    filters = _auditory_filters(component_freqs)
    inst = np.zeros((n_frames, _FC_GRID.size), dtype=np.float64)
    stsl = np.zeros((n_frames, _FC_GRID.size), dtype=np.float64)
    state = np.zeros(_FC_GRID.size, dtype=np.float64)
    for f_idx, centre in enumerate(centres):
        levels = _frame_levels(signal, int(centre), plans, n_components)
        # Judged against the threshold of hearing and not against the loudest
        # line: a tone 80 dB below another, in another part of the cochlea, is
        # still heard.
        power = np.where(levels > _INAUDIBLE_DB, np.power(10.0, levels / 10.0), 0.0)
        x_source = 10.0 * np.log10(np.maximum(level_weights @ power, 1e-300))
        n_inst = _specific_loudness(_excitation(filters, power, x_source))
        inst[f_idx] = n_inst
        attack = n_inst > state
        state = np.where(
            attack,
            _ALPHA_A * n_inst + (1.0 - _ALPHA_A) * state,
            _ALPHA_R * n_inst + (1.0 - _ALPHA_R) * state,
        )
        stsl[f_idx] = state
    return inst, stsl


# ---------------------------------------------------------------------------
# Input handling and public API
# ---------------------------------------------------------------------------


def _percentiles(
    trace: NDArray[np.float64], fractions: Sequence[float]
) -> dict[float, float]:
    """Long-term-loudness value exceeded for each stated fraction of the trace."""
    if trace.size == 0:
        return {real_number(p, "fractions"): 0.0 for p in fractions}
    return {
        real_number(p, "fractions"): float(np.percentile(trace, 100.0 - p))
        for p in fractions
    }


def loudness_moore_glasberg_time(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    *,
    field: Literal["free", "diffuse", "eardrum"] = "free",
    eardrum_transfer_function: NumericArrayLike | None = None,
    presentation: Presentation = "binaural",
    percentiles: Sequence[float] = (1.0, 5.0, 10.0, 50.0, 90.0, 95.0),
) -> MooreGlasbergTimeVaryingLoudness:
    """Time-varying loudness of a calibrated pressure signal (ISO 532-3:2023).

    Implements the Moore-Glasberg-Schlittenlacher method: a running short-term
    spectrum (six parallel FFTs, clause 7.3) feeds the ISO 532-2 excitation and
    specific-loudness model (clauses 7.4, 7.5), which is integrated over time to
    the short-term loudness ``S'(t)`` (clauses 7.6-7.8) and long-term loudness
    ``S''(t)`` (clause 7.9).  The signal must be calibrated so its samples are
    the instantaneous sound pressure in pascals.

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
    :param field: Listening condition setting the outer-ear transfer:
        ``"free"`` (frontal free field, default), ``"diffuse"`` (diffuse field)
        or ``"eardrum"`` (levels already at the tympanic membrane, as in a
        recording made in the ear canals close to the eardrum, or with a
        simulator with ear canals).
    :param eardrum_transfer_function: The difference in dB between the level at
        the tympanic membrane and the level given, as
        ``(frequency_Hz, difference_dB)`` pairs in ascending order of
        frequency, with ``field="eardrum"``: the response of an earphone that
        is not flat (clause 7.2.5 e), or, for levels of the undisturbed field, that of a
        head and torso simulator from the field to its microphone (clause
        7.2.4).
        A recording made with a simulator holds that response already, and
        needs at most the correction from its microphone to the eardrum of an
        average adult.  It acts at both ears, interpolated linearly over
        frequency and held beyond the ends, as ISO 532-2 does.  The filter
        lasts 128 ms, as the 4097 coefficients of clause 7.2.1 do, so a
        response that changes by more than about 0.5 dB per hertz is smoothed.
        ``None`` (default) is a difference of zero.
    :param presentation: ``"binaural"`` (default: both ears hear the sound,
        each its own channel when there are two), ``"diotic"`` (the same sound
        at both ears) or ``"monaural"`` (one ear only).  The last two take one
        channel.
    :param percentiles: Fractions (percent) for which the exceeded long-term
        loudness is reported.
    :return: A :class:`MooreGlasbergTimeVaryingLoudness`.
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
        An element of ``percentiles`` is refused the same way when it is not one real number.

    A steady 1 kHz tone at 40 dB SPL, binaural, free field, yields a peak
    long-term loudness of 1.000 sone (40 phon) by definition of the sone.
    """
    _validate_conditions(field, presentation)
    transfer = _as_transfer_function(eardrum_transfer_function, field)
    fs = resolve_fs(x, fs, name="x")
    require_scalar(fs, "fs")
    if fs <= 0.0:
        msg = f"'fs' must be a positive sampling rate, got {fs!r}."
        raise ValueError(msg)
    left, right = read_ears(x, presentation=presentation)

    comp_f, plans = _spectral_plan(float(fs))
    ear_filter = _ear_filter(float(fs), field, transfer)
    _, stsl_l = _run_ear(
        _at_the_cochlea(left, ear_filter), left.size, float(fs), plans, comp_f
    )
    if presentation == "monaural":
        stsl_r = np.zeros_like(stsl_l)
    elif right is None:  # diotic: identical signal at both ears
        stsl_r = stsl_l
    else:
        _, stsl_r = _run_ear(
            _at_the_cochlea(right, ear_filter), right.size, float(fs), plans, comp_f
        )

    n_frames = stsl_l.shape[0]
    stl = np.zeros((2, n_frames), dtype=np.float64)  # left ear, right ear
    ltl = np.zeros((2, n_frames), dtype=np.float64)
    # Clause 7.9: the long-term loudness is computed per ear by the attack/
    # release averager (Formulae 18-21) and the two ears are then summed.  The
    # averager is nonlinear (attack vs release branch), so summing the two
    # short-term loudnesses before smoothing would not equal the per-ear result
    # for dichotic input.  For diotic/monaural the branches coincide and this is
    # identical to smoothing the binaural sum.
    ltl_left = 0.0
    ltl_right = 0.0
    for k in range(n_frames):
        s_left, s_right = _short_term_loudness(stsl_l[k], stsl_r[k])
        stl[:, k] = s_left, s_right
        ltl_left = _long_term_loudness(s_left, ltl_left)
        ltl_right = _long_term_loudness(s_right, ltl_right)
        ltl[:, k] = ltl_left, ltl_right

    time = np.arange(n_frames, dtype=np.float64) * (_FRAME_MS * 1e-3)
    short_term = stl[0] + stl[1]
    long_term = ltl[0] + ltl[1]
    n_max = float(long_term.max()) if n_frames else 0.0
    two_ears = right is not None
    return MooreGlasbergTimeVaryingLoudness(
        times=time,
        short_term_loudness=short_term,
        long_term_loudness=long_term,
        short_term_loudness_level=np.asarray(_loudness_level(short_term)),
        long_term_loudness_level=np.asarray(_loudness_level(long_term)),
        n_max=n_max,
        loudness_level_max=float(_loudness_level(n_max)),
        percentiles=_percentiles(long_term, percentiles),
        field=field,
        presentation=presentation,
        short_term_loudness_left=stl[0] if two_ears else None,
        short_term_loudness_right=stl[1] if two_ears else None,
        long_term_loudness_left=ltl[0] if two_ears else None,
        long_term_loudness_right=ltl[1] if two_ears else None,
        eardrum_transfer_function=transfer,
    )
