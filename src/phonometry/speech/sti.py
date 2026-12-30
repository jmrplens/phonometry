#  Copyright (c) 2026. Jose Manuel Requena Plens
"""Speech Transmission Index (STI) per IEC 60268-16:2020 (Edition 5).

Implements the full-STI indirect method from impulse responses (Schroeder
modulation transfer function), the direct STIPA method on recorded signals
(Annex B), an Ed.5-conformant STIPA test-signal generator (Ed.5 clauses
A.5 and A.6.1, Ed.4 clause A.4) and the Annex M adjustment of a measured
result to other speech and occupancy-noise levels. Only the male speech
option exists: Edition 5 removed the female spectrum and weighting factors
(foreword, item d).

The computation chain (octave-band MTF -> auditory masking and reception
threshold correction -> effective SNR clipped to +/-15 dB -> transmission
indices -> band MTI -> weighted STI) is numerically identical between
Ed.4 (2011) clauses A.5.2-A.5.6 and Ed.5, which moves them to A.2 and A.3;
the only Ed.5 numeric change is the male test-signal spectrum (A.6.1).

The level adjustment of :func:`sti_adjusted_for_levels` is the four-step
procedure of Ed.4 (2011) Annex M, verified against the printed
intermediates of its Table M.1. The Ed.5 foreword (item g) says greater
information is given in Annex M about these adjustments, and its table of
contents grows the annex from three printed pages to ten and adds a flow
chart of the steps; the body of the Ed.5 annex could not be obtained, so
what those pages add beside this procedure is unknown here.

The index models one ear. Ed.4 (2011) clause 7.10 says the STI model "is
essentially based on monaural listening" and that no clear measurement method
exists for the binaural advantage it leaves out; with an artificial head it
recommends using "the STI results for the best ear". Each ear is therefore a
call of its own here, and the higher of the two STI is the one to keep. In
Ed.5 the subject is clause 8.11, known here by its title alone, "Binaural STI
measurements": its text could not be obtained.

The length an impulse response needs is cited from Ed.4 (2011) for the same
reason. Its clause 6.2 b) says that it "shall be at least 1,6 s and not less
than half of the reverberation time of the room", and clause 8.3 a) asks the
same of a simulated response. Ed.5 keeps both clauses in its table of
contents, as 6.2 "Application" and 9.3 "Prediction from simulated impulse
response", and their text could not be obtained. Hak, King and Vertegaal
(STIPA: a comparison between direct and indirect measuring methods, DAGA
2024), who work from the 2020 edition, give the same two lengths for the
indirect method.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING, Any, Literal, overload

import numpy as np

if TYPE_CHECKING:
    import os
    from collections.abc import Sequence

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from .._i18n import Language
    from .._internal.signal import Signal
    from .._internal.types import NumericArrayLike, ReportEngine
    from .._report.metadata import ReportMetadata
from scipy import signal

from .._internal.frozen import OwnsArrays, read_only_copy
from .._internal.resolve import apply_calibration, resolve_fs, resolve_pair_fs
from .._internal.utils import _typesignal
from .._internal.validation import (
    check_engine,
    real_array,
    require_finite_fields,
    require_ranks,
    require_same_length,
    require_scalar,
)
from .._internal.warnings import PhonometryWarning, warn_caller
from ..filters import nominal_frequencies
from ..metrology import REFERENCE_VALUES

__all__ = [
    "STIResult",
    "STIWarning",
    "sti_adjusted_for_levels",
    "sti_from_impulse_response",
    "stipa",
    "stipa_signal",
]

#: Reference sound pressure in air, 20 µPa (ISO 1683:2015 Table 1).
_P0 = REFERENCE_VALUES["gas"]["sound_pressure"].value


class STIWarning(PhonometryWarning):
    """A suspect STI or STIPA measurement or input."""


def _one_ear_msg(expected: str, name: str, shape: tuple[int, ...]) -> str:
    """The refusal of a record that is not 1-D, and what to do with it."""
    if sum(length > 1 for length in shape) <= 1:
        return (
            f"{expected}: {name!r} has shape {shape}, one channel with an axis "
            f"over. Pass np.ravel({name}) and 'fs'."
        )
    return (
        f"{expected}: {name!r} has shape {shape}. Rate one channel at a time; of "
        "the two ears of an artificial head, keep the STI of the best ear, the "
        "higher one (IEC 60268-16:2011, 7.10)."
    )


# Octave-band analysis range: 125 Hz - 8 kHz (Ed.4 A.5.1; the same in Ed.5), 7 bands.
_BAND_LIMITS = (125.0, 8000.0)
_NUM_BANDS = 7

# The 8 kHz octave band extends to 11.2 kHz (IEC 61260-1 exact upper edge
# 7943.3 * 2^0.5 = 11220 Hz), so fs/2 must exceed it.
_MIN_FS = 22500

#: Rejection message for a non-positive sampling rate.
_FS_NOT_POSITIVE_MSG = "Sample rate 'fs' must be positive."

# The 14 full-STI modulation frequencies, 0.63-12.5 Hz in nominal
# one-third-octave steps (Ed.4 A.2.2, Ed.5 A.1.4).
_MOD_FREQS = np.array(
    [0.63, 0.80, 1.00, 1.25, 1.60, 2.00, 2.50, 3.15, 4.00, 5.00, 6.30, 8.00, 10.0, 12.5]
)

# Male octave-band weighting factors alpha and redundancy factors beta
# (Ed.5 Table A.1; identical to the male rows of Ed.4 Table A.3).
_ALPHA_MALE = np.array([0.085, 0.127, 0.230, 0.233, 0.309, 0.224, 0.173])
_BETA_MALE = np.array([0.085, 0.078, 0.065, 0.011, 0.047, 0.095])

# Absolute speech reception threshold ART_k in dB SPL per octave band
# (Ed.5 Table A.3; identical to Ed.4 Table A.2).
_ART_DB = np.array([46.0, 27.0, 12.0, 6.5, 7.5, 8.0, 12.0])

# Segment breakpoints, in dB of total level L of the next lower octave
# band, of the four-segment auditory masking function amdB (Ed.5 Table
# A.2 = Ed.4 Table A.1): the steep 1.8 dB/dB middle segment runs from
# 63 dB to 67 dB (0.5 dB/dB on either side), and amdB saturates at its
# constant -10 dB from 100 dB up. All three are levels; 100.0 here is
# unrelated to _ENVELOPE_LPF_HZ = 100.0 below, which is a frequency.
_AMDB_STEEP_SEGMENT_START_DB = 63.0
_AMDB_STEEP_SEGMENT_END_DB = 67.0
_AMDB_SATURATION_DB = 100.0

# Modulation-transfer validity ceiling: a value above 1.3 means the
# measurement is likely invalid (Ed.4 A.5.3 NOTE 1; the same rule in Ed.5).
_MTF_INVALID_ABOVE = 1.3

#: Shortest impulse response the indirect method asks for (Ed.4 6.2 b) and
#: 8.3 a), the latter "to ensure a reliable calculation of the modulation
#: indices for the lowest modulation frequency of 0,63 Hz": one period of it.
_IR_MIN_SECONDS = 1.6

# STIPA modulation frequency pairs per octave band (Table B.1, unchanged
# between Ed.4 and Ed.5) and the source modulation index per component.
_STIPA_F1 = np.array([1.60, 1.00, 0.63, 2.00, 1.25, 0.80, 2.50])
_STIPA_F2 = np.array([8.00, 5.00, 3.15, 10.00, 6.25, 4.00, 12.50])
# The columns of the full-STI matrix that hold those pairs, band by band. The
# 6.25 Hz of the 2 kHz band is the 6.3 Hz of the one-third-octave series there.
_STIPA_COLUMNS = np.array(
    [
        [int(np.argmin(np.abs(_MOD_FREQS - f))) for f in pair]
        for pair in zip(_STIPA_F1, _STIPA_F2, strict=True)
    ]
)
# Samples of each block the modulation transform of a response is summed in
# (_modulation_moments): its size moves the time, not the result.
_MOMENT_BLOCK = 4096
_STIPA_MOD_INDEX = 0.55  # Annex B: m = 0.55 per component, unchanged in Ed.5

#: Recommended minimum STIPA recording length (IEC 60268-16 STIPA practice
#: recommends 15 s to 25 s). Below this the recovered modulation depths are
#: biased low - and hence the STI too - because the slow modulation
#: components are averaged over too few periods: on an ideal loopback of the
#: test signal of seed 1234 the recovered STI is 0.952 at 5 s, 0.995 at 15 s
#: and 0.998 at 18 s, and over the 40 test signals of seeds 0 to 39 it is
#: 0.92 to 0.99 at 5 s and 0.97 to 1.00 at 18 s.
_STIPA_MIN_SECONDS = 15.0

# Ed.5 male speech test-signal spectrum, clause A.6.1, in dB relative to
# the 500 Hz band (125 Hz and 250 Hz reduced by 6.2 dB and 3.2 dB vs Ed.4
# Table A.4 - the only numeric change of Edition 5).
_SPEECH_SPECTRUM_ED5 = np.array([-2.5, 0.5, 0.0, -6.0, -12.0, -18.0, -24.0])

# Intensity-envelope low-pass cut-off, ~100 Hz (Ed.4 A.5.2; the same in Ed.5).
_ENVELOPE_LPF_HZ = 100.0

# The analysis pair (IEC 60268-16:2020, A.3.2, printed p. 51). Each band is a
# Butterworth band-pass applied forward and backward. Order 5 is the lowest
# that, taken for all seven bands, leaves the centre of each adjacent band the
# 42 dB that page asks for at the common rates: 52.1 dB at 44.1 kHz and
# 53.0 dB at 48 kHz, both in the 8 kHz band, where order 4 leaves 40.2 dB and
# 40.9 dB. The other six bands share that order, although order 4 would give
# them 43.5 dB or more, as it would all seven at 96 kHz and 192 kHz. The worst
# error of the modulation depth test of C.3.3 grows with the order, 0.0083,
# 0.0094 and 0.0105 for orders 4, 5 and 6 against the 0.05 allowed, so a band
# goes above order 5 only where the 42 dB needs it.
_PAIR_MIN_ORDER = 5
_PAIR_ADJACENT_ATTENUATION_DB = 42.0
# Silence added on each side of a record before the pair filters it, in
# reciprocal bandwidths of the 125 Hz band. Past 20 the modulation transfer
# values stop moving at the fourteenth decimal; 8 still moves the seventh.
_PAIR_RING_BANDWIDTHS = 30.0

# Annex F (informative) qualification bands: edges 0.36-0.76 in 0.04
# steps; categories U (< 0.36), J..A, A+ (>= 0.76). Unchanged in Ed.5.
_RATING_EDGES = (0.36, 0.40, 0.44, 0.48, 0.52, 0.56, 0.60, 0.64, 0.68, 0.72, 0.76)
#: The Annex F qualification letters, worst first.
STIRating = Literal["U", "J", "I", "H", "G", "F", "E", "D", "C", "B", "A", "A+"]
_RATING_LETTERS: tuple[STIRating, ...] = (
    "U",
    "J",
    "I",
    "H",
    "G",
    "F",
    "E",
    "D",
    "C",
    "B",
    "A",
    "A+",
)


@dataclass(frozen=True)
class STIResult(OwnsArrays):
    """Result of a Speech Transmission Index computation.

    ``mtf`` holds the modulation transfer values actually used for the
    transmission indices, i.e. after the optional SNR / masking /
    reception-threshold corrections and after clipping to [0, 1]; its
    shape is (7, 14) for full STI and (7, 2) for STIPA. ``mti`` is the
    per-band modulation transfer index (7,), ``band_levels`` and
    ``ambient_levels`` echo the speech and background-noise octave-band
    levels used for the level-dependent corrections (None when they were
    skipped) and ``rating`` is the Annex F qualification letter
    (``A+`` .. ``U``).

    The two level spectra are what :meth:`adjusted_for_levels` reads to
    undo the corrections they produced, so a result that carries them can
    be moved to another speech and occupancy-noise condition.

    :ivar rating: One of ``"U"``, ``"J"``, ``"I"``, ``"H"``, ``"G"``, ``"F"``, ``"E"``,
        ``"D"``, ``"C"``, ``"B"``, ``"A"`` or ``"A+"``.
    """

    sti: float
    mti: NDArray[np.float64]
    mtf: NDArray[np.float64]
    band_levels: NDArray[np.float64] | None
    rating: STIRating
    ambient_levels: NDArray[np.float64] | None = None
    #: The pairs of Table B.1, shape (7, 2), at their own frequencies and with
    #: the corrections of ``mtf``: the 6.25 Hz of the 2 kHz band is not among
    #: the fourteen. Held by a result read from an impulse response, for
    #: :attr:`stipa_ir`, and set by :func:`_holding_stipa_pairs`; ``None``
    #: otherwise.
    _stipa_mtf: NDArray[np.float64] | None = field(
        default=None, init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """Reject a result whose per-band quantities disagree.

        ``mti`` is the per-band index the fiche tabulates beside the band
        levels and the modulation matrix, all three on the same band axis.

        ``sti`` is pinned finite. Every path to a result runs through
        :func:`_truncated_mtf`, which refuses a modulation transfer matrix
        carrying anything that is not a finite number, and the chain from
        there to the index is arithmetic on values clipped into [0, 1]: no
        measurement can hand back an ``STI`` that is not a number. One built
        by hand crashed the boxed statement of the fiche inside the display
        rounder with "cannot convert float NaN to integer", a message naming
        neither the field nor the result it came from.

        ``ambient_levels`` without ``band_levels`` is refused: noise levels
        only enter the chain against a speech spectrum, and a result holding
        one half of the pair would let :meth:`adjusted_for_levels` undo a
        correction that was never applied.

        :raises ValueError: if the band axes disagree, ``sti`` is not
            finite, or ambient levels arrive without speech levels.
        """
        require_ranks(self, mti=1, mtf=2, band_levels=1, ambient_levels=1)
        require_same_length(self, "mti", ("mtf", 0), "band_levels", "ambient_levels")
        require_finite_fields(self, "sti")
        if self.band_levels is None and self.ambient_levels is not None:
            msg = (
                "STIResult: 'ambient_levels' needs the speech 'band_levels' "
                "they were combined with; got ambient levels alone."
            )
            raise ValueError(msg)

    @property
    def stipa_ir(self) -> float | None:
        """STIPA(IR): the STIPA an impulse response predicts.

        The two modulation frequencies per octave band of the STIPA method
        (Table B.1) are read from the impulse response, with the corrections
        :attr:`mtf` carries, and taken to an index as ``sti`` is.
        IEC 60268-16:2020, B.1 (printed p. 57) names the value: "If the
        indirect method is used to derive a STIPA result, it shall be referred
        to as STIPA(IR)" (Ed.4 6.1 says the same), so report it under that
        name and never as a STIPA. The same page gives its use: it "is only
        useful to predict the deviation between STIPA and Full STI measurement
        results", which is ``stipa_ir - sti``. The index to rate a room by
        from its impulse response is :attr:`sti`.

        Thirteen of them are columns of :attr:`mtf`; the 6.25 Hz of the 2 kHz
        band is not among the fourteen, and a result read from an impulse
        response holds it apart. A matrix passed by hand to
        :func:`sti_adjusted_for_levels` does not, and its value reads that
        frequency at the 6.3 Hz of the full method, which moves it by 0.0012
        or less on decaying noise with reverberation times from 0.2 s to 8 s.

        ``None`` when the matrix does not hold the fourteen frequencies of
        the full method, as that of :func:`stipa` does not: that result is a
        STIPA, measured with the signal. The name holds for a matrix read
        from an impulse response; a result moved to other levels keeps it.
        """
        if self.mtf.shape != (_NUM_BANDS, _MOD_FREQS.size):
            return None
        pairs = (
            self.mtf[np.arange(_NUM_BANDS)[:, np.newaxis], _STIPA_COLUMNS]
            if self._stipa_mtf is None
            else self._stipa_mtf
        )
        return _index_from_corrected_mtf(pairs, None, None).sti

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot the per-band MTI bars with the STI and rating letter.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from .._i18n import check_language
        from .._plot.speech import plot_sti

        return plot_sti(self, ax=ax, language=check_language(language), **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render an IEC 60268-16 speech-transmission-index fiche to a PDF.

        Writes a one-page voice-alarm / public-address intelligibility
        verification report: a standard-basis line stating the measurement
        method (the full STI indirect method from an impulse response, or the
        direct STIPA method on a recorded signal), an optional metadata header
        block, a per-octave-band modulation transfer index table beside the
        per-band MTI bars (the result's own :meth:`plot`), the boxed
        ``STI = X`` single number with the Annex F qualification band, an
        optional verdict row and a footer with the fixed disclaimer.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata`; ``None``
            produces a bare fiche (body, result and disclaimer only). A supplied
            ``requirement`` is read as the minimum required STI (a higher STI
            passes).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: Accepted for a uniform signature; it has no effect on
            the single-layout STI fiche.
        :param language: Fiche language: ``"en"`` (default, English) or
            ``"es"`` (Spanish, with a comma decimal separator).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is not ``"reportlab"`` or
            ``language`` is not a supported language.
        :raises ImportError: If reportlab is not installed
            (the ``[report]`` extra), or matplotlib is missing for
            the embedded figure (the ``[plot]`` extra).
        """
        from .._i18n import check_language

        check_language(language)
        check_engine(engine)
        from .._report.sti import render_sti_report

        return render_sti_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )

    def adjusted_for_levels(
        self,
        *,
        operational_levels: NumericArrayLike,
        operational_ambient: NumericArrayLike | None = None,
    ) -> STIResult:
        """This result moved to another speech and noise condition (Annex M).

        The measurement condition is the one this result already carries in
        ``band_levels`` and ``ambient_levels``, so only the target condition
        is passed: what the room would have scored occupied, or with the
        talker raised to the operational level. See
        :func:`sti_adjusted_for_levels`, which does the work and states the
        edition the procedure comes from.

        :param operational_levels: Speech octave-band levels of the condition
            being simulated, in dB SPL (7 values).
        :param operational_ambient: Occupancy-noise octave-band levels of
            that condition, in dB SPL (7 values); ``None`` simulates a
            silent room.
        :return: A new :class:`STIResult` at the operational levels.
        :raises ValueError: if this result carries no speech band levels,
            i.e. it was computed without the level-dependent corrections and
            its modulation transfer matrix holds nothing to undo, or if
            ``operational_levels`` or ``operational_ambient`` is not 7 finite
            values.
        :raises TypeError: if ``operational_levels`` or
            ``operational_ambient`` holds a text or a value that is not a real
            number.
        """
        if self.band_levels is None:
            msg = (
                "Adjusting to other levels needs the speech band levels the "
                "measurement was corrected with, and this STIResult carries "
                "none: recompute it with 'levels' (and 'ambient'), or call "
                "sti_adjusted_for_levels on the measured matrix directly."
            )
            raise ValueError(msg)
        measured, operational = _annex_m_conditions(
            self.band_levels,
            self.ambient_levels,
            operational_levels,
            operational_ambient,
        )
        result = _index_from_corrected_mtf(
            _truncated_mtf(_moved_mtf(_truncated_mtf(self.mtf), measured, operational)),
            operational.speech_level,
            operational.ambient_level,
        )
        if self._stipa_mtf is None:
            return result
        # The pairs of Table B.1 move as the matrix does.
        pairs = np.minimum(_moved_mtf(self._stipa_mtf, measured, operational), 1.0)
        return _holding_stipa_pairs(result, pairs)


