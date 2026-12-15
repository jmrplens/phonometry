#  Copyright (c) 2026. Jose Manuel Requena Plens
r"""Laboratory measurement of flanking sound transmission (ISO 10848:2006/2010).

This is the **measurement** counterpart of the flanking-transmission
*prediction* in :mod:`phonometry.building.prediction.simplified_model`. EN 12354-1 predicts the
apparent in-situ performance from, among other inputs, the **vibration
reduction index** ``Kij`` of each junction; ISO 10848 is the standard that
*measures* that ``Kij`` (and the overall flanking descriptors ``Dn,f`` /
``Ln,f``) in a qualified test facility. The measured ``Kij`` is a
situation-invariant junction descriptor that feeds straight into the
:func:`phonometry.building.flanking_path` model.

**Vibration reduction index (Part 1, Clause 3.9).** From the *direction
averaged* velocity level difference
:math:`\overline{D}_{\mathrm{v},ij} = \frac{1}{2}(D_{\mathrm{v},ij} + D_{\mathrm{v},ji})` (Formula (11))
this module forms, per one-third-octave band,
:math:`K_{ij} = \overline{D}_{\mathrm{v},ij} + 10 \log_{10}(l_{ij} / \sqrt{a_i a_j})`
(Formula (13)) with the common-edge
junction length ``lij`` and the equivalent absorption lengths ``ai``, ``aj`` of
the two elements. For lightweight, well-damped elements the equivalent
absorption length collapses to the element area (:math:`a_j = S_j / l_0`,
:math:`l_0 = 1` m,
Clause 3.8 Note 3) and Formula (13) reduces to Formula (14),
:math:`K_{ij} = \overline{D}_{\mathrm{v},ij} + 10 \log_{10}(l_{ij} / \sqrt{S_i S_j})`.
Because it uses the direction average,
``Kij`` is symmetric (:math:`K_{ij} = K_{ji}`).

**Equivalent absorption length (Part 1, Formula (12)).**

.. math::

   a_j = \frac{2.2\,\pi^2\,S_j}{T_{\mathrm{s},j}\,c_0}
   \sqrt{\frac{f_{\mathrm{ref}}}{f}}

with the structural
reverberation time ``Ts,j``, the element area ``Sj``, the speed of sound in air
``c0`` and the reference frequency :math:`f_{\mathrm{ref}} = 1000` Hz. The
related total loss
factor is :math:`\eta = 2.2 / (f \, T_\mathrm{s})` (Clause 7.3.1).

**Overall flanking descriptors (Part 1, Clauses 3.2/3.3).** With airborne
excitation the normalized flanking level difference is
:math:`D_\mathrm{n,f} = L_1 - L_2 - 10 \log_{10}(A/A_0)` (Formula (4)); with a
tapping machine on the source-room floor the normalized flanking impact level
is :math:`L_\mathrm{n,f} = L_2 + 10 \log_{10}(A/A_0)` (Formula (5)), both with
the reference absorption area :math:`A_0 = 10` m². Their single-number ratings
``Dn,f,w (C; Ctr)`` and ``Ln,f,w (CI)`` follow ISO 717-1/-2 through the
verified :func:`phonometry.building.weighted_rating` /
:func:`phonometry.building.weighted_impact_rating` engines, reused unchanged.

**Validity of Kij.** ``Kij`` rests on a statistical-energy-analysis
simplification (weak coupling, diffuse vibration fields). This module exposes
the standard's own applicability checks: the strong-coupling inequality
(Formula (15)), and, for heavy junctions (Part 4), the modal density,
in-band mode count and modal overlap factor (Formulas (5), (4), (6)) whose
thresholds bracket or exclude unreliable bands.

**c0 note.** ISO 10848 writes ``c0`` only as "the speed of sound in air" and
gives no number. This module defaults to ``343 m/s`` (20 °C) and exposes it as
a parameter so a facility can pin its own value.

**Frequency range (Part 1, Clause 7.5).** The mandatory one-third-octave range
is 100 Hz to 5000 Hz (18 bands). The single-number ``Kij`` is the arithmetic
mean over 200 Hz to 1250 Hz for one-third-octave bands, or over 125 Hz to
1000 Hz for octave bands (Annex A); the automatic mean is formed only when
the corresponding band set is present in the supplied frequencies. For heavy
junctions (Part 4, Clause 9) bands whose modal overlap factor is below 0.25
are bracketed and excluded from the single-number mean when the per-band
``modal_overlap`` is supplied.

**How short a structural reverberation time can be (Part 1, Clause 7.3.5).**
The decay of a damped plate is measured through a one-third-octave filter
that has a decay of its own. ISO 10848-1:2017 asks ``Ts > 70/f`` of the
traditional forward analysis of the impulse response (Formula (20); the 2006
edition printed ``Ts > 35/f``), says the time-reversal technique shall be
applied where that fails, and gives that technique a limit "approximately
four times lower". Which analysis produced a number is not something the
number says, so the functions here that take ``Ts`` with its band emit a
:class:`ReverberationTimeWarning` only at ``Ts <= 70/(4 f)``, where neither
analysis resolves the decay; a value between the two limits is reliable only
if it was measured with time reversal.
:func:`phonometry.room.decay_time` reverses time by default, and
``evaluation_range=(-5.0, -15.0)`` is the range the 2017 edition prescribes
for a structural decay (7.3.4).
"""

from __future__ import annotations

from dataclasses import KW_ONLY, dataclass
from typing import TYPE_CHECKING, Any, overload

import numpy as np

from ..._internal.bands import _OCTAVE_SPACING_MIN_RATIO
from ..._internal.boundary import settled
from ..._internal.decay_limits import (
    structural_reverberation_time_advisory,
    warn_unresolved_decay,
)
from ..._internal.frozen import OwnsArrays, read_only
from ..._internal.types import as_float_or_array
from ..._internal.validation import (
    check_engine,
    real_array,
    require_band_fraction,
    require_equal_counts,
    require_equal_shapes,
    require_ranks,
    require_same_length,
    require_scalar,
)
from ..._internal.warnings import PhonometryWarning
from .ratings import (
    ImpactRatingResult,
    WeightedRatingResult,
    weighted_impact_rating,
    weighted_rating,
)

if TYPE_CHECKING:
    import os

    from matplotlib.axes import Axes
    from numpy.typing import NDArray

    from ..._i18n import Language
    from ..._internal.types import (
        BandFraction,
        NumericArrayLike,
        RealScalar,
        RealValues,
        ReportEngine,
    )
    from ..._report.metadata import ReportMetadata

__all__ = [
    "FlankingImpactLevelResult",
    "FlankingLevelDifferenceResult",
    "ReverberationTimeWarning",
    "StrongCouplingCheck",
    "VibrationReductionResult",
    "band_mode_count",
    "check_strong_coupling",
    "critical_frequency",
    "direction_averaged_level_difference",
    "equivalent_absorption_length",
    "modal_density",
    "modal_overlap_factor",
    "normalized_flanking_impact_level",
    "normalized_flanking_level_difference",
    "total_loss_factor",
    "velocity_level_difference",
    "vibration_reduction_index",
    "vibration_reduction_index_from_flanking",
]


class ReverberationTimeWarning(PhonometryWarning):
    """A reverberation time too short for the band filter it was measured through.

    Emitted by the building functions that take a reverberation time, of a
    room or of a structure, together with the band it belongs to, when the
    value is at or under the lowest limit its standard gives: ``B T > 4`` for
    a room (ISO 3382-2:2008, 7.3, NOTE, with the bandwidth ``B`` of 7.1) and
    ``Ts > 70/(4 f)`` for a structure in a one-third-octave band
    (ISO 10848-1:2017, 7.3.5). Both are the limits of the time-reversal
    technique. A value that short is the decay of the filter, whichever
    analysis produced it, and the result computed from it is returned all the
    same.

    The higher limits of the forward analysis, ``B T > 16`` and ``Ts > 70/f``,
    are not judged: a number does not say how it was analysed.
    """


def _validate_report_request(engine: ReportEngine, language: Language) -> None:
    """Reject an unknown engine or language before a fiche is rendered.

    Shared by the three flanking result ``report`` methods: only the
    ``"reportlab"`` engine is supported, and the language must be one the
    renderers translate.
    """
    from ..._i18n import check_language

    check_language(language)
    check_engine(engine)


#: Reference equivalent sound absorption area ``A0`` for the normalized
#: flanking descriptors (ISO 10848-1:2006, Clauses 3.2/3.3): 10 m².
_REFERENCE_ABSORPTION_AREA = 10.0