def _rating(sti: float) -> STIRating:
    """Annex F qualification letter for an STI value (band edges 0.36-0.76).

    Note: the qualification bands are 0.04 STI wide, so every band edge flips a
    letter under +/-0.005 of STI jitter. Because typical STIPA measurement
    uncertainty (+/-0.02 to 0.03) exceeds the 0.02 half-width, a value near an
    edge can legitimately be graded one letter either way; treat the letter as
    indicative near a boundary and report the numeric STI alongside it.
    """
    idx = int(np.searchsorted(np.asarray(_RATING_EDGES), sti, side="right"))
    return _RATING_LETTERS[idx]


def _masking_amdb(level: NDArray[np.float64] | float) -> NDArray[np.float64]:
    r"""Level-dependent auditory masking ``amdB`` in dB (Ed.5 Table A.2).

    Four-segment continuous function of the total (signal + noise) level
    ``L`` of the next lower octave band, identical to Ed.4 Table A.1:
    :math:`0.5 L - 65` (:math:`L < 63`),
    :math:`1.8 L - 146.9` (:math:`63 \le L < 67`),
    :math:`0.5 L - 59.8` (:math:`67 \le L < 100`) and
    :math:`-10` (:math:`L \ge 100`).
    """
    lvl = real_array(level, "level")
    return np.asarray(
        np.select(
            [
                lvl < _AMDB_STEEP_SEGMENT_START_DB,
                lvl < _AMDB_STEEP_SEGMENT_END_DB,
                lvl < _AMDB_SATURATION_DB,
            ],
            [0.5 * lvl - 65.0, 1.8 * lvl - 146.9, 0.5 * lvl - 59.8],
            default=-10.0,
        )
    )