#: Reference frequency ``f_ref`` in the equivalent absorption length
#: (ISO 10848-1:2006, Formula (12)): 1000 Hz (assumed critical frequency).
_REFERENCE_FREQUENCY = 1000.0

#: Reference coupling length ``l0`` (ISO 10848-1:2006, Clause 3.8 Note 3): 1 m.
_REFERENCE_LENGTH = 1.0

#: Constant ``2,2`` shared by the equivalent absorption length (Formula (12)),
#: the total loss factor ``η = 2.2/(f·Ts)`` and the modal overlap factor
#: (Part 4, Formula (6)).
_STRUCTURAL_CONSTANT = 2.2

#: ``2.2 · π²`` prefactor of the equivalent absorption length (Formula (12)).
_ABSORPTION_LENGTH_CONSTANT = _STRUCTURAL_CONSTANT * np.pi**2

#: Default speed of sound in air, in m/s (20 °C). ISO 10848 gives no value.
_DEFAULT_SPEED_OF_SOUND = 343.0

#: Constant ``1,8`` in the thin-plate critical frequency (Part 1, Formula (20)).
_CRITICAL_FREQUENCY_CONSTANT = 1.8

#: Band range of the single-number ``Kij`` (ISO 10848-1:2006 Annex A): the
#: arithmetic mean is taken over 200 Hz to 1250 Hz inclusive for
#: one-third-octave bands, or 125 Hz to 1000 Hz inclusive for octave bands.
_SINGLE_NUMBER_LOW = 200.0
_SINGLE_NUMBER_HIGH = 1250.0
_SINGLE_NUMBER_LOW_OCTAVE = 125.0
_SINGLE_NUMBER_HIGH_OCTAVE = 1000.0

#: Modal-overlap threshold below which a band is bracketed and excluded from
#: the single-number rating (ISO 10848-4:2010, Clause 9): ``M < 0,25``.
_MODAL_OVERLAP_EXCLUSION = 0.25

#: Nominal octave-band centre frequencies used to validate octave grouping.
_OCTAVE_CENTRES = (31.5, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0)

#: Median consecutive-centre-frequency ratio above which a band set is classed
#: as octave-spaced (nominal step 2) rather than one-third-octave-spaced
#: (step 2^(1/3) ≈ 1.26). One discriminant for the whole library: the value is
#: the geometric midpoint of the two IEC 61260 nominal steps, defined next to
#: the band machinery it tells apart. This module used to keep its own 1.6
#: beside the 1.5 in ``filters.frequencies`` for the same question.
_OCTAVE_STEP_THRESHOLD = _OCTAVE_SPACING_MIN_RATIO


def _as_1d(values: NumericArrayLike, name: str) -> NDArray[np.float64]:
    """Coerce to a finite 1-D float array."""
    data = np.atleast_1d(real_array(values, name))
    if data.ndim != 1:
        msg = f"'{name}' must be one-dimensional (one value per band)."
        raise ValueError(msg)
    if data.size == 0:
        msg = f"'{name}' must not be empty."
        raise ValueError(msg)
    if not np.all(np.isfinite(data)):
        msg = f"'{name}' must contain only finite values."
        raise ValueError(msg)
    return data


def _positive(value: float, name: str) -> float:
    """Validate a positive, finite scalar."""
    require_scalar(value, name)
    scalar = float(value)
    if not np.isfinite(scalar) or scalar <= 0.0:
        msg = f"'{name}' must be a positive, finite number."
        raise ValueError(msg)
    return scalar


def _positive_array(values: NumericArrayLike, name: str) -> NDArray[np.float64]:
    """Validate a 1-D array of positive, finite values."""
    data = _as_1d(values, name)
    if np.any(data <= 0.0):
        msg = f"'{name}' must contain positive values."
        raise ValueError(msg)
    return data


# --------------------------------------------------------------------------- #
# Velocity level differences (Part 1, Clauses 3.6/3.7)
# --------------------------------------------------------------------------- #
@overload
def velocity_level_difference[S1: RealScalar, S2: RealScalar](
    source_level: S1,
    receive_level: S2,
) -> float: ...


@overload
def velocity_level_difference[V: RealValues, A2: NumericArrayLike](
    source_level: V,
    receive_level: A2,
) -> NDArray[np.float64]: ...


@overload
def velocity_level_difference[S1: RealScalar, V: RealValues](
    source_level: S1,
    receive_level: V,
) -> NDArray[np.float64]: ...


@overload
def velocity_level_difference[A1: NumericArrayLike, A2: NumericArrayLike](
    source_level: A1,
    receive_level: A2,
) -> float | NDArray[np.float64]: ...