def _pair_sections(
    fs: float, lower: float, upper: float, order: int
) -> NDArray[np.float64]:
    r"""Sections of one band of the analysis pair, 3.01 dB down at its edges.

    A Butterworth band-pass of order :math:`N` between the prewarped edges
    :math:`l` and :math:`l + w` has the power response
    :math:`1 / (1 + ((\omega^2 - l (l + w)) / (w \omega))^{2N})`, and filtering
    forward and backward squares it. The pair is at half power at the prewarped
    nominal edges :math:`a` and :math:`c` when :math:`l (l + w) = a c` and
    :math:`w = (c - a) (\sqrt{2} - 1)^{-1/(2N)}`: the design band is wider than
    the nominal one, so that the two passes together, not each of them, cross at
    the 3 dB points (IEC 60268-16:2020, A.3.2, printed p. 51).
    """
    a = np.tan(np.pi * lower / fs)
    c = np.tan(np.pi * upper / fs)
    width = (c - a) * (np.sqrt(2.0) - 1.0) ** (-1.0 / (2.0 * order))
    low = 0.5 * (np.sqrt(width * width + 4.0 * a * c) - width)
    edges = np.arctan([low, low + width]) * fs / np.pi
    return np.asarray(
        signal.butter(order, edges, btype="bandpass", fs=fs, output="sos"),
        dtype=np.float64,
    )


def _pair_attenuation(
    sos: NDArray[np.float64], fs: float, center: float, frequency: float
) -> float:
    """Attenuation of the pair at ``frequency`` relative to ``center``, in dB."""
    _, response = signal.sosfreqz(sos, worN=[center, frequency], fs=fs)
    gain = np.abs(response)
    return float(40.0 * np.log10(gain[0] / gain[1]))


def _analysis_pair(fs: float) -> tuple[NDArray[np.float64], ...]:
    """Sections of the seven analysis bands, each applied forward and backward.

    IEC 60268-16:2020, A.3.2 (printed p. 51) asks of the analysis filters the
    shape of IEC 61260-1 class 1, roll-offs of adjacent bands that "intersect
    at the -3 dB attenuation points", "42 dB minimum attenuation at the centre
    frequency of each adjacent band" and "backward filtering of the impulse
    response". The pair of :func:`_pair_sections` is the one filter of the
    record that those four sentences describe together. The page does not
    say whether the backward pass stands alone, and here it follows a
    forward one: one pass over the reversed response, through a class 1
    filter of order 6, reads the test response of C.3.3 with an error of
    0.0635 at RT60 = 0.125 s in the 125 Hz band, over the 0.05 that clause
    allows, where the pair reads it within 0.0094. The order of the pair is the
    smallest from ``_PAIR_MIN_ORDER`` up that reaches the 42 dB at each
    adjacent centre below the Nyquist frequency: 5 in every band, except in
    the 8 kHz band at rates under 27.1 kHz, whose order-5 pair leaves the
    4 kHz centre 34.1 dB down at 22.5 kHz and where order 6 gives 42.3 dB.

    Measured on the response the pair gives to a unit impulse, at 22.5 kHz,
    44.1 kHz, 48 kHz, 96 kHz and 192 kHz: 3.01 dB down at both nominal edges
    of every band, inside the class 1 limits of IEC 61260-1:2014, Table 1
    with 0.40 dB to spare, an effective bandwidth deviation of -0.02 dB to
    -0.01 dB (5.12.2 allows 0.4 dB either way) and a sum of the seven outputs
    between -0.82 dB and +0.56 dB (5.16 allows -1.8 dB to +0.8 dB; at 48 kHz
    it is -0.19 dB to +0.10 dB).
    """
    bands = nominal_frequencies(1, list(_BAND_LIMITS))
    pair = []
    for center, lower, upper in zip(
        bands.frequencies, bands.lower_edges, bands.upper_edges, strict=True
    ):
        # The centres of the two adjacent octave bands, from this band's own
        # edges: an edge is the geometric mean of the centres it separates.
        adjacent = [
            neighbor
            for neighbor in (lower * lower / center, upper * upper / center)
            if neighbor < 0.5 * fs
        ]
        for order in count(_PAIR_MIN_ORDER):
            sos = _pair_sections(fs, float(lower), float(upper), order)
            if all(
                _pair_attenuation(sos, fs, float(center), float(neighbor))
                >= _PAIR_ADJACENT_ATTENUATION_DB
                for neighbor in adjacent
            ):
                break
        pair.append(sos)
    return tuple(pair)


def _pair_ring_samples(fs: float) -> list[int]:
    """Samples the pair takes to ring out in each of its seven bands.

    ``_PAIR_RING_BANDWIDTHS`` reciprocal bandwidths of the band: 0.34 s in
    the 125 Hz band and half as long in each band above it.
    """
    bands = nominal_frequencies(1, list(_BAND_LIMITS))
    widths = np.asarray(bands.upper_edges) - np.asarray(bands.lower_edges)
    return [math.ceil(_PAIR_RING_BANDWIDTHS / float(w) * fs) for w in widths]


def _pair_bands(
    x: NDArray[np.float64], fs: float, *, ring_down: bool
) -> NDArray[np.float64]:
    """The record in the seven analysis bands, shape (7, samples).

    The record is extended with silence on both sides before it is filtered,
    long enough for the pair to ring out (``_PAIR_RING_BANDWIDTHS``
    reciprocal bandwidths of the 125 Hz band). The edge extension
    :func:`scipy.signal.sosfiltfilt` makes by default continues the record
    before its first sample, and the pair takes the join for a step: on
    decaying noise that starts at the first sample, at 48 kHz, it raises the
    STI by 0.005 to 0.007 in the mean and by up to 0.036 in one record.

    With ``ring_down`` the silence stays in the result, so that the response
    the pair gives before the first sample and after the last one is part of
    each band; without it the result has the length of the record.
    """
    pad = max(_pair_ring_samples(fs))
    padded = np.concatenate((np.zeros(pad), x, np.zeros(pad)))
    keep = slice(None) if ring_down else slice(pad, pad + x.shape[-1])
    out = np.empty((_NUM_BANDS, padded[keep].shape[-1]))
    for k, sos in enumerate(_analysis_pair(fs)):
        out[k] = signal.sosfiltfilt(sos, padded, padtype=None)[keep]
    return out


def _validate_band_vector(values: NumericArrayLike, name: str) -> NDArray[np.float64]:
    arr = real_array(values, name)
    if arr.shape != (_NUM_BANDS,):
        msg = (
            f"'{name}' must contain exactly {_NUM_BANDS} octave-band values "
            f"(125 Hz to 8 kHz), got shape {arr.shape}."
        )
        raise ValueError(msg)
    if not np.all(np.isfinite(arr)):
        msg = f"'{name}' must contain only finite dB values."
        raise ValueError(msg)
    return arr


def _holding_stipa_pairs(result: STIResult, pairs: NDArray[np.float64]) -> STIResult:
    """*result*, holding the pairs of Table B.1 read at their own frequencies."""
    object.__setattr__(result, "_stipa_mtf", read_only_copy(pairs, np.float64))
    return result


def _truncated_mtf(mtf: NumericArrayLike) -> NDArray[np.float64]:
    """Validate the modulation transfer matrix and truncate it to 1.0.

    Ed.4 A.5.3 NOTE 1 (the same rule in Ed.5): a value above 1.3 means the
    measurement is invalid, and every value is truncated to 1.0 before the
    chain runs.
    """
    m, invalid = _checked_mtf(mtf)
    _invalid_mtf_advisory(invalid=invalid)
    return m


def _checked_mtf(mtf: NumericArrayLike) -> tuple[NDArray[np.float64], bool]:
    """The matrix truncated to 1.0, and whether a value lay above 1.3.

    The advisory on such a value is the caller's to give, once every argument
    of the call has been checked (:func:`_invalid_mtf_advisory`).
    """
    m = real_array(mtf, "mtf", copy=True)
    # The number is a count of array axes, not a quantity.
    if m.ndim != 2 or m.shape[0] != _NUM_BANDS:  # noqa: PLR2004
        msg = (
            f"'mtf' must have shape ({_NUM_BANDS}, n_modulation_frequencies), "
            f"got {m.shape}."
        )
        raise ValueError(msg)
    if np.any(m < 0.0) or not np.all(np.isfinite(m)):
        msg = "Modulation transfer values must be finite and >= 0."
        raise ValueError(msg)
    return np.minimum(m, 1.0), bool(np.any(m > _MTF_INVALID_ABOVE))


def _invalid_mtf_advisory(*, invalid: bool) -> None:
    """Warn that a modulation transfer value above 1.3 was truncated."""
    if invalid:
        warn_caller(
            "Modulation transfer values above 1.3 detected: the measurement "
            "is likely invalid (IEC 60268-16 Ed.4 A.5.3). Values truncated to 1.0.",
            STIWarning,
        )


def _snr_vector(
    snr: NumericArrayLike | None,
) -> NDArray[np.float64] | None:
    """The per-band signal-to-noise ratios, broadcast from a scalar if given."""
    if snr is None:
        return None
    snr_arr = real_array(snr, "snr")
    if snr_arr.ndim == 0:
        return np.full(_NUM_BANDS, float(snr_arr))
    if snr_arr.shape != (_NUM_BANDS,):
        msg = (
            f"'snr' must be a scalar or a vector of {_NUM_BANDS} "
            f"octave-band values, got shape {snr_arr.shape}."
        )
        raise ValueError(msg)
    return snr_arr


@dataclass(frozen=True)
class _LevelCorrection:
    r"""The level-dependent correction of one speech and noise condition.

    One entry per octave band, in the order Table M.1 of Annex M tabulates
    them, so the whole of Ed.4 A.5.3 can be read off a single condition:

    - ``snr``: speech level minus noise level, dB (None without noise);
    - ``noise_transfer``: :math:`m_k(f)` for noise only,
      :math:`I_k / (I_k + I_{\mathrm{n},k})`;
    - ``combined_level``: the combined speech and noise level, dB;
    - ``masking_db``: the auditory masking factor ``amf`` in dB, read off
      the combined level of the *next lower* band. The 125 Hz band has no
      band below it to mask it, so its entry is ``-inf`` dB, which is the
      zero masking intensity that Table M.1 prints as "not applicable";
    - ``intensity``: :math:`I_k`, the combined squared sound pressure as a
      plain ratio to :math:`p_0^2 = (20\ \mu\mathrm{Pa})^2`;
    - ``intensity_masking`` and ``intensity_threshold``:
      :math:`I_{\mathrm{am},k}` and :math:`I_{\mathrm{rt},k}` on that same
      ratio scale;
    - ``masking_threshold_transfer``:
      :math:`I_k / (I_k + I_{\mathrm{am},k} + I_{\mathrm{rt},k})`;
    - ``factor``: the whole correction
      :math:`I_{\mathrm{s},k} / (I_k + I_{\mathrm{am},k} +
      I_{\mathrm{rt},k})`, the product of the two transfers above, which
      multiplies every modulation transfer value of the band.
    """

    speech_level: NDArray[np.float64]
    ambient_level: NDArray[np.float64] | None
    snr: NDArray[np.float64] | None
    noise_transfer: NDArray[np.float64]
    combined_level: NDArray[np.float64]
    masking_db: NDArray[np.float64]
    intensity: NDArray[np.float64]
    intensity_masking: NDArray[np.float64]
    intensity_threshold: NDArray[np.float64]
    masking_threshold_transfer: NDArray[np.float64]
    factor: NDArray[np.float64]


def _level_correction(
    speech_level: NDArray[np.float64], ambient_level: NDArray[np.float64] | None
) -> _LevelCorrection:
    """Every term of the Ed.4 A.5.3 correction for one condition (as in Ed.5).

    The single place the auditory masking of Table A.2 and the absolute
    reception threshold of Table A.3 are turned into a multiplicative
    correction, so the forward chain and the Annex M adjustment cannot
    drift apart: the adjustment divides by the factor this returns for the
    measurement condition and multiplies by the one it returns for the
    operational condition.
    """
    i_signal = 10.0 ** (speech_level / 10.0)
    i_noise = (
        np.zeros(_NUM_BANDS)
        if ambient_level is None
        else 10.0 ** (ambient_level / 10.0)
    )
    i_total = i_signal + i_noise
    level_total = 10.0 * np.log10(i_total)
    # Masking only acts on the next higher band; 125 Hz is unmasked.
    masking_db = np.full(_NUM_BANDS, -np.inf)
    masking_db[1:] = _masking_amdb(level_total[:-1])
    i_masking = np.zeros(_NUM_BANDS)
    i_masking[1:] = i_total[:-1] * 10.0 ** (masking_db[1:] / 10.0)
    i_threshold = 10.0 ** (_ART_DB / 10.0)
    return _LevelCorrection(
        speech_level=speech_level,
        ambient_level=ambient_level,
        snr=None if ambient_level is None else speech_level - ambient_level,
        noise_transfer=i_signal / i_total,
        combined_level=level_total,
        masking_db=masking_db,
        intensity=i_total,
        intensity_masking=i_masking,
        intensity_threshold=i_threshold,
        masking_threshold_transfer=i_total / (i_total + i_masking + i_threshold),
        factor=i_signal / (i_total + i_masking + i_threshold),
    )


def _corrected_mtf(
    m: NDArray[np.float64],
    snr_arr: NDArray[np.float64] | None,
    level: NumericArrayLike | None,
    ambient: NumericArrayLike | None,
) -> tuple[NDArray[np.float64], NDArray[np.float64] | None, NDArray[np.float64] | None]:
    """Apply the noise and level-dependent corrections of Ed.4 A.5.3.

    Without absolute levels only the signal-to-noise correction applies; with
    them the auditory masking and absolute reception threshold join it.
    Returns the corrected matrix and the validated speech and noise band
    levels, which the result carries.
    """
    if level is None:
        if ambient is not None:
            msg = (
                "'ambient' requires the speech octave-band levels 'levels' to "
                "form the intensity-domain correction; pass 'snr' instead."
            )
            raise ValueError(msg)
        if snr_arr is not None:
            # I_k / (I_k + I_n,k) with I_n,k = I_k * 10^(-SNR/10).
            m = m / (1.0 + 10.0 ** (-snr_arr[:, np.newaxis] / 10.0))
        # No absolute level information: the auditory masking and absolute
        # reception threshold corrections are skipped.
        return m, None, None

    band_levels = _validate_band_vector(level, "levels")
    if ambient is not None:
        ambient_arr = _validate_band_vector(ambient, "ambient")
    elif snr_arr is not None:
        ambient_arr = band_levels - snr_arr
    else:
        ambient_arr = None
    correction = _level_correction(band_levels, ambient_arr)
    return m * correction.factor[:, np.newaxis], band_levels, ambient_arr


def _index_from_corrected_mtf(
    m: NDArray[np.float64],
    band_levels: NDArray[np.float64] | None,
    ambient_levels: NDArray[np.float64] | None,
) -> STIResult:
    r"""Ed.4 A.5.4 to A.5.6 on a matrix that already carries every correction.

    Effective SNR clipped to +/-15 dB, transmission indices
    :math:`TI = (SNR_{\mathrm{eff}} + 15)/30`, the band MTIs and the
    male-weighted STI truncated to 1.0. ``m`` must already lie in [0, 1];
    :func:`_truncated_mtf` is what puts it there.
    """
    # m = 0 and m = 1 map to the clip limits through the log divergences.
    with np.errstate(divide="ignore"):
        snr_eff = 10.0 * np.log10(m / (1.0 - m))
    snr_eff = np.clip(snr_eff, -15.0, 15.0)
    ti = (snr_eff + 15.0) / 30.0  # Ed.4 A.5.5
    mti = ti.mean(axis=1)

    # Ed.4 A.5.6 with the Ed.5 Table A.1 male factors; truncated to 1.0 (the
    # known alpha/beta artefact can push the raw sum above 1).
    sti = float(
        np.dot(_ALPHA_MALE, mti) - np.dot(_BETA_MALE, np.sqrt(mti[:-1] * mti[1:]))
    )
    sti = min(sti, 1.0)
    return STIResult(
        sti=sti,
        mti=mti,
        mtf=m,
        band_levels=band_levels,
        rating=_rating(sti),
        ambient_levels=ambient_levels,
    )