def velocity_level_difference(
    source_level: NumericArrayLike,
    receive_level: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Velocity level difference :math:`D_{\mathrm{v},ij} = L_{\mathrm{v},i} - L_{\mathrm{v},j}` (Formula (8)).

    :param source_level: Average velocity level ``Lv,i`` of the excited
        element, in dB, per band.
    :param receive_level: Average velocity level ``Lv,j`` of the receiving
        element, in dB, per band.
    :return: ``Dv,ij`` per band, in dB. A ``float`` when ``source_level`` and
        ``receive_level`` are both numbers, an array when either is a sequence or an
        array, a zero-dimensional one included.
    :raises ValueError: If the inputs are empty, non-finite, or differ in
        length.
    :raises TypeError: if ``receive_level`` or ``source_level`` holds a text or a value
        that is not a real number.
    """
    lv_i = _as_1d(source_level, "source_level")
    lv_j = _as_1d(receive_level, "receive_level")
    require_equal_counts(
        "velocity_level_difference",
        {"source_level": lv_i.size, "receive_level": lv_j.size},
        "band",
    )
    return as_float_or_array(lv_i - lv_j, like=(source_level, receive_level))


@overload
def direction_averaged_level_difference[S1: RealScalar, S2: RealScalar](
    dv_ij: S1,
    dv_ji: S2,
) -> float: ...


@overload
def direction_averaged_level_difference[V: RealValues, A2: NumericArrayLike](
    dv_ij: V,
    dv_ji: A2,
) -> NDArray[np.float64]: ...


@overload
def direction_averaged_level_difference[S1: RealScalar, V: RealValues](
    dv_ij: S1,
    dv_ji: V,
) -> NDArray[np.float64]: ...


@overload
def direction_averaged_level_difference[A1: NumericArrayLike, A2: NumericArrayLike](
    dv_ij: A1,
    dv_ji: A2,
) -> float | NDArray[np.float64]: ...


def direction_averaged_level_difference(
    dv_ij: NumericArrayLike,
    dv_ji: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Direction-averaged velocity level difference (Formula (11)).

    :math:`\overline{D}_{\mathrm{v},ij} = \frac{1}{2}(D_{\mathrm{v},ij} + D_{\mathrm{v},ji})` with
    ``Dv,ij`` measured exciting element
    ``i`` and ``Dv,ji`` exciting element ``j``. The average makes the derived
    ``Kij`` symmetric.

    :param dv_ij: ``Dv,ij`` (element ``i`` excited), in dB, per band.
    :param dv_ji: ``Dv,ji`` (element ``j`` excited), in dB, per band.
    :return: ``D̄v,ij`` per band, in dB. A ``float`` when ``dv_ij`` and ``dv_ji`` are
        both numbers, an array when either is a sequence or an array, a zero-dimensional
        one included.
    :raises ValueError: If the inputs are empty, non-finite, or differ in
        length.
    :raises TypeError: if ``dv_ij`` or ``dv_ji`` holds a text or a value that is not a
        real number.
    """
    a = _as_1d(dv_ij, "dv_ij")
    b = _as_1d(dv_ji, "dv_ji")
    require_equal_counts(
        "direction_averaged_level_difference",
        {"dv_ij": a.size, "dv_ji": b.size},
        "band",
    )
    return as_float_or_array(0.5 * (a + b), like=(dv_ij, dv_ji))


# --------------------------------------------------------------------------- #
# Structural quantities (Part 1, Clauses 3.5/3.8)
# --------------------------------------------------------------------------- #
@overload
def total_loss_factor[S: RealScalar](
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: S,
) -> float: ...


@overload
def total_loss_factor[V: RealValues](
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: V,
) -> NDArray[np.float64]: ...


@overload
def total_loss_factor[A: NumericArrayLike](
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: A,
) -> float | NDArray[np.float64]: ...


def total_loss_factor(
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
) -> float | NDArray[np.float64]:
    r"""Total loss factor :math:`\eta = 2.2 / (f \, T_\mathrm{s})` (Clause 7.3.1).

    The structural reverberation time is the one of Clause 7.3: evaluated on
    the backward-integrated impulse response, from 5 dB below the maximum
    over the 10 dB that follow in the 2017 edition (7.3.4), which
    ``phonometry.room.decay_time(..., fraction=3, evaluation_range=(-5.0,
    -15.0))`` evaluates. 7.3.5 of that edition asks :math:`T_\mathrm{s} >
    70/f` of the forward analysis and a quarter of it of the time-reversal
    technique; in terms of the result, :math:`\eta < 0.031` and
    :math:`\eta < 0.126`. A loss factor above the second is not one a
    one-third-octave decay can show.

    :param frequencies: Band centre frequency ``f``, in Hz, per band.
    :param structural_reverberation_time: Structural reverberation time
        ``Ts``, in s, per band (or a single value broadcast to all bands).
    :return: Total loss factor ``η`` (dimensionless) per band. A ``float`` for a number,
        an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If the inputs are not positive/finite or their band
        counts are incompatible.
    :raises TypeError: if ``frequencies`` or ``structural_reverberation_time`` holds a
        text or a value that is not a real number.
    :warns ReverberationTimeWarning: when ``structural_reverberation_time`` is
        not above ``70/(4 f)`` in a band (ISO 10848-1:2017, 7.3.5). The
        clause is stated for one-third-octave bands, with or without bands
        missing: bands whole octaves apart, and frequencies of no
        one-third-octave series, are not judged, and one band alone is.
    """
    return as_float_or_array(
        _advised_loss_factor(
            structural_reverberation_time,
            frequencies,
            argument="structural_reverberation_time",
        ),
        like=(frequencies,),
    )


def _advised_loss_factor(
    structural_reverberation_time: NumericArrayLike,
    frequencies: NumericArrayLike,
    *,
    argument: str,
) -> NDArray[np.float64]:
    """The loss factor of Clause 7.3.1, advising under the caller's name for the times.

    EN 15657 writes the same formula for its reception plate and measures the
    time in accordance with ISO 10848-1, so its function comes here with its
    own argument name for the advisory; the refusals are worded as
    :func:`total_loss_factor` words them.
    """
    f = _positive_array(frequencies, "frequencies")
    ts = _positive_array(structural_reverberation_time, "structural_reverberation_time")
    ts = _broadcast(ts, f.size, "structural_reverberation_time")
    warn_unresolved_decay(
        ReverberationTimeWarning,
        structural_reverberation_time_advisory(ts, f, name=argument),
    )
    return np.asarray(_STRUCTURAL_CONSTANT / (f * ts), dtype=np.float64)


@overload
def equivalent_absorption_length[S: RealScalar](
    area: float,
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: S,
    speed_of_sound: float = ...,
) -> float: ...


@overload
def equivalent_absorption_length[V: RealValues](
    area: float,
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: V,
    speed_of_sound: float = ...,
) -> NDArray[np.float64]: ...


@overload
def equivalent_absorption_length[A: NumericArrayLike](
    area: float,
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: A,
    speed_of_sound: float = ...,
) -> float | NDArray[np.float64]: ...


def equivalent_absorption_length(
    area: float,
    structural_reverberation_time: NumericArrayLike,
    *,
    frequencies: NumericArrayLike,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
) -> float | NDArray[np.float64]:
    r"""Equivalent absorption length ``aj`` (Formula (12)).

    .. math::

       a_j = \frac{2.2\,\pi^2\,S_j}{T_{\mathrm{s},j}\,c_0}
       \sqrt{\frac{f_{\mathrm{ref}}}{f}}

    with :math:`f_{\mathrm{ref}} = 1000` Hz.

    :param area: Element surface area ``Sj``, in m².
    :param structural_reverberation_time: Structural reverberation time
        ``Ts,j``, in s, per band (or a single value broadcast to all bands).
    :param frequencies: Band centre frequency ``f``, in Hz, per band.
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s
        (default 343 m/s).
    :return: Equivalent absorption length ``aj``, in m, per band. A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If any input is not positive/finite or the band counts
        are incompatible.
    :raises TypeError: if ``area`` or ``speed_of_sound`` is not a single number, or
        ``frequencies`` or ``structural_reverberation_time`` holds a text or a value
        that is not a real number.
    :warns ReverberationTimeWarning: when ``structural_reverberation_time`` is
        not above ``70/(4 f)`` in a band (ISO 10848-1:2017, 7.3.5; see
        :func:`total_loss_factor`).
    """
    length, ts, f = _checked_absorption_length(
        area, structural_reverberation_time, frequencies, speed_of_sound
    )
    warn_unresolved_decay(
        ReverberationTimeWarning,
        structural_reverberation_time_advisory(
            ts, f, name="structural_reverberation_time"
        ),
    )
    return as_float_or_array(length, like=(frequencies,))


def _checked_absorption_length(
    area: float,
    structural_reverberation_time: NumericArrayLike,
    frequencies: NumericArrayLike,
    speed_of_sound: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Formula (12) with every check of its arguments and no advisory.

    The route of a time that went through no band filter, the predicted
    ``Ts,situ`` of ISO 12354-1, which the limit of Clause 7.3.5 does not
    speak about. Returns the lengths, the times and the frequencies, one per
    band.
    """
    s = _positive(area, "area")
    c0 = _positive(speed_of_sound, "speed_of_sound")
    f = _positive_array(frequencies, "frequencies")
    length, ts = _absorption_length(
        s, structural_reverberation_time, f, c0, "structural_reverberation_time"
    )
    return length, ts, f


def _absorption_length(
    area: float,
    structural_reverberation_time: NumericArrayLike,
    frequencies: NDArray[np.float64],
    speed_of_sound: float,
    name: str,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Formula (12) per band, and the times it was given, one per band."""
    ts = _positive_array(structural_reverberation_time, name)
    ts = _broadcast(ts, frequencies.size, name)
    length = (
        _ABSORPTION_LENGTH_CONSTANT
        * area
        / (ts * speed_of_sound)
        * np.sqrt(_REFERENCE_FREQUENCY / frequencies)
    )
    return np.asarray(length, dtype=np.float64), ts


def _broadcast(
    values: NDArray[np.float64], n_bands: int, name: str
) -> NDArray[np.float64]:
    """Broadcast a scalar-per-band array to ``n_bands``, or validate the count."""
    require_scalar(n_bands, "n_bands")
    values = real_array(values, name)
    if values.size == 1:
        return np.full(n_bands, values[0], dtype=np.float64)
    if values.size != n_bands:
        msg = f"'{name}' must have one value per band (or a single value)."
        raise ValueError(msg)
    return values


# --------------------------------------------------------------------------- #
# Vibration reduction index (Part 1, Clause 3.9)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class VibrationReductionResult(OwnsArrays):
    """Per-band vibration reduction index ``Kij`` (ISO 10848-1:2006).

    :ivar frequencies: Band centre frequencies, in Hz, or ``None`` when they
        were not supplied.
    :ivar k_ij: Vibration reduction index ``Kij`` per band, in dB (Formula (13)
        or the simplified Formula (14)).
    :ivar single_number: Arithmetic-mean single-number ``K̄ij`` over
        200 Hz to 1250 Hz (one-third octave) or 125 Hz to 1000 Hz (octave)
        per Annex A, in dB, or ``None`` when the frequencies do not cover the
        corresponding band set. Bands bracketed for poor modal overlap
        (ISO 10848-4:2010 Clause 9) are excluded from the mean.
    :ivar bracketed: Per-band boolean flags, ``True`` where the modal overlap
        factor is below 0.25 so the band is bracketed and excluded from the
        single-number rating (ISO 10848-4:2010 Clause 9), or ``None`` when no
        modal overlap was supplied.
    :ivar modal_overlap: The modal overlap factor ``M`` per band the bands are
        bracketed by, or ``None`` when none was supplied. An octave band
        carries the smallest of its three one-third-octave bands, since it is
        bracketed when any of them is.
    :ivar fraction: The band set the caller states for the Annex A range the
        single number is averaged over, 3 for one-third octaves or 1 for
        octaves, as :meth:`octave_bands` states it (``fraction=1``); ``None``
        (the default, and what :func:`vibration_reduction_index` leaves) reads
        it from the spacing of the frequencies each time. One of ``1`` or ``3``.

    ``single_number`` and ``bracketed`` are read from the fields, the
    0.25 of ISO 10848-4 Clause 9 and the Annex A range, so they are not
    fields.
    """

    frequencies: NDArray[np.float64] | None
    k_ij: NDArray[np.float64]
    modal_overlap: NDArray[np.float64] | None = None
    fraction: BandFraction | None = None

    def __post_init__(self) -> None:
        """Reject a junction whose per-band columns do not share a band set.

        The ISO 10848-1 junction fiche prints one row per band under a single
        frequency header, brackets the rows whose modal overlap disqualifies
        them, and states beside the boxed Annex A mean how many bands were
        averaged and how many bracketed. Each of those steps pairs the arrays
        by position, and each of them refuses a disagreement without naming a
        field: the in-mean mask crosses ``bracketed`` with the Annex A range
        and raises a broadcast error, the value table reads ``k_ij`` row by row
        and raises an ``IndexError`` from inside its loop, and the ``Kij(f)``
        curve the fiche embeds raises matplotlib's shape message. What none of
        them names is the field that disagrees, and none of them questions the
        boxed Annex A mean either: it is carried already formed, not recomputed
        from the arrays the table prints beside it.

        :raises ValueError: if the frequencies, ``Kij`` and the bracketing mask
            do not agree on how many bands there are.
        :raises TypeError: if ``fraction`` is not an integer (a word, a flag or a
            float).
        """
        require_ranks(self, frequencies=1, k_ij=1, modal_overlap=1)
        require_same_length(self, "frequencies", "k_ij", "modal_overlap")
        if self.fraction is not None:
            object.__setattr__(
                self, "fraction", require_band_fraction(self.fraction, "fraction")
            )

    @property
    def bracketed(self) -> NDArray[np.bool_] | None:
        """Per band, whether the modal overlap is below 0.25 (ISO 10848-4 Clause 9).

        ``None`` when no modal overlap was supplied.
        """
        if self.modal_overlap is None:
            return None
        return np.asarray(
            np.asarray(self.modal_overlap) < _MODAL_OVERLAP_EXCLUSION, dtype=np.bool_
        )

    @property
    def single_number(self) -> float | None:
        """The Annex A mean ``K̄ij`` over the bands not bracketed, in dB, or ``None``."""
        fraction = (
            _detect_fraction(self.frequencies)
            if self.fraction is None
            else self.fraction
        )
        return _single_number_kij(
            self.frequencies, self.k_ij, bracketed=self.bracketed, fraction=fraction
        )

    def octave_bands(self) -> VibrationReductionResult:
        r"""Combine one-third-octave ``Kij`` into octave bands.

        :math:`K_{ij,\mathrm{oct}} =
        -10 \log_{10}\!\left[ \tfrac{1}{3} \sum 10^{-K_{ij}/10} \right]`
        over each group of three
        one-third-octave bands (Part 2/3/4). Requires a band count that is a
        multiple of three and, for the frequency labels, that frequencies were
        supplied; supplied frequencies must group into whole octave triples
        (lower/centre/upper one-third around an octave centre). The octave
        single-number ``K̄ij`` is averaged over 125 Hz to 1000 Hz (Annex A).
        An octave band is bracketed when any of its one-third-octave bands is.

        :return: A new :class:`VibrationReductionResult` on octave centres.
        :raises ValueError: If the band count is not a multiple of three, or
            the frequencies do not open on complete octave triples.
        """
        if self.k_ij.size % 3 != 0:
            msg = "octave_bands() needs a band count that is a multiple of three."
            raise ValueError(msg)
        groups = self.k_ij.reshape(-1, 3)
        oct_k = -10.0 * np.log10(np.mean(10.0 ** (-groups / 10.0), axis=1))
        oct_f: NDArray[np.float64] | None = None
        if self.frequencies is not None:
            freq_groups = self.frequencies.reshape(-1, 3)
            _validate_octave_triples(freq_groups)
            oct_f = freq_groups[:, 1]
        oct_overlap: NDArray[np.float64] | None = None
        if self.modal_overlap is not None:
            oct_overlap = np.min(np.asarray(self.modal_overlap).reshape(-1, 3), axis=1)
        return VibrationReductionResult(
            frequencies=oct_f,
            k_ij=oct_k,
            modal_overlap=oct_overlap,
            fraction=1,
        )

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot ``Kij`` against frequency.

        Requires matplotlib (the ``[plot]`` extra); returns the
        :class:`~matplotlib.axes.Axes`.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_vibration_reduction

        check_language(language)
        return plot_vibration_reduction(self, ax=ax, language=language, **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
    ) -> str:
        """Render a vibration reduction index ``Kij`` junction fiche to a PDF.

        Writes the one-page ISO 10848-1:2006 junction-characterization report:
        the standard-basis line, an optional metadata header, the per-band
        ``Kij`` table beside the ``Kij(f)`` curve, the boxed single-number mean
        ``Kij`` (Annex A band range) with the count of averaged and bracketed
        bands, the measurement statement and a footer. Bands bracketed for poor
        modal overlap (ISO 10848-4:2010 Clause 9) are printed in brackets and
        excluded from the single number.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata`; ``None``
            produces a lightweight fiche (body, result and disclaimer only).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When ``True``, the per-band table adds a column stating
            whether each band enters the single-number mean.
        :param language: Fiche language: ``"en"`` (default, English) or ``"es"``
            (Spanish, with a comma decimal separator).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is unknown or the result carries no
            band centre frequencies.
        :raises ImportError: If reportlab is not installed
            (the ``[report]`` extra), or matplotlib is missing for
            the embedded figure (the ``[plot]`` extra).
        """
        _validate_report_request(engine, language)
        from ..._report.iso10848 import render_vibration_reduction_report

        return render_vibration_reduction_report(
            self, path, metadata=metadata, verbose=verbose, language=language
        )


def _validate_octave_triples(freq_groups: NDArray[np.float64]) -> None:
    r"""Require each frequency triple to be the thirds of one octave band.

    Each group of three one-third-octave centres must open on an octave
    triple: the middle frequency is a nominal octave centre and the outer
    two sit one third below/above it (ratio :math:`2^{1/3}`, 6 % tolerance).
    """
    centres = np.asarray(_OCTAVE_CENTRES)
    for low, mid, high in freq_groups:
        nearest = centres[np.argmin(np.abs(centres - mid))]
        third = 2.0 ** (1.0 / 3.0)
        aligned = (
            abs(mid - nearest) <= 0.06 * nearest
            and abs(low - mid / third) <= 0.06 * (mid / third)
            and abs(high - mid * third) <= 0.06 * (mid * third)
        )
        if not aligned:
            msg = (
                "octave_bands() needs whole octave triples: the group "
                f"({low:g}, {mid:g}, {high:g}) Hz is not the three "
                "one-third-octave bands of one octave. Start the input at "
                "the lower third of an octave band."
            )
            raise ValueError(msg)


def _detect_fraction(frequencies: NDArray[np.float64] | None) -> int:
    """1 (octaves) when consecutive centres step by ~2, else 3 (one-third octaves)."""
    # The fewest values the step below can work with, not a quantity.
    if frequencies is None or frequencies.size < 2:  # noqa: PLR2004
        return 3
    ratio = float(np.median(frequencies[1:] / frequencies[:-1]))
    return 1 if ratio > _OCTAVE_STEP_THRESHOLD else 3


def _single_number_kij(
    frequencies: NDArray[np.float64] | None,
    k_ij: NDArray[np.float64],
    *,
    bracketed: NDArray[np.bool_] | None = None,
    fraction: int = 3,
) -> float | None:
    """Arithmetic-mean ``K̄ij`` (Annex A), or ``None``.

    Averages over 200-1250 Hz (one-third octave) or 125-1000 Hz (octave).
    Bands flagged as ``bracketed`` (modal overlap below 0.25, ISO 10848-4
    Clause 9) are excluded; the mean is ``None`` if no band remains. The
    average runs over the bands *present* inside the range: a spectrum that
    does not cover the full Annex A range yields the mean of its available
    in-range bands (the standard's measurement procedure covers the full
    range, so partial coverage indicates incomplete input data).
    """
    if frequencies is None:
        return None
    if fraction == 1:
        low, high = _SINGLE_NUMBER_LOW_OCTAVE, _SINGLE_NUMBER_HIGH_OCTAVE
    else:
        low, high = _SINGLE_NUMBER_LOW, _SINGLE_NUMBER_HIGH
    mask = (frequencies >= low) & (frequencies <= high)
    if bracketed is not None:
        mask &= ~bracketed
    if not np.any(mask):
        return None
    return float(np.mean(k_ij[mask]))


def vibration_reduction_index(
    velocity_level_difference: NumericArrayLike,
    junction_length: float,
    area_i: float,
    area_j: float,
    *,
    frequencies: NumericArrayLike | None = None,
    structural_reverberation_time_i: NumericArrayLike | None = None,
    structural_reverberation_time_j: NumericArrayLike | None = None,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
    modal_overlap: NumericArrayLike | None = None,
) -> VibrationReductionResult:
    r"""Vibration reduction index ``Kij`` (Formula (13), or simplified (14)).

    :math:`K_{ij} = \overline{D}_{\mathrm{v},ij} + 10 \log_{10}(l_{ij} / \sqrt{a_i a_j})`.
    When the structural reverberation
    times and the frequencies are supplied, the equivalent absorption lengths
    ``ai``, ``aj`` come from Formula (12) and the full Formula (13) is used.
    Otherwise the lightweight, well-damped simplification
    :math:`a_j = S_j / l_0` (:math:`l_0 = 1` m) applies and Formula (14),
    :math:`K_{ij} = \overline{D}_{\mathrm{v},ij} + 10 \log_{10}(l_{ij} / \sqrt{S_i S_j})`,
    is used.

    :param velocity_level_difference: Direction-averaged velocity level
        difference ``D̄v,ij`` (see :func:`direction_averaged_level_difference`),
        in dB, per band.
    :param junction_length: Common-edge junction length ``lij``, in m.
    :param area_i: Area ``Si`` of element ``i``, in m².
    :param area_j: Area ``Sj`` of element ``j``, in m².
    :param frequencies: Band centre frequencies, in Hz. Required for Formula (12)
        and for the single-number mean; optional for the simplified form.
    :param structural_reverberation_time_i: ``Ts,i`` per band (or a single
        value), in s. Supply together with ``structural_reverberation_time_j``
        and ``frequencies`` to use Formula (12); omit for the simplified form.
    :param structural_reverberation_time_j: ``Ts,j`` per band (or a single
        value), in s.
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s.
    :param modal_overlap: Modal overlap factor ``M`` per band for the heavier
        (least-overlapped) of the two elements (see
        :func:`modal_overlap_factor`). When supplied, bands with
        :math:`M < 0.25`
        are flagged as bracketed and excluded from the single-number ``K̄ij``
        (ISO 10848-4:2010, Clause 9).
    :return: A :class:`VibrationReductionResult`.
    :raises ValueError: On incompatible band counts, non-positive geometry, or
        if only one of the two structural reverberation times is supplied.
    :raises TypeError: if ``area_i``, ``area_j`` or ``junction_length`` is not a single
        number, or ``frequencies``, ``modal_overlap``,
        ``structural_reverberation_time_i``, ``structural_reverberation_time_j`` or
        ``velocity_level_difference`` holds a text or a value that is not a real
        number, or ``speed_of_sound`` is not a single number.
    :warns ReverberationTimeWarning: when either structural reverberation
        time is not above ``70/(4 f)`` in a band (ISO 10848-1:2017, 7.3.5; see
        :func:`total_loss_factor`), once for the two.
    """
    require_scalar(speed_of_sound, "speed_of_sound")
    dv = _as_1d(velocity_level_difference, "velocity_level_difference")
    lij = _positive(junction_length, "junction_length")
    s_i = _positive(area_i, "area_i")
    s_j = _positive(area_j, "area_j")

    freq = None if frequencies is None else _positive_array(frequencies, "frequencies")
    if freq is not None:
        require_equal_counts(
            "vibration_reduction_index",
            {"velocity_level_difference": dv.size, "frequencies": freq.size},
            "band",
        )

    ts_given = (structural_reverberation_time_i is not None) + (
        structural_reverberation_time_j is not None
    )
    if ts_given == 1:
        msg = "Supply both structural reverberation times (i and j) or neither."
        raise ValueError(msg)

    advisories: list[str | None] = []
    if (
        structural_reverberation_time_i is not None
        and structural_reverberation_time_j is not None
    ):
        if freq is None:
            msg = (
                "'frequencies' is required when structural reverberation times are "
                "supplied (Formula (12))."
            )
            raise ValueError(msg)
        c0 = _positive(speed_of_sound, "speed_of_sound")
        a_i, ts_i = _absorption_length(
            s_i,
            structural_reverberation_time_i,
            freq,
            c0,
            "structural_reverberation_time_i",
        )
        a_j, ts_j = _absorption_length(
            s_j,
            structural_reverberation_time_j,
            freq,
            c0,
            "structural_reverberation_time_j",
        )
        advisories = [
            structural_reverberation_time_advisory(ts, freq, name=name)
            for ts, name in (
                (ts_i, "structural_reverberation_time_i"),
                (ts_j, "structural_reverberation_time_j"),
            )
        ]
    else:
        a_i = np.full(dv.size, s_i / _REFERENCE_LENGTH, dtype=np.float64)
        a_j = np.full(dv.size, s_j / _REFERENCE_LENGTH, dtype=np.float64)

    m: NDArray[np.float64] | None = None
    if modal_overlap is not None:
        m = _positive_array(modal_overlap, "modal_overlap")
        m = _broadcast(m, dv.size, "modal_overlap")

    k_ij = dv + 10.0 * np.log10(lij / np.sqrt(a_i * a_j))
    # Every refusal is behind: the advisory of the two times is said once.
    warn_unresolved_decay(ReverberationTimeWarning, *advisories)
    # The bands bracketed below the 0.25 of ISO 10848-4 Clause 9, the band
    # set of the Annex A range and the Annex A mean are read by the result
    # from the frequencies and the modal overlap it keeps.
    return VibrationReductionResult(
        frequencies=freq,
        k_ij=k_ij,
        modal_overlap=m,
    )


def vibration_reduction_index_from_flanking(
    normalized_flanking_level_difference: NumericArrayLike,
    reduction_index_i: NumericArrayLike,
    reduction_index_j: NumericArrayLike,
    junction_length: float,
    area_i: float,
    area_j: float,
    absorption_length_i: NumericArrayLike,
    absorption_length_j: NumericArrayLike,
    *,
    reference_area: float = _REFERENCE_ABSORPTION_AREA,
) -> float | NDArray[np.float64]:
    r"""Indirect ``Kij`` from the normalized flanking level difference.

    ISO 10848-1:2006, Clause 4.3.1 Note 2 (unnumbered):

    .. math::

       K_{ij} = D_\mathrm{n,f} - \frac{R_i + R_j}{2}
       - 10 \log_{10}\frac{\sqrt{a_i a_j}}{l_{ij}}
       + 10 \log_{10}\frac{\sqrt{S_i S_j}}{A_0}

    The standard warns this holds only for resonant-only transmission; measured
    ``R`` also includes forced transmission, so a direct measurement of ``Kij``
    (Formula (13)) is preferred. Provided for completeness.

    :param normalized_flanking_level_difference: ``Dn,f`` per band, in dB.
    :param reduction_index_i: Sound reduction index ``Ri`` per band, in dB.
    :param reduction_index_j: Sound reduction index ``Rj`` per band, in dB.
    :param junction_length: ``lij``, in m.
    :param area_i: ``Si``, in m².
    :param area_j: ``Sj``, in m².
    :param absorption_length_i: ``ai`` per band, in m.
    :param absorption_length_j: ``aj`` per band, in m.
    :param reference_area: ``A0``, in m² (default 10 m²).
    :return: ``Kij`` per band, in dB. A ``float`` when
        ``normalized_flanking_level_difference``, ``reduction_index_i``,
        ``reduction_index_j``, ``absorption_length_i`` and ``absorption_length_j`` are
        all numbers, an array when one of them is a sequence or an array, a
        zero-dimensional one included.
    :raises ValueError: On incompatible band counts or non-positive geometry.
    :raises TypeError: if ``area_i``, ``area_j``, ``junction_length`` or
        ``reference_area`` is not a single number, or ``absorption_length_i``,
        ``absorption_length_j``, ``normalized_flanking_level_difference``,
        ``reduction_index_i`` or ``reduction_index_j`` holds a text or a value that is
        not a real number.
    """
    dn_f = _as_1d(
        normalized_flanking_level_difference, "normalized_flanking_level_difference"
    )
    r_i = _as_1d(reduction_index_i, "reduction_index_i")
    r_j = _as_1d(reduction_index_j, "reduction_index_j")
    a_i = _positive_array(absorption_length_i, "absorption_length_i")
    a_j = _positive_array(absorption_length_j, "absorption_length_j")
    lij = _positive(junction_length, "junction_length")
    s_i = _positive(area_i, "area_i")
    s_j = _positive(area_j, "area_j")
    a0 = _positive(reference_area, "reference_area")
    require_equal_shapes(
        "vibration_reduction_index_from_flanking",
        {
            "normalized_flanking_level_difference": dn_f.shape,
            "reduction_index_i": r_i.shape,
            "reduction_index_j": r_j.shape,
            "absorption_length_i": a_i.shape,
            "absorption_length_j": a_j.shape,
        },
        "band",
    )
    k_ij = (
        dn_f
        - 0.5 * (r_i + r_j)
        - 10.0 * np.log10(np.sqrt(a_i * a_j) / lij)
        + 10.0 * np.log10(np.sqrt(s_i * s_j) / a0)
    )
    return as_float_or_array(
        k_ij,
        like=(
            normalized_flanking_level_difference,
            reduction_index_i,
            reduction_index_j,
            absorption_length_i,
            absorption_length_j,
        ),
    )


# --------------------------------------------------------------------------- #
# Overall flanking descriptors (Part 1, Clauses 3.2/3.3)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class FlankingLevelDifferenceResult(OwnsArrays):
    r"""Normalized flanking level difference ``Dn,f`` (airborne, Formula (4)).

    :ivar d_n_f: :math:`D_\mathrm{n,f} = L_1 - L_2 - 10 \log_{10}(A/A_0)` per band, in dB.
    :ivar rating: Single-number ``Dn,f,w`` with ``C``/``Ctr`` (ISO 717-1), or
        ``None`` when the band count is neither 16 nor 5.
    """

    d_n_f: NDArray[np.float64]
    rating: WeightedRatingResult | None

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot ``Dn,f`` against the shifted ISO 717-1 reference curve.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        if self.rating is None:
            msg = (
                "No single-number rating is available to plot (need 16 "
                "one-third-octave or 5 octave bands)."
            )
            raise ValueError(msg)
        return self.rating.plot(ax=ax, language=language, **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
        part: int | np.integer[Any] = 2,
    ) -> str:
        """Render a normalized flanking level difference ``Dn,f`` fiche to a PDF.

        Writes the one-page airborne flanking-transmission report of the
        ISO 10848 series: the standard-basis line naming the part governing
        the tested construction, an optional metadata header, the per-band
        ``Dn,f`` table beside the measured-versus-shifted-ISO 717-1
        reference curve, the boxed single-number ``Dn,f,w (C; Ctr)``, the
        measurement statement, an optional requirement verdict and a footer.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata`; ``None``
            produces a lightweight fiche (body, rating and disclaimer only).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When ``True``, the left table shows the ISO 717
            evaluation per band (the ``Dn,f`` value, the shifted reference and
            the unfavourable deviation) instead of the two-column form.
        :param language: Fiche language: ``"en"`` (default, English) or ``"es"``
            (Spanish, with a comma decimal separator).
        :param part: The ISO 10848 part governing the tested construction and
            named in the basis line: ``2`` (lightweight elements, default,
            ISO 10848-2:2006), ``3`` (lightweight elements with a junction of
            substantial influence, ISO 10848-3:2006) or ``4`` (heavy, Type A
            elements, ISO 10848-4:2010).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is unknown, ``part`` is not 2, 3 or
            4, or the result has no single-number rating (the band count is
            neither 16 nor 5).
        :raises ImportError: If reportlab is not installed
            (the ``[report]`` extra), or matplotlib is missing for
            the embedded figure (the ``[plot]`` extra).
        """
        _validate_report_request(engine, language)
        if self.rating is None:
            msg = (
                "The Dn,f report needs the ISO 717-1 single-number rating; "
                "supply 16 one-third-octave or 5 octave bands."
            )
            raise ValueError(msg)
        from ..._report.iso10848 import render_flanking_level_difference_report

        return render_flanking_level_difference_report(
            self,
            path,
            metadata=metadata,
            verbose=verbose,
            language=language,
            part=part,
        )


@dataclass(frozen=True)
class FlankingImpactLevelResult(OwnsArrays):
    r"""Normalized flanking impact level ``Ln,f`` (Formula (5)).

    :ivar l_n_f: :math:`L_\mathrm{n,f} = L_2 + 10 \log_{10}(A/A_0)` per band, in dB.
    :ivar rating: Single-number ``Ln,f,w`` with ``CI`` (ISO 717-2), or ``None``
        when the band count is neither 16 nor 5.
    """

    l_n_f: NDArray[np.float64]
    rating: ImpactRatingResult | None

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        """Plot ``Ln,f`` against the shifted ISO 717-2 reference curve.

        :param language: The language of the labels: ``"en"`` or ``"es"``.
        """
        if self.rating is None:
            msg = (
                "No single-number rating is available to plot (need 16 "
                "one-third-octave or 5 octave bands)."
            )
            raise ValueError(msg)
        return self.rating.plot(ax=ax, language=language, **kwargs)

    def report(
        self,
        path: str | os.PathLike[str],
        *,
        metadata: ReportMetadata | None = None,
        engine: ReportEngine = "reportlab",
        verbose: bool = False,
        language: Language = "en",
        part: int | np.integer[Any] = 2,
    ) -> str:
        """Render a normalized flanking impact level ``Ln,f`` fiche to a PDF.

        Writes the one-page impact flanking-transmission report of the
        ISO 10848 series: the standard-basis line naming the part governing
        the tested construction, an optional metadata header, the per-band
        ``Ln,f`` table beside the measured-versus-shifted-ISO 717-2
        reference curve, the boxed single-number ``Ln,f,w (CI)``, the
        measurement statement, an optional requirement verdict and a footer.

        :param path: Destination path of the PDF file.
        :param metadata: Optional :class:`~phonometry.ReportMetadata`; ``None``
            produces a lightweight fiche (body, rating and disclaimer only).
        :param engine: Rendering back end; only ``"reportlab"`` is supported.
        :param verbose: When ``True``, the left table shows the ISO 717
            evaluation per band (the ``Ln,f`` value, the shifted reference and
            the unfavourable deviation) instead of the two-column form.
        :param language: Fiche language: ``"en"`` (default, English) or ``"es"``
            (Spanish, with a comma decimal separator).
        :param part: The ISO 10848 part governing the tested construction and
            named in the basis line: ``2`` (lightweight elements, default,
            ISO 10848-2:2006), ``3`` (lightweight elements with a junction of
            substantial influence, ISO 10848-3:2006) or ``4`` (heavy, Type A
            elements, ISO 10848-4:2010).
        :return: The written ``path`` as a :class:`str`.
        :raises ValueError: If ``engine`` is unknown, ``part`` is not 2, 3 or
            4, or the result has no single-number rating (the band count is
            neither 16 nor 5).
        :raises ImportError: If reportlab is not installed
            (the ``[report]`` extra), or matplotlib is missing for
            the embedded figure (the ``[plot]`` extra).
        """
        _validate_report_request(engine, language)
        if self.rating is None:
            msg = (
                "The Ln,f report needs the ISO 717-2 single-number rating; "
                "supply 16 one-third-octave or 5 octave bands."
            )
            raise ValueError(msg)
        from ..._report.iso10848 import render_flanking_impact_level_report

        return render_flanking_impact_level_report(
            self,
            path,
            metadata=metadata,
            verbose=verbose,
            language=language,
            part=part,
        )


def normalized_flanking_level_difference(
    source_level: NumericArrayLike,
    receive_level: NumericArrayLike,
    absorption_area: NumericArrayLike,
    *,
    reference_area: float = _REFERENCE_ABSORPTION_AREA,
    fraction: BandFraction | np.integer[Any] | None = None,
) -> FlankingLevelDifferenceResult:
    r"""Normalized flanking level difference ``Dn,f`` (airborne, Formula (4)).

    :math:`D_\mathrm{n,f} = L_1 - L_2 - 10 \log_{10}(A/A_0)` with the reference absorption
    area :math:`A_0 = 10` m².

    :param source_level: Source-room average SPL ``L1`` per band, in dB.
    :param receive_level: Receiving-room average SPL ``L2`` per band, in dB.
    :param absorption_area: Receiving-room equivalent absorption area ``A`` per
        band, in m².
    :param reference_area: ``A0``, in m² (default 10 m²).
    :param fraction: Band set passed to
        :func:`phonometry.building.weighted_rating`, 3 for one-third octaves
        or 1 for octaves; read from the number of bands when ``None``. One of ``1`` or
        ``3``.
    :return: A :class:`FlankingLevelDifferenceResult`; the single-number
        rating is formed only for 16 (one-third-octave) or 5 (octave) bands.
    :raises ValueError: On incompatible band counts or non-positive areas.
    :raises TypeError: if ``reference_area`` is not a single number, or ``fraction`` is
        not an integer (a word, a flag or a float), or ``absorption_area``,
        ``receive_level`` or ``source_level`` holds a text or a value that is not a real
        number.
    """
    l1 = _as_1d(source_level, "source_level")
    l2 = _as_1d(receive_level, "receive_level")
    area = _positive_array(absorption_area, "absorption_area")
    a0 = _positive(reference_area, "reference_area")
    require_equal_counts(
        "normalized_flanking_level_difference",
        {
            "source_level": l1.size,
            "receive_level": l2.size,
            "absorption_area": area.size,
        },
        "band",
    )
    d_n_f = l1 - l2 - 10.0 * np.log10(area / a0)
    rating = _maybe_rating(d_n_f, fraction)
    return FlankingLevelDifferenceResult(d_n_f=d_n_f, rating=rating)


def normalized_flanking_impact_level(
    receive_level: NumericArrayLike,
    absorption_area: NumericArrayLike,
    *,
    reference_area: float = _REFERENCE_ABSORPTION_AREA,
    fraction: BandFraction | np.integer[Any] | None = None,
) -> FlankingImpactLevelResult:
    r"""Normalized flanking impact level ``Ln,f`` (Formula (5)).

    :math:`L_\mathrm{n,f} = L_2 + 10 \log_{10}(A/A_0)` with the reference absorption
    area :math:`A_0 = 10` m², from the receiving-room impact level with the
    tapping machine on the source-room floor.

    :param receive_level: Receiving-room average impact SPL ``L2`` per band,
        in dB.
    :param absorption_area: Receiving-room equivalent absorption area ``A`` per
        band, in m².
    :param reference_area: ``A0``, in m² (default 10 m²).
    :param fraction: Band set passed to
        :func:`phonometry.building.weighted_impact_rating`, 3 for one-third
        octaves or 1 for octaves; read from the number of bands when ``None``. One of
        ``1`` or ``3``.
    :return: A :class:`FlankingImpactLevelResult`; the single-number rating is
        formed only for 16 (one-third-octave) or 5 (octave) bands.
    :raises ValueError: On incompatible band counts or non-positive areas.
    :raises TypeError: if ``reference_area`` is not a single number, or ``fraction`` is
        not an integer (a word, a flag or a float), or ``absorption_area`` or
        ``receive_level`` holds a text or a value that is not a real number.
    """
    l2 = _as_1d(receive_level, "receive_level")
    area = _positive_array(absorption_area, "absorption_area")
    a0 = _positive(reference_area, "reference_area")
    require_equal_counts(
        "normalized_flanking_impact_level",
        {"receive_level": l2.size, "absorption_area": area.size},
        "band",
    )
    l_n_f = l2 + 10.0 * np.log10(area / a0)
    rating: ImpactRatingResult | None = None
    if l_n_f.size in (16, 5):
        rating = weighted_impact_rating(l_n_f, fraction)
    return FlankingImpactLevelResult(l_n_f=l_n_f, rating=rating)


def _maybe_rating(
    values: NDArray[np.float64], fraction: BandFraction | np.integer[Any] | None
) -> WeightedRatingResult | None:
    """Form the ISO 717-1 rating when the band count is 16 or 5, else ``None``."""
    if values.size in (16, 5):
        return weighted_rating(values, fraction)
    return None


# --------------------------------------------------------------------------- #
# Validity criteria (Part 1 Formulas (15)/(20); Part 4 Formulas (4)-(6))
# --------------------------------------------------------------------------- #
def critical_frequency(
    longitudinal_wave_speed: float,
    thickness_m: float,
    *,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
) -> float:
    r"""Thin-plate critical frequency ``fc`` (Part 1, Formula (20)).

    :math:`f_\mathrm{c} = c_0^2 / (1.8 \, c_\mathrm{L} \, h)` for a homogeneous
    isotropic element. The constant 1.8 already carries the
    :math:`2\pi/\sqrt{12}` factor of the thin-plate dispersion relation, so for
    a plate whose bending stiffness and mass are mutually consistent this
    equals :func:`phonometry.vibration.coincidence_frequency` (Hopkins Eq.
    2.201) to within the rounding of the constant.

    .. note::
        The printed ISO 10848-1:2006 Formula (20) carries a spurious extra
        ``π`` in the denominator (:math:`1.8 \, c_\mathrm{L} \, h \, \pi`), which
        would misplace
        ``fc`` by a factor π; the π-free form implemented here is the one
        ISO 10848-1:2017 restores in its Formula (5), ISO 12354-1:2017
        prints in its symbol definitions
        (:math:`f_\mathrm{c} = c_0^2/(1.8 \, c_\mathrm{L} t)`) and
        Hopkins Eq. 2.201 derives. See ``docs/ERRATA.md``.

    :param longitudinal_wave_speed: Longitudinal wave speed ``cL``, in m/s.
    :param thickness_m: Element thickness ``h``, in m.
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s.
    :return: Critical frequency ``fc``, in Hz.
    :raises ValueError: If any input is not positive/finite.
    :raises TypeError: if ``longitudinal_wave_speed``, ``speed_of_sound`` or
        ``thickness_m`` is not a single number.
    """
    c0 = _positive(speed_of_sound, "speed_of_sound")
    c_l = _positive(longitudinal_wave_speed, "longitudinal_wave_speed")
    h = _positive(thickness_m, "thickness_m")
    return c0**2 / (_CRITICAL_FREQUENCY_CONSTANT * c_l * h)


@dataclass(frozen=True)
class StrongCouplingCheck(OwnsArrays):
    r"""The strong-coupling condition of Part 1, Formula (15), band by band.

    Where the elements are so strongly coupled that they cannot be taken as
    separate SEA subsystems, the measured ``Kij`` may not be relevant (Part
    1, 4.3.1 a) and 4.3.3); the coupling is weak enough for it only where

    .. math::

       D_{\mathrm{v},ij} \ge 3 - 10 \lg
       \frac{m_i f_{\mathrm{c}j}}{m_j f_{\mathrm{c}i}}

    The difference is the one-way ``Dv,ij`` from element ``i`` to element
    ``j``, not the direction average: the threshold changes when ``i`` and
    ``j`` swap, so each direction is judged on its own.

    The threshold and the verdicts are read from the two elements and the
    measured differences, so they are not fields: a check cannot be built
    against another threshold.

    :ivar velocity_level_difference: Velocity level difference ``Dv,ij``
        per band, element ``i`` excited, in dB.
    :ivar mass_i: Mass per unit area ``mi`` of element ``i``, in kg/m².
    :ivar mass_j: Mass per unit area ``mj`` of element ``j``, in kg/m².
    :ivar critical_frequency_i: Critical frequency ``fci`` of element ``i``,
        in Hz.
    :ivar critical_frequency_j: Critical frequency ``fcj`` of element ``j``,
        in Hz.
    :ivar frequencies: The band centre frequencies of the differences, in Hz,
        or ``None`` where the bands were not named; only the plot reads them.
    """

    velocity_level_difference: NDArray[np.float64]
    _: KW_ONLY
    mass_i: float
    mass_j: float
    critical_frequency_i: float
    critical_frequency_j: float
    frequencies: NDArray[np.float64] | None = None

    def __post_init__(self) -> None:
        """Reject differences or elements the formula cannot judge.

        :raises ValueError: For differences that are not a finite 1-D array,
            an element quantity that is not positive and finite, or band
            frequencies that are not one positive value per band.
        :raises TypeError: if ``frequencies`` or ``velocity_level_difference`` holds a
            text or a value that is not a real number.
        """
        difference = _as_1d(self.velocity_level_difference, "velocity_level_difference")
        object.__setattr__(self, "velocity_level_difference", read_only(difference))
        for name in (
            "mass_i",
            "mass_j",
            "critical_frequency_i",
            "critical_frequency_j",
        ):
            _positive(getattr(self, name), name)
        if self.frequencies is not None:
            freqs = _as_1d(self.frequencies, "frequencies")
            if freqs.size != difference.size or np.any(freqs <= 0.0):
                msg = (
                    "'frequencies' must be one positive centre frequency per "
                    f"band of 'velocity_level_difference', {difference.size} of "
                    f"them; got {freqs.size}."
                )
                raise ValueError(msg)
            object.__setattr__(self, "frequencies", read_only(freqs))

    @property
    def min_velocity_level_difference(self) -> float:
        r"""The least ``Dv,ij``, :math:`3 - 10 \lg (m_i f_{\mathrm{c}j} / (m_j f_{\mathrm{c}i}))`, in dB."""
        ratio = (self.mass_i * self.critical_frequency_j) / (
            self.mass_j * self.critical_frequency_i
        )
        return float(3.0 - 10.0 * np.log10(ratio))

    @property
    def holds(self) -> NDArray[np.bool_]:
        """Whether the inequality holds in each band.

        Judged settled: for two like elements the threshold is 3 dB to the
        last bits of the logarithm of a ratio that is 1 in decimal.
        """
        difference = np.asarray(self.velocity_level_difference, dtype=np.float64)
        return np.asarray(
            settled(difference - self.min_velocity_level_difference) >= 0.0,
            dtype=np.bool_,
        )

    @property
    def passes(self) -> bool:
        """The verdict: the inequality holds in every band given.

        In none of them, then, does strong coupling put ``Kij`` in doubt.
        """
        return bool(np.all(self.holds))

    def __bool__(self) -> bool:
        """Refuse to stand in for the verdict it carries.

        :raises TypeError: Always; the verdict is :attr:`passes`, and band by
            band :attr:`holds`.
        """
        msg = "a StrongCouplingCheck has no truth value; read its '.passes' or '.holds'"
        raise TypeError(msg)

    def plot(
        self, ax: Axes | None = None, *, language: Language = "en", **kwargs: Any
    ) -> Axes:
        r"""Plot ``Dv,ij`` band by band against the bound of Formula (15).

        The bound :math:`3 - 10 \lg (m_i f_{\mathrm{c}j} / (m_j
        f_{\mathrm{c}i}))` is drawn across the bands with the side under it
        shaded, where the elements are strongly coupled and ``Kij`` may not be
        relevant, and a band where the inequality does not hold is marked.

        Requires matplotlib (the ``[plot]`` extra).

        :param ax: Existing axes, or ``None`` to create a figure.
        :param language: Label language, ``"en"`` (default) or ``"es"``.
        :param kwargs: Forwarded to the ``Dv,ij`` curve.
        :return: The axes.
        """
        from ..._i18n import check_language
        from ..._plot.building import plot_strong_coupling_check

        check_language(language)
        return plot_strong_coupling_check(self, ax=ax, language=language, **kwargs)


def check_strong_coupling(
    velocity_level_difference: NumericArrayLike,
    mass_i: float,
    mass_j: float,
    critical_frequency_i: float,
    critical_frequency_j: float,
    *,
    frequencies: NumericArrayLike | None = None,
) -> StrongCouplingCheck:
    r"""Is the coupling of the two elements weak enough for ``Kij``? (Part 1, Formula (15)).

    The measured ``Kij`` may not be relevant, the elements being strongly
    coupled, in a band where
    :math:`D_{\mathrm{v},ij} \ge 3 - 10 \log_{10}\frac{m_i f_{\mathrm{c}j}}{m_j f_{\mathrm{c}i}}`
    does not hold (Part 1, 4.3.3).

    :param velocity_level_difference: Velocity level difference ``Dv,ij``
        per band from element ``i`` (excited) to element ``j``, in dB; one
        direction, not the average of both.
    :param mass_i: Mass per unit area ``mi`` of element ``i``, in kg/m².
    :param mass_j: Mass per unit area ``mj`` of element ``j``, in kg/m².
    :param critical_frequency_i: Critical frequency ``fci`` of element ``i``,
        in Hz.
    :param critical_frequency_j: Critical frequency ``fcj`` of element ``j``,
        in Hz.
    :param frequencies: The band centre frequencies of the differences, in
        Hz, for the plot to name the bands by; ``None`` (the default) numbers
        them.
    :return: The verdict, as a :class:`StrongCouplingCheck`; band by band in
        its :attr:`~StrongCouplingCheck.holds`.
    :raises ValueError: If any scalar input is not positive/finite, or the
        band frequencies are not one positive value per band.
    :raises TypeError: if ``critical_frequency_i``, ``critical_frequency_j``, ``mass_i``
        or ``mass_j`` is not a single number, or ``frequencies`` or
        ``velocity_level_difference`` holds a text or a value that is not a real number.
    """
    return StrongCouplingCheck(
        _as_1d(velocity_level_difference, "velocity_level_difference"),
        mass_i=_positive(mass_i, "mass_i"),
        mass_j=_positive(mass_j, "mass_j"),
        critical_frequency_i=_positive(critical_frequency_i, "critical_frequency_i"),
        critical_frequency_j=_positive(critical_frequency_j, "critical_frequency_j"),
        frequencies=None
        if frequencies is None
        else real_array(frequencies, "frequencies"),
    )


def modal_density(
    area: float,
    critical_frequency: float,
    *,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
) -> float:
    r"""Modal density :math:`n = \pi \cdot S \cdot f_\mathrm{c} / c_0^2` (Part 4, (5)).

    :param area: Element area ``S``, in m².
    :param critical_frequency: Critical frequency ``fc``, in Hz.
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s.
    :return: Modal density ``n``, in modes per Hz.
    :raises ValueError: If any input is not positive/finite.
    :raises TypeError: if ``area``, ``critical_frequency`` or ``speed_of_sound`` is not
        a single number.
    """
    s = _positive(area, "area")
    fc = _positive(critical_frequency, "critical_frequency")
    c0 = _positive(speed_of_sound, "speed_of_sound")
    return np.pi * s * fc / c0**2


@overload
def modal_overlap_factor[S: RealScalar](
    area: float,
    critical_frequency: float,
    structural_reverberation_time: S,
    *,
    speed_of_sound: float = ...,
) -> float: ...


@overload
def modal_overlap_factor[V: RealValues](
    area: float,
    critical_frequency: float,
    structural_reverberation_time: V,
    *,
    speed_of_sound: float = ...,
) -> NDArray[np.float64]: ...


@overload
def modal_overlap_factor[A: NumericArrayLike](
    area: float,
    critical_frequency: float,
    structural_reverberation_time: A,
    *,
    speed_of_sound: float = ...,
) -> float | NDArray[np.float64]: ...


def modal_overlap_factor(
    area: float,
    critical_frequency: float,
    structural_reverberation_time: NumericArrayLike,
    *,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
) -> float | NDArray[np.float64]:
    r"""Modal overlap factor :math:`M = 2.2 \cdot n / T_\mathrm{s}` (Part 4, F. (6)).

    With the modal density ``n`` from :func:`modal_density`. Part 4 prefers
    :math:`M \ge 1` at 250 Hz and above, and requires bands with
    :math:`M < 0.25` to be
    bracketed in the report and excluded from the single-number rating
    (Clause 9). This function only computes ``M``; pass it to
    :func:`vibration_reduction_index` via ``modal_overlap`` to apply the
    bracketing and single-number exclusion.

    :param area: Element area ``S``, in m².
    :param critical_frequency: Critical frequency ``fc``, in Hz.
    :param structural_reverberation_time: ``Ts``, in s, per band (or a single
        value).
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s.
    :return: Modal overlap factor ``M`` per band (dimensionless). A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If any input is not positive/finite.
    :raises TypeError: if ``structural_reverberation_time`` holds a text or a value that
        is not a real number.
    """
    n = modal_density(area, critical_frequency, speed_of_sound=speed_of_sound)
    ts = _positive_array(structural_reverberation_time, "structural_reverberation_time")
    return as_float_or_array(
        _STRUCTURAL_CONSTANT * n / ts, like=(structural_reverberation_time,)
    )


@overload
def band_mode_count[S: RealScalar](
    frequencies: S,
    area: float,
    critical_frequency: float,
    *,
    speed_of_sound: float = ...,
) -> float: ...


@overload
def band_mode_count[V: RealValues](
    frequencies: V,
    area: float,
    critical_frequency: float,
    *,
    speed_of_sound: float = ...,
) -> NDArray[np.float64]: ...


@overload
def band_mode_count[A: NumericArrayLike](
    frequencies: A,
    area: float,
    critical_frequency: float,
    *,
    speed_of_sound: float = ...,
) -> float | NDArray[np.float64]: ...


def band_mode_count(
    frequencies: NumericArrayLike,
    area: float,
    critical_frequency: float,
    *,
    speed_of_sound: float = _DEFAULT_SPEED_OF_SOUND,
) -> float | NDArray[np.float64]:
    r"""In-band mode count :math:`N = B \cdot n` (Part 4, Formula (4)).

    With the one-third-octave bandwidth approximation
    :math:`B = 0.23 \cdot f` and the
    modal density ``n`` from :func:`modal_density`. :math:`N \ge 5` modes per
    band is
    "always satisfactory".

    :param frequencies: Band centre frequency ``f``, in Hz, per band.
    :param area: Element area ``S``, in m².
    :param critical_frequency: Critical frequency ``fc``, in Hz.
    :param speed_of_sound: Speed of sound in air ``c0``, in m/s.
    :return: In-band mode count ``N`` per band (dimensionless). A ``float`` for a
        number, an array for a sequence or an array, a zero-dimensional one included.
    :raises ValueError: If any input is not positive/finite.
    :raises TypeError: if ``frequencies`` holds a text or a value that is not a real
        number.
    """
    f = _positive_array(frequencies, "frequencies")
    n = modal_density(area, critical_frequency, speed_of_sound=speed_of_sound)
    return as_float_or_array(0.23 * f * n, like=(frequencies,))