def _sti_from_mtf(
    mtf: NDArray[np.float64],
    snr: NumericArrayLike | None = None,
    level: NumericArrayLike | None = None,
    ambient: NumericArrayLike | None = None,
) -> STIResult:
    r"""STI computation chain from a matrix of modulation transfer values.

    Applies, in order: m > 1 truncation (Ed.4 A.5.3 NOTE 1), the optional
    signal-to-noise and level-dependent corrections (Ed.4 A.5.3, the same in Ed.5),
    the effective SNR with +/-15 dB limits (Ed.4 A.5.4), the transmission
    indices :math:`TI = (SNR_{\mathrm{eff}} + 15)/30` (Ed.4 A.5.5), the band MTIs
    and the final
    weighted STI truncated to 1.0 (Ed.4 A.5.6, male factors of Ed.5 Table A.1).

    Noise handling: ``snr`` alone multiplies ``m`` by
    :math:`1/(1 + 10^{-SNR/10})`,
    which is exactly the :math:`I_k/(I_k + I_{\mathrm{n},k})` factor of the standard.
    When ``levels`` is provided the full intensity-domain correction
    :math:`m' = m \cdot I_k / (I_k + I_{\mathrm{am},k} + I_{\mathrm{rt},k} + I_{\mathrm{n},k})` is used
    instead, with ``ambient`` (or ``levels - snr``) defining :math:`I_{\mathrm{n},k}`,
    so the noise degradation is never applied twice.
    """
    m, invalid = _checked_mtf(mtf)

    if snr is not None and ambient is not None:
        msg = "Provide either 'snr' or 'ambient' noise levels, not both."
        raise ValueError(msg)

    corrected = _corrected_mtf(m, _snr_vector(snr), level, ambient)
    # Advised once the corrections have checked the levels, so -W error
    # raises their refusal rather than this advisory.
    _invalid_mtf_advisory(invalid=invalid)
    return _index_from_corrected_mtf(*corrected)


def sti_adjusted_for_levels(
    mtf: NumericArrayLike,
    *,
    measured_levels: NumericArrayLike,
    measured_ambient: NumericArrayLike | None = None,
    operational_levels: NumericArrayLike,
    operational_ambient: NumericArrayLike | None = None,
) -> STIResult:
    r"""STI of a measured MTF matrix moved to other speech and noise levels.

    A room is measured empty, at whatever level the test signal ran; the
    question is what the STI would be with the room occupied and the talker
    at the operational level. The four steps of IEC 60268-16 Annex M answer
    it without measuring again:

    1. acquire the modulation transfer matrix together with the speech and
       background-noise octave-band levels that were present during the
       measurement (``mtf``, ``measured_levels``, ``measured_ambient``);
    2. divide out the correction those levels produced, which removes the
       background noise, the auditory masking and the reception threshold
       and leaves the matrix of the transmission channel alone;
    3. multiply by the correction the operational levels produce, putting
       the occupancy noise, masking and threshold of the simulated
       condition back in;
    4. process the resulting matrix into the index by the usual Ed.4 A.5.4
       to A.5.6 chain.

    Steps 2 and 3 run the one level-dependent correction of Ed.4 clause A.5.3
    that the forward chain applies, once inverted and once as it stands, so
    the adjustment cannot drift from the masking and threshold model the
    rest of the module uses.

    What is implemented is the Ed.4 (2011) Annex M procedure, verified
    against the printed intermediates of its Table M.1 worked example. The
    Ed.5 foreword (item g) says greater information is given in Annex M
    about these adjustments, and its table of contents grows the annex from
    three printed pages to ten; the body of the Ed.5 annex could not be
    obtained, so what those pages add beside this procedure is unknown
    here.

    .. note:: ``mtf`` is the matrix *as measured*, with the noise, masking
       and threshold of the measurement still in it, which is what
       :attr:`STIResult.mtf` holds after a measurement run
       with ``levels`` and ``ambient``. Feeding a matrix that never had them
       applied removes what was never added and lowers the result.
       :meth:`STIResult.adjusted_for_levels` takes the measurement levels
       from the result itself and is the safe route.

    :param mtf: Measured modulation transfer matrix, shape
        (7, n_modulation_frequencies).
    :param measured_levels: Speech octave-band levels during the
        measurement, dB SPL (7 values).
    :param measured_ambient: Background-noise octave-band levels during the
        measurement, dB SPL (7 values); ``None`` for a measurement whose
        matrix carries masking and threshold but no noise.
    :param operational_levels: Speech octave-band levels of the condition
        being simulated, dB SPL (7 values).
    :param operational_ambient: Occupancy-noise octave-band levels of that
        condition, dB SPL (7 values); ``None`` simulates a silent room.
    :return: :class:`STIResult` at the operational levels, carrying them in
        ``band_levels`` and ``ambient_levels``.
    :raises ValueError: if a level vector is not 7 finite values, or ``mtf`` is not
        a (7, n) matrix of finite non-negative values.
    :raises TypeError: if ``measured_ambient``, ``measured_levels``, ``mtf``,
        ``operational_ambient`` or ``operational_levels`` holds a text or a value that
        is not a real number.
    """
    measured, operational = _annex_m_conditions(
        measured_levels, measured_ambient, operational_levels, operational_ambient
    )
    return _index_from_corrected_mtf(
        _truncated_mtf(_moved_mtf(_truncated_mtf(mtf), measured, operational)),
        operational.speech_level,
        operational.ambient_level,
    )


def _annex_m_conditions(
    measured_levels: NumericArrayLike,
    measured_ambient: NumericArrayLike | None,
    operational_levels: NumericArrayLike,
    operational_ambient: NumericArrayLike | None,
) -> tuple[_LevelCorrection, _LevelCorrection]:
    """The corrections of the measured and the operational condition of Annex M."""
    measured = _level_correction(
        _validate_band_vector(measured_levels, "measured_levels"),
        None
        if measured_ambient is None
        else _validate_band_vector(measured_ambient, "measured_ambient"),
    )
    operational = _level_correction(
        _validate_band_vector(operational_levels, "operational_levels"),
        None
        if operational_ambient is None
        else _validate_band_vector(operational_ambient, "operational_ambient"),
    )
    return measured, operational


def _moved_mtf(
    m: NDArray[np.float64],
    measured: _LevelCorrection,
    operational: _LevelCorrection,
) -> NDArray[np.float64]:
    """Steps 2 and 3 of Annex M on a matrix already truncated to 1.0.

    Step 2 leaves the channel alone and may exceed 1.0; step 3 puts the
    operational condition back, and only then is the matrix truncated, by the
    caller.
    """
    source = m / measured.factor[:, np.newaxis]
    return np.asarray(source * operational.factor[:, np.newaxis], dtype=np.float64)


@overload
def sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None,
    snr: None,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult: ...


@overload
def sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None = ...,
    snr: None = ...,
    *,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult: ...


@overload
def sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None = ...,
    snr: NumericArrayLike | None = ...,
    levels: NumericArrayLike | None = ...,
) -> STIResult: ...


def sti_from_impulse_response(
    ir: Signal | NumericArrayLike,
    fs: float | None = None,
    snr: NumericArrayLike | None = None,
    levels: NumericArrayLike | None = None,
    ambient: NumericArrayLike | None = None,
) -> STIResult:
    r"""Full STI from a room/system impulse response (indirect method).

    The impulse response is filtered into the seven octave bands 125 Hz to
    8 kHz and the modulation transfer function is obtained from the Schroeder
    integral (IEC 60268-16, indirect method):

    .. math::

       m_k(f_m) = \left| \int h_k^2(t)\, \mathrm{e}^{-j 2\pi f_m t}\, dt \right|
       \Big/ \int h_k^2(t)\, dt

    at the 14 modulation frequencies 0.63-12.5 Hz
    (Ed.4 A.2.2, Ed.5 A.1.4). The result then follows the standard chain: optional noise
    degradation, optional auditory masking and absolute reception
    threshold correction, effective SNR clipped to +/-15 dB, transmission
    indices, band MTIs and the male-weighted STI (Ed.5 Table A.1).

    When neither ``levels`` nor ``ambient`` is given the level-dependent
    auditory masking and the absolute reception threshold corrections are
    skipped (they require absolute band levels), matching the common
    "noise-free indirect measurement" use of the standard.

    Each band is filtered forward and backward by a Butterworth band-pass
    whose pair of passes is 3.01 dB down at the band edges, at least 42 dB
    down at the centre of each adjacent band and inside the limits of IEC
    61260-1:2014 class 1, which is what IEC 60268-16:2020, A.3.2 (printed
    p. 51) asks of the analysis filters. The record is taken as silent before
    its first sample and after its last, and what a band rings there is part
    of :math:`h_k`.

    The response has to be long enough. IEC 60268-16:2011 (Edition 4),
    6.2 b) says that it "shall be at least 1,6 s and not less than half of the
    reverberation time of the room", and 8.3 a) asks the same of a simulated
    one; Edition 5 keeps both clauses (6.2 and 9.3), but their text could not
    be obtained. A response cut while it still decays reads high: decaying
    noise with :math:`T` = 2 s reads 0.437 whole and 0.502 cut at 0.3 s. A
    record under 1.6 s is given an :class:`STIWarning`, which does not matter
    if the response had already died out before the end of the record. Two
    things are left to the caller. The half of the reverberation time is not
    checked, because the function does not know it: with a decay longer than
    3.2 s, 1.6 s is not enough for the clause. And a response that was cut and
    then filled with zeros has the length without the decay, so no warning
    tells it.

    The result also gives the STIPA(IR), the STIPA the response predicts, as
    :attr:`STIResult.stipa_ir`.

    .. note:: Measured on 1000 decaying Gaussian noise responses per
       reverberation time :math:`T` at 48 kHz, against the closed form of an
       exponential decay, :math:`m = 1/\sqrt{1 + (2\pi f_m T/\ln 10^6)^2}`:

       - The STI reads 0.001 low at :math:`T` = 0.1 s, within 0.0005 from
         0.2 s to 0.5 s, and 0.002, 0.003, 0.006 and 0.011 high at 1 s, 2 s,
         4 s and 8 s. For scale, IEC 60268-16:2020, C.3.3 allows a
         systematic error of 0.01 STI. One response scatters around those
         means with a standard deviation of 0.004 to 0.007.
       - With a long decay the single values of a noise response read high,
         most in the narrowest band. At 12.5 Hz the mean value is 0.06 to
         0.085 high in the 125 Hz band from 1 s to 8 s, 0.04 to 0.05 in the
         250 Hz band and at most 0.014 from 1 kHz up. It comes from taking
         the modulus of the transform of one finite noise record, not from
         the integration: the transfer function of the mean intensity of
         the 1000 responses is within 0.005 of the closed form from 2 s up.
       - With a short decay the analysis pair, whose own response lasts
         about the reciprocal of its bandwidth, lowers the highest
         modulation frequencies of the lowest bands. The 12.5 Hz value of
         the 125 Hz band reads 0.06 low at 0.1 s and 0.125 s, 0.045 at 0.2 s
         and 0.03 at 0.25 s; that of the 250 Hz band 0.02 low up to 0.125 s;
         from 500 Hz up no value moves by more than 0.005.
       - One value of one response scatters with a standard deviation of up
         to 0.16, in the 125 Hz band.

    :param ir: Impulse response (1D), at least 1.6 s and half of the
        reverberation time long. An artificial head gives one per ear:
        rate each and keep the higher STI, the best ear that IEC
        60268-16:2011 clause 7.10 recommends using. Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: every modulation index is normalised by
        the total intensity of its own band, so a factor on the record
        moves neither the transfer values nor the STI. The absolute levels
        the noise corrections need arrive through ``levels`` and
        ``ambient``, in dB, not from the samples.
    :param fs: Sample rate in Hz (>= 22.5 kHz so the 8 kHz band fits).
        Required for a bare array; a :class:`~phonometry.io.Signal` brings
        its own, and an explicit value that disagrees with it raises
        instead of silently winning.
    :param snr: Optional signal-to-noise ratio in dB, scalar or one value
        per octave band. Degrades m by 1/(1 + 10^(-SNR/10)); combined
        with ``levels`` it is interpreted as ambient levels
        ``levels - snr`` so noise is not applied twice. Mutually
        exclusive with ``ambient``.
    :param levels: Optional speech octave-band levels in dB SPL (7 values)
        at the listener position; enables the auditory masking (Ed.5
        Table A.2) and reception threshold (Ed.5 Table A.3) corrections.
    :param ambient: Optional ambient noise octave-band levels in dB SPL
        (7 values); requires ``levels``.
    :return: :class:`STIResult` with ``mtf`` of shape (7, 14).
    :raises ValueError: for an ``ir`` that is not 1D, is silent or has an
        octave band that holds no energy, a rate below 22.5 kHz, ``snr`` and
        ``ambient`` together, ``ambient`` without ``levels``, or a band vector
        of the wrong length.
    :raises TypeError: if ``fs`` is not a single number, or ``ambient``, ``levels`` or
        ``snr`` holds a text or a value that is not a real number.
    :warns STIWarning: when ``ir`` is shorter than 1.6 s.
    """
    require_scalar(fs, "fs")
    fs = resolve_fs(ir, fs, name="ir")
    ir_proc = apply_calibration(ir, _typesignal(ir, name="ir"))
    if ir_proc.ndim != 1:
        msg = _one_ear_msg(
            "sti_from_impulse_response expects a 1D impulse response",
            "ir",
            ir_proc.shape,
        )
        raise ValueError(msg)
    if fs <= 0:
        raise ValueError(_FS_NOT_POSITIVE_MSG)
    if fs < _MIN_FS:
        msg = (
            f"Sample rate 'fs' must be >= {_MIN_FS} Hz: the 8 kHz octave band "
            "extends to 11.2 kHz (IEC 61260-1)."
        )
        raise ValueError(msg)
    if not np.any(ir_proc):
        msg = "Impulse response 'ir' is silent."
        raise ValueError(msg)

    # h_k^2(t), shape (7, n), with what each band rings before and after the
    # record: the modulus of the transform does not see where the time
    # origin lies, and the energy the filter delays belongs to the band.
    p_bands = _pair_bands(ir_proc, fs, ring_down=True) ** 2
    denom = p_bands.sum(axis=1)
    if np.any(denom <= 0.0):
        msg = "An octave band of the impulse response has no energy."
        raise ValueError(msg)

    # The 14 frequencies of the matrix and the pairs of Table B.1 at their own,
    # for stipa_ir: 6.25 Hz is the only one the matrix does not hold.
    pair_frequencies = np.column_stack((_STIPA_F1, _STIPA_F2))
    asked = np.union1d(_MOD_FREQS, pair_frequencies)
    transfer = np.abs(_modulation_moments(p_bands, fs, asked)) / denom[:, np.newaxis]
    mtf = transfer[:, np.searchsorted(asked, _MOD_FREQS)]
    pairs = np.take_along_axis(
        transfer, np.searchsorted(asked, pair_frequencies), axis=1
    )
    result = _sti_from_mtf(mtf, snr=snr, level=levels, ambient=ambient)
    # The pairs take the corrections the matrix took, which the call above has
    # checked.
    corrected, _, _ = _corrected_mtf(
        np.minimum(pairs, 1.0), _snr_vector(snr), levels, ambient
    )
    result = _holding_stipa_pairs(result, corrected)
    needed = math.ceil(_IR_MIN_SECONDS * fs)
    if ir_proc.size < needed:
        warn_caller(
            f"The impulse response lasts {ir_proc.size / fs:.4g} s "
            f"({ir_proc.size} samples, {needed} needed), and the "
            f"indirect method asks for at least {_IR_MIN_SECONDS} s and for no "
            "less than half of the reverberation time of the room (IEC "
            "60268-16:2011, Edition 4, 6.2 b) and 8.3 a)). A response cut "
            "while it still decays reads a high STI; if it had already died "
            "out before the end of the record, its length does not matter.",
            STIWarning,
        )
    return result


def _modulation_moments(
    power: NDArray[np.float64], fs: float, frequencies: NDArray[np.float64]
) -> NDArray[np.complex128]:
    r"""The transform of each band of *power* at every one of *frequencies*.

    :math:`\sum_n p[n]\, \mathrm{e}^{-j 2\pi f n/f_s}`, shape (bands,
    frequencies). With :math:`n = N k + i` the exponential is the product of
    one that depends on the place *i* in a block of *N* samples and one that
    depends on the block *k*, so two short tables take the place of one
    exponential as long as the record for each frequency. The factoring is
    exact: nothing is decimated or left out, and the result is the sum itself
    but for the rounding of its terms.

    :param power: The squared samples of each band, shape (bands, samples), in
        the square of the unit of the response.
    :param fs: Sample rate in Hz.
    :param frequencies: The modulation frequencies :math:`f` in Hz.
    :return: The sums, in the unit of *power*.
    """
    bands, samples = power.shape
    blocks = math.ceil(samples / _MOMENT_BLOCK)
    padded = np.zeros((bands, blocks * _MOMENT_BLOCK))
    padded[:, :samples] = power
    held = padded.reshape(bands * blocks, _MOMENT_BLOCK)
    turn = -2j * np.pi * frequencies / fs
    inside = np.exp(np.outer(np.arange(_MOMENT_BLOCK), turn))
    starts = np.exp(np.outer(_MOMENT_BLOCK * np.arange(blocks), turn))
    # Two real products: a complex one would first copy the bands as complex.
    sums = held @ inside.real + 1j * (held @ inside.imag)
    moments: NDArray[np.complex128] = np.einsum(
        "bkf,kf->bf", sums.reshape(bands, blocks, frequencies.size), starts
    )
    return moments


def _intensity_envelopes(
    x: NDArray[np.float64], fs: float
) -> list[NDArray[np.float64]]:
    """Octave-band intensity envelopes I_k(t) = x_k^2(t) low-passed at
    ~100 Hz (Ed.4 A.5.2; the same in Ed.5), one array per band.

    The bands are those of :func:`_analysis_pair`, filtered forward and
    backward, so that no band delays its envelope against another: 3.01 dB
    down at the band edges and, at 48 kHz, 53.0 dB down at the centre of an
    adjacent band where the pair rejects it least (the 8 kHz band at 4 kHz),
    where one pass of
    the order-6 class 1 filters of :class:`~phonometry.filters.OctaveFilterBank`
    is 39.1 dB down in the bands up to 1 kHz and as little as 36.4 dB in the
    8 kHz band, and the filter test of IEC 60268-16:2020, C.4.2 needs more
    than 41 dB. On the certified signals of that test the least modulation
    transfer value is 0.930, where a slope of exactly 41 dB per octave reads
    0.5; under that value Table C.1 has the level of the modulated carrier
    raised in steps of 1 dB until 0.5 is read, and the matching sound pressure
    level reported as the one below which the STI is underestimated. The two
    carriers at the half-octave edges of each band, the phase test that the
    certified bench files under A.3.1.2, read the STI within 0.0054 on the
    certified signals (0.0065 on the signal the conformance report builds
    for the same test), where A.3.2 (printed p. 51) allows 0.01. The mean of
    the record is removed first: the pair rejects it, and a record that
    starts on an offset would start on a step.

    Each envelope comes without the time its band takes to ring out
    (:func:`_pair_ring_samples`) at either end. A record is a stretch of a
    signal that does not stop there, and where it is cut the band sees every
    tone outside it switched: the click of the switch passes the 125 Hz band
    10 dB to 15 dB under a tone at 62.5 Hz that the band itself passes 59.0 dB
    under. With the two cuts in the modulation sums, the signal of C.4.2 with
    that tone 41 dB over the carrier read 1.18 and 1.36 where the slope of the
    band gives 0.969; without them it reads 0.970 and 0.977.

    The ends are taken off the squared band signal, before the low-pass of
    the envelope. The 8 kHz band rings out in 5 ms and the 100 Hz low-pass
    takes longer than that, so taken off afterwards the ends had already
    been spread into what was kept: the signal of C.4.2 for that band, a
    tone at 4 kHz 41 dB over the carrier, read from 0.844 to 0.902 according
    to where the record was cut, where the slope of the band gives 0.871,
    and reads 0.869 to 0.871 now.
    """
    bands = _pair_bands(signal.detrend(x, type="constant"), fs, ring_down=False)
    sos = signal.butter(4, _ENVELOPE_LPF_HZ, btype="lowpass", fs=fs, output="sos")
    return [
        signal.sosfiltfilt(sos, (band**2)[settle : x.shape[-1] - settle])
        for band, settle in zip(bands, _pair_ring_samples(fs), strict=True)
    ]


def _require_full_modulation_periods(n_samples: int, fs: float) -> None:
    """Refuse a recording too short to hold one period of every modulation.

    The period is counted on what is left of each band once the time its
    analysis filter takes to settle is taken off each end
    (:func:`_intensity_envelopes`). The 500 Hz band asks the most, 1.76 s:
    one period of its 0.63 Hz and 0.085 s at each end. Asked before any
    advisory of the call, so -W error raises this refusal.
    """
    slowest = np.minimum(_STIPA_F1, _STIPA_F2)
    settle = np.array(_pair_ring_samples(fs)) / fs
    least = 2.0 * settle + 1.0 / slowest
    k = int(np.argmax(least))
    if int(np.floor((n_samples / fs - 2.0 * settle[k]) * slowest[k])) < 1:
        label = nominal_frequencies(1, list(_BAND_LIMITS)).labels[k]
        msg = (
            f"Signal too short for STIPA: the {label} Hz band must "
            f"hold at least one full period of its {float(slowest[k])} Hz "
            f"modulation between the {float(settle[k]):.2f} s its analysis "
            f"filter takes to settle at each end (>= {float(least[k]):.2f} s; "
            "the standard recommends 15 s to 25 s)."
        )
        raise ValueError(msg)


def _stipa_modulation_depths(
    env: Sequence[NDArray[np.float64]] | NDArray[np.float64], fs: float
) -> tuple[NDArray[np.float64], list[int]]:
    r"""Modulation depths :math:`mdr_{k,f_m}` of the intensity envelopes at
    the two Table B.1 frequencies of each band, over an integer number of
    periods (Ed.4 A.5.2):

    .. math::

       mdr = \frac{2 \sqrt{\left( \sum I \sin \right)^2
       + \left( \sum I \cos \right)^2}}{\sum I}
    """
    mdr = np.empty((_NUM_BANDS, 2))
    empty_bands: list[int] = []
    for k in range(_NUM_BANDS):
        duration = env[k].shape[-1] / fs
        for j, fm in enumerate((float(_STIPA_F1[k]), float(_STIPA_F2[k]))):
            periods = int(np.floor(duration * fm))
            if periods < 1:
                msg = (
                    f"Signal too short for STIPA: it must contain at least one "
                    f"full period of the {fm} Hz modulation (>= {1.0 / fm:.2f} s; "
                    "the standard recommends 15 s to 25 s)."
                )
                raise ValueError(msg)
            n_use = round(periods / fm * fs)
            seg = env[k][:n_use]
            total = float(np.sum(seg))
            if total <= 0.0:
                # A band without energy has an undefined modulation depth.
                # Report m = 0 (TI = 0, the worst-case reading of a real
                # STIPA meter on a dead band) and warn: the IEC 60268-16
                # C.4.2 filter-slope verification signals legitimately
                # carry energy in only two of the seven bands.
                if k not in empty_bands:
                    empty_bands.append(k)
                mdr[k, j] = 0.0
                continue
            t = np.arange(n_use) / fs
            s = float(np.dot(seg, np.sin(2.0 * np.pi * fm * t)))
            c = float(np.dot(seg, np.cos(2.0 * np.pi * fm * t)))
            mdr[k, j] = 2.0 * float(np.hypot(s, c)) / total
    return mdr, empty_bands


def _empty_band_advisory(empty_bands: list[int]) -> None:
    """Warn that a band without energy had its modulation depths set to 0."""
    if empty_bands:
        warn_caller(
            f"No energy in octave band(s) {empty_bands} (125 Hz to 8 kHz, "
            "index 0-6): modulation depths set to 0 (TI = 0) there. A full "
            "STIPA measurement needs all seven carriers of the test signal.",
            STIWarning,
        )


@overload
def stipa(
    x: Signal | NumericArrayLike,
    fs: float | None,
    reference: Signal | NumericArrayLike | None,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult: ...


@overload
def stipa(
    x: Signal | NumericArrayLike,
    fs: float | None = ...,
    reference: Signal | NumericArrayLike | None = ...,
    *,
    levels: NumericArrayLike,
    ambient: NumericArrayLike,
) -> STIResult: ...


@overload
def stipa(
    x: Signal | NumericArrayLike,
    fs: float | None = ...,
    reference: Signal | NumericArrayLike | None = ...,
    levels: NumericArrayLike | None = ...,
) -> STIResult: ...


def stipa(
    x: Signal | NumericArrayLike,
    fs: float | None = None,
    reference: Signal | NumericArrayLike | None = None,
    levels: NumericArrayLike | None = None,
    ambient: NumericArrayLike | None = None,
) -> STIResult:
    """STIPA on a recorded test signal (direct method, Annex B).

    The recording is filtered into the seven octave bands, squared and
    low-passed (~100 Hz) into intensity envelopes, and the modulation
    depths at the two Table B.1 modulation frequencies of each band are
    measured with the sine/cosine correlation over an integer number of
    periods (Ed.4 A.5.2; the same in Ed.5). The modulation transfer values are the
    measured depths normalized by the source modulation index 0.55
    (Annex B), or by the depths measured on ``reference`` when the
    actually emitted signal is supplied, and feed the same masking /
    threshold / TI / STI chain as the full method.

    Physical background noise is already contained in the recording; use
    ``levels`` (and optionally ``ambient``) only to enable the absolute
    level-dependent corrections, which are otherwise skipped.

    This is the STIPA, measured with its test signal. What an impulse
    response predicts for it is the STIPA(IR),
    :attr:`STIResult.stipa_ir`, and the two need not agree in one room. The
    carriers of the signal are half an octave wide, with half an octave of
    silence between one and the next (IEC 60268-16:2020, A.5.2, printed
    p. 54), and the indirect method analyses whole octaves, so the direct
    method reads the decay of the middle half of each octave alone. On
    synthetic responses with a single decay of 1.5 s they read 0.504 and
    0.498; where the middle half octave of every band decays in 0.6 s and the
    rest in 3 s, STIPA reads 0.65 and STIPA(IR) 0.40. Annex B (B.1, printed
    p. 57) gives the STIPA(IR) that use alone: it "is only useful to predict
    the deviation between STIPA and Full STI measurement results".

    An :class:`STIWarning` is emitted when the recording is shorter than
    the recommended 15 s (IEC 60268-16 STIPA practice, 15 s to 25 s),
    because the slow modulation components are then averaged over too few
    periods and the recovered modulation depths, and hence the STI, are
    biased low (an ideal loopback of one test signal gives STI 0.952 at 5 s
    and 0.998 at 18 s; over the 40 test signals of seeds 0 to 39, 0.92 to
    0.99 and 0.97 to 1.00).

    A recording is a stretch of a signal that does not stop at its ends, and
    where it is cut each analysis filter sees the tones outside its band
    switched. The time a band takes to ring out, 30 times the reciprocal of
    its bandwidth (0.34 s in the 125 Hz band, 5 ms in the 8 kHz band), is
    left off both ends of the band before its envelope is smoothed, so the
    cuts are not read as modulation. The shortest recording accepted is 1.76 s: the 500 Hz band
    must hold one period of its 0.63 Hz modulation between its two ends.

    :param x: Recorded STIPA signal (1D), 15 s to 25 s recommended. An
        artificial head gives one per ear: rate each and keep the higher STI,
        the best ear that IEC 60268-16:2011 clause 7.10 recommends using.
        Accepts a
        :class:`phonometry.io.Signal`, whose calibration is applied to the
        samples and then cancels: every modulation index is normalised by
        the total intensity of its own band, so a factor on the record
        moves neither the transfer values nor the STI. The absolute levels
        the noise corrections need arrive through ``levels`` and
        ``ambient``, in dB, not from the samples.
    :param fs: Sample rate in Hz (>= 22.5 kHz). Required for a bare array;
        a :class:`~phonometry.io.Signal` brings its own, and an explicit
        value that disagrees with it raises instead of silently winning.
    :param reference: Optional reference recording of the undistorted
        test signal; its measured modulation depths replace the nominal
        0.55 as normalization (useful for non-conformant sources). Accepts
        a :class:`phonometry.io.Signal`. It is a second recording of the
        same test signal, so it has to share the rate: two Signals that
        disagree are refused rather than arbitrated, and measuring the
        reference on a rate that is not its own would return a perfect STI
        for a mismatch. Its calibration is applied like any other record's,
        and then cancels, because what is taken from it is a modulation
        depth and those are normalised.
    :param levels: Optional speech octave-band levels in dB SPL (7 values)
        enabling auditory masking and reception threshold corrections.
    :param ambient: Optional ambient noise octave-band levels in dB SPL
        (7 values); requires ``levels``.
    :return: :class:`STIResult` with ``mtf`` of shape (7, 2).
    :raises ValueError: for an ``x`` or a ``reference`` that is not 1D or is
        too short to hold one period of every modulation between the ends
        left out (1.76 s), a rate below
        22.5 kHz, a ``reference`` with no modulation in a band, ``ambient``
        without ``levels``, or a band vector of the wrong length.
    :raises TypeError: if ``fs`` is not a single number, or ``ambient`` or ``levels``
        holds a text or a value that is not a real number.
    :warns STIWarning: when ``x`` is shorter than 15 s, when an octave band
        of it holds no energy, or when a modulation transfer value is above
        1.3.
    """
    require_scalar(fs, "fs")
    # The reference is a second recording of the same test signal, so it has
    # to have been made at the same rate: measuring its modulation depths on
    # a rate that is not its own returns a perfect STI for a mismatch.
    fs = (
        resolve_fs(x, fs, name="x")
        if reference is None
        else resolve_pair_fs(x, reference, fs, names=("x", "reference"))
    )
    x_proc = apply_calibration(x, _typesignal(x))
    if x_proc.ndim != 1:
        msg = _one_ear_msg("stipa expects a 1D signal", "x", x_proc.shape)
        raise ValueError(msg)
    if fs <= 0:
        raise ValueError(_FS_NOT_POSITIVE_MSG)
    if fs < _MIN_FS:
        msg = (
            f"Sample rate 'fs' must be >= {_MIN_FS} Hz: the 8 kHz octave band "
            "extends to 11.2 kHz (IEC 61260-1)."
        )
        raise ValueError(msg)

    ref_proc = None
    if reference is not None:
        ref_proc = apply_calibration(
            reference, _typesignal(reference, name="reference")
        )
        if ref_proc.ndim != 1:
            msg = "'reference' must be a 1D signal."
            raise ValueError(msg)
    # Every refusal comes before the advisories at the end, which would
    # otherwise describe an index this call never returns and, under -W
    # error, stand in for the ValueError.
    _require_full_modulation_periods(x_proc.size, fs)
    if ref_proc is not None:
        _require_full_modulation_periods(ref_proc.size, fs)

    mdr, empty_bands = _stipa_modulation_depths(_intensity_envelopes(x_proc, fs), fs)
    if ref_proc is not None:
        mdt, _ = _stipa_modulation_depths(_intensity_envelopes(ref_proc, fs), fs)
        if np.any(mdt <= 0.0):
            msg = "'reference' has zero modulation depth in a band."
            raise ValueError(msg)
        mtf = mdr / mdt
    else:
        mtf = mdr / _STIPA_MOD_INDEX
    result = _sti_from_mtf(mtf, level=levels, ambient=ambient)
    if x_proc.size / fs < _STIPA_MIN_SECONDS:
        warn_caller(
            f"STIPA recording is {x_proc.size / fs:.1f} s, shorter than the "
            f"recommended {_STIPA_MIN_SECONDS:.0f} s (IEC 60268-16 STIPA "
            "practice, 15 s to 25 s): the recovered modulation depths, and "
            "hence the STI, are biased low.",
            STIWarning,
        )
    _empty_band_advisory(empty_bands)
    return result


def _pink_noise(n: int, rng: np.random.Generator) -> NDArray[np.float64]:
    """Gaussian pink (1/f power) noise of length ``n`` via FFT shaping."""
    spectrum = np.fft.rfft(rng.standard_normal(n))
    freq = np.fft.rfftfreq(n)
    freq[0] = freq[1]  # placeholder; DC is zeroed below
    spectrum /= np.sqrt(freq)
    spectrum[0] = 0.0
    return np.asarray(np.fft.irfft(spectrum, n))


def stipa_signal(
    fs: float,
    *,
    duration_s: float = 18.0,
    level: float | None = None,
    seed: int | None = None,
) -> NDArray[np.float64]:
    """Generate an IEC 60268-16:2020 conformant STIPA test signal.

    Pink-noise carriers are band-limited to half-octave bands centred on
    the seven octave-band frequencies (Ed.5 clause A.5, Ed.4 A.4), set to the
    Ed.5 male speech spectrum of clause A.6.1 (``-2,5; 0,5; 0; -6; -12; -18; -24``
    dB re the 500 Hz band) and intensity-modulated with
    ``0.5 (1 + 0.55 (sin 2 pi f1 t - sin 2 pi f2 t))``: the Table B.1
    frequency pair of each band, 180 degrees between components, applied
    in amplitude through its square root (Annex B).

    :param fs: Sample rate in Hz (>= 22.5 kHz).
    :param duration_s: Duration in seconds (the standard recommends 15 s to
        25 s; default 18 s).
    :param level: Optional overall level in dB SPL: the output is
        scaled so its RMS, taken as pascals, sits at ``level`` re
        20 uPa. Default (None) normalizes the RMS to 0.1 (digital full
        scale headroom for the 12-14 dB crest factor).
    :param seed: Seed for the pink-noise generator (None: random).
    :return: Test signal, 1D array of ``round(duration_s * fs)`` samples.
    :raises TypeError: if ``duration_s`` or ``fs`` is not a single number.
    """
    require_scalar(fs, "fs")
    require_scalar(duration_s, "duration_s")
    if fs <= 0:
        raise ValueError(_FS_NOT_POSITIVE_MSG)
    if fs < _MIN_FS:
        msg = (
            f"Sample rate 'fs' must be >= {_MIN_FS} Hz: the 8 kHz half-octave "
            "carrier extends beyond 9.4 kHz."
        )
        raise ValueError(msg)
    if duration_s <= 0:
        msg = "'duration_s' must be positive."
        raise ValueError(msg)

    n = round(duration_s * fs)
    rng = np.random.default_rng(seed)
    pink = _pink_noise(n, rng)
    t = np.arange(n) / fs
    centers = nominal_frequencies(1, list(_BAND_LIMITS)).frequencies
    half_octave = 2.0**0.25
    out = np.zeros(n)
    for k in range(_NUM_BANDS):
        sos = signal.butter(
            5,
            [centers[k] / half_octave, centers[k] * half_octave],
            btype="bandpass",
            fs=fs,
            output="sos",
        )
        carrier = signal.sosfiltfilt(sos, pink)
        carrier = carrier / np.sqrt(np.mean(carrier**2))
        envelope = 0.5 * (
            1.0
            + _STIPA_MOD_INDEX
            * (
                np.sin(2.0 * np.pi * _STIPA_F1[k] * t)
                - np.sin(2.0 * np.pi * _STIPA_F2[k] * t)
            )
        )
        # Intensity modulation: amplitude carries the square root. The
        # exact 1:5 frequency ratios keep the envelope non-negative; the
        # clip only guards against float round-off.
        out += (
            10.0 ** (_SPEECH_SPECTRUM_ED5[k] / 20.0)
            * carrier
            * np.sqrt(np.maximum(envelope, 0.0))
        )

    rms = float(np.sqrt(np.mean(out**2)))
    if level is None:
        return out * (0.1 / rms)
    return np.asarray(out * (_P0 * 10.0 ** (level / 20.0) / rms))
